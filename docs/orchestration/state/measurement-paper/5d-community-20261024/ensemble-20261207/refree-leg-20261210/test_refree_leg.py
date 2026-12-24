"""Tests of the reference-free pilot leg (make_refree_leg.py and the files it writes and binds).

Every premise the tables rest on is read from a committed receipt or the bound code, never restated:
* the allowlist: each derived file, with its substitutions undone in reverse, is exactly its pilot-c source;
* the pins: each sha256 in the receipt that make_refree_leg.py cites, at the path it names;
* the wrapper: every committed command parses under the REAL ensemble_data.parse_cli in the mode and definition it
  claims, its rosters pass the real roster_member / roster_row, its manifests the real input_manifest, match_input and
  check_receipts, and C-NOREF holds;
* the validation: pilot-c's m1-float32 records, rebuilt from the committed submit fetch, pass the real done_chain and
  validation_code at THIS wrapper (C-SAMECODE), with the class and the producer's blobs;
* U-A: r1 and r2 are U-A's own task argv cut to their pair, with their lane's dump;
* the runner: the two table steps, the repeat's re-hash, and check_resolved (the director, 2026-12-10).

    python3 -B test_refree_leg.py
"""
import ast
import contextlib
import copy
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import types
import unittest
import unittest.mock
from pathlib import Path

HERE = Path(__file__).resolve().parent
PC = HERE.parent / "pilot-c-20261209"
REPO = HERE.parents[6]
import importlib.util as _fts_ilu  # noqa: E402  the fleet VM's launcher-test support (docs/orchestration/fleet-power)
_fts_path = next(str(p / "docs/orchestration/fleet-power/fleet_test_support.py") for p in Path(os.path.abspath(__file__)).parents
                 if (p / "docs/orchestration/fleet-power/fleet_test_support.py").is_file())
_fts_spec = _fts_ilu.spec_from_file_location("fleet_test_support", _fts_path)
fts = _fts_ilu.module_from_spec(_fts_spec)
_fts_spec.loader.exec_module(fts)
REL = HERE.relative_to(REPO).as_posix()
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(REPO / "nd-unfolding/ensemble"))
sys.path.insert(1, str(PC))
import check_packing as cpk  # noqa: E402  (pilot-c's, unchanged)
import check_roots_refree as crr  # noqa: E402
import ensemble_common as common  # noqa: E402
import ensemble_data as ed  # noqa: E402
import make_refree_leg as mrl  # noqa: E402
import run_refree as rr  # noqa: E402

UA_CONFIG = REPO / "docs/orchestration/state/v2-20261130/eavail139/binding-u1"


def sha(b):
    return hashlib.sha256(b).hexdigest()


def fake_bin(d, name, body):
    p = d / "bin" / name
    p.parent.mkdir(exist_ok=True)
    p.write_text("#!/bin/bash\n" + body + "\n")
    p.chmod(0o755)


def sums_rows(script_text):
    block = re.search(r"<<'SUMS'\n(.*?)\nSUMS\n", script_text, re.S)[1]
    return [line.split("  ", 1) for line in block.splitlines()]


def table(name="refree-members.json"):
    return json.loads((HERE / "tables" / name).read_text())


def fill(cmd, **extra):
    values = {"W": str(REPO), "PROD": "/prod", "OUT": "/out/x", "ROOT": "/out", "TABLE": "/t/135.npz",
              "TABLE139": "/t/139.npz", **extra}
    out = []
    for tok in cmd:
        for k, v in values.items():
            tok = tok.replace("{" + k + "}", v)
        out.append(tok)
    return out


def fetched_files(path):
    """The files a fetch printed (`== FILE <path> sha256=<x> bytes=<n>` then exactly n bytes), by remote path."""
    raw = Path(path).read_bytes()
    out = {}
    for m in re.finditer(rb"^== FILE (\S+) sha256=([0-9a-f]{64}) bytes=([0-9]+)\n", raw, re.M):
        body = raw[m.end():m.end() + int(m[3])]
        out[m[1].decode()] = (m[2].decode(), body)
    return out


def revert(derived, pairs, name):
    for old, new, count in reversed(pairs):
        n = derived.count(new)
        if n != count:
            raise AssertionError(f"{name}: a substitution's result occurs {n} times, not {count}: {new[:80]!r}")
        derived = derived.replace(new, old)
    return derived


class Generator(unittest.TestCase):
    def test_check_is_clean(self):
        r = subprocess.run([sys.executable, "-I", "-B", str(HERE / "make_refree_leg.py"), "--check"],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("refree-leg: OK", r.stdout)

    def test_run_refree_is_run_pilot_c_but_for_the_allowlist(self):
        src = (PC / "run_pilot_c.py").read_text()
        head = src[:src.index("The ENSEMBLE pilot's job driver: runs every")]
        back = revert((HERE / "run_refree.py").read_text(), mrl.run_pairs(), "run_refree.py")
        # the one other change: the stage-5 blinding comment says "protected" (P01, 2026-12-15)
        self.assertEqual(head + back[3:], mrl.reword_stage5(src, "run_pilot_c.py"))

    def test_the_stage5_comment_names_no_protected_category(self):
        # P01 (2026-12-15): the comment pilot-c's connect_c.sh and run_pilot_c.py carry names two protected input
        # categories; both generated files say "protected" instead, once each
        for name in ("connect_refree.sh", "run_refree.py"):
            with self.subTest(name):
                text = (HERE / name).read_text()
                self.assertEqual(text.count("stage-5 tar holds protected stage inputs)"), 1)
                self.assertEqual(re.findall(r"stage-5 tar holds [^ \n]+ and [^ \n]+ stage inputs\)", text), [])
        for name in ("connect_c.sh", "run_pilot_c.py"):   # the FROZEN sources keep their bytes; the shape is there
            with self.subTest(name):
                self.assertEqual(len(re.findall(r"stage-5 tar holds [^ \n]+ and [^ \n]+ stage inputs\)",
                                                (PC / name).read_text())), 1)

    def test_the_stage5_reword_refuses_unless_the_comment_occurs_once(self):
        one = "x\n#: .tape (its stage-5 tar holds AA and BB stage inputs). y\n"
        self.assertEqual(mrl.reword_stage5(one, "t"), "x\n#: .tape (its stage-5 tar holds protected stage inputs). y\n")
        for bad in ("no such comment\n", one + one, "stage-5 tar holds AA stage inputs)\n"):
            with self.subTest(bad=bad[:30]):
                with self.assertRaises(SystemExit) as cm:
                    mrl.reword_stage5(bad, "t")
                self.assertIn("REFUSED: t: the stage-5 tar comment occurs", str(cm.exception))

    def test_the_other_derived_files_are_their_sources_but_for_the_allowlist(self):
        for ours, theirs, pairs in (("sbatch_refree.sh", "sbatch_c.sh", mrl.SBATCH_PAIRS),
                                    ("check_roots_refree.py", "check_input_roots.py", mrl.ROOTS_PAIRS),
                                    ("fetch_refree.sh", "fetch_c.sh", mrl.FETCH_PAIRS)):
            with self.subTest(ours):
                self.assertEqual(revert((HERE / ours).read_text(), pairs, ours), (PC / theirs).read_text())

    def test_every_mutant_anchor_matches_once(self):
        # read 14 retry (2026-12-11): an anchor that no longer matches exactly once is skipped by the campaign (and
        # fails it); this finds one before a run
        import importlib.util
        spec = importlib.util.spec_from_file_location("mutants_refree_leg", HERE / "mutants_refree_leg.py")
        mm = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mm)
        names = [m[0].split()[0] for m in mm.MUTANTS]
        self.assertEqual(len(names), len(set(names)), "mutant ids repeat")
        bad = [(m[0], (REPO / m[1]).read_text().count(m[2])) for m in mm.MUTANTS if (REPO / m[1]).read_text().count(m[2]) != 1]
        self.assertEqual(bad, [])

    def test_the_login_differs_only_in_the_allowlisted_places(self):
        ours, theirs = (HERE / "login_refree.sh").read_text(), (PC / "login_c.sh").read_text()

        def masked(s):
            s = re.sub(r"(# --- TABLES)[^\n]*\n.*?(# --- end TABLES\n)", r"\1\n\2", s, count=1, flags=re.S)
            s = re.sub(r"(<<'SUMS'\n).*?(\nSUMS\n)", r"\1\2", s, count=1, flags=re.S)
            return re.sub(r'case "\$MODE" in\n.*?\nesac\n', "MODES\n", s, count=1, flags=re.S)
        a, b = masked(ours).splitlines(), masked(theirs).splitlines()
        import difflib
        changed = [l for l in difflib.unified_diff(b, a, lineterm="", n=0) if l[:1] in "+-" and l[:3] not in ("+++", "---")]
        allowed_new = {
            "+# The reference-free pilot leg's login step (saul), sent on stdin by connect_refree.sh as `bash -s <M> submit|smoke`.",
            "+# GENERATED by refree-leg-20261210/make_refree_leg.py from pilot-c-20261209/login_c.sh (from pilot_login.sh). The",
            "+# tape-reference step is gone (no member reads a tape reference). The modes differ",
            "+# steps and one member per mode). The committed tables' --input-root pairs are checked (check_roots_refree.py)",
            "+#   6. the PREFLIGHT (run_refree.py --pass preflight): the exact ROSTER, committed inputs, producer code pins, every read",
            "+#      fenced before it is touched, receipted reads by size and mtime_ns; every sha256-pinned read (the in-place 139",
            "+#      inputs, the U-A references, the validation's records) re-hashed against its pin, and every read, symlinks",
            "+#      resolved, inside its attempt's declared roots and off the fence, each resolved path printed into the OUT;",
            f"+HC={REL}",
            "+NEED_KIB=52428800                  # 50 GiB: two 1.1 GB tables, 2 x 4 attempts' products, columns and side files",
            "+[ \"$(printf '%s\\n' \"$sq\" | awk 'index($2, \"enspilot\") == 1 || index($2, \"ensrefree\") == 1' | wc -l | tr -d ' ')\" = \"0\" ] || stop \"an enspilot* or ensrefree* job is queued or running\"",
            '+"$PYL" -I -B "$W/$HC/check_roots_refree.py" "${TF[@]}" || stop "the committed tables\' --input-root pairs"',
            '+(cd "$PW" && "$PYL" -I -B "$W/$HC/run_refree.py" --pass preflight --wrapper "$W" --producers "$DD" --roster "$ROSTER" \\',
            "+JOB=$PW/job/sbatch_refree.sh",
            '+cp "$W/$HC/sbatch_refree.sh" "$JOB" && chmod 0500 "$JOB" || stop "copy the job script"',
            "+want=$(awk -v f=\"$HC/sbatch_refree.sh\" '$2 == f {print $1}' \"$PW/bound.sha256\")",
        }
        lines = ours.splitlines()                                       # read 13 (D1): the bounded-git block
        i = lines.index("# read 13 (D1): every git call here runs as the job script's bgit() does (no GIT_* variable, no global config, an")
        block = lines[i:i + 10]
        self.assertEqual(block[3:6], [l for l in (HERE / "sbatch_refree.sh").read_text().splitlines()
                                      if l.startswith(("bgit() {", "  HOME=/nonexistent", "    GIT_CONFIG_GLOBAL=/dev/null git"))])
        self.assertEqual(block[6:10], [
            '( for g in $(compgen -e GIT_); do unset "$g"; done',
            '  HOME=/nonexistent-ensemble-git-home XDG_CONFIG_HOME=/nonexistent-ensemble-git-home GIT_CONFIG_GLOBAL=/dev/null \\',
            '    git clone --quiet --template= "$URL" "$W" ) && bgit -C "$W" checkout --quiet --detach "$M" || stop clone',
            'st=$(bgit -C "$W" status --porcelain) || stop "git status"; h=$(bgit -C "$W" rev-parse HEAD) || stop "git rev-parse"'])
        allowed_new |= {"+" + l for l in block} | {
            '+  bgit -C "$W" worktree add --quiet --detach "$DD/producer-$c" "$c" || stop "worktree $c"',
            '+  st=$(bgit -C "$DD/producer-$c" status --porcelain) || stop "git status $c"; h=$(bgit -C "$DD/producer-$c" rev-parse HEAD) || stop "git rev-parse $c"'}
        unset_block = mrl.unset_pythonpath(mrl.UNSET_LOGIN).splitlines()             # the director, 2026-12-11: inserted after the pid line
        allowed_new |= {"+" + l for l in unset_block}
        self.assertEqual([l for l in ours.splitlines() if re.search(r"(^|[^b])git -C|^git |[;&|] *git ", l)], [])
        added = [l for l in changed if l.startswith("+")]
        removed = [l for l in changed if l.startswith("-")]
        self.assertEqual(sorted(set(added) - allowed_new), [])
        self.assertEqual(len(added), len(allowed_new))
        # 3 header lines replace 2; +1 the refs line dropped; read 13: 12 bounded-git lines replace pilot-c's 4; the
        # PYTHONPATH unset (2026-12-11) is inserted, replacing nothing
        self.assertEqual(len(removed), len(allowed_new) - 3 + 1 - 12 + 4 - len(unset_block))
        self.assertIn('-(cd "$PW" && "$PYL" -I -B "$W/$HERE/pilot_refs.py" "${RT[@]}" --dest "$PW/refs" '
                      '--work "$PW/refs-tar") || stop "the tape references"', removed)

    def test_the_launcher_differs_only_in_names_out_root_and_blinding_dirs(self):
        ours, theirs = mrl.render_power.unrender((HERE / "connect_refree.sh").read_text()), (PC / "connect_c.sh").read_text()
        import difflib
        changed = [l for l in difflib.unified_diff(theirs.splitlines(), ours.splitlines(), lineterm="", n=0)
                   if l[:1] in "+-" and l[:3] not in ("+++", "---")]
        for line in changed:
            if line.startswith("+"):
                ok = (line.startswith("+#") or line.startswith("+SL_SHA=") or line.startswith("+SF_SHA=")
                      or line in (f"+OUTROOT={mrl.OUTROOT}", "+SL=$HERE/login_refree.sh", "+SF=$HERE/fetch_refree.sh")
                      or "/refree-leg-20261210/tables/" in line)
                self.assertTrue(ok, line)
        sl = re.search(r"^SL_SHA=([0-9a-f]{64})$", ours, re.M)[1]
        sf = re.search(r"^SF_SHA=([0-9a-f]{64})$", ours, re.M)[1]
        self.assertEqual(sl, sha((HERE / "login_refree.sh").read_bytes()))
        self.assertEqual(sf, sha((HERE / "fetch_refree.sh").read_bytes()))

    def test_every_inner_pin_is_the_blob_at_head(self):
        rows = sums_rows((HERE / "login_refree.sh").read_text())
        self.assertGreater(len(rows), 20)
        for digest, rel in rows:
            blob = subprocess.run(["git", "-C", str(REPO), "cat-file", "blob", f"HEAD:{rel}"], capture_output=True)
            self.assertEqual(blob.returncode, 0, rel)
            self.assertEqual(sha(blob.stdout), digest, rel)

    def test_the_bound_set_holds_the_node_code_tables_and_receipts(self):
        rels = {r for _, r in sums_rows((HERE / "login_refree.sh").read_text())}
        for p in ("run_refree.py", "sbatch_refree.sh", "check_roots_refree.py", "tables/refree-members.json",
                  "tables/smoke-members.json", "rosters/anchor-139.tsv", "rosters/refree.tsv",
                  "inputs/inputs-139.json", "inputs/inputs-135.json",
                  *(f"tables/attempts/{a}/argv.json" for a in mrl.MEMBERS)):
            self.assertIn(f"{REL}/{p}", rels)
        for p in ("nd-unfolding/ensemble/ensemble_data.py", "nd-unfolding/ensemble/ensemble_common.py",
                  "nd-unfolding/evw5d/evw5d.py", "nd-unfolding/ess_e/ess_capture.py", "setup_salloc_env.sh",
                  mrl.UA, mrl.B1, mrl.STAGE_RECEIPT, mrl.FENCE["path"]):
            self.assertIn(p, rels)
        self.assertNotIn(f"{REL}/login_refree.sh", rels)

    def test_work_dirs_and_job_names_are_new(self):
        self.assertFalse({mrl.PW_SUBMIT, mrl.PW_SMOKE} & mrl.USED_PW)
        # the director, 2026-12-11: the first smoke's login created this work dir before its preflight STOPped; it is
        # recorded as used, so no later mode or rename takes it again
        self.assertIn("ensemble-refree-smoke-20261211", mrl.USED_PW)
        pc = (PC / "make_pilot_c.py").read_text()
        for used in re.findall(r'"(ensemble-pilot[A-Za-z0-9-]*-2026[0-9]{4})"', pc):
            self.assertIn(used, mrl.USED_PW | {"ensemble-pilot-c-resmoke-20261210"})
        for j in (mrl.J_SUBMIT, mrl.J_SMOKE):
            self.assertFalse(j.startswith("enspilot"))


class Pins(unittest.TestCase):
    """Each pin is in the receipt make_refree_leg.py cites, at the path it names."""

    def lines(self, rel):
        return (REPO / rel).read_text().splitlines()

    def test_ua_references_and_dumps(self):
        rows = {l.split()[2]: (l.split()[0], int(l.split()[1])) for l in self.lines(mrl.UA)[1:]}
        for att, (path, digest, size) in mrl.UA_REF.items():
            rel = "./out/" + path.split("/eav139-u1a/")[1]
            self.assertEqual(rows[rel], (digest, size), att)
        for lane, (path, digest) in mrl.DUMP.items():
            self.assertEqual(rows["./out/" + path.split("/eav139-u1a/")[1]][0], digest, lane)

    def test_the_139_input(self):
        text = (REPO / mrl.B1).read_text()
        self.assertIn(mrl.NPZ139[1], text)
        cfg = json.loads((UA_CONFIG / "config-ua-lane4.json").read_text())
        verify = [s for s in cfg["steps"] if s["kind"] == "verify" and s["path"] == mrl.NPZ139[0]]
        self.assertEqual([s["sha256"] for s in verify], [mrl.NPZ139[1]])

    def test_the_135_inputs_are_pilot_c_m1s(self):
        m1 = mrl.pilot_m1()
        self.assertEqual(m1["reads_receipted"][mrl.NPZ135[0]]["sha256"], mrl.NPZ135[1])
        self.assertEqual(m1["reads_receipted"][mrl.BKG135[0]]["sha256"], mrl.BKG135[1])
        text = (REPO / mrl.STAGE_RECEIPT).read_text()
        self.assertIn(mrl.NPZ135[1], text)
        self.assertIn(mrl.BKG135[1], text)

    def test_the_validation_records_are_the_fetched_ones(self):
        files = fetched_files(REPO / mrl.FETCH)
        for path, digest in mrl.VALIDATION.items():
            self.assertIn(path, files)
            self.assertEqual(files[path][0], digest, path)
            self.assertEqual(sha(files[path][1]), digest, path)

    def test_the_producer_code_pins_are_its_blobs(self):
        for row in table()["attempts"]:
            self.assertEqual(row["producer_commit"], mrl.PRODUCER)
            for rel, digest in row["code_sha256"].items():
                blob = subprocess.run(["git", "-C", str(REPO), "cat-file", "blob", f"{mrl.PRODUCER}:{rel}"],
                                      capture_output=True)
                self.assertEqual(sha(blob.stdout), digest, rel)


class UA(unittest.TestCase):
    """r1 and r2 are U-A's own task argv (config-ua-lane<k>.json), cut to the member's pair, with their lane's dump."""

    def ua_step(self, lane, pair):
        cfg = json.loads((UA_CONFIG / f"config-ua-lane{lane}.json").read_text())
        for s in cfg["steps"]:
            if s["kind"] == "rerun" and s["tool"].endswith("/s5p_numerics.py"):
                argv = s["argv"]
                pairs = next(a.split("=", 1)[1] if a.startswith("--pairs=") else argv[i + 1]
                             for i, a in enumerate(argv) if a.startswith("--pairs"))
                if pair in pairs.split(","):
                    return s
        raise AssertionError((lane, pair))

    def normal(self, argv, bkg_sha):
        out, skip = [], False
        for i, a in enumerate(argv):
            if skip:
                skip = False
                continue
            if a == "--pairs":
                skip = True
                continue
            if a.startswith("--pairs=") or a == "--out" or (i and argv[i - 1] == "--out"):
                continue
            out.append(bkg_sha if a == "__SHA__" else a)
        return out

    def test_r1_r2_are_ua_task_argv(self):
        for att, lane, pair in (("r1", 4, "-:-"), ("r2", 0, "1:101")):
            step = self.ua_step(lane, pair)
            ours = json.loads((HERE / f"tables/attempts/{att}/argv.json").read_text())
            self.assertIn(f"--pairs={pair}", ours)
            self.assertEqual(self.normal(ours, None), self.normal(step["argv"], mrl.DUMP[lane][1]), att)
            stem = mrl.MEMBERS[att][2]
            self.assertIn(f"{step['out_dir']}/{stem}.npz", step["outputs"])
            self.assertEqual(f"{step['out_dir']}/{stem}.npz", mrl.UA_REF[att][0])
            self.assertTrue(step["tool"].startswith("/pscratch/sd/j/josephrb/eav139-u1a/deploy-abdc88c5/"))
            bkg = [s for s in json.loads((UA_CONFIG / f"config-ua-lane{lane}.json").read_text())["steps"]
                   if s["name"] == "rerun-bkg"][0]
            self.assertEqual(bkg["outputs"], [mrl.DUMP[lane][0]])

    def test_r3_is_r1s_argv_at_another_pair(self):
        r1 = json.loads((HERE / "tables/attempts/r1/argv.json").read_text())
        r3 = json.loads((HERE / "tables/attempts/r3/argv.json").read_text())
        self.assertEqual([a for a in r3 if a != "--pairs=51:151"], [a for a in r1 if a != "--pairs=-:-"])
        r4 = json.loads((HERE / "tables/attempts/r4/argv.json").read_text())
        m1 = json.loads((HERE.parent / "pilot-20261208/tables/attempts/m1-float32/argv.json").read_text())
        self.assertEqual([a for a in r4 if a != "--pairs=51:151"], [a for a in m1 if a != "--pairs=1:101"])

    def test_the_ua_code_is_the_validations_set(self):
        cfg = json.loads((UA_CONFIG / "config-ua-lane4.json").read_text())
        deploy = {Path(p).name: d for p, d in cfg["code"].items() if "/deploy-abdc88c5/" in p}
        for rel, digest in table()["attempts"][0]["code_sha256"].items():
            self.assertEqual(deploy[Path(rel).name], digest, rel)

    def test_stems_by_the_producers_own_naming(self):
        src = subprocess.run(["git", "-C", str(REPO), "show", f"{mrl.PRODUCER}:nd-unfolding/s5p_numerics.py"],
                             capture_output=True, text=True, check=True).stdout
        tree = ast.parse(src)
        ns = {}
        for node in tree.body:
            if isinstance(node, ast.FunctionDef) and node.name in ("parse_pairs", "product_name"):
                exec(compile(ast.Module([node], []), "s5p_numerics", "exec"), {"__annotations__": {}}, ns)
        for att, (_, _, stem, _, _, pairs) in mrl.MEMBERS.items():
            (b, j), = ns["parse_pairs"](pairs)
            self.assertEqual(ns["product_name"]("data", b, j), stem + ".npz", att)


class Wrapper(unittest.TestCase):
    """Every committed command, roster and manifest under the REAL ensemble_data and ensemble_common."""

    def test_every_member_parses_in_its_mode_and_definition(self):
        for name, doc in (("refree-members.json", table()), ("smoke-members.json", table("smoke-members.json"))):
            for row in doc["attempts"]:
                definition, mode = mrl.MEMBERS[row["attempt"]][:2]
                cmd = fill(row["cmd"])
                self.assertEqual(cmd[0], f"{REPO}/nd-unfolding/ensemble/ensemble_data.py")
                a = ed.parse_cli(cmd[1:])
                self.assertEqual((a.definition, a.reference_free, a.writer, a.dtype),
                                 (definition, mode == "reference-free", mrl.WRITER, "float32"), (name, row["attempt"]))
                self.assertEqual(str(a.table), "/t/139.npz" if definition == "139" else "/t/135.npz")
                self.assertEqual((row["definition"], row["mode"]), (definition, mode))
            self.assertTrue(all(r["wave"] == 1 for r in doc["attempts"]))
            self.assertLessEqual(len(doc["attempts"]), rr.LANES)

    def test_each_table_step_makes_its_definitions_table(self):
        steps = {s["key"]: s for s in table()["tables"]}
        self.assertEqual(sorted(steps), ["TABLE", "TABLE139"])
        for key, definition, npz in (("TABLE", "135", mrl.NPZ135), ("TABLE139", "139", mrl.NPZ139)):
            cmd = fill(steps[key]["cmd"], TABLE=f"/t/{key}.npz", TABLE139=f"/t/{key}.npz")
            a = ed.parse_cli(cmd[1:])
            self.assertTrue(a.make_table)
            self.assertEqual(a.definition, definition, key)    # C-ROW refuses a column read against another definition
            argv = json.loads(a.argv_json.read_text())
            self.assertEqual(argv[argv.index("--npz") + 1], npz[0])
            self.assertEqual(steps[key]["definition"], definition)
        self.assertEqual(table()["tables"], table("smoke-members.json")["tables"])

    def test_the_anchor_roster_binds_each_reference(self):
        raw = (HERE / "rosters/anchor-139.tsv").read_bytes()
        for att, classes in (("r1", ["central (CV) result"]), ("r2", ["C_stat set A"])):
            path, digest, _ = mrl.UA_REF[att]
            self.assertEqual(ed.roster_member(HERE / "rosters/anchor-139.tsv", sha(raw), mrl.WRITER, Path(path).name,
                                              digest), classes)
            with self.assertRaises(ed.Stop):
                ed.roster_member(HERE / "rosters/anchor-139.tsv", sha(raw), mrl.WRITER, Path(path).name, "0" * 64)
        cmd = fill(table()["attempts"][0]["cmd"])
        self.assertEqual(cmd[cmd.index("--expect-roster-sha256") + 1], sha(raw))

    def test_the_refree_roster_binds_each_argv_and_c_noref_holds(self):
        raw = (HERE / "rosters/refree.tsv").read_bytes()
        for att in ("r3", "r4"):
            definition, _, stem = mrl.MEMBERS[att][:3]
            argv_sha = sha((HERE / f"tables/attempts/{att}/argv.json").read_bytes())
            row = common.roster_row(raw, definition, mrl.WRITER, stem, argv_sha)
            self.assertEqual(row["class"], mrl.CLASS)
            self.assertIn(row["class"], ed.DATA_CLASSES[mrl.WRITER])
            with self.assertRaises(common.Refused):
                common.roster_row(raw, definition, mrl.WRITER, stem, "0" * 64)
        ed.no_saved_reference("data_b51_j151.npz")                      # C-NOREF on 135
        with self.assertRaises(ed.Stop):
            ed.no_saved_reference("data_b1_j101.npz")

    def test_the_input_manifests_match_every_read_and_cite_tracked_receipts(self):
        for att in ("r3", "r4"):
            definition, _, _, npz, bkg, _ = mrl.MEMBERS[att]
            raw = mrl.INPUTS[definition].read_bytes()
            entries = common.input_manifest(raw, definition)
            matched = [common.match_input(npz[0], entries), common.match_input(bkg[0], entries)]
            self.assertEqual([e["sha256"] for e in matched], [npz[1], bkg[1]])
            got = common.check_receipts(matched, REPO)
            self.assertEqual(len(got), 2)
            cmd = fill([r for r in table()["attempts"] if r["attempt"] == att][0]["cmd"])
            self.assertEqual(cmd[cmd.index("--expect-input-manifest-sha256") + 1], sha(raw))
        with self.assertRaises(common.Refused):           # the lane-0 dump is r2's (C-BIND), not a reference-free read
            common.match_input(mrl.DUMP[0][0], common.input_manifest(mrl.INPUTS["139"].read_bytes(), "139"))


class Validation(unittest.TestCase):
    """C-SAMECODE's premise on the REAL records: pilot-c's m1-float32 (main pass), rebuilt from the committed fetch."""

    @classmethod
    def setUpClass(cls):
        cls.d = Path(tempfile.mkdtemp(prefix="refree-val-"))
        files = fetched_files(REPO / mrl.FETCH)
        for path in mrl.VALIDATION:
            (cls.d / Path(path).name).write_bytes(files[path][1])

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.d)

    def test_the_done_chain_and_validation_code_pass_at_this_wrapper(self):
        marker, val = common.done_chain(self.d / "ensemble_data.done", mrl.VALIDATION[mrl.VAL_DONE], ed.SCHEMA,
                                        "run.json")
        self.assertEqual(marker["verdict"], "PASS")
        code_set = ed.validation_code(val, mrl.WRITER)        # verdict, mode, C-BIND, 135, writer, wrapper sha
        self.assertEqual(val["wrapper_code_sha256"], ed.wrapper_code_digests())
        self.assertIn(mrl.CLASS, val["data_classes"])
        self.assertIsInstance(val["data_classes"], list)
        # the executed set by basename is the producer's blobs, which this package pins
        pins = ed.code_pins({"code_sha256": code_set}, Path("/p"), mrl.WRITER)
        want = {Path(k).name: v for k, v in val["code"].items()}
        self.assertEqual({p.name: d for p, d in pins.items()}, want)
        for name, digest in want.items():
            rel = ("2d-unfolding/" if name == "unfold_2d_omnifold_unbinned.py" else "nd-unfolding/") + name
            blob = subprocess.run(["git", "-C", str(REPO), "cat-file", "blob", f"{mrl.PRODUCER}:{rel}"],
                                  capture_output=True)
            self.assertEqual(sha(blob.stdout), digest, name)

    def test_a_validation_at_another_wrapper_is_refused(self):
        _, val = common.done_chain(self.d / "ensemble_data.done", mrl.VALIDATION[mrl.VAL_DONE], ed.SCHEMA, "run.json")
        other = copy.deepcopy(val)
        other["wrapper_code_sha256"] = {k: "0" * 64 for k in other["wrapper_code_sha256"]}
        with self.assertRaisesRegex(ed.Stop, "wrapper sha256"):
            ed.validation_code(other, mrl.WRITER)


class Roots(unittest.TestCase):
    def check(self, doc):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "t.json"
            p.write_text(json.dumps(doc))
            return crr.check([p])

    def test_committed_tables_pass(self):
        self.assertEqual(crr.check([HERE / "tables/refree-members.json"])[0], 6)      # two table steps, r1-r4
        self.assertEqual(crr.check([HERE / "tables/smoke-members.json"])[0], 4)
        self.assertEqual(crr.ROOTS_139, mrl.ROOTS_139)
        self.assertEqual(crr.ROOTS, mrl.ROOTS_135)

    def mutate(self, att, fn):
        doc = table()
        row = [r for r in doc["attempts"] if r["attempt"] == att][0]
        row["cmd"] = fn(list(row["cmd"]))
        return doc

    def test_a_139_entry_with_the_135_roots_or_none(self):
        def swap(cmd):
            i = cmd.index("--input-root")
            return cmd[:i] + [x for r in mrl.ROOTS_135 for x in ("--input-root", r)] + cmd[i + 6:]
        with self.assertRaisesRegex(crr.Refused, "not the 139 roots"):
            self.check(self.mutate("r1", swap))
        with self.assertRaisesRegex(crr.Refused, "--definition is"):
            self.check(self.mutate("r1", lambda c: [t for i, t in enumerate(c) if t != "--definition"
                                                    and (i == 0 or c[i - 1] != "--definition")]))
        with self.assertRaisesRegex(crr.Refused, "--definition is"):
            self.check(self.mutate("r1", lambda c: c + ["--definition", "139"]))

    def test_a_reference_or_a_validation_elsewhere(self):
        def ref(cmd):
            cmd[cmd.index("--reference") + 1] = "/pscratch/sd/j/josephrb/eav139-u1a/lane5/out/rep5/data_b26_j126.npz"
            return cmd
        with self.assertRaisesRegex(crr.Refused, "outside its roots"):
            self.check(self.mutate("r1", ref))

        def val(cmd):
            cmd[cmd.index("--validation") + 1] = "/pscratch/sd/j/josephrb/ensemble-pilot-c-20261209/repeat/m1-float32/ensemble_data.done"
            return cmd
        with self.assertRaisesRegex(crr.Refused, "--validation is not the pinned marker"):
            self.check(self.mutate("r3", val))

    def test_a_table_step_is_checked_and_a_pilot_table_entry_refused(self):
        doc = table()
        doc["tables"][1]["cmd"] = [t for t in doc["tables"][1]["cmd"] if t != mrl.ROOTS_139[0]]
        with self.assertRaisesRegex(crr.Refused, "the table step TABLE139"):
            self.check(doc)
        for bad in ({**table(), "table": table()["tables"][0]}, {k: v for k, v in table().items() if k != "tables"}):
            with self.assertRaisesRegex(crr.Refused, "no \"tables\" list"):
                self.check(bad)

    def test_a_producer_path_outside_its_definitions_roots(self):
        doc = table()
        row = [r for r in doc["attempts"] if r["attempt"] == "r3"][0]
        row["producer_argv"][row["producer_argv"].index("--bkg") + 1] = "/pscratch/sd/j/josephrb/eav139-u1a/lane5/out/bkg/bkg_dump.npz"
        with self.assertRaisesRegex(crr.Refused, "outside its roots"):
            self.check(doc)


class Resolved(unittest.TestCase):
    """The director (2026-12-10): every input path, symlinks RESOLVED, inside the declared roots and off the
    protected list; refuse on any escape; the resolved paths recorded (printed into the login's OUT)."""

    def setUp(self):
        self.d = Path(tempfile.mkdtemp(prefix="refree-res-")).resolve()
        self.root = self.d / "root"
        (self.root / "sub").mkdir(parents=True)
        (self.d / "outside").mkdir()
        (self.d / "fenced").mkdir()
        self.f = self.root / "sub/in.npz"
        self.f.write_bytes(b"input")
        rr._HASHED.clear()
        self.scratch, rr.SCRATCH = rr.SCRATCH, str(self.d.parent)     # the stand-in scratch tree

    def tearDown(self):
        shutil.rmtree(self.d)
        rr._HASHED.clear()
        rr.RESOLVED.clear()
        rr.SCRATCH = self.scratch

    def att(self, hashed, extra=()):
        return {"attempt": "x", "cmd": ["{W}/e.py", "--input-root", str(self.root), *extra], "reads_hashed": hashed}

    def go(self, att, filled=None):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            n = rr.check_resolved(att, filled or {}, [str(self.d / "fenced")], {"W": "/w"})
        return n, out.getvalue()

    def test_a_read_is_bound_to_the_root_of_its_role(self):
        # second read 2 (2026-12-11): an input may not resolve into the validation directory, nor a record elsewhere
        val = self.d / "val"
        val.mkdir()
        (val / "x.npz").write_bytes(b"input")
        (val / "run.json").write_bytes(b"rec")
        (self.root / "sub/x.npz").symlink_to(val / "x.npz")
        extra = ("--validation", str(val / "done"))
        n, out = self.go(self.att({str(val / "run.json"): sha(b"rec")}, extra))
        self.assertEqual(n, 1)
        self.assertIn(f"resolved x: root {val} -> {val}", out)
        with self.assertRaisesRegex(rr.Refused, "outside its declared roots"):
            self.go(self.att({str(self.root / "sub/x.npz"): sha(b"input")}, extra))

    def test_a_deploy_path_resolves_inside_its_deploy(self):
        w = self.d / "w"
        (w / "sub").mkdir(parents=True)
        (w / "e.json").write_text("{}")
        (self.d / "outside/x.json").write_text("{}")
        (w / "link.json").symlink_to(self.d / "outside/x.json")
        hashed = {str(self.f): sha(b"input")}

        def go(tok):
            att = {"attempt": "x", "cmd": ["{W}/" + tok, "--input-root", str(self.root)], "reads_hashed": hashed}
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                rr.check_resolved(att, {}, [str(self.d / "fenced")], {"W": w})
            return out.getvalue()
        out = go("e.json")
        self.assertIn(f"resolved x: {{W}} {w} -> {w}", out)
        self.assertIn(f"resolved x: {w}/e.json -> {w}/e.json", out)
        with self.assertRaisesRegex(rr.Refused, "holds an '='"):                 # closure read 3, N1; read 4
            go("../outside/x=y.json")
        for tok in ("link.json", "sub/../e.json", "../outside/x.json"):
            with self.assertRaisesRegex(rr.Refused, "outside its {W}"):
                go(tok)
        (self.d / "fenced/w2").mkdir()
        with self.assertRaisesRegex(rr.Refused, "fenced or names .tape"):
            rr.check_resolved({"attempt": "x", "cmd": ["{W}/e.json", "--input-root", str(self.root)],
                               "reads_hashed": hashed}, {}, [str(self.d / "fenced")], {"W": self.d / "fenced/w2"})

    def test_a_read_on_a_tape_path_is_refused(self):
        (self.root / ".tape").mkdir()
        (self.root / ".tape/t.npz").write_bytes(b"t")
        with self.assertRaisesRegex(rr.Refused, "names the staged root's .tape"):
            self.go(self.att({str(self.root / ".tape/t.npz"): sha(b"t")}))
        (self.root / "t.npz").symlink_to(self.root / ".tape/t.npz")       # closure read 3: a link onto it
        with self.assertRaisesRegex(rr.Refused, "names the staged root's .tape"):
            self.go(self.att({str(self.root / "t.npz"): sha(b"t")}))

    def test_a_pin_is_hashed_once_at_its_resolved_target(self):
        (self.root / "alias.npz").symlink_to(self.f)
        n, out = self.go(self.att({str(self.f): sha(b"input"), str(self.root / "alias.npz"): sha(b"input")}))
        self.assertEqual(n, 2)
        self.assertEqual([k[0] for k in rr._HASHED], [os.path.realpath(self.f)])

    def test_a_file_replaced_after_its_hash_is_hashed_again(self):
        # closure read 3 (2026-12-11, N2): an alias of a hashed name, read after the file there was replaced
        (self.root / "alias.npz").symlink_to(self.f)
        self.assertEqual(self.go(self.att({str(self.f): sha(b"input")}))[0], 1)
        self.f.unlink()
        self.f.write_bytes(b"other")
        with self.assertRaisesRegex(rr.Refused, "not its pin"):
            self.go(self.att({str(self.root / "alias.npz"): sha(b"input")}))

    def test_a_root_must_lie_in_the_scratch_tree_as_written_and_resolved(self):
        # closure read 3 (2026-12-11, D3): a declared root that is a link elsewhere does not approve itself
        s = self.d / "s"
        s.mkdir()
        (s / "alias").symlink_to(self.root)
        (s / "in").mkdir()
        rr.SCRATCH = str(s)
        for root in (self.root, s / "alias", s / "in/../alias"):
            att = {"attempt": "x", "cmd": ["--input-root", str(root)], "reads_hashed": {}}
            with self.assertRaisesRegex(rr.Refused, "not to its own place in the scratch tree"):
                self.go(att)
        self.assertEqual(self.go({"attempt": "x", "cmd": ["--input-root", str(s / "in")], "reads_hashed": {}})[0], 0)

    def test_one_path_resolved_to_two_targets_refuses(self):
        # read 4 (2026-12-11, A3): r1, r3 and the 139 builder share the signal; each must see the same target
        (self.root / "sub/b.npz").write_bytes(b"input")
        (self.root / "sig.npz").symlink_to(self.f)
        self.assertEqual(self.go(self.att({str(self.root / "sig.npz"): sha(b"input")}))[0], 1)
        (self.root / "sig.npz").unlink()
        (self.root / "sig.npz").symlink_to(self.root / "sub/b.npz")
        with self.assertRaisesRegex(rr.Refused, "now and to .* before"):
            self.go(self.att({str(self.root / "sig.npz"): sha(b"input")}))

    def test_a_parsed_option_has_one_spelling_and_one_definition(self):
        # read 4 (2026-12-11, A2): --opt=VALUE for an option the checks parse, and a row/cmd definition mismatch
        for cmd in (["--input-root=" + str(self.root)], ["--input-root", str(self.root), "--argv-json={W}/a.json"],
                    ["--input-root", str(self.root), "--validation=" + str(self.root / "done")]):
            with self.assertRaisesRegex(rr.Refused, "must be written as two tokens"):
                self.go({"attempt": "x", "cmd": cmd, "reads_hashed": {}})
        att = {"attempt": "x", "cmd": ["--input-root", str(self.root), "--definition", "139"], "reads_hashed": {},
               "definition": "135"}
        with self.assertRaisesRegex(rr.Refused, r"its cmd's --definition \['139'\] is not its row's '135'"):
            self.go(att)
        self.assertEqual(self.go({**att, "definition": "139"})[0], 0)
        with self.assertRaisesRegex(rr.Refused, "is not its row's"):
            self.go({**att, "cmd": [*att["cmd"], "--definition", "139"], "definition": "139"})
        with self.assertRaisesRegex(rr.Refused, "the value a=b holds an '='"):       # read 5: no value holds an '='
            self.go({"attempt": "x", "cmd": ["--input-root", str(self.root), "--seed", "a=b"], "reads_hashed": {}})

    def test_a_same_size_rewrite_with_its_mtime_restored_is_hashed_again(self):
        # read 4 (2026-12-11, A5): the cache key holds the ctime, which restoring the mtime still moves
        (self.root / "alias.npz").symlink_to(self.f)
        self.assertEqual(self.go(self.att({str(self.f): sha(b"input")}))[0], 1)
        st = os.stat(self.f)
        with open(self.f, "r+b") as fh:
            fh.write(b"INPUT")
        os.utime(self.f, ns=(st.st_atime_ns, st.st_mtime_ns))
        self.assertEqual((os.stat(self.f).st_size, os.stat(self.f).st_mtime_ns), (st.st_size, st.st_mtime_ns))
        with self.assertRaisesRegex(rr.Refused, "not its pin"):
            self.go(self.att({str(self.root / "alias.npz"): sha(b"input")}))

    def test_the_scratch_tree_may_be_reached_through_a_link_above_it(self):
        # the final mutant run at b1fd97e8 (RB survived): inside_scratch follows a link ABOVE the scratch tree, so a
        # root and its reads are compared resolved; spelled through such a link, a read inside its root passes
        (self.d / "scratchlink").symlink_to(self.d.parent)
        rr.SCRATCH = str(self.d / "scratchlink")
        root = f"{rr.SCRATCH}/{self.d.name}/root"
        att = {"attempt": "x", "cmd": ["{W}/e.py", "--input-root", root],
               "reads_hashed": {f"{root}/sub/in.npz": sha(b"input")}}
        n, out = self.go(att)
        self.assertEqual(n, 1)
        self.assertIn(f"resolved x: root {root} -> {self.root}", out)

    def test_the_scratch_tree_is_the_logins(self):
        self.assertEqual(self.scratch, mrl.P)
        self.assertIn(f"\nP={mrl.P}\n", (HERE / "login_refree.sh").read_text())
        for name in ("refree-members.json", "smoke-members.json"):
            for row in [*table(name)["attempts"], *table(name)["tables"]]:
                for r in rr.attempt_roots(row, {"W": "/w", "PROD": "/p"}):
                    self.assertTrue(r.startswith(mrl.P + "/"), (name, r))

    def test_a_receipted_read_must_be_a_regular_file(self):
        # closure read 3 (2026-12-11, D5): a receipted read is compared by lstat, so a link to it may not stand in
        (self.root / "link.npz").symlink_to(self.f)
        link = str(self.root / "link.npz")
        with self.assertRaisesRegex(rr.Refused, "is not a regular file"):
            self.go({**self.att({}), "reads_receipted": {link: {}}}, {link: link})
        self.assertEqual(self.go({**self.att({}), "reads_receipted": {str(self.f): {}}}, {str(self.f): str(self.f)})[0],
                         0)

    def test_the_argv_file_options_are_the_wrappers(self):
        self.assertEqual(rr.ARGV_FILE_OPTIONS, ed.FILE_OPTIONS)
        self.assertEqual(rr.argv_reads(["--npz", "/a", "--bkg=/b", "--iters", "5", "--eavail-ratio=/c"]),
                         {"/a", "/b", "/c"})
        with self.assertRaisesRegex(rr.Refused, "has no value"):
            rr.argv_reads(["--iters", "5", "--npz"])

    def test_a_read_inside_passes_and_is_printed(self):
        n, out = self.go(self.att({str(self.f): sha(b"input")}))
        self.assertEqual(n, 1)
        self.assertIn(f"resolved x: {self.f} -> {self.f}", out)

    def test_a_link_out_of_the_roots_is_refused(self):
        (self.d / "outside/real.npz").write_bytes(b"input")
        link = self.root / "sub/link.npz"
        link.symlink_to(self.d / "outside/real.npz")
        with self.assertRaisesRegex(rr.Refused, "outside its declared roots"):
            self.go(self.att({str(link): sha(b"input")}))
        (self.root / "dirlink").symlink_to(self.d / "outside")              # a linked ancestor directory
        with self.assertRaisesRegex(rr.Refused, "outside its declared roots"):
            self.go(self.att({str(self.root / "dirlink/real.npz"): sha(b"input")}))
        with self.assertRaisesRegex(rr.Refused, "outside its declared roots"):   # an unpinned read, too
            self.go(self.att({}), {"p": str(link)})

    def test_a_link_onto_the_fence_is_refused(self):
        (self.d / "fenced/x.npz").write_bytes(b"input")
        (self.root / "fl").symlink_to(self.d / "fenced")
        att = self.att({str(self.root / "fl/x.npz"): sha(b"input")}, ("--input-root", str(self.d)))
        with self.assertRaisesRegex(rr.Refused, "cov2d protected path"):
            self.go(att)

    def test_a_root_that_is_a_link_is_refused(self):
        # read 4 (2026-12-11, D3): no link below the scratch tree in a root, even to a target inside it
        (self.d / "alias").symlink_to(self.root)
        att = {"attempt": "x", "cmd": ["--input-root", str(self.d / "alias")], "reads_hashed": {str(self.f): sha(b"input")}}
        with self.assertRaisesRegex(rr.Refused, "not to its own place in the scratch tree"):
            self.go(att)

    def test_the_validation_directory_is_a_root(self):
        v = self.d / "val"
        v.mkdir()
        (v / "ensemble_data.done").write_bytes(b"done")
        att = self.att({str(v / "ensemble_data.done"): sha(b"done")}, ("--validation", str(v / "ensemble_data.done")))
        self.assertEqual(self.go(att)[0], 1)
        with self.assertRaisesRegex(rr.Refused, "outside its declared roots"):
            self.go(self.att({str(v / "ensemble_data.done"): sha(b"done")}))

    def test_a_changed_or_unpinned_read_is_refused(self):
        with self.assertRaisesRegex(rr.Refused, "not its pin"):
            self.go(self.att({str(self.f): sha(b"other")}))
        rr._HASHED.clear()
        with self.assertRaisesRegex(rr.Refused, "no sha256 pin"):
            self.go(self.att({str(self.f): None}))

    def test_no_declared_root(self):
        with self.assertRaisesRegex(rr.Refused, "no absolute declared read root"):
            self.go({"attempt": "x", "cmd": ["{W}/e.py"], "reads_hashed": {}})

    def test_the_committed_rows_declare_their_roots_and_pin_every_139_read(self):
        for row in table()["attempts"]:
            roots = rr.attempt_roots(row, {"W": "/w", "PROD": "/p"})
            definition, mode = row["definition"], row["mode"]
            want = list(mrl.ROOTS_139 if definition == "139" else mrl.ROOTS_135)
            if mode == "reference-free":
                want.append(mrl.VAL_DIR)
            self.assertEqual(roots, want, row["attempt"])
            reads = set(row["reads_hashed"]) | set(row["reads_receipted"])
            argv = row["producer_argv"]
            self.assertLessEqual({argv[argv.index("--npz") + 1], argv[argv.index("--bkg") + 1]}, reads)
            if definition == "139":
                self.assertEqual(row["reads_receipted"], {})
                self.assertIn(argv[argv.index("--npz") + 1], row["reads_hashed"])
            if mode == "reproduction":
                self.assertEqual(row["reads_hashed"][row["reference"]], row["reference_sha256"])
            else:
                self.assertLessEqual(mrl.VALIDATION.items(), row["reads_hashed"].items())

    def test_each_committed_table_step_declares_exactly_its_argvs_reads(self):
        for doc in (table(), json.loads((HERE / "tables/smoke-members.json").read_text())):
            rows = {r["attempt"]: r for r in table()["attempts"]}
            for step in doc["tables"]:
                cmd = step["cmd"]
                src = re.fullmatch(r".*/tables/attempts/(r[0-9])/argv\.json", cmd[cmd.index("--argv-json") + 1])[1]
                argv = rows[src]["producer_argv"]
                named = {argv[argv.index("--npz") + 1], argv[argv.index("--bkg") + 1]}
                self.assertEqual(set(step["reads_hashed"]) | set(step["reads_receipted"]), named, step["key"])
                self.assertEqual(rr.attempt_roots({**step, "attempt": step["key"]}, {"W": "/w", "PROD": "/p"}),
                                 list(mrl.ROOTS_139 if step["definition"] == "139" else mrl.ROOTS_135))
                for k, v in step["reads_hashed"].items():
                    self.assertEqual(v, rows[src]["reads_hashed"][k])
                for k, v in step["reads_receipted"].items():
                    self.assertEqual(v, rows[src]["reads_receipted"][k])
                self.assertEqual(step["definition"] == "135", bool(step["reads_receipted"]))


class Runner(unittest.TestCase):
    """run_refree.py end to end on a stand-in world: two table steps, the members on their own table, the repeat pass
    reading and re-hashing each of the main pass's tables, C-REPEAT, and the preflight's check_resolved."""

    WRITER = r'''import json, os, sys, hashlib
from pathlib import Path
import numpy as np
a = sys.argv[1:]
val = lambda k: a[a.index(k) + 1]
if os.environ.get("T_RETARGET") and "--make-table" not in a and val("--out").endswith("/a1"):
    src, dst = os.environ["T_RETARGET"].split(":")
    os.unlink(src); os.symlink(dst, src)
if os.environ.get("T_SCRIBBLE") and "--make-table" not in a and val("--out").endswith("/a1"):
    with open(os.environ["T_SCRIBBLE"], "ab") as fh:
        fh.write(b"!")
if "--make-table" in a:
    Path(val("--table")).parent.mkdir(parents=True, exist_ok=True)
    Path(val("--table")).write_bytes(("table " + val("--definition")).encode())
    sys.exit(0)
out = Path(val("--out")); out.mkdir()
t = Path(val("--table")).read_bytes()
(out / "product/ensemble-columns").mkdir(parents=True); (out / "product/ensemble-union").mkdir()
meta = json.dumps({"table": hashlib.sha256(t).hexdigest(), "slurm_job": os.environ.get("SLURM_JOB_ID")})
np.savez(out / "product/p.npz", xsec_flat=np.frombuffer(t, np.uint8).astype(float), meta=np.array(meta))
(out / "product/ensemble-columns/p.w.npz").write_bytes(t)
(out / "product/ensemble-union/p.union.npz").write_bytes(t)
(out / "run.json").write_text(json.dumps({"verdict": "PASS", "node": os.environ["SLURMD_NODENAME"], "table": str(t)}))
'''

    def setUp(self):
        self.d = Path(tempfile.mkdtemp(prefix="refree-run-")).resolve()
        self.w = self.d / "w"
        (self.w / "nd-unfolding/ensemble").mkdir(parents=True)
        shutil.copy(REPO / "nd-unfolding/ensemble/ensemble_common.py", self.w / "nd-unfolding/ensemble/")
        (self.w / "fake_writer.py").write_text(self.WRITER)
        fence = {"cov2d_protected_paths": [f"{self.d}/fenced{i}" for i in range(36)]}
        (self.w / "fence.json").write_text(json.dumps(fence))
        self.commit = "a" * 40
        prod = self.d / "pw/producers" / f"producer-{self.commit}"
        prod.mkdir(parents=True)
        (prod / "f.py").write_text("x = 1\n")
        self.root_in = self.d / "inputs"
        self.root_in.mkdir()
        (self.root_in / "in.npz").write_bytes(b"in")
        (self.root_in / "bk.npz").write_bytes(b"bk")
        st = os.lstat(self.root_in / "bk.npz")
        self.bk_row = {"size": st.st_size, "mtime_ns": st.st_mtime_ns}
        doc = {"schema": "ensemble-refree-tables/1",
               "fence": {"path": "fence.json", "sha256": sha((self.w / "fence.json").read_bytes())},
               "tables": [{"key": k, "path": f"table/{k.lower()}.npz", "producer_commit": self.commit,
                           "cmd": ["{W}/fake_writer.py", "--make-table", "--table", "{" + k + "}", "--definition", d,
                                   "--input-root", str(self.root_in)],
                           "reads_hashed": {str(self.root_in / "in.npz"): sha(b"in")} if d == "139" else {},
                           "reads_receipted": {str(self.root_in / "bk.npz"): self.bk_row} if d == "135" else {}}
                          for k, d in (("TABLE", "135"), ("TABLE139", "139"))],
               "attempts": [self.row("a1", "TABLE"), self.row("a2", "TABLE139")]}
        self.tables = self.write_tables(doc)
        rec = self.d / "srun-argv.txt"
        fake_bin(self.d, "srun", "printf '%s\\n' \"$*\" >> " + str(rec) + "\n"
                 "while [ \"$#\" -gt 0 ] && [ \"$1\" != \"$T_PY\" ]; do shift; done\nexec \"$@\"")
        rr._HASHED.clear()
        self.scratch, rr.SCRATCH = rr.SCRATCH, str(self.d.parent)     # the stand-in scratch tree

    def row(self, name, key):
        return {"attempt": name, "wave": 1, "producer_commit": self.commit, "code_sha256": {"f.py": sha(b"x = 1\n")},
                "cmd": ["{W}/fake_writer.py", "--table", "{" + key + "}", "--out", "{OUT}",
                        "--input-root", str(self.root_in)],
                "reads_hashed": {str(self.root_in / "in.npz"): sha(b"in")}, "reads_receipted": {},
                "repeat": {"record": "run.json", "products": ["product/*.npz"],
                           "bitwise": ["product/ensemble-columns/*.npz", "product/ensemble-union/*.npz"]}}

    def write_tables(self, doc):
        raw = json.dumps(doc).encode()
        p = self.w / f"t-{sha(raw)[:8]}.json"                         # the job reads its tables in the wrapper
        p.write_bytes(raw)
        return f"{p}:{sha(raw)}"

    def tearDown(self):
        shutil.rmtree(self.d)
        rr._HASHED.clear()
        rr.RESOLVED.clear()
        rr.SCRATCH = self.scratch

    def run_pass(self, which, node, job, tables=None, extra=(), spell=None):
        argv = ["--pass", which, "--wrapper", str(self.w), "--producers", str(self.d / "pw/producers"),
                "--roster", "a1,a2", "--tables", tables or self.tables, "--python", sys.executable]
        if which != "preflight":
            argv += ["--root", str(self.d / which)]
        if which == "repeat":
            argv += ["--main-root", str(self.d / "main")]
        argv += list(extra)
        if spell:                                     # the same tree through another spelling (a link above it)
            argv = [x.replace(str(self.d), spell) for x in argv]
        env = dict(os.environ, PATH=f"{self.d}/bin:{os.environ['PATH']}", T_PY=sys.executable,
                   SLURMD_NODENAME=node, SLURM_JOB_ID=job)
        out, err = io.StringIO(), io.StringIO()
        with unittest.mock.patch.dict(os.environ, env, clear=True), contextlib.redirect_stdout(out), \
                contextlib.redirect_stderr(err):
            rc = rr.main(argv)
        return rc, out.getvalue(), err.getvalue()

    def test_two_tables_main_and_repeat(self):
        rc, out, err = self.run_pass("preflight", "n0", "0")
        self.assertEqual(rc, 0, out + err)
        self.assertIn(f"resolved a1: {self.root_in}/in.npz -> {self.root_in}/in.npz", out)
        rc, out, err = self.run_pass("main", "n1", "11")
        self.assertEqual(rc, 0, out + err)
        rec = json.loads((self.d / "main/pilot-run.json").read_text())
        self.assertEqual(sorted(rec["table"]), ["TABLE", "TABLE139"])
        self.assertEqual((self.d / "main/table/table.npz").read_bytes(), b"table 135")
        self.assertEqual((self.d / "main/table/table139.npz").read_bytes(), b"table 139")
        self.assertEqual(json.loads((self.d / "main/a1/run.json").read_text())["table"], "b'table 135'")
        self.assertEqual(json.loads((self.d / "main/a2/run.json").read_text())["table"], "b'table 139'")
        self.assertTrue((self.d / "main/logs-table/make-table.out").exists())
        self.assertTrue((self.d / "main/logs-table/make-table139.out").exists())
        lines = (self.d / "srun-argv.txt").read_text().splitlines()
        self.assertEqual(len(lines), 4)
        self.assertTrue(all(" --gres=none " in f" {l} " for l in lines))
        rc, out, err = self.run_pass("repeat", "n2", "12")
        self.assertEqual(rc, 0, out + err)
        rep = json.loads((self.d / "repeat/c-repeat.json").read_text())
        self.assertTrue(rep["pass"])
        self.assertEqual(json.loads((self.d / "repeat/pilot-run.json").read_text())["table"]["TABLE139"]["from"],
                         "main pass")
        self.assertEqual(len((self.d / "srun-argv.txt").read_text().splitlines()), 6)   # no table step on repeat
        for p in ("main", "repeat"):
            after = json.loads((self.d / p / "pilot-run.json").read_text())["resolved_after"]
            self.assertEqual((after["pass"], after["changed"]), (True, {}), p)
            self.assertGreater(after["paths"], 0)

    def test_nersc_pymon_is_refused_by_the_gate_and_passes_once_the_launch_clears_it(self):
        # the director, 2026-12-11: KEEP the gate, which refused the first smoke's preflight on NERSC's login
        # environment, and CLEAR the variable: the launch's own unset text leaves an environment the gate passes
        a = types.SimpleNamespace(wrapper=self.w, producers=self.d / "pw/producers", refs=None, root=None, main_root=None)
        fence = [str(self.d / "fenced0")]
        with unittest.mock.patch.dict(os.environ, {"PYTHONPATH": "/opt/nersc/pymon"}):
            with self.assertRaisesRegex(rr.Refused, r"^the environment's PYTHONPATH entry /opt/nersc/pymon resolves to "
                                                    r"/opt/nersc/pymon, outside the declared roots \["):
                rr.check_launch_fence(a, fence)
        out = self.d / "env0"
        r = subprocess.run(["bash", "-c", mrl.unset_pythonpath(mrl.UNSET_LOGIN) + 'env -0 > "$1"', "_", str(out)], capture_output=True,
                           text=True, env=dict(os.environ, PYTHONPATH="/opt/nersc/pymon"))
        self.assertEqual((r.returncode, r.stdout), (0, f"PYTHONPATH removed {mrl.UNSET_LOGIN}: [/opt/nersc/pymon]\n"), r.stderr)
        cleared = dict(kv.split("=", 1) for kv in out.read_text().split("\0") if "=" in kv)
        self.assertNotIn("PYTHONPATH", cleared)
        with unittest.mock.patch.dict(os.environ, cleared, clear=True), contextlib.redirect_stdout(io.StringIO()):
            rr.check_launch_fence(a, fence)                           # passes

    def test_no_launch_directory_lies_on_or_contains_a_protected_path(self):
        # read 5 (2026-12-11, D1): checked right after the pinned fence is read
        for opt in ("wrapper", "producers", "root"):
            a = types.SimpleNamespace(wrapper=self.w, producers=self.d / "pw/producers", refs=None, root=None, main_root=None)
            d = self.d / "x" if opt == "root" else getattr(a, opt)
            setattr(a, opt, d)
            for entry in (str(d), str(d / "deep/p")):
                with self.assertRaisesRegex(rr.Refused, f"--{opt} .* lies on or contains a cov2d protected path"):
                    rr.check_launch_fence(a, [entry])
            rr.check_launch_fence(a, [str(self.d / "fenced0")])
        a = types.SimpleNamespace(wrapper=self.w, producers=self.d / "pw/producers", refs=None, root=None, main_root=None)
        fz = self.d / "fenced0"                                         # read 12 (D1): the environment's startup files
        (fz / "lib").mkdir(parents=True)
        pp = self.w / "pp"                                              # a PYTHONPATH directory in the wrapper
        (pp / "pkg").mkdir(parents=True)
        (self.w / "okfile").write_text("x")
        (pp / "pkg/ok.py").symlink_to(self.w / "okfile")               # a link inside a declared root is allowed
        for name, value in (("BASH_ENV", f"{fz}/env.sh"), ("ENV", str(fz)), ("PYTHONHOME", f"{fz}/lib"),
                            ("PYTHONUSERBASE", str(fz)), ("PYTHONPATH", f"{pp}:{fz}/lib")):
            with unittest.mock.patch.dict(os.environ, {name: value}):
                with self.assertRaisesRegex(rr.Refused, f"the environment's {name} .* on (or containing )?a cov2d protected path"):
                    rr.check_launch_fence(a, [str(fz)])
        cwd = os.getcwd()
        try:
            os.chdir(fz / "lib")
            with unittest.mock.patch.dict(os.environ, {"PYTHONPATH": f"{pp}:"}):  # an empty entry: the cwd
                with self.assertRaisesRegex(rr.Refused, r"the environment's PYTHONPATH entry \(empty\) resolves to .* on or containing"):
                    rr.check_launch_fence(a, [str(fz)])
        finally:
            os.chdir(cwd)
        for name, value in (("BASH_ENV", "$PWD/env.sh"), ("BASH_ENV", "env.sh"), ("ENV", f"{self.d}/`x`")):   # read 13
            with unittest.mock.patch.dict(os.environ, {name: value}):
                with self.assertRaisesRegex(rr.Refused, f"the environment's {name} .* is not a literal absolute path"):
                    rr.check_launch_fence(a, [str(fz)])
        with unittest.mock.patch.dict(os.environ, {"PYTHONPATH": str(self.d)}):   # read 13: an entry above the fence
            with self.assertRaisesRegex(rr.Refused, "PYTHONPATH entry .* on or containing a cov2d protected path"):
                rr.check_launch_fence(a, [str(fz)])
        for target in (fz / "lib/x.py", self.d):                        # read 13: a link below an entry, onto or above it
            (pp / "pkg/sitecustomize.py").symlink_to(target)
            with unittest.mock.patch.dict(os.environ, {"PYTHONPATH": str(pp)}):
                with self.assertRaisesRegex(rr.Refused, f"PYTHONPATH entry {pp}: its link {pp}/pkg/sitecustomize.py resolves"):
                    rr.check_launch_fence(a, [str(fz)])
            (pp / "pkg/sitecustomize.py").unlink()
        (pp / "sitecustomize").mkdir()                                  # read 14: a package whose __init__.py is a link
        (pp / "sitecustomize/__init__.py").symlink_to(fz / "lib/x.py")
        with unittest.mock.patch.dict(os.environ, {"PYTHONPATH": str(pp)}):
            with self.assertRaisesRegex(rr.Refused, f"its link {pp}/sitecustomize/__init__.py resolves"):
                rr.check_launch_fence(a, [str(fz)])
        (pp / "sitecustomize/__init__.py").unlink()
        (self.w / "via/deep").mkdir(parents=True)                       # read 15: a linked directory is walked too
        (self.w / "via/deep/m.py").symlink_to(fz / "lib/x.py")
        (pp / "linked").symlink_to(self.w / "via")
        (self.w / "via/loop").symlink_to(pp)                            # and a cycle of links ends
        with unittest.mock.patch.dict(os.environ, {"PYTHONPATH": str(pp)}):
            with self.assertRaisesRegex(rr.Refused, f"its link {self.w}/via/deep/m.py resolves"):
                rr.check_launch_fence(a, [str(fz)])
        (self.w / "via/deep/m.py").unlink()
        (pp / "sitecustomize/__init__.py").symlink_to(self.w / "okfile")
        rr.RESOLVED.clear()
        with unittest.mock.patch.dict(os.environ, {"PYTHONPATH": str(pp)}), contextlib.redirect_stdout(io.StringIO()) as out:
            rr.check_launch_fence(a, [str(fz)])                         # off the fence, links included: passes
        for q in (pp / "pkg/ok.py", pp / "sitecustomize/__init__.py", pp / "linked", self.w / "via/loop"):  # each receipted
            self.assertEqual(rr.RESOLVED[str(q)], os.path.realpath(q))
            self.assertIn(f"resolved environment: PYTHONPATH link {q} -> {os.path.realpath(q)}", out.getvalue())
        self.assertTrue(rr.holds("/", ["/a/b"]) and rr.holds("/a/", ["/a/b"]) and not rr.holds("/a", ["/ab"]))  # read 16
        (pp / "root").symlink_to("/")                                    # read 16: a link onto "/" holds the fence
        with unittest.mock.patch.dict(os.environ, {"PYTHONPATH": str(pp)}):
            with self.assertRaisesRegex(rr.Refused, f"its link {pp}/root resolves to /, on or containing"):
                rr.check_launch_fence(a, ["/nonexistent-fence/p"])
        (pp / "root").unlink()
        (pp / "out.py").symlink_to(self.d / "pw")                        # read 16: a link outside the declared roots
        with unittest.mock.patch.dict(os.environ, {"PYTHONPATH": str(pp)}):
            with self.assertRaisesRegex(rr.Refused, f"its link {pp}/out.py resolves to .*, outside the declared roots"):
                rr.check_launch_fence(a, [str(fz)])
        (pp / "out.py").unlink()
        (self.d / "elsewhere-pp").mkdir()                                # and an entry outside them
        with unittest.mock.patch.dict(os.environ, {"PYTHONPATH": str(self.d / "elsewhere-pp")}):
            with self.assertRaisesRegex(rr.Refused, "PYTHONPATH entry .*elsewhere-pp resolves to .*, outside the declared roots"):
                rr.check_launch_fence(a, [str(fz)])
        (self.w / "a/b/c/d").mkdir(parents=True)                       # read 17: normalized as CPython does, so a
        (self.w / "lnk").symlink_to(self.w / "a/b/c/d")                  # link then ".." is not followed back inside
        raw = f"{self.w}/lnk/../../../../pkgdir"
        self.assertEqual(os.path.realpath(raw), f"{os.path.realpath(self.w)}/pkgdir")   # the link's way: inside
        with unittest.mock.patch.dict(os.environ, {"PYTHONPATH": raw}):
            with self.assertRaisesRegex(rr.Refused, f"PYTHONPATH entry {re.escape(raw)} resolves to .*, outside the declared roots"):
                rr.check_launch_fence(a, [str(fz)])
        (self.w / "lnk2").symlink_to(self.w / "a/b")                    # read 18: the receipt holds the normalized
        raw = f"{self.w}/lnk2/.."                                        # entry, the one python searches, not where
        rr.RESOLVED.clear()                                              # the raw spelling resolves
        with unittest.mock.patch.dict(os.environ, {"PYTHONPATH": raw}), contextlib.redirect_stdout(io.StringIO()) as out:
            rr.check_launch_fence(a, [str(fz)])
        self.assertNotEqual(os.path.realpath(raw), os.path.realpath(self.w))
        self.assertIn(f"resolved environment: PYTHONPATH {self.w} -> {os.path.realpath(self.w)}", out.getvalue())
        self.assertNotIn(f"resolved environment: PYTHONPATH {raw} ", out.getvalue())
        (self.w / "lnk2").unlink()
        (self.w / "lnk").unlink()
        shutil.rmtree(self.w / "a")
        cwd = os.getcwd()
        try:
            os.chdir(fz / "lib")                                         # read 17: an empty value adds no entry, so
            with unittest.mock.patch.dict(os.environ, {"PYTHONPATH": ""}), contextlib.redirect_stdout(io.StringIO()):
                rr.check_launch_fence(a, [str(fz)])                      # the working directory is not checked
        finally:
            os.chdir(cwd)
        shutil.rmtree(pp)                                                # the wrapper as the later preflight walks it
        shutil.rmtree(self.w / "via")
        (self.w / "okfile").unlink()
        with unittest.mock.patch.object(sys, "path", [*sys.path, f"{fz}/lib"]):
            with self.assertRaisesRegex(rr.Refused, "the environment's sys.path .* on a cov2d protected path"):
                rr.check_launch_fence(a, [str(fz)])
        rr.RESOLVED.clear()
        with unittest.mock.patch.dict(os.environ, {"BASH_ENV": f"{self.d}/env.sh"}), \
                contextlib.redirect_stdout(io.StringIO()) as out:
            rr.check_launch_fence(a, [str(fz)])                         # off the fence: recorded and printed
        self.assertEqual(rr.RESOLVED[f"{self.d}/env.sh"], os.path.realpath(f"{self.d}/env.sh"))
        self.assertIn(f"resolved environment: BASH_ENV {self.d}/env.sh -> ", out.getvalue())
        self.assertIn("resolved environment: sys.path ", out.getvalue())
        for entry in ("bound.sha256", "repeat.jobid", "logs/x"):    # read 10 (D1): <PW>'s own files, beside deploy
            with self.assertRaisesRegex(rr.Refused, f"--launch directory {self.d}/pw lies on or contains"):
                rr.check_launch_fence(a, [str(self.d / "pw" / entry)])
        (self.d / "alias").symlink_to(self.d / "pw/producers")           # a protected path that is a link onto one
        with self.assertRaisesRegex(rr.Refused, "--producers .* lies on or contains"):
            rr.check_launch_fence(types.SimpleNamespace(wrapper=self.w, producers=self.d / "pw/producers", refs=None,
                                                        root=None, main_root=None), [str(self.d / "alias")])
        prods = os.path.realpath(self.d / "pw/producers")
        with unittest.mock.patch.object(rr, "fence_roots", lambda w, f: [prods + "/p"] + [f"/fenced{i}" for i in range(35)]):
            rc, out, err = self.run_pass("preflight", "n0", "0")
        self.assertEqual(rc, 2)
        self.assertIn(f"--producers {prods} lies on or contains a cov2d protected path", err)
        nowalk = unittest.mock.patch.object(rr, "walk_links", side_effect=AssertionError("listed before the fence check"))
        globbed, glob = [], Path.glob
        def spy(self_, pattern, *args, **kw):
            globbed.append(str(self_))
            return glob(self_, pattern, *args, **kw)
        with unittest.mock.patch.object(rr, "fence_roots", lambda w, f: [prods + "/p"] + [f"/fenced{i}" for i in range(35)]), \
                nowalk, unittest.mock.patch.object(Path, "glob", spy):  # read 7, 8 (D1): no tree is listed first
            rc, out, err = self.run_pass("preflight", "n0", "0")
        self.assertEqual(rc, 2)
        self.assertIn("lies on or contains a cov2d protected path", err)
        self.assertEqual(globbed, [])
        (self.w / "fence.json").rename(self.w / "fence-real.json")    # read 7 (D1): the fence file itself is no link
        (self.w / "fence.json").symlink_to(self.w / "fence-real.json")
        rc, out, err = self.run_pass("preflight", "n0", "0")
        self.assertEqual(rc, 2)
        self.assertIn(f"{self.w}/fence.json is a link", err)

    def test_the_launch_directories_are_checked_before_any_read(self):
        # closure read 3 (2026-12-11, D1): the wrapper, the producers and the tables cannot approve themselves
        never = unittest.mock.patch.object(rr, "load_tables", side_effect=AssertionError("read before authorized"))
        with unittest.mock.patch.object(rr, "SCRATCH", str(self.d / "nowhere")), never:
            rc, out, err = self.run_pass("preflight", "n0", "0")
        self.assertEqual(rc, 2)
        self.assertIn(f"--wrapper {self.w} resolves to", err)
        self.assertIn("not to its own place in the scratch tree", err)
        p = self.d / "pw/producers" / f"producer-{self.commit}"
        p.rename(self.d / "prod-real")
        p.symlink_to(self.d / "prod-real")
        with unittest.mock.patch.object(rr, "check_inputs", side_effect=AssertionError("read before the walk")):
            rc, out, err = self.run_pass("preflight", "n0", "0")      # read 8: checked in walk_launch, after the fence
        self.assertEqual(rc, 2)
        self.assertIn("is a link, not a directory, or outside", err)
        p.unlink()
        (self.d / "prod-real").rename(p)
        path, _, digest = self.tables.rpartition(":")
        shutil.copy(path, self.d / "t-out.json")
        with never:
            rc, out, err = self.run_pass("preflight", "n0", "0", tables=f"{self.d / 't-out.json'}:{digest}")
        self.assertEqual(rc, 2)
        self.assertIn("outside the wrapper", err)
        (self.w / "sub").mkdir()                                      # read 4 (D1): a link in the deploy
        (self.w / "sub/out.json").symlink_to(self.d / "t-out.json")
        no_input = unittest.mock.patch.object(rr, "check_inputs", side_effect=AssertionError("read before the walk"))
        with no_input:                                                # read 7: the walk runs after the fence check
            rc, out, err = self.run_pass("preflight", "n0", "0")
        self.assertEqual(rc, 2)
        self.assertIn(f"the deploy's link {self.w}/sub/out.json resolves to {self.d}/t-out.json", err)
        (self.w / "sub/out.json").unlink()
        (self.w / "sub/in.json").symlink_to(self.w / "fence.json")
        rc, out, err = self.run_pass("preflight", "n0", "0")
        self.assertEqual(rc, 0, out + err)
        self.assertIn("resolved launch: 1 links in the deploy and the producer clones, all inside", out)
        self.assertIn(f"resolved the deploy: link {self.w}/sub/in.json -> {self.w}/fence.json", out)   # read 5: inventory
        self.assertIn(f"every deploy file resolves to {self.w}/<its path>, or through a link listed above", out)

    def test_a_link_retargeted_during_a_pass_fails_it(self):
        # closure read 3 (2026-12-11, D4): the recheck at the pass's end sees a read whose link moved
        (self.root_in / "real.npz").write_bytes(b"in")
        (self.root_in / "copy.npz").write_bytes(b"in")
        (self.root_in / "in.npz").unlink()
        (self.root_in / "in.npz").symlink_to(self.root_in / "real.npz")
        with unittest.mock.patch.dict(os.environ, {"T_RETARGET": f"{self.root_in / 'in.npz'}:{self.root_in / 'copy.npz'}"}):
            rc, out, err = self.run_pass("main", "n1", "11")
        self.assertEqual(rc, 3, out + err)
        self.assertIn("resolved paths changed during the pass", err)
        after = json.loads((self.d / "main/pilot-run.json").read_text())["resolved_after"]
        self.assertFalse(after["pass"])
        self.assertEqual(after["changed"][str(self.root_in / "in.npz")],
                         [str(self.root_in / "real.npz"), str(self.root_in / "copy.npz")])

    def test_the_repeat_launches_the_table_it_checked(self):
        # closure read 3, reads 4 and 5 (2026-12-11, D9, A7): the members read the resolved path check_main_table
        # hashed. main/table/table139.npz is a link to real139.npz beside it (allowed: it resolves inside main/table),
        # so the declared and the resolved spelling differ on every host.
        self.assertEqual(self.run_pass("main", "n1", "11")[0], 0)
        t = self.d / "main/table/table139.npz"
        t.rename(self.d / "main/table/real139.npz")
        t.symlink_to(self.d / "main/table/real139.npz")
        rr.RESOLVED.clear()                                           # each pass is its own process on the node
        rc, out, err = self.run_pass("repeat", "n2", "12")
        self.assertEqual(rc, 0, out + err)
        rec = json.loads((self.d / "repeat/pilot-run.json").read_text())["table"]["TABLE139"]
        self.assertEqual((rec["path"], rec["resolved"]), (str(t), str(self.d / "main/table/real139.npz")))
        lines = (self.d / "srun-argv.txt").read_text().splitlines()[4:]
        self.assertTrue(any(f"--table {self.d}/main/table/real139.npz " in f"{l} " for l in lines), lines)
        self.assertFalse(any(f"--table {t} " in f"{l} " for l in lines), lines)

    def test_the_repeat_refuses_a_main_pass_that_did_not_pass(self):
        # read 4 (2026-12-11, A3): a failed main never feeds a passing repeat
        self.assertEqual(self.run_pass("main", "n1", "11")[0], 0)
        rec_path = self.d / "main/pilot-run.json"
        good = rec_path.read_text()
        for change in ({"pass_all": False}, {"resolved_after": {"pass": False}}, {"resolved_after": None}):
            rec_path.write_text(json.dumps({**json.loads(good), **change}))
            rc, out, err = self.run_pass("repeat", "n2", "12")
            self.assertEqual(rc, 2, change)
            self.assertIn("the main pass's record is not a PASS", err)
        rec_path.write_text(good)
        rec_path.rename(self.d / "elsewhere.json")                     # read 4 (A4): the record itself is no link
        rec_path.symlink_to(self.d / "elsewhere.json")
        rc, out, err = self.run_pass("repeat", "n2", "12")
        self.assertEqual(rc, 2)
        self.assertIn(f"{rec_path} is a link", err)

    def test_the_repeat_compares_only_files_inside_the_passes(self):
        # read 4 (2026-12-11, A4): a main-pass product that is a link to a same-byte copy elsewhere fails C-REPEAT
        self.assertEqual(self.run_pass("main", "n1", "11")[0], 0)
        f = self.d / "main/a1/product/ensemble-columns/p.w.npz"      # read 6: a link to a sibling, inside a1
        f.rename(f.with_name("p.w.real"))
        f.symlink_to(f.with_name("p.w.real"))
        rc, out, err = self.run_pass("repeat", "n2", "12")
        self.assertEqual(rc, 3, out + err)
        rep = json.loads((self.d / "repeat/c-repeat.json").read_text())["attempts"]["a1"]
        self.assertFalse(rep["pass"])
        self.assertIn(f"{f} is a link", rep["error"])
        self.assertTrue(json.loads((self.d / "repeat/c-repeat.json").read_text())["attempts"]["a2"]["pass"])

    def test_the_repeat_refuses_a_redirected_attempt_directory(self):
        # read 5 (2026-12-11, A4): main/a1 redirected to a same-byte copy may not become its own comparison base
        self.assertEqual(self.run_pass("main", "n1", "11")[0], 0)
        shutil.copytree(self.d / "main/a1", self.d / "copy-a1", symlinks=True)
        shutil.rmtree(self.d / "main/a1")
        (self.d / "main/a1").symlink_to(self.d / "copy-a1")
        rc, out, err = self.run_pass("repeat", "n2", "12")
        self.assertEqual(rc, 3, out + err)
        rows = json.loads((self.d / "repeat/c-repeat.json").read_text())["attempts"]
        self.assertFalse(rows["a1"]["pass"])
        self.assertIn(f"the attempt directory {self.d}/main/a1 is not a directory at its own place", rows["a1"]["error"])
        self.assertTrue(rows["a2"]["pass"])
        self.assertEqual(rows["a2"]["resolved"]["dirs"], [str(self.d / "main/a2"), str(self.d / "repeat/a2")])
        rel = "product/ensemble-union/p.union.npz"
        self.assertEqual(rows["a2"]["resolved"]["files"][rel], [str(self.d / "main/a2" / rel), str(self.d / "repeat/a2" / rel)])
        self.assertIn("product/p.npz", rows["a2"]["resolved"]["files"])

    def test_an_attempt_directory_is_a_directory_at_its_place_off_tape(self):
        # read 5 (2026-12-11, A4): each of check_attempt_dir's three conditions alone
        base = self.d / "main"
        for name in ("a1", "b1", ".tape"):
            (base / name).mkdir(parents=True)
        self.assertEqual(rr.check_attempt_dir(base / "a1", base), str(base / "a1"))
        (base / "f1").write_text("x")
        (base / "l1").symlink_to(base / "b1")                         # a link to a real directory beside it
        for name in ("f1", "l1", ".tape", "missing"):
            with self.assertRaisesRegex(rr.Refused, "is not a directory at its own place"):
                rr.check_attempt_dir(base / name, base)

    def test_the_repeat_refuses_a_main_root_holding_a_protected_path(self):
        # read 5 (2026-12-11, A4, D1): the attempt directories lie inside --main-root and --root, which the launch
        # check keeps off the fence, so a protected attempt directory refuses the whole pass before any read
        self.assertEqual(self.run_pass("main", "n1", "11")[0], 0)
        real = os.path.realpath(self.d / "main/a1")
        with unittest.mock.patch.object(rr, "fence_roots", lambda w, f: [real] + [f"/fenced{i}" for i in range(35)]):
            rc, out, err = self.run_pass("repeat", "n2", "12")
        self.assertEqual(rc, 2, out + err)
        self.assertIn(f"--main-root {os.path.realpath(self.d / 'main')} lies on or contains a cov2d protected path", err)
        self.assertFalse((self.d / "repeat/c-repeat.json").exists())

    def test_the_repeat_compares_only_products_inside_the_passes(self):
        # read 5 (2026-12-11, A4): the products branch locates its files as the bitwise branch does
        self.assertEqual(self.run_pass("main", "n1", "11")[0], 0)
        f = self.d / "main/a1/product/p.npz"                          # read 6: a link to a sibling, inside a1
        f.rename(f.with_name("p.real"))
        f.symlink_to(f.with_name("p.real"))
        rc, out, err = self.run_pass("repeat", "n2", "12")
        self.assertEqual(rc, 3, out + err)
        rep = json.loads((self.d / "repeat/c-repeat.json").read_text())["attempts"]["a1"]
        self.assertIn(f"{f} is a link", rep["error"])
        self.assertNotIn("products", rep)

    def test_the_repeat_globs_no_link_that_leaves_an_attempt_directory(self):
        # read 6 (2026-12-11, A4): main/a1/product as a link out of a1 refuses at the walk, before any glob in it
        self.assertEqual(self.run_pass("main", "n1", "11")[0], 0)
        prod = self.d / "main/a1/product"
        prod.rename(self.d / "outside-product")
        prod.symlink_to(self.d / "outside-product")
        rc, out, err = self.run_pass("repeat", "n2", "12")
        self.assertEqual(rc, 3, out + err)
        rows = json.loads((self.d / "repeat/c-repeat.json").read_text())["attempts"]
        self.assertIn(f"the attempt directory's link {prod} resolves to {self.d}/outside-product", rows["a1"]["error"])
        self.assertTrue(rows["a2"]["pass"])
        # read 7 (A4): the walk runs before any glob in a1 (observed), and walks .git too
        prod.unlink()
        (self.d / "outside-product").rename(prod)
        shutil.rmtree(self.d / "repeat")
        (self.d / "main/a1/.git").mkdir()
        (self.d / "main/a1/.git/cols").symlink_to(self.d / "outside-product-2", target_is_directory=True)
        (self.d / "outside-product-2").mkdir()
        globbed, glob = [], Path.glob
        def spy(self_, pattern, *args, **kw):
            globbed.append(str(self_))
            return glob(self_, pattern, *args, **kw)
        with unittest.mock.patch.object(Path, "glob", spy):
            rc, out, err = self.run_pass("repeat", "n2", "12")
        self.assertEqual(rc, 3, out + err)
        rows = json.loads((self.d / "repeat/c-repeat.json").read_text())["attempts"]
        self.assertIn(f"the attempt directory's link {self.d}/main/a1/.git/cols resolves to", rows["a1"]["error"])
        self.assertFalse([g for g in globbed if g.startswith(str(self.d / "main/a1"))], globbed)
        self.assertIn(str(self.d / "main/a2"), globbed)

    def test_the_receipt_names_every_resolved_path(self):
        # read 6 (2026-12-11, D9): resolved_after holds the whole map, the main record and tables included (C-REPEAT,
        # which runs after it, records its own directories and files in c-repeat.json)
        self.assertEqual(self.run_pass("main", "n1", "11")[0], 0)
        got = json.loads((self.d / "main/pilot-run.json").read_text())["resolved_after"]["resolved"]
        self.assertEqual(got[str(self.root_in / "in.npz")], str(self.root_in / "in.npz"))
        self.assertEqual(self.run_pass("repeat", "n2", "12")[0], 0)
        got = json.loads((self.d / "repeat/pilot-run.json").read_text())["resolved_after"]["resolved"]
        for p in ("main/pilot-run.json", "main/table/table.npz", "main/table/table139.npz"):
            self.assertEqual(got[str(self.d / p)], str(self.d / p), p)
        rows = json.loads((self.d / "repeat/c-repeat.json").read_text())["attempts"]
        self.assertEqual(rows["a1"]["resolved"]["dirs"], [str(self.d / "main/a1"), str(self.d / "repeat/a1")])

    def test_a_link_in_a_producer_clone_may_not_leave_it(self):
        # read 6 (2026-12-11, D1): the preflight hashes producer code files; none may be a link out of its clone
        prod = self.d / "pw/producers" / f"producer-{self.commit}"
        (prod / "g.py").symlink_to(prod / "f.py")                     # inside the clone: allowed, inventoried
        rc, out, err = self.run_pass("preflight", "n0", "0")
        self.assertEqual(rc, 0, out + err)
        self.assertIn(f"resolved the producer clone: link {prod}/g.py -> {prod}/f.py", out)
        (prod / "g.py").unlink()
        (prod / "f.py").rename(self.d / "f-elsewhere.py")
        (prod / "f.py").symlink_to(self.d / "f-elsewhere.py")
        no_input = unittest.mock.patch.object(rr, "check_inputs", side_effect=AssertionError("read before the walk"))
        with no_input:
            rc, out, err = self.run_pass("preflight", "n0", "0")
        self.assertEqual(rc, 2)
        self.assertIn(f"the producer clone's link {prod}/f.py resolves to {self.d}/f-elsewhere.py", err)

    def test_the_repeat_refuses_a_main_table_on_tape_and_sees_its_bytes_change(self):
        # read 4 (2026-12-11, A4, D9): a table resolving onto .tape; a table whose bytes change during the repeat
        self.assertEqual(self.run_pass("main", "n1", "11")[0], 0)
        t = self.d / "main/table/table139.npz"
        good = t.read_bytes()
        (self.d / "main/table/.tape").mkdir()
        (self.d / "main/table/.tape/t.npz").write_bytes(good)
        t.unlink()
        t.symlink_to(self.d / "main/table/.tape/t.npz")
        rc, out, err = self.run_pass("repeat", "n2", "12")
        self.assertEqual(rc, 2)
        self.assertIn("onto the fence or .tape", err)
        t.unlink()
        t.write_bytes(good)
        with unittest.mock.patch.dict(os.environ, {"T_SCRIBBLE": str(self.d / "main/table/table.npz")}):
            rc, out, err = self.run_pass("repeat", "n2", "12")
        self.assertEqual(rc, 3, out + err)
        after = json.loads((self.d / "repeat/pilot-run.json").read_text())["resolved_after"]
        self.assertEqual(after["changed"], {str(self.d / "main/table/table.npz"): "its bytes changed during the pass"})

    def test_the_preflight_ends_with_the_recheck(self):
        # read 4 (2026-12-11, A1): the login's preflight refuses if a resolved target moved while it ran
        with unittest.mock.patch.object(rr, "recheck_resolved", return_value={"/x": ["/a", "/b"]}):
            rc, out, err = self.run_pass("preflight", "n0", "0")
        self.assertEqual(rc, 2)
        self.assertIn("resolved paths changed during the preflight", err)

    def test_the_repeat_refuses_a_main_table_directory_that_is_a_link(self):
        # closure read 3 (2026-12-11, D9): MAIN_ROOT/table itself may not be redirected
        self.assertEqual(self.run_pass("main", "n1", "11")[0], 0)
        (self.d / "main/table").rename(self.d / "tables-elsewhere")
        (self.d / "main/table").symlink_to(self.d / "tables-elsewhere")
        rc, out, err = self.run_pass("repeat", "n2", "12")
        self.assertEqual(rc, 2)
        self.assertIn("the main pass's table directory resolves to", err)

    def test_the_repeat_refuses_a_changed_main_table(self):
        self.assertEqual(self.run_pass("main", "n1", "11")[0], 0)
        (self.d / "main/table/table139.npz").write_bytes(b"table 139 changed")
        rc, out, err = self.run_pass("repeat", "n2", "12")
        self.assertEqual(rc, 2)
        self.assertIn("the main pass's table TABLE139 is not the one its record names", err)

    def test_the_repeat_resolves_a_main_table_inside_main_table(self):
        # second read 2 (2026-12-11): a same-byte copy outside main/table may not become the members' table
        self.assertEqual(self.run_pass("main", "n1", "11")[0], 0)
        t = self.d / "main/table/table139.npz"
        (self.d / "copy.npz").write_bytes(t.read_bytes())
        t.unlink()
        t.symlink_to(self.d / "copy.npz")
        rc, out, err = self.run_pass("repeat", "n2", "12")
        self.assertEqual(rc, 2)
        self.assertIn("resolves to", err)
        self.assertIn("outside", err)
        self.assertFalse((self.d / "repeat/c-repeat.json").exists())

    def test_the_preflight_refuses_a_changed_or_escaping_input(self):
        (self.root_in / "in.npz").write_bytes(b"changed")
        rc, out, err = self.run_pass("preflight", "n0", "0")
        self.assertEqual(rc, 2)
        self.assertIn("not its pin", err)
        (self.root_in / "in.npz").unlink()
        (self.d / "elsewhere.npz").write_bytes(b"in")
        (self.root_in / "in.npz").symlink_to(self.d / "elsewhere.npz")
        rr._HASHED.clear()
        rc, out, err = self.run_pass("preflight", "n0", "0")
        self.assertEqual(rc, 2)
        self.assertIn("outside its declared roots", err)
        self.assertFalse((self.d / "main").exists())

    def test_a_table_steps_reads_are_resolved_and_checked(self):
        # second read 1 (2026-12-11): in the smoke no member reads the 135 inputs its 135 table step reads
        rc, out, err = self.run_pass("preflight", "n0", "0")
        self.assertEqual(rc, 0, out + err)
        self.assertIn(f"resolved make-table: {self.root_in}/bk.npz -> {self.root_in}/bk.npz", out)
        self.assertIn(f"resolved make-table139: {self.root_in}/in.npz -> {self.root_in}/in.npz", out)
        doc = json.loads(Path(self.tables.rpartition(":")[0]).read_text())
        (self.d / "out.npz").write_bytes(b"bk")
        (self.root_in / "sub").mkdir()
        (self.root_in / "sub/bk.npz").write_bytes(b"bk")
        (self.root_in / "link.npz").symlink_to(self.d / "out.npz")
        for path, row, said in ((self.root_in / "bk.npz", dict(self.bk_row, size=3), "not the receipted file"),
                                (self.root_in / "link.npz", self.bk_row, "outside its declared roots")):
            bad = copy.deepcopy(doc)
            bad["tables"][0]["reads_receipted"] = {str(path): row}
            rc, out, err = self.run_pass("preflight", "n0", "0", tables=self.write_tables(bad))
            self.assertEqual(rc, 2, said)
            self.assertIn(f"make-table: ", err)
            self.assertIn(said, err)
            self.assertNotIn("preflight: 2 attempts", out)
        # a fence entry that links into the roots: the root itself refuses, as the wrapper's would (read 4, A1)
        (self.d / "fenced3").symlink_to(self.root_in / "sub")
        rc, out, err = self.run_pass("preflight", "n0", "0")
        self.assertEqual(rc, 2)
        self.assertIn(f"the root {self.root_in} ({self.root_in}) lies on or contains a cov2d protected path", err)

    def test_a_members_receipted_read_is_resolved_before_its_lstat(self):
        # second read 1 (2026-12-11): resolve and fence first, so a link off the roots is refused before it is stat'ed
        doc = json.loads(Path(self.tables.rpartition(":")[0]).read_text())
        (self.d / "out.npz").write_bytes(b"other bytes")
        (self.root_in / "esc.npz").symlink_to(self.d / "out.npz")
        doc["attempts"][0]["reads_receipted"] = {str(self.root_in / "esc.npz"): {"size": 1, "mtime_ns": 1}}
        rc, out, err = self.run_pass("preflight", "n0", "0", tables=self.write_tables(doc))
        self.assertEqual(rc, 2)
        self.assertIn("a1: ", err)
        self.assertIn("outside its declared roots", err)

    def test_an_argv_read_that_is_not_declared_is_refused(self):
        argv = self.w / "argv.json"
        argv.write_text(json.dumps(["--npz", str(self.root_in / "in.npz"), "--bkg", str(self.root_in / "bk.npz")]))
        att = {"attempt": "x", "cmd": ["{W}/w.py", "--argv-json", "{W}/argv.json", "--input-root", str(self.root_in)],
               "reads_hashed": {str(self.root_in / "in.npz"): sha(b"in")}, "definition": "135"}
        fence = [f"{self.d}/fenced{i}" for i in range(36)]
        with self.assertRaisesRegex(rr.Refused, "its argv reads .*bk.npz.*which it does not declare"):
            rr.check_resolved(att, {}, fence, {"W": self.w})
        argv.write_text(json.dumps(["--npz", str(self.root_in / "in.npz"), f"--bkg={self.root_in / 'bk.npz'}"]))
        with self.assertRaisesRegex(rr.Refused, "its argv reads .*bk.npz.*which it does not declare"):
            rr.check_resolved(att, {}, fence, {"W": self.w})
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(rr.check_resolved(att, {"b": str(self.root_in / "bk.npz")}, fence, {"W": self.w}), 1)
        # closure read 3 (2026-12-11, D2): on definition 139 every argv read is a PINNED read; no definition refuses
        with self.assertRaisesRegex(rr.Refused, "definition-139 argv reads .*bk.npz.* with no sha256 pin"):
            rr.check_resolved({**att, "definition": "139"}, {"b": str(self.root_in / "bk.npz")}, fence, {"W": self.w})
        with self.assertRaisesRegex(rr.Refused, "names no definition"):
            rr.check_resolved({**att, "definition": None}, {"b": str(self.root_in / "bk.npz")}, fence, {"W": self.w})
        with contextlib.redirect_stdout(io.StringIO()):
            pinned = {**att, "definition": "139", "reads_hashed": {**att["reads_hashed"],
                                                                   str(self.root_in / "bk.npz"): sha(b"bk")}}
            self.assertEqual(rr.check_resolved(pinned, {}, fence, {"W": self.w}), 2)

    def test_table_steps_are_checked(self):
        doc = json.loads(Path(self.tables.rpartition(":")[0]).read_text())
        for change, said in ((lambda d: d["tables"][1].update(key="TABLE"), "distinct keys"),
                             (lambda d: d["tables"][1].update(key="TABLEX"), "distinct keys"),
                             (lambda d: d["tables"][1].update(path="table/table.npz"), "share a path"),
                             (lambda d: d["tables"].pop(), "that no table step makes"),
                             (lambda d: d.update(tables=None), "carry a table entry")):
            bad = copy.deepcopy(doc)
            change(bad)
            rc, out, err = self.run_pass("preflight", "n0", "0", tables=self.write_tables(bad))
            self.assertEqual(rc, 2, said)
            self.assertIn(said, err)

    def test_a_placeholder_with_digits_must_be_filled(self):
        with self.assertRaisesRegex(rr.Refused, "unfilled placeholder"):
            rr.fill(["{TABLE139}"], {"TABLE": "/t"})

    def test_packing_check_reads_these_tables(self):
        self.assertEqual(cpk.waves([HERE / "tables/refree-members.json"]), {a: 1 for a in mrl.MEMBERS})
        self.assertEqual(cpk.waves([HERE / "tables/smoke-members.json"]), {"r1": 1, "r3": 1})


class Login(unittest.TestCase):
    M = "c" * 40

    def setUp(self):
        self.d = Path(tempfile.mkdtemp(prefix="refree-login-"))
        src = (HERE / "login_refree.sh").read_text()
        src = src.replace("P=/pscratch/sd/j/josephrb\n", f"P={self.d}/ps\n", 1)
        src = src.replace("PYL=/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3", f"PYL={self.d}/bin/fakepy", 1)
        self.script = self.d / "login.sh"
        self.script.write_text(src)
        (self.d / "ps").mkdir()
        self.log = self.d / "calls.log"
        self.clone_src = self.d / "src"
        self.clone_src.mkdir()
        for _, r in sums_rows(src):
            (self.clone_src / r).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(REPO / r, self.clone_src / r)
        log = self.log
        fake_bin(self.d, "git", f'''echo "git $*" >> {log}
if [ "$1" = clone ]; then [ -z "${{GIT_DIR+x}}" ] || {{ echo "fake git: the clone inherits GIT_DIR=$GIT_DIR" >&2; exit 9; }}; dst=${{@: -1}}; case "$dst" in /*) ;; *) echo "fake git: relative clone dst $dst" >&2; exit 9 ;; esac; mkdir -p "$dst"; (cd {self.clone_src} && tar cf - .) | (cd "$dst" && tar xf -); exit 0; fi
dir=$2; shift 2
case "$1" in
  checkout) echo "$4" > "$dir/.head" ;;
  rev-parse) if [ -f "$dir/.head" ]; then cat "$dir/.head"; else basename "$dir" | sed s/producer-//; fi ;;
  status) ;;
  worktree) mkdir -p "$5" ;;
esac''')
        fake_bin(self.d, "squeue", f'echo "squeue $*" >> {log}; [ -n "${{T_QUEUED:-}}" ] && echo "1 $T_QUEUED R 1:00 1"; exit 0')
        fake_bin(self.d, "sacct", f'echo "sacct $*" >> {log}; exit 0')
        fake_bin(self.d, "iris", 'echo "m3246_g x y 100 1000"')
        fake_bin(self.d, "lfs", 'echo "/pscratch 1000 21474836480 32212254720 - 1 0 0 -"')
        fake_bin(self.d, "sbatch", f'''echo "sbatch $*" >> {log}
case "$*" in *_main*) echo 101;; *) echo 102;; esac''')
        fake_bin(self.d, "scontrol", f'''echo "scontrol $*" >> {log}
[ "$1" = show ] && echo "JobId=$3 TimeLimit=${{T_TL}} JobState=PENDING"; exit 0''')
        fake_bin(self.d, "scancel", f'echo "scancel $*" >> {log}')
        fake_bin(self.d, "hostname", "echo login01")
        fake_bin(self.d, "fakepy", f'''[ -n "${{PYTHONPATH+x}}" ] && echo "PYTHONPATH-SEEN [$PYTHONPATH] $*" >> {log}
case "$*" in
  *check_roots_refree.py*) echo "inputroots $*" >> {log} ;;
  *run_refree.py*) echo "preflight $*" >> {log}; [ -n "${{T_PREFLIGHT_FAIL:-}}" ] && exit 2; exit 0 ;;
  *run_pilot_c.py*|*run_pilot.py*|*check_input_roots.py*) echo "WRONG-DRIVER $*" >> {log}; exit 9 ;;
  *pilot_refs.py*) echo "refs $*" >> {log}; exit 9 ;;
esac
exec {sys.executable} "$@"''')

    def tearDown(self):
        shutil.rmtree(self.d)

    def go(self, mode, **env):
        tl = {"submit": mrl.TL_SUBMIT, "smoke": mrl.TL_SMOKE}.get(mode, "x")
        e = dict(os.environ, PATH=f"{self.d}/bin:/usr/bin:/bin:/sbin", T_TL=tl, GIT_DIR="/nonexistent-inherited",
                 **env)                          # read 16: an inherited GIT_* variable, which the clone must not see
        return subprocess.run(["bash", str(self.script), self.M, mode], capture_output=True, text=True, env=e,
                              timeout=180)

    def calls(self):
        return self.log.read_text() if self.log.exists() else ""

    def test_submit(self):
        r = self.go("submit")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("SUBMITTED mode=submit main=101 repeat=102", r.stdout)
        self.assertIn("input roots: 6 ensemble_data entries", r.stdout)
        sb = [l for l in self.calls().splitlines() if l.startswith("sbatch")]
        self.assertEqual(len(sb), 2)
        self.assertIn(f"-A m3246_g -q regular -C gpu --gpus-per-node=4 -N 1 --exclusive --no-requeue -t {mrl.TL_SUBMIT}",
                      sb[0])
        self.assertIn("--hold", sb[0])
        self.assertIn(f"-J {mrl.J_SUBMIT}_main", sb[0])
        self.assertIn("--dependency=afterany:101", sb[1])
        self.assertIn(f"{self.d}/ps/{mrl.PW_SUBMIT}/job/sbatch_refree.sh", sb[0])
        self.assertIn(f" main {mrl.ROSTER_SUBMIT} ", sb[0])
        self.assertIn(f"{REL}/tables/refree-members.json:", sb[0])
        calls = self.calls()
        self.assertIn(f"preflight -I -B {self.d}/ps/{mrl.PW_SUBMIT}/deploy/wrapper/{REL}/run_refree.py", calls)
        self.assertLess(calls.index("inputroots"), calls.index("preflight"))
        self.assertLess(calls.index("preflight"), calls.index("sbatch"))
        self.assertNotIn("WRONG-DRIVER", calls)
        self.assertNotIn("\nrefs ", "\n" + calls)                      # no tape-reference step
        self.assertNotRegex(r.stdout, r"(?m)^flux [0-9a-f]{64}$")
        job = (self.d / "ps" / mrl.PW_SUBMIT / "job/sbatch_refree.sh").read_text()
        self.assertEqual(job, (HERE / "sbatch_refree.sh").read_text())

    def test_smoke(self):
        r = self.go("smoke")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("input roots: 4 ensemble_data entries", r.stdout)     # two table steps, r1, r3
        sb = [l for l in self.calls().splitlines() if l.startswith("sbatch")]
        self.assertIn(f"-A m3246_g -q debug -C gpu --gpus-per-node=4 -N 1 --exclusive --no-requeue -t {mrl.TL_SMOKE}",
                      sb[0])
        self.assertIn(f"-J {mrl.J_SMOKE}_main", sb[0])
        self.assertIn(f" main {mrl.ROSTER_SMOKE} ", sb[0])
        self.assertIn(f"{REL}/tables/smoke-members.json:", sb[0])
        self.assertFalse((self.d / "ps" / mrl.PW_SUBMIT).exists())

    def test_other_mode_queued_jobs_and_a_failed_preflight(self):
        r = self.go("regular")
        self.assertEqual(r.returncode, 2)
        for queued in ("enspilotc_main", "ensrefree_main", "ensrefrees_repeat"):
            r = self.go("submit", T_QUEUED=queued)
            self.assertEqual(r.returncode, 2, queued)
            self.assertIn("an enspilot* or ensrefree* job is queued", r.stdout)
        r = self.go("smoke", T_PREFLIGHT_FAIL="1")
        self.assertEqual(r.returncode, 2)
        self.assertIn("STOP the preflight", r.stdout)
        self.assertNotIn("sbatch", self.calls())

    def test_nersc_pymon_on_pythonpath_is_removed_before_every_python(self):
        # the director, 2026-12-11: the first smoke STOPped at its preflight on NERSC's PYTHONPATH=/opt/nersc/pymon;
        # the login clears the variable, prints what it removed, and every python it starts runs without it
        fake = self.d / "bin/fakepy"                                     # control: the fake sees a planted value
        subprocess.run([str(fake), "x/run_refree.py"], env=dict(os.environ, PYTHONPATH="/control"), check=True)
        self.assertIn("PYTHONPATH-SEEN [/control]", self.calls())
        self.log.unlink()
        r = self.go("smoke", PYTHONPATH="/opt/nersc/pymon")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn(f"PYTHONPATH removed {mrl.UNSET_LOGIN}: [/opt/nersc/pymon]\n", r.stdout)
        self.assertIn(f"SUBMITTED mode=smoke", r.stdout)
        calls = self.calls()
        self.assertIn("inputroots ", calls)
        self.assertIn("preflight ", calls)
        self.assertNotIn("PYTHONPATH-SEEN", calls)
        self.assertLess(r.stdout.index("PYTHONPATH removed"), r.stdout.index("input roots:"))
        env = dict(os.environ, PATH=f"{self.d}/bin:/usr/bin:/bin:/sbin", T_TL=mrl.TL_SMOKE)
        env.pop("PYTHONPATH", None)
        shutil.rmtree(self.d / "ps" / mrl.PW_SMOKE)
        r = subprocess.run(["bash", str(self.script), self.M, "smoke"], capture_output=True, text=True, env=env, timeout=180)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn(f"PYTHONPATH removed {mrl.UNSET_LOGIN}: none\n", r.stdout)

    def test_a_stale_inner_pin_stops_before_sbatch(self):
        (self.clone_src / "nd-unfolding/ensemble/ensemble_data.py").write_bytes(b"# another revision\n")
        r = self.go("smoke")
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn("STOP bound blobs differ", r.stdout)
        self.assertNotIn("sbatch", self.calls())


class Launcher(unittest.TestCase):
    M = "d" * 40

    def setUp(self):
        self.d = Path(fts.mkdtemp("refree-conn-")).resolve()
        fts.fleet_checkout(self.d)
        self.pkg = self.d / "pkg"
        self.pkg.mkdir()
        for f in ("login_refree.sh", "fetch_refree.sh"):
            shutil.copy(HERE / f, self.pkg / f)
        src = (HERE / "connect_refree.sh").read_text()
        b0, b1 = src.index("# --- environment-bound constants"), src.index("# --- end of the block")
        blk = src[b0:b1]
        for k, v in dict(SSH=f"{self.d}/bin/ssh", PMSET=f"{self.d}/bin/pmset", LOCK=f"{self.d}/window.lock",
                         CERT=f"{self.d}/cert.pub", OUTROOT=f"{self.d}/out", CAFF='""', GIT=f"{self.d}/bin/git",
                         SNAPROOT=f"{self.d}/priv/snap", REPOROOT=f"{self.d}/repo").items():
            blk, n = re.subn(rf"^{k}=.*$", lambda m: f"{k}={v}", blk, flags=re.M)
            assert n == 1, k
        src = src[:b0] + blk + src[b1:]
        (self.pkg / "connect_refree.sh").write_text(src)
        self.sha = sha(src.encode())
        (self.d / "priv").mkdir(mode=0o700)
        for sub_ in ("tables", "rosters", "inputs"):
            shutil.copytree(HERE / sub_, self.d / "repo" / REL / sub_)
        (self.d / "window.lock").write_text("token=ACK-COV2D-T1\n")
        fake_bin(self.d, "pmset", "echo \"Now drawing from 'AC Power'\"")
        fake_bin(self.d, "ssh-keygen", 'echo "        Valid: from 2026-01-01T00:00:00 to $(TZ=UTC date -v+20000S +%Y-%m-%dT%H:%M:%S 2>/dev/null || TZ=UTC /bin/date -u -d @$(( $(/bin/date +%s) + 20000 )) +%Y-%m-%dT%H:%M:%S)"')
        fake_bin(self.d, "ssh", f'printf "%s\\n" "$*" >> {self.d}/ssh.log; cat > {self.d}/stdin; exit 0')
        fake_bin(self.d, "git", f'''[ "$1" = -C ] && shift 2
case "$1 $2" in
  "cat-file -t") [ "$3" = {self.M} ] && echo commit || exit 128 ;;
  "ls-files --error-unmatch") [ -f "{self.pkg}/$3" ] ;;
  "status --porcelain") exit 0 ;;
  "cat-file blob") [ "${{3%%:*}}" = "{self.M}" ] || exit 128; f={REPO}/${{3#*:}}; [ -f "$f" ] || exit 128
                   if [ "${{3#*:}}" = "${{T_CHANGED:-}}" ]; then echo changed; else cat "$f"; fi ;;
  *) exit 2 ;;
esac''')

    def tearDown(self):
        shutil.rmtree(self.d)

    def go(self, *args, **env):
        e = dict(os.environ, PATH=f"{self.d}/bin:" + os.environ["PATH"], **env)
        return subprocess.run(["bash", str(self.pkg / "connect_refree.sh"), self.sha, "ACK-COV2D-T1", *args],
                              capture_output=True, text=True, env=e, timeout=120)

    def test_modes_pins_and_blinding(self):
        r = self.go("smoke", self.M, "--check-only")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertRegex(r.stdout, r"blinding: \d+ bound table files")
        self.assertRegex(r.stdout, r"pins: the \d+ bound files are their blobs at M")
        nt = int(re.search(r"blinding: (\d+) bound table files", r.stdout)[1])
        self.assertEqual(nt, len(list((HERE / "tables").rglob("*.json"))) + 4)     # + 2 rosters, 2 manifests
        r = self.go("submit", self.M, "--check-only")
        self.assertEqual(r.returncode, 8, r.stdout)                 # no committed smoke-pass.txt
        (self.pkg / "smoke-pass.txt").write_text(f"smoke PASS M={self.M}\n")
        self.assertEqual(self.go("submit", self.M, "--check-only").returncode, 0)
        r = self.go("smoke", self.M, T_CHANGED=f"{REL}/run_refree.py")
        self.assertEqual(r.returncode, 7, r.stdout)
        self.assertFalse((self.d / "ssh.log").exists())

    def test_sends_the_login_and_the_fetch(self):
        r = self.go("smoke", self.M)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn(f"bash -s {self.M} smoke", (self.d / "ssh.log").read_text())
        self.assertEqual((self.d / "stdin").read_bytes(), (HERE / "login_refree.sh").read_bytes())
        r = self.go("fetch", "submit")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual((self.d / "stdin").read_bytes(), (HERE / "fetch_refree.sh").read_bytes())

    def test_a_changed_bound_table_refuses(self):
        p = self.d / "repo" / REL / "rosters/refree.tsv"
        p.write_text(p.read_text() + "# a change\n")
        r = self.go("smoke", self.M, "--check-only")
        self.assertEqual(r.returncode, 6, r.stdout)
        self.assertIn("rosters/refree.tsv is ", r.stdout)
        self.assertIn(", not the bound ", r.stdout)

    def test_a_tape_path_in_a_bound_table_refuses(self):
        # second read 2 (2026-12-11): re-pin the changed file in the login copy and the login in the connect copy, so
        # the digest gate passes and the refusal can only come from the tape scan
        rel = f"{REL}/rosters/refree.tsv"
        p = self.d / "repo" / rel
        old = sha(p.read_bytes())
        p.write_text(p.read_text() + "# /x/.tape/y\n")
        login = self.pkg / "login_refree.sh"
        text = login.read_text()
        self.assertEqual(text.count(f"{old}  {rel}\n"), 1)
        lold = sha(login.read_bytes())
        login.write_text(text.replace(f"{old}  {rel}\n", f"{sha(p.read_bytes())}  {rel}\n"))
        c = (self.pkg / "connect_refree.sh").read_text()
        self.assertEqual(c.count(lold), 1)
        c = c.replace(lold, sha(login.read_bytes()))
        (self.pkg / "connect_refree.sh").write_text(c)
        self.sha = sha(c.encode())
        r = self.go("smoke", self.M, "--check-only")
        self.assertEqual(r.returncode, 6, r.stdout)
        self.assertIn("rosters/refree.tsv names a .tape path", r.stdout)


class CapGate(unittest.TestCase):
    def setUp(self):
        import capgate
        self.cg = capgate
        self.text = capgate.VERDICT.read_text()

    def test_committed_record_is_the_gate_and_passes(self):
        r = subprocess.run([sys.executable, "-I", "-B", str(HERE / "capgate.py"), "--check"], capture_output=True,
                           text=True)
        self.assertEqual((r.returncode, r.stdout.strip()), (0, "capgate: OK"))
        self.assertTrue(json.loads((HERE / "capgate.json").read_text())["pass"])

    def test_measured_numbers_are_the_verdicts(self):
        # each wave's numbers are read here by line position, independently of capgate's pass tracking
        lines = [ln for ln in self.text.splitlines() if re.match(r"^ +(main|repeat)? *wave [12]: ", ln)]
        self.assertEqual(len(lines), 4)
        nums = [[int(v) for v in re.findall(r" ([0-9]+)(?:,|$)", ln)] for ln in lines]
        m = self.cg.measured(self.text)
        self.assertEqual(m["main_elapsed_s"], 1618 if "(ElapsedRaw 1618 s)" in self.text else None)
        self.assertEqual(m["overhead_s"], m["main_elapsed_s"] - m["table_s"] - max(nums[0]) - max(nums[1]))
        self.assertEqual(m["m1_float32_max_s"], max(nums[0][0], nums[2][0]))
        self.assertEqual(m["waves_s"]["main 2"], dict(zip(["m5", "m6", "m7", "m1-float64"], nums[1])))

    def test_a_missing_wave_line_is_refused(self):
        bad = re.sub(r"^ +wave 2: m5 458.*\n", "", self.text, count=1, flags=re.M)
        self.assertNotEqual(bad, self.text)
        with self.assertRaises(SystemExit):
            self.cg.measured(bad)

    def test_a_repeated_or_partial_wave_line_is_refused(self):
        line = re.search(r"^  main   wave 1: .*$", self.text, re.M)[0]
        for bad in (self.text.replace(line, line + "\n" + line.replace("770", "100"), 1),
                    self.text.replace(line, line.replace(", m2-float32 758", ", m2-float32"), 1),
                    self.text.replace(line, line.replace("m2-float32 758", "m1-float32 758"), 1),
                    self.text.replace(line, line.replace(", m4-float32 748", ""), 1),          # closure read 3, D10
                    re.sub(r"^(         wave 2: m1-float64 770.*)$", r"\1\n         wave 3: m8 900", self.text, 1, re.M),
                    self.text.replace("(ElapsedRaw 1618 s)", "(ElapsedRaw 1619 s)", 1),
                    self.text.replace("00:43:36-01:10:50 (1634 s)", "00:43:36-01:10:51 (1634 s)", 1),
                    re.sub(r"^(         wave 2: m1-float64 770.*)$", r"\1\n         wave 3:m8 900", self.text, 1, re.M),  # read 4
                    self.text.replace('"preflight: 8 attempts, 0 deferred', '"preflight: 9 attempts, 1 deferred; '
                                      'preflight: 8 attempts, 0 deferred', 1),
                    self.text.replace("00:43:36-01:10:50 (1634 s)", "00:42:96-01:10:50 (1634 s)", 1),
                    re.sub(r"^(         wave 2: m1-float64 770.*)$", r"\1\nrepeat wave 3: m8 900", self.text, 1, re.M),  # read 5
                    re.sub(r"^(         wave 2: m1-float64 770.*)$", r"\1\n\twave 3: m8 900", self.text, 1, re.M)):
            self.assertNotEqual(bad, self.text)
            with self.assertRaises(SystemExit):
                self.cg.measured(bad)

    def test_both_passes_missing_one_member_is_refused(self):
        # mutants at 9826c135: CD survived (the one-sided case is also refused by the cross-pass check). The same
        # member dropped from both passes, with the preflight's count left at 8, is refused only by the count.
        edit = self.text
        for line in re.findall(r"^  (?:main|repeat) +wave 1: .*$", edit, re.M):
            edit = edit.replace(line, line.replace(", m4-float32 748", "").replace(", m4-float32 758", ""), 1)
        self.assertNotEqual(edit, self.text)
        with self.assertRaisesRegex(SystemExit, "time 7 members, not the 8 attempts"):
            self.cg.measured(edit)

    def test_the_gate_reads_only_the_pinned_verdict(self):
        # read 4 (2026-12-11, A6): a consistent edit (one member dropped from both passes and the count lowered)
        # parses, so the gate refuses any verdict but the pinned bytes
        edit = self.text
        for line in re.findall(r"^  (?:main|repeat) +wave 1: .*$", edit, re.M):
            edit = edit.replace(line, line.replace(", m4-float32 748", "").replace(", m4-float32 758", ""), 1)
        edit = edit.replace("preflight: 8 attempts", "preflight: 7 attempts")
        self.assertIsInstance(self.cg.measured(edit), dict)
        with tempfile.TemporaryDirectory() as d:
            v = Path(d) / "v.txt"
            v.write_text(edit)
            with unittest.mock.patch.object(self.cg, "VERDICT", v), self.assertRaisesRegex(SystemExit, "pinned verdict"):
                self.cg.gate()
        self.assertEqual(sha(self.cg.VERDICT.read_bytes()), self.cg.VERDICT_SHA256)

    def test_the_repeat_is_budgeted_from_its_own_pass(self):
        m = self.cg.measured(self.text)
        rep = int(re.search(r"repeat [0-9:]+-[0-9:]+ \(([0-9]+) s\)", self.text)[1])
        lines = [ln for ln in self.text.splitlines() if re.match(r"^ +(main|repeat)? *wave [12]: ", ln)]
        nums = [[int(v) for v in re.findall(r" ([0-9]+)(?:,|$)", ln)] for ln in lines]
        self.assertEqual(m["repeat_overhead_s"], rep - max(nums[2]) - max(nums[3]))
        g = self.cg.gate()
        self.assertEqual(g["projection_s"]["repeat"],
                         round(m["repeat_overhead_s"] + self.cg.HASH_S + self.cg.TABLE_HASH_S
                               + self.cg.MEMBER_FACTOR * m["m1_float32_max_s"], 1))
        # reads 5, 6: one more startup hash than pilot-c's repeat, and two end hashes, of the declaration's bound
        decl = (HERE.parent / "ENSEMBLE-DECLARATION.md").read_text()
        self.assertIn("each at most the central's 1.2154 GB", decl)
        self.assertAlmostEqual(self.cg.TABLE_HASH_S, 3 * 1.2154e9 / 20e6)
        main = int(re.search(r"\(ElapsedRaw ([0-9]+) s\)", self.text)[1]) - m["table_s"] - max(nums[0]) - max(nums[1])
        self.assertEqual(g["projection_s"]["main"],                  # read 7: the main pass's second table, hashed twice
                         round(main + 2 * m["table_s"] + self.cg.HASH_S + 2 * 1.2154e9 / 20e6
                               + self.cg.MEMBER_FACTOR * m["m1_float32_max_s"], 1))

    def test_a_limit_too_short_or_a_reserve_not_2x_tl_fails(self):
        # a 20-minute smoke with its reserve kept at 2 x TL: only the projection (the repeat's > 1200 s) can fail it
        with unittest.mock.patch.object(mrl, "TL_SMOKE", "00:20:00"), \
                unittest.mock.patch.object(mrl, "THIS_SMOKE", "0.667"):
            g = self.cg.gate()
            self.assertEqual(g["modes"]["smoke"]["reserve_gpu_node_h"], 0.667)
            self.assertFalse(g["modes"]["smoke"]["fits_limit"])
            self.assertFalse(g["pass"])
        with unittest.mock.patch.object(mrl, "THIS_SUBMIT", "1.0"):
            self.assertFalse(self.cg.gate()["pass"])
        with unittest.mock.patch.object(mrl, "ROSTER_SUBMIT", "r1,r2,r3,r4,r1"):
            self.assertFalse(self.cg.gate()["pass"])
        self.assertTrue(self.cg.gate()["pass"])

    def test_the_login_reserves_what_the_gate_checked(self):
        text = (HERE / "login_refree.sh").read_text()
        for this, tl in ((mrl.THIS_SUBMIT, mrl.TL_SUBMIT), (mrl.THIS_SMOKE, mrl.TL_SMOKE)):
            self.assertIn(f"THIS={this}; TL={tl}", text)


class Shell(unittest.TestCase):
    def test_syntax_and_fetch_kind(self):
        for f in ("login_refree.sh", "fetch_refree.sh", "connect_refree.sh", "sbatch_refree.sh"):
            self.assertEqual(subprocess.run(["bash", "-n", str(HERE / f)]).returncode, 0, f)
        r = subprocess.run(["bash", str(HERE / "fetch_refree.sh"), "fetch", "other"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 2)
        self.assertIn("kind must be submit or smoke", r.stdout)
        text = (HERE / "fetch_refree.sh").read_text()
        self.assertIn(f"PW=/pscratch/sd/j/josephrb/{mrl.PW_SUBMIT}", text)
        self.assertIn(f"PW=/pscratch/sd/j/josephrb/{mrl.PW_SMOKE}", text)

    def test_the_job_script_lists_nothing_before_its_link_guard(self):
        # read 8 (2026-12-11, D1): bash expands a glob in a for-list before the body runs, so the guard's own list
        # holds no glob, and every line before it is argument parsing (no file is opened or listed)
        lines = (HERE / "sbatch_refree.sh").read_text().splitlines()
        i = next(n for n, l in enumerate(lines) if l.startswith('for f in "$PW" "$DD" "$W"'))
        self.assertFalse(set(lines[i]) & set("*?["), lines[i])
        self.assertEqual(lines[i], 'for f in "$PW" "$DD" "$W" "$W/.git" "$PW/bound.sha256" "$PW/repeat.jobid" '
                                   '"$PW/logs"; do')               # read 11: the guard's own list, exactly
        body = [l for l in lines[:i] if l.strip() and not l.lstrip().startswith("#")]
        self.assertEqual([l.split()[0].split("=")[0] for l in body],
                         ["PW", "DD", "RUN", "stop()", 'echo', "[[", "[", "case"], body)
        self.assertEqual(body, [                                      # read 10: exactly these, pilot-c's argument parsing
            "PW=$1; M=$2; PASS=$3; ROSTER=$4; shift 4",
            "DD=$PW/deploy; W=$DD/wrapper",
            f"RUN={mrl.REL}/run_refree.py",
            'stop() { echo "STOP $*"; echo "end=$(date -u +%FT%TZ)"; exit 2; }',
            'echo "host=$(hostname) node=$SLURMD_NODENAME job=$SLURM_JOB_ID pass=$PASS start=$(date -u +%FT%TZ)"',
            '[[ $M =~ ^[0-9a-f]{40}$ ]] || stop "M is not 40 hex"',
            '[ "$#" -ge 1 ] || stop "no tables"',
            'case "$PASS" in main|repeat) ;; *) stop "pass must be main or repeat" ;; esac'])
        text = "\n".join(body)                                       # read 9: and no command reads a file
        self.assertEqual(set(re.findall(r"\$\(([^)]*)\)", text)), {"hostname", "date -u +%FT%TZ"}, text)
        self.assertFalse(set(text) & set("`<"), text)

    def test_the_job_script_clears_pythonpath_around_its_environment_and_before_its_first_python(self):
        # the director, 2026-12-11: every job python runs without PYTHONPATH (NERSC's pymon is on it). Read 19: the
        # environment's conda activation is a python too, so the script clears it before sourcing the environment,
        # and again after (which could set it again), before the version check, the probe and the runner
        lines = (HERE / "sbatch_refree.sh").read_text().splitlines()
        src = lines.index('source "$W/setup_salloc_env.sh" > "$PW/logs/env-$PASS.log" 2>&1')
        before = mrl.unset_pythonpath(mrl.UNSET_BEFORE_ENV).splitlines()
        after = mrl.unset_pythonpath(mrl.UNSET_AFTER_ENV).splitlines()
        self.assertEqual(lines[src - len(before):src], before)
        self.assertEqual(lines[src + 1:src + 1 + len(after)], after)
        unset = src + len(after)
        self.assertEqual(lines[unset], "unset PYTHONPATH")
        code = [n for n, l in enumerate(lines) if "python" in l and not l.lstrip().startswith("#")]
        self.assertGreater(min(code), unset)
        for f, n in (("sbatch_refree.sh", 2), ("login_refree.sh", 1)):  # nothing sets it again, in either script
            text = (HERE / f).read_text()
            self.assertEqual(text.count("unset PYTHONPATH\n"), n, f)
            self.assertEqual(re.findall(r"PYTHONPATH=|export[^\n]*PYTHONPATH", text), [], f)
        with tempfile.TemporaryDirectory() as d:                         # the script's own lines, first unset to second
            d = Path(d)
            (d / "logs").mkdir()
            (d / "setup_salloc_env.sh").write_text(           # a stand-in environment: records what its activation
                'echo "activation sees: ${PYTHONPATH-unset}" > "$PW/seen.txt"\n'   # sees, then sets it again
                "export PYTHONPATH=/opt/nersc/pymon\n")
            snippet = "\n".join(lines[src - len(before):unset + 1]) + \
                '\npython3 -c "import os; print(os.environ.get(\'PYTHONPATH\'))"\n'
            for planted, shown in (("/opt/nersc/pymon", "[/opt/nersc/pymon]"), ("", "[]"), ("a b[c]\\n", "[a b[c]\\n]")):
                r = subprocess.run(["bash", "-c", snippet], capture_output=True, text=True,
                                   env=dict(os.environ, PYTHONPATH=planted, W=str(d), PW=str(d), PASS="main"))
                self.assertEqual(r.stdout, f"PYTHONPATH removed {mrl.UNSET_BEFORE_ENV}: {shown}\n"
                                           f"PYTHONPATH removed {mrl.UNSET_AFTER_ENV}: [/opt/nersc/pymon]\nNone\n",
                                 (planted, r.stderr))
                self.assertEqual((d / "seen.txt").read_text(), "activation sees: unset\n", planted)
            env = dict(os.environ, W=str(d), PW=str(d), PASS="main")
            env.pop("PYTHONPATH", None)
            r = subprocess.run(["bash", "-c", snippet], capture_output=True, text=True, env=env)
            self.assertEqual(r.stdout.splitlines()[0], f"PYTHONPATH removed {mrl.UNSET_BEFORE_ENV}: none", r.stderr)

    def test_a_fresh_clone_writes_only_allowed_config_keys(self):
        # read 12 (D1): the job script refuses a wrapper config key outside its allowlist; the keys `git clone` and
        # `git worktree add` write (as the login runs them) all pass it, so the real launch is not refused
        text = (HERE / "sbatch_refree.sh").read_text()
        ok = [l for l in text.splitlines() if l.startswith(("ok=", "ok+="))]
        self.assertEqual(len(ok), 2, ok)
        with tempfile.TemporaryDirectory() as d:
            d = Path(d).resolve()
            env = {"PATH": os.environ["PATH"], "HOME": str(d), "GIT_CONFIG_NOSYSTEM": "1"}
            git = lambda *a: subprocess.run(["git", *a], env=env, check=True, capture_output=True, text=True).stdout  # noqa: E731
            git("init", "-q", str(d / "src"))
            (d / "src/f").write_text("x\n")
            git("-C", str(d / "src"), "add", "f")
            git("-C", str(d / "src"), "-c", "user.name=t", "-c", "user.email=t@t.invalid", "commit", "-q", "-m", "t")
            git("clone", "--quiet", str(d / "src"), str(d / "w"))
            git("-C", str(d / "w"), "worktree", "add", "--quiet", "--detach", str(d / "p"), "HEAD")
            keys = git("config", "--file", str(d / "w/.git/config"), "--name-only", "--list").split()
            self.assertIn("remote.origin.url", keys)
            check = "\n".join([*ok, 'for k in "$@"; do [[ $k =~ $ok ]] || { echo "BAD $k"; exit 1; }; done; echo ALL'])
            r = subprocess.run(["bash", "-c", check, "_", *keys], capture_output=True, text=True)
            self.assertEqual(r.stdout.strip(), "ALL", r.stdout)
            r = subprocess.run(["bash", "-c", check, "_", "core.excludesfile"], capture_output=True, text=True)
            self.assertEqual(r.stdout.strip(), "BAD core.excludesfile")
        probe = [l for l in text.splitlines() if "import ROOT" in l and not l.startswith("#")]
        self.assertEqual(len(probe), 1, probe)
        self.assertTrue(probe[0].startswith("python3 -I -c 'import ROOT'"), probe)    # read 12: no PYTHONPATH read

    def test_the_job_script_follows_no_link_under_pw(self):
        # reads 6-8 (2026-12-11, D1): before its first read, no link at <PW>, the deploy, the wrapper, its .git,
        # bound.sha256, repeat.jobid or logs (no glob before those checks); <PW>/<pass> is new; each producer is no
        # link and its .git file points into the wrapper's worktrees. The wrapper is a real clone at M, so a run
        # that passes every check reaches the main pass's repeat-id check.
        with tempfile.TemporaryDirectory() as d:
            d = Path(d).resolve()
            pw, env = d / "pw", {"PATH": os.environ["PATH"], "HOME": str(d), "GIT_CONFIG_NOSYSTEM": "1"}
            w = pw / "deploy/wrapper"
            (pw / "logs").mkdir(parents=True)
            git = lambda *a, cwd=w: subprocess.run(["git", *a], cwd=cwd, env=env, check=True,  # noqa: E731
                                                   capture_output=True, text=True).stdout.strip()
            w.mkdir(parents=True)
            git("init", "-q")
            (w / "f.txt").write_text("x\n")
            git("add", "f.txt")
            git("-c", "user.name=t", "-c", "user.email=t@t.invalid", "commit", "-q", "-m", "t")
            m = git("rev-parse", "HEAD")
            git("worktree", "add", "-q", "--detach", str(pw / f"deploy/producer-{m}"), m)
            (pw / "bound.sha256").write_text(f"{sha(b'x' + bytes([10]))}  f.txt\n")
            run = lambda: subprocess.run(["bash", str(HERE / "sbatch_refree.sh"), str(pw), m, "main", "r1", "t.json"],  # noqa: E731
                                         capture_output=True, text=True, env=env)
            r = run()                                                  # every check passes
            self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
            self.assertIn(f"producer {m} head={m}", r.stdout)
            self.assertIn("STOP no repeat job id", r.stdout)
            (d / "elsewhere").write_text("x")
            for name in ("bound.sha256", "repeat.jobid"):
                keep = (pw / name).read_bytes() if (pw / name).exists() else None
                if keep is not None:
                    (pw / name).unlink()
                (pw / name).symlink_to(d / "elsewhere")
                r = run()
                self.assertEqual(r.returncode, 2)
                self.assertIn(f"STOP {pw}/{name} is a link", r.stdout)
                (pw / name).unlink()
                if keep is not None:
                    (pw / name).write_bytes(keep)
            (pw / "deploy").rename(d / "deploy-real")                  # a linked deploy stops before any glob in it
            (pw / "deploy").symlink_to(d / "deploy-real")
            r = run()
            self.assertIn(f"STOP {pw}/deploy is a link", r.stdout)
            (pw / "deploy").unlink()
            (d / "deploy-real").rename(pw / "deploy")
            (pw / "main").mkdir()                                      # a <PW>/<pass> this job did not create
            r = run()
            self.assertIn(f"STOP {pw}/main exists", r.stdout)
            (pw / "main").rmdir()
            prod = pw / f"deploy/producer-{m}"
            good = (prod / ".git").read_text()
            other = d / "other"                                        # a gitfile pointing to another checkout
            other.mkdir()
            subprocess.run(["git", "init", "-q"], cwd=other, env=env, check=True)
            (prod / ".git").write_text(f"gitdir: {other}/.git\n")
            r = run()
            self.assertIn(f"STOP {prod}/.git points outside {w}/.git/worktrees", r.stdout)
            self.assertNotIn(f"producer {m} head=", r.stdout)
            (prod / ".git").write_text(good)
            rel = os.path.relpath(good.split("gitdir: ", 1)[1].strip(), prod)   # read 9: a relative gitfile, as git
            (prod / ".git").write_text(f"gitdir: {rel}\n")                      # resolves it, from the producer
            r = run()
            self.assertIn(f"producer {m} head={m}", r.stdout + r.stderr)
            (prod / ".git").write_text(good)
            wt = Path(good.split("gitdir: ", 1)[1].strip())               # read 9: the worktree's commondir
            keep = (wt / "commondir").read_text()
            (wt / "commondir").write_text(f"{other}/.git\n")
            r = run()
            self.assertIn(f"commondir does not name {w}/.git", r.stdout)
            self.assertNotIn(f"producer {m} head=", r.stdout)
            (wt / "commondir").write_text(keep)
            (w / ".git/objects/info").mkdir(parents=True, exist_ok=True)   # read 9: the wrapper's object store
            (w / ".git/objects/info/alternates").write_text(f"{other}/.git/objects\n")
            r = run()
            self.assertIn("names another git directory or object store", r.stdout)
            self.assertNotIn("wrapper head=", r.stdout)
            (w / ".git/objects/info/alternates").unlink()
            cfg = (w / ".git/config").read_text()
            (w / ".git/config").write_text(cfg + f"[include]\n\tpath = {other}/.git/config\n")
            r = run()
            self.assertIn("includes another file, sets a worktree or an fsmonitor", r.stdout)
            (w / ".git/config").write_text(cfg + f"[core]\n\texcludesFile = {other}/ignore\n")   # read 12: a key a
            r = run()                                                  # fresh clone does not write
            self.assertIn("sets core.excludesfile, a key a fresh clone does not write", r.stdout)
            self.assertNotIn("wrapper head=", r.stdout)
            (w / ".git/config").write_text(cfg)
            (w / ".git/config.worktree").write_text(f"[include]\n\tpath = {other}/.git/config\n")   # read 10
            r = run()
            self.assertIn(f"{w}/.git/config.worktree exists", r.stdout)
            self.assertNotIn("wrapper head=", r.stdout)
            (w / ".git/config.worktree").unlink()
            (w / ".git/commondir").write_text(f"{other}/.git\n")          # read 10: the wrapper's own commondir
            r = run()
            self.assertIn("names another git directory or object store", r.stdout)
            self.assertNotIn("wrapper head=", r.stdout)
            (w / ".git/commondir").unlink()
            self.assertIn(f"producer {m} head={m}", run().stdout)       # all restored
            # read 11 (D1): the account's git config and GIT_* variables do not reach the job script's git calls
            home = d / "home"
            home.mkdir()
            mark = d / "MARK"                                          # an fsmonitor git would run: observable
            (d / "fsm.sh").write_text(f"#!/bin/sh\ntouch {mark}\n")
            (d / "fsm.sh").chmod(0o755)
            (d / "inc").write_text(f"[core]\n\tfsmonitor = {d}/fsm.sh\n")
            (home / ".gitconfig").write_text(f"[include]\n\tpath = {d}/inc\n")
            job = lambda e: subprocess.run(["bash", str(HERE / "sbatch_refree.sh"), str(pw), m, "main", "r1", "t.json"],  # noqa: E731
                                           capture_output=True, text=True, env=e)
            hostile = {k: v for k, v in env.items() if k != "GIT_CONFIG_NOSYSTEM"} | {"HOME": str(home)}
            r = job(hostile)                                           # read 12: the account's config alone (US)
            self.assertIn(f"producer {m} head={m}", r.stdout, r.stdout + r.stderr)
            self.assertFalse(mark.exists(), "the job script's git ran the account's fsmonitor")
            subprocess.run(["git", "-C", str(w), "status", "--porcelain"], capture_output=True, env=hostile)
            self.assertTrue(mark.exists(), "plain git must run the hostile fsmonitor, or this case tests nothing")
            mark.unlink()
            r = job({**env, "GIT_DIR": str(other / ".git")})          # an inherited GIT_* variable alone (UT)
            self.assertIn(f"wrapper head={m} porcelain=[]", r.stdout, r.stdout + r.stderr)
            self.assertIn(f"producer {m} head={m}", r.stdout)
            control = subprocess.run(["git", "-C", str(w), "rev-parse", "HEAD"], capture_output=True, text=True,
                                     env={**env, "GIT_DIR": str(other / ".git")})
            self.assertNotEqual(control.stdout.strip(), m, "GIT_DIR must redirect plain git, or this case tests nothing")
            prod.rename(d / "prod-real")                               # a linked producer directory
            prod.symlink_to(d / "prod-real")
            r = run()
            self.assertIn(f"STOP {prod} is a link, or its .git is not a regular file", r.stdout)

if __name__ == "__main__":
    unittest.main()
