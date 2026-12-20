"""Tests of the ll5d_b launch driver's gates on its run path (local; no NERSC). Run: python3 -B test_ll5d_launch.py [-v]

The director's rulings of 2026-12-09, each a test that fails if the rule is skipped:
- the pilot-part gate: a plan whose ``ll5d_pilot_part`` is unbound (or not members 8-9, or not PASS) refuses every
  set, ``rerun`` included;
- the relocation verdict: ``rerun-check`` receives PASS only from tier3's ``a3_relocation_check.py verify-verdict``
  exiting 0 and printing exactly ``PASS``; rc 3 (its STOP) and every other shape is a STOP of the driver;
- C-UNION (b): a member whose side file lacks a passing ``result_union_b`` (or ``truth_union_b`` for a role that
  carries the truth) is a STOP, even when the wrapper said PASS;
- C-RERUN: every cbind member's run path calls tier3's ``fixval/ens_ll5d_cbind.py cbind-check`` with the computed pins pair and the
  verified relocation verdict, and a failing rerun-check is a STOP.
And of 2026-12-10 (GresNone, Packing): every member step's launcher carries --gres=none (by default, by parse()'s and
launch()'s refusals, and through the job script), and check_packing.py reads a fetch's sacct block and run records.
"""
import hashlib
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import numpy as np

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[6]
sys.path.insert(0, str(HERE))
import run_ll5d_launch as rl  # noqa: E402
import check_packing as cp  # noqa: E402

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
        sset = {"members_per_task": 1, "time_limit": "01:00:00", "repeat_time_limit": "01:00:00", "array_max_concurrent": 1,
                "reservation_node_h": 100.0, "first_time_limit": "00:30:00", "scratch_need_kib": 1, "scratch_need_inodes": 1, "check_concurrency": 1, "run_tag": "t",
                "basis": basis}
        table = {"members": [{"name": "x", "set": "rerun", "route": "cbind"}, *VAL],
                 "sources": {"a3": {"sha256": OLD}, "a2": {"sha256": OLD}}, "pins_pair": {"new": NEW},
                 "manifest_new_sha256": NEW}
        for which in ("rerun", "validation"):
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

    def test_the_committed_plan_binds_every_set_and_every_gate(self):
        """The re-pin binds what set validation (RS5) needs: its fields, ll5d_pilot_part (RS4's records) and
        a3_binding; the RS5 binding (2026-12-14) adds validation_pass, RS5's PASS; the plan-fields PR (2026-12-14)
        binds sets rerun and new from RS5's measurements (each set's basis committed beside RS5's run record) and
        a2_binding (the director's A2 binding of 2026-12-10T22:13:51Z, in the same DECISION record as a3_binding).
        The set-new binding (2026-12-18) binds rerun_class_pass, set rerun's class verdict (the 2026-12-17 rerun of
        tasks 169 and 224 as its supplement): no gate is left null."""
        plan = json.loads((HERE / "plan.json").read_text())
        self.assertEqual(set(plan["gates"]), rl.PLAN_GATES)
        for which in ("validation", "rerun", "new"):
            self.assertEqual(set(plan["sets"][which]), set(rl.SET_FIELDS), which)
            self.assertTrue(all(v is not None for v in plan["sets"][which].values()), which)
        self.assertEqual([k for k, v in plan["gates"].items() if v is None], [])
        ref = plan["gates"]["rerun_class_pass"]
        self.assertEqual(set(ref), {"path", "sha256"})
        self.assertTrue(ref["path"].endswith("/ll5d-launch-run-20261217/class-verdict.json"), ref["path"])
        self.assertEqual(hashlib.sha256((REPO / ref["path"]).read_bytes()).hexdigest(), ref["sha256"])

    def test_the_committed_production_sets_clear_the_reservation_floor_and_name_their_basis(self):
        """check_plan's field checks on the committed rerun and new sets, at the table's member counts (RS5's table:
        1,657 rerun and 3,900 new members; the basis docs derive every field from those counts), and each basis is
        the committed file its sha names."""
        plan = json.loads((HERE / "plan.json").read_text())
        root = HERE.parents[6]                        # the repo root
        for which, n in (("rerun", 1657), ("new", 3900)):
            s = plan["sets"][which]
            tasks = -(-n // s["members_per_task"])
            need = (tasks * (rl.tl_hours(s["time_limit"]) + rl.tl_hours(s["repeat_time_limit"]))
                    + rl.tl_hours(s["first_time_limit"]))
            self.assertGreaterEqual(s["reservation_node_h"] + 1e-9, need, which)
            self.assertLessEqual(s["check_concurrency"], rl.rp.LANES, which)
            b = root / s["basis"]["path"]
            self.assertEqual(hashlib.sha256(b.read_bytes()).hexdigest(), s["basis"]["sha256"], which)
            self.assertIn("reservation_node_h` | %s |" % s["reservation_node_h"], b.read_text(), which)

    def test_the_committed_validation_pass_holds_on_the_committed_verdict(self):
        """validation_gate on the committed plan's validation_pass, RS5's committed verdict and the table built at the
        login's commits (its sha from tables/SHA256SUMS, as the login takes it): PASS, five products, and the plan's
        own fix_validation (which set new's job reads from the plan) is exactly the verdict's, the one the gate
        checks. No scratch: the purge gate is the submit's."""
        import re as _re
        login = (HERE / "ll5d_login.sh").read_text()
        commit, producer = (_re.search(rf"^{k}=([0-9a-f]{{40}})", login, _re.M).group(1) for k in ("COMMIT", "PRODUCER"))
        table, *_ = rl.mlt.build(REPO, commit, producer)
        sums = dict(reversed(l.split()) for l in (HERE / "tables" / "SHA256SUMS").read_text().splitlines() if l.strip())
        gate = json.loads((HERE / "plan.json").read_text())["gates"]["validation_pass"]
        out = rl.validation_gate(gate, REPO, table, {"sha256": sums["ll5d-launch.json"]})
        self.assertIs(out["pass"], True)
        self.assertFalse(out["purge_checked"])
        self.assertEqual(len(out["products"]), 5)
        self.assertEqual(out["fix_validation"], gate["fix_validation"])

    def test_the_committed_rerun_class_pass_holds_on_the_committed_verdict(self):
        """class_gate on the committed plan's rerun_class_pass, the rerun's committed verdict and the table built at the
        login's commits (its sha from tables/SHA256SUMS, as the login takes it): PASS. A table sha, a producer or a
        code digest that is not the verdict's refuses (C-SAMECODE)."""
        import re as _re
        login = (HERE / "ll5d_login.sh").read_text()
        commit, producer = (_re.search(rf"^{k}=([0-9a-f]{{40}})", login, _re.M).group(1) for k in ("COMMIT", "PRODUCER"))
        table, *_ = rl.mlt.build(REPO, commit, producer)
        sums = dict(reversed(l.split()) for l in (HERE / "tables" / "SHA256SUMS").read_text().splitlines() if l.strip())
        gate = json.loads((HERE / "plan.json").read_text())["gates"]["rerun_class_pass"]
        tref = {"sha256": sums["ll5d-launch.json"]}
        self.assertEqual(rl.class_gate(gate, REPO, table, tref), {"pass": True})
        with self.assertRaisesRegex(rl.Refused, "C-SAMECODE"):
            rl.class_gate(gate, REPO, table, {"sha256": "0" * 64})
        with self.assertRaisesRegex(rl.Refused, "C-SAMECODE"):
            rl.class_gate(gate, REPO, {**table, "producer_commit": "0" * 40}, tref)
        real = rl.code_digests(REPO)
        with mock.patch.object(rl, "code_digests", lambda w: {**real, next(iter(real)): "0" * 64}), \
                self.assertRaisesRegex(rl.Refused, "C-SAMECODE"):
            rl.class_gate(gate, REPO, table, tref)

    def test_the_committed_rs5_gates_hold_on_the_real_records(self):
        """check_plan for set validation, on the committed plan, the real RS4 records and A3 decision, and the table
        built at the login's commits: every gate but the debug receipt's passes, and the driver's own floor holds."""
        import re as _re
        login = (HERE / "ll5d_login.sh").read_text()
        commit, producer = (_re.search(rf"^{k}=([0-9a-f]{{40}})", login, _re.M).group(1) for k in ("COMMIT", "PRODUCER"))
        table, *_ = rl.mlt.build(REPO, commit, producer)
        plan = json.loads((HERE / "plan.json").read_text())
        with mock.patch.object(rl, "debug_gate", lambda *a, **k: {"pass": "mocked"}):
            out = rl.check_plan(plan, "validation", table, {"sha256": "t" * 64}, REPO, "R")
        self.assertEqual(out["gates"]["ll5d_pilot_part"], {"pass": True, "attempts": plan["gates"]["ll5d_pilot_part"]["attempts"]})
        self.assertTrue(out["gates"]["a3_binding"]["pass"])
        self.assertEqual((out["n_members"], out["n_tasks"]), (5, 5))
        self.assertNotIn("validation_pass", out["gates"])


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
if os.environ.get("FAKE_SWAP_AT_CHECK"):          # the module changes while its check runs (ll5d-repin-r3)
    open(__file__, "a").write("# swapped\\n")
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
        put(self.w, rl.CBIND_WRAPPER, FAKE_WRAPPER.encode())
        put(self.w, "rerun-manifest.tsv", b"")
        self.table = {"ref_dir": "refdir", "rerun_manifest": "rerun-manifest.tsv",
                      "pins_pair": {"old": OLD, "new": NEW}}
        self.g = {"table": self.table, "wrapper": self.w, "relocation_verdict": "PASS",
                  "plan": {"check_concurrency": 1}, "cbind_sha256": sha(FAKE_WRAPPER.encode())}
        self.a = SimpleNamespace(python=sys.executable, refs=self.refs, producer=t / "prod", srun=list(rl.SRUN))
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
        if getattr(self, "swap_in_step", False):     # the module changes while the member's step runs
            (self.g["wrapper"] / rl.CBIND_WRAPPER).write_bytes(b"# swapped in the step\n")
        log.with_suffix(".out").write_text(json.dumps({"ens_ll5d_b": "PASS"}) + "\n")
        return SimpleNamespace(wait=lambda: 0), ["fake"], []

    def manifest(self, product: str):
        """The class manifest: here one row, the member's (member_checks passes rerun-check the member's row)."""
        saved = self.refs / "refdir" / product
        (self.w / "rerun-manifest.tsv").write_text(f"{product}\t{sha(saved.read_bytes())}\n")

    def run_member(self, product: str, controls: dict, rerun: str = "pass", which: str = "rerun", env_extra=None) -> dict:
        self.member = {"name": product[:-4], "set": which, "route": "cbind" if which == "rerun" else "refree", "product": product}
        self.controls = controls
        if which == "rerun":
            self.product(self.refs / "refdir" / product, {"pins_sha256": OLD})
            self.manifest(product)
        record = {"attempts": {}}
        env = {"FAKE_CALLS": str(self.calls), "FAKE_RERUN": rerun, **(env_extra or {})}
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

    def test_a_cbind_member_records_the_module_digest_it_ran(self):
        """Ruling (B): the attempt row carries ens_ll5d_cbind.py's sha256, re-hashed at the member's launch, and its
        check passes only when that is the digest the gate allowed; a refree member records none."""
        row = self.run_member("ll5d_g18_stat_1.npz", ALL_RESULT)
        self.assertEqual(row["cbind_sha256"], sha((self.g["wrapper"] / rl.CBIND_WRAPPER).read_bytes()))
        self.assertIs(row["checks"]["cbind_sha256"], True)
        shutil.rmtree(self.root)
        self.root.mkdir()
        with mock.patch.object(rl, "stat_reference", lambda *a: Path("/x")):
            row = self.run_member("ll5d_g18_stat_51.npz", ALL_RESULT, which="new")
        self.assertNotIn("cbind_sha256", row)
        self.assertNotIn("cbind_sha256", row["checks"])

    def test_a_cbind_module_other_than_the_gates_is_a_stop(self):
        for allowed in ("0" * 64, None):           # changed after the gate; or a g with no allowed digest
            with self.subTest(allowed=allowed):
                self.g["cbind_sha256"] = allowed
                row = self.run_member("ll5d_g18_stat_1.npz", ALL_RESULT)
                self.assertFalse(row["ok"])
                self.assertEqual(row["verdict"], "STOP")
                self.assertIs(row["checks"]["cbind_sha256"], False)
                self.assertTrue(row["checks"]["rerun"]["pass"])       # every other check passed
                shutil.rmtree(self.root)
                self.root.mkdir()

    def test_a_cbind_module_changed_in_the_step_or_the_check_is_a_stop(self):
        """ll5d-repin-r3 BLOCKER: the module is sampled before the launch, after the step and around its check; a
        change at either handoff fails the member though every other check passes."""
        self.swap_in_step = True
        row = self.run_member("ll5d_g18_stat_1.npz", ALL_RESULT)
        self.assertEqual((row["verdict"], row["checks"]["cbind_sha256"]), ("STOP", False))
        self.assertEqual(row["cbind_sha256"], self.g["cbind_sha256"])
        self.assertNotEqual(row["cbind_sha256_after"], self.g["cbind_sha256"])
        self.tearDown()
        self.setUp()
        self.swap_in_step = False
        row = self.run_member("ll5d_g18_stat_1.npz", ALL_RESULT, env_extra={"FAKE_SWAP_AT_CHECK": "1"})
        self.assertEqual((row["verdict"], row["checks"]["cbind_sha256"]), ("STOP", False))
        self.assertIs(row["checks"]["cbind_sha256_at_check"], False)
        self.assertEqual(row["cbind_sha256_after"], self.g["cbind_sha256"])   # unchanged until the check ran
        self.assertTrue(row["checks"]["rerun"]["pass"])

    def test_each_cbind_sample_alone_decides_the_member(self):
        """The four samples (launch, after the step, before and after the check) are each compared with the gate's
        digest: one other sample, the module otherwise intact, STOPs the member though its check passes."""
        ok = self.g["cbind_sha256"]
        for k, name in enumerate(("launch", "after the step", "before the check", "after the check")):
            seq = [ok, ok, ok, ok]
            seq[k] = "e" * 64
            with self.subTest(name), mock.patch.object(rl, "cbind_digest", lambda g, m, it=iter(seq): next(it)):
                row = self.run_member("ll5d_g18_stat_1.npz", ALL_RESULT)
                self.assertEqual((row["verdict"], row["checks"]["cbind_sha256"]), ("STOP", False))
                self.assertTrue(row["checks"]["rerun"]["pass"])
                self.assertIs(row["checks"]["cbind_sha256_at_check"], k < 2)
            self.tearDown()
            self.setUp()

    def test_a_cbind_module_changed_after_the_gate_is_recorded_as_run(self):
        """The attempt row records the module sampled at the member's launch, not the gate's digest."""
        (self.g["wrapper"] / rl.CBIND_WRAPPER).write_bytes(b"# changed after the gate\n")
        row = self.run_member("ll5d_g18_stat_1.npz", ALL_RESULT)
        self.assertEqual(row["cbind_sha256"], sha(b"# changed after the gate\n"))
        self.assertEqual((row["verdict"], row["checks"]["cbind_sha256"]), ("STOP", False))

    def test_C_RERUN_is_called_with_the_pair_and_the_verified_verdict(self):
        self.run_member("ll5d_g18_stat_1.npz", ALL_RESULT)
        calls = [json.loads(l) for l in self.calls.read_text().splitlines()]
        self.assertEqual(len(calls), 1)
        argv = calls[0]
        self.assertEqual(argv[0], "cbind-check")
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


class RealCbindCheck(RunPath):
    """member_checks through the REAL ``fixval/ens_ll5d_cbind.py cbind-check`` (tier3, the director's option A) on a
    one-member directory, the layout every attempt has (a fake wrapper hid the LL5D pilot-part smoke 62995317's
    member_set.missing = 1661, and a fake callee hid §8's exit 3): the driver's argv parses, the member's row is the
    COMMITTED tables/rerun-manifest.tsv's and passes the pinned 135 release manifest check, the one-row manifest
    reaches member_set, and the check then refuses on the run evidence the fake launch does not make (RUN-*.done,
    .cbind-after.json): a STOP. A PASS needs a real cbind run; tier3's own suite covers it."""

    #: a cbind member of the real table (member-sets.tsv: set cbind; a role the fix does not reach)
    PRODUCT = "ll5d_ar23_block_2p2h_0.npz"

    def setUp(self):
        super().setUp()
        self.g["wrapper"] = REPO                     # the real ens_ll5d_cbind.py, not FAKE_WRAPPER
        self.g["cbind_sha256"] = sha((REPO / rl.CBIND_WRAPPER).read_bytes())    # the digest its gate allowed

    #: RunPath's tests that need a PASS or the fake's call log; a PASS needs a real cbind run's evidence
    test_all_controls_and_rerun_pass = None
    test_C_RERUN_is_called_with_the_pair_and_the_verified_verdict = None
    test_a_truth_role_needs_truth_union_b = None
    test_a_cbind_module_other_than_the_gates_is_a_stop = None       # asserts every other check passed
    test_a_cbind_module_changed_in_the_step_or_the_check_is_a_stop = None     # writes to the module
    test_a_cbind_module_changed_after_the_gate_is_recorded_as_run = None
    test_each_cbind_sample_alone_decides_the_member = None           # asserts the check passed
    bad_sha = False

    def manifest(self, product):
        rows = dict(l.split("\t") for l in (HERE / "tables/rerun-manifest.tsv").read_text().splitlines())
        own = "e" * 64 if self.bad_sha else rows[product]
        rows = [f"{product}\t{own}"] + [f"ll5d_g18_stat_{k}.npz\t{'d' * 64}" for k in (7, 8)]
        path = Path(self.tmp.name) / "class-manifest.tsv"
        path.write_text("\n".join(rows) + "\n")
        self.table["rerun_manifest"] = str(path)

    def run_real(self, product):
        return self.run_member(product, ALL_RESULT)

    def test_the_real_cbind_check_takes_the_driver_s_argv_and_the_committed_row(self):
        row = self.run_real(self.PRODUCT)
        rerun = row["checks"]["rerun"]
        self.assertEqual((rerun["rc"], rerun["pass"], row["verdict"]), (9, False, "STOP"), rerun)
        self.assertIn('"cbind": "STOP"', rerun["stdout"])
        self.assertIn("no cbind run's done marker (RUN-*.done)", rerun["stdout"])

    def test_a_failing_C_RERUN_is_a_stop(self):
        """A real refusal earlier: the member's row names another sha256 than the release's."""
        self.bad_sha = True
        row = self.run_real(self.PRODUCT)
        self.assertEqual((row["ok"], row["verdict"], row["checks"]["rerun"]["pass"]), (False, "STOP", False))
        self.assertIn("not the pinned 135 release manifest's product", row["checks"]["rerun"]["stdout"])

    def test_a_member_without_exactly_one_manifest_row_is_a_stop(self):
        for n in (0, 2):
            with self.subTest(rows=n):
                self.tearDown()
                self.setUp()
                self.product(self.refs / "refdir" / "ll5d_g18_stat_1.npz", {"pins_sha256": OLD})
                self.manifest("ll5d_g18_stat_1.npz")
                path = Path(self.table["rerun_manifest"])
                lines = path.read_text().splitlines(keepends=True)
                path.write_text("".join(lines[1:] if n == 0 else [lines[0], *lines]))
                with mock.patch.object(self, "manifest", lambda product: None):
                    row = self.run_member("ll5d_g18_stat_1.npz", ALL_RESULT)
                self.assertEqual((row["verdict"], row["checks"]["rerun"]["pass"]), ("STOP", False))
                self.assertEqual(row["checks"]["rerun"]["stdout"],
                                 f"{n} rerun manifest rows name ll5d_g18_stat_1.npz, not 1")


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
                      "rerun_manifest": tsv["path"], "rerun_manifest_sha256": tsv["sha256"],
                      "new_set": {"inputs": put(self.w, "tables/new-inputs.json", b"{}"),
                                  "roster": put(self.w, "tables/new-roster.tsv", b"# r\n")}}

    def tearDown(self):
        self.tmp.cleanup()

    def check(self):
        with mock.patch.object(rl.mlt, "pins_old_from_a3", lambda text: self.table["pins_pair"]["old"]):
            rl.check_sources(self.table, self.w)

    def test_the_committed_manifest_passes(self):
        self.check()

    def test_a_changed_set_new_file_refuses(self):
        for name, why in (("new-inputs.json", "set new's input manifest"), ("new-roster.tsv", "set new's frozen roster")):
            f = self.w / "tables" / name
            keep = f.read_bytes()
            f.write_bytes(keep + b"x")
            with self.subTest(name), self.assertRaisesRegex(rl.Refused, why):
                self.check()
            f.write_bytes(keep)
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

    MEMBERS = [{"name": "a", "set": "rerun", "route": "cbind", "product": "ll5d_g18_stat_1.npz"},
               {"name": "b", "set": "rerun", "route": "fixval", "product": "ll5d_g18_stat_2.npz"},
               {"name": "c", "set": "rerun", "route": "cbind", "product": "ll5d_g18_toy_all_1.npz"},
               {"name": "d", "set": "new", "route": "refree", "product": "ll5d_g18_stat_51.npz"}]
    CODE = {"x.py": "d" * 64}

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.t = Path(self.tmp.name).resolve()
        self.CB = put(self.t, rl.CBIND_WRAPPER, b"# cbind\n")["sha256"]      # the deploy's module (ruling (B))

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
        for v in ("0", "true", "", "1"):                # "1" too: only the driver sets it (#1916 read 1, MAJOR 5)
            with self.subTest(v=v), mock.patch.dict(os.environ, {rl.DRY_ENV: v}), \
                    self.assertRaisesRegex(rl.Refused, "is inherited"):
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

        g = {"table": {}, "wrapper": self.t, "members": [m for m in self.MEMBERS if m["set"] == "rerun"],
             "cbind_sha256": self.CB}
        a = SimpleNamespace(producer=self.t, refs=self.t, srun=list(rl.SRUN), python=sys.executable, set="rerun")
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
               "producer_commit": "p" * 40, "code": self.CODE, "deploy_commit": "m" * 40, "cbind_sha256": self.CB,
               "attempts": {n: {"role": r, "rc": 0, "verdict": "PASS", "cbind_sha256": self.CB,
                                "cbind_sha256_after": self.CB, "cbind_ok": True} for n, r in (("a", "stat"), ("c", "toy"))}}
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

    def test_the_gate_binds_the_smokes_cbind_module_to_the_deploys(self):
        """ll5d-repin-r3 BLOCKER: the receipt's module digest, and each cbind attempt's before/after samples, are the
        deploy's copy now; the deploy commit alone does not say which bytes the smoke ran."""
        att = lambda **kw: {n: {"role": r, "rc": 0, "verdict": "PASS", "cbind_sha256": self.CB,
                                "cbind_sha256_after": self.CB, "cbind_ok": True, **kw}
                            for n, r in (("a", "stat"), ("c", "toy"))}
        for what, ref in (("another receipt digest", self.receipt(cbind_sha256="e" * 64)),
                          ("no receipt digest", self.receipt(cbind_sha256=None)),
                          ("an attempt sampled another module", self.receipt(attempts=att(cbind_sha256="e" * 64))),
                          ("changed during an attempt", self.receipt(attempts=att(cbind_sha256_after="e" * 64))),
                          ("an attempt not ok", self.receipt(attempts=att(cbind_ok=False)))):
            with self.subTest(what):
                self.assert_refused_for(ref, "cbind")
        good = self.receipt()
        (self.t / rl.CBIND_WRAPPER).write_bytes(b"# cbind, changed since the smoke\n")
        self.assert_refused_for(good, "cbind")

    def test_a_cbind_module_changed_during_a_debug_member_is_a_stop(self):
        def behave(m, role):
            if m["route"] == "cbind" and m["name"] == "a":
                (self.t / rl.CBIND_WRAPPER).write_bytes(b"# swapped\n")
            return self.good(m, role)
        ok, record, _ = self.run_debug(behave)
        self.assertFalse(ok)
        a = record["attempts"]["a"]
        self.assertEqual((a["cbind_sha256"], a["cbind_ok"], a["verdict"]), (self.CB, False, "STOP"))
        self.assertNotEqual(a["cbind_sha256_after"], self.CB)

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
                mock.patch.object(rl, "validation_gate", lambda *a, **k: seen.append(("V", k)) or {"pass": "V"}), \
                mock.patch.object(rl, "debug_gate", lambda ref, *a, **k: seen.append((ref, k)) or {"pass": True}):
            sets = {k: {"members_per_task": 1, "time_limit": "01:00:00", "repeat_time_limit": "01:00:00", "array_max_concurrent": 1,
                        "reservation_node_h": 9, "first_time_limit": "00:10:00", "scratch_need_kib": 1, "scratch_need_inodes": 1, "check_concurrency": 1, "run_tag": "x",
                        "basis": {"path": "b", "sha256": "a" * 64}} for k in ("rerun", "new")}
            plan = {"sets": sets, "gates": dict.fromkeys(rl.PLAN_GATES)}
            table = {"sources": {"a3": {"sha256": "x"}, "a2": {"sha256": "y"}}, "pins_pair": {"new": "n"},
                     "manifest_new_sha256": "m"}
            for which, want in (("rerun", "R"), ("new", "N")):
                out = rl.check_plan(plan, which, table, {"sha256": "t"}, self.t, want, scratch=self.t,
                                    slurm=which == "rerun")
                self.assertEqual(out["gates"]["debug_run"], {"pass": True})
                self.assertEqual(out["gates"]["validation_pass"], {"pass": "V"})
        # the purge gate re-hashes on scratch at the preflight (slurm) only
        self.assertEqual(seen, [("R", {"scratch": self.t, "slurm": True}), ("V", {"scratch": self.t}),
                                ("N", {"scratch": self.t, "slurm": False}), ("V", {"scratch": None})])

    def test_check_concurrency_is_a_bound_int_from_1_to_lanes(self):
        """ll5d-repin-r1 (MAJOR): how many checks run at once is a plan field, refused when absent or outside 1..LANES."""
        base = {"members_per_task": 1, "time_limit": "01:00:00", "repeat_time_limit": "01:00:00", "array_max_concurrent": 1, "reservation_node_h": 9,
                "first_time_limit": "00:10:00", "scratch_need_kib": 1, "scratch_need_inodes": 1, "run_tag": "x",
                "basis": {"path": "b", "sha256": "a" * 64}}
        for bad, why in ((None, "UNBOUND"), (0, "wrong type"), (rl.rp.LANES + 1, "wrong type"), (True, "wrong type"),
                         (1.0, "wrong type")):
            with self.subTest(bad=bad), self.assertRaisesRegex(rl.Refused, why):
                rl.check_plan({"sets": {"rerun": {**base, "check_concurrency": bad}}, "gates": dict.fromkeys(rl.PLAN_GATES)},
                              "rerun", {}, {"sha256": "t"}, self.t, "R")

    def test_gates_passes_the_argument_to_check_plan(self):
        """gates() hands check_plan the --debug-receipt argument (not a plan field) on a production pass."""
        seen = []
        with mock.patch.object(rl, "load_named", lambda spec, schema: ({"members": []}, {"sha256": "t"})), \
                mock.patch.object(rl, "committed_table", lambda *x: seen.append("TABLE")), \
                mock.patch.object(rl, "check_sources", lambda *x: None), \
                mock.patch.object(rl, "check_producer", lambda *x: None), \
                mock.patch.object(rl, "check_producer_commit", lambda *x: seen.append("COMMIT")), \
                mock.patch.object(rl, "check_sparse", lambda *x: seen.append("SPARSE") or 1), \
                mock.patch.object(rl, "check_reads", lambda *x: 0), \
                mock.patch.object(rl, "relocation", lambda *x: "PASS"), \
                mock.patch.object(rl, "check_plan", lambda *x, **k: seen.append((x[-1], k)) or {}):
            for which in ("preflight", "first", "main", "repeat"):
                a = SimpleNamespace(table="T", plan="P", which=which, set="rerun", wrapper=self.t, producer=self.t,
                                    refs=self.t, python=sys.executable, debug_receipt="SPEC", pw=self.t / "ps" / "pw")
                rl.gates(a, self.t / f"r-{which}.json")
        # sacct binds the receipt to its job at the preflight only (the login node); the scratch root is the PW's parent
        self.assertEqual(seen, [x for w in ("preflight", "first", "main", "repeat")
                                for x in ("TABLE", ("SPEC", {"scratch": self.t / "ps", "slurm": w == "preflight"}),
                                          "COMMIT", "SPARSE")])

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
        link = self.t / "elsewhere" / "debug" / "debug-run.json"   # a link INTO a debug PW refuses too (#1916
        link.parent.mkdir(parents=True)                             # read 1, Q3: PATH must be its own real path)...
        link.symlink_to(path)
        with self.assertRaisesRegex(rl.Refused, "with no symlink"):
            self.gate(f"{link}:{digest}")
        out = self.pw("ensemble-debug-linkout")                     # ...and a link OUT of one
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

    # --- #1916 read 1, BLOCKER 2: the receipt is bound to its Slurm job (the reader's reproduction, ruling 1)
    ROW = {"JobID": "201", "JobName": "ensll5ddbg_rerun", "Account": "m3246_g", "QOS": "gpu_debug",
           "TimelimitRaw": "30", "State": "COMPLETED", "ExitCode": "0:0", "NodeList": "nid004242", "SubmitLine": "AUTO"}

    @staticmethod
    def submit_line(ref, which="rerun", m="m" * 40, tsha="t" * 64, q="debug", script=None):
        """The login's debug sbatch, as sacct's SubmitLine records it (ll5d_login.sh)."""
        pw = Path(ref.rsplit(":", 1)[0]).parent.parent
        return (f"sbatch --parsable -A m3246_g -C gpu --gpus-per-node=4 -N 1 --exclusive --no-requeue -q {q} -t 00:30:00 "
                f"-J ensll5ddbg_{which} -o {pw}/logs/%x_%j.out {script or f'{pw}/job/sbatch_ll5d.sh'} {pw} {m} {which} "
                f"debug {pw}/tables/ll5d-launch.json:{tsha}")

    def slurm_receipt(self, n=0, which="rerun", jobid="201", copy=True, **over):
        """A debug PW as the login and the smoke leave it: ensemble-debug-ll5d-<set>-<UTC> under ps/, debug.jobid, the
        private job-script copy, and a receipt whose contents pass every content check."""
        ps = self.t / "ps"
        d = ps / f"ensemble-debug-ll5d-{which}-20261209T1200{n:02d}Z"
        (d / "job").mkdir(parents=True)
        (d / rl.DEBUG_MARKER).write_text(json.dumps({"schema": "ensemble-debug-pw/1"}))
        if jobid is not None:
            (d / "debug.jobid").write_text(jobid + "\n")
        src = (HERE / "sbatch_ll5d.sh").read_bytes()
        put(self.t, f"{rl.PKG}/sbatch_ll5d.sh", src)
        if copy:
            (d / "job" / "sbatch_ll5d.sh").write_bytes(src)
        doc = {"schema": rl.DEBUG_RECEIPT, "set": which, "pass_all": True, "table": {"sha256": "t" * 64},
               "producer_commit": "p" * 40, "code": self.CODE, "deploy_commit": "m" * 40, "slurm_job": "201",
               "array_job": None, "node": "nid004242",
               "attempts": {"a": {"role": "stat", "rc": 0, "verdict": "PASS"},
                            "c": {"role": "toy", "rc": 0, "verdict": "PASS"}}}
        if any(m["route"] == "cbind" for m in self.MEMBERS if m["set"] == which):     # the smoke's module digests
            doc["cbind_sha256"] = self.CB
            for r in doc["attempts"].values():
                r.update(cbind_sha256=self.CB, cbind_sha256_after=self.CB, cbind_ok=True)
        doc.update(over)
        raw = json.dumps(doc).encode()
        put(d, "debug/debug-run.json", raw)
        return f"{d}/debug/debug-run.json:{sha(raw)}"

    def slurm_gate(self, ref, rows, which="rerun"):
        with mock.patch.object(rl, "code_digests", lambda w: self.CODE), \
                mock.patch.object(rl, "deploy_head", lambda w: "m" * 40), \
                mock.patch.object(rl, "sacct_job", lambda jid: [[self.submit_line(ref, which) if x == "AUTO" else x
                                                                  for x in r] for r in rows]):
            return rl.debug_gate(ref, self.t, which, {"members": self.MEMBERS, "producer_commit": "p" * 40},
                                 {"sha256": "t" * 64}, scratch=self.t / "ps", slurm=True)

    def row(self, **over):
        return [[{**self.ROW, **over}[k] for k in rl.SACCT_FIELDS]]

    def test_a_hand_written_passing_receipt_with_no_slurm_job_is_refused(self):
        """The reader's reproduction: a driver run by hand in a marked debug PW writes a receipt that passes every
        content check; with no matching sacct allocation it refuses."""
        ref = self.slurm_receipt()
        self.assertTrue(self.gate(ref)["pass"])                         # the content checks alone pass it
        with self.assertRaisesRegex(rl.Refused, "sacct gave 0 rows"):
            self.slurm_gate(ref, [])
        out = self.slurm_gate(ref, self.row())
        self.assertEqual((out["pass"], out["job"]["job"], out["job"]["sacct"]["QOS"]), (True, "201", "gpu_debug"))
        self.assertEqual(self.slurm_gate(ref, self.row(QOS="debug"))["job"]["pass"], True)

    def test_the_slurm_job_must_be_the_smoke(self):
        bad = {"JobName": self.row(JobName="ensll5ddbg_new"), "Account": self.row(Account="m9999"),
               "QOS": self.row(QOS="gpu_regular"), "TimelimitRaw": self.row(TimelimitRaw="31"),
               "State": self.row(State="FAILED"), "ExitCode": self.row(ExitCode="1:0"),
               "NodeList": self.row(NodeList="nid000001"), "JobID": self.row(JobID="202")}
        ref = self.slurm_receipt()
        for field, rows in bad.items():
            with self.subTest(field=field), self.assertRaisesRegex(rl.Refused, f"fails \\[.*'{field}'"):
                self.slurm_gate(ref, rows)
        with self.assertRaisesRegex(rl.Refused, "not one allocation"):
            self.slurm_gate(ref, self.row() * 2)
        # #1916 delta read, BLOCKER 3: the job ran THIS PW's job copy at this M, set and table, under -q debug
        pw = Path(ref.rsplit(":", 1)[0]).parent.parent
        lines = {"another script": self.submit_line(ref, script=f"{pw}/job/other.sh"),
                 "another merge commit": self.submit_line(ref, m="n" * 40),
                 "another set": self.submit_line(ref).replace(" rerun debug ", " new debug "),
                 "another table": self.submit_line(ref, tsha="u" * 64),
                 "another QOS": self.submit_line(ref, q="regular"),
                 "another job name": self.submit_line(ref).replace("-J ensll5ddbg_rerun", "-J ensll5ddbg_rerunx"),
                 "not sbatch": "srun " + self.submit_line(ref),
                 "an argument appended": self.submit_line(ref) + " x",
                 "empty": ""}
        for what, line in lines.items():
            with self.subTest(submit_line=what), self.assertRaisesRegex(rl.Refused, "fails \\['SubmitLine'\\]"):
                self.slurm_gate(ref, self.row(SubmitLine=line))
        reordered = self.submit_line(ref).replace("-q debug -t 00:30:00", "-t 00:30:00 -q debug")
        self.assertTrue(self.slurm_gate(ref, self.row(SubmitLine=reordered))["job"]["pass"])   # options in any order
        cases = {"another job id in the receipt": (dict(n=1, slurm_job="999"), "is not the PW's debug.jobid"),
                 "an array element": (dict(n=2, array_job="77"), "is not the PW's debug.jobid"),
                 "no node": (dict(n=3, node=None), "'NodeList'"),
                 "another job-script copy": (dict(n=4, copy=False), "is not this deploy's sbatch_ll5d.sh")}
        for what, (kw, why) in cases.items():
            with self.subTest(what=what):
                n = kw.pop("n")
                copy = kw.pop("copy", True)
                ref = self.slurm_receipt(n, copy=copy, **kw)
                if not copy:
                    (Path(ref.rsplit(":", 1)[0]).parent.parent / "job" / "sbatch_ll5d.sh").write_text("other\n")
                with self.assertRaisesRegex(rl.Refused, why):
                    self.slurm_gate(ref, self.row())

    def test_sacct_failing_refuses(self):
        with mock.patch.object(rl.subprocess, "run", lambda *a, **k: SimpleNamespace(returncode=1, stdout="",
                                                                                      stderr="sacct: error")):
            with self.assertRaisesRegex(rl.Refused, "sacct -j 201 failed"):
                rl.sacct_job("201")
        seen = []
        with mock.patch.object(rl.subprocess, "run", lambda argv, **k: seen.append(argv) or SimpleNamespace(
                returncode=0, stdout="201|ensll5ddbg_rerun|m3246_g|gpu_debug|30|COMPLETED|0:0|nid1|sbatch a|b\n",
                stderr="")):
            self.assertEqual(rl.sacct_job("201"), [["201", "ensll5ddbg_rerun", "m3246_g", "gpu_debug", "30",
                                                    "COMPLETED", "0:0", "nid1", "sbatch a|b"]])   # the line is last
        self.assertEqual(seen[0][:6], ["sacct", "-X", "-n", "-P", "-j", "201"])

    def test_the_receipt_pw_is_this_sets_under_the_scratch_root(self):
        """#1916 read 1, Q3: the receipt's PW is ensemble-debug-ll5d-<set>-<UTC> directly under the PW's scratch
        root."""
        ref = self.slurm_receipt(5)
        with self.assertRaisesRegex(rl.Refused, "its PW is not ensemble-debug-ll5d-new-<UTC>"):
            self.slurm_gate(ref, self.row(), which="new")
        other = self.t / "other"
        other.mkdir()
        pw = Path(ref.rsplit(":", 1)[0]).parent.parent
        pw.rename(other / pw.name)
        with self.assertRaisesRegex(rl.Refused, "its PW is not ensemble-debug-ll5d-rerun-<UTC> under"):
            self.slurm_gate(f"{other / pw.name}/debug/debug-run.json:{ref.rsplit(':', 1)[1]}", self.row())

    def test_the_first_pass_needs_the_preflights_sacct_pass(self):
        ref = {"path": "/ps/ensemble-debug-ll5d-rerun-20261209T120000Z/debug/debug-run.json", "sha256": "4" * 64}
        g = {"table_ref": {"sha256": "t"}, "plan_ref": {"sha256": "p"}, "plan": {"gates": {"debug_run": ref}}}
        good = {"pass": "preflight", "pass_all": True, "table": {"sha256": "t"}, "plan": {"sha256": "p"},
                "gates": {"debug_run": {"pass": True, **ref, "job": {"pass": True, "job": "201"}}}}
        pw = self.t / "pw"

        def gate(doc):
            if (pw / "preflight").exists():
                (pw / "preflight" / "preflight.json").unlink()
            put(pw, "preflight/preflight.json", json.dumps(doc).encode())
            return rl.preflight_gate(SimpleNamespace(pw=pw), g)

        self.assertEqual(gate(good), {"pass": True, "job": "201"})
        dr = good["gates"]["debug_run"]
        for what, doc in {"not a PASS": {**good, "pass_all": False}, "another table": {**good, "table": {"sha256": "u"}},
                          "another plan": {**good, "plan": {"sha256": "q"}},
                          "another receipt": {**good, "gates": {"debug_run": {**dr, "sha256": "5" * 64}}},
                          "no sacct job": {**good, "gates": {"debug_run": {k: v for k, v in dr.items() if k != "job"}}},
                          "a failed sacct job": {**good, "gates": {"debug_run": {**dr, "job": {"pass": False}}}},
                          "a failed sacct job with its id": {**good, "gates": {"debug_run": {
                              **dr, "job": {"pass": False, "job": "201"}}}},
                          "another pass's record": {**good, "pass": "first"}}.items():
            with self.subTest(what=what), self.assertRaisesRegex(rl.Refused, "the preflight's record is not a PASS"):
                gate(doc)
        (pw / "preflight" / "preflight.json").unlink()
        with self.assertRaises(FileNotFoundError):
            rl.preflight_gate(SimpleNamespace(pw=pw), g)

    def test_main_runs_the_first_pass_only_after_the_preflight_gate(self):
        pw = self.t / "ps" / "ensemble-ll5d-rerun-20261209T120000Z"
        pw.mkdir(parents=True)
        ran = []

        def refuse(a, g):
            raise rl.Refused("the preflight's record is not a PASS (test)")
        argv = ["--pass", "first", "--set", "rerun", "--pw", str(pw), "--wrapper", str(self.t), "--producer", str(self.t),
                "--refs", str(self.t), "--table", "t:" + "a" * 64, "--plan", "p:" + "b" * 64,
                "--debug-receipt", "/r:" + "c" * 64]
        g = {"plan": {"members_per_task": 1, "n_members": 1, "n_tasks": 1}, "n_reads": 0, "relocation_verdict": "PASS"}
        for gate, want_rc, want_ran in ((refuse, 2, []), (lambda a, g: {"pass": True, "job": "201"}, 0, [1])):
            if (pw / "first").exists():
                import shutil
                shutil.rmtree(pw / "first")
            with mock.patch.dict(os.environ, {}), mock.patch.object(rl, "gates", lambda a, out: g), \
                    mock.patch.object(rl, "base_record", lambda *x: {}), mock.patch.object(rl, "preflight_gate", gate), \
                    mock.patch.object(rl, "first_pass", lambda *x: ran.append(1) or {"pass_all": True}):
                os.environ.pop(rl.DRY_ENV, None)
                self.assertEqual(rl.main(argv), want_rc)
            self.assertEqual(ran, want_ran)                  # the control: with a passing gate the first pass runs
        self.assertEqual(json.loads((pw / "first" / "launch-run.json").read_text())["preflight"]["job"], "201")

    def test_a_deploy_changed_during_main_or_debug_fails_the_pass(self):
        """ll5d-repin-r3: main and debug end with deploy_unchanged; its False fails the pass (rc 3), True passes it."""
        m = {"name": "m", "set": "rerun", "route": "fixval", "product": "ll5d_g18_stat_2.npz"}
        pre = {"pass": True, "job": "201"}
        g = {"plan": {"members_per_task": 1, "n_members": 1, "n_tasks": 1}, "n_reads": 0, "relocation_verdict": "PASS",
             "table_ref": "T", "plan_ref": "P", "members": [m]}
        tail = ["--set", "rerun", "--wrapper", str(self.t), "--producer", str(self.t), "--refs", str(self.t),
                "--table", "t:" + "a" * 64]
        prod = ["--plan", "p:" + "b" * 64, "--debug-receipt", "/r:" + "c" * 64]
        for unchanged, want in ((False, 3), (True, 0)):
            pw = self.t / "ps" / f"ensemble-ll5d-rerun-20261209T1200{int(unchanged):02d}Z"
            (pw / "first").mkdir(parents=True)
            (pw / "first" / "launch-run.json").write_text(json.dumps(
                {"pass_all": True, "table": "T", "plan": "P", "preflight": pre}))
            dbg = self.pw(f"ensemble-debug-ll5d-{int(unchanged)}")
            with mock.patch.dict(os.environ, {}), mock.patch.object(rl, "gates", lambda a, out: dict(g)), \
                    mock.patch.object(rl, "base_record", lambda *x: {"attempts": {}}), \
                    mock.patch.object(rl, "preflight_gate", lambda a, g: pre), \
                    mock.patch.object(rl, "run_members", lambda *x: True), \
                    mock.patch.object(rl, "run_debug", lambda *x: True), \
                    mock.patch.object(rl, "deploy_unchanged", lambda g, r: unchanged):
                os.environ.pop(rl.DRY_ENV, None)
                with self.subTest(pass_="main", unchanged=unchanged):
                    self.assertEqual(rl.main(["--pass", "main", "--task", "0", "--pw", str(pw), *tail, *prod]), want)
                os.environ.pop(rl.DRY_ENV, None)
                with self.subTest(pass_="debug", unchanged=unchanged):
                    self.assertEqual(rl.main(["--pass", "debug", "--pw", str(dbg), *tail]), want)

    # --- #1916 read 1, MAJOR 8: only the committed table
    def test_only_the_committed_table_is_used(self):
        put(self.t, f"{rl.PKG}/tables/SHA256SUMS", f"{'a' * 64}  ll5d-launch.json\n{'b' * 64}  x.json\n".encode())
        rl.committed_table(self.t, {"sha256": "a" * 64})
        with self.assertRaisesRegex(rl.Refused, "is not the committed tables/SHA256SUMS"):
            rl.committed_table(self.t, {"sha256": "b" * 64})

    # --- #1916 read 1, MAJOR 5: the step's own environment agrees with the pass
    def test_the_step_flag_follows_the_pass(self):
        table = {"cv": {"path": "/cv.npz", "sha256": "c" * 64}}
        m = {"set": "rerun", "route": "cbind", "code_reference": "r.npz", "klass": "K"}
        with mock.patch.object(rl, "writer_argv", lambda *a: ["W"]):
            prod = rl.step_cmd(table, self.t, self.t, self.t, m, "/o", None)
            dbg = rl.step_cmd(table, self.t, self.t, self.t, m, "/o", None, dry=True)
        self.assertEqual(prod[prod.index("--dry-run") + 1], "0")
        self.assertEqual(dbg[dbg.index("--dry-run") + 1], "1")
        seen = []
        root = self.t / "dbg2"
        root.mkdir()
        g = {"table": {}, "wrapper": self.t, "members": [m for m in self.MEMBERS if m["set"] == "rerun"]}
        a = SimpleNamespace(producer=self.t, refs=self.t, srun=list(rl.SRUN), python=sys.executable, set="rerun")

        def fake_launch(cmd, log, srun, python, name):
            log.with_suffix(".out").write_text("")
            return SimpleNamespace(wait=lambda: 3), ["fake"], []
        with mock.patch.dict(os.environ, {}), mock.patch.object(rl.rp, "launch", fake_launch), \
                mock.patch.object(rl, "step_cmd", lambda *x, **k: seen.append(k) or ["true"]):
            os.environ.pop(rl.DRY_ENV, None)
            rl.run_debug(g, a, root, {"attempts": {}})
        self.assertEqual(seen, [{"dry": True, "free": None}] * 2)

    def test_the_step_refuses_an_env_that_is_not_its_pass(self):
        import subprocess
        base = [sys.executable, "-I", "-B", str(HERE / "ll5d_step.py"), "--producer", str(self.t / "noproducer"),
                "--cv", str(self.t / "cv.npz"), "--cv-sha256", "c" * 64]
        tail = ["--", "/w/nd-unfolding/ensemble/fixval/ens_ll5d_cbind.py", "run"]
        env0 = {k: v for k, v in os.environ.items() if k != rl.DRY_ENV}
        for dry, env, refused in (("0", {rl.DRY_ENV: "1"}, True), ("0", {rl.DRY_ENV: ""}, True),
                                  ("1", {}, True), ("1", {rl.DRY_ENV: "0"}, True),
                                  ("0", {}, False), ("1", {rl.DRY_ENV: "1"}, False)):
            with self.subTest(dry=dry, env=env):
                r = subprocess.run([*base, "--dry-run", dry, *tail], capture_output=True, text=True,
                                   env={**env0, **env}, timeout=60)
                self.assertEqual(r.returncode, 9, r.stdout + r.stderr)
                said = json.loads(r.stdout.splitlines()[-1])["refused"]
                if refused:
                    self.assertIn("ENS_DRY_RUN=", said)
                else:                                   # past the guard: the cv read (no producer here) stops it
                    self.assertIn("cv.npz unread", said)
        r = subprocess.run([*base, *tail], capture_output=True, text=True, env=env0, timeout=60)
        self.assertIn("--dry-run", json.loads(r.stdout.splitlines()[-1])["refused"])
        for other in ("/w/nd-unfolding/ensemble/ens_other.py", "/w/ens_ll5d_b.py", "/w/x/fixval/ens_ll5d_fix.py",
                      "/w/nd-unfolding/ensemble/ens_ll5d_b.py", "/w/nd-unfolding/ensemble/ens_ll5d_cbind.py"):
            with self.subTest(wrapper=other):
                r = subprocess.run([*base, "--dry-run", "0", "--", other, "run"], capture_output=True, text=True,
                                   env=env0, timeout=60)
                self.assertIn("the command after -- must be", json.loads(r.stdout.splitlines()[-1])["refused"])

    # --- #1916 read 1, MAJOR 6: the witness's node
    def test_the_witness_needs_two_known_different_nodes(self):
        rl.witness_gate({"node": "nid1"}, {"node": "nid2"}, 4)
        for main_node, node in (("nid1", "nid1"), ("nid1", None), ("nid1", ""), (None, "nid2"), ("", "nid2")):
            with self.subTest(main=main_node, node=node), self.assertRaisesRegex(rl.Refused, "both must be known"):
                rl.witness_gate({"node": main_node}, {"node": node}, 4)

    PRE = {"pass": True, "job": "201"}

    def chain(self, name, first_pre=PRE, main_pre=PRE):
        """A submit PW after first and main element 0 (on nid1), each record carrying the given preflight."""
        pw = self.t / "ps" / name
        put(pw, "first/launch-run.json", json.dumps({"pass_all": True, "table": {"t": 1}, "plan": {"p": 1},
                                                     "preflight": first_pre}).encode())
        put(pw, "main/task-0/launch-run.json", json.dumps({"pass": "main", "table": {"t": 1}, "plan": {"p": 1},
                                                           "task": 0, "node": "nid1", "preflight": main_pre}).encode())
        return pw

    def run_pass(self, pw, which, node, pre=PRE):
        """main() for ``which`` (main or repeat, task 0) on ``node``; run_members records its members, then stops."""
        g = {"plan": {"members_per_task": 1, "n_members": 1, "n_tasks": 1}, "n_reads": 0, "relocation_verdict": "PASS",
             "table_ref": {"t": 1}, "plan_ref": {"p": 1}, "members": [{"name": "m0"}]}
        argv = ["--pass", which, "--set", "rerun", "--pw", str(pw), "--wrapper", str(self.t), "--producer", str(self.t),
                "--refs", str(self.t), "--table", "t:" + "a" * 64, "--plan", "p:" + "b" * 64, "--task", "0",
                "--debug-receipt", "/r:" + "c" * 64]
        if (pw / which / "task-0").exists():
            import shutil
            shutil.rmtree(pw / which / "task-0")
        ran = []

        def gate(a, g):
            if pre is None:
                raise rl.Refused("the preflight's record is not a PASS (test)")
            return pre
        with mock.patch.dict(os.environ, {}), mock.patch.object(rl, "gates", lambda a, out: g), \
                mock.patch.object(rl, "base_record", lambda *x: {"node": node}), \
                mock.patch.object(rl, "preflight_gate", gate), \
                mock.patch.object(rl, "run_members", lambda g, a, root, ms, rec: ran.append([m["name"] for m in ms])
                                  or (_ for _ in ()).throw(rl.Refused("stop after the control (test)"))):
            os.environ.pop(rl.DRY_ENV, None)
            self.assertEqual(rl.main(argv), 2)
        return ran

    def test_the_repeat_pass_refuses_the_main_elements_node_before_running(self):
        """main() itself applies the witness gate: on the main element's node the repeat pass runs nothing."""
        pw = self.chain("ensemble-ll5d-rerun-20261209T130000Z")
        self.assertEqual(self.run_pass(pw, "repeat", "nid1"), [])
        self.assertEqual(self.run_pass(pw, "repeat", "nid2"), [["m0"]])     # the control: on another node it runs

    def test_main_and_repeat_need_the_same_preflight_as_the_records_before_them(self):
        """#1916 delta read, BLOCKER 3: no pass after the preflight runs without it, and main and repeat take the first
        pass's (and repeat the main element's) preflight, not a record with only pass_all, table and plan."""
        other = {"pass": True, "job": "999"}
        self.assertEqual(self.run_pass(self.chain("ensemble-ll5d-rerun-20261209T130001Z"), "main", "nid3"), [["m0"]])
        for i, (what, (kw, which, pre)) in enumerate({
                "main, no preflight now": ({}, "main", None), "repeat, no preflight now": ({}, "repeat", None),
                "main, first has none": (dict(first_pre=None), "main", self.PRE),
                "main, first has another": (dict(first_pre=other), "main", self.PRE),
                "repeat, first has none": (dict(first_pre=None), "repeat", self.PRE),
                "repeat, main has none": (dict(main_pre=None), "repeat", self.PRE),
                "repeat, main has another": (dict(main_pre=other), "repeat", self.PRE)}.items(), 10):
            with self.subTest(what=what):
                pw = self.chain(f"ensemble-ll5d-rerun-20261209T1300{i}Z", **kw)
                self.assertEqual(self.run_pass(pw, which, "nid2", pre), [])

    def test_a_changed_receipt_file_is_refused(self):
        """The director's addition: the file on pscratch re-hashed; any mismatch with the GO's sha refuses."""
        spec = self.receipt()
        f = Path(spec.rsplit(":", 1)[0])
        f.write_text(f.read_text() + " ")
        with self.assertRaisesRegex(rl.Refused, "re-hashes to"):
            self.gate(spec)


class GresNone(unittest.TestCase):
    """A step with no GRES option takes all four of the job's GPUs, so srun runs a wave's steps one at a time
    (pilot-c's smoke 62927881; §8's run 2, 62951480). run_pilot.SRUN (FROZEN) lacks --gres=none; this driver has its
    own SRUN and refuses any step launcher without it."""

    def argv(self, srun=None):
        d = tempfile.gettempdir()
        return ["--pass", "debug", "--set", "rerun", "--pw", d, "--wrapper", d, "--producer", d, "--refs", d,
                "--table", f"{d}/t.json:{'0' * 64}", *([] if srun is None else ["--srun-json", json.dumps(srun)])]

    def test_the_default_launcher_is_the_pilots_packing_plus_gres_none(self):
        self.assertEqual(rl.SRUN, [*rl.rp.SRUN, "--gres=none"])
        self.assertEqual(rl.SRUN, ["srun", "--exact", "-n1", "-c", "32", "--mem", "56G", "--gres=none"])
        self.assertEqual(rl.parse(self.argv()).srun, rl.SRUN)

    def test_parse_refuses_a_launcher_without_gres_none(self):
        for srun in ([], list(rl.rp.SRUN), ["srun", "--gres=gpu:1"]):
            with self.subTest(srun=srun), open(os.devnull, "w") as null, mock.patch("sys.stderr", null):
                with self.assertRaises(SystemExit) as cm:
                    rl.parse(self.argv(srun))
                self.assertEqual(cm.exception.code, 2)

    def test_launch_refuses_a_launcher_without_gres_none_before_any_step(self):
        calls = []
        with mock.patch.object(rl.rp, "launch", lambda *a: calls.append(a) or "launched"):
            for srun in ([], list(rl.rp.SRUN)):
                with self.subTest(srun=srun), self.assertRaises(rl.Refused):
                    rl.launch(["x"], Path("log"), srun, "py", "m")
            self.assertEqual(calls, [])
            self.assertEqual(rl.launch(["x"], Path("log"), rl.SRUN, "py", "m"), "launched")
            self.assertEqual(calls, [(["x"], Path("log"), rl.SRUN, "py", "m")])

    def test_both_member_loops_launch_through_the_refusing_launch(self):
        """run_members and run_debug: a launcher without --gres=none refuses before rp.launch is reached."""
        src = (HERE / "run_ll5d_launch.py").read_text()
        self.assertEqual(src.count("rp.launch("), 1)                 # inside launch() only
        self.assertEqual(src.count("= launch(cmd, logs / m[\"name\"], a.srun, a.python, m[\"name\"])"), 2)
        t = Path(tempfile.mkdtemp())
        try:
            (t / "r").mkdir()
            put(t, rl.CBIND_WRAPPER, b"# cbind\n")
            a = SimpleNamespace(python=sys.executable, refs=t, producer=t, srun=list(rl.rp.SRUN))
            m = {"name": "ll5d_g18_stat_1", "set": "rerun", "route": "cbind", "product": "ll5d_g18_stat_1.npz"}
            reached = []
            with mock.patch.object(rl.rp, "launch", lambda *x: reached.append(x)), \
                    mock.patch.object(rl, "step_cmd", lambda *x, **k: ["true"]):
                with self.assertRaises(rl.Refused):
                    rl.run_members({"table": {}, "wrapper": t, "plan": {"check_concurrency": 1}}, a, t / "r", [m], {"attempts": {}})
            self.assertEqual(reached, [])
        finally:
            import shutil
            shutil.rmtree(t)

    def test_the_job_script_passes_no_launcher(self):
        src = (HERE / "sbatch_ll5d.sh").read_text()
        self.assertNotIn("--srun", src)
        self.assertEqual(src.count('run_ll5d_launch.py" "${A[@]}"'), 1)


SACCT_HEAD = "JobID|JobName|State|ExitCode|Start|End|ElapsedRaw|NodeList|MaxRSS|AllocTRES"


def fetch(jobs, files=()):
    """jobs: [(job id, name, state, [(step name, start offset s, tres[, elapsed])])]; files: [(rel, doc)]."""
    import time as _t
    out = ["== sacct x", SACCT_HEAD]
    for jid, name, state, steps in jobs:
        out.append(f"{jid}|{name}|{state}|0:0|2026-12-10T03:00:00|Unknown|1|nid1||cpu=128,gres/gpu=4")
        out.append(f"{jid}.batch|batch|{state}|0:0|2026-12-10T03:00:00|Unknown|1|nid1||cpu=128,gres/gpu=4")
        for k, (step, off, tres, *el) in enumerate(steps):
            start = _t.strftime("%Y-%m-%dT%H:%M:%S", _t.gmtime(1797000000 + off))
            out.append(f"{jid}.{k}|{step}|{state}|0:0|{start}|Unknown|{el[0] if el else 600}|nid1||{tres}")
    for rel, doc in files:
        raw = json.dumps(doc)
        out.append(f"== FILE {rel} sha256={'0' * 64} bytes={len(raw)}")
        out.append(raw)
        out.append("")
    return "\n".join(out) + "\n== MANIFEST\n"


def members(n):
    return [f"ll5d_m{i}" for i in range(n)]


def packed(names, skew=0):
    return [(m, 1000 * (i // cp.LANES) + (skew if i % cp.LANES == cp.LANES - 1 else 0), "cpu=32,mem=56G,node=1")
            for i, m in enumerate(names)]


def record(names):
    return {"members": names, "attempts": {m: {"wave": i // cp.LANES + 1} for i, m in enumerate(names)}}


PRE = ("preflight/preflight.json", {"plan_summary": {"members_per_task": 6, "n_members": 10}})


class Packing(unittest.TestCase):

    def setUp(self):
        self.d = Path(tempfile.mkdtemp(prefix="ll5d-pack-"))

    def tearDown(self):
        import shutil
        shutil.rmtree(self.d)

    def check(self, text):
        f = self.d / "s.out"
        f.write_text(text)
        out = self.d / "stdout"
        import contextlib
        with open(out, "w") as fh, contextlib.redirect_stdout(fh):
            rc = cp.main([str(f)])
        return rc, out.read_text()

    def test_binds_to_the_driver(self):
        self.assertEqual(cp.LANES, rl.rp.LANES)

    def test_every_set_names_a_member_job(self):
        for which in rl.SETS:
            for name in (f"ensll5ddbg_{which}", f"ensll5d_{which}_main", f"ensll5d_{which}_repeat"):
                with self.subTest(name=name):
                    self.assertTrue(cp.JOB.fullmatch(name))
        for name in ("ensll5ddbg_both", "ensll5d_validation_first", "ensll5d_validationx_main"):
            self.assertIsNone(cp.JOB.fullmatch(name), name)

    def test_a_packed_run_with_its_records_passes(self):
        t0, t1 = members(6), members(10)[6:]
        text = fetch([("700_0", "ensll5d_rerun_main", "COMPLETED", packed(t0)),
                      ("700_1", "ensll5d_rerun_main", "COMPLETED", packed(t1)),
                      ("700", "ensll5d_rerun_main", "COMPLETED", []),
                      ("701_0", "ensll5d_rerun_repeat", "COMPLETED", packed(t0[:1])),
                      ("699", "ensll5ddbg_rerun", "COMPLETED", packed(members(5)))],
                     [PRE, ("main/task-0/launch-run.json", record(t0)), ("main/task-1/launch-run.json", record(t1)),
                      ("repeat/task-0/launch-run.json", record(t0[:1])), ("debug/debug-run.json", record(members(5)))])
        rc, out = self.check(text)
        self.assertEqual(rc, 0, out)
        self.assertEqual(out.count("ok   "), 2 + 1 + 1 + 2, out)

    def test_a_step_holding_gpus_fails(self):
        steps = packed(members(6))
        steps[2] = (*steps[2][:2], "cpu=32,gres/gpu:a100=4,gres/gpu=4,mem=56G,node=1")
        rc, out = self.check(fetch([("700_0", "ensll5d_rerun_main", "RUNNING", steps)], [PRE]))
        self.assertEqual(rc, 1, out)
        self.assertIn("holds GPUs", out)

    def test_the_tolerance_is_five_seconds(self):
        for skew, want in ((5, 0), (6, 1)):
            with self.subTest(skew=skew):
                names = members(6)
                rc, out = self.check(fetch([("700_0", "ensll5d_rerun_main", "COMPLETED", packed(names, skew))],
                                           [PRE, ("main/task-0/launch-run.json", record(names))]))
                self.assertEqual(rc, want, out)

    def test_a_serialized_live_task_fails_from_the_preflight_count(self):
        """No record yet (a start+10 fetch): one step, 542 s old, alone in its wave of four."""
        rc, out = self.check(fetch([("700_0", "ensll5d_rerun_main", "RUNNING",
                                     [("ll5d_m0", 0, "cpu=32,mem=56G,node=1", 542)])], [PRE]))
        self.assertEqual(rc, 1, out)
        self.assertIn("only 1 of 4 steps started", out)

    def test_a_wave_caught_starting_checks_nothing_but_not_in_an_ended_job(self):
        steps = packed(members(4)) + [("ll5d_m4", 1000, "cpu=32,mem=56G,node=1", 3)]
        rc, out = self.check(fetch([("700_0", "ensll5d_rerun_main", "RUNNING", steps)], [PRE]))
        self.assertEqual(rc, 0, out)
        self.assertIn("wave 2: starting (1 of 2", out)
        names = members(6)
        rc, out = self.check(fetch([("700_0", "ensll5d_rerun_main", "FAILED", steps)],
                                   [PRE, ("main/task-0/launch-run.json", record(names))]))
        self.assertEqual(rc, 1, out)
        self.assertIn("FAIL", out)

    def test_an_ended_job_needs_its_record_and_every_wave(self):
        names = members(6)
        rc, out = self.check(fetch([("700_0", "ensll5d_rerun_main", "COMPLETED", packed(names))], [PRE]))
        self.assertEqual(rc, 1, out)
        self.assertIn("holds no run record", out)
        rc, out = self.check(fetch([("700_0", "ensll5d_rerun_main", "CANCELLED by 1", packed(names[:4]))],
                                   [PRE, ("main/task-0/launch-run.json", record(names))]))
        self.assertEqual(rc, 1, out)
        self.assertIn("no step in a job that ended CANCELLED", out)
        rc, out = self.check(fetch([("700_0", "ensll5d_rerun_main", "RUNNING", packed(names[:4]))], [PRE]))
        self.assertEqual(rc, 0, out)
        self.assertIn("not reached (RUNNING)", out)

    def test_steps_must_be_the_records_waves(self):
        names = members(6)
        steps = packed(names)
        steps[1], steps[4] = (names[4], *steps[1][1:]), (names[1], *steps[4][1:])      # swapped across waves
        rc, out = self.check(fetch([("700_0", "ensll5d_rerun_main", "COMPLETED", steps)],
                                   [PRE, ("main/task-0/launch-run.json", record(names))]))
        self.assertEqual(rc, 1, out)
        self.assertIn("are not the record's wave", out)
        steps = packed(names)
        steps[0], steps[1] = (names[1], *steps[0][1:]), (names[0], *steps[1][1:])      # within one wave: fine
        rc, out = self.check(fetch([("700_0", "ensll5d_rerun_main", "COMPLETED", steps)],
                                   [PRE, ("main/task-0/launch-run.json", record(names))]))
        self.assertEqual(rc, 0, out)
        bad = record(names)
        bad["attempts"][names[4]]["wave"] = 1
        rc, out = self.check(fetch([("700_0", "ensll5d_rerun_main", "COMPLETED", packed(names))],
                                   [PRE, ("main/task-0/launch-run.json", bad)]))
        self.assertEqual(rc, 2, out)

    def test_more_steps_than_members_fails(self):
        rc, out = self.check(fetch([("700_1", "ensll5d_rerun_main", "RUNNING", packed(members(5)))], [PRE]))
        self.assertEqual(rc, 1, out)                       # task 1 of 6-per-task over 10 members runs 4
        self.assertIn("5 steps, 4 members", out)

    def test_a_repeat_task_runs_its_one_witness(self):
        """C-REPEAT's witness is the task's first member: a repeat task runs one step, whatever main's count is."""
        rc, out = self.check(fetch([("701_0", "ensll5d_rerun_repeat", "RUNNING", packed(members(1)))], [PRE]))
        self.assertEqual(rc, 0, out)
        rc, out = self.check(fetch([("701_0", "ensll5d_rerun_repeat", "RUNNING", packed(members(2)))], [PRE]))
        self.assertEqual(rc, 1, out)
        self.assertIn("2 steps, 1 members", out)

    def test_a_live_debug_job_without_its_record_leaves_its_short_wave_open(self):
        rc, out = self.check(fetch([("699", "ensll5ddbg_new", "RUNNING", packed(members(5)))]))
        self.assertEqual(rc, 0, out)
        self.assertIn("wave 2: open (1 steps", out)
        rc, out = self.check(fetch([("699", "ensll5ddbg_new", "COMPLETED", packed(members(5)))]))
        self.assertEqual(rc, 1, out)

    def test_nothing_to_check_is_not_a_pass(self):
        for text in (fetch([("700_[0-1%2]", "ensll5d_rerun_main", "PENDING", [])]),
                     fetch([("700_0", "ensll5d_rerun_main", "PENDING", [])], [PRE]),
                     fetch([("9", "other", "COMPLETED", packed(members(4)))]), "== MANIFEST\n",
                     f"== sacct x\n{SACCT_HEAD}\n"):
            with self.subTest(text=text[:60]):
                rc, out = self.check(text)
                self.assertNotEqual(rc, 0, out)
                self.assertNotIn("PACKING PASS", out)



# ------------------------------------------------------------------- KNOWN_ISSUES 113 re-pin (the director, 2026-12-12)

def fix_member(name, product, route="fixval", which="rerun", klass="LL5D toys"):
    return {"name": name, "set": which, "route": route, "product": product, "klass": klass, "code_reference": product}


VAL = [fix_member(f"v{k}", p, route=r, which="validation", klass="K")
       for k, (p, r) in enumerate(sorted(rl.mlt.VALIDATION_SET.items()))]


class Routes(unittest.TestCase):
    """Sets and routes: set new is refused in this package (FixFreeMode is a follow-up PR); set validation is exactly
    RS5's five with their routes; a member on a fix route runs tier3's wrapper in --fix-validation with its --class."""

    TABLE = {"cv": {"path": "/cv.npz", "sha256": "c" * 64},
             "fix_files": {"path": "pkg/tables/fix-files.json", "sha256": "f" * 64}}

    def test_set_new_runs_route_refree_only(self):
        new = fix_member("d", "ll5d_g18_stat_51.npz", "refree", "new")
        self.assertEqual(rl.set_members({"members": [new]}, "new"), [new])
        with self.assertRaisesRegex(rl.Refused, "route it does not allow"):
            rl.set_members({"members": [dict(new, route="cbind")]}, "new")

    def test_the_validation_set_is_exactly_rs5(self):
        self.assertEqual(len(rl.set_members({"members": VAL}, "validation")), 5)
        cases = {"one short": VAL[:-1],
                 "one more": [*VAL, fix_member("x", "ll5d_g18_stat_2.npz", which="validation")],
                 "a route swapped": [dict(m, route="cbind") if m["route"] == "validation" else m for m in VAL],
                 "a row repeated (ll5d-repin-r1)": [*VAL, dict(VAL[0], name="v0b")]}
        for what, members in cases.items():
            with self.subTest(what), self.assertRaisesRegex(rl.Refused, "validation set"):
                rl.set_members({"members": members}, "validation")

    def test_a_route_outside_its_set_refuses(self):
        with self.assertRaisesRegex(rl.Refused, "route it does not allow"):
            rl.set_members({"members": [fix_member("a", "ll5d_g18_stat_2.npz", "validation")]}, "rerun")

    def cmd(self, member):
        t = Path(tempfile.mkdtemp())
        with mock.patch.object(rl, "writer_argv", lambda *a: ["W"]):
            return rl.step_cmd(self.TABLE, t, t, t, member, "/o", None), t

    def test_a_fix_route_runs_fix_validation_with_its_class(self):
        for route, which in (("fixval", "rerun"), ("validation", "validation")):
            with self.subTest(route):
                cmd, w = self.cmd(fix_member("a", "ll5d_g18_toy_all_1.npz", route, which, klass="LL5D toys"))
                head = cmd[cmd.index("--") + 1:]
                self.assertEqual(head[:3], [str(w / rl.FIX_WRAPPER), "run", "--fix-validation"])
                self.assertEqual(head[head.index("--class") + 1], "LL5D toys")
                self.assertEqual(head[head.index("--fix-files") + 1], str(w / "pkg/tables/fix-files.json"))
                self.assertEqual(head[head.index("--expect-fix-files-sha256") + 1], "f" * 64)
                self.assertEqual(head[head.index("--code-reference") + 1], str(w / "ll5d_g18_toy_all_1.npz"))
                self.assertNotIn("--stat-reference-argv", head)

    def test_a_cbind_member_runs_cbind_mode_with_its_class(self):
        """Route cbind: tier3's ens_ll5d_cbind.py run (CBindMode at M'), its release class, its tape reference; the
        argv parses under the wrapper's own ens_capture.split_run_args, as ens_ll5d_cbind.run_main calls it."""
        cmd, w = self.cmd(fix_member("c", "ll5d_g18_central_T.npz", "cbind", klass="LL5D null roles"))
        head = cmd[cmd.index("--") + 1:]
        self.assertEqual(head[:2], [str(w / rl.CBIND_WRAPPER), "run"])
        for flag in ("--fix-validation", "--fix-files", "--expect-fix-files-sha256", "--reference-free"):
            self.assertNotIn(flag, head)
        sys.path.insert(0, str(REPO / "nd-unfolding/ensemble"))
        import ens_capture as cap
        refs, wargv, opts = cap.split_run_args(head[2:], extra=("--stat-reference-argv",))
        self.assertEqual((refs, wargv), ([w / "ll5d_g18_central_T.npz"], ["W"]))
        self.assertEqual((opts["definition"], opts["producer_repo"], opts["class"], opts["reference_free"]),
                         ("135", w, "LL5D null roles", False))
        for klass in (None, ""):
            with self.subTest(klass=klass), self.assertRaisesRegex(rl.Refused, "no release class"):
                self.cmd(fix_member("c", "ll5d_g18_central_T.npz", "cbind", klass=klass))

    def test_an_unknown_route_has_no_command(self):
        with self.assertRaisesRegex(rl.Refused, "has no step command"):
            self.cmd(fix_member("d", "ll5d_g18_stat_51.npz", "bogus", "new"))

    def test_route_refree_is_set_new_s_and_needs_its_references(self):
        with self.assertRaisesRegex(rl.Refused, "route refree is set new's"):
            self.cmd(fix_member("d", "ll5d_g18_stat_51.npz", "refree", "rerun"))
        with self.assertRaisesRegex(rl.Refused, "route refree is set new's"):
            self.cmd(fix_member("d", "ll5d_g18_stat_51.npz", "cbind", "new"))
        with self.assertRaisesRegex(rl.Refused, "needs its census, validation and stat reference"):
            self.cmd(fix_member("d", "ll5d_g18_stat_51.npz", "refree", "new"))

    def test_a_fix_member_is_checked_by_fixval_check(self):
        """member_checks calls tier3's fixval-check (not rerun-check) with the A3 verdict and checker, the fix files,
        the producer and the two pinned inputs; a cbind member calls tier3's cbind-check with rerun-check's flags."""
        t = Path(tempfile.mkdtemp())
        put(t, "m.tsv", b"ll5d_g18_toy_all_1.npz\t" + b"a" * 64 + b"\nll5d_g18_central_T.npz\t" + b"b" * 64 + b"\n")
        table = {"ref_dir": "refs", "rerun_manifest": "m.tsv", "pins_pair": {"old": "o" * 64, "new": "n" * 64},
                 "sources": {"a3_verdict": {"path": "v.json", "sha256": "1" * 64},
                             "a3_checker": {"path": "c.py", "sha256": "2" * 64}},
                 "world": {"files": {"--npz": "/s/in.npz", "--bkg": "/s/bkg.npz"}},
                 "reads_receipted": {"/s/in.npz": {"sha256": "3" * 64}, "/s/bkg.npz": {"sha256": "4" * 64}},
                 "fix_files": {"path": "ff.json", "sha256": "5" * 64}}
        g = {"table": table, "wrapper": t, "relocation_verdict": "PASS",
             "cbind_sha256": put(t, rl.CBIND_WRAPPER, b"# cbind\n")["sha256"]}
        a = SimpleNamespace(refs=t, producer=t / "prod", python=sys.executable)
        seen = []
        for m in (fix_member("a", "ll5d_g18_toy_all_1.npz"), fix_member("c", "ll5d_g18_central_T.npz", "cbind")):
            out = t / m["name"]
            out.mkdir()
            with mock.patch.object(rl, "side_controls", lambda *x: {"pass": True}), \
                    mock.patch.object(rl.subprocess, "run", lambda argv, **k: seen.append(argv) or
                                      SimpleNamespace(returncode=0, stdout="")):
                (t / f"root-{m['name']}").mkdir()
                rl.member_checks(g, a, m, out, t / f"root-{m['name']}")
        fix, cb = seen
        self.assertEqual(fix[2:4], [str(t / rl.FIX_WRAPPER), "fixval-check"])
        want = {"--relocation-verdict": str(t / "v.json"), "--expect-relocation-verdict-sha256": "1" * 64,
                "--relocation-checker": str(t / "c.py"), "--expect-relocation-checker-sha256": "2" * 64,
                "--fix-files": str(t / "ff.json"), "--expect-fix-files-sha256": "5" * 64,
                "--producer-repo": str(t / "prod"), "--npz": "/s/in.npz", "--expect-npz-sha256": "3" * 64,
                "--bkg": "/s/bkg.npz", "--expect-bkg-sha256": "4" * 64, "--pins-old": "o" * 64, "--pins-new": "n" * 64}
        self.assertEqual({k: fix[fix.index(k) + 1] for k in want}, want)
        self.assertEqual(cb[2:4], [str(t / rl.CBIND_WRAPPER), "cbind-check"])
        self.assertEqual(cb[cb.index("--relocation-verdict") + 1], "PASS")


class SetNew(unittest.TestCase):
    """Set new in the re-pin (the director, 2026-12-12, set-new scope ruling; D03): route refree runs tier3's
    FixFreeMode with the frozen roster and input manifest, the array's directory census and RS5's stat-1 fix
    validation; the roster's argv sha is the same in every deploy (D03 a); a census that is missing, failed or changed
    refuses the task before any member (D03 b); the repeat array is charged at its own limit."""

    _built = None
    STAND = {"path": "/x/stand", "sha256": "0" * 64}

    @classmethod
    def built(cls):
        if cls._built is None:
            import re as _re
            login = (HERE / "ll5d_login.sh").read_text()
            commit, producer = (_re.search(rf"^{k}=([0-9a-f]{{40}})", login, _re.M).group(1)
                                for k in ("COMMIT", "PRODUCER"))
            cls._built = rl.mlt.build(REPO, commit, producer)
        return cls._built

    def setUp(self):
        self.t = Path(tempfile.mkdtemp()).resolve()

    def free(self):
        return {"census": {"path": "/pw/first/dir-census.json", "sha256": "1" * 64},
                "validation": {"done": {"path": "/rs5/RUN.done", "sha256": "2" * 64},
                               "fixval": {"path": "/rs5/rerun/v.json", "sha256": "3" * 64}}}

    @staticmethod
    def writer(cmd):
        return cmd[[k for k, x in enumerate(cmd) if x == "--"][1] + 1:]

    def test_the_committed_set_new_files_are_the_generator_s(self):
        table, _, _, files = self.built()
        for name, ref in (("new-inputs.json", table["new_set"]["inputs"]), ("new-roster.tsv", table["new_set"]["roster"])):
            raw = (REPO / ref["path"]).read_bytes()
            self.assertEqual(raw, files[name], name)
            self.assertEqual(sha(raw), ref["sha256"])
        sums = (HERE / "tables" / "SHA256SUMS").read_text()
        for name, raw in files.items():
            self.assertIn(f"{sha(raw)}  {name}\n", sums)
        self.assertEqual(table["new_set"]["inputs"]["n"], 749)
        self.assertEqual(table["new_set"]["roster"]["class"], "LL5D null roles")
        # every cbind member carries its one release class (CBindMode's --class): 354 null roles, 7 extras
        import collections
        cb = [m for m in table["members"] if m["route"] == "cbind"]
        self.assertEqual(collections.Counter(m.get("klass") for m in cb), {"LL5D null roles": 354, "LL5D extras": 7})

    def test_D03a_the_roster_argv_sha_is_the_same_in_two_deploys(self):
        """The writer argv of a set new member is byte-identical under two deploy roots, and the wrapper's own
        roster reader (ensemble_common.roster_row) takes its ens_capture.argv_sha256 from the COMMITTED roster; a rerun
        member's argv, by contrast, names its deploy (the check can see a root)."""
        table, *_ = self.built()
        sys.path.insert(0, str(REPO / "nd-unfolding/ensemble"))
        import ens_capture as cap
        import ensemble_common as ec
        roster = (REPO / table["new_set"]["roster"]["path"]).read_bytes()
        news = [m for m in table["members"] if m["set"] == "new"]
        for m in (news[0], news[1949], news[1950], news[-1]):
            with self.subTest(m["name"]):
                a = rl.step_cmd(table, Path("/deploy/A-20261213T000000Z/deploy"), Path("/p"), Path("/r"), m,
                                "/pwA/main/task-0/x", "/s.json", free=self.free())
                b = rl.step_cmd(table, Path("/other/B-20261214T111111Z/deploy"), Path("/p"), Path("/r"), m,
                                "/pwB/repeat/task-9/x", "/s.json", free=self.free())
                wa, wb = self.writer(a), self.writer(b)
                self.assertEqual(cap.roster_argv(wa), cap.roster_argv(wb))
                self.assertEqual(cap.argv_sha256(wa), cap.argv_sha256(wb))
                row = ec.roster_row(roster, "135", "ll5d_b", m["product"][:-4], cap.argv_sha256(wa))
                self.assertEqual(row["class"], "LL5D null roles")
                self.assertEqual(wa[wa.index("--pins") + 1], table["world"]["pins"])
                self.assertFalse(wa[wa.index("--manifest") + 1].startswith("/"))
        rr = next(m for m in table["members"] if m["set"] == "rerun")
        ra = rl.writer_argv(table, Path("/deploy/A"), rr, "/o")
        rb = rl.writer_argv(table, Path("/other/B"), rr, "/o")
        self.assertNotEqual(cap.argv_sha256(ra), cap.argv_sha256(rb))

    def test_the_roster_refuses_a_stat_1_that_is_not_set_validation_s_and_an_out_dependent_sha(self):
        """new_roster takes its class from the stat-1 fix validation of set validation only, and refuses an argv sha
        that moves with --out (a stand-in ens_capture that hashes --out too)."""
        import copy, hashlib
        table, *_ = self.built()
        sys.path.insert(0, str(REPO / "nd-unfolding/ensemble"))
        import ens_capture as cap
        import ensemble_common as ec
        for field, value in (("route", "cbind"), ("set", "rerun")):
            with self.subTest(field):
                members = copy.deepcopy(table["members"])
                next(m for m in members if m["product"] == rl.mlt.NEW_VALIDATION)[field] = value
                with self.assertRaisesRegex(rl.mlt.Refused, "not a classed fix-validation member"):
                    rl.mlt.new_roster(table, members, cap, ec)

        class OutCap:
            check_class = staticmethod(cap.check_class)
            argv_sha256 = staticmethod(lambda argv: hashlib.sha256("\0".join(argv).encode()).hexdigest())
        with self.assertRaisesRegex(rl.mlt.Refused, "depends on --out"):
            rl.mlt.new_roster(table, table["members"], OutCap, ec)

    def test_the_refree_command(self):
        table, *_ = self.built()
        m = next(m for m in table["members"] if m["set"] == "new")
        w = Path("/dep")
        cmd = rl.step_cmd(table, w, Path("/prod"), Path("/refs"), m, "/out", "/s.json", free=self.free())
        head = cmd[cmd.index("--") + 1:]
        head = head[:head.index("--")]
        self.assertEqual(head[:3], [str(w / rl.FIX_WRAPPER), "run", "--reference-free"])
        opts = dict(zip(head[3::2], head[4::2]))
        ns = table["new_set"]
        self.assertEqual(opts, {
            "--definition": "135", "--producer-repo": "/prod",
            "--input-manifest": str(w / ns["inputs"]["path"]), "--expect-input-manifest-sha256": ns["inputs"]["sha256"],
            "--validation": "/rs5/RUN.done", "--expect-validation-sha256": "2" * 64,
            "--validation-rerun": "/rs5/rerun/v.json", "--expect-validation-rerun-sha256": "3" * 64,
            "--roster": str(w / ns["roster"]["path"]), "--expect-roster-sha256": ns["roster"]["sha256"],
            "--dir-census": "/pw/first/dir-census.json", "--expect-dir-census-sha256": "1" * 64,
            "--stat-reference-argv": "/s.json"})
        self.assertNotIn("--code-reference", head)
        sys.path.insert(0, str(REPO / "nd-unfolding/ensemble/fixval"))
        import ens_ll5d_fix as fx                       # tier3's own parser takes it as a reference-free run
        refs, wargv, o, kind = fx.split_args(cmd[cmd.index("--") + 2:][1:])
        self.assertEqual((refs, kind, o["reference_free"]), ([], "reference-free", True))
        self.assertEqual(wargv, self.writer(cmd))

    def test_the_stat_reference_argv_is_repo_relative_for_set_new(self):
        table, *_ = self.built()
        m = next(m for m in table["members"] if m["set"] == "new")
        path = rl.stat_reference(table, Path("/dep"), m, self.t)
        argv = json.loads(path.read_text())
        self.assertEqual(argv[argv.index("--pins") + 1], table["world"]["pins"])

    # --- D03 (b): the census-first array
    def first(self, pw, census_raw=b'{"verdict": "PASS"}\n', **edit):
        path = pw / "first" / rl.CENSUS
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(census_raw)
        rec = {"pass": True, "path": str(path), "sha256": sha(census_raw), **edit}
        return {"first": {"dir_census": rec}}, path          # as main() writes it: record.update(first=first_pass(...))

    def test_D03b_a_missing_failed_or_changed_census_refuses(self):
        pw = self.t / "ensemble-ll5d-new-20261213T000000Z"
        a = SimpleNamespace(pw=pw)
        first, path = self.first(pw)
        c = first["first"]["dir_census"]
        self.assertEqual(rl.first_census(a, first), {"path": str(path), "sha256": c["sha256"]})
        cases = {"no census in the first record": ({"first": {}}, "holds no passing directory census"),
                 "no first-pass block": ({}, "holds no passing directory census"),
                 "a census at the top level only (r2 BLOCKER: the record nests it under first)": (
                     {"dir_census": c}, "holds no passing directory census"),
                 "a failed census": ({"first": {"dir_census": dict(c, **{"pass": False})}}, "holds no passing"),
                 "a census of another path": ({"first": {"dir_census": dict(c, path=str(self.t / "x.json"))}},
                                              "holds no passing"),
                 "no sha": ({"first": {"dir_census": dict(c, sha256=None)}}, "holds no passing")}
        for what, (rec, why) in cases.items():
            with self.subTest(what), self.assertRaisesRegex(rl.Refused, why):
                rl.first_census(a, rec)
        path.write_bytes(b'{"verdict": "PASS", "dirs": []}\n')
        with self.assertRaisesRegex(rl.Refused, "gone or not the first step's"):
            rl.first_census(a, first)
        path.unlink()
        path.symlink_to(self.t / "elsewhere.json")
        (self.t / "elsewhere.json").write_bytes(b'{"verdict": "PASS"}\n')
        with self.assertRaisesRegex(rl.Refused, "gone or not the first step's"):
            rl.first_census(a, first)

    def test_D03b_main_refuses_a_changed_census_before_any_member(self):
        pw = self.t / "ps" / "ensemble-ll5d-new-20261213T000000Z"
        pw.mkdir(parents=True)
        first, path = self.first(pw)
        pre = {"pass": True, "job": "201"}
        (pw / "first" / "launch-run.json").write_text(json.dumps(            # the first record's own shape
            {"pass_all": True, "table": "T", "plan": "P", "preflight": pre, **first}))
        g = {"plan": {"members_per_task": 1, "n_members": 1, "n_tasks": 1,
                      "gates": {"validation_pass": {"fix_validation": self.free()["validation"]}}},
             "n_reads": 0, "relocation_verdict": "PASS", "table_ref": "T", "plan_ref": "P",
             "members": [{"name": "m", "set": "new", "route": "refree", "product": "ll5d_g18_stat_51.npz"}]}
        argv = ["--pass", "main", "--task", "0", "--set", "new", "--pw", str(pw), "--wrapper", str(self.t),
                "--producer", str(self.t), "--refs", str(self.t), "--table", "t:" + "a" * 64, "--plan", "p:" + "b" * 64,
                "--debug-receipt", "/r:" + "c" * 64]
        for changed, want_rc, want_ran in ((True, 2, []), (False, 0, [1])):
            if (pw / "main").exists():
                import shutil
                shutil.rmtree(pw / "main")
            path.write_bytes(b"changed\n" if changed else b'{"verdict": "PASS"}\n')
            ran, frees = [], []
            with mock.patch.dict(os.environ, {}), mock.patch.object(rl, "gates", lambda a, out: dict(g)), \
                    mock.patch.object(rl, "base_record", lambda *x: {"attempts": {}}), \
                    mock.patch.object(rl, "preflight_gate", lambda a, g: pre), \
                    mock.patch.object(rl, "deploy_unchanged", lambda g, r: True), \
                    mock.patch.object(rl, "run_members", lambda g, *x: ran.append(1) or frees.append(g["free"]) or True):
                os.environ.pop(rl.DRY_ENV, None)
                self.assertEqual(rl.main(argv), want_rc)
            self.assertEqual(ran, want_ran)                # the control: the unchanged census runs the members
        self.assertEqual(frees[0]["census"]["path"], str(path))
        self.assertEqual(frees[0]["validation"], self.free()["validation"])

    def test_the_census_is_the_wrappers_own_dir_census(self):
        """run_census calls ens_capture.dir_census on the world's three directories with set new's input manifest:
        PASS on the manifest's file set; a file the manifest does not name is a recorded FAIL, never a raise."""
        sys.path.insert(0, str(REPO / "nd-unfolding/ensemble"))
        import ens_capture as cap
        root = self.t / "ps"
        world = {"bank": str(root / "stage/bank"), "detector_dir": str(root / "stage/bank_detector"),
                 "prep": str(root / "stage/prep")}
        entries = []
        for key, names in (("bank", ["a.npy", "b.npy"]), ("detector_dir", ["d.npz"]), ("prep", ["p.txt"])):
            for n in names:
                f = Path(world[key]) / n
                f.parent.mkdir(parents=True, exist_ok=True)
                f.write_bytes(n.encode())
                entries.append({"name": f"stage/{Path(world[key]).name}/{n}", "sha256": sha(n.encode()), "receipt": None})
        raw = json.dumps({"schema": "ensemble-inputs/1", "definition": "135", "inputs": entries}).encode()
        inputs = put(self.t, "tables/new-inputs.json", raw)
        g = {"wrapper": self.t, "table": {"world": world, "new_set": {"inputs": inputs}}}
        ok = rl.run_census(g, self.t / "pw" / "first" / rl.CENSUS)
        self.assertTrue(ok["pass"], ok)
        self.assertEqual(ok["sha256"], sha((self.t / "pw" / "first" / rl.CENSUS).read_bytes()))
        rec = json.loads((self.t / "pw" / "first" / rl.CENSUS).read_text())
        self.assertEqual(sorted(d["role"] for d in rec["dirs"]), ["bank", "detector-dir", "prep"])
        cap.check_census(self.t / "pw" / "first" / rl.CENSUS, ok["sha256"], "135", inputs["sha256"])
        (Path(world["bank"]) / "extra.npy").write_bytes(b"x")
        bad = rl.run_census(g, self.t / "pw2" / rl.CENSUS)
        self.assertFalse(bad["pass"])
        self.assertIn("C-INPUT", bad["error"])

    def test_the_set_new_debug_pass_makes_its_census_first(self):
        members = [{"name": "d", "set": "new", "route": "refree", "product": "ll5d_g18_stat_51.npz"}]
        a = SimpleNamespace(producer=self.t, refs=self.t, srun=list(rl.SRUN), python=sys.executable, set="new")
        val = {"fix_validation": self.free()["validation"]}
        for census_ok in (False, True):
            root = self.t / f"dbg{census_ok}"
            root.mkdir()
            seen = []
            g = {"table": {}, "wrapper": self.t, "members": members, "new_validation": val}
            census = ({"pass": True, "path": str(root / rl.CENSUS), "sha256": "9" * 64} if census_ok
                      else {"pass": False, "path": str(root / rl.CENSUS), "error": "C-INPUT: x"})

            def fake_launch(cmd, log, srun, python, name):
                log.with_suffix(".out").write_text("")
                return SimpleNamespace(wait=lambda: 3), ["fake"], []
            with mock.patch.dict(os.environ, {}), mock.patch.object(rl.rp, "launch", fake_launch), \
                    mock.patch.object(rl, "run_census", lambda g, out: census), \
                    mock.patch.object(rl, "stat_reference", lambda *x: Path("/s.json")), \
                    mock.patch.object(rl, "step_cmd", lambda *x, **k: seen.append(k) or ["true"]):
                os.environ.pop(rl.DRY_ENV, None)
                rec = {"attempts": {}}
                self.assertFalse(rl.run_debug(g, a, root, rec))      # rc 3 either way; the census decides the launch
            if census_ok:
                self.assertEqual(seen, [{"dry": True, "free": {"census": {"path": census["path"], "sha256": "9" * 64},
                                                               "validation": val["fix_validation"]}}])
            else:
                self.assertEqual(seen, [])                 # no member ran without its census

    # --- the repeat array's own limit (the director, 2026-12-12)
    def test_the_reservation_floor_charges_the_repeat_at_its_own_limit(self):
        members = [{"name": f"m{k}", "set": "rerun", "route": "cbind"} for k in range(10)]
        base = {"members_per_task": 1, "time_limit": "01:00:00", "repeat_time_limit": "00:15:00",
                "array_max_concurrent": 1, "first_time_limit": "00:30:00", "scratch_need_kib": 1,
                "scratch_need_inodes": 1, "check_concurrency": 1, "run_tag": "x", "basis": {"path": "b", "sha256": "a" * 64}}
        with mock.patch.object(rl, "committed", lambda *a: b""), \
                mock.patch.object(rl, "pilot_part_gate", lambda *a: {"pass": True}), \
                mock.patch.object(rl, "binding_gate", lambda *a: {"pass": True}), \
                mock.patch.object(rl, "validation_gate", lambda *a, **k: {"pass": True}), \
                mock.patch.object(rl, "debug_gate", lambda *a, **k: {"pass": True}):
            def plan(res, **edit):
                return {"sets": {"rerun": {**base, "reservation_node_h": res, **edit}}, "gates": dict.fromkeys(rl.PLAN_GATES)}
            table = {"members": members, "sources": {"a3": {"sha256": "x"}}, "pins_pair": {"new": "n"},
                     "manifest_new_sha256": "m"}
            # 10 x (1 + 0.25) + 0.5 = 13.0: fits at 13.0, though the old 2 x 10 x 1 + 0.5 = 20.5 would refuse it
            out = rl.check_plan(plan(13.0), "rerun", table, {"sha256": "t"}, self.t, "R")
            self.assertEqual(out["reserved_node_h"], 13.0)
            with self.assertRaisesRegex(rl.Refused, r"under the arrays' 13\.00"):
                rl.check_plan(plan(12.9), "rerun", table, {"sha256": "t"}, self.t, "R")
            with self.assertRaisesRegex(rl.Refused, r"UNBOUND: plan set 'rerun' has null \['repeat_time_limit'\]"):
                rl.check_plan(plan(13.0, repeat_time_limit=None), "rerun", table, {"sha256": "t"}, self.t, "R")

    # --- the step runs in the deploy root
    def test_the_step_s_deploy_root(self):
        d = self.t / "deploy"
        (d / "nd-unfolding/ensemble/fixval").mkdir(parents=True)
        step = __import__("ll5d_step")
        self.assertEqual(step.deploy_root(str(d / "nd-unfolding/ensemble/ens_ll5d_b.py")), d)
        self.assertEqual(step.deploy_root(str(d / "nd-unfolding/ensemble/fixval/ens_ll5d_fix.py")), d)
        for bad in ("nd-unfolding/ensemble/ens_ll5d_b.py", str(self.t / "x/nd-unfolding/ensemble/ens_ll5d_b.py"),
                    str(d / "other/ensemble/ens_ll5d_b.py"), str(d / "nd-unfolding/ensemble/x/fixval/ens_ll5d_fix.py")):
            with self.subTest(bad):
                self.assertIsNone(step.deploy_root(bad))

    def test_the_step_execs_the_wrapper_in_the_deploy_root(self):
        import subprocess
        d = self.t / "deploy"
        ens = d / "nd-unfolding/ensemble/fixval"
        ens.mkdir(parents=True)
        (ens / "ens_ll5d_cbind.py").write_text("import json, os, sys\nprint(json.dumps({'cwd': os.getcwd(), 'argv': sys.argv[1:]}))\n")
        prod = self.t / "prod" / "nd-unfolding"
        prod.mkdir(parents=True)
        (prod / "fd_1b_inv.py").write_text("import hashlib\ndef sha256_noatime(p):\n    return hashlib.sha256(open(p, 'rb').read()).hexdigest()\n")
        cv = self.t / "cv.npz"
        cv.write_bytes(b"cv")
        env0 = {k: v for k, v in os.environ.items() if k != rl.DRY_ENV}
        r = subprocess.run([sys.executable, "-I", "-B", str(HERE / "ll5d_step.py"), "--producer", str(self.t / "prod"),
                            "--cv", str(cv), "--cv-sha256", sha(b"cv"), "--dry-run", "0", "--", str(ens / "ens_ll5d_cbind.py"),
                            "run", "x"], capture_output=True, text=True, cwd=str(self.t), env=env0, timeout=60)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        got = json.loads(r.stdout.splitlines()[-1])
        self.assertEqual((got["cwd"], got["argv"]), (str(d), ["run", "x"]))


class FirstPassCensus(unittest.TestCase):
    """The first pass of set new makes the directory census and its result is one of the pass's checks (D03 b: main
    and repeat then refuse without it). first_pass runs here with stand-in producer modules (fd_1b_inv, ll5d, ll5d_b)
    and 701 real pinned files, so every other check passes and the census alone decides pass_all."""

    TDW = "7" * 64
    CV = "c" * 64

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        t = Path(self.tmp.name)
        files = {}
        for k in range(701):
            f = t / "pinned" / f"f{k}"
            f.parent.mkdir(exist_ok=True)
            f.write_bytes(b"x")
            st = f.stat()
            files[str(f)] = {"size": st.st_size, "mtime_ns": st.st_mtime_ns}
        self.tags = [f"tag{k}" for k in range(6)]
        put(t, "w/pins.json", json.dumps({"files": files}).encode())
        put(t, "w/manifest.txt", "".join(f"{self.TDW}  {t}/bank/{g}_tdw.npy\n" for g in self.tags).encode())
        self.table = {"world": {"pins": "pins.json", "manifest": "manifest.txt", "bank": f"{t}/bank"},
                      "cv": {"path": f"{t}/cv.npz", "sha256": self.CV}}
        self.g = {"table": self.table, "wrapper": t / "w"}
        self.root = t / "first"
        self.root.mkdir()
        cv = self.table["cv"]["path"]
        inv = SimpleNamespace(sha256_noatime=lambda p: self.CV if str(p) == cv else self.TDW,
                              atime_check=lambda: {"moved": False})
        ll5d = SimpleNamespace(GEANT_BANK_TAGS=self.tags, TDW_REF_SHA256=self.TDW, load_world=lambda a: ({}, None))
        ll5d_b = SimpleNamespace(_world_args=lambda ap: None)
        self.mods = {"fd_1b_inv": inv, "ll5d": ll5d, "ll5d_b": ll5d_b}

    def tearDown(self):
        self.tmp.cleanup()

    def first(self, which, census):
        seen = []
        a = SimpleNamespace(set=which, producer=Path(self.tmp.name) / "prod")
        with mock.patch.dict(sys.modules, self.mods), mock.patch.object(rl, "world_argv", lambda *x: []), \
                mock.patch.object(rl, "run_census", lambda g, out: seen.append(out) or census):
            rec = rl.first_pass(self.g, a, self.root)
        return rec, seen

    def test_set_rerun_makes_no_census_and_passes(self):
        rec, seen = self.first("rerun", None)
        self.assertEqual((rec["pass_all"], seen), (True, []))
        self.assertNotIn("dir_census", rec)

    def test_set_new_makes_the_census_here_and_it_decides_the_pass(self):
        good = {"pass": True, "path": str(self.root / rl.CENSUS), "sha256": "1" * 64}
        rec, seen = self.first("new", good)
        self.assertEqual((seen, rec["dir_census"], rec["checks"]["dir_census"], rec["pass_all"]),
                         ([self.root / rl.CENSUS], good, True, True))
        rec, _ = self.first("new", {"pass": False, "path": str(self.root / rl.CENSUS), "error": "Refused: x"})
        self.assertEqual((rec["checks"]["dir_census"], rec["pass_all"]), (False, False))


class CbindAllow(unittest.TestCase):
    """Ruling (B): ens_ll5d_cbind.py is not a CODE_FILES digest; the deploy's copy must be a row of the plan's
    cbind_allow (sha256, PR, merge commit, committed read) whenever the set has a cbind member."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.w = Path(self.tmp.name)
        self.read = put(self.w, "reads/r.txt", b"dispositions\n")
        self.mod = put(self.w, rl.CBIND_WRAPPER, b"# cbind\n")["sha256"]
        self.cbind = [{"name": "c", "route": "cbind"}]

    def tearDown(self):
        self.tmp.cleanup()

    def row(self, **kw):
        return {"sha256": self.mod, "pr": 2131, "merge_commit": "8" * 40, "read": dict(self.read), **kw}

    def test_an_allowed_digest_passes_and_is_returned(self):
        other = self.row(sha256="a" * 64, pr=9)
        self.assertEqual(rl.cbind_gate({"cbind_allow": [other, self.row()]}, self.w, self.cbind), self.mod)
        self.assertEqual(rl.cbind_allow({"cbind_allow": [other, self.row()]}, self.w), {self.mod, "a" * 64})

    def test_a_digest_not_allowed_refuses(self):
        with self.assertRaisesRegex(rl.Refused, "not a row of the plan's cbind_allow"):
            rl.cbind_gate({"cbind_allow": [self.row(sha256="a" * 64)]}, self.w, self.cbind)
        (self.w / rl.CBIND_WRAPPER).write_bytes(b"# cbind, one byte on\n")      # the module changed at the deploy
        with self.assertRaisesRegex(rl.Refused, "not a row of the plan's cbind_allow"):
            rl.cbind_gate({"cbind_allow": [self.row()]}, self.w, self.cbind)

    def test_a_set_with_no_cbind_member_needs_no_allow_list(self):
        (self.w / rl.CBIND_WRAPPER).unlink()
        self.assertIsNone(rl.cbind_gate({}, self.w, [{"name": "n", "route": "refree"}]))
        self.assertIsNone(rl.cbind_gate({}, self.w, []))

    def test_the_committed_plan_admits_the_repositorys_module_by_its_own_row_only(self):
        """The director's FOLD (2026-12-13): #2140's module (merged before this package) is admitted by its own row of
        the COMMITTED plan.json, read against this repository; without that row the same plan refuses it."""
        plan = json.loads((HERE / "plan.json").read_bytes())
        digest = sha((REPO / rl.CBIND_WRAPPER).read_bytes())
        own = [r for r in plan["cbind_allow"] if r["pr"] == 2140]
        self.assertEqual([r["sha256"] for r in own], [digest])                # the row names exactly these bytes
        self.assertEqual(rl.cbind_gate(plan, REPO, self.cbind), digest)
        without = {**plan, "cbind_allow": [r for r in plan["cbind_allow"] if r["pr"] != 2140]}
        with self.assertRaisesRegex(rl.Refused, "not a row of the plan's cbind_allow"):
            rl.cbind_gate(without, REPO, self.cbind)

    def test_a_malformed_allow_list_refuses(self):
        bad = {"absent": {}, "empty": {"cbind_allow": []}, "not a list": {"cbind_allow": self.row()},
               "no pr": {"cbind_allow": [{k: v for k, v in self.row().items() if k != "pr"}]},
               "pr a bool": {"cbind_allow": [self.row(pr=True)]}, "pr zero": {"cbind_allow": [self.row(pr=0)]},
               "pr a string": {"cbind_allow": [self.row(pr="2131")]},
               "short merge commit": {"cbind_allow": [self.row(merge_commit="8" * 12)]},
               "digest not hex64": {"cbind_allow": [self.row(sha256=self.mod.upper())]},
               "a duplicate": {"cbind_allow": [self.row(), self.row(pr=7)]},
               "no read": {"cbind_allow": [{k: v for k, v in self.row().items() if k != "read"}]},
               "a read that does not re-hash": {"cbind_allow": [self.row(read={**self.read, "sha256": "0" * 64})]},
               "an absolute read": {"cbind_allow": [self.row(read={"path": str(self.w / self.read["path"]),
                                                                   "sha256": self.read["sha256"]})]}}
        for what, plan in bad.items():
            with self.subTest(what), self.assertRaisesRegex(rl.Refused, "UNBOUND" if what in ("absent", "empty", "not a list")
                                                            else "cbind_allow"):
                rl.cbind_gate(plan, self.w, self.cbind)

    def test_gates_checks_the_bound_plan_or_on_a_debug_pass_the_committed_plan(self):
        committed = {"schema": "ensemble-ll5d-plan/1", "cbind_allow": [{"sha256": "c0" * 32}], "gates": {}}
        put(self.w, f"{rl.PKG}/plan.json", json.dumps(committed).encode())
        bound = {"cbind_allow": ["BOUND"]}
        seen = []
        with mock.patch.object(rl, "load_named", lambda spec, schema: (bound if spec == "P" else {"members": []},
                                                                       {"sha256": spec})), \
                mock.patch.object(rl, "committed_table", lambda *x: None), \
                mock.patch.object(rl, "check_sources", lambda *x: None), \
                mock.patch.object(rl, "check_plan", lambda *x, **k: {}), \
                mock.patch.object(rl, "check_producer", lambda *x: None), \
                mock.patch.object(rl, "check_producer_commit", lambda *x: None), \
                mock.patch.object(rl, "check_sparse", lambda *x: 1), \
                mock.patch.object(rl, "set_members", lambda t, w: self.cbind), \
                mock.patch.object(rl, "check_reads", lambda *x: 0), \
                mock.patch.object(rl, "relocation", lambda *x: "PASS"), \
                mock.patch.object(rl, "check_deploy_delta", lambda *x: None), \
                mock.patch.object(rl, "cbind_gate", lambda plan, w, m: seen.append(plan["cbind_allow"]) or "D"):
            for which in ("debug", "main"):
                a = SimpleNamespace(table="T", plan="P", which=which, set="rerun", wrapper=self.w, producer=self.w,
                                    refs=self.w, python=sys.executable, debug_receipt="SPEC", pw=self.w / "ps" / "pw")
                self.assertEqual(rl.gates(a, self.w / f"r-{which}.json")["cbind_sha256"], "D")
        self.assertEqual(seen, [[{"sha256": "c0" * 32}], ["BOUND"]])

    def test_the_allow_list_is_checked_before_deploy_delta_imports_the_module(self):
        """ll5d-repin-r3 MAJOR: a module not on the list refuses before the child python imports it."""
        seen = []
        with mock.patch.object(rl, "load_named", lambda spec, schema: ({} if spec == "P" else {"members": []},
                                                                       {"sha256": spec})), \
                mock.patch.object(rl, "committed_table", lambda *x: None), \
                mock.patch.object(rl, "check_sources", lambda *x: None), \
                mock.patch.object(rl, "check_plan", lambda *x, **k: {}), \
                mock.patch.object(rl, "check_producer", lambda *x: None), \
                mock.patch.object(rl, "check_producer_commit", lambda *x: None), \
                mock.patch.object(rl, "check_sparse", lambda *x: 1), \
                mock.patch.object(rl, "set_members", lambda t, w: self.cbind), \
                mock.patch.object(rl, "check_deploy_delta", lambda *x: seen.append("DELTA")), \
                mock.patch.object(rl, "cbind_gate", lambda *x: seen.append("ALLOW") or (_ for _ in ()).throw(
                    rl.Refused("not a row"))):
            a = SimpleNamespace(table="T", plan="P", which="main", set="rerun", wrapper=self.w, producer=self.w,
                                refs=self.w, python=sys.executable, debug_receipt="SPEC", pw=self.w / "ps" / "pw")
            with self.assertRaisesRegex(rl.Refused, "not a row"):
                rl.gates(a, self.w / "r.json")
        self.assertEqual(seen, ["ALLOW"])

    def test_a_deploy_changed_during_the_pass_fails_it(self):
        import subprocess
        git = lambda *x: subprocess.run(["git", "-C", str(self.w), *x], check=True, capture_output=True, text=True)
        git("init", "-q")
        git("add", "-A")
        git("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "c")
        head = git("rev-parse", "HEAD").stdout.strip()
        record = {"deploy_commit": head}
        self.assertTrue(rl.deploy_unchanged({"wrapper": self.w}, record))
        self.assertEqual(record["deploy_commit_after"], head)
        (self.w / rl.CBIND_WRAPPER).write_bytes(b"# changed during the pass\n")
        self.assertFalse(rl.deploy_unchanged({"wrapper": self.w}, record))
        self.assertTrue(record["deploy_commit_after"].startswith("REFUSED"))
        self.assertFalse(rl.deploy_unchanged({"wrapper": self.w}, {"deploy_commit": "0" * 40}))

    def test_the_cbind_module_is_not_a_code_files_digest(self):
        self.assertNotIn(rl.CBIND_WRAPPER, rl.CODE_FILES)
        self.assertIn(rl.FIX_WRAPPER, rl.CODE_FILES)


class DeployDeltaParity(unittest.TestCase):
    """ll5d-repin-r2 MAJOR: for a set with a cbind member, gates() refuses on the deploy's OWN
    ens_ll5d_cbind.deploy_delta, run on the producer, not only on check_producer_commit's weaker subset."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.w = Path(self.tmp.name) / "w"
        self.prod = Path(self.tmp.name) / "prod"
        self.prod.mkdir()
        self.cbind = [{"name": "c", "route": "cbind"}]

    def tearDown(self):
        self.tmp.cleanup()

    def module(self, body: str):
        put(self.w, rl.CBIND_WRAPPER, f"import json, sys\ndef deploy_delta(root):\n{body}\n".encode())

    def gates(self, members):
        with mock.patch.object(rl, "load_named", lambda spec, schema: ({} if spec == "P" else {"members": []},
                                                                       {"sha256": spec})), \
                mock.patch.object(rl, "committed_table", lambda *x: None), \
                mock.patch.object(rl, "check_sources", lambda *x: None), \
                mock.patch.object(rl, "check_plan", lambda *x, **k: {}), \
                mock.patch.object(rl, "check_producer", lambda *x: None), \
                mock.patch.object(rl, "check_producer_commit", lambda *x: None), \
                mock.patch.object(rl, "check_sparse", lambda *x: 1), \
                mock.patch.object(rl, "set_members", lambda t, w: members), \
                mock.patch.object(rl, "cbind_gate", lambda *x: None), \
                mock.patch.object(rl, "check_reads", lambda *x: 0), \
                mock.patch.object(rl, "relocation", lambda *x: "PASS"):
            a = SimpleNamespace(table="T", plan="P", which="main", set="rerun", wrapper=self.w, producer=self.prod,
                                refs=self.w, python=sys.executable, debug_receipt="SPEC", pw=self.w / "ps" / "pw")
            return rl.gates(a, self.w / "r.json")

    def test_a_producer_the_wrappers_deploy_delta_refuses_refuses_the_gates(self):
        self.module("    raise RuntimeError(f'code delta: the deploy marks [\\'x.py\\'] assume-unchanged at {root}')")
        with self.assertRaisesRegex(rl.Refused, r"deploy_delta refuses the producer \(rc 1\).*assume-unchanged at "
                                    + str(self.prod)):
            self.gates(self.cbind)

    def test_a_passing_deploy_delta_is_recorded_from_the_producer(self):
        self.module("    return {'pass': True, 'root': str(root), 'mprime': 'M'}")
        g = self.gates(self.cbind)
        self.assertEqual(g["deploy_delta"], {"pass": True, "root": str(self.prod), "mprime": "M"})

    def test_anything_but_a_pass_refuses(self):
        for what, body in (("pass false", "    return {'pass': False}"), ("no pass", "    return {'mprime': 'M'}"),
                           ("pass a string", "    return {'pass': 'true'}"), ("not a dict", "    return [True]"),
                           ("exit 0 with a pass printed by hand", "    print(json.dumps({'pass': True})); sys.exit(3)"),
                           ("rc 0, nothing printed", "    sys.stdout.write(''); sys.stdout.flush(); import os; os._exit(0)"),
                           ("rc 0, not JSON", "    print('pass'); sys.stdout.flush(); import os; os._exit(0)")):
            with self.subTest(what):
                self.module(body)
                with self.assertRaisesRegex(rl.Refused, "deploy_delta refuses the producer"):
                    self.gates(self.cbind)

    def test_a_set_with_no_cbind_member_runs_no_deploy_delta(self):
        self.assertFalse((self.w / rl.CBIND_WRAPPER).exists())       # absent: running it would refuse
        self.assertIsNone(self.gates([{"name": "n", "route": "refree"}])["deploy_delta"])

    def test_the_real_module_runs_isolated_and_refuses_a_producer_that_is_not_m_prime(self):
        import subprocess
        subprocess.run(["git", "init", "-q", str(self.prod)], check=True)
        (self.prod / "a.py").write_text("x\n")
        for args in (("add", "a.py"), ("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "c")):
            subprocess.run(["git", "-C", str(self.prod), *args], check=True, capture_output=True)
        with mock.patch.dict(os.environ, {"PYTHONPATH": str(self.w)}), \
                self.assertRaisesRegex(rl.Refused, r"deploy_delta refuses the producer \(rc 1\)"
                                       r".*the deploy's HEAD [0-9a-f]{40} is not M'"):
            rl.check_deploy_delta(REPO, self.prod, sys.executable, self.cbind)


class ProducerCommit(unittest.TestCase):
    """Route cbind's deploy rule at every pass: the producer worktree is the table's producer commit exactly, clean,
    with its first parent (M'^1) in the clone (tier3's CBindMode, cbind-read-1 BLOCKER 1)."""

    def setUp(self):
        import subprocess
        self.tmp = tempfile.TemporaryDirectory()
        self.r = Path(self.tmp.name) / "p"
        self.r.mkdir()
        self.git = lambda *a: subprocess.run(["git", "-C", str(self.r), *a], capture_output=True, text=True, check=True)
        self.git("init", "-q")
        for k in (1, 2):
            (self.r / "a.py").write_text(f"v{k}\n")
            self.git("add", "a.py")
            self.git("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", f"c{k}")
        self.head = self.git("rev-parse", "HEAD").stdout.strip()

    def tearDown(self):
        self.tmp.cleanup()

    def check(self, commit=None):
        rl.check_producer_commit({"producer_commit": commit or self.head}, self.r)

    def test_the_deploy_at_its_commit_passes(self):
        self.check()
        (self.r / "untracked.py").write_text("x")              # untracked files are not the deploy's code
        self.check()

    def test_another_head_refuses(self):
        first = self.git("rev-parse", "HEAD^").stdout.strip()
        with self.assertRaisesRegex(rl.Refused, "the producer's HEAD"):
            self.check(first)
        self.git("checkout", "-q", "--detach", first)
        with self.assertRaisesRegex(rl.Refused, "the producer's HEAD"):
            self.check()

    def test_a_changed_tracked_file_refuses(self):
        (self.r / "a.py").write_text("edited\n")
        with self.assertRaisesRegex(rl.Refused, "changed tracked files"):
            self.check()
        self.git("checkout", "-q", "--", "a.py")
        self.git("rm", "-q", "--cached", "a.py")                # a staged change too
        with self.assertRaisesRegex(rl.Refused, "changed tracked files"):
            self.check()

    def test_a_clone_without_the_first_parent_refuses(self):
        import subprocess
        orphan = self.git("-c", "user.name=t", "-c", "user.email=t@t", "commit-tree",
                          self.git("rev-parse", "HEAD^{tree}").stdout.strip(), "-m", "o").stdout.strip()
        self.git("checkout", "-q", "--detach", orphan)
        with self.assertRaisesRegex(rl.Refused, "lacks"):
            self.check(orphan)

    def test_not_a_repo_refuses(self):
        with self.assertRaisesRegex(rl.Refused, "the producer's HEAD"):
            rl.check_producer_commit({"producer_commit": self.head}, Path(self.tmp.name) / "none")


class ConcurrentChecks(unittest.TestCase):
    """A wave's member checks run up to the plan's check_concurrency at once (the director's 10% node-h line,
    2026-12-12; bound to 1 until RS5 measures the checker's memory, ll5d-repin-r1 MAJOR): a barrier of LANES parties
    passes only if all LANES checks are in flight at once; at 1 no two checks ever overlap. A check that raises is
    that member's failed check, recorded with every other row (ll5d-repin-r1 MAJOR)."""

    def wave(self, conc, check):
        t = Path(tempfile.mkdtemp())
        (t / "r").mkdir()
        members = [fix_member(f"m{k}", f"ll5d_g18_stat_{k + 2}.npz") for k in range(rl.rp.LANES)]
        procs = iter(SimpleNamespace(wait=lambda: 0) for _ in members)
        with mock.patch.object(rl, "step_cmd", lambda *x, **k: ["true"]), \
                mock.patch.object(rl, "launch", lambda *x: (next(procs), ["true"], [])), \
                mock.patch.object(rl.rp, "read_record", lambda *x: {"verdict": "PASS"}), \
                mock.patch.object(rl, "member_checks", check):
            record = {"attempts": {}}
            ok = rl.run_members({"table": {}, "wrapper": t, "plan": {"check_concurrency": conc}},
                                SimpleNamespace(producer=t, refs=t, srun=[], python=""), t / "r", members, record)
        return ok, record, members

    def test_at_lanes_a_waves_checks_run_at_once_and_fill_their_own_rows(self):
        import threading
        barrier = threading.Barrier(rl.rp.LANES, timeout=10)

        def check(g, a, m, out, root):
            barrier.wait()
            return {"pass": m["name"] != "m1", "who": m["name"]}
        ok, record, members = self.wave(rl.rp.LANES, check)
        self.assertFalse(ok)
        self.assertEqual({n: (r["checks"]["who"], r["verdict"]) for n, r in record["attempts"].items()},
                         {m["name"]: (m["name"], "STOP" if m["name"] == "m1" else "PASS") for m in members})

    def test_at_one_no_two_checks_overlap(self):
        import threading
        import time as _t
        lock, live, peak = threading.Lock(), [0], [0]

        def check(g, a, m, out, root):
            with lock:
                live[0] += 1
                peak[0] = max(peak[0], live[0])
            _t.sleep(0.05)
            with lock:
                live[0] -= 1
            return {"pass": True, "who": m["name"]}
        ok, record, members = self.wave(1, check)
        self.assertTrue(ok)
        self.assertEqual(peak[0], 1)
        self.assertEqual([r["checks"]["who"] for r in record["attempts"].values()], [m["name"] for m in members])

    def test_a_raising_check_is_its_members_failed_check_and_keeps_the_waves_rows(self):
        def check(g, a, m, out, root):
            if m["name"] == "m2":
                raise rl.Refused("the checker refused")
            return {"pass": True, "who": m["name"]}
        for conc in (1, rl.rp.LANES):
            with self.subTest(conc=conc):
                ok, record, members = self.wave(conc, check)
                self.assertFalse(ok)
                self.assertEqual(set(record["attempts"]), {m["name"] for m in members})
                m2 = record["attempts"]["m2"]
                self.assertEqual((m2["verdict"], m2["checks"]), ("STOP", {"pass": False, "error": "Refused: the checker refused"}))
                self.assertTrue(all(r["verdict"] == "PASS" for n, r in record["attempts"].items() if n != "m2"))


class Sparse(unittest.TestCase):
    """The director (2026-12-12, (d)): a launch on a sparse deploy refuses at the start of the pass if a file the job
    opens at run time is missing: a producer file (sparse-required.txt) from the PRODUCER worktree, or a wrapper file
    the gates open (sparse-wrapper.txt; ll5d-repin-r1, BLOCKER) from the WRAPPER."""

    def setUp(self):
        self.t = Path(tempfile.mkdtemp())
        self.w, self.p = self.t / "w", self.t / "p"
        put(self.p, "nd-unfolding/a.py", b"x")
        put(self.p, "docs/b.json", b"{}")
        put(self.w, "docs/src.md", b"s")
        self.wrap("docs/src.md")

    def req(self, *lines):
        put(self.w, rl.SPARSE_REQUIRED, ("# generated\n" + "".join(f"{l}\n" for l in lines)).encode())

    def wrap(self, *lines):
        put(self.w, rl.SPARSE_WRAPPER, ("# generated\n" + "".join(f"{l}\n" for l in lines)).encode())

    def test_all_present_passes(self):
        self.req("nd-unfolding/a.py", "docs/b.json")
        self.assertEqual(rl.check_sparse(self.w, self.p), 3)

    def test_refusals(self):
        os.symlink(self.p / "docs/b.json", self.p / "docs/link.json")
        (self.p / "adir").mkdir()
        for what, lines in {"missing": ("nd-unfolding/a.py", "nd-unfolding/gone.py"), "symlink": ("docs/link.json",),
                            "directory": ("adir",), "absolute": ("/etc/hosts",), "dotdot": ("../p/docs/b.json",),
                            "empty": ()}.items():
            with self.subTest(what), self.assertRaises(rl.Refused):
                self.req(*lines)
                rl.check_sparse(self.w, self.p)

    def test_wrapper_files_are_checked_in_the_wrapper(self):
        """A driver read present only in the producer (or absent) refuses; the wrapper list must not be empty."""
        self.req("nd-unfolding/a.py")
        for what, lines in {"in the producer only": ("docs/b.json",), "absent": ("docs/gone.md",), "empty": ()}.items():
            with self.subTest(what), self.assertRaises(rl.Refused):
                self.wrap(*lines)
                rl.check_sparse(self.w, self.p)

    def test_the_committed_list_holds_the_writer(self):
        lines = (HERE / "sparse-required.txt").read_text().splitlines()
        for f in ("nd-unfolding/ll5d_b.py", "nd-unfolding/s5c_unfold.py", "nd-unfolding/fd_1b_toys.py",
                  "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/receipts-f1/run/cluster/f1b3/"
                  "prep/f1-prep-SHA256SUMS"):
            self.assertIn(f, lines)


class ValidationGate(unittest.TestCase):
    """validation_pass (RS5): a PASS of set validation on this table, producer and code with a main and a repeat record
    per member; at submit the purge gate re-hashes the adopted products and records on scratch."""

    CODE = {"x.py": "d" * 64}

    def setUp(self):
        self.t = Path(tempfile.mkdtemp()).resolve()
        self.scratch = self.t / "ps"
        self.pw = self.scratch / "ensemble-ll5d-validation-20261213T000000Z"
        self.table = {"members": VAL, "producer_commit": "p" * 40,
                      "new_set": {"validation_product": "ll5d_ar23_stat_1.npz"}}

    def verdict(self, edit=None):
        files = {}
        for k, m in enumerate(VAL):          # the canonical layout: one member per task, in the table's order
            for kind, rel in (("product", f"main/task-{k}/{m['name']}/{m['product']}"),
                              ("main", f"main/task-{k}/launch-run.json"), ("repeat", f"repeat/task-{k}/launch-run.json")):
                raw = f"{m['name']}-{kind}".encode()
                files[(m["name"], kind)] = {**put(self.pw, rel, raw), "path": str(self.pw / rel)}
        v = {"schema": "ensemble-ll5d-class/1", "set": "validation", "verdict": "PASS", "table_sha256": "t" * 64,
             "producer_commit": "p" * 40, "code": self.CODE, "pw": str(self.pw),
             "products": {m["name"]: files[(m["name"], "product")] for m in VAL},
             "records": [{"member": m["name"], "role": r, **files[(m["name"], r)]} for m in VAL
                         for r in ("main", "repeat")]}
        k, stat = next((k, m) for k, m in enumerate(VAL) if m["product"] == "ll5d_ar23_stat_1.npz")
        fv = {"member": stat["name"]}
        for kind, rel in (("done", f"main/task-{k}/{stat['name']}/RUN-ar23-stat-1-x.done"),
                          ("fixval", f"main/task-{k}/rerun/{stat['name']}.json")):
            fv[kind] = {**put(self.pw, rel, f"{kind}".encode()), "path": str(self.pw / rel)}
        v["fix_validation"] = fv
        # the plan's copy, as the binding script writes it: the verdict's two references before any edit (KI 121)
        copy = {k: {"path": fv[k]["path"], "sha256": fv[k]["sha256"]} for k in ("done", "fixval")}
        if edit:
            edit(v)
        return {**put(self.t, "verdict.json", json.dumps(v).encode()), "fix_validation": copy}

    def gate(self, ref, scratch=None):
        with mock.patch.object(rl, "code_digests", lambda w: self.CODE):
            return rl.validation_gate(ref, self.t, self.table, {"sha256": "t" * 64}, scratch=scratch)

    def test_a_pass_holds_with_and_without_the_purge_check(self):
        self.assertFalse(self.gate(self.verdict())["purge_checked"])
        out = self.gate(self.verdict(), scratch=self.scratch)
        self.assertTrue(out["purge_checked"])
        v = json.loads((self.t / "verdict.json").read_text())["fix_validation"]
        self.assertEqual(out["fix_validation"], {k: {"path": v[k]["path"], "sha256": v[k]["sha256"]}
                                                 for k in ("done", "fixval")})

    def test_refusals(self):
        with self.assertRaisesRegex(rl.Refused, "UNBOUND: gate validation_pass"):
            self.gate(None)
        def moved(v, old="ensemble-ll5d-", new="ensemble-debug-ll5d-"):    # the whole verdict, consistently, in another PW
            v["pw"] = v["pw"].replace(old, new)
            for f in [*v["products"].values(), *v["records"]]:
                f["path"] = f["path"].replace(old, new)
        # each case names the guard that must refuse it (ll5d-repin-r1's mutants: a bare Refused let a later guard
        # hide an earlier one)
        NOT_PASS, ROLES, CANON = "not a PASS of set validation", "one main and one repeat per member", "canonical path"
        cases = {"set": (lambda v: v.update(set="rerun"), NOT_PASS), "verdict": (lambda v: v.update(verdict="FAIL"), NOT_PASS),
                 "table": (lambda v: v.update(table_sha256="u" * 64), NOT_PASS),
                 "code": (lambda v: v.update(code={}), NOT_PASS),
                 "producer": (lambda v: v.update(producer_commit="q" * 40), NOT_PASS),
                 "a product short": (lambda v: v["products"].popitem(), "the adopted products are"),
                 "a repeat missing": (lambda v: v["records"].pop(), ROLES),
                 "a role doubled": (lambda v: v["records"][1].update(role="main"), ROLES),
                 "a record listed twice": (lambda v: v["records"].append(dict(v["records"][0])), ROLES),
                 "a relative path": (lambda v: next(iter(v["products"].values())).update(path="rel.bin"),
                                     "lacks an absolute path"),
                 "two members' products swapped": (lambda v: v["products"].update(
                     v0=v["products"]["v1"], v1=v["products"]["v0"]), CANON),
                 "a record of another PW": (lambda v: v["records"][0].update(
                     path=v["records"][0]["path"].replace("20261213T000000Z", "20261213T000001Z")), CANON),
                 "only the PW name changed": (lambda v: v.update(pw=v["pw"].replace("ensemble-ll5d-", "ensemble-debug-ll5d-")),
                                              "is not an ensemble-ll5d-validation"),
                 "no PW named": (lambda v: v.pop("pw"), "is not an ensemble-ll5d-validation"),
                 "all of it in a debug PW": (moved, "is not an ensemble-ll5d-validation"),
                 "no stat-1 fix validation": (lambda v: v.pop("fix_validation"), "no stat-1 fix validation"),
                 "the fix validation of another member": (lambda v: v["fix_validation"].update(member="v0"),
                                                          "no stat-1 fix validation"),
                 "a done marker without its sha": (lambda v: v["fix_validation"]["done"].pop("sha256"),
                                                   "no stat-1 fix validation"),
                 "a done marker of another member": (lambda v: v["fix_validation"]["done"].update(
                     path=v["fix_validation"]["done"]["path"].replace("/v2/", "/v0/")), CANON),
                 "a done marker not named RUN-*.done": (lambda v: v["fix_validation"]["done"].update(
                     path=v["fix_validation"]["done"]["path"].replace(".done", ".json")), CANON),
                 "the repeat pass's fixval record": (lambda v: v["fix_validation"]["fixval"].update(
                     path=v["fix_validation"]["fixval"]["path"].replace("/main/", "/repeat/")), CANON)}
        for what, (edit, why) in cases.items():
            with self.subTest(what), self.assertRaisesRegex(rl.Refused, why):
                self.gate(self.verdict(edit))

    def test_the_plans_fix_validation_must_be_the_verdicts(self):
        """KNOWN_ISSUES 121: set new's main and repeat passes read the plan's copy of fix_validation, so the gate refuses
        a plan whose copy is absent or differs from the verdict's in any path or sha256."""
        def plan(edit):
            ref = self.verdict()
            edit(ref)
            return ref
        cases = {"no copy": lambda r: r.pop("fix_validation"),
                 "another done sha256": lambda r: r["fix_validation"]["done"].update(sha256="e" * 64),
                 "another fixval path": lambda r: r["fix_validation"]["fixval"].update(
                     path=r["fix_validation"]["fixval"]["path"].replace(".json", "-2.json")),
                 "an extra key": lambda r: r["fix_validation"].update(member="v2")}
        for what, edit in cases.items():
            with self.subTest(what), self.assertRaisesRegex(rl.Refused, "the plan's fix_validation is not the verdict's"):
                self.gate(plan(edit))

    def test_the_purge_gate(self):
        ref = self.verdict()
        v = json.loads((self.t / ref["path"]).read_text())
        first = Path(next(iter(v["products"].values()))["path"])
        first.write_bytes(b"changed")
        with self.assertRaisesRegex(rl.Refused, "purge gate"):
            self.gate(ref, scratch=self.scratch)
        first.unlink()
        with self.assertRaisesRegex(rl.Refused, "purge gate"):
            self.gate(ref, scratch=self.scratch)
        with self.assertRaisesRegex(rl.Refused, "purge gate: .* not in a validation PW"):
            self.gate(self.verdict(), scratch=self.t / "elsewhere")
        for kind in ("done", "fixval"):          # set new's RS5 references are purge-checked too
            ref = self.verdict()
            f = Path(json.loads((self.t / ref["path"]).read_text())["fix_validation"][kind]["path"])
            f.write_bytes(b"changed")
            with self.subTest(kind), self.assertRaisesRegex(rl.Refused, "purge gate"):
                self.gate(ref, scratch=self.scratch)

if __name__ == "__main__":
    unittest.main()
