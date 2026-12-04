"""Tests for mutants-crd.py's verdicts (v1.1): an infrastructure error is never a verdict (the director, 2026-12-04). A
mutant whose harness run shows a full disk or an OSError, or whose tally does not reconcile, is INVALID, and the
campaign stops there. Nothing here runs the harness. Run: python3 -I test_mutants_crd_runner.py"""
import importlib.util
import subprocess
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("mutants_crd_under_test", HERE / "mutants-crd.py")
mc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mc)               # defines only; main() runs the campaign

BASE = ["a", "b", "c"]
ENOSPC_TAIL = ("Traceback (most recent call last):\n  File \"harness-crd.py\", line 1, in <module>\n"
               "OSError: [Errno 28] No space left on device: '/tmp/crd-harness.x/cases/v1-layout-only/outs'\n")


def run(rc=1, stdout="", stderr=""):
    return subprocess.CompletedProcess([], rc, stdout, stderr)


class Classify(unittest.TestCase):
    def test_kill_and_survive(self):
        self.assertEqual(mc.classify(run(), BASE, ["b"], BASE, "b"), "KILLED")
        self.assertEqual(mc.classify(run(), BASE, ["a"], BASE, "b"), "SURVIVED")
        self.assertEqual(mc.classify(run(rc=0), BASE, [], BASE, "b"), "SURVIVED")
        self.assertEqual(mc.classify(run(), ["a", "b"], ["b"], BASE, "b"), "SURVIVED", "a reconciled, different inventory")

    def test_disk_full_is_invalid_even_beside_a_kill(self):
        self.assertEqual(mc.classify(run(stdout="CASE b: FAIL No space left on device\n"), BASE, ["b"], BASE, "b"),
                         "INVALID")
        self.assertEqual(mc.classify(run(stderr="... [Errno 28] ..."), BASE, ["b"], BASE, "b"), "INVALID")

    def test_harness_oserror_is_invalid(self):
        self.assertEqual(mc.classify(run(stderr=ENOSPC_TAIL), None, [], BASE, "b"), "INVALID")
        self.assertEqual(mc.classify(run(stderr="PermissionError: [Errno 13] Permission denied: 'x'\n"), BASE, [],
                                     BASE, "b"), "INVALID")

    def test_unreconciled_tally_is_invalid(self):
        self.assertEqual(mc.classify(run(), None, ["b"], BASE, "b"), "INVALID")


class Campaign(unittest.TestCase):
    def mutants(self):
        f = mc.FILES[0]
        anchor = next(line for line in mc.src[f].splitlines(keepends=True) if mc.src[f].count(line) == 1)
        return [(f"m{i}", f, "b", anchor, anchor) for i in range(3)]

    def go(self, harness_fn):
        lines = []
        with tempfile.TemporaryDirectory() as td:
            rc = mc.campaign(self.mutants(), Path(td), BASE, harness_fn=harness_fn,
                             package_fn=lambda d, f, old, new: d.mkdir(), out=lines.append)
        return rc, lines

    def test_oserror_in_a_run_stops_the_campaign(self):
        seen = []

        def harness_fn(d):
            seen.append(d.name)
            if d.name == "m1":
                raise OSError(28, "No space left on device")
            return run(), BASE, ["b"]
        rc, lines = self.go(harness_fn)
        self.assertEqual(rc, 3)
        self.assertEqual(seen, ["m0", "m1"], "nothing after the INVALID mutant may run")
        self.assertTrue(lines[0].startswith("MUTANT m0: KILLED"), lines)
        self.assertTrue(lines[1].startswith("MUTANT m1: INVALID"), lines)
        self.assertTrue(lines[2].startswith("CAMPAIGN STOPPED at m1"), lines)
        self.assertFalse(any("SURVIVED" in l for l in lines))

    def test_the_2026_12_04_tail_is_invalid_not_survived(self):
        rc, lines = self.go(lambda d: (run(stderr=ENOSPC_TAIL), None, []))
        self.assertEqual(rc, 3)
        self.assertTrue(lines[0].startswith("MUTANT m0: INVALID"), lines)
        self.assertFalse(any("SURVIVED" in l for l in lines))

    def test_clean_campaign(self):
        rc, lines = self.go(lambda d: (run(), BASE, ["b"]))
        self.assertEqual((rc, lines[-1]), (0, "MUTANTS 3; not killed by their target: 0; anchor errors: 0"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
