"""Tests of eavail139_reclassify.py on hand-built run-9-shaped records (one per rule, plus the edges the director named).

The module under test is loaded from $EAVAIL139_RECLASSIFY if set (the mutant harness points it at a mutated copy),
else from nd-unfolding/eavail139_reclassify.py beside this directory.
"""
import copy
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

MOD = Path(os.environ.get("EAVAIL139_RECLASSIFY") or Path(__file__).resolve().parents[1] / "eavail139_reclassify.py")
_spec = importlib.util.spec_from_file_location("eavail139_reclassify_under_test", MOD)
rc9 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(rc9)

P = "nd-unfolding/tests/test_eavail139_patch.py"
CLS = "nd-unfolding.tests.test_eavail139_patch.TestPatch"
OTHER = "nd-unfolding.tests.test_eavail_pion_mass.TestShift"
NO_CASE = "no case of the named test files failed (a collection or setup error, or another file)"
BROKEN_WHY = "the output names NameError: the mutant breaks before its guard runs"


def mutant(name, verdict, why, failures=(), tests=(P,)):
    return {"name": name, "path": "nd-unfolding/eavail139_patch.py", "tests": list(tests), "rc": 0 if verdict ==
            "SURVIVED" else 1, "verdict": verdict, "why": why, "failures": [dict(f) for f in failures],
            "seconds": 1.0, "tail": "..."}


def fail(kind="failure", type_="AssertionError", classname=CLS, case="test_x"):
    return {"classname": classname, "case": case, "kind": kind, "type": type_}


def record(*ms, control_rc=0, work_clean=True):
    return {"schema": "eavail139-mutation/2", "kill_rule": "failure", "work": "/w", "head": "0" * 40, "python": "py",
            "runner_sha256": rc9.RUNNER_SHA256, "mutants": list(ms), "started": "S",
            "control": {"rc": control_rc, "tests": [P], "tail": ""}, "killed": sum(m["verdict"] == "killed" for m in ms),
            "total": len(ms), "ended": "E", "work_clean_after": work_clean}


SETUP = fail(kind="error", type_='failed on setup with "AssertionError', case="test_a_bank_entry")


class TestRules(unittest.TestCase):
    def one(self, m):
        return rc9.reclassify(record(m))["mutants"][0]

    def test_rule1_killed_stays_killed(self):
        r = self.one(mutant("K", "killed", f"{CLS}::test_x AssertionError", [fail()]))
        self.assertEqual((r["verdict"], r["rule"]), ("killed", 1))
        self.assertEqual(r["why"], f"{CLS}::test_x AssertionError")

    def test_rule2_setup_error_in_a_named_file_is_killed_with_its_kind_and_type(self):
        r = self.one(mutant("S", "INVALID", NO_CASE, [SETUP]))
        self.assertEqual((r["verdict"], r["rule"]), ("killed", 2))
        self.assertEqual((r["kill_kind"], r["kill_type"]), ("error", 'failed on setup with "AssertionError'))
        self.assertIn("test_a_bank_entry", r["why"])

    def test_rule2_a_failure_kind_in_a_named_file_is_killed(self):
        r = self.one(mutant("F", "INVALID", NO_CASE, [fail(type_="KeyError")]))
        self.assertEqual((r["verdict"], r["kill_kind"], r["kill_type"]), ("killed", "failure", "KeyError"))

    def test_rule2_only_a_non_named_file_failing_stays_invalid(self):
        r = self.one(mutant("O", "INVALID", NO_CASE, [fail(classname=OTHER), fail(kind="error", classname=OTHER)]))
        self.assertEqual((r["verdict"], r["rule"], r["kill_kind"]), ("INVALID", 2, None))
        self.assertEqual(r["why"], NO_CASE)

    def test_rule2_no_failures_at_all_stays_invalid(self):
        self.assertEqual(self.one(mutant("N", "INVALID", NO_CASE, []))["verdict"], "INVALID")

    def test_rule2_a_kind_other_than_failure_or_error_does_not_kill(self):
        self.assertEqual(self.one(mutant("X", "INVALID", NO_CASE, [fail(kind="skipped")]))["verdict"], "INVALID")

    def test_rule2_a_why_that_differs_by_one_byte_stays_invalid(self):
        for why in (NO_CASE + " ", NO_CASE[:-1], NO_CASE.replace("named", "Named"), "x" + NO_CASE):
            with self.subTest(why=why):
                r = self.one(mutant("B", "INVALID", why, [SETUP]))
                self.assertEqual((r["verdict"], r["rule"]), ("INVALID", 3))

    def test_rule3_a_broken_why_stays_invalid_and_is_listed_for_a_ruling(self):
        out = rc9.reclassify(record(mutant("BR", "INVALID", BROKEN_WHY, [SETUP])))
        self.assertEqual((out["mutants"][0]["verdict"], out["mutants"][0]["rule"]), ("INVALID", 3))
        self.assertEqual(out["invalid_for_ruling"], [{"name": "BR", "why": BROKEN_WHY}])
        self.assertFalse(out["binds_without_ruling"])

    def test_rule4_a_survivor_stays_and_is_a_finding(self):
        out = rc9.reclassify(record(mutant("SV", "SURVIVED", "every named test passed")))
        self.assertEqual((out["mutants"][0]["verdict"], out["mutants"][0]["rule"]), ("SURVIVED", 4))
        self.assertEqual(out["findings"], ["SV"])
        self.assertFalse(out["binds_without_ruling"])

    def test_the_original_verdict_and_why_are_kept(self):
        r = self.one(mutant("S", "INVALID", NO_CASE, [SETUP]))
        self.assertEqual((r["original_verdict"], r["original_why"]), ("INVALID", NO_CASE))
        self.assertEqual(r["failures"], [SETUP])

    def test_the_input_record_is_not_modified(self):
        rec = record(mutant("S", "INVALID", NO_CASE, [SETUP]))
        before = copy.deepcopy(rec)
        rc9.reclassify(rec)
        self.assertEqual(rec, before)


class TestWholeRecord(unittest.TestCase):
    def full(self, **kw):
        return record(mutant("K", "killed", "k", [fail()]), mutant("S", "INVALID", NO_CASE, [SETUP]), **kw)

    def test_all_killed_with_a_clean_control_binds(self):
        out = rc9.reclassify(self.full())
        self.assertTrue(out["binds_without_ruling"])
        self.assertEqual(out["counts"], {"killed": 2, "INVALID": 0, "SURVIVED": 0})
        self.assertEqual(out["changed"], ["S"])

    def test_a_failed_control_does_not_bind(self):
        out = rc9.reclassify(self.full(control_rc=1))
        self.assertFalse(out["control_clean"])
        self.assertFalse(out["binds_without_ruling"])

    def test_a_dirty_worktree_after_does_not_bind(self):
        self.assertFalse(rc9.reclassify(self.full(work_clean=False))["binds_without_ruling"])

    def test_an_empty_record_does_not_bind(self):
        self.assertFalse(rc9.reclassify(record())["binds_without_ruling"])

    def test_refusals(self):
        cases = {
            "schema": lambda r: r.update(schema="eavail139-mutation/1"),
            "kill_rule": lambda r: r.update(kill_rule="assert"),
            "runner": lambda r: r.update(runner_sha256="0" * 64),
            "unfinished": lambda r: r.pop("ended"),
            "total": lambda r: r.update(total=3),
            "duplicate": lambda r: r["mutants"].append(dict(r["mutants"][0])) or r.update(total=3),
            "restore error": lambda r: r["mutants"].append({"name": "E", "error": "restore did not verify"})
            or r.update(total=3),
        }
        for label, f in cases.items():
            with self.subTest(label):
                rec = self.full()
                f(rec)
                with self.assertRaises(rc9.Refused):
                    rc9.reclassify(rec)


class TestCLI(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="eavail139-reclass-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)       # 2026-12-05: one directory leaked per case
        self.src = self.tmp / "run9.json"

    def cli(self, *args):
        return subprocess.run([sys.executable, str(MOD), *map(str, args)], capture_output=True, text=True)

    def test_writes_the_output_with_both_shas_and_exit_0_when_it_binds(self):
        self.src.write_text(json.dumps(record(mutant("S", "INVALID", NO_CASE, [SETUP]))))
        r = self.cli(self.src, self.tmp / "out.json")
        self.assertEqual(r.returncode, 0, r.stderr)
        out = json.loads((self.tmp / "out.json").read_text())
        self.assertEqual(out["input_sha256"], rc9.sha256(self.src))
        self.assertEqual(out["reclassifier_sha256"], rc9.sha256(MOD))
        self.assertEqual(out["mutants"][0]["verdict"], "killed")

    def test_exit_1_and_named_lines_when_a_ruling_is_needed(self):
        self.src.write_text(json.dumps(record(mutant("SV", "SURVIVED", "p"), mutant("BR", "INVALID", BROKEN_WHY))))
        r = self.cli(self.src, self.tmp / "out.json")
        self.assertEqual(r.returncode, 1, r.stderr)
        self.assertIn("[FINDING] SV SURVIVED", r.stdout)
        self.assertIn(f"[INVALID] BR: {BROKEN_WHY}", r.stdout)

    def test_refuses_to_overwrite_and_leaves_the_file(self):
        self.src.write_text(json.dumps(record(mutant("K", "killed", "k", [fail()]))))
        dst = self.tmp / "out.json"
        dst.write_text("keep")
        r = self.cli(self.src, dst)
        self.assertEqual(r.returncode, 2)
        self.assertEqual(dst.read_text(), "keep")

    def test_refuses_a_dangling_symlink_at_the_output(self):
        self.src.write_text(json.dumps(record(mutant("K", "killed", "k", [fail()]))))
        dst = self.tmp / "out.json"
        dst.symlink_to(self.tmp / "nowhere")
        self.assertEqual(self.cli(self.src, dst).returncode, 2)
        self.assertFalse((self.tmp / "nowhere").exists())

    def test_a_refused_record_exits_2_and_writes_nothing(self):
        rec = record(mutant("K", "killed", "k", [fail()]))
        rec["runner_sha256"] = "0" * 64
        self.src.write_text(json.dumps(rec))
        r = self.cli(self.src, self.tmp / "out.json")
        self.assertEqual(r.returncode, 2)
        self.assertIn("[REFUSED]", r.stderr)
        self.assertFalse((self.tmp / "out.json").exists())


if __name__ == "__main__":
    unittest.main()
