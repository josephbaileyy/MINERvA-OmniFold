#!/usr/bin/env python3
"""Tests of verify_guard.py --mode ll5d-rerun (local; no NERSC).  Run: python3 -B tests/test_verify_guard_ll5d.py

Each case runs the guard in a subprocess (its audit hook cannot be removed), from a SANDBOX tree of the repository's
depth holding the guard's own bytes.
- Stub cases (``StubCallee``): a STUB verify_ll5d_class.py at the path the guard loads, and a stub class verifier that
  imports numpy at load. A JSON plan (env VG_PLAN) tells the stub what to return, what record to write and which
  write to attempt.
- Real cases (``RealCallee``): the REAL verify_ll5d_class.py, ensemble_class_verify.py and ensemble_common.py, on a
  production-PW fixture built by test_verify_ll5d_class.Fixture. The ONE change from the committed bytes is the class
  verifier's ROSTER_SHA line, set to the fixture roster's digest (the roster is written at the committed roster's
  path in the sandbox). This runs the callee end to end under the lock, the census and the hook.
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
ENS_REAL = PKG.parent
REPO_REAL = PKG.parents[6]
REL_ENS = ("docs", "orchestration", "state", "measurement-paper", "5d-community-20261024", "ensemble-20261207")
ROSTER_REL = ("docs", "orchestration", "state", "measurement-paper", "5d-community-20261024",
              "release-finegrid-20261207", "RELEASE-MANIFEST.tsv")
PY = sys.executable
PWN = "ensemble-ll5d-rerun-20261211T150000Z"
VD = "verify-20261211T170000Z"
PLAN_SHA = "ab" * 32
SCOPE = "SCOPE: stub scope line"

STUB_VERIFIER = r'''
import numpy  # noqa: F401 - imported at load, as the real class verifier does
LOADED = True
'''

STUB_L5 = r'''
import hashlib, importlib.util, json, os, sys, time
from pathlib import Path
PLAN = json.loads(Path(os.environ["VG_PLAN"]).read_text())
SCOPE_LIMIT = PLAN.get("scope_attr", "SCOPE: stub scope line")
WRITTEN = {}                                     # as verify_ll5d_class.run records write_x's digest
VERIFIER = Path(__file__).resolve().parent.parent / "class-verifier-20261209" / "ensemble_class_verify.py"

def main(argv=None):
    spec = importlib.util.spec_from_file_location("ensemble_class_verify", VERIFIER)   # as load_verifier does
    spec.loader.exec_module(importlib.util.module_from_spec(spec))
    val = lambda f: argv[argv.index(f) + 1]
    out = Path(val("--out"))
    with open(out.parent / "l5-called", "x") as fh:
        fh.write(json.dumps(argv))
    if PLAN.get("ctypes"):
        try:
            import ctypes
            ctypes.CDLL(None)
        except OSError:
            pass
    w = PLAN.get("write")
    if w:
        try:
            with open(w, "a") as fh:
                fh.write("x")
        except OSError:
            pass
    if PLAN.get("raise"):
        raise RuntimeError("stub callee failure")
    rc = PLAN.get("rc", 0)
    if PLAN.get("no_report"):
        return rc
    out.mkdir()
    classes = {}
    for slug in ("toys", "null-roles", "extras"):
        (out / slug).mkdir()
        c = {}
        for name, key in (("class-manifest.tsv", "manifest_sha256"), ("class-repeats.tsv", "repeats_sha256"),
                          ("class-verify.json", "report_sha256")):
            b = f"{slug} {name}\n".encode()
            with open(out / slug / name, "xb") as fh:
                fh.write(b)
            c[key] = hashlib.sha256(b).hexdigest()
        classes[slug] = c
    rec = {"schema": "ensemble-ll5d-class/1", "set": "rerun", "verdict": PLAN.get("verdict", "PASS"),
           "table_sha256": "7" * 64, "plan_sha256": val("--expect-plan-sha256"), "producer_commit": "c" * 40,
           "code": {"nd-unfolding/ensemble/ensemble_common.py": "e" * 64}, "pw": Path(val("--pw")).name,
           "classes": classes, "scope_limit": SCOPE_LIMIT}
    for k, v in PLAN.get("report", {}).items():
        if v is None:
            rec.pop(k, None)
        else:
            rec[k] = v
    text = PLAN.get("raw_record") or json.dumps(rec, indent=1, sort_keys=True) + "\n"
    with open(out / "ll5d-class.json", "x") as fh:
        fh.write(text)
    if not PLAN.get("no_written"):
        WRITTEN.update(path=str(out / "ll5d-class.json"), sha256=hashlib.sha256(text.encode()).hexdigest())
    if PLAN.get("written_path"):
        WRITTEN["path"] = PLAN["written_path"]
    if PLAN.get("substitute"):                   # another writer's well-formed record, same fields, other bytes
        with open(out / "ll5d-class.json", "w") as fh:
            fh.write(json.dumps(rec, indent=2, sort_keys=True) + "\n")
    for rel in PLAN.get("rewrite", []):              # a class file changed after its digest was recorded
        with open(out / rel, "a") as fh:
            fh.write("changed\n")
    return True if rc == "bool" else False if rc == "false" else rc
'''


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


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


class Sandbox(unittest.TestCase):
    """The guard's bytes at its repository depth; subclasses put the callee beside it and build the PW."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.t = Path(self.tmp.name).resolve()
        self.ens = self.t.joinpath("repo", *REL_ENS)
        for d in ("verify-arrays-20261211", "class-verifier-20261209", "ll5d-class-verify-20261211"):
            (self.ens / d).mkdir(parents=True)
        self.guard = self.ens / "verify-arrays-20261211" / "verify_guard.py"
        self.guard.write_bytes(GUARD.read_bytes())
        self.plan_path = self.t / "plan.json"

    def tearDown(self):
        unlock(self.t)
        self.tmp.cleanup()

    def make_vdir(self, name=VD):
        self.vdir = self.pw / name
        self.vdir.mkdir(mode=0o700)
        self.out = self.vdir / "out"

    def argv(self, **over):
        d = {"--pw": str(self.pw), "--class": "rerun", "--vdir": str(self.vdir), "--mode": "ll5d-rerun",
             "--expect-plan-sha256": self.plan_sha}
        d.update(over)
        out = []
        for k, v in d.items():
            if v is not None:
                out += [k, v]
        return out

    def go(self, plan=None, argv=None):
        self.plan_path.write_text(json.dumps(plan or {}))
        env = {"PATH": "/usr/bin:/bin", "HOME": os.environ.get("HOME", "/tmp"), "VG_PLAN": str(self.plan_path)}
        p = subprocess.run([PY, "-I", "-B", str(self.guard)] + (argv if argv is not None else self.argv()),
                           capture_output=True, text=True, env=env, cwd=str(self.t), timeout=300)
        self.so, self.se, self.rc = p.stdout, p.stderr, p.returncode
        gj = self.out / "guard.json"
        try:
            self.rec = json.loads(gj.read_text()) if gj.is_file() else None
        except ValueError:
            self.rec = None
        return self.rc


class StubCallee(Sandbox):

    def setUp(self):
        super().setUp()
        (self.ens / "class-verifier-20261209" / "ensemble_class_verify.py").write_text(STUB_VERIFIER)
        (self.ens / "ll5d-class-verify-20261211" / "verify_ll5d_class.py").write_text(STUB_L5)
        self.pw = self.t / PWN
        (self.pw / "main" / "task-0" / "m").mkdir(parents=True)
        self.product = self.pw / "main" / "task-0" / "m" / "ll5d_g18_toy_all_1.npz"
        self.product.write_bytes(b"PRODUCT")
        (self.pw / "preflight").mkdir()
        (self.pw / "preflight" / "preflight.json").write_text("{}\n")
        self.plan_sha = PLAN_SHA
        self.make_vdir()

    def called(self):
        f = self.out / "l5-called"
        return json.loads(f.read_text()) if f.is_file() else None

    def assertRefusedBeforeCallee(self, needle):
        self.assertEqual(self.rc, 2, f"{self.so}\n{self.se}")
        self.assertFalse(self.out.exists(), "out/ was made before a refusal")
        self.assertIn(needle, self.se)

    # ------------------------------------------------------------------------------------------ the clean path
    def test_a_clean_run_passes_with_the_exact_argv_and_records_the_digest(self):
        self.assertEqual(self.go(), 0, f"{self.so}\n{self.se}")
        want = ["--pw", str(self.pw), "--expect-plan-sha256", PLAN_SHA, "--out", str(self.out / "ll5d")]
        self.assertEqual(self.called(), want)
        r = self.rec
        self.assertEqual((r["schema"], r["mode"], r["set"], r["verdict"], r["exit"], r["ll5d_rc"]),
                         ("verify-arrays-guard-ll5d-rerun/1", "ll5d-rerun", "rerun", "PASS", 0, 0))
        self.assertEqual(r["ll5d_argv"], want)
        self.assertEqual(r["plan_sha256"], PLAN_SHA)
        self.assertEqual(r["ll5d_class_sha256"], sha(self.out / "ll5d" / "ll5d-class.json"))
        self.assertTrue(r["ll5d_class_json"])
        self.assertIsNone(r["ll5d_class_json_problem"])
        self.assertTrue(r["census_unchanged"])
        self.assertEqual(r["blocked"], [])
        self.assertTrue(r["ll5d_class_verifier"].endswith("ll5d-class-verify-20261211/verify_ll5d_class.py"))
        for k in ("class", "class_manifest", "class_manifest_rc", "verifier_rc", "argv_mismatch"):
            self.assertNotIn(k, r)
        self.assertEqual(json.loads(self.so.strip().splitlines()[-1]),
                         {"guard": "PASS", "exit": 0, "census_unchanged": True, "blocked": 0, "mode": "ll5d-rerun",
                          "ll5d_rc": 0})

    def test_numpy_is_imported_inside_the_load_window(self):
        """The stub verifier imports numpy at load, and the stub callee re-runs that module as load_verifier does:
        the re-run must come from the import cache, so no ctypes event is blocked."""
        self.assertEqual(self.go(), 0, self.se)
        self.assertEqual(self.rec["blocked"], [])

    def test_the_pw_is_write_locked_after_the_run(self):
        self.go()
        for q in (self.product, self.product.parent, self.pw / "preflight" / "preflight.json", self.pw):
            self.assertEqual(os.lstat(q).st_mode & 0o222, 0, q)
        self.assertGreater(self.rec["write_lock_changed"], 0)

    # ------------------------------------------------------------------------------------------ return codes
    def test_an_incomplete_or_failed_class_is_exit_3(self):
        for verdict in ("INCOMPLETE", "FAIL"):
            with self.subTest(verdict=verdict):
                unlock(self.pw)
                self.make_vdir(f"verify-20261211T17000{('INCOMPLETE', 'FAIL').index(verdict) + 1}Z")
                self.assertEqual(self.go({"rc": 3, "verdict": verdict}), 3, self.se)
                self.assertEqual((self.rec["verdict"], self.rec["ll5d_rc"]), ("NOT PASS", 3))
                self.assertTrue(self.rec["ll5d_class_json"], self.rec["ll5d_class_json_problem"])

    def test_a_verdict_that_disagrees_with_the_return_code_is_flagged(self):
        self.assertEqual(self.go({"rc": 3, "verdict": "PASS"}), 3)
        self.assertIn("disagrees", self.rec["ll5d_class_json_problem"])
        unlock(self.pw)
        self.make_vdir("verify-20261211T170001Z")
        self.assertEqual(self.go({"rc": 0, "verdict": "FAIL"}), 2)
        self.assertIn("disagrees", self.rec["ll5d_class_json_problem"])

    def test_a_refusal_an_exception_or_a_bool_is_exit_2(self):
        for i, plan in enumerate(({"rc": 2, "no_report": True}, {"raise": True}, {"rc": "bool"}, {"rc": 1})):
            with self.subTest(plan=plan):
                unlock(self.pw)
                self.make_vdir(f"verify-20261211T17010{i}Z")
                self.assertEqual(self.go(plan), 2, self.se)
                self.assertEqual(self.rec["verdict"], "NOT PASS")
                self.assertFalse(self.rec["ll5d_class_json"])

    def test_a_false_return_is_exit_2_and_flags_the_record(self):
        """False == 0 in Python: the record check and the exit must both treat a bool as no return code."""
        self.assertEqual(self.go({"rc": "false"}), 2, self.se)
        self.assertIs(self.rec["ll5d_rc"], False)
        self.assertFalse(self.rec["ll5d_class_json"])
        self.assertIn("disagrees", self.rec["ll5d_class_json_problem"])

    def test_a_verdict_outside_the_three_is_flagged_with_either_return_code(self):
        for i, rc in enumerate((0, 3)):
            with self.subTest(rc=rc):
                unlock(self.pw)
                self.make_vdir(f"verify-20261211T17400{i}Z")
                self.go({"rc": rc, "report": {"verdict": "MAYBE"}})
                self.assertEqual(self.rc, 2 if rc == 0 else 3, self.se)
                self.assertIn("disagrees", self.rec["ll5d_class_json_problem"])

    def test_a_callee_without_a_scope_line_never_matches(self):
        """A callee whose SCOPE_LIMIT is absent (None) or empty cannot validate a record that carries the same."""
        for i, (attr, rec_scope) in enumerate(((None, None), ("", ""))):
            with self.subTest(attr=attr):
                unlock(self.pw)
                self.make_vdir(f"verify-20261211T17500{i}Z")
                self.go({"scope_attr": attr, "report": {"scope_limit": rec_scope}})
                self.assertEqual(self.rc, 2, self.se)
                self.assertIn("scope_limit", self.rec["ll5d_class_json_problem"])

    def test_the_callee_gets_the_resolved_pw(self):
        alias = self.t / "alias"
        alias.symlink_to(self.t)
        self.assertEqual(self.go(argv=self.argv(**{"--pw": str(alias / PWN)})), 0, self.se)
        self.assertEqual(self.called()[1], str(self.pw))
        self.assertEqual(self.rec["ll5d_argv"][1], str(self.pw))

    def test_the_bool_return_is_recorded_as_given(self):
        self.go({"rc": "bool"})
        self.assertIs(self.rec["ll5d_rc"], True)

    # ------------------------------------------------------------------------------------------ the record
    def test_each_planted_record_fault_is_exit_2_with_its_reason(self):
        CG = "is not what run_ll5d_launch.class_gate compares"
        cases = [({"report": {"schema": "ensemble-ll5d-class/0"}}, "not an ensemble-ll5d-class/1 record"),
                 ({"report": {"set": "new"}}, "of set rerun"),
                 ({"report": {"plan_sha256": "cd" * 32}}, "its plan_sha256"),
                 ({"report": {"pw": "ensemble-ll5d-rerun-20261211T000000Z"}}, "its pw"),
                 ({"report": {"scope_limit": "SCOPE: another line"}}, "scope_limit"),
                 ({"report": {"scope_limit": None}}, "scope_limit"),
                 ({"report": {"table_sha256": "X" * 64}}, CG),
                 ({"report": {"code": {}}}, CG),
                 ({"report": {"code": {"nd-unfolding/ensemble/ensemble_common.py": "e" * 63}}}, CG),
                 ({"report": {"code": {"nd-unfolding/ensemble/ensemble_common.py": 7}}}, CG),
                 ({"report": {"producer_commit": "c" * 39}}, CG),
                 ({"report": {"producer_commit": None}}, CG),
                 ({"report": {"classes": {"toys": {}, "null-roles": {}}}}, "its classes"),
                 ({"rewrite": ["toys/class-verify.json"]}, "toys report_sha256"),
                 ({"rewrite": ["extras/class-manifest.tsv"]}, "extras manifest_sha256"),
                 ({"rewrite": ["null-roles/class-repeats.tsv"]}, "null-roles repeats_sha256")]
        for i, (plan, needle) in enumerate(cases):
            with self.subTest(plan=plan):
                unlock(self.pw)
                self.make_vdir(f"verify-20261211T1720{i:02d}Z")
                self.assertEqual(self.go(plan), 2, f"{plan}: {self.se}")
                self.assertFalse(self.rec["ll5d_class_json"])
                self.assertIsNone(self.rec["ll5d_class_sha256"])
                self.assertIn(needle, self.rec["ll5d_class_json_problem"])

    def test_a_record_other_than_the_callees_written_bytes_is_exit_2(self):
        """ll5d read 2, finding 3: a well-formed record whose bytes are not the ones the callee wrote in process (a
        substitution), no WRITTEN record, or a WRITTEN path other than out/ll5d/ll5d-class.json: no certified digest."""
        for i, plan in enumerate(({"substitute": True}, {"no_written": True}, {"written_path": "/elsewhere/ll5d-class.json"})):
            with self.subTest(plan=plan):
                unlock(self.pw)
                self.make_vdir(f"verify-20261211T1730{i:02d}Z")
                self.assertEqual(self.go(plan), 2, f"{plan}: {self.se}")
                self.assertFalse(self.rec["ll5d_class_json"])
                self.assertIsNone(self.rec["ll5d_class_sha256"])
                self.assertIn("not the record the callee wrote in this process", self.rec["ll5d_class_json_problem"])

    def test_a_non_json_record_is_exit_2(self):
        self.go({"report": {}})                       # baseline passes
        self.assertEqual(self.rc, 0)
        unlock(self.pw)
        self.make_vdir("verify-20261211T173000Z")
        self.go({"raw_record": "not json\n"})          # the callee's own bytes (WRITTEN agrees), not JSON
        self.assertEqual(self.rc, 2)
        self.assertIn("JSONDecodeError", self.rec["ll5d_class_json_problem"])

    # ------------------------------------------------------------------------------------------ confinement
    def test_a_write_outside_out_is_blocked_exit_4(self):
        self.assertEqual(self.go({"write": str(self.pw / "planted.txt")}), 4, self.se)
        self.assertTrue(any("planted.txt" in b for b in self.rec["blocked"]))
        self.assertFalse((self.pw / "planted.txt").exists())

    def test_a_planted_guard_json_makes_the_exit_2(self):
        self.assertEqual(self.go({"write": str(self.out / "guard.json")}), 2, self.so + self.se)
        self.assertIn("guard.json not written", self.se)

    def test_ctypes_after_the_load_is_blocked_exit_4(self):
        self.assertEqual(self.go({"ctypes": True}), 4, self.se)
        self.assertTrue(any(b.startswith("ctypes.") for b in self.rec["blocked"]))

    # ------------------------------------------------------------------------------------------ usage and the PW
    def test_usage_refusals(self):
        cases = [self.argv(**{"--expect-plan-sha256": None}),
                 self.argv(**{"--expect-plan-sha256": "AB" * 32}),
                 self.argv(**{"--expect-plan-sha256": "ab" * 31}),
                 self.argv(**{"--class": "universes"}),
                 self.argv(**{"--mode": "verify"}),
                 self.argv(**{"--mode": "second-reader"}),
                 self.argv(**{"--manifest": str(self.pw / "x")}),
                 self.argv(**{"--expect-table-sha256": "0" * 64})]
        for argv in cases:
            with self.subTest(argv=argv):
                self.go(argv=argv)
                self.assertRefusedBeforeCallee("STOP")
                self.assertIsNone(self.called())

    def test_ll5d_mode_refuses_an_arrays_a_pw(self):
        other = self.t / "ensemble-arraysa-universes-20261211T033148Z"
        other.mkdir()
        self.pw = other
        self.make_vdir()
        self.go()
        self.assertRefusedBeforeCallee("only that mode does")

    def test_ll5d_mode_refuses_a_new_set_pw(self):
        other = self.t / "ensemble-ll5d-new-20261211T150000Z"
        other.mkdir()
        self.pw = other
        self.make_vdir()
        self.go()
        self.assertRefusedBeforeCallee("only that mode does")

    def test_verify_mode_refuses_an_ll5d_pw(self):
        self.go(argv=self.argv(**{"--mode": "verify", "--class": "universes", "--expect-plan-sha256": None}))
        self.assertRefusedBeforeCallee("only that mode does")

    def test_an_ll5d_debug_pw_refuses(self):
        dbg = self.t / "ensemble-debug-ll5d-rerun-20261211T150000Z"
        dbg.mkdir()
        self.pw = dbg
        self.make_vdir()
        self.go()
        self.assertRefusedBeforeCallee("debug PW")


class Units(unittest.TestCase):
    """In-process checks of single functions (the module is imported; its audit hook is installed only by run())."""

    @classmethod
    def setUpClass(cls):
        import importlib.util
        spec = importlib.util.spec_from_file_location("verify_guard_under_test_l5", GUARD)
        cls.vg = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.vg)

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.d = Path(self.tmp.name).resolve()
        self.f = self.d / "ll5d-class.json"
        self.f.write_text("{}\n")

    def tearDown(self):
        self.tmp.cleanup()

    def test_read_plain_reads_a_plain_file(self):
        self.assertEqual(self.vg.read_plain(self.f), b"{}\n")

    def test_read_plain_refuses_a_second_link_and_a_symlink(self):
        os.link(self.f, self.d / "alias.json")
        with self.assertRaises(ValueError) as cm:
            self.vg.read_plain(self.f)
        self.assertIn("one link", str(cm.exception))
        os.unlink(self.d / "alias.json")
        (self.d / "s.json").symlink_to(self.f)
        with self.assertRaises(ValueError):
            self.vg.read_plain(self.d / "s.json")

    def test_read_plain_opens_no_follow_and_non_blocking(self):
        seen, real = [], os.open
        def spy(p, flags, *rest):
            seen.append(flags)
            return real(p, flags, *rest)
        self.vg.os.open = spy
        try:
            self.vg.read_plain(self.f)
        finally:
            self.vg.os.open = real
        self.assertEqual(len(seen), 1)
        self.assertTrue(seen[0] & os.O_NOFOLLOW and seen[0] & os.O_NONBLOCK, oct(seen[0]))

    def test_read_plain_refuses_an_identity_change_between_lstat_and_open(self):
        real = os.fstat
        def other(fd):
            s = real(fd)
            return os.stat_result((s.st_mode, s.st_ino + 1) + tuple(s)[2:])
        self.vg.os.fstat = other
        try:
            with self.assertRaises(ValueError) as cm:
                self.vg.read_plain(self.f)
        finally:
            self.vg.os.fstat = real
        self.assertIn("changed between its lstat and its open", str(cm.exception))

    def test_exit_code_l5(self):
        e = self.vg.exit_code_l5
        self.assertEqual([e(0, True, True, True), e(3, True, True, True), e(1, True, True, True),
                          e(True, True, True, True), e("exception x", True, True, True), e(0, False, True, True),
                          e(3, False, True, True), e(0, True, True, False), e(0, True, False, True),
                          e(False, True, True, True)],
                         [0, 3, 2, 2, 2, 2, 3, 2, 5, 2])
        self.vg.BLOCKED.append("x")
        try:
            self.assertEqual(e(0, True, True, True), 4)
        finally:
            self.vg.BLOCKED.clear()

    def test_ll5d_problem_never_raises(self):
        a = type("A", (), {"expect_plan_sha256": PLAN_SHA})()
        why, digest = self.vg.ll5d_problem(self.d / "absent", self.d, a, 0)
        self.assertIn("FileNotFoundError", why)
        self.assertIsNone(digest)


class RealCallee(Sandbox):
    """The real callee chain on a fixture production PW (test_verify_ll5d_class.Fixture)."""

    def setUp(self):
        super().setUp()
        sys.path.insert(0, str(ENS_REAL / "ll5d-class-verify-20261211"))
        import test_verify_ll5d_class as tv
        fx = tv.Fixture(self.t)
        self.pw, self.plan_sha = fx.pw, fx.plan_ref["sha256"]
        self.fx = fx
        rel_v = ("class-verifier-20261209", "ensemble_class_verify.py")
        real_v = ENS_REAL.joinpath(*rel_v).read_text()
        line = next(x for x in real_v.splitlines() if x.startswith("ROSTER_SHA = "))
        patched = real_v.replace(line, f'ROSTER_SHA = "{sha(fx.roster)}"', 1)
        self.assertEqual(sum(a != b for a, b in zip(real_v.splitlines(), patched.splitlines())), 1)
        self.ens.joinpath(*rel_v).write_text(patched)
        (self.ens / "ll5d-class-verify-20261211" / "verify_ll5d_class.py").write_bytes(
            (ENS_REAL / "ll5d-class-verify-20261211" / "verify_ll5d_class.py").read_bytes())
        common = self.t / "repo" / "nd-unfolding" / "ensemble" / "ensemble_common.py"
        common.parent.mkdir(parents=True)
        common.write_bytes((REPO_REAL / "nd-unfolding" / "ensemble" / "ensemble_common.py").read_bytes())
        roster = self.t.joinpath("repo", *ROSTER_REL)
        roster.parent.mkdir(parents=True)
        roster.write_bytes(fx.roster.read_bytes())
        self.make_vdir()

    def test_the_real_callee_refuses_until_its_caller_pins_an_input_table(self):
        """DIR-RULING-RELEASE-B-GAP-1218 (director 2026-12-18): the release verifier's (B) branch needs a caller-pinned
        --input-table, and verify_ll5d_class.py passes none yet, so the LL5D route refuses (exit 2) and no LL5D (B)
        verdict is possible. ens-build's caller PR (D02, PR:head 2026-12-19T18:00Z) supplies the table and restores
        test_the_real_callee_passes_under_the_guard below as a live PASS test."""
        self.assertEqual(self.go(), 2, f"{self.so}\n{self.se}")
        self.assertEqual((self.rec["ll5d_rc"], self.rec["ll5d_class_json"], self.rec["blocked"]), (2, False, []))
        self.assertIn("a (B) class needs --input-table and --expect-input-table-sha256", self.se)
        self.assertIn("STOP: Refused: the class verifier refused LL5D", self.se)

    @unittest.skip("DIR-RULING-RELEASE-B-GAP-1218: refuses until ens-build's LL5D input-table caller PR")
    def test_the_real_callee_passes_under_the_guard(self):
        self.assertEqual(self.go(), 0, f"{self.so}\n{self.se}")
        r = self.rec
        self.assertEqual((r["verdict"], r["ll5d_rc"], r["blocked"], r["census_unchanged"]), ("PASS", 0, [], True))
        self.assertTrue(r["ll5d_class_json"], r["ll5d_class_json_problem"])
        rec = json.loads((self.out / "ll5d" / "ll5d-class.json").read_text())
        self.assertEqual((rec["verdict"], rec["n_members"], rec["plan_sha256"]), ("PASS", 8, self.plan_sha))
        self.assertEqual(r["ll5d_class_sha256"], sha(self.out / "ll5d" / "ll5d-class.json"))
        self.assertIn("SCOPE: C-UNION", self.so)

    def test_a_wrong_plan_sha_is_the_callees_refusal_exit_2(self):
        self.plan_sha = "0" * 64
        self.assertEqual(self.go(), 2, self.se)
        self.assertEqual((self.rec["ll5d_rc"], self.rec["ll5d_class_json"], self.rec["blocked"]), (2, False, []))
        self.assertIn("STOP", self.se)


if __name__ == "__main__":
    unittest.main(verbosity=1)
