"""Tests for the adapter package's mutant runners (mutants_adapter_iii.py, mutants_adapters.py): an infrastructure error is
never a verdict (the director, 2026-12-04). A mutant whose run shows an OSError (ENOSPC included) or did not run every
baseline test is INVALID, and the campaign stops there. Nothing here runs a harness. Run: python3 -I test_mutant_runners.py"""
import importlib.util
import subprocess
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUNNERS = ("mutants_adapter_iii.py", "mutants_adapters.py")


def load(name):
    spec = importlib.util.spec_from_file_location(name.removesuffix(".py") + "_under_test", HERE / name)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)          # the runners only define things at import; main() runs the campaign
    return m


def done(stderr, rc=1, stdout=""):
    return subprocess.CompletedProcess([], rc, stdout, stderr)


ENOSPC = ("Traceback (most recent call last):\n  File \"x.py\", line 1, in <module>\n"
          "OSError: [Errno 28] No space left on device: '/tmp/x/cases/y'\n")
FAILED_TARGET = "FAIL: test_a (__main__.K.test_a)\n----\nRan 3 tests in 0.1s\n\nFAILED (failures=1)\n"


class Classify(unittest.TestCase):
    def test_each_runner(self):
        for name in RUNNERS:
            m = load(name)
            with self.subTest(runner=name):
                self.assertEqual(m.classify(done(FAILED_TARGET), 3, "K.test_a")[0], "KILLED")
                self.assertEqual(m.classify(done(FAILED_TARGET), 3, "K.test_b")[0], "SURVIVED")
                self.assertEqual(m.classify(done(ENOSPC + FAILED_TARGET), 3, "K.test_a")[0], "INVALID",
                                 "an ENOSPC must not be credited, even beside a failure of the target")
                self.assertEqual(m.classify(done("PermissionError: [Errno 13] Permission denied: 'z'\n" + FAILED_TARGET),
                                            3, "K.test_b")[0], "INVALID")
                self.assertEqual(m.classify(done("Ran 3 tests\n\nOK\n", rc=0, stdout="No space left on device"), 3,
                                            "K.test_a")[0], "INVALID")
                self.assertEqual(m.classify(done("Ran 2 tests\n\nOK\n", rc=0), 3, "K.test_a")[0], "INVALID",
                                 "a run that skipped baseline tests is incomplete")
                self.assertEqual(m.classify(done(ENOSPC), 3, "K.test_a")[0], "INVALID", "no tally: the run died")
                self.assertEqual(m.classify(done("ERROR: test_a (__main__.K.test_a)\nKeyError: 'q'\nRan 3 tests\n"), 3,
                                            "K.test_a")[0], "SURVIVED", "a non-OSError ERROR is a weak test, not INVALID")


class Campaign(unittest.TestCase):
    def mutants(self, m):
        f = m.FILES[0]
        return [(f"m{i}", f, "K.test_a", f"<{i}>", f"[{i}]") for i in range(3)]

    def src(self, m):
        return {g: "".join(f"<{i}>" for i in range(3)) for g in m.FILES}

    def test_oserror_while_running_stops_the_campaign(self):
        for name in RUNNERS:
            m = load(name)
            seen, lines = [], []

            def runner(d):
                seen.append(d.name)
                if d.name == "m1":
                    raise OSError(28, "No space left on device")
                return done(FAILED_TARGET)
            with self.subTest(runner=name), tempfile.TemporaryDirectory() as td:
                rc = m.campaign(self.mutants(m), self.src(m), Path(td), 3, runner=runner, out=lines.append)
                self.assertEqual(rc, 3)
                self.assertEqual(seen, ["m0", "m1"], "nothing after the INVALID mutant may run")
                self.assertTrue(lines[0].startswith("MUTANT m0: KILLED"))
                self.assertTrue(lines[1].startswith("MUTANT m1: INVALID"), lines)
                self.assertTrue(any(l.startswith("CAMPAIGN STOPPED at m1") for l in lines), lines)
                self.assertFalse(any("SURVIVED" in l for l in lines), lines)

    def test_enospc_in_a_run_is_invalid_not_survived(self):
        for name in RUNNERS:
            m = load(name)
            lines = []
            with self.subTest(runner=name), tempfile.TemporaryDirectory() as td:
                rc = m.campaign(self.mutants(m), self.src(m), Path(td), 3, runner=lambda d: done(ENOSPC),
                                out=lines.append)
                self.assertEqual(rc, 3)
                self.assertTrue(lines[0].startswith("MUTANT m0: INVALID"), lines)
                self.assertFalse(any("SURVIVED" in l for l in lines), lines)

    def test_clean_campaign_counts(self):
        for name in RUNNERS:
            m = load(name)
            lines = []
            with self.subTest(runner=name), tempfile.TemporaryDirectory() as td:
                rc = m.campaign(self.mutants(m), self.src(m), Path(td), 3, runner=lambda d: done(FAILED_TARGET),
                                out=lines.append)
                self.assertEqual(rc, 0)
                self.assertEqual(lines[-1], "MUTANTS 3; not killed by their target: 0; anchor errors: 0")


if __name__ == "__main__":
    unittest.main(verbosity=2)
