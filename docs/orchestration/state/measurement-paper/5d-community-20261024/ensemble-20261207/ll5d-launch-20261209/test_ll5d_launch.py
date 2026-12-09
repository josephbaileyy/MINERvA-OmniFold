"""Tests of the ll5d_b launch driver's gates on its run path (local; no NERSC). Run: python3 -B test_ll5d_launch.py [-v]

The director's rulings of 2026-12-09, each a test that fails if the rule is skipped:
- the pilot-part gate: a plan whose ``ll5d_pilot_part`` is unbound (or not members 8-9, or not PASS) refuses every
  set, ``rerun`` included;
- the relocation verdict: ``rerun-check`` receives PASS only from tier3's ``a3_relocation_check.py verify-verdict``
  exiting 0 and printing exactly ``PASS``; rc 3 (its STOP) and every other shape is a STOP of the driver;
- C-UNION (b): a member whose side file lacks a passing ``result_union_b`` (or ``truth_union_b`` for a role that
  carries the truth) is a STOP, even when the wrapper said PASS;
- C-RERUN: every rerun member's run path calls ``ens_ll5d_b.py rerun-check`` with the computed pins pair and the
  verified relocation verdict, and a failing rerun-check is a STOP.
"""
import hashlib
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import run_ll5d_launch as rl  # noqa: E402

OLD, NEW, VER = "a" * 64, "b" * 64, "c" * 64


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def put(root: Path, rel: str, raw: bytes) -> dict:
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(raw)
    return {"path": rel, "sha256": sha(raw)}


# ---------------------------------------------------------------------------------------- the pilot-part gate

class PilotPartGate(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.w = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def records(self, members=(8, 9), rc=0, verdict="PASS", rep_pass=True, pass_all=True):
        main = {"schema": "ensemble-pilot-run/1", "pass": "main", "pass_all": pass_all,
                "attempts": {f"m{m}": {"member": m, "rc": rc, "verdict": verdict} for m in members}}
        rep = {"schema": "ensemble-pilot-c-repeat/1", "pass": rep_pass,
               "attempts": {f"m{m}": {"pass": rep_pass} for m in members}}
        return {"main_record": put(self.w, "p/main.json", json.dumps(main).encode()),
                "c_repeat": put(self.w, "p/rep.json", json.dumps(rep).encode()),
                "attempts": [f"m{m}" for m in members]}

    def test_passes_on_members_8_and_9(self):
        self.assertEqual(rl.pilot_part_gate(self.records(), self.w), {"pass": True, "attempts": ["m8", "m9"]})

    def test_unbound_refuses(self):
        for g in ({}, {"main_record": None, "c_repeat": None, "attempts": None}):
            with self.assertRaisesRegex(rl.Refused, "UNBOUND: gate ll5d_pilot_part"):
                rl.pilot_part_gate(g, self.w)
        full = self.records()
        for k in full:
            with self.assertRaisesRegex(rl.Refused, "UNBOUND"):
                rl.pilot_part_gate({**full, k: None}, self.w)

    def test_wrong_members_fail_or_stop_refuses(self):
        for kw in ({"members": (7, 8)}, {"rc": 1}, {"verdict": "STOP"}, {"rep_pass": False}, {"pass_all": False}):
            with self.subTest(**{k: str(v) for k, v in kw.items()}), self.assertRaises(rl.Refused):
                rl.pilot_part_gate(self.records(**kw), self.w)

    def test_a_record_edited_after_binding_refuses(self):
        g = self.records()
        (self.w / "p/main.json").write_text("{}")
        with self.assertRaisesRegex(rl.Refused, "is not"):
            rl.pilot_part_gate(g, self.w)

    def test_check_plan_needs_the_gate_for_every_set(self):
        """A fully bound plan set with a null ll5d_pilot_part refuses, for rerun as well as new."""
        basis = put(self.w, "basis.txt", b"basis\n")
        sset = {"members_per_task": 1, "time_limit": "01:00:00", "array_max_concurrent": 1,
                "reservation_node_h": 100.0, "first_time_limit": "00:30:00", "scratch_need_kib": 1, "run_tag": "t",
                "basis": basis}
        table = {"members": [{"name": "x", "set": "rerun"}, {"name": "y", "set": "new"}],
                 "sources": {"a3": {"sha256": OLD}, "a2": {"sha256": OLD}}, "pins_pair": {"new": NEW},
                 "manifest_new_sha256": NEW}
        for which in ("rerun", "new"):
            plan = {"sets": {which: sset}, "gates": dict.fromkeys(rl.PLAN_GATES)}
            with self.subTest(which=which), self.assertRaisesRegex(rl.Refused, "UNBOUND: gate ll5d_pilot_part"):
                rl.check_plan(plan, which, table, {"sha256": OLD}, self.w, None)

    def test_a_plan_with_other_gates_refuses(self):
        """A plan that still carries a debug_run gate (or lacks one of its gates) refuses before anything is read:
        the debug receipt is --debug-receipt, never a plan field (the director, 2026-12-09)."""
        sset = {"members_per_task": 1}
        for gates in ({**dict.fromkeys(rl.PLAN_GATES), "debug_run": {"rerun": None, "new": None}},
                      dict.fromkeys(rl.PLAN_GATES - {"a2_binding"}), {}):
            with self.subTest(gates=sorted(gates)), self.assertRaisesRegex(rl.Refused, "the plan's gates are"):
                rl.check_plan({"sets": {"rerun": sset}, "gates": gates}, "rerun", {}, {"sha256": OLD}, self.w, None)

    def test_the_committed_plan_is_unbound(self):
        plan = json.loads((HERE / "plan.json").read_text())
        self.assertEqual(plan["gates"]["ll5d_pilot_part"], {"main_record": None, "c_repeat": None, "attempts": None})
        self.assertEqual(set(plan["gates"]), rl.PLAN_GATES)


# -------------------------------------------------------------------------------------- the relocation verdict

FAKE_CHECKER = r'''import json, os, sys
open(os.environ["FAKE_CALLS"], "a").write(json.dumps(sys.argv[1:]) + "\n")
sys.stdout.write(os.environ["FAKE_OUT"])
sys.exit(int(os.environ["FAKE_RC"]))
'''


class RelocationVerdict(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.w = Path(self.tmp.name)
        self.table = {"sources": {"a3_checker": put(self.w, "a3/a3_relocation_check.py", FAKE_CHECKER.encode()),
                                  "a3_verdict": put(self.w, "a3/run/verdict.json", b'{"verdict": "PASS"}\n')},
                      "pins_pair": {"old": OLD, "new": NEW}}
        self.calls = self.w / "calls.txt"
        self.n = 0

    def tearDown(self):
        self.tmp.cleanup()

    def run_it(self, out, rc):
        self.n += 1
        env = {"FAKE_CALLS": str(self.calls), "FAKE_OUT": out, "FAKE_RC": str(rc)}
        with mock.patch.dict(os.environ, env):
            return rl.relocation(self.table, {"sha256": VER}, self.w, sys.executable, self.w / f"r{self.n}.json")

    def test_pass_only_from_rc0_and_one_PASS_line(self):
        self.assertEqual(self.run_it("PASS\n", 0), "PASS")
        argv = json.loads(self.calls.read_text().splitlines()[-1])
        self.assertEqual(argv, ["verify-verdict", "--verdict", str(self.w / "a3/run/verdict.json"),
                                    "--verdict-sha256", self.table["sources"]["a3_verdict"]["sha256"],
                                    "--old-pins-sha256", OLD, "--new-pins-sha256", NEW])
        rec = json.loads((self.w / "r1.json").read_text())
        self.assertEqual((rec["verdict"], rec["rc"]), ("PASS", 0))

    def test_rc3_is_a_stop(self):
        with self.assertRaisesRegex(rl.Refused, r"verify-verdict did not pass \(rc 3\)"):
            self.run_it("STOP: verdict is not PASS\n", 3)
        self.assertEqual(json.loads((self.w / "r1.json").read_text())["verdict"], "FAIL")

    def test_every_other_shape_is_a_stop(self):
        for out, rc in (("PASS\n", 3), ("PASS\n", 1), ("", 0), ("PASS\nPASS\n", 0), ("STOP: x\n", 0),
                        (" PASS\n", 0), ("PASS but\n", 0)):
            with self.subTest(out=out, rc=rc), self.assertRaises(rl.Refused):
                self.run_it(out, rc)

    def test_a_changed_verifier_or_verdict_refuses_before_it_runs(self):
        for rel in ("a3/a3_relocation_check.py", "a3/run/verdict.json"):
            with self.subTest(rel=rel):
                p = self.w / rel
                keep = p.read_bytes()
                p.write_bytes(keep + b"\n")
                with self.assertRaisesRegex(rl.Refused, "is not"):
                    self.run_it("PASS\n", 0)
                p.write_bytes(keep)
        self.assertFalse(self.calls.exists())


# ------------------------------------------------------------------- C-UNION (b) and C-RERUN on the run path

FAKE_WRAPPER = r'''import json, os, sys
a = sys.argv[1:]
open(os.environ["FAKE_CALLS"], "a").write(json.dumps(a) + "\n")
out = a[a.index("--out") + 1]
ok = os.environ["FAKE_RERUN"] == "pass"
json.dump({"pass": ok, "n_checked": 1}, open(out, "w"))
print("PASS" if ok else "FAIL")
sys.exit(0 if ok else 1)
'''

ALL_RESULT = {k: {"pass": True} for k in rl.RESULT_CONTROLS}
ALL_TRUTH = {k: {"pass": True} for k in rl.TRUTH_CONTROLS}


class RunPath(unittest.TestCase):
    """run_members with srun replaced: the fake launch writes what ens_ll5d_b would (a PASS stdout line, one run
    record, the product), so the verdict is decided by the driver's own checks alone."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        t = Path(self.tmp.name)
        self.w, self.refs, self.root = t / "w", t / "refs", t / "pw"
        self.root.mkdir()
        put(self.w, rl.WRAPPER, FAKE_WRAPPER.encode())
        put(self.w, "rerun-manifest.tsv", b"")
        self.table = {"ref_dir": "refdir", "rerun_manifest": "rerun-manifest.tsv",
                      "pins_pair": {"old": OLD, "new": NEW}}
        self.g = {"table": self.table, "wrapper": self.w, "relocation_verdict": "PASS"}
        self.a = SimpleNamespace(python=sys.executable, refs=self.refs, producer=t / "prod", srun=[])
        self.calls = t / "calls.txt"
        self.controls = {}

    def tearDown(self):
        self.tmp.cleanup()

    def product(self, path: Path, meta: dict):
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "wb") as fh:
            np.savez(fh, x=np.zeros(3), meta=np.array(json.dumps(meta)))

    def fake_launch(self, cmd, log, srun, python, name):
        member = self.member
        out = self.root / member["name"]
        truth, role, _ = rl.mlt.parse_product(member["product"])
        self.product(out / member["product"], {"pins_sha256": NEW})
        rec = {"refused": None, "writer_rc": 0, "complete": {"pass": True},
               "side_files": [{"product": member["product"], "controls": self.controls}]}
        (out / "ensemble-union").mkdir()
        (out / "ensemble-union" / f"RUN-{truth}-{role}-a-b.json").write_text(json.dumps(rec))
        log.with_suffix(".out").write_text(json.dumps({"ens_ll5d_b": "PASS"}) + "\n")
        return SimpleNamespace(wait=lambda: 0), ["fake"], []

    def run_member(self, product: str, controls: dict, rerun: str = "pass", which: str = "rerun") -> dict:
        self.member = {"name": product[:-4], "set": which, "product": product}
        self.controls = controls
        if which == "rerun":
            self.product(self.refs / "refdir" / product, {"pins_sha256": OLD})
        record = {"attempts": {}}
        env = {"FAKE_CALLS": str(self.calls), "FAKE_RERUN": rerun}
        with mock.patch.object(rl.rp, "launch", self.fake_launch), \
                mock.patch.object(rl, "step_cmd", lambda *a, **k: ["true"]), mock.patch.dict(os.environ, env):
            ok = rl.run_members(self.g, self.a, self.root, [self.member], record)
        row = record["attempts"][self.member["name"]]
        row["ok"] = ok
        return row

    def test_all_controls_and_rerun_pass(self):
        row = self.run_member("ll5d_g18_stat_1.npz", ALL_RESULT)
        self.assertTrue(row["ok"])
        self.assertEqual(row["verdict"], "PASS")
        self.assertTrue(row["checks"]["rerun"]["pass"])

    def test_C_RERUN_is_called_with_the_pair_and_the_verified_verdict(self):
        self.run_member("ll5d_g18_stat_1.npz", ALL_RESULT)
        calls = [json.loads(l) for l in self.calls.read_text().splitlines()]
        self.assertEqual(len(calls), 1)
        argv = calls[0]
        self.assertEqual(argv[0], "rerun-check")
        got = {argv[i]: argv[i + 1] for i in range(1, len(argv), 2)}
        self.assertEqual((got["--pins-old"], got["--pins-new"], got["--relocation-verdict"]), (OLD, NEW, "PASS"))
        self.assertEqual(got["--remade"], str(self.root / "ll5d_g18_stat_1"))
        self.assertEqual(got["--saved"], str(self.refs / "refdir"))

    def test_a_failing_C_RERUN_is_a_stop(self):
        row = self.run_member("ll5d_g18_stat_1.npz", ALL_RESULT, rerun="fail")
        self.assertFalse(row["ok"])
        self.assertEqual(row["verdict"], "STOP")
        self.assertFalse(row["checks"]["rerun"]["pass"])

    def test_a_missing_or_failing_C_UNION_b_is_a_stop(self):
        for bad in ({k: v for k, v in ALL_RESULT.items() if k != "result_union_b"},
                    {**ALL_RESULT, "result_union_b": {"pass": False}}):
            with self.subTest(bad=sorted(bad)):
                self.tearDown()
                self.setUp()
                row = self.run_member("ll5d_g18_stat_1.npz", bad)
                self.assertEqual(row["verdict"], "STOP")
                self.assertEqual(row["checks"]["side_controls"]["failed_or_missing"], ["result_union_b"])

    def test_a_truth_role_needs_truth_union_b(self):
        row = self.run_member("ll5d_g18_toy_all_1.npz", {**ALL_RESULT, **ALL_TRUTH})
        self.assertEqual(row["verdict"], "PASS")
        self.tearDown()
        self.setUp()
        bad = {**ALL_RESULT, **{k: v for k, v in ALL_TRUTH.items() if k != "truth_union_b"}}
        row = self.run_member("ll5d_g18_toy_all_1.npz", bad)
        self.assertEqual(row["verdict"], "STOP")
        self.assertEqual(row["checks"]["side_controls"]["failed_or_missing"], ["truth_union_b"])

    def test_a_new_member_skips_rerun_check_but_not_the_controls(self):
        with mock.patch.object(rl, "stat_reference", lambda *a: Path("/x")):
            row = self.run_member("ll5d_g18_stat_51.npz", {k: v for k, v in ALL_RESULT.items() if k != "link"},
                                  which="new")
        self.assertEqual(row["verdict"], "STOP")
        self.assertNotIn("rerun", row["checks"])
        self.assertFalse(self.calls.exists())


class RerunManifestPin(unittest.TestCase):
    """C-RERUN's manifest (tables/rerun-manifest.tsv, the generator's output) is checked against the table's
    rerun_manifest_sha256 before any pass runs: a changed or missing file refuses."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.w = Path(self.tmp.name)
        src = {"a3": put(self.w, "a3.md", b"A3"), "pins_old": put(self.w, "old.json", b"o"),
               "pins_new": put(self.w, "new.json", b"n")}
        tsv = put(self.w, "tables/rerun-manifest.tsv", b"p.npz\t" + b"a" * 64 + b"\n")
        self.table = {"sources": src, "pins_pair": {"old": src["pins_old"]["sha256"], "new": src["pins_new"]["sha256"]},
                      "rerun_manifest": tsv["path"], "rerun_manifest_sha256": tsv["sha256"]}

    def tearDown(self):
        self.tmp.cleanup()

    def check(self):
        with mock.patch.object(rl.mlt, "pins_old_from_a3", lambda text: self.table["pins_pair"]["old"]):
            rl.check_sources(self.table, self.w)

    def test_the_committed_manifest_passes(self):
        self.check()

    def test_a_changed_or_missing_manifest_refuses(self):
        f = self.w / "tables/rerun-manifest.tsv"
        f.write_bytes(f.read_bytes() + b"q.npz\t" + b"b" * 64 + b"\n")
        with self.assertRaisesRegex(rl.Refused, "the rerun manifest"):
            self.check()
        f.unlink()
        with self.assertRaises((rl.Refused, OSError)):
            self.check()


class DebugPass(unittest.TestCase):
    """The real-entrypoint dry run (Joseph's rule via the director, 2026-12-09; the "first-unfold stop" with the
    director's three conditions): only in a debug PW; production refuses ENS_DRY_RUN and debug PWs; a member passes only
    with rc 0, exactly its reached-estimator line and nothing written; the submit gate takes a receipt only at this table,
    producer and code, with every role run."""

    MEMBERS = [{"name": "a", "set": "rerun", "product": "ll5d_g18_stat_1.npz"},
               {"name": "b", "set": "rerun", "product": "ll5d_g18_stat_2.npz"},
               {"name": "c", "set": "rerun", "product": "ll5d_g18_toy_all_1.npz"},
               {"name": "d", "set": "new", "product": "ll5d_g18_stat_51.npz"}]
    CODE = {"x.py": "d" * 64}

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.t = Path(self.tmp.name).resolve()

    def tearDown(self):
        self.tmp.cleanup()

    def pw(self, name, marker=True, schema="ensemble-debug-pw/1"):
        d = self.t / name
        d.mkdir()
        if marker:
            (d / rl.DEBUG_MARKER).write_text(json.dumps({"schema": schema}))
        return d

    def args(self, which, pw):
        return SimpleNamespace(which=which, pw=pw)

    # --- condition 1: the dry run only in a debug PW; production never sees it
    def test_the_debug_pass_needs_the_name_and_the_marker(self):
        ok = self.pw("ensemble-debug-ll5d-1")
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop(rl.DRY_ENV, None)
            rl.mode_guard(self.args("debug", ok))
            for bad in (self.pw("ensemble-ll5d-1"), self.pw("ensemble-debug-nomarker", marker=False),
                        self.pw("ensemble-debug-wrong", schema="other/1")):
                with self.subTest(pw=bad.name), self.assertRaises(rl.Refused):
                    rl.mode_guard(self.args("debug", bad))

    def test_the_debug_pass_refuses_another_value_of_the_switch(self):
        ok = self.pw("ensemble-debug-ll5d-1")
        for v in ("0", "true", ""):
            with self.subTest(v=v), mock.patch.dict(os.environ, {rl.DRY_ENV: v}), self.assertRaises(rl.Refused):
                rl.mode_guard(self.args("debug", ok))

    def test_production_refuses_the_switch_in_its_environment(self):
        prod = self.pw("ensemble-ll5d-prod", marker=False)
        for which in ("preflight", "first", "main", "repeat"):
            for v in ("1", "", "0"):
                with self.subTest(which=which, v=v), mock.patch.dict(os.environ, {rl.DRY_ENV: v}), \
                        self.assertRaisesRegex(rl.Refused, "production never runs the dry run"):
                    rl.mode_guard(self.args(which, prod))

    def test_production_refuses_a_debug_pw(self):
        with mock.patch.dict(os.environ, {}):
            os.environ.pop(rl.DRY_ENV, None)
            rl.mode_guard(self.args("main", self.pw("ensemble-ll5d-prod", marker=False)))
            for bad in (self.pw("ensemble-debug-x", marker=False), self.pw("ensemble-prod-marked")):
                with self.subTest(pw=bad.name), self.assertRaisesRegex(rl.Refused, "is a debug PW"):
                    rl.mode_guard(self.args("main", bad))

    def test_plan_on_debug_and_no_plan_elsewhere_are_usage_errors(self):
        base = ["--set", "rerun", "--pw", str(self.t), "--wrapper", str(self.t), "--producer", str(self.t),
                "--refs", str(self.t), "--table", "t:" + "a" * 64]
        plan, rec = ["--plan", "p:" + "a" * 64], ["--debug-receipt", "/r:" + "a" * 64]
        for bad in (["--pass", "debug", *plan, *base], ["--pass", "debug", *rec, *base],
                    ["--pass", "preflight", *base], ["--pass", "preflight", *plan, *base],
                    ["--pass", "first", *rec, *base]):
            with self.subTest(argv=bad[:4]), self.assertRaises(SystemExit):
                rl.parse(bad)
        self.assertEqual(rl.parse(["--pass", "debug", *base]).plan, None)
        self.assertEqual(rl.parse(["--pass", "preflight", *plan, *rec, *base]).debug_receipt, "/r:" + "a" * 64)

    # --- the members and their verdict
    def test_one_member_per_role_in_table_order(self):
        got = rl.debug_members([m for m in self.MEMBERS if m["set"] == "rerun"])
        self.assertEqual([m["name"] for m in got], ["a", "c"])

    def run_debug(self, behave):
        root = self.t / "dbg"
        root.mkdir()
        seen = []

        def fake_launch(cmd, log, srun, python, name):
            seen.append(os.environ.get(rl.DRY_ENV))
            m = next(x for x in self.MEMBERS if x["name"] == name)
            role = rl.mlt.parse_product(m["product"])[1]
            line, rc, write = behave(m, role)
            log.with_suffix(".out").write_text(line)
            if write:
                (root / name / "ensemble-union").mkdir()
                (root / name / "ensemble-union" / "RUN.json").write_text("{}")
            return SimpleNamespace(wait=lambda: rc), ["fake", name], []

        g = {"table": {}, "wrapper": self.t, "members": [m for m in self.MEMBERS if m["set"] == "rerun"]}
        a = SimpleNamespace(producer=self.t, refs=self.t, srun=[], python=sys.executable)
        record = {"attempts": {}}
        with mock.patch.dict(os.environ, {}), mock.patch.object(rl.rp, "launch", fake_launch), \
                mock.patch.object(rl, "step_cmd", lambda *x, **k: ["true"]):
            os.environ.pop(rl.DRY_ENV, None)
            ok = rl.run_debug(g, a, root, record)
        self.assertNotIn(rl.DRY_ENV, os.environ)
        return ok, record, seen

    @staticmethod
    def good(m, role):
        return (f"x\nDRY-RUN PASS reached-estimator writer=ll5d_b role={role} product={m['product']} step=refine\n"
                '{"argv_sha256": "z"}\n', 0, False)

    def test_a_dry_run_that_reached_the_estimator_and_wrote_nothing_passes(self):
        ok, record, seen = self.run_debug(self.good)
        self.assertTrue(ok)
        self.assertEqual(seen, ["1", "1"])                 # every step inherits ENS_DRY_RUN=1
        self.assertEqual({r["verdict"] for r in record["attempts"].values()}, {"PASS"})
        for r in record["attempts"].values():
            self.assertEqual(r["argv_sha256"], sha(json.dumps(r["argv"]).encode()))

    def test_each_failure_shape_is_a_stop(self):
        shapes = {
            "nonzero rc": lambda m, r: (self.good(m, r)[0], 2, False),
            "a file written": lambda m, r: (self.good(m, r)[0], 0, True),
            "no line": lambda m, r: ("usage: ll5d_b.py ... error\n", 0, False),
            "wrong role": lambda m, r: (f"DRY-RUN PASS reached-estimator writer=ll5d_b role=toy product={m['product']} "
                                        "step=refine\n",
                                        0, False) if r == "stat" else self.good(m, r),
            "line twice": lambda m, r: (self.good(m, r)[0] * 2, 0, False),
            "unknown step": lambda m, r: (self.good(m, r)[0].replace("step=refine", "step=fit"), 0, False),
            "no estimator hook": lambda m, r: (f"DRY-RUN FAIL no-estimator-hook writer=ll5d_b role={r}\n", 3, False),
            "no-hook line with rc 0": lambda m, r: (f"DRY-RUN FAIL no-estimator-hook writer=ll5d_b role={r}\n", 0, False),
            "old wording": lambda m, r: (self.good(m, r)[0].replace("reached-estimator", "reached-unfold"), 0, False),
        }
        for what, behave in shapes.items():
            with self.subTest(what=what):
                self.tearDown()
                self.setUp()
                ok, record, _ = self.run_debug(behave)
                self.assertFalse(ok)
                self.assertIn("STOP", {r["verdict"] for r in record["attempts"].values()})

    # --- the submit gate (condition 3's last mutant: another table, deploy or wrapper sha)
    def receipt(self, **over):
        doc = {"schema": rl.DEBUG_RECEIPT, "set": "rerun", "pass_all": True, "table": {"sha256": "t" * 64},
               "producer_commit": "p" * 40, "code": self.CODE, "deploy_commit": "m" * 40,
               "attempts": {"a": {"role": "stat", "rc": 0, "verdict": "PASS"},
                            "c": {"role": "toy", "rc": 0, "verdict": "PASS"}}}
        doc.update(over)
        self.n = getattr(self, "n", 0) + 1                # one debug PW per receipt: a shared file would leave every
        d = self.pw(f"ensemble-debug-r{self.n}")          # earlier spec stale
        raw = json.dumps(doc).encode()
        put(d, "debug/debug-run.json", raw)
        return f"{d}/debug/debug-run.json:{sha(raw)}"

    def assert_refused_for(self, ref, check):
        """Refused for THIS check (the message lists the failed checks), not for a stale pin or another reason."""
        with self.assertRaises(rl.Refused) as cm:
            self.gate(ref)
        self.assertIn(f"'{check}'", str(cm.exception))

    def gate(self, ref):
        with mock.patch.object(rl, "code_digests", lambda w: self.CODE), \
                mock.patch.object(rl, "deploy_head", lambda w: "m" * 40):
            return rl.debug_gate(ref, self.t, "rerun", {"members": self.MEMBERS, "producer_commit": "p" * 40},
                                 {"sha256": "t" * 64})

    def test_the_gate_takes_a_pass_at_this_table_producer_and_code(self):
        self.assertTrue(self.gate(self.receipt())["pass"])

    def test_the_gate_refuses_every_other_receipt(self):
        with self.assertRaisesRegex(rl.Refused, "UNBOUND: --debug-receipt"):
            self.gate(None)
        bad = {"table": self.receipt(table={"sha256": "u" * 64}),
               "producer": self.receipt(producer_commit="q" * 40),
               "code": self.receipt(code={"x.py": "e" * 64}),
               "deploy": self.receipt(deploy_commit="n" * 40),
               "set": self.receipt(set="new"),
               "pass_all": self.receipt(pass_all=False),
               "roles": self.receipt(attempts={"a": {"role": "stat", "rc": 0, "verdict": "PASS"}}),
               "members": self.receipt(attempts={"a": {"role": "stat", "rc": 0, "verdict": "PASS"},
                                                 "c": {"role": "toy", "rc": 2, "verdict": "STOP"}}),
               "schema": self.receipt(schema="ensemble-ll5d-run/1")}
        for check, ref in bad.items():
            with self.subTest(check=check):
                self.assert_refused_for(ref, check)

    def test_check_plan_applies_the_gate(self):
        """The gate is wired into check_plan for the set (not only defined): an unbound debug_run refuses the plan."""
        seen = []
        with mock.patch.object(rl, "committed", lambda *a: b""), \
                mock.patch.object(rl, "set_members", lambda t, w: []), \
                mock.patch.object(rl, "pilot_part_gate", lambda *a: {"pass": True}), \
                mock.patch.object(rl, "binding_gate", lambda *a: {"pass": True}), \
                mock.patch.object(rl, "class_gate", lambda *a: {"pass": True}), \
                mock.patch.object(rl, "debug_gate", lambda ref, *a: seen.append(ref) or {"pass": True}):
            sets = {k: {"members_per_task": 1, "time_limit": "01:00:00", "array_max_concurrent": 1,
                        "reservation_node_h": 9, "first_time_limit": "00:10:00", "scratch_need_kib": 1, "run_tag": "x",
                        "basis": {"path": "b", "sha256": "a" * 64}} for k in ("rerun", "new")}
            plan = {"sets": sets, "gates": dict.fromkeys(rl.PLAN_GATES)}
            table = {"sources": {"a3": {"sha256": "x"}, "a2": {"sha256": "y"}}, "pins_pair": {"new": "n"},
                     "manifest_new_sha256": "m"}
            for which, want in (("rerun", "R"), ("new", "N")):
                out = rl.check_plan(plan, which, table, {"sha256": "t"}, self.t, want)
                self.assertEqual(out["gates"]["debug_run"], {"pass": True})
        self.assertEqual(seen, ["R", "N"])

    def test_gates_passes_the_argument_to_check_plan(self):
        """gates() hands check_plan the --debug-receipt argument (not a plan field) on a production pass."""
        seen = []
        a = SimpleNamespace(table="T", plan="P", which="main", set="rerun", wrapper=self.t, producer=self.t,
                            refs=self.t, python=sys.executable, debug_receipt="SPEC")
        with mock.patch.object(rl, "load_named", lambda spec, schema: ({"members": []}, {"sha256": "t"})), \
                mock.patch.object(rl, "check_sources", lambda *x: None), \
                mock.patch.object(rl, "check_producer", lambda *x: None), \
                mock.patch.object(rl, "check_reads", lambda *x: 0), \
                mock.patch.object(rl, "relocation", lambda *x: "PASS"), \
                mock.patch.object(rl, "check_plan", lambda *x: seen.append(x[-1]) or {}):
            rl.gates(a, self.t / "r.json")
        self.assertEqual(seen, ["SPEC"])

    def test_the_receipt_must_be_debug_run_json_of_a_debug_pw(self):
        """The director's addition (2026-12-09): a receipt whose path, after symlinks, is not
        <debug PW>/debug/debug-run.json refuses, whatever its content."""
        good = self.receipt()
        path, digest = good.rsplit(":", 1)
        raw = Path(path).read_bytes()
        homes = {"no marker": self.pw("ensemble-debug-nomark", marker=False),
                 "a production name": self.pw("ensemble-ll5d-prod"),
                 "a wrong marker": self.pw("ensemble-debug-badmark", schema="other/1")}
        for what, d in homes.items():
            put(d, "debug/debug-run.json", raw)
            with self.subTest(what=what), self.assertRaisesRegex(rl.Refused, "is not debug/debug-run.json of a debug PW"):
                self.gate(f"{d}/debug/debug-run.json:{digest}")
        ok_pw = Path(path).parent.parent
        for what, rel in (("another file name", "debug/receipt.json"), ("not under debug/", "debug-run.json"),
                          ("a deeper debug/", "x/debug/debug-run.json")):
            put(ok_pw, rel, raw)
            with self.subTest(what=what), self.assertRaisesRegex(rl.Refused, "is not debug/debug-run.json of a debug PW"):
                self.gate(f"{ok_pw}/{rel}:{digest}")
        link = self.t / "elsewhere" / "debug" / "debug-run.json"   # a link INTO a debug PW passes (resolved)...
        link.parent.mkdir(parents=True)
        link.symlink_to(path)
        self.assertTrue(self.gate(f"{link}:{digest}")["pass"])
        out = self.pw("ensemble-debug-linkout")                     # ...a link OUT of one refuses
        (out / "debug").mkdir()
        (out / "debug" / "debug-run.json").symlink_to(homes["no marker"] / "debug" / "debug-run.json")
        with self.assertRaisesRegex(rl.Refused, "is not debug/debug-run.json of a debug PW"):
            self.gate(f"{out}/debug/debug-run.json:{digest}")
        for bad in (f"debug/debug-run.json:{digest}", path, f"{path}:{digest[:-1]}"):
            with self.subTest(spec=bad[-20:]), self.assertRaisesRegex(rl.Refused, "expected ABSOLUTE-PATH:SHA256"):
                self.gate(bad)

    def test_deploy_head_needs_a_clean_git_checkout(self):
        import subprocess
        with self.assertRaises(rl.Refused):
            rl.deploy_head(self.t)                         # not a git checkout
        g = self.t / "g"
        g.mkdir()
        env = dict(os.environ, GIT_CONFIG_GLOBAL="/dev/null", GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t",
                   GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@t")
        for cmd in (["init", "-q"], ["add", "f"], ["commit", "-q", "-m", "x"]):
            if cmd[0] == "add":
                (g / "f").write_text("a")
            subprocess.run(["git", "-C", str(g), *cmd], check=True, env=env, capture_output=True)
        head = subprocess.run(["git", "-C", str(g), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
        self.assertEqual(rl.deploy_head(g), head)
        (g / "f").write_text("b")                          # a tracked change: not the commit
        with self.assertRaises(rl.Refused):
            rl.deploy_head(g)

    def test_a_changed_receipt_file_is_refused(self):
        """The director's addition: the file on pscratch re-hashed; any mismatch with the GO's sha refuses."""
        spec = self.receipt()
        f = Path(spec.rsplit(":", 1)[0])
        f.write_text(f.read_text() + " ")
        with self.assertRaisesRegex(rl.Refused, "re-hashes to"):
            self.gate(spec)


if __name__ == "__main__":
    unittest.main()
