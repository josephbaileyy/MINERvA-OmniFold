#!/usr/bin/env python3
"""Tests of verify_guard.py --mode f0 (local; no NERSC).  Run: python3 -B tests/test_verify_guard_f0.py

The harness of test_verify_guard_ll5d.py (a sandbox at the repository's depth holding the guard's bytes; the guard in a
subprocess, since its audit hook cannot be removed).
- Stub cases (``StubCallee``): a STUB verify_f0_class.py at the path the guard loads, stub verifiers that import numpy
  at load, and a JSON plan (env VG_PLAN) telling the stub what to return and what record to write.
- Real cases (``RealCallee``): the REAL verify_f0_class.py, class_verify_f0.py, ensemble_class_verify.py and
  ensemble_common.py on test_class_verify_f0.F0Fixture's members under an eav139-f0-submit-<UTC> PW, with a sandbox
  F0 tree (gate receipt, fetch and submit s.out, f0_preverdict.py, f0-members.json). The changes from the committed
  bytes are one line each: the release verifier's ROSTER_SHA (the fixture roster) and verify_f0_class's
  F0_MEMBERS_SHA (the fixture table).
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_verify_guard_ll5d as L  # noqa: E402

PKG, ENS_REAL, REPO_REAL, sha, unlock = L.PKG, L.ENS_REAL, L.REPO_REAL, L.sha, L.unlock
PWN = "eav139-f0-submit-20261219T010203Z"
VD = "verify-20261219T170000Z"
GATE_DIR = "preverdict-run-20261219"
GD_GOOD = ("preverdict-run-20261220-b", "preverdict-run-20261220-a", "preverdict-run-20261220-z", GATE_DIR)
GD_BAD = ("preverdict-run-20261220-bb", "preverdict-run-20261220-B", "preverdict-run-20261220b",
          "preverdict-run-20261220-", "preverdict-run-20261220--b", "preverdict-run-20261220-1",
          "preverdict-run-20261220-b/", "preverdict-run-20261220-b;x", "preverdict-run-20261220-b ",
          "preverdict-run-20261220-b\n", "preverdict-run-20261220-\u00e9", "xpreverdict-run-20261220-b")
# DIR-RULING-F0-GATEDIR-SUFFIX-1220: at most one -<a-z> suffix; -bb, -B, a bare suffix, trailing text refused
GATE_SHA = "cd" * 32
GATES_REL = (ENS_REAL / "f0-20261213" / "gates").relative_to(REPO_REAL).as_posix()   # the callee's F0/gates

STUB_F0 = r'''
import hashlib, importlib.util, json, os, sys
from pathlib import Path
PLAN = json.loads(Path(os.environ["VG_PLAN"]).read_text())
SCOPE_LIMIT = PLAN.get("scope_attr", "SCOPE: stub f0 scope")
WRITTEN = {}
CONSUMER = Path(__file__).resolve().parent.parent / "class-verifier-20261209" / "class_verify_f0.py"

def main(argv=None):
    spec = importlib.util.spec_from_file_location("class_verify_f0", CONSUMER)    # as verify_f0_class.load does
    spec.loader.exec_module(importlib.util.module_from_spec(spec))
    val = lambda f: argv[argv.index(f) + 1]
    out = Path(val("--out"))
    with open(out.parent / "f0-called", "x") as fh:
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
    rc = PLAN.get("rc", 0)
    if PLAN.get("no_report"):
        return rc
    out.mkdir()
    rec = {"schema": "ensemble-f0-class/1", "mode": "f0-gate-rows", "pw": Path(val("--pw")).name,
           "verdict": PLAN.get("verdict", {0: "SCOPED_PASS", 3: "SCOPED_INCOMPLETE"}.get(rc, "x")),
           "consumer_rc": rc, "claim": "rows 1-4 (222 of 8,545)", "scope_limit": SCOPE_LIMIT,
           "gate": {"path": (Path(__file__).resolve().parent.parent / "f0-20261213" / "gates" / val("--gate-dir") /
                             "out.txt").relative_to(Path(__file__).resolve().parents[7]).as_posix(),
                    "sha256": val("--expect-gate-sha256")}}
    for name, key in (("class-manifest.tsv", "manifest_sha256"), ("class-inputs.tsv", "inputs_sha256"),
                      ("class-verify.json", "report_sha256")):
        b = f"{name}\n".encode()
        with open(out / name, "xb") as fh:
            fh.write(b)
        rec[key] = hashlib.sha256(b).hexdigest()
    for k, v in PLAN.get("report", {}).items():
        rec[k] = v
    text = json.dumps(rec, indent=1, sort_keys=True) + "\n"
    with open(out / "f0-class.json", "x") as fh:
        fh.write(text)
    if not PLAN.get("no_written"):
        WRITTEN.update(path=PLAN.get("written_path", str(out / "f0-class.json")),
                       sha256=PLAN.get("written_sha", hashlib.sha256(text.encode()).hexdigest()))
    return rc
'''


class Sandbox(L.Sandbox):
    def setUp(self):
        super().setUp()
        (self.ens / "f0-class-verify-20261219").mkdir()

    def argv(self, **over):
        d = {"--pw": str(self.pw), "--class": "f0", "--vdir": str(self.vdir), "--mode": "f0",
             "--gate-dir": GATE_DIR, "--expect-gate-sha256": self.gate_sha}
        d.update(over)
        out = []
        for k, v in d.items():
            if v is not None:
                out += [k, v]
        return out


class StubCallee(Sandbox):
    def setUp(self):
        super().setUp()
        (self.ens / "class-verifier-20261209" / "ensemble_class_verify.py").write_text(L.STUB_VERIFIER)
        (self.ens / "class-verifier-20261209" / "class_verify_f0.py").write_text(L.STUB_VERIFIER)
        (self.ens / "f0-class-verify-20261219" / "verify_f0_class.py").write_text(STUB_F0)
        self.pw = self.t / PWN
        (self.pw / "out-gpu-m").mkdir(parents=True)
        (self.pw / "out-gpu-m" / "m.npz").write_bytes(b"PRODUCT")
        self.gate_sha = GATE_SHA
        self.make_vdir(VD)

    def called(self):
        p = self.out / "f0-called"
        return json.loads(p.read_text()) if p.is_file() else None

    def test_a_clean_run_is_a_scoped_pass_never_a_bare_pass(self):
        self.assertEqual(self.go(), 0, f"{self.so}\n{self.se}")
        want = ["--pw", str(self.pw), "--gate-dir", GATE_DIR, "--expect-gate-sha256", GATE_SHA,
                "--out", str(self.out / "f0")]
        self.assertEqual(self.called(), want)
        r = self.rec
        self.assertEqual((r["schema"], r["mode"], r["verdict"], r["exit"], r["f0_rc"]),
                         ("verify-arrays-guard-f0/1", "f0", "SCOPED_PASS", 0, 0))
        self.assertEqual((r["f0_argv"], r["gate_dir"], r["gate_sha256"]), (want, GATE_DIR, GATE_SHA))
        self.assertEqual(r["f0_class_sha256"], sha(self.out / "f0" / "f0-class.json"))
        self.assertTrue(r["f0_class_json"], r["f0_class_json_problem"])
        self.assertEqual((r["census_unchanged"], r["blocked"]), (True, []))
        for k in ("class_manifest", "class_manifest_rc", "verifier_rc", "argv_mismatch"):
            self.assertNotIn(k, r)
        summary = json.loads(self.so.strip().splitlines()[-1])
        self.assertEqual(summary, {"guard": "SCOPED_PASS", "exit": 0, "census_unchanged": True, "blocked": 0,
                                   "mode": "f0", "f0_rc": 0})
        bare = re.compile(r"\bPASS\b(?!_)")               # a downstream class-verdict reader's PASS
        self.assertIsNone(re.search(r"(?<![_A-Z])PASS\b", r["verdict"]))
        self.assertIsNone(bare.search(json.dumps(summary["guard"]).replace("SCOPED_PASS", "")))
        self.assertNotIn('"PASS"', (self.out / "guard.json").read_text())

    def test_the_callee_gets_the_resolved_pw(self):
        alias = self.t / "alias"
        alias.symlink_to(self.t)
        self.assertEqual(self.go(argv=self.argv(**{"--pw": str(alias / PWN)})), 0, self.se)
        self.assertEqual(self.called()[1], str(self.pw))
        self.assertEqual(self.rec["f0_argv"][1], str(self.pw))

    def test_an_incomplete_scope_is_exit_3(self):
        self.assertEqual(self.go({"rc": 3}), 3, self.se)
        self.assertEqual((self.rec["verdict"], self.rec["f0_rc"]), ("NOT PASS", 3))
        self.assertTrue(self.rec["f0_class_json"], self.rec["f0_class_json_problem"])

    def test_a_record_that_disagrees_or_is_not_this_run_s_is_exit_2(self):
        cases = [({"rc": 0, "verdict": "PASS"}, "disagrees"), ({"rc": 3, "verdict": "SCOPED_PASS"}, "disagrees"),
                 ({"report": {"pw": "eav139-f0-submit-20261219T000000Z"}}, "not this run's"),
                 ({"report": {"gate": {"path": f"{GATES_REL}/preverdict-run-20261218/out.txt", "sha256": GATE_SHA}}},
                  "not this run's"),
                 ({"report": {"gate": {"path": f"x/gates/{GATE_DIR}/out.txt", "sha256": GATE_SHA}}},
                  "not this run's"),                  # the right directory under another package's gates/
                 ({"report": {"gate": {"path": f"{GATES_REL}/{GATE_DIR}/out.txt", "sha256": "0" * 64}}},
                  "not this run's"),                  # the guard's own gate-sha check (ibu-chi M4)
                 ({"report": {"consumer_rc": 3}}, "disagrees"),            # verdict == token, consumer_rc not (M7)
                 ({"rc": False}, "disagrees"),        # a bool is not a return code (M6)
                 ({"report": {"claim": "the F0 class"}}, "not a rows claim"),
                 ({"report": {"manifest_sha256": "0" * 64}}, "manifest_sha256"),
                 ({"report": {"scope_limit": "SCOPE: another"}}, "scope_limit"), ({"no_written": True}, "WRITTEN"),
                 ({"scope_attr": None, "report": {"scope_limit": None}}, "scope_limit"),   # no SCOPE_LIMIT at all
                 ({"written_sha": "0" * 64}, "WRITTEN"), ({"written_path": "/elsewhere/f0-class.json"}, "WRITTEN"),
                 ({"report": {"schema": "ensemble-ll5d-class/1"}}, "record of mode f0-gate-rows"),
                 ({"report": {"mode": "f0-gate-full"}}, "record of mode f0-gate-rows"),
                 ({"report": {"inputs_sha256": "0" * 64}}, "inputs_sha256"),
                 ({"report": {"report_sha256": "0" * 64}}, "report_sha256")]
        for i, (plan, needle) in enumerate(cases):
            with self.subTest(plan=plan):
                unlock(self.pw)
                self.make_vdir(f"verify-20261219T1701{i:02d}Z")
                rc = self.go(plan)
                self.assertIn(rc, (2, 3), self.se)
                self.assertFalse(self.rec["f0_class_json"])
                self.assertNotEqual(self.rec["verdict"], "SCOPED_PASS")
                if needle:
                    self.assertIn(needle, self.rec["f0_class_json_problem"])

    def test_a_refusal_or_another_code_is_exit_2(self):
        for i, plan in enumerate(({"rc": 2, "no_report": True}, {"rc": 1})):
            with self.subTest(plan=plan):
                unlock(self.pw)
                self.make_vdir(f"verify-20261219T17020{i}Z")
                self.assertEqual(self.go(plan), 2, self.se)

    def test_a_write_outside_out_is_blocked(self):
        self.assertEqual(self.go({"write": str(self.pw / "out-gpu-m" / "m.npz")}), 4, self.se)
        self.assertTrue(self.rec["blocked"])

    def test_a_planted_guard_json_makes_the_exit_2(self):
        """The exit is recomputed after guard.json's exclusive write, never the record's pre-write "exit"."""
        self.assertEqual(self.go({"write": str(self.out / "guard.json")}), 2, self.so + self.se)
        self.assertIn("guard.json not written", self.se)

    def test_ctypes_after_the_load_is_blocked_exit_4(self):
        """The load window closes before main runs: main's ctypes.dlopen(None), the one event the window admits, is
        blocked."""
        self.assertEqual(self.go({"ctypes": True}), 4, self.se)
        self.assertTrue(any(b.startswith("ctypes.") for b in self.rec["blocked"]))

    def test_the_gate_dir_takes_one_lowercase_suffix(self):
        for gd in GD_BAD:
            with self.subTest(bad=gd):
                self.assertEqual(self.go(argv=self.argv(**{"--gate-dir": gd})), 2, self.se)
                self.assertIn("STOP: --mode f0 takes", self.se)
                self.assertFalse(self.out.exists())
        for gd in GD_GOOD:
            with self.subTest(good=gd):
                self.go(argv=self.argv(**{"--gate-dir": gd}))
                self.assertNotIn("STOP: --mode f0 takes", self.se)

    def test_the_arguments(self):
        bad = [{"--class": "rerun"}, {"--gate-dir": None}, {"--expect-gate-sha256": None},
               {"--gate-dir": "preverdict-run-2026121"}, {"--expect-gate-sha256": "AB" * 32},
               {"--expect-plan-sha256": "ab" * 32}, {"--mode": "verify"}, {"--mode": "ll5d-rerun"}]
        for over in bad:
            with self.subTest(over=over):
                self.assertEqual(self.go(argv=self.argv(**over)), 2, self.se)
                self.assertFalse(self.out.exists())
        for over in ({"--mode": "verify", "--expect-gate-sha256": None}, {"--mode": "verify", "--gate-dir": None}):
            with self.subTest(over=over):              # another mode given ONE f0 argument: main()'s STOP (ibu-chi M15)
                self.assertEqual(self.go(argv=self.argv(**over)), 2, self.se)
                self.assertIn("no other mode takes either", self.se)
                self.assertFalse(self.out.exists())

    def test_only_mode_f0_takes_an_f0_pw_and_it_takes_only_one(self):
        argv = self.argv(**{"--mode": "verify", "--class": "universes", "--gate-dir": None,
                            "--expect-gate-sha256": None})
        self.assertEqual(self.go(argv=argv), 2, self.se)
        self.assertIn("--mode f0 takes an eav139-f0-submit-<UTC> PW", self.se)
        other = self.t / "eav139-f0-smoke-20261219T010203Z"
        self.pw.rename(other)
        self.pw = other
        self.make_vdir(VD) if not (other / VD).exists() else setattr(self, "vdir", other / VD)
        self.out = self.vdir / "out"
        self.assertEqual(self.go(), 2, self.se)
        self.assertIn("--mode f0 takes an eav139-f0-submit-<UTC> PW", self.se)


class RealCallee(Sandbox):
    """The real chain on the F0 consumer's fixture, end to end under the lock, the census and the hook."""

    def setUp(self):
        super().setUp()
        sys.path.insert(0, str(ENS_REAL / "class-verifier-20261209"))
        import test_class_verify_f0 as TF
        fx = TF.F0Fixture(self.t, n=3, extra=1)
        self.pw = self.t / PWN
        fx.root.rename(self.pw)
        fx.root = self.pw
        f0 = self.ens / "f0-20261213"
        (f0 / "gates" / "tables").mkdir(parents=True)
        (f0 / "gates" / "f0_preverdict.py").write_text("# the gate (fixture)\n")
        code = sha(f0 / "gates" / "f0_preverdict.py")
        for name, rel, raw in (("fetch", "fetch-run-x/fetch-x/s.out", b"== FETCH (fixture)\n"),
                               ("anchor", "fetch-run-y/fetch-y/s.out", b"== ANCHOR (fixture)\n"),
                               ("submit", "submit-run-x/submit-x/s.out", f"SUBMITTED PW={self.pw}\n".encode())):
            p = f0 / rel
            p.parent.mkdir(parents=True)
            p.write_bytes(raw)
            setattr(fx, name, p)
        npz = {line.split("\t")[1] for line in fx.inputs_table.read_text().splitlines()[2:]}.pop()
        members = [{"name": r["member"][:-4], "product": r["member"], "reference": {"sha256": r["reference_sha256"]},
                    "row": 1, "argv": ["p", "--", "--npz", "/s/in.npz", "--expect-npz-sha256", npz],
                    "reads": [{"kind": "staged", "path": "/s/in.npz", "sha256": npz}]} for r in fx.rows]
        table = f0 / "gates" / "tables" / "f0-members.json"
        table.write_text(json.dumps({"members": members}, indent=1) + "\n")
        g = fx.gate(code=code)
        gate = f0 / "gates" / GATE_DIR / "out.txt"
        gate.parent.mkdir()
        gate.write_bytes(g.read_bytes())
        self.gate_sha = sha(gate)
        # C-SAMECODE per writer (G5): the fixture writers' validation code sets, pinned as the tool pins its map
        samecode = self.ens / "f0-class-verify-20261219" / "samecode-validation.json"
        samecode.parent.mkdir(parents=True, exist_ok=True)
        samecode.write_bytes(fx.code_map().read_bytes())
        for rel, subs in (
                (("class-verifier-20261209", "ensemble_class_verify.py"),
                 (("ROSTER_SHA = ", f'ROSTER_SHA = "{sha(fx.roster)}"'),)),
                (("f0-class-verify-20261219", "verify_f0_class.py"),
                 (("F0_MEMBERS_SHA = ", f'F0_MEMBERS_SHA = "{sha(table)}"'),
                  ("SAMECODE_SHA = ", f'SAMECODE_SHA = "{sha(samecode)}"')))):
            real = patched = ENS_REAL.joinpath(*rel).read_text()
            for old_prefix, new in subs:
                line = next(x for x in patched.splitlines() if x.startswith(old_prefix))
                patched = patched.replace(line, new, 1)
            self.assertEqual(sum(a != b for a, b in zip(real.splitlines(), patched.splitlines())), len(subs))
            self.ens.joinpath(*rel).write_text(patched)
        (self.ens / "class-verifier-20261209" / "class_verify_f0.py").write_bytes(
            (ENS_REAL / "class-verifier-20261209" / "class_verify_f0.py").read_bytes())
        common = self.t / "repo" / "nd-unfolding" / "ensemble" / "ensemble_common.py"
        common.parent.mkdir(parents=True)
        common.write_bytes((REPO_REAL / "nd-unfolding" / "ensemble" / "ensemble_common.py").read_bytes())
        roster = self.t.joinpath("repo", *L.ROSTER_REL)
        roster.parent.mkdir(parents=True)
        roster.write_bytes(fx.roster.read_bytes())
        self.make_vdir(VD)

    def test_the_real_chain_is_a_scoped_pass_under_the_guard(self):
        self.assertEqual(self.go(), 0, f"{self.so}\n{self.se}")
        r = self.rec
        self.assertEqual((r["verdict"], r["f0_rc"], r["blocked"], r["census_unchanged"]), ("SCOPED_PASS", 0, [], True))
        self.assertTrue(r["f0_class_json"], r["f0_class_json_problem"])
        rec = json.loads((self.out / "f0" / "f0-class.json").read_text())
        self.assertEqual((rec["verdict"], rec["n_members"], rec["claim"]), ("SCOPED_PASS", 3, "rows 1 (3 of 4)"))
        self.assertIn("verdict=SCOPED_PASS", self.so)

    def test_a_wrong_gate_sha_is_the_callee_s_refusal_exit_2(self):
        self.gate_sha = "0" * 64
        self.assertEqual(self.go(), 2, self.se)
        self.assertEqual((self.rec["f0_rc"], self.rec["f0_class_json"], self.rec["blocked"]), (2, False, []))
        self.assertIn("STOP", self.se)


if __name__ == "__main__":
    unittest.main(verbosity=1)
