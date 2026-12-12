#!/usr/bin/env python3
"""U-B's phase in fill_connect_u1.py (EAVAIL139-BINDING-U1.md section 4) and the template's registration row.

- The two new output kinds are sized from records: a re-bound background at twice the inventory's stat size of the
  background it copies (a copy the inventory does not size exactly once refuses), a 5B truth file at 2 x 224,711 B.
  The expected sizes are read here from the inventory file directly, not through the tool.
- U-A's and U-C's outputs keep their old sizes (their committed connects stay byte-identical: the fill checks).
- U-C is filled from TEMPLATE_REV, and the template at HEAD differs from it ONLY by the registration block after the
  submission (a positive diff: every other line equal, in order).
- U-B's limit and lanes are the declared ones.
"""
import json
import os
import subprocess
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = Path(subprocess.run(["git", "-C", str(HERE), "rev-parse", "--show-toplevel"], capture_output=True, text=True,
                           check=True).stdout.strip())
sys.path.insert(0, str(HERE))
import fill_connect_u1 as f  # noqa: E402

INV = REPO / "docs/orchestration/state/v2-20261130/eavail139/inventory/run-20261201/inventory.jsonl"
LAT = "/pscratch/sd/j/josephrb/measurement-paper/phase1/mp1/s1/lateral"
TEMPLATE = "eavail139_u1_connect.template.sh"


def inventory_entry_size(dirpath, name):
    for line in INV.read_text().splitlines():
        d = json.loads(line)
        if d.get("path") == dirpath and name in d.get("entries", {}):
            return d["entries"][name]["stat"]["size"]
    raise AssertionError(f"{dirpath}/{name} is not in the inventory")


def rebind_step(src, out):
    return {"kind": "rerun", "argv": ["--bkg", src, "--bkg-sha256", "0" * 64, "--out", out], "outputs": [out]}


class TestSizing(unittest.TestCase):
    def setUp(self):
        self.inv = f.inventory_sizes(str(REPO))

    def test_a_rebound_background_is_twice_its_sources_inventory_size(self):
        want = inventory_entry_size(LAT, "lat_zero_bkg.npz")
        out = "/pscratch/sd/j/josephrb/eav139-u1b/lane1/out/bkg_zero/lat_zero_bkg.npz"
        self.assertEqual(f.output_bytes(out, rebind_step(f"{LAT}/lat_zero_bkg.npz", out), self.inv), 2 * want)
        self.assertEqual(2 * want, 56989114)

    def test_lat_all_bkg_is_sized_from_the_5b_dumps(self):
        src = "/pscratch/sd/j/josephrb/fd-ct-5b-20261030/dumps/lat_ALL_bkg.npz"
        out = "/pscratch/sd/j/josephrb/eav139-u1b/lane0/out/bkg_ALL/lat_ALL_bkg.npz"
        want = inventory_entry_size("/pscratch/sd/j/josephrb/fd-ct-5b-20261030/dumps", "lat_ALL_bkg.npz")
        self.assertEqual(f.output_bytes(out, rebind_step(src, out), self.inv), 2 * want)

    def test_a_copy_the_inventory_does_not_size_refuses(self):
        out = "/x/lat_zero_bkg.npz"
        for step in (rebind_step("/pscratch/sd/j/josephrb/nowhere/lat_zero_bkg.npz", out),
                     {"kind": "rerun", "argv": ["--out", out], "outputs": [out]}):
            with self.assertRaises(SystemExit) as e:
                f.output_bytes(out, step, self.inv)
            self.assertIn("REFUSED", str(e.exception))

    def test_a_path_listed_twice_is_not_sized(self):
        inv = dict(self.inv)
        inv[f"{LAT}/lat_zero_bkg.npz"] = None          # what inventory_sizes records for a repeated path
        with self.assertRaises(SystemExit):
            f.output_bytes("/x/lat_zero_bkg.npz", rebind_step(f"{LAT}/lat_zero_bkg.npz", "/x/lat_zero_bkg.npz"), inv)

    def test_inventory_sizes_marks_a_repeated_path(self):
        import tempfile
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / f.INV
            p.parent.mkdir(parents=True)
            row = {"path": "/a", "entries": {"b.npz": {"stat": {"size": 5}}}}
            p.write_text(json.dumps({"schema": "h"}) + "\n" + json.dumps(row) + "\n" + json.dumps(row) + "\n"
                         + json.dumps({"kind": "file", "path": "/c", "stat": {"size": 7}}) + "\n")
            self.assertEqual(f.inventory_sizes(t), {"/a/b.npz": None, "/c": 7})

    def test_truth_products_and_bkg_dump_keep_their_rules(self):
        st = {"kind": "rerun", "argv": [], "outputs": []}
        self.assertEqual(f.output_bytes("/x/truth_ALL.npz", st, self.inv), 2 * 224711)
        self.assertEqual(f.output_bytes("/x/lane0/bkg_dump.npz", st, self.inv), 2 * 16017201)
        self.assertEqual(f.output_bytes("/x/5b_ALL_b-_j-.npz", st, self.inv), 2 * 95564)
        self.assertEqual(f.output_bytes("/x/check_ALL.json", st, self.inv), 2 * 95564)


class TestPhases(unittest.TestCase):
    def test_ub_phase_is_the_declared_one(self):
        v = f.PHASES["ub"]
        self.assertEqual((v["ROOT"], v["NAME"], v["LIMIT"], v["LIMIT_S"], v["PAR"], v["LANES"]),
                         ("/pscratch/sd/j/josephrb/eav139-u1b", "eav139_u1b", "01:30:00", "5400", "8", "8"))
        self.assertNotIn("TEMPLATE_REV", v)
        self.assertLessEqual(int(v["LIMIT_S"]) / 3600, 2.0 + 1.0)

    def test_ua_and_uc_connects_still_fill_byte_identically(self):
        for ph in ("ua", "uc"):
            p = subprocess.run([sys.executable, "-I", "-B", str(HERE / "fill_connect_u1.py"), "check", ph, str(HERE)],
                               capture_output=True, text=True)
            self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
            self.assertIn("FILL-CHECK OK", p.stdout)

    def test_the_template_differs_from_uc_rev_only_by_its_three_u_b_hunks(self):
        """against U-C's TEMPLATE_REV, the template at HEAD differs in exactly two places: the remote sha256 region (its
        paths on stdin, the director 2026-12-12; its digest check taking the rows after RECEIVED as exactly the list
        sent, read ub-r1) and the registration block after the submission. Every other line is equal, in order."""
        import difflib
        rev = f.PHASES["uc"]["TEMPLATE_REV"]
        old = subprocess.run(["git", "-C", str(REPO), "show", f"{rev}:{f.B}/{TEMPLATE}"], capture_output=True,
                             text=True, check=True).stdout.split("\n")
        new = (HERE / TEMPLATE).read_text().split("\n")
        # 1: the sha region, anchored in each version (difflib would split it where a line such as "code = {}"
        # recurs): the argv sha256sum and its CODE list, replaced by the stdin list through remote_list
        def region(lines, first, last):
            i = [k for k, x in enumerate(lines) if x.startswith(first)]
            j = [k for k, x in enumerate(lines) if last in x]
            self.assertEqual((len(i), len(j)), (1, 1), (first, last))
            self.assertLess(i[0], j[0])
            return i[0], j[0] + 1
        end = '> "$OUT/remote-sha-check.txt" 2>&1 || refuse 7'
        oi, oj = region(old, '  CODE=$(cd "$R" && python3 -I -B -c', end)
        ni, nj = region(new, "  # U-B (the director, 2026-12-12): INCIDENT 2", end)
        self.assertTrue(any("sha256sum $(printf" in x for x in old[oi:oj]))
        o = "\n".join(new[ni:nj])
        self.assertIn('remote_list "remote sha256" "$OUT/sha-list.txt" "$SHA_SH"', o)
        self.assertIn('sha256sum -- "$p" </dev/null || exit 1', o)
        self.assertIn('re.fullmatch(r"[A-Za-z0-9._/+=][A-Za-z0-9._/+=-]*", p)', o)
        self.assertIn("if len(set(paths)) != len(paths):", o)
        self.assertIn('!= sent_b.decode().splitlines():', o)
        self.assertIn('if lines[0].split()[2:] != [hashlib.sha256(sent_b).hexdigest()]:', o)
        self.assertIn('if "\\r" in txt or not txt.endswith("\\n"):', o)
        self.assertIn('if odd:', o)
        self.assertIn('"$OUT/sha-list.txt"', o)
        self.assertNotIn("sha256sum $(printf", o)
        self.assertNotIn("got = dict(", o)
        old, new = old[:oi] + ["SHA REGION"] + old[oj:], new[:ni] + ["SHA REGION"] + new[nj:]
        hunks = [(tag, old[i1:i2], new[j1:j2]) for tag, i1, i2, j1, j2 in
                 difflib.SequenceMatcher(None, old, new, autojunk=False).get_opcodes() if tag != "equal"]
        self.assertEqual(len(hunks), 2, [(t, o[:1], n[:1]) for t, o, n in hunks])
        sq, reg = hunks
        # 3 (director-bailey D01): the squeue fence passes --all, a comment and one changed line
        self.assertEqual(sq[0], "replace")
        self.assertEqual([x.replace(" --all", "") for x in sq[2] if not x.lstrip().startswith("#")], sq[1])
        self.assertIn("squeue -h -u josephrb --all -o", "\n".join(sq[2]))
        # 2: the registration block is an insertion after the submission's jobid line
        self.assertEqual((reg[0], reg[1]), ("insert", []))
        block = "\n".join(reg[2])
        self.assertEqual(new[new.index(reg[2][0]) - 1], '  echo "$jid" > "$OUT/jobid.txt"')
        self.assertIn('sacct -X -n -P -j $jid -o JobID,JobName,State', block)
        self.assertIn('grep -E -x "$jid[|]$NAME[|](CANCELLED by [0-9]+|[A-Z_]+)"', block)
        self.assertIn('[ "$(grep -c . "$OUT/submitted$1.txt")" = 1 ] || return 1', block)
        self.assertIn("IS submitted and logged", block)
        code = "\n".join(l for l in block.split("\n") if not l.lstrip().startswith("#"))
        self.assertNotIn("sbatch", code)                  # no second submission can come from the block


class TestRegistrationRow(unittest.TestCase):
    """the block's row test, run in bash on its own lines with ssh_live replaced by a canned reply"""

    def run_block(self, replies, name="eav139_u1b", jid="12345"):
        import tempfile
        new = (HERE / TEMPLATE).read_text().split("\n")
        j = new.index('  echo "$jid" > "$OUT/jobid.txt"')
        end = new.index("  ;;", j)
        block = "\n".join(new[j + 1: end])
        with tempfile.TemporaryDirectory() as t:
            script = f'''set -C
OUT={t}; jid={jid}; NAME={name}; HOST=h; RB=(x)
echo 0 > {t}/n
ssh_live() {{ n=$(( $(cat {t}/n) + 1 )); echo "$n" >| {t}/n; r=$(sed -n "${{n}}p" {t}/replies); [ "$r" = FAIL ] && return 255; printf '%b' "$r"; }}
sleep() {{ echo "slept $*" >> {t}/sleeps; }}
refuse() {{ echo "REFUSED: $2"; exit "$1"; }}
{block}
echo "calls $(cat {t}/n)"; if [ -e {t}/sleeps ]; then cat {t}/sleeps; fi
'''
            Path(t, "replies").write_text("\n".join(replies) + "\n")
            p = subprocess.run(["bash", "-c", script], capture_output=True, text=True)
            return p.returncode, p.stdout + p.stderr

    def test_a_row_naming_id_and_name_registers(self):
        rc, out = self.run_block(["12345|eav139_u1b|PENDING\\n"])
        self.assertEqual(rc, 0, out)
        self.assertIn("registered row: 12345|eav139_u1b|PENDING", out)
        self.assertIn("calls 1", out)

    def test_a_late_row_is_read_once_more(self):
        rc, out = self.run_block(["", "12345|eav139_u1b|PENDING\\n"])
        self.assertEqual(rc, 0, out)
        self.assertIn("calls 2", out)
        self.assertIn("\nslept 10\n", out)               # read ub-r1: the second read waits 10 s (read ub-r2: exactly)

    def test_read_ub_r1_a_cancellation_by_a_uid_is_a_state(self):
        rc, out = self.run_block(["12345|eav139_u1b|CANCELLED by 1001\\n"])
        self.assertEqual(rc, 0, out)
        self.assertIn("registered row: 12345|eav139_u1b|CANCELLED by 1001", out)
        for row in ("12345|eav139_u1b|CANCELLED by\\n", "12345|eav139_u1b|CANCELLED by x\\n",
                    "12345|eav139_u1b|CANCELLED  by 1\\n", "12345|eav139_u1b|PENDING by 1 by 2\\n",
                    "12345|eav139_u1b|PENDING by 1001\\n", "12345|eav139_u1b|RUNNING by 7\\n"):   # read ub-r2
            rc, out = self.run_block([row, row])
            self.assertEqual(rc, 6, (row, out))

    def test_read_p3_r1_an_empty_state_or_two_rows_refuse_after_two_reads(self):
        for reply in ("12345|eav139_u1b|\\n", "12345|eav139_u1b|PENDING\\n12345|eav139_u1b|RUNNING\\n",
                      "12345|eav139_u1b|PENDING\\n12345|other|PENDING\\n"):
            rc, out = self.run_block([reply, reply])
            self.assertEqual(rc, 6, (reply, out))
            self.assertIn("IS submitted and logged", out)
            self.assertNotIn("registered row", out)

    def test_a_wrong_name_id_or_extra_field_refuses_after_two_reads(self):
        for row in ("12345|eav139_u1a|PENDING\\n", "123456|eav139_u1b|PENDING\\n", "1234|eav139_u1b|PENDING\\n",
                    "12345|eav139_u1b|PENDING|x\\n", "12345.batch|eav139_u1b|PENDING\\n", "FAIL"):
            rc, out = self.run_block([row, row])
            self.assertEqual(rc, 6, (row, out))
            self.assertIn("IS submitted and logged", out)
            self.assertNotIn("calls", out)


if __name__ == "__main__":
    unittest.main()
