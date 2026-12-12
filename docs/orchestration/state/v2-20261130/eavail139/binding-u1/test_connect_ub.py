#!/usr/bin/env python3
"""Harness for the filled U-B connect (eavail139_u1_connect_ub.sh; EAVAIL139-BINDING-U1.md section 4).

U-B's connect is the U template at HEAD, filled for the ub phase. The template differs from U-C's (TEMPLATE_REV) only by
the post-sbatch registration row (cov2d guard rev 13; test_fill_connect_ub.py runs that block on its own). The rest of
the template (the stdin path lists, the ack fields, the sacct fence) is exercised against U-C's filled connect by
test_connect_uc.py. This file covers what is U-B's own:

- TestSubmitUB runs the whole U-B submit against the shared stub ssh. It checks the filled LIMIT_S and NAME in the log
  and the sbatch, the eight lane configs, the path lists computed here from the configs, and the bounded argv. It also
  checks the registration row end to end: one sbatch, then the sacct row naming id AND name, held in submitted.txt.
  With no such row, the connect refuses after the one submission and never submits again.
- TestFilledUB checks the fill: FILL-CHECK OK, and every line of the filled connect except the eight anchored fills is
  the template's.
- TestOtherConnectsUnchanged checks U-A's and U-C's filled connects (both ran) against the lane's base.

The rig is binding 3's (test_connect_b3p.py), re-targeted through test_connect_u1.py and test_connect_uc.py (its stdin
protocol for the path lists) to U-B at HEAD. Run this file on its own: it re-targets the shared modules' globals.
"""
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
import test_connect_uc as c  # noqa: E402  (imports test_connect_u1 and binding 3's harness; patches the stub)

u, h, UB = c.u, c.h, c.UB
ROOT = "/pscratch/sd/j/josephrb/eav139-u1b"      # typed on purpose: section 4's root, not read from the fill tool
NAME = "eav139_u1b"
LIMIT, LIMIT_S = "01:30:00", "5400"               # section 4: 5,400 s, 1.50 node-h
CFGS = [f"config-ub-lane{k}" for k in range(8)]
FAMS = [f"lane{k}" for k in range(8)]
CONNECT = "eavail139_u1_connect_ub.sh"
for mod in (h, u, c):
    mod.ROOT, mod.NAME, mod.CFGS, mod.FAMS = ROOT, NAME, CFGS, FAMS
c.CONNECT = CONNECT
u.HISTS.clear()
for cfg in CFGS:
    u.HISTS.update(json.loads((HERE / f"{cfg}.json").read_text())["hist_pins"])
# the lane's base (origin/main when lane/eav139-ub-20261211 branched); U-A and U-C ran from connects committed by then
BASE = "043152de3dd976dcc0a8f8f85d5cd07e94f5a586"

# U-B's remote sha256 check takes its paths on stdin (the director, 2026-12-12). The stub's stdin protocol serves it as
# a third list, "sha", with the same transit knobs, and answers each path's digest as its argv handler does.
OLD_W = '    what = "canonical" if "SYMLINK-COMPONENT" in cmd else "atime"\n'
# the script arrives printf %q-quoted, so the marker has no space: SHA_SH names sha256sum twice (LIST_HEAD and its
# loop), the canonical and atime scripts once (LIST_HEAD)
NEW_W = '    what = "canonical" if "SYMLINK-COMPONENT" in cmd else ("sha" if cmd.count("sha256sum") >= 2 else "atime")\n'
OLD_P = "    paths = data.decode().splitlines()\n"
NEW_P = OLD_P + "".join(line + "\n" for line in [
    '    if what == "sha":',
    '        rows = sha_lines(paths).splitlines(keepends=True)',
    '        shape = sc.get("sha_rows")                      # read ub-r1: the response shape the digest check takes',
    '        if shape == "dup_last":',
    '            rows = rows + rows[-1:]',
    '        elif shape == "wrong_then_right_first":',
    '            rows = ["0" * 64 + rows[0][64:]] + rows',
    '        elif shape == "swap_first_two":',
    '            rows = rows[1:2] + rows[:1] + rows[2:]',
    '        elif shape == "crlf":                          # read ub-r2: framing',
    '            rows = [x[:-1] + "\\r\\n" for x in rows]',
    '        elif shape == "no_final_lf":',
    '            rows[-1] = rows[-1][:-1]',
    '        if sc.get("swap_sent"):                         # read ub-r2: the local list re-ordered after RECEIVED',
    '            p2 = paths[1:2] + paths[:1] + paths[2:]',
    '            sent = os.path.join(os.path.dirname(os.environ["STUB_SCENARIO"]), "OUT", "sha-list.txt")',
    '            open(sent, "w").write("\\n".join(p2) + "\\n")',
    '            rows = sha_lines(p2).splitlines(keepends=True)',
    '        out(head + "".join(rows), 1 if sc.get("sha_rc1") else 0)',
])
# director-bailey D01 (2026-12-12): a job in a hidden partition is listed only under squeue --all
OLD_Q = '    out(sc.get("squeue2", sc.get("squeue", "")) if n >= 2 else sc.get("squeue", ""))\n'
NEW_Q = ('    out((sc.get("squeue2", sc.get("squeue", "")) if n >= 2 else sc.get("squeue", ""))\n'
         '        + (sc.get("squeue_hidden", "") if "--all" in cmd else ""))\n')
OLD_C = 'clone, root, hist = os.environ["STUB_CLONE"], os.environ["STUB_ROOT"], os.environ["STUB_HIST"]\n'
NEW_C = OLD_C + "".join(line + "\n" for line in [
    "def sha_lines(inner):",
    "    lines = []",
    "    for p in inner:",
    '        hp = [(d, v) for d, v in json.loads(os.environ["STUB_HISTS"]).items() if p.startswith(d + "/")]',
    "        if hp:",
    '            data = subprocess.run(["git", "-C", clone, "show", f"{hp[0][1]}:{p[len(hp[0][0]) + 1:]}"],',
    "                                  capture_output=True, check=True).stdout",
    '        elif p.startswith(root + "/deploy/"):',
    '            data = open(os.path.join(clone, p[len(root + "/deploy/"):]), "rb").read()',
    "        elif p == f\"{root}/{os.environ['STUB_NAME']}.sbatch\":",
    '            data = open(os.environ["STUB_SBATCH_COPY"], "rb").read()',
    "        else:",
    '            data = open(os.path.join(clone, p), "rb").read()',
    "        d = hashlib.sha256(data).hexdigest()",
    '        if sc.get("corrupt_sha") and p.endswith(sc["corrupt_sha"]):',
    '            d = "0" * 64',
    '        lines.append(f"{d}  {p}\\n")',
    '    return "".join(lines)',
])
# read ub-r3 (MAJOR): STUB_LOG holds one line per call, so a call with an embedded LF splits into lines and a line
# compare cannot see a suffix after it; the stub also writes each call's whole argv as one JSON line
OLD_L = '    f.write(cmd + "\\n")\n'
NEW_L = OLD_L + 'with open(os.environ["STUB_LOG"] + ".argv", "a") as f:\n    f.write(json.dumps(sys.argv[1:]) + "\\n")\n'
for _old, _new in ((OLD_W, NEW_W), (OLD_P, NEW_P), (OLD_C, NEW_C), (OLD_Q, NEW_Q), (OLD_L, NEW_L)):
    assert h.STUB.count(_old) == 1, _old
    h.STUB = h.STUB.replace(_old, _new, 1)


def setUpModule():
    h.setUpModule()        # the rig's main is HEAD (U-B binds at HEAD)


tearDownModule = h.tearDownModule


class Case(c.Case):
    def make(self, scenario=None):
        sc = {"iris": h.iris_charged(20000 - 100), **(scenario or {})}
        r = c.UCRig(sc)
        self.addCleanup(r.cleanup)
        return r


class TestSubmitUB(Case):
    def test_d01_a_job_in_a_hidden_partition_trips_both_fences(self):
        """director-bailey D01 (2026-12-12): the fence's squeue passes --all, so a job only --all lists refuses"""
        r = self.make({"squeue_hidden": "777|xfer_cron|RUNNING\n"})
        rc, out = self.submit(r)
        self.assertEqual(rc, 5, out)
        self.assertIn("a job of ours is pending or running", out)
        self.assertFalse(any("sbatch --parsable" in x for x in r.calls()), out)
        sq = [x for x in r.calls() if "squeue -h -u josephrb" in x]
        self.assertTrue(sq and all("--all" in x for x in sq), sq)

    def test_happy_submit_logs_the_filled_limit_and_registers_one_row(self):
        r = self.make()
        rc, out = self.submit(r)
        self.assertEqual(rc, 0, out)
        calls = r.calls()
        self.assertEqual(sum("sbatch --parsable" in x for x in calls), 1)
        self.assertEqual(r.sublog.read_text(), f"12345 {LIMIT_S} {NAME}\n")
        o = r.t / "OUT"
        self.assertEqual((o / "submitted.txt").read_text(), f"12345|{NAME}|PENDING\n")
        self.assertFalse((o / "submitted-2.txt").exists())
        self.assertIn(f"registered row: 12345|{NAME}|PENDING", out)
        reg = [i for i, x in enumerate(calls) if x.rstrip('"').endswith("-o JobID,JobName,State") and "-j 12345" in x]
        sub = [i for i, x in enumerate(calls) if "sbatch --parsable" in x]
        self.assertEqual(len(reg), 1)
        self.assertGreater(reg[0], sub[0])                 # the row is read after the one submission
        sb = (r.t / "sbatch-copy").read_text()
        self.assertNotRegex(sb, r"__[A-Z_]+__")
        self.assertIn(f"#SBATCH -J {NAME}", sb)
        self.assertIn(f"#SBATCH -t {LIMIT}", sb)
        self.assertIn(f"{ROOT}/deploy/{UB}/eavail139_u1_job.py", sb)
        for cfg in CFGS:
            self.assertIn(f"{cfg}.json", sb)
        self.assertLessEqual(max(len(x) for x in calls), c.ARGV_BOUND, max(calls, key=len)[:300])

    def test_both_path_lists_are_the_configs_and_go_on_stdin(self):
        r = self.make()
        rc, out = self.submit(r)
        self.assertEqual(rc, 0, out)
        canon, reused = c.expected_lists(r.clone)
        self.assertGreater(len(reused), 0)
        o = r.t / "OUT"
        self.assertEqual((o / "canonical-list.txt").read_text(), "".join(p + "\n" for p in canon))
        self.assertEqual((o / "atime-list.txt").read_text(), "".join(p + "\n" for p in reused))
        for lst, rec in (("canonical-list.txt", "canonical.txt"), ("atime-list.txt", "atime-received.txt")):
            data = (o / lst).read_bytes()
            want = f"RECEIVED {data.count(b'\n')} {hashlib.sha256(data).hexdigest()}"
            self.assertEqual((o / rec).read_text().splitlines()[0], want, rec)
        for x in r.calls():                                 # no reused path rides in argv
            for p in reused:
                self.assertNotIn(p, x)

    def test_the_lists_hold_p3s_products_and_never_p2s(self):
        r = self.make()
        rc, out = self.submit(r)
        self.assertEqual(rc, 0, out)
        reused = (r.t / "OUT" / "atime-list.txt").read_text().splitlines()
        self.assertTrue(any(p.startswith("/pscratch/sd/j/josephrb/eav139-b3-p3/") for p in reused))
        self.assertFalse(any("/eav139-b3-p2/" in p for p in reused))

    def no_row(self, reg_row):
        r = self.make({"reg_row": reg_row})
        rc, out = self.submit(r)
        self.assertEqual(rc, 6, out)
        self.assertIn(f"job 12345 IS submitted and logged, but no sacct row names 12345|{NAME}", out)
        self.assertNotIn("registered row", out)
        calls = r.calls()
        self.assertEqual(sum("sbatch --parsable" in x for x in calls), 1)       # never a second submission
        self.assertEqual(sum(x.rstrip('"').endswith("-o JobID,JobName,State") and "-j 12345" in x for x in calls), 2)
        self.assertEqual(r.sublog.read_text(), f"12345 {LIMIT_S} {NAME}\n")     # the job is logged all the same
        self.assertTrue((r.t / "OUT" / "submitted-2.txt").exists())

    def test_no_row_refuses_after_two_reads_and_one_submission(self):
        self.no_row("")

    def test_an_empty_state_or_another_name_does_not_register(self):
        for row in (f"12345|{NAME}|\n", "12345|eav139_u1c|PENDING\n", f"12345|{NAME}|PENDING\n12345|{NAME}|RUNNING\n"):
            with self.subTest(row=row):
                self.no_row(row)


def label(call):
    """a short name for one ssh call, for the argv table"""
    call = call.replace("\\ ", " ")                    # remote_list's scripts arrive printf %q-quoted
    for key, name in (("SYMLINK-COMPONENT", "canonical check (stdin)"), ("sha256sum -- ", "remote sha256 (stdin)"),
                      ("stat -c", "atime listing (stdin)"), ("git clone", "job root + deploy + pin worktrees"),
                      ("sbatch --test-only", "sbatch --test-only"), ("sbatch --parsable", "sbatch"),
                      ("sacct -X -n -P -u", "sacct fence"), ("-o JobID,JobName,State\"", "registration row"),
                      ("squeue -h", "squeue fence"), ("showquota", "showquota"), ("iris", "iris"),
                      ("binding-files.sha256", "put binding-files.sha256"), (".sbatch\"", "put job script"),
                      ("sacct -X -n -P -j", "sacct job row"), ("sacct -n -P -j", "sacct step rows"),
                      ("tar --null", "tar of out/"), ("fetch-list", "fetch list"), ("cat ", "job stdout/stderr")):
        if key in call:
            return name
    return call.split(" -c ", 1)[-1][:40]


def argv_rows(r, mode):
    return [(mode, i + 1, label(x), len(x)) for i, x in enumerate(r.calls())]


class TestEveryArgvUB(Case):
    """the director's D01 condition (2026-12-12): EVERY ssh argv of the filled ub connect, in check-only, submit and
    fetch, is measured against ARGV_BOUND (5,691 B, the longest NERSC has taken from this template)"""

    def test_every_ssh_argv_of_check_only_submit_and_fetch_is_within_the_bound(self):
        rows = []
        r = self.make()
        rc, out = r.run("submit", str(r.t / "OUT"), r.m, "--check-only")
        self.assertEqual(rc, 0, out)
        rows += argv_rows(r, "check-only")
        r = self.make()
        rc, out = self.submit(r)
        self.assertEqual(rc, 0, out)
        rows += argv_rows(r, "submit")
        r = self.make()
        r.sublog.write_text(f"12345 {LIMIT_S} {NAME}\n")
        r.scen.write_text(json.dumps(u.fetch_scenario(r)))
        rc, out = r.run("fetch", "12345", str(r.t / "OUT"), r.m)
        self.assertEqual(rc, 0, out)
        rows += argv_rows(r, "fetch")
        self.assertTrue(any(x[0] == "submit" and x[2] == "sbatch" for x in rows))
        self.assertTrue(any(x[0] == "fetch" and x[2] == "tar of out/" for x in rows))
        over = [x for x in rows if x[3] > c.ARGV_BOUND]
        self.assertEqual(over, [], over)
        self.assertEqual([x for x in rows if x[0] == "check-only"], [])     # --check-only makes no connect at all
        table = os.environ.get("UB_ARGV_TABLE")         # set only when writing the PR table's receipt
        if table:
            with open(table, "x") as f:
                f.write(f"mode\tcall\twhat\targv_bytes\t(ARGV_BOUND {c.ARGV_BOUND})\n")
                f.writelines(f"{m}\t{i}\t{w}\t{n}\n" for m, i, w, n in rows)
        else:            # read ub-r2: the committed receipt is exactly this table, measured on this filled connect
            rec = (HERE / "receipts" / "local-20261212-ub" / "argv-table.tsv").read_text().splitlines()
            got = re.search(r"filled ub sha256 ([0-9a-f]{64})", rec[0])
            self.assertIsNotNone(got, rec[0])
            self.assertEqual(got.group(1), hashlib.sha256((r.clone / UB / CONNECT).read_bytes()).hexdigest())
            self.assertEqual(rec[1], f"mode\tcall\twhat\targv_bytes\t(ARGV_BOUND {c.ARGV_BOUND})")
            self.assertEqual(rec[2:], [f"{m}\t{i}\t{w}\t{n}" for m, i, w, n in rows])


class TestRemoteShaOnStdin(Case):
    def test_the_sha_list_is_received_and_no_code_path_rides_in_argv(self):
        r = self.make()
        rc, out = self.submit(r)
        self.assertEqual(rc, 0, out)
        o = r.t / "OUT"
        data = (o / "sha-list.txt").read_bytes()
        paths = data.decode().splitlines()
        code = set()
        for cfg in CFGS:
            code |= set(json.loads((r.clone / UB / f"{cfg}.json").read_text())["code"])
        self.assertEqual(paths[-1], f"{ROOT}/{NAME}.sbatch")
        self.assertTrue(code <= set(paths), sorted(code - set(paths))[:3])
        got = (o / "remote-sha.txt").read_text().splitlines()
        self.assertEqual(got[0], f"RECEIVED {data.count(b'\n')} {hashlib.sha256(data).hexdigest()}")
        self.assertEqual([x.split("  ", 1)[1] for x in got[1:]], paths)
        for x in r.calls():
            for p in code:
                self.assertNotIn(p, x)

    def test_read_ub_r1_the_delivered_call_is_the_filled_sha_script(self):
        """the stub does not run the delivered script, so the call itself must be the filled connect's SHA_SH, as
        RB plus printf %q sends it (computed here by bash from the filled SSH, HOST, RB, LIST_HEAD and SHA_SH lines).
        read ub-r2: the WHOLE logged call is compared, so nothing can be put before RB or after the script.
        read ub-r3: compared from the stub's per-call argv log (one JSON line per call), so an embedded LF and whatever
        follows it are part of the call compared, and every call is an ssh call with the SSH options first"""
        r = self.make()
        rc, out = self.submit(r)
        self.assertEqual(rc, 0, out)
        text = (r.clone / UB / CONNECT).read_text().splitlines()
        one = {k: [x.strip() for x in text if x.strip().startswith(k + "=")] for k in ("SSH", "HOST", "RB", "LIST_HEAD", "SHA_SH")}
        self.assertEqual({k: len(v) for k, v in one.items()}, dict.fromkeys(one, 1))
        lines = "\n".join(one[k][0] for k in ("SSH", "HOST", "RB", "LIST_HEAD"))
        want = subprocess.run(["/bin/bash", "-c", f'{lines}\nROOT={ROOT}\n{one["SHA_SH"][0]}\n'
                               'printf "%s %s %s %q" "${SSH[*]:1}" "$HOST" "${RB[*]}" "$SHA_SH"'],
                              capture_output=True, text=True, check=True).stdout
        self.assertTrue(want.startswith("-o ControlPath=none ") and " saul.nersc.gov /usr/bin/env -i " in want, want[:200])
        argv = [json.loads(x) for x in Path(f"{r.log}.argv").read_text().splitlines()]
        self.assertEqual(len(argv), len(r.calls()))         # no call carried an LF
        self.assertTrue(all(" ".join(a).startswith("-o ControlPath=none ") for a in argv))
        calls = [" ".join(a) for a in argv if " ".join(a).count("sha256sum") >= 2]
        self.assertEqual(len(calls), 1)
        self.assertEqual(calls[0], want)

    def test_read_ub_r1_a_remote_rc_1_refuses_even_with_a_full_listing(self):
        self.refuses_before_sbatch({"sha_rc1": True}, 6, "the remote sha256 failed")

    def test_read_ub_r1_a_duplicated_or_reordered_row_refuses(self):
        for shape in ("dup_last", "wrong_then_right_first", "swap_first_two"):
            with self.subTest(shape=shape):
                self.refuses_before_sbatch({"sha_rows": shape}, 7,
                                           "the remote digest rows are not the list sent, one row per path, in order")

    def test_read_ub_r2_a_reply_not_framed_by_lf_refuses(self):
        for shape in ("crlf", "no_final_lf"):
            with self.subTest(shape=shape):
                self.refuses_before_sbatch({"sha_rows": shape}, 7, "the remote digest reply is not LF-framed rows")

    def test_read_ub_r2_a_list_changed_after_it_was_received_refuses(self):
        self.refuses_before_sbatch({"swap_sent": True}, 7, "the sha list changed after the remote received it")

    def refuses_before_sbatch(self, scenario, rc_want, text):
        r = self.make(scenario)
        rc, out = self.submit(r)
        self.assertEqual(rc, rc_want, out)
        self.assertIn(text, out)
        self.assertFalse(any("sbatch --parsable" in x for x in r.calls()), out)     # the check precedes the one sbatch

    def test_any_change_to_the_sha_stream_in_transit_refuses(self):
        for t in ("drop_last_line", "drop_last_byte", "extra_lf", "nul", "alter_last_path"):
            with self.subTest(transit=t):
                self.refuses_before_sbatch({"list_transit": {"sha": t}}, 7,
                                           "the remote sha256: the remote did not receive the list sent")

    def test_transport_and_unknown_rcs_are_no_verdict(self):
        self.refuses_before_sbatch({"list_rc": ["sha", 255]}, 6, "TRANSPORT: ssh rc 255 during the remote sha256")
        for code in (2, 126, 143):
            self.refuses_before_sbatch({"list_rc": ["sha", code]}, 6, f"no remote verdict: rc {code} during")

    def test_a_remote_digest_that_differs_refuses(self):
        for f in ("eavail139_u1_job.py", "config-ub-lane3.json", f"{NAME}.sbatch"):
            with self.subTest(f=f):
                self.refuses_before_sbatch({"corrupt_sha": f}, 7, "remote digests differ")

    def list_code(self):
        """the connect's sha-list python, as filled"""
        text = (HERE / CONNECT).read_text()
        m = re.findall(r"\n  \(cd \"\$R\" && python3 -I -B -c '\n(import json, re, sys\n.*?)' \"\$FILES_SHA\"", text, re.S)
        self.assertEqual(len(m), 1)
        return m[0]

    def test_a_path_outside_the_charset_refuses_the_list(self):
        with tempfile.TemporaryDirectory() as t:
            def run(key):
                cfg = Path(t, "c.json")
                cfg.write_text(json.dumps({"code": {key: "0" * 64}}))
                return subprocess.run([sys.executable, "-I", "-B", "-c", self.list_code(), "a" * 64 + "  x/y.py\n",
                                       f"{ROOT}/{NAME}.sbatch", str(cfg)], capture_output=True, text=True)
            p = run(f"{ROOT}/deploy/a_b-c.d/e+f=g.py")
            self.assertEqual(p.returncode, 0, p.stderr)
            self.assertEqual(p.stdout.splitlines(), ["x/y.py", f"{ROOT}/deploy/a_b-c.d/e+f=g.py", f"{ROOT}/{NAME}.sbatch"])
            for bad in ("a b.py", "a\nb.py", "a\tb.py", "a*.py", "a?.py", "a[1].py", "a$b.py", "a'b.py", "a\x00b.py"):
                p = run(f"{ROOT}/deploy/{bad}")
                self.assertNotEqual(p.returncode, 0, repr(bad))
                self.assertIn("outside [A-Za-z0-9._/+=-]", p.stderr, repr(bad))
            # read ub-r1: a leading "-" (sha256sum -- - hashes stdin) and a path listed twice refuse
            for bad in ("-", "-x.py"):
                p = run(bad)
                self.assertNotEqual(p.returncode, 0, repr(bad))
                self.assertIn("starts with -", p.stderr, repr(bad))
            p = run("x/y.py")                               # also a binding file's path
            self.assertNotEqual(p.returncode, 0)
            self.assertIn("listed twice", p.stderr)
            # read ub-r2: relative to deploy or under the job root, no empty, . or .. component (never /dev/stdin)
            for bad in ("/dev/stdin", "/proc/self/fd/0", "x/../y.py", "x//y.py", "./x.py", "x/", f"{ROOT}/../z.py",
                        f"{ROOT}/deploy/./a.py", f"{ROOT}x/a.py"):
                p = run(bad)
                self.assertNotEqual(p.returncode, 0, repr(bad))
                self.assertIn("not relative or under the job root", p.stderr, repr(bad))


class TestRemoteShaScript(unittest.TestCase):
    """the connect's SHA_SH as filled, run the way remote_list sends it (RB plus printf %q) on a temporary deploy"""

    def run_sha(self, paths, raw=None):
        with tempfile.TemporaryDirectory() as td:
            t = Path(td).resolve()
            (t / "shim").mkdir()
            # LIST_HEAD hashes its stdin (no argument); the loop's call names one path after "--" and is a CANARY that
            # drains its stdin first, as uc's rig does, so a loop that hands it the loop's stdin loses paths
            (t / "shim" / "sha256sum").write_text('#!/bin/sh\n[ "$#" = 0 ] && exec /usr/bin/shasum -a 256\n'
                                                  '[ "$1" = -- ] || exit 9\nshift\n'
                                                  '/bin/cat > /dev/null\nexec /usr/bin/shasum -a 256 "$@"\n')
            (t / "shim" / "sha256sum").chmod(0o755)
            (t / "deploy" / "d").mkdir(parents=True)
            for f in ("d/a.py", "b.json"):
                (t / "deploy" / f).write_text(f)
            text = (HERE / CONNECT).read_text().splitlines()
            head = [x for x in text if x.startswith("LIST_HEAD=")]
            sha = [x.strip() for x in text if x.strip().startswith("SHA_SH=")]
            self.assertEqual((len(head), len(sha)), (1, 1))
            prog = f"{head[0]}\nROOT={t}\n{sha[0]}\n" + f'''RB=(/usr/bin/env -i PATH={t}/shim:/usr/bin:/bin HOME=/tmp /bin/bash --noprofile --norc -c)
/bin/bash -c "${{RB[*]}} $(printf %q "$SHA_SH")"
'''
            data = "".join(p + "\n" for p in paths).encode()
            p = subprocess.run(["/bin/bash", "-c", prog], input=data if raw is None else raw, capture_output=True)
            return p.returncode, p.stdout.decode().splitlines(), f"RECEIVED {len(paths)} {hashlib.sha256(data).hexdigest()}", t

    def test_every_path_is_received_then_hashed_in_order_from_the_deploy(self):
        rc, out, head, t = self.run_sha(["d/a.py", "b.json"])
        self.assertEqual(rc, 0, out)
        self.assertEqual(out[0], head)
        want = [f"{hashlib.sha256(f.encode()).hexdigest()}  {f}" for f in ("d/a.py", "b.json")]
        self.assertEqual(out[1:], want)              # the canary drained nothing meant for the loop

    def test_a_missing_path_exits_1(self):
        rc, out, head, t = self.run_sha(["d/a.py", "nope", "b.json"])
        self.assertEqual(rc, 1, out)
        self.assertEqual(out[0], head)
        self.assertEqual(len(out), 2)

    def test_the_remote_hashes_the_bytes_it_read(self):
        data = b"d/a.py\nb.json\n"
        for name, raw in (("drop_last_byte", data[:-1]), ("extra_lf", data + b"\n"), ("nul", data[:3] + b"\0" + data[3:])):
            with self.subTest(name=name):
                rc, out, head, t = self.run_sha(["d/a.py", "b.json"], raw=raw)
                self.assertTrue(out and out[0].startswith("RECEIVED "), out)
                self.assertNotEqual(out[0], head)


class TestFilledUB(unittest.TestCase):
    def test_fill_check_ub(self):
        p = subprocess.run([sys.executable, "-I", "-B", str(HERE / "fill_connect_u1.py"), "check", "ub", str(HERE)],
                           capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertIn("FILL-CHECK OK", p.stdout)

    def test_only_the_anchored_lines_differ_from_the_template(self):
        tpl = (HERE / "eavail139_u1_connect.template.sh").read_text().split("\n")
        new = (HERE / CONNECT).read_text().split("\n")
        anchors = ("ROOT=", "NAME=", "LIMIT=", "LIMIT_S=", "PAR=", "NEED_BYTES=", "CONFIGS=", "FILES_SHA=")
        i = j = 0
        filled = []
        while i < len(tpl):
            if tpl[i].startswith(anchors) and "__" in tpl[i]:
                filled.append(tpl[i].split("=", 1)[0])
                self.assertTrue(new[j].startswith(tpl[i].split("=", 1)[0] + "="), (tpl[i], new[j]))
                if tpl[i].startswith("FILES_SHA="):          # a multi-line value: skip to its closing quote
                    while not new[j].endswith('"'):
                        j += 1
                i, j = i + 1, j + 1
                continue
            self.assertEqual(new[j], tpl[i], f"template line {i + 1}")
            i, j = i + 1, j + 1
        self.assertEqual(j, len(new))
        self.assertEqual(sorted(filled), sorted(a[:-1] for a in anchors))
        vals = dict(l.split("=", 1) for l in new if l.startswith(("ROOT=", "NAME=", "LIMIT=", "LIMIT_S=", "PAR=")))
        self.assertEqual(vals, {"ROOT": ROOT, "NAME": NAME, "LIMIT": LIMIT, "LIMIT_S": LIMIT_S, "PAR": "8"})
        cfgs = [l for l in new if l.startswith("CONFIGS=")]
        self.assertEqual(cfgs, ['CONFIGS="' + " ".join(f"{x}.json" for x in CFGS) + '"'])


class TestOtherConnectsUnchanged(unittest.TestCase):
    """U-A and U-C ran; their filled connects are byte-identical to the lane's base, and each phase still fills its own"""

    def test_u_a_and_u_c_connects_are_byte_identical_to_the_base(self):
        for ph in ("ua", "uc"):
            rel = f"{UB}/eavail139_u1_connect_{ph}.sh"
            base = subprocess.run(["git", "-C", str(HERE), "show", f"{BASE}:{rel}"], capture_output=True,
                                  check=True).stdout
            self.assertEqual((HERE / f"eavail139_u1_connect_{ph}.sh").read_bytes(), base, ph)
            p = subprocess.run([sys.executable, "-I", "-B", str(HERE / "fill_connect_u1.py"), "check", ph, str(HERE)],
                               capture_output=True, text=True)
            self.assertEqual(p.returncode, 0, p.stdout + p.stderr)


if __name__ == "__main__":
    unittest.main(verbosity=2)
