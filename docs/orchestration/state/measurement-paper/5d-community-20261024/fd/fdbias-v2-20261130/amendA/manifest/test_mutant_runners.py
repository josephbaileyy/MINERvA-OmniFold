"""Tests for the manifest directory's mutant runners (mutants_make_ratio_manifest.py, mutants_readset.py): an
infrastructure error is never a verdict (the director, 2026-12-04). A mutant whose run shows an OSError (ENOSPC included)
or did not run every baseline test is INVALID, and the campaign stops there. Nothing here runs a test suite.
Run: python3 -I test_mutant_runners.py"""
import importlib.util
import subprocess
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUNNERS = ("mutants_make_ratio_manifest.py", "mutants_readset.py")


def load(name):
    spec = importlib.util.spec_from_file_location(name.removesuffix(".py") + "_under_test", HERE / name)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)          # the runners only define things at import; main() runs the campaign
    return m


def done(stderr, rc=1, stdout=""):
    return subprocess.CompletedProcess([], rc, stdout, stderr)


ENOSPC = ("Traceback (most recent call last):\n  File \"x.py\", line 1, in <module>\n"
          "OSError: [Errno 28] No space left on device: '/tmp/x/y'\n")
FAILED_TARGET = "FAIL: test_a (__main__.K.test_a)\n----\nRan 3 tests in 0.1s\n\nFAILED (failures=1)\n"
SRC = "<0><1><2>"
MUTANTS = [(f"m{i}", "K.test_a", f"<{i}>", f"[{i}]") for i in range(3)]


class Classify(unittest.TestCase):
    def test_each_runner(self):
        for name in RUNNERS:
            m = load(name)
            with self.subTest(runner=name):
                self.assertEqual(m.classify(done(FAILED_TARGET), 3, "K.test_a")[0], "KILLED")
                self.assertEqual(m.classify(done(FAILED_TARGET), 3, "K.test_b")[0], "SURVIVED")
                self.assertEqual(m.classify(done(ENOSPC + FAILED_TARGET), 3, "K.test_a")[0], "INVALID",
                                 "an ENOSPC must not be credited, even beside a failure of the target")
                self.assertEqual(m.classify(done("FileNotFoundError: [Errno 2] No such file: 'z'\n" + FAILED_TARGET),
                                            3, "K.test_b")[0], "SURVIVED", "ENOENT is not an infrastructure errno (ruling (a))")
                self.assertEqual(m.classify(done("Ran 3 tests\n\nOK\n", rc=0, stdout="ENOSPC"), 3, "K.test_a")[0],
                                 "INVALID")
                self.assertEqual(m.classify(done("Ran 2 tests\n\nOK\n", rc=0), 3, "K.test_a")[0], "INVALID",
                                 "a run that skipped baseline tests is incomplete")
                self.assertEqual(m.classify(done(ENOSPC), 3, "K.test_a")[0], "INVALID", "no tally: the run died")
                self.assertEqual(m.classify(done("ERROR: test_a (__main__.K.test_a)\nKeyError: 'q'\nRan 3 tests\n"), 3,
                                            "K.test_a")[0], "SURVIVED", "a non-OSError ERROR is a weak test, not INVALID")


class Campaign(unittest.TestCase):
    def test_oserror_while_running_stops_the_campaign(self):
        for name in RUNNERS:
            m = load(name)
            seen, lines = [], []

            def runner(path):
                seen.append(path.read_text())
                if "[1]" in seen[-1]:
                    raise OSError(28, "No space left on device")
                return done(FAILED_TARGET)
            with self.subTest(runner=name), tempfile.TemporaryDirectory() as td:
                rc = m.campaign(MUTANTS, SRC, Path(td), 3, runner=runner, out=lines.append)
                self.assertEqual(rc, 3)
                self.assertEqual(len(seen), 2, "nothing after the INVALID mutant may run")
                self.assertTrue(lines[0].startswith("MUTANT m0: KILLED"), lines)
                self.assertTrue(lines[1].startswith("MUTANT m1: INVALID"), lines)
                self.assertTrue(any(l.startswith("CAMPAIGN STOPPED at m1") for l in lines), lines)
                self.assertFalse(any("SURVIVED" in l for l in lines), lines)

    def test_enospc_in_a_run_is_invalid_not_survived(self):
        for name in RUNNERS:
            m = load(name)
            lines = []
            with self.subTest(runner=name), tempfile.TemporaryDirectory() as td:
                rc = m.campaign(MUTANTS, SRC, Path(td), 3, runner=lambda p: done(ENOSPC), out=lines.append)
                self.assertEqual(rc, 3)
                self.assertTrue(lines[0].startswith("MUTANT m0: INVALID"), lines)
                self.assertFalse(any("SURVIVED" in l for l in lines), lines)

    def test_clean_campaign_counts(self):
        for name in RUNNERS:
            m = load(name)
            lines = []
            with self.subTest(runner=name), tempfile.TemporaryDirectory() as td:
                rc = m.campaign(MUTANTS, SRC, Path(td), 3, runner=lambda p: done(FAILED_TARGET), out=lines.append)
                self.assertEqual(rc, 0)
                self.assertEqual(lines[-1], "MUTANTS 3; not killed by their target: 0; anchor errors: 0")


class RoundTwo(unittest.TestCase):
    """Round 2 (read crd-v11; the director's rulings of 2026-12-04): the quota substring, the free-space floor, the
    runner's own timeout, the start-gate values, and a child's embedded tally."""

    def test_quota_substring_is_invalid(self):
        for name in RUNNERS:
            m = load(name)
            with self.subTest(runner=name):
                self.assertEqual(m.classify(done("x Disk quota exceeded\n" + FAILED_TARGET), 3, "K.test_a")[0], "INVALID")

    def test_last_tally_is_this_runs_own(self):
        child = "re-raised child stderr:\nRan 1 test in 0.1s\n\nOK\n"
        for name in RUNNERS:
            m = load(name)
            with self.subTest(runner=name):
                self.assertEqual(m.classify(done(child + FAILED_TARGET), 3, "K.test_a")[0], "KILLED")
                self.assertEqual(m.classify(done(FAILED_TARGET + child), 3, "K.test_a")[0], "INVALID")

    def test_floor(self):
        for name in RUNNERS:
            m = load(name)
            with self.subTest(runner=name):
                self.assertEqual(m.classify(done(FAILED_TARGET), 3, "K.test_a", m.FLOOR - 1)[0], "INVALID")
                self.assertEqual(m.classify(done(FAILED_TARGET), 3, "K.test_a", m.FLOOR)[0], "KILLED")
                self.assertEqual((m.FLOOR, m.START_GATE, m.POLL), (2 * 1024 ** 3, 30 * 1024 ** 3, 0.5))

    def test_low_free_space_and_timeout_stop_the_campaign(self):
        for name in RUNNERS:
            m = load(name)
            c = Campaign()
            for label, kw in (("floor", {"runner": lambda d: done(FAILED_TARGET), "watch": lambda fn, *a: (fn(*a), m.FLOOR - 1)}),
                              ("timeout", {"runner": self.raiser})):
                lines = []
                with self.subTest(runner=name, case=label), tempfile.TemporaryDirectory() as td:
                    rc = m.campaign(MUTANTS, SRC, Path(td), 3, out=lines.append, **kw)
                    self.assertEqual(rc, 3, lines)
                    self.assertTrue(lines[0].startswith("MUTANT m0: INVALID"), lines)

    @staticmethod
    def raiser(*a):
        raise subprocess.TimeoutExpired(["tests"], 1)

    def test_watched_reports_the_least_free_space_seen(self):
        import time
        for name in RUNNERS:
            m = load(name)
            vals = iter([50, 40, 3, 30, 60] + [70] * 1000)
            m.free_now = lambda paths=None: next(vals)
            out, low = m.watched(lambda: (time.sleep(0.12), "done")[1], poll=0.02)
            with self.subTest(runner=name):
                self.assertEqual((out, low), ("done", 3))


class ErrnoSet(unittest.TestCase):
    """The director's ruling (a): only infrastructure errnos (by symbolic name) or a negative one are INVALID; any other
    errno line counts nowhere (ENOENT is the a0l pre-check's case)."""

    def test_errno_set(self):
        import errno
        for name in RUNNERS:
            m = load(name)
            with self.subTest(runner=name):
                for line in (f"pkg.CustomOSError: [Errno {errno.EIO}] Input/output error\n",
                             f"OSError: [Errno {errno.ENOSPC}] x\n", "OSError: [Errno -2] odd\n",
                             f"BlockingIOError: [Errno {errno.EAGAIN}] y\n"):
                    self.assertEqual(m.classify(done(line + FAILED_TARGET), 3, "K.test_a")[0], "INVALID", line)
                for line in (f"FileNotFoundError: [Errno {errno.ENOENT}] No such file or directory: '/x/mutant-probe'\n",
                             f"a.b.PermissionError: [Errno {errno.EACCES}] Permission denied: 'x'\n"):
                    self.assertEqual(m.classify(done(line + FAILED_TARGET), 3, "K.test_a")[0], "KILLED", line)
                    self.assertEqual(m.classify(done(line + FAILED_TARGET), 3, "K.test_b")[0], "SURVIVED", line)
                self.assertEqual(m.INFRA_ERRNOS, frozenset(getattr(errno, n) for n in (
                    "EIO", "ENOMEM", "ENFILE", "EMFILE", "EFBIG", "ENOSPC", "EROFS", "ENOBUFS", "EDQUOT", "EAGAIN")))


if __name__ == "__main__":
    unittest.main(verbosity=2)
