"""Tests for mutants_a0l.py's verdicts (v2.3): an infrastructure error is never a verdict (the director, 2026-12-04). A
mutant whose run shows an OSError (ENOSPC included) or did not run every test of its pass's baseline is INVALID, and the
campaign stops there. Nothing here runs test_a0l. Run: python3 -I test_mutant_runner.py"""
import importlib.util
import subprocess
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("mutants_a0l_under_test", HERE / "mutants_a0l.py")
ma = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ma)               # defines only; main() runs the campaign

ENOSPC = "Traceback (most recent call last):\nOSError: [Errno 28] No space left on device: '/tmp/x'\n"
FAILED_TARGET = "FAIL: test_a (__main__.K.test_a)\n----\nRan 3 tests in 0.1s\n\nFAILED (failures=1)\n"
SRC = "<0><1><2>"
MUTANTS = [(f"m{i}", "K.test_a", f"<{i}>", f"[{i}]") for i in range(3)]
N = {"": 3, " [Survey skipped]": 2}


def done(stderr, rc=1, stdout=""):
    return subprocess.CompletedProcess([], rc, stdout, stderr)


class Classify(unittest.TestCase):
    def test_verdicts(self):
        self.assertEqual(ma.classify(done(FAILED_TARGET), 3, "K.test_a")[0], "KILLED")
        self.assertEqual(ma.classify(done(FAILED_TARGET), 3, "K.test_b")[0], "SURVIVED")
        self.assertEqual(ma.classify(done(ENOSPC + FAILED_TARGET), 3, "K.test_a")[0], "INVALID")
        self.assertEqual(ma.classify(done("IsADirectoryError: [Errno 21] Is a directory: 'd'\n" + FAILED_TARGET), 3,
                                     "K.test_a")[0], "KILLED", "EISDIR is not an infrastructure errno (ruling (a))")
        self.assertEqual(ma.classify(done(FAILED_TARGET), 2, "K.test_a")[0], "INVALID", "the pass's count must match")
        self.assertEqual(ma.classify(done("PermissionError: direct read of x\nRan 3 tests\n"), 3, "K.test_a")[0],
                         "SURVIVED", "the test guard's PermissionError has no errno: a weak test, not INVALID")


class Campaign(unittest.TestCase):
    def test_oserror_stops_the_campaign(self):
        seen, lines = [], []

        def runner(m, extra):
            seen.append(m.read_text())
            if "[1]" in seen[-1]:
                raise OSError(28, "No space left on device")
            return done(FAILED_TARGET)
        with tempfile.TemporaryDirectory() as td:
            rc = ma.campaign(MUTANTS, SRC, Path(td), N, runner=runner, out=lines.append)
        self.assertEqual(rc, 3)
        self.assertEqual(len(seen), 2, "nothing after the INVALID mutant may run")
        self.assertTrue(lines[1].startswith("MUTANT m1: INVALID"), lines)
        self.assertTrue(lines[2].startswith("CAMPAIGN STOPPED at m1"), lines)
        self.assertFalse(any("SURVIVED" in l for l in lines))

    def test_second_pass_uses_its_own_baseline_count(self):
        saved = ma.NO_SURVEY_PASS
        ma.NO_SURVEY_PASS = {"m0"}
        calls, lines = [], []

        def runner(m, extra):
            calls.append(dict(extra))
            return done(FAILED_TARGET.replace("Ran 3", "Ran 2") if extra else FAILED_TARGET)
        try:
            with tempfile.TemporaryDirectory() as td:
                rc = ma.campaign(MUTANTS, SRC, Path(td), N, runner=runner, out=lines.append)
        finally:
            ma.NO_SURVEY_PASS = saved
        self.assertEqual(rc, 0, lines)
        self.assertEqual(calls[:2], [{}, {"A0L_NO_SURVEY": "1"}])
        self.assertTrue(lines[1].startswith("MUTANT m0 [Survey skipped]: KILLED"), lines)

    def test_enospc_is_invalid_not_survived(self):
        lines = []
        with tempfile.TemporaryDirectory() as td:
            rc = ma.campaign(MUTANTS, SRC, Path(td), N, runner=lambda m, e: done(ENOSPC), out=lines.append)
        self.assertEqual(rc, 3)
        self.assertTrue(lines[0].startswith("MUTANT m0: INVALID"), lines)
        self.assertFalse(any("SURVIVED" in l for l in lines))


class RoundTwo(unittest.TestCase):
    """Round 2: the errno set (ruling (a)), the last tally (ruling (b)), the quota substring, the floor and the timeout."""

    def test_errno_set(self):
        import errno
        for line in (f"pkg.CustomOSError: [Errno {errno.EIO}] x\n", f"OSError: [Errno {errno.ENOSPC}] x\n", "OSError: [Errno -2] x\n"):
            self.assertEqual(ma.classify(done(line + FAILED_TARGET), 3, "K.test_a")[0], "INVALID", line)
        line = f"FileNotFoundError: [Errno {errno.ENOENT}] No such file or directory: '/Users/x/ibucov-data/mutant-probe'\n"
        self.assertEqual(ma.classify(done(line * 3 + FAILED_TARGET), 3, "K.test_a")[0], "KILLED", "the pre-check's case")
        self.assertEqual(ma.classify(done(line + FAILED_TARGET), 3, "K.test_b")[0], "SURVIVED")

    def test_last_tally_and_substrings(self):
        child = "child:\nRan 1 test in 0.1s\n\nOK\n"
        self.assertEqual(ma.classify(done(child + FAILED_TARGET), 3, "K.test_a")[0], "KILLED")
        self.assertEqual(ma.classify(done("x Disk quota exceeded\n" + FAILED_TARGET), 3, "K.test_a")[0], "INVALID")

    def test_floor_and_timeout(self):
        self.assertEqual(ma.classify(done(FAILED_TARGET), 3, "K.test_a", ma.FLOOR - 1)[0], "INVALID")
        self.assertEqual((ma.FLOOR, ma.START_GATE, ma.POLL), (2 * 1024 ** 3, 30 * 1024 ** 3, 0.5))
        for kw in ({"runner": lambda m, e: done(FAILED_TARGET), "watch": lambda fn, *a: (fn(*a), ma.FLOOR - 1)},
                   {"runner": self.raiser}):
            lines = []
            with tempfile.TemporaryDirectory() as td:
                rc = ma.campaign(MUTANTS, SRC, Path(td), N, out=lines.append, **kw)
            self.assertEqual(rc, 3, lines)
            self.assertTrue(lines[0].startswith("MUTANT m0: INVALID"), lines)

    @staticmethod
    def raiser(*a):
        raise subprocess.TimeoutExpired(["tests"], 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
