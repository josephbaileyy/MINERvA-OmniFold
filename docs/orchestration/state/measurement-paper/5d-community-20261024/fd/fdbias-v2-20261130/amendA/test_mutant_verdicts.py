"""Tests for mutant_verdicts.py and unittest_json_shim.py (package v2.3, read v23-1 findings 11 and 12). The run_suite
cases run real child processes on synthetic test files in a temporary directory: a kill, an ERROR, a real deadline, a
signal after a printed tally, and an embedded child FAIL header. Run: python3 -I test_mutant_verdicts.py"""
import errno
import importlib.util
import os
import subprocess
import tempfile
import textwrap
import time
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("mutant_verdicts_under_test", HERE / "mutant_verdicts.py")
mv = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mv)

PLENTY = (100 * 1024 ** 3, 10 ** 7)
RES = {"testsRun": 3, "failures": ["K.test_a"], "errors": [], "skipped": [], "wasSuccessful": False}


def done(rc=1, stdout="", stderr=""):
    return subprocess.CompletedProcess([], rc, stdout, stderr)


class Infra(unittest.TestCase):
    def test_phrases_and_errno_set(self):
        for text in ("x No space left on device y", "Disk quota exceeded", f"OSError: [Errno {errno.EIO}] x",
                     f"pkg.CustomOSError: [Errno {errno.ENOSPC}] x", "OSError: [Errno -2] x",
                     f"BlockingIOError: [Errno {errno.EAGAIN}] x"):
            with self.subTest(text=text):
                self.assertTrue(mv.infra(text))
        for text in (f"FileNotFoundError: [Errno {errno.ENOENT}] No such file or directory: '/tmp/ENOSPC'",
                     f"a.b.PermissionError: [Errno {errno.EACCES}] Permission denied", "ENOSPC", "all fine"):
            with self.subTest(text=text):
                self.assertFalse(mv.infra(text))
        self.assertEqual(mv.INFRA_ERRNOS, frozenset(getattr(errno, n) for n in (
            "EIO", "ENOMEM", "ENFILE", "EMFILE", "EFBIG", "ENOSPC", "EROFS", "ENOBUFS", "EDQUOT", "EAGAIN")))


class Classify(unittest.TestCase):
    def test_kill_survive(self):
        self.assertEqual(mv.classify(done(), RES, 3, "K.test_a", PLENTY)[0], "KILLED")
        self.assertEqual(mv.classify(done(), RES, 3, "K.test_b", PLENTY)[0], "SURVIVED")

    def test_an_error_of_the_target_is_invalid(self):
        res = dict(RES, errors=["K.test_b"])
        self.assertEqual(mv.classify(done(), res, 3, "K.test_b", PLENTY)[0], "INVALID")

    def test_abnormal_runs_are_invalid(self):
        for why, args in (("no result", (done(), None, 3)), ("count", (done(), RES, 4)),
                          ("signal", (done(rc=-9), RES, 3)), ("odd rc", (done(rc=2), RES, 3)),
                          ("disk on stdout", (done(stdout="No space left on device"), RES, 3)),
                          ("infra errno", (done(stderr=f"OSError: [Errno {errno.EIO}] x"), RES, 3))):
            with self.subTest(why=why):
                self.assertEqual(mv.classify(*args, "K.test_a", PLENTY)[0], "INVALID")

    def test_floors(self):
        self.assertEqual(mv.classify(done(), RES, 3, "K.test_a", (mv.FLOOR - 1, 10 ** 7))[0], "INVALID")
        self.assertEqual(mv.classify(done(), RES, 3, "K.test_a", (10 ** 12, mv.INODE_FLOOR - 1))[0], "INVALID")
        self.assertEqual(mv.classify(done(), RES, 3, "K.test_a", (mv.FLOOR, mv.INODE_FLOOR))[0], "KILLED")
        self.assertEqual((mv.FLOOR, mv.INODE_FLOOR, mv.START_GATE, mv.POLL), (2 * 1024 ** 3, 100_000, 30 * 1024 ** 3, 0.5))

    def test_an_embedded_child_fail_header_is_never_credited(self):
        child = "re-raised child stderr:\nFAIL: test_b (__main__.K.test_b)\nRan 1 test\n\nFAILED (failures=1)\n"
        self.assertEqual(mv.classify(done(stderr=child), RES, 3, "K.test_b", PLENTY)[0], "SURVIVED")

    def test_baseline_ok(self):
        ok = dict(RES, failures=[], wasSuccessful=True)
        self.assertTrue(mv.baseline_ok(done(rc=0), ok, PLENTY))
        for why, args in (("disk on stdout", (done(rc=0, stdout="Disk quota exceeded"), ok)),
                          ("rc", (done(rc=1), ok)), ("failure", (done(rc=0), RES)), ("no result", (done(rc=0), None)),
                          ("error", (done(rc=0), dict(ok, errors=["K.x"])))):
            with self.subTest(why=why):
                self.assertFalse(mv.baseline_ok(*args, PLENTY))
        self.assertFalse(mv.baseline_ok(done(rc=0), ok, (mv.FLOOR - 1, 10 ** 7)))


class RunSuite(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.d = Path(self.td.name)

    def tearDown(self):
        self.td.cleanup()

    def write(self, body):
        p = self.d / "t_synthetic.py"
        p.write_text(textwrap.dedent(body))
        return p

    def test_kill_and_error_through_the_shim(self):
        t = self.write("""
            import unittest
            class K(unittest.TestCase):
                def test_a(self): self.assertEqual(1, 2)
                def test_b(self): pass
                def test_c(self): raise KeyError("x")
            """)
        r, res = mv.run_suite(t, self.d / "r1.json", dict(os.environ), 60)
        self.assertEqual((r.returncode, res["testsRun"], res["failures"], res["errors"]), (1, 3, ["K.test_a"], ["K.test_c"]))
        self.assertEqual(mv.classify(r, res, 3, "K.test_a", PLENTY)[0], "KILLED")
        self.assertEqual(mv.classify(r, res, 3, "K.test_c", PLENTY)[0], "INVALID")
        self.assertEqual(mv.classify(r, res, 3, "K.test_b", PLENTY)[0], "SURVIVED")

    def test_a_real_deadline_stops_a_hang(self):
        t = self.write("""
            import time, unittest
            class K(unittest.TestCase):
                def test_hang(self): time.sleep(60)
            """)
        start = time.monotonic()
        with self.assertRaises(subprocess.TimeoutExpired):
            mv.run_suite(t, self.d / "r2.json", dict(os.environ), 2)
        self.assertLess(time.monotonic() - start, 30)

    def test_a_signal_after_a_printed_tally_is_invalid(self):
        t = self.write("""
            import os, signal, sys, unittest
            class K(unittest.TestCase):
                def test_a(self):
                    sys.stderr.write("FAIL: test_a (__main__.K.test_a)\\nRan 3 tests\\n\\nFAILED (failures=1)\\n")
                    sys.stderr.flush()
                    os.kill(os.getpid(), signal.SIGKILL)
            """)
        r, res = mv.run_suite(t, self.d / "r3.json", dict(os.environ), 60)
        self.assertLess(r.returncode, 0)
        self.assertIsNone(res, "a killed child writes no result")
        self.assertEqual(mv.classify(r, res, 3, "K.test_a", PLENTY)[0], "INVALID")

    def test_an_existing_result_path_is_refused(self):
        t = self.write("""
            import unittest
            class K(unittest.TestCase):
                def test_b(self): pass
            """)
        (self.d / "r4.json").write_text("{}")
        with self.assertRaises(OSError):
            mv.run_suite(t, self.d / "r4.json", dict(os.environ), 60)

    def test_subtests_report_under_their_test(self):
        t = self.write("""
            import unittest
            class K(unittest.TestCase):
                def test_d(self):
                    for i in range(2):
                        with self.subTest(i=i):
                            self.assertEqual(i, 0)
            """)
        r, res = mv.run_suite(t, self.d / "r5.json", dict(os.environ), 60)
        self.assertEqual(res["failures"], ["K.test_d"])


class Monitor(unittest.TestCase):
    def test_watched_reports_the_least_bytes_and_inodes_seen(self):
        vals = iter([(50, 9), (40, 8), (3, 7), (30, 1), (60, 9)] + [(70, 9)] * 1000)
        saved = mv.free_now
        mv.free_now = lambda paths: next(vals)
        try:
            out, low = mv.watched(lambda: (time.sleep(0.12), "done")[1], paths=("x",), poll=0.02)
        finally:
            mv.free_now = saved
        self.assertEqual((out, low), ("done", (3, 1)))

    def test_free_now_and_start_gate(self):
        self.assertEqual(mv.free_now(("/no/such/path/for/this/test",)), (0, 0))
        self.assertEqual(mv.start_ok(("/no/such/path/for/this/test",)), (False, (0, 0)))


if __name__ == "__main__":
    unittest.main(verbosity=2)
