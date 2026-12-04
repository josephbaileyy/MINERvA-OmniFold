"""Tests for mutants-crd.py's verdicts (v1.1, round 2 of read crd-v11): an infrastructure error is never a verdict (the
director, 2026-12-04). A mutant whose harness run shows a full disk or exceeded quota, an errno-bearing exception line
(qualified names and negative errnos included), an unreconciled tally, the runner's own timeout, free space below the
floor at any sample, or an OSError while preparing or running it is INVALID, and the campaign stops there. Leftover
harness directories are counted and fail the campaign. Nothing here runs the harness.
Run: python3 -I test_mutants_crd_runner.py"""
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
CLEAN = "CLEANUP: removed\n"
ENOSPC_TAIL = ("Traceback (most recent call last):\n  File \"harness-crd.py\", line 1, in <module>\n"
               "OSError: [Errno 28] No space left on device: '/tmp/crd-harness.x/cases/v1-layout-only/outs'\n")
PLENTY = 100 * 1024 ** 3


def run(rc=1, stdout=CLEAN, stderr=""):
    return subprocess.CompletedProcess([], rc, stdout, stderr)


class Classify(unittest.TestCase):
    def test_kill_and_survive(self):
        self.assertEqual(mc.classify(run(), BASE, ["b"], BASE, "b"), "KILLED")
        self.assertEqual(mc.classify(run(), BASE, ["a"], BASE, "b"), "SURVIVED")
        self.assertEqual(mc.classify(run(rc=0), BASE, [], BASE, "b"), "SURVIVED")
        self.assertEqual(mc.classify(run(), ["a", "b"], ["b"], BASE, "b"), "SURVIVED", "a reconciled, different inventory")

    def test_disk_full_and_quota_are_invalid_even_beside_a_kill(self):
        for out, err in (("CASE b: FAIL No space left on device\n", ""), ("", "copy failed: No space left on device (mid-line)"),
                         ("x Disk quota exceeded y\n", ""), ("", "write failed: Disk quota exceeded")):
            with self.subTest(stdout=out, stderr=err):
                self.assertEqual(mc.classify(run(stdout=out, stderr=err), BASE, ["b"], BASE, "b"), "INVALID")

    def test_errno_set(self):
        """The director's ruling (a): only infrastructure errnos (by symbolic name) or a negative one are INVALID."""
        import errno
        for line in (ENOSPC_TAIL, f"fixture.CustomOSError: [Errno {errno.EIO}] Input/output error\n",
                     f"OSError: [Errno {errno.ENOSPC}] x\n", "OSError: [Errno -2] odd negative errno\n",
                     f"BlockingIOError: [Errno {errno.EAGAIN}] Resource temporarily unavailable\n"):
            with self.subTest(invalid=line[-50:]):
                self.assertEqual(mc.classify(run(stderr=line), BASE, ["b"], BASE, "b"), "INVALID")
        for line in (f"FileNotFoundError: [Errno {errno.ENOENT}] No such file or directory: '/x/mutant-probe'\n",
                     f"pkg.mod.PermissionError: [Errno {errno.EACCES}] Permission denied: 'x'\n"):
            with self.subTest(not_invalid=line[-50:]):
                self.assertEqual(mc.classify(run(stderr=line), BASE, ["b"], BASE, "b"), "KILLED")
                self.assertEqual(mc.classify(run(stderr=line), BASE, ["a"], BASE, "b"), "SURVIVED",
                                 "a non-infrastructure errno line is no evidence of a kill")
        self.assertEqual(mc.INFRA_ERRNOS, frozenset(getattr(errno, n) for n in (
            "EIO", "ENOMEM", "ENFILE", "EMFILE", "EFBIG", "ENOSPC", "EROFS", "ENOBUFS", "EDQUOT", "EAGAIN")))

    def test_unreconciled_tally_is_invalid(self):
        self.assertEqual(mc.classify(run(), None, ["b"], BASE, "b"), "INVALID")

    def test_below_the_floor_is_invalid(self):
        self.assertEqual(mc.classify(run(), BASE, ["b"], BASE, "b", low=mc.FLOOR - 1), "INVALID")
        self.assertEqual(mc.classify(run(), BASE, ["b"], BASE, "b", low=mc.FLOOR), "KILLED")


class Parse(unittest.TestCase):
    """The real tally parser on harness-format text."""
    OK = "CASE a: PASS\nCASE b: FAIL x\nCASE c: PASS\nINVENTORY a b c\nCASES 3 PASS 2 FAIL 1\nCLEANUP: removed\n"

    def test_reconciled(self):
        _, names, failed = mc.parse(run(stdout=self.OK))
        self.assertEqual((names, failed), (BASE, ["b"]))

    def test_unreconciled(self):
        for bad in (self.OK.replace("CASES 3 PASS 2 FAIL 1", "CASES 3 PASS 3 FAIL 0"),
                    self.OK.replace("CASE c: PASS\n", ""), self.OK.replace("INVENTORY a b c\n", "")):
            with self.subTest(bad=bad[:40]):
                self.assertIsNone(mc.parse(run(stdout=bad))[1])


class Campaign(unittest.TestCase):
    def mutants(self):
        f = mc.FILES[0]
        anchor = next(line for line in mc.src[f].splitlines(keepends=True) if mc.src[f].count(line) == 1)
        return [(f"m{i}", f, "b", anchor, anchor) for i in range(3)]

    def go(self, harness_fn, package_fn=None, watch=None):
        lines = []
        with tempfile.TemporaryDirectory() as td:
            rc = mc.campaign(self.mutants(), Path(td), BASE, harness_fn=harness_fn,
                             package_fn=package_fn or (lambda d, f, old, new: d.mkdir()), out=lines.append,
                             watch=watch or (lambda fn, *a: (fn(*a), PLENTY)))
        return rc, lines

    def assert_stopped_at(self, rc, lines, name):
        self.assertEqual(rc, 3, lines)
        self.assertTrue(any(l.startswith(f"MUTANT {name}: INVALID") for l in lines), lines)
        self.assertTrue(any(l.startswith(f"CAMPAIGN STOPPED at {name}") for l in lines), lines)
        self.assertFalse(any("SURVIVED" in l for l in lines))

    def test_oserror_in_a_run_stops_the_campaign(self):
        seen = []

        def harness_fn(d):
            seen.append(d.name)
            if d.name == "m1":
                raise OSError(28, "No space left on device")
            return run(), BASE, ["b"]
        rc, lines = self.go(harness_fn)
        self.assert_stopped_at(rc, lines, "m1")
        self.assertEqual(seen, ["m0", "m1"], "nothing after the INVALID mutant may run")
        self.assertTrue(lines[0].startswith("MUTANT m0: KILLED"), lines)

    def test_oserror_while_preparing_stops_the_campaign(self):
        def package_fn(d, f, old, new):
            if d.name == "m0":
                raise OSError(28, "No space left on device")
            d.mkdir()
        rc, lines = self.go(lambda d: (run(), BASE, ["b"]), package_fn=package_fn)
        self.assert_stopped_at(rc, lines, "m0")

    def test_runner_timeout_stops_the_campaign(self):
        def harness_fn(d):
            raise subprocess.TimeoutExpired(["harness"], 3600)
        rc, lines = self.go(harness_fn)
        self.assert_stopped_at(rc, lines, "m0")

    def test_low_free_space_during_a_run_stops_the_campaign(self):
        rc, lines = self.go(lambda d: (run(), BASE, ["b"]), watch=lambda fn, *a: (fn(*a), mc.FLOOR - 1))
        self.assert_stopped_at(rc, lines, "m0")

    def test_the_2026_12_04_tail_is_invalid_not_survived(self):
        rc, lines = self.go(lambda d: (run(stderr=ENOSPC_TAIL), None, []))
        self.assert_stopped_at(rc, lines, "m0")

    def test_leftover_directories_fail_the_campaign(self):
        rc, lines = self.go(lambda d: (run(stdout="CLEANUP: LEFTOVER /tmp/crd-harness.x\n"), BASE, ["b"]))
        self.assertEqual(rc, 1)
        self.assertEqual(lines[-1], "HARNESS CLEANUP: 3 of 3 mutant runs left a temporary directory")

    def go_named(self, name, harness_fn):
        f = mc.FILES[0]
        anchor = next(line for line in mc.src[f].splitlines(keepends=True) if mc.src[f].count(line) == 1)
        lines = []
        with tempfile.TemporaryDirectory() as td:
            rc = mc.campaign([(name, f, "b", anchor, anchor)], Path(td), BASE, harness_fn=harness_fn,
                             package_fn=lambda d, f, old, new: d.mkdir(), out=lines.append,
                             watch=lambda fn, *a: (fn(*a), PLENTY))
        return rc, lines

    def test_expected_leftover_is_removed_and_not_counted(self):
        import os
        left = Path(tempfile.mkdtemp(prefix="crd-harness.", dir="/tmp"))     # a real leftover, locked and moved
        (left / "a" / "b").mkdir(parents=True)
        (left / "a" / "b").chmod(0)
        os.rename(left / "a", left / "moved")
        try:
            rc, lines = self.go_named(mc.EXPECTED_LEFTOVER,
                                      lambda d: (run(stdout=f"CLEANUP: LEFTOVER {left}\n"), BASE, ["b"]))
            self.assertEqual(rc, 0, lines)
            self.assertEqual(lines[-1], "HARNESS CLEANUP: 0 of 1 mutant runs left a temporary directory")
            self.assertFalse(os.path.lexists(left), "the runner must remove the expected leftover")
        finally:
            if os.path.lexists(left):
                for dp, dn, fn in os.walk(left):
                    for n in dn:
                        os.chmod(os.path.join(dp, n), 0o700)
                import shutil
                shutil.rmtree(left, ignore_errors=True)

    def test_expected_leftover_outside_the_harness_tmp_is_invalid(self):
        for path in ("/etc/x", "/tmp/crd-harness.a/b", "/tmp/other.x"):
            with self.subTest(path=path):
                rc, lines = self.go_named(mc.EXPECTED_LEFTOVER,
                                          lambda d: (run(stdout=f"CLEANUP: LEFTOVER {path}\n"), BASE, ["b"]))
                self.assert_stopped_at(rc, lines, mc.EXPECTED_LEFTOVER)

    def test_any_other_mutants_leftover_still_counts(self):
        rc, lines = self.go_named("tree-literal", lambda d: (run(stdout="CLEANUP: LEFTOVER /tmp/crd-harness.zz\n"),
                                                            BASE, ["b"]))
        self.assertEqual(rc, 1)
        self.assertEqual(lines[-1], "HARNESS CLEANUP: 1 of 1 mutant runs left a temporary directory")
        self.assertEqual(mc.EXPECTED_LEFTOVER, "restore-modes-gone", "exactly one named exemption")

    def test_clean_campaign(self):
        rc, lines = self.go(lambda d: (run(), BASE, ["b"]))
        self.assertEqual(rc, 0, lines)
        self.assertEqual(lines[-2:], ["MUTANTS 3; not killed by their target: 0; anchor errors: 0",
                                      "HARNESS CLEANUP: 0 of 3 mutant runs left a temporary directory"])


class Monitor(unittest.TestCase):
    def test_watched_reports_the_least_free_space_seen(self):
        vals = iter([50, 40, 3, 30, 60] + [70] * 1000)
        saved = mc.free_now
        mc.free_now = lambda paths=mc.WATCH: next(vals)
        try:
            import time
            out, low = mc.watched(lambda: (time.sleep(0.12), "done")[1], poll=0.02)
        finally:
            mc.free_now = saved
        self.assertEqual(out, "done")
        self.assertEqual(low, 3)

    def test_free_now_is_zero_when_unmeasurable(self):
        self.assertEqual(mc.free_now(("/no/such/path/for/this/test",)), 0)

    def test_start_gate_and_floor_values(self):
        self.assertEqual((mc.FLOOR, mc.START_GATE, mc.POLL), (2 * 1024 ** 3, 30 * 1024 ** 3, 0.5))


if __name__ == "__main__":
    unittest.main(verbosity=2)
