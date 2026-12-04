"""Tests for mutants_a0l.py on the round-2 v2.3 verdict rules (../mutant_verdicts.py, the shim's JSON result),
including each pass's own baseline count. Nothing here runs test_a0l. Run: python3 -I test_mutant_runner.py"""
import importlib.util
import subprocess
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
PLENTY = (100 * 1024 ** 3, 10 ** 7)
RES = {"testsRun": 3, "failures": ["K.test_a"], "errors": [], "skipped": [], "wasSuccessful": False}


def load(name):
    spec = importlib.util.spec_from_file_location(name.removesuffix(".py").replace("-", "_") + "_under_test", HERE / name)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)          # the runners only define things at import; main() runs the campaign
    return m


def done(rc=1, stdout="", stderr=""):
    return subprocess.CompletedProcess([], rc, stdout, stderr)


def watch(low=PLENTY):
    return lambda fn, *a, paths=(): (fn(*a), low)
RUNNERS = ("mutants_a0l.py",)


def MUTANTS_FOR(m):
    return [(f"m{i}", "K.test_a", f"<{i}>", f"[{i}]") for i in range(3)]


def SRC_FOR(m):
    return "<0><1><2>"


def N_FOR():
    return {"": 3, " [Survey skipped]": 2}


def RUN(fn):
    return lambda module, extra: fn()


def RUN_RAISES(e):
    def r(module, extra):
        raise e
    return r


class Campaign(unittest.TestCase):
    """Each runner's campaign takes its verdict from mutant_verdicts on the shim's result (read v23-1, findings 11-12)."""

    def check(self, name, runner, expect_rc, expect_first, low=PLENTY, prep_fails=False):
        m = load(name)
        lines = []
        with tempfile.TemporaryDirectory() as td:
            rc = m.campaign(MUTANTS_FOR(m), SRC_FOR(m), Path(td), N_FOR(), runner=runner, out=lines.append, watch=watch(low))
        self.assertEqual(rc, expect_rc, lines)
        self.assertTrue(lines[0].startswith(expect_first), lines)
        if expect_rc == 3:
            self.assertTrue(any(l.startswith("CAMPAIGN STOPPED at m0") for l in lines), lines)
            self.assertFalse(any("KILLED" in l or "SURVIVED" in l for l in lines), lines)
        return m, lines

    def test_each_runner(self):
        for name in RUNNERS:
            with self.subTest(runner=name):
                self.check(name, RUN(lambda: (done(), RES)), 0, "MUTANT m0: KILLED")
                self.check(name, RUN(lambda: (done(), dict(RES, failures=[]))), 1, "MUTANT m0: SURVIVED")
                self.check(name, RUN(lambda: (done(), dict(RES, errors=["K.test_a"], failures=[]))), 3,
                           "MUTANT m0: INVALID")                                     # an ERROR of the target
                self.check(name, RUN(lambda: (done(), None)), 3, "MUTANT m0: INVALID")      # no shim result
                self.check(name, RUN(lambda: (done(rc=-9), RES)), 3, "MUTANT m0: INVALID")  # a signal
                self.check(name, RUN(lambda: (done(stdout="No space left on device"), RES)), 3, "MUTANT m0: INVALID")
                self.check(name, RUN(lambda: (done(), RES)), 3, "MUTANT m0: INVALID", low=(1, 10 ** 7))
                self.check(name, RUN_RAISES(subprocess.TimeoutExpired(["t"], 600)), 3, "MUTANT m0: INVALID")
                self.check(name, RUN_RAISES(OSError(28, "No space left on device")), 3, "MUTANT m0: INVALID")

    def test_timeouts_and_tests_are_named(self):
        for name in RUNNERS:
            m = load(name)
            with self.subTest(runner=name):
                self.assertEqual(m.TIMEOUT, 600)
                self.assertTrue((HERE / m.TEST).is_file(), m.TEST)
                self.assertEqual(Path(m.mv.__file__).resolve(), (HERE.parent / "mutant_verdicts.py").resolve())


class Passes(unittest.TestCase):
    def test_second_pass_uses_its_own_count(self):
        m = load("mutants_a0l.py")
        saved = m.NO_SURVEY_PASS
        m.NO_SURVEY_PASS = {"m0"}
        calls, lines = [], []

        def runner(module, extra):
            calls.append(dict(extra))
            return done(), dict(RES, testsRun=2 if extra else 3)
        try:
            with tempfile.TemporaryDirectory() as td:
                rc = m.campaign(MUTANTS_FOR(m), SRC_FOR(m), Path(td), N_FOR(), runner=runner, out=lines.append, watch=watch())
        finally:
            m.NO_SURVEY_PASS = saved
        self.assertEqual(rc, 0, lines)
        self.assertEqual(calls[:2], [{}, {"A0L_NO_SURVEY": "1"}])
        self.assertTrue(lines[1].startswith("MUTANT m0 [Survey skipped]: KILLED"), lines)


if __name__ == "__main__":
    unittest.main(verbosity=2)
