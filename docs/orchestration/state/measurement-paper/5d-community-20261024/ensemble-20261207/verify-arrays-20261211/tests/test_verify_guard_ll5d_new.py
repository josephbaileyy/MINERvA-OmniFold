#!/usr/bin/env python3
"""Tests of verify_guard.py --mode ll5d-new (local; no NERSC).  Run: python3 -B tests/test_verify_guard_ll5d_new.py

DIR-RULING-LL5DNEW-GUARD-GIT-1218 (C): set new's class verdict reuses the roster-keyed classes' ONE admitted git launch
(DIR-RULING-GUARD-ONE-GIT-LAUNCH-1218), its pins read by the guard from the set new table's ``new_set``. Each case runs
the guard in a subprocess from a SANDBOX clone (a real ``git init`` whose root is the guard's ENS.parents[5]) holding
the guard's own bytes and stub callees at the paths it loads:
- ensemble_class_verify.py: imports numpy at load (the load window's one allowed ctypes event);
- class_verify_roster139.py: read_tracked makes class_verify_roster139's exact ``git ls-files`` call through its
  module-global ``subprocess`` (the name record_runs replaces); plan keys vary it;
- class_verify_fixfree.py: imports class_verify_roster139 BY NAME, as fs4-readout's module does;
- verify_ll5d_class_new.py: imports class_verify_fixfree by name (as the real caller's load_verifier), runs its main
  with the roster's clone path, then writes out/ll5d as the real caller does. A JSON plan (env VG_PLAN) drives it.
"""
from __future__ import annotations

import hashlib
import json
import os
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PKG = Path(__file__).resolve().parent.parent
GUARD = PKG / "verify_guard.py"
ENS_REL = ("docs", "orchestration", "state", "measurement-paper", "5d-community-20261024", "ensemble-20261207")
ROSTER_REL = "/".join(ENS_REL + ("ll5d-launch-20261209", "tables", "new-roster.tsv"))
PY = sys.executable
PWN = "ensemble-ll5d-new-20261218T164931Z"
VD = "verify-20261218T230000Z"
PLAN_SHA = "ab" * 32
INPUTS_SHA = "cd" * 32

STUB_VERIFIER = r'''
import numpy  # noqa: F401 - imported at load, as the real release verifier does
'''

STUB_R139 = r'''
import json, os, subprocess, sys
from pathlib import Path
PLAN = json.loads(Path(os.environ["VG_PLAN"]).read_text()).get("r139", {})
HERE = Path(__file__).resolve().parent
TRACKED_REPO = HERE.parents[6]
if PLAN.get("launch_at_import"):
    try:
        subprocess.run(["git", "--version"], capture_output=True)
    except OSError:
        pass

def read_tracked(path, digest):
    rel = (Path(os.path.realpath(path.parent)) / path.name).relative_to(TRACKED_REPO).as_posix()
    rel = PLAN.get("rel", rel)
    rcs = []
    for _ in range(PLAN.get("launches", 1)):
        r = subprocess.run(["git", "-C", str(TRACKED_REPO), "--literal-pathspecs", "ls-files", "-s", "-z", "--", rel],
                           capture_output=True)
        rcs.append(r.returncode)
    return rcs
'''

STUB_FIXFREE = r'''
import json, os, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import class_verify_roster139 as r  # noqa: E402 - by name, as fs4-readout's module does
PLAN = json.loads(Path(os.environ["VG_PLAN"]).read_text()).get("ff", {})

def main(argv):
    a = dict(zip(argv[::2], argv[1::2]))
    try:
        rcs = r.read_tracked(Path(a["--roster"]), a["--expect-roster-sha256"])
    except OSError as exc:                         # the hook's refusal of a launch
        return 2
    if any(rcs):
        return 2
    with open(a["--report"], "x") as fh:
        json.dump({"rcs": rcs}, fh)
    return PLAN.get("rc", 0)
'''

STUB_NEW = r'''
import hashlib, importlib, json, os, sys
from pathlib import Path
PLAN = json.loads(Path(os.environ["VG_PLAN"]).read_text())
HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parents[5]                    # the real caller's ENS.parents[5]: the clone's root
VERIFIER = HERE.parent / "class-verifier-20261209" / "class_verify_fixfree.py"
SCOPE_LIMIT = PLAN.get("scope_attr", "SCOPE: stub set new scope line")
WRITTEN = {}

def write(path, b):
    with open(path, "xb") as fh:
        fh.write(b)
    return hashlib.sha256(b).hexdigest()

def main(argv=None):
    val = lambda f: argv[argv.index(f) + 1]
    out = Path(val("--out"))
    with open(out.parent / "l5n-called", "x") as fh:
        fh.write(json.dumps(argv))
    if str(VERIFIER.parent) not in sys.path:
        sys.path.insert(0, str(VERIFIER.parent))
    ff = importlib.import_module("class_verify_fixfree")
    if Path(ff.__file__).resolve() != VERIFIER.resolve():
        return 2
    t = PLAN["table"]
    out.mkdir()
    d = out / "null-roles"
    d.mkdir()
    klass = {"manifest_sha256": write(d / "class-manifest.tsv", b"manifest\n"),
             "repeats_sha256": write(d / "class-repeats.tsv", b"repeats\n")}
    pins = {"code_json_sha256": write(d / "code-sha256.json", b"{}\n"),
            "fixval_json_sha256": write(d / "fixval-code-sha256.json", b"{}\n")}
    rc = ff.main(["--roster", str(REPO / PLAN.get("caller_rel", t["rel"])), "--expect-roster-sha256", t["sha256"],
                  "--report", str(d / "class-verify.json")])
    if rc == 2:
        return 2
    klass["report_sha256"] = hashlib.sha256((d / "class-verify.json").read_bytes()).hexdigest()
    rec = {"schema": "ensemble-ll5d-class/1", "set": "new", "verdict": "PASS" if rc == 0 else "FAIL",
           "table_sha256": "7" * 64, "plan_sha256": val("--expect-plan-sha256"), "producer_commit": "c" * 40,
           "code": {"run_ll5d_launch.py": "e" * 64}, "pw": Path(val("--pw")).name, "class": klass, "pins": pins,
           "scope_limit": SCOPE_LIMIT}
    for k, v in PLAN.get("report", {}).items():
        if v is None:
            rec.pop(k, None)
        else:
            rec[k] = v
    text = json.dumps(rec, indent=1, sort_keys=True) + "\n"
    with open(out / "ll5d-class.json", "x") as fh:
        fh.write(text)
    WRITTEN.update(path=str(out / "ll5d-class.json"), sha256=hashlib.sha256(text.encode()).hexdigest())
    for rel in PLAN.get("rewrite", []):
        with open(out / rel, "a") as fh:
            fh.write("changed\n")
    if PLAN.get("touch_index"):
        try:
            os.utime(REPO / ".git" / "index")
        except OSError:
            pass
    return rc
'''


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t.invalid", *args],
                          check=True, capture_output=True, env={"PATH": "/usr/bin:/bin", "HOME": "/nonexistent",
                                                                "GIT_CONFIG_NOSYSTEM": "1"})


def unlock(root):
    root = Path(root)
    if not root.exists():
        return
    os.chmod(root, stat.S_IMODE(os.lstat(root).st_mode) | 0o700)
    for top, dirs, files in os.walk(root):
        for n in dirs + files:
            q = os.path.join(top, n)
            if not os.path.islink(q):
                os.chmod(q, stat.S_IMODE(os.lstat(q).st_mode) | (0o700 if os.path.isdir(q) else 0o200))


class NewSandbox(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.t = Path(self.tmp.name).resolve()
        self.repo = self.t / "repo"
        ens = self.repo.joinpath(*ENS_REL)
        for d in ("verify-arrays-20261211", "class-verifier-20261209", "ll5d-class-verify-20261211",
                  "ll5d-launch-20261209/tables"):
            (ens / d).mkdir(parents=True)
        self.guard = ens / "verify-arrays-20261211" / "verify_guard.py"
        self.guard.write_bytes(GUARD.read_bytes())
        (ens / "class-verifier-20261209" / "ensemble_class_verify.py").write_text(STUB_VERIFIER)
        (ens / "class-verifier-20261209" / "class_verify_roster139.py").write_text(STUB_R139)
        (ens / "class-verifier-20261209" / "class_verify_fixfree.py").write_text(STUB_FIXFREE)
        (ens / "ll5d-class-verify-20261211" / "verify_ll5d_class_new.py").write_text(STUB_NEW)
        roster = self.repo / ROSTER_REL
        roster.write_bytes(b"# ensemble-roster/1\nstub\n")
        git(self.repo, "init", "-q")
        git(self.repo, "add", ROSTER_REL)
        git(self.repo, "commit", "-q", "-m", "roster")
        self.pw = self.t / PWN
        (self.pw / "main" / "task-0").mkdir(parents=True)
        (self.pw / "main" / "task-0" / "x.npz").write_bytes(b"X")
        self.table = {"schema": "ensemble-ll5d-launch/1",
                      "new_set": {"roster": {"path": ROSTER_REL, "sha256": sha(roster.read_bytes())},
                                  "inputs": {"path": "x/new-inputs.json", "sha256": INPUTS_SHA}}}
        self.pre = {"pass": "preflight", "pass_all": True, "set": "new", "plan": {"path": "p", "sha256": PLAN_SHA}}
        self.write_pw()
        self.vdir = self.pw / VD
        self.vdir.mkdir()
        self.out = self.vdir / "out"
        self.plan_path = self.t / "plan.json"

    def write_pw(self, table_at=None):
        traw = json.dumps(self.table).encode()
        tpath = table_at or self.pw / "tables" / "ll5d-launch.json"
        tpath.parent.mkdir(parents=True, exist_ok=True)
        tpath.write_bytes(traw)
        (self.pw / "preflight").mkdir(exist_ok=True)
        (self.pw / "preflight" / "preflight.json").write_text(json.dumps(
            {**self.pre, "table": {"path": str(tpath), "sha256": sha(traw)}}))

    def tearDown(self):
        unlock(self.t)
        self.tmp.cleanup()

    def go(self, argv=None, **plan):
        doc = {"table": {"rel": ROSTER_REL, "sha256": self.table["new_set"]["roster"]["sha256"]}}
        doc.update(plan)
        self.plan_path.write_text(json.dumps(doc))
        args = argv if argv is not None else ["--pw", str(self.pw), "--class", "new", "--vdir", str(self.vdir),
                                              "--mode", "ll5d-new", "--expect-plan-sha256", PLAN_SHA]
        env = {"PATH": "/usr/bin:/bin", "HOME": os.environ.get("HOME", "/tmp"), "VG_PLAN": str(self.plan_path)}
        p = subprocess.run([PY, "-I", "-B", str(self.guard)] + args, capture_output=True, text=True, env=env,
                           cwd=str(self.t), timeout=300)
        self.rc, self.so, self.se = p.returncode, p.stdout, p.stderr
        gj = self.out / "guard.json"
        self.rec = json.loads(gj.read_text()) if gj.is_file() else None
        return self.rc

    def refused_before_callee(self, needle):
        self.assertEqual(self.rc, 2, self.so + self.se)
        self.assertFalse(self.out.exists(), "out/ was made before a refusal")
        self.assertIn(needle, self.se)

    # ---------------------------------------------------------------- the one admitted launch
    def test_pass_admits_exactly_one_launch_for_the_new_set_roster(self):
        self.assertEqual(self.go(), 0, self.so + self.se)
        r = self.rec
        self.assertEqual((r["schema"], r["mode"], r["set"], r["plan_sha256"]),
                         ("verify-arrays-guard-ll5d-new/1", "ll5d-new", "new", PLAN_SHA))
        self.assertTrue(r["verifier"].endswith("class-verifier-20261209/class_verify_fixfree.py"), r["verifier"])
        self.assertTrue(r["ll5d_class_verifier"].endswith("ll5d-class-verify-20261211/verify_ll5d_class_new.py"))
        g = r["git_launch"]
        self.assertEqual(g["argv"], ["git", "-C", str(self.repo), "--literal-pathspecs", "ls-files", "-s", "-z", "--",
                                     ROSTER_REL])
        self.assertEqual(len(g["admitted"]), 1, g)
        [run] = g["runs"]                                 # recorded on the sys.modules instance fixfree imported
        self.assertEqual(run["rc"], 0)
        self.assertGreater(run["stdout_bytes"], len(ROSTER_REL))
        self.assertTrue(g["clone_unchanged"])
        self.assertTrue(r["ll5d_class_json"], r["ll5d_class_json_problem"])
        self.assertEqual(r["ll5d_class_sha256"], sha((self.out / "ll5d" / "ll5d-class.json").read_bytes()))
        self.assertEqual(r["blocked"], [])
        self.assertEqual(json.loads((self.out / "l5n-called").read_text()),
                         ["--pw", str(self.pw), "--expect-plan-sha256", PLAN_SHA, "--out", str(self.out / "ll5d")])

    def test_a_second_launch_is_blocked(self):
        self.assertEqual(self.go(r139={"launches": 2}), 4, self.so + self.se)
        self.assertEqual(len(self.rec["git_launch"]["admitted"]), 1)
        self.assertTrue(any("subprocess.Popen" in b for b in self.rec["blocked"]), self.rec["blocked"])

    def test_a_launch_for_another_path_is_blocked(self):
        self.assertEqual(self.go(r139={"rel": "docs/orchestration/state/other.tsv"}), 4, self.so + self.se)
        self.assertEqual(self.rec["git_launch"]["admitted"], [])

    def test_a_launch_while_loading_is_blocked(self):
        self.assertEqual(self.go(r139={"launch_at_import": True}), 4, self.so + self.se)
        self.assertTrue(any("git', '--version" in b for b in self.rec["blocked"]), self.rec["blocked"])

    def test_a_caller_roster_path_other_than_the_tables_is_blocked(self):
        other = "/".join(ENS_REL + ("ll5d-launch-20261209", "tables", "other-roster.tsv"))
        (self.repo / other).write_bytes(b"other\n")
        self.assertEqual(self.go(caller_rel=other), 4, self.so + self.se)

    def test_a_callee_touch_of_the_clone_is_blocked(self):
        """The callee cannot change the clone in process (the hook blocks the utime; a change from outside the process
        is the shared clone_state check's, tested in test_verify_guard.py's RosterSandbox)."""
        self.assertEqual(self.go(touch_index=True), 4, self.so + self.se)
        self.assertTrue(any(b.startswith("os.utime") for b in self.rec["blocked"]), self.rec["blocked"])
        self.assertTrue(self.rec["git_launch"]["clone_unchanged"])

    def test_a_verifier_fail_is_3(self):
        self.assertEqual(self.go(ff={"rc": 3}), 3, self.so + self.se)
        self.assertTrue(self.rec["ll5d_class_json"], self.rec["ll5d_class_json_problem"])

    # ---------------------------------------------------------------- the guard's own read of the pins
    def test_preflight_of_another_set_refuses(self):
        self.pre["set"] = "rerun"
        self.write_pw()
        self.go()
        self.refused_before_callee("not a passing set new preflight")

    def test_preflight_plan_not_the_gos_refuses(self):
        self.pre["plan"]["sha256"] = "9" * 64
        self.write_pw()
        self.go()
        self.refused_before_callee("is not the GO's")

    def test_table_outside_the_pw_refuses(self):
        self.write_pw(table_at=self.t / "elsewhere" / "ll5d-launch.json")
        self.go()
        self.refused_before_callee("is not a file inside the PW")

    def test_table_digest_wrong_refuses(self):
        (self.pw / "tables" / "ll5d-launch.json").write_bytes(b"{}")
        self.go()
        self.refused_before_callee("is not at its sha256")

    def test_roster_path_not_tracked_tree_refuses(self):
        self.table["new_set"]["roster"]["path"] = "/etc/passwd"
        self.write_pw()
        self.go()
        self.refused_before_callee("is not a plain path in the tracked tree")

    def test_inputs_without_sha_refuses(self):
        self.table["new_set"]["inputs"].pop("sha256")
        self.write_pw()
        self.go()
        self.refused_before_callee("has no sha256")

    # ---------------------------------------------------------------- the record
    def test_record_of_set_rerun_is_2(self):
        self.assertEqual(self.go(report={"set": "rerun"}), 2, self.so + self.se)
        self.assertIn("record of set new", self.rec["ll5d_class_json_problem"])

    def test_record_without_pins_is_2(self):
        self.assertEqual(self.go(report={"pins": None}), 2, self.so + self.se)

    def test_record_plan_not_the_gos_is_2(self):
        self.assertEqual(self.go(report={"plan_sha256": "9" * 64}), 2, self.so + self.se)

    def test_record_scope_not_the_callees_is_2(self):
        self.assertEqual(self.go(report={"scope_limit": "other"}), 2, self.so + self.se)

    def test_each_class_and_pin_file_rehashes(self):
        for rel in ("null-roles/class-manifest.tsv", "null-roles/class-repeats.tsv", "null-roles/class-verify.json",
                    "null-roles/code-sha256.json", "null-roles/fixval-code-sha256.json"):
            with self.subTest(rel=rel):
                unlock(self.vdir)
                if self.out.exists():
                    subprocess.run(["rm", "-rf", "--", str(self.out)], check=True)
                self.assertEqual(self.go(rewrite=[rel]), 2, self.so + self.se)
                self.assertIn("is not the sha256 of", self.rec["ll5d_class_json_problem"])

    # ---------------------------------------------------------------- mode and PW rules
    def test_ll5d_new_takes_class_new_only(self):
        self.go(argv=["--pw", str(self.pw), "--class", "rerun", "--vdir", str(self.vdir), "--mode", "ll5d-new",
                      "--expect-plan-sha256", PLAN_SHA])
        self.refused_before_callee("--mode ll5d-new --class new")

    def test_ll5d_rerun_refuses_a_new_pw(self):
        self.go(argv=["--pw", str(self.pw), "--class", "rerun", "--vdir", str(self.vdir), "--mode", "ll5d-rerun",
                      "--expect-plan-sha256", PLAN_SHA])
        self.refused_before_callee("--mode ll5d-rerun takes an ensemble-ll5d-rerun-<UTC> PW, and only that mode does")

    def test_ll5d_new_refuses_a_rerun_pw(self):
        rerun = self.t / "ensemble-ll5d-rerun-20261218T164931Z"
        self.pw.rename(rerun)
        self.go(argv=["--pw", str(rerun), "--class", "new", "--vdir", str(rerun / VD), "--mode", "ll5d-new",
                      "--expect-plan-sha256", PLAN_SHA])
        self.assertEqual(self.rc, 2, self.so + self.se)
        self.assertIn("--mode ll5d-rerun takes an ensemble-ll5d-rerun-<UTC> PW", self.se)

    def test_verify_mode_refuses_a_new_pw(self):
        self.go(argv=["--pw", str(self.pw), "--class", "new", "--vdir", str(self.vdir)])
        self.refused_before_callee("--mode ll5d-new takes an ensemble-ll5d-new-<UTC> PW")


STUB_RELEASE = r'''
import numpy  # noqa: F401 - imported at load, as the real release verifier does
MANIFEST_SCHEMA = "ensemble-class-manifest/2"
MANIFEST_COLUMNS = ("member", "reference_sha256", "done", "done_sha256", "product", "product_sha256", "side",
                    "side_sha256", "column", "column_sha256", "attempt", "rejected_attempts", "rerun_sha256")
REPEATS_SCHEMA = "ensemble-class-repeats/1"
REPEATS_COLUMNS = ("member", "attempt", "done", "done_sha256", "product_sha256", "side_sha256", "column_sha256")
'''

STUB_FIXFREE_REAL = r'''
import json, os, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import class_verify_roster139 as r  # noqa: E402 - by name, as fs4-readout's module does
import ensemble_class_verify as v  # noqa: E402 - class_verify_fixfree's ``v`` (its ``v = r.v``)

def main(argv):
    a = dict(zip(argv[::2], argv[1::2]))
    try:
        rcs = r.read_tracked(Path(a["--roster"]), a["--expect-roster-sha256"])
    except OSError:
        return 2
    if any(rcs):
        return 2
    rows = Path(a["--manifest"]).read_text().splitlines()[2:]
    reps = [dict(zip(v.REPEATS_COLUMNS, x.split("\t"))) for x in Path(a["--repeats"]).read_text().splitlines()[2:]]
    n = len(rows)
    report = {"argv": argv, "C-COMPLETE": {"pass": True, "n_roster": n, "n_verified": n, "n_missing": 0, "n_failed": 0},
              "C-REPEAT": {"pass": True, "witnesses": reps, "failed": {}}}
    with open(a["--report"], "x") as fh:
        json.dump(report, fh)
    return 0
'''


class RealCaller(unittest.TestCase):
    """The REAL verify_ll5d_class_new.py and verify_ll5d_class.py under the guard, on test_verify_ll5d_class_new's
    set new fixture (its committed chain written into the sandbox clone, the roster at a tracked docs/ path, the fix
    validation's done marker and run record on the sandbox's own ``josephrb/ensemble-ll5d-validation-<UTC>``), with
    stub fixfree/roster139/release verifier at the paths the guard and the caller load."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.t = Path(self.tmp.name).resolve()
        self.repo = self.t / "repo"
        ens = self.repo.joinpath(*ENS_REL)
        for d in ("verify-arrays-20261211", "class-verifier-20261209", "ll5d-class-verify-20261211"):
            (ens / d).mkdir(parents=True)
        self.guard = ens / "verify-arrays-20261211" / "verify_guard.py"
        self.guard.write_bytes(GUARD.read_bytes())
        real = PKG.parent / "ll5d-class-verify-20261211"
        for f in ("verify_ll5d_class.py", "verify_ll5d_class_new.py"):
            (ens / "ll5d-class-verify-20261211" / f).write_bytes((real / f).read_bytes())
        (ens / "class-verifier-20261209" / "ensemble_class_verify.py").write_text(STUB_RELEASE)
        (ens / "class-verifier-20261209" / "class_verify_roster139.py").write_text(STUB_R139)
        (ens / "class-verifier-20261209" / "class_verify_fixfree.py").write_text(STUB_FIXFREE_REAL)
        sys.path.insert(0, str(real))
        import test_verify_ll5d_class_new as fxmod      # noqa: E402 - the caller's own fixture
        vpw = self.t / "josephrb" / "ensemble-ll5d-validation-20261216T000000Z"
        t = self

        class Fx(fxmod.Fixture):
            def write_chain(self):
                super().write_chain()
                raw = (self.repo / self.roster_rel).read_bytes()
                (self.repo / ROSTER_REL).parent.mkdir(parents=True, exist_ok=True)
                (self.repo / ROSTER_REL).write_bytes(raw)        # the guard takes rosters on a tracked docs/ path
                self.roster_rel = ROSTER_REL
                d = vpw / "main" / "task-0" / "ll5d_ar23_stat_9"
                d.mkdir(parents=True)
                rr = fxmod.dump(d / "RUN-ar23-stat-63000001-100.json", {"code_sha256": fxmod.CODE})
                self.done_path = str(d / "ll5d_ar23_stat_9.done")
                self.done_sha = fxmod.dump(Path(self.done_path), {"run_record": "RUN-ar23-stat-63000001-100.json",
                                                                  "products": {"RUN-ar23-stat-63000001-100.json": rr}})
        old = fxmod.VPW
        fxmod.VPW = str(vpw)
        try:
            self.fx = Fx(self.t)
        finally:
            fxmod.VPW = old
        self.pw = self.fx.pw
        git(self.repo, "init", "-q")
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-q", "-m", "sandbox")
        self.plan_sha = self.fx.plan_ref["sha256"]
        self.vdir = self.pw / VD
        self.vdir.mkdir()
        self.out = self.vdir / "out"
        self.plan_path = self.t / "plan.json"

    def tearDown(self):
        unlock(self.t)
        self.tmp.cleanup()

    def go(self, **plan):
        self.plan_path.write_text(json.dumps(plan))
        args = ["--pw", str(self.pw), "--class", "new", "--vdir", str(self.vdir), "--mode", "ll5d-new",
                "--expect-plan-sha256", self.plan_sha]
        env = {"PATH": "/usr/bin:/bin", "HOME": os.environ.get("HOME", "/tmp"), "VG_PLAN": str(self.plan_path)}
        p = subprocess.run([PY, "-I", "-B", str(self.guard)] + args, capture_output=True, text=True, env=env,
                           cwd=str(self.t), timeout=300)
        self.rc, self.so, self.se = p.returncode, p.stdout, p.stderr
        gj = self.out / "guard.json"
        self.rec = json.loads(gj.read_text()) if gj.is_file() else None
        return self.rc

    def test_the_real_caller_passes_under_the_guard(self):
        self.assertEqual(self.go(), 0, self.so + self.se)
        r = self.rec
        self.assertEqual((r["blocked"], len(r["git_launch"]["admitted"]), [x["rc"] for x in r["git_launch"]["runs"]]),
                         ([], 1, [0]), r)
        self.assertTrue(r["ll5d_class_json"], r["ll5d_class_json_problem"])
        rec = json.loads((self.out / "ll5d" / "ll5d-class.json").read_text())
        self.assertEqual(("new", "PASS", 5, 3), (rec["set"], rec["verdict"], rec["n_members"], rec["n_tasks"]))
        d = self.out / "ll5d" / "null-roles"
        self.assertEqual(json.loads((d / "code-sha256.json").read_text()), self.fx_code())
        argv = json.loads((d / "class-verify.json").read_text())["argv"]
        self.assertEqual(argv[argv.index("--roster") + 1], str(self.repo / ROSTER_REL))

    def fx_code(self):
        import test_verify_ll5d_class_new as fxmod      # noqa: E402
        return fxmod.CODE

    def test_a_missing_validation_marker_is_the_callers_refusal(self):
        os.unlink(self.fx.done_path)
        self.assertEqual(self.go(), 2, self.so + self.se)
        self.assertEqual(self.rec["blocked"], [])
        self.assertEqual(self.rec["ll5d_rc"], 2)


if __name__ == "__main__":
    unittest.main()
