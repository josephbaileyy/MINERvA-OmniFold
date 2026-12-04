"""Tests for mutants-crd.py's verdicts (v1.1, rounds 2 and 3 of read crd-v11): an infrastructure error is never a verdict
(the director, 2026-12-04). A mutant whose harness run shows a full disk or exceeded quota, an infrastructure or
negative errno line, an unreconciled tally, a signal, the runner's own timeout, free bytes or inodes below the floors,
a cleanup record that is not exactly one terminal CLEANUP line, an unexpected leftover in the runner's own directory,
or an OSError while preparing or running it is INVALID, and the campaign stops there. Nothing here runs the harness.
Run: python3 -I test_mutants_crd_runner.py"""
import errno
import importlib.util
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("mutants_crd_under_test", HERE / "mutants-crd.py")
mc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mc)               # defines only; main() runs the campaign

BASE = ["a", "b", "c"]
CLEAN = "CASES 3 PASS 2 FAIL 1\nCLEANUP: removed\n"
ENOSPC_TAIL = ("Traceback (most recent call last):\n  File \"harness-crd.py\", line 1, in <module>\n"
               "OSError: [Errno 28] No space left on device: '/tmp/crd-harness.x/cases/v1-layout-only/outs'\n")
PLENTY = (100 * 1024 ** 3, 10 ** 7)


def run(rc=1, stdout=CLEAN, stderr=""):
    return subprocess.CompletedProcess([], rc, stdout, stderr)


class Classify(unittest.TestCase):
    def test_kill_and_survive(self):
        self.assertEqual(mc.classify(run(), BASE, ["b"], BASE, "b"), "KILLED")
        self.assertEqual(mc.classify(run(), BASE, ["a"], BASE, "b"), "SURVIVED")
        self.assertEqual(mc.classify(run(rc=0), BASE, [], BASE, "b"), "SURVIVED")
        self.assertEqual(mc.classify(run(), ["a", "b"], ["b"], BASE, "b"), "SURVIVED", "a reconciled, different inventory")

    def test_disk_full_and_quota_phrases_are_invalid_even_beside_a_kill(self):
        for out, err in (("CASE b: FAIL No space left on device\n", ""), ("", "copy failed: No space left on device"),
                         ("x Disk quota exceeded y\n", ""), ("", "write failed: Disk quota exceeded")):
            with self.subTest(stdout=out, stderr=err):
                self.assertEqual(mc.classify(run(stdout=out, stderr=err), BASE, ["b"], BASE, "b"), "INVALID")

    def test_bare_enospc_token_is_not_a_trigger(self):
        """Round 3, finding 4: an ENOENT line whose path contains 'ENOSPC' counts nowhere."""
        line = f"FileNotFoundError: [Errno {errno.ENOENT}] No such file or directory: '/tmp/ENOSPC'\n"
        self.assertEqual(mc.classify(run(stderr=line), BASE, ["b"], BASE, "b"), "KILLED")
        self.assertEqual(mc.classify(run(stderr=line), BASE, ["a"], BASE, "b"), "SURVIVED")

    def test_errno_set(self):
        """The director's ruling (a): only infrastructure errnos (by symbolic name) or a negative one are INVALID."""
        for line in (ENOSPC_TAIL, f"fixture.CustomOSError: [Errno {errno.EIO}] Input/output error\n",
                     f"OSError: [Errno {errno.ENOSPC}] x\n", "OSError: [Errno -2] odd negative errno\n",
                     f"BlockingIOError: [Errno {errno.EAGAIN}] Resource temporarily unavailable\n"):
            with self.subTest(invalid=line[-50:]):
                self.assertEqual(mc.classify(run(stderr=line), BASE, ["b"], BASE, "b"), "INVALID")
        for line in (f"FileNotFoundError: [Errno {errno.ENOENT}] No such file or directory: '/x/mutant-probe'\n",
                     f"pkg.mod.PermissionError: [Errno {errno.EACCES}] Permission denied: 'x'\n"):
            with self.subTest(not_invalid=line[-50:]):
                self.assertEqual(mc.classify(run(stderr=line), BASE, ["b"], BASE, "b"), "KILLED")
                self.assertEqual(mc.classify(run(stderr=line), BASE, ["a"], BASE, "b"), "SURVIVED")
        self.assertEqual(mc.INFRA_ERRNOS, frozenset(getattr(errno, n) for n in (
            "EIO", "ENOMEM", "ENFILE", "EMFILE", "EFBIG", "ENOSPC", "EROFS", "ENOBUFS", "EDQUOT", "EAGAIN")))

    def test_unreconciled_tally_and_signal_are_invalid(self):
        self.assertEqual(mc.classify(run(), None, ["b"], BASE, "b"), "INVALID")
        self.assertEqual(mc.classify(run(rc=-9), BASE, ["b"], BASE, "b"), "INVALID", "a signal-killed harness")

    def test_byte_and_inode_floors(self):
        self.assertEqual(mc.classify(run(), BASE, ["b"], BASE, "b", low=(mc.FLOOR - 1, 10 ** 7)), "INVALID")
        self.assertEqual(mc.classify(run(), BASE, ["b"], BASE, "b", low=(10 ** 12, mc.INODE_FLOOR - 1)), "INVALID")
        self.assertEqual(mc.classify(run(), BASE, ["b"], BASE, "b", low=(mc.FLOOR, mc.INODE_FLOOR)), "KILLED")
        self.assertEqual((mc.FLOOR, mc.INODE_FLOOR, mc.START_GATE, mc.POLL), (2 * 1024 ** 3, 100_000, 30 * 1024 ** 3, 0.5))


class Cleanup(unittest.TestCase):
    """Round 3, finding 11: exactly one terminal CLEANUP record, resolved before the verdict."""

    def test_ordinary_run(self):
        self.assertTrue(mc.cleanup_ok("m", run(), [], True))
        self.assertFalse(mc.cleanup_ok("m", run(), [], False), "the runner's directory must be gone")
        self.assertFalse(mc.cleanup_ok("m", run(), ["/r/crd-harness.x"], True), "an entry left in the runner's dir")
        self.assertFalse(mc.cleanup_ok("m", run(stdout="CLEANUP: removed\nCASES 3 PASS 3 FAIL 0\n"), [], True),
                         "the record must be the last line")
        self.assertFalse(mc.cleanup_ok("m", run(stdout="CLEANUP: removed\nCLEANUP: removed\n"), [], True), "two records")
        self.assertFalse(mc.cleanup_ok("m", run(stdout="CASES 3\n"), [], True), "no record")
        self.assertFalse(mc.cleanup_ok("m", run(stdout="CLEANUP: LEFTOVER /r/crd-harness.x\n"), ["/r/crd-harness.x"],
                                       True), "a leftover from any other mutant")

    def test_expected_leftover(self):
        e = mc.EXPECTED_LEFTOVER
        self.assertEqual(e, "restore-modes-gone", "exactly one named exemption")
        ok = run(stdout="CASES 1\nCLEANUP: LEFTOVER /r/crd-harness.x\n")
        self.assertTrue(mc.cleanup_ok(e, ok, ["/r/crd-harness.x"], True))
        self.assertFalse(mc.cleanup_ok(e, ok, [], True), "the record must name the one entry")
        self.assertFalse(mc.cleanup_ok(e, ok, ["/r/crd-harness.x", "/r/other"], True), "exactly one entry")
        self.assertFalse(mc.cleanup_ok(e, ok, ["/r/crd-harness.y"], True), "a different entry")
        self.assertFalse(mc.cleanup_ok(e, run(), [], True), "it must report its leftover")

    def test_remove_own_restores_directory_modes_and_skips_links(self):
        outside = Path(tempfile.mkdtemp(prefix="crd-outside."))
        (outside / "keep").mkdir()
        outside_mode = (outside / "keep").stat().st_mode
        parent = Path(tempfile.mkdtemp(prefix="crd-run."))
        try:
            (parent / "h" / "a" / "b").mkdir(parents=True)
            (parent / "h" / "a" / "b" / "f").write_bytes(b"x")
            os.symlink(outside / "keep", parent / "h" / "link")
            (parent / "h" / "a" / "b").chmod(0)
            os.rename(parent / "h" / "a", parent / "h" / "moved")
            (parent / "h").chmod(0o500)
            self.assertTrue(mc.remove_own(parent))
            self.assertFalse(os.path.lexists(parent))
            self.assertTrue((outside / "keep").is_dir(), "a link's target must survive")
            self.assertEqual((outside / "keep").stat().st_mode, outside_mode, "a link's target's mode is never touched")
        finally:
            import shutil
            shutil.rmtree(outside, ignore_errors=True)
            if os.path.lexists(parent):
                mc.remove_own(parent)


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
    def mutants(self, names=("m0", "m1", "m2")):
        f = mc.FILES[0]
        anchor = next(line for line in mc.src[f].splitlines(keepends=True) if mc.src[f].count(line) == 1)
        return [(n, f, "b", anchor, anchor) for n in names]

    def go(self, harness_fn, package_fn=None, watch=None, names=("m0", "m1", "m2")):
        lines = []
        with tempfile.TemporaryDirectory() as td:
            rc = mc.campaign(self.mutants(names), Path(td), BASE, harness_fn=harness_fn,
                             package_fn=package_fn or (lambda d, f, old, new: d.mkdir()), out=lines.append,
                             watch=watch or (lambda fn, *a, paths=(): (fn(*a), PLENTY)))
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
            return run(), BASE, ["b"], [], True
        rc, lines = self.go(harness_fn)
        self.assert_stopped_at(rc, lines, "m1")
        self.assertEqual(seen, ["m0", "m1"], "nothing after the INVALID mutant may run")
        self.assertTrue(lines[0].startswith("MUTANT m0: KILLED"), lines)

    def test_oserror_while_preparing_stops_the_campaign(self):
        def package_fn(d, f, old, new):
            if d.name == "m0":
                raise OSError(28, "No space left on device")
            d.mkdir()
        rc, lines = self.go(lambda d: (run(), BASE, ["b"], [], True), package_fn=package_fn)
        self.assert_stopped_at(rc, lines, "m0")

    def test_runner_timeout_stops_the_campaign(self):
        def harness_fn(d):
            raise subprocess.TimeoutExpired(["harness"], 3600)
        rc, lines = self.go(harness_fn)
        self.assert_stopped_at(rc, lines, "m0")

    def test_low_free_space_or_inodes_stop_the_campaign(self):
        for low in ((mc.FLOOR - 1, 10 ** 7), (10 ** 12, mc.INODE_FLOOR - 1)):
            with self.subTest(low=low):
                rc, lines = self.go(lambda d: (run(), BASE, ["b"], [], True), watch=lambda fn, *a, paths=(): (fn(*a), low))
                self.assert_stopped_at(rc, lines, "m0")

    def test_the_2026_12_04_tail_is_invalid_not_survived(self):
        rc, lines = self.go(lambda d: (run(stderr=ENOSPC_TAIL), None, [], [], True))
        self.assert_stopped_at(rc, lines, "m0")

    def test_an_unexpected_leftover_is_invalid_before_any_verdict(self):
        rc, lines = self.go(lambda d: (run(stdout="CASES 3\nCLEANUP: LEFTOVER /r/crd-harness.z\n"), BASE, ["b"],
                                       ["/r/crd-harness.z"], True))
        self.assert_stopped_at(rc, lines, "m0")
        self.assertFalse(any("KILLED" in l for l in lines), "no credit for a run that did not clean up")

    def test_the_expected_leftover_is_accepted(self):
        rc, lines = self.go(lambda d: (run(stdout="CASES 3\nCLEANUP: LEFTOVER /r/crd-harness.z\n"), BASE, ["b"],
                                       ["/r/crd-harness.z"], True), names=(mc.EXPECTED_LEFTOVER,))
        self.assertEqual(rc, 0, lines)
        self.assertTrue(lines[0].startswith(f"MUTANT {mc.EXPECTED_LEFTOVER}: KILLED"), lines)

    def test_clean_campaign(self):
        rc, lines = self.go(lambda d: (run(), BASE, ["b"], [], True))
        self.assertEqual(rc, 0, lines)
        self.assertEqual(lines[-2], "MUTANTS 3; not killed by their target: 0; anchor errors: 0")
        self.assertTrue(lines[-1].startswith("HARNESS CLEANUP: every harness run removed its temporary tree"))


class Monitor(unittest.TestCase):
    def test_watched_reports_the_least_bytes_and_inodes_seen(self):
        import time
        vals = iter([(50, 9), (40, 8), (3, 7), (30, 1), (60, 9)] + [(70, 9)] * 1000)
        saved = mc.free_now
        mc.free_now = lambda paths: next(vals)
        try:
            out, low = mc.watched(lambda: (time.sleep(0.12), "done")[1], paths=("x",), poll=0.02)
        finally:
            mc.free_now = saved
        self.assertEqual((out, low), ("done", (3, 1)))

    def test_free_now_is_zero_when_unmeasurable(self):
        self.assertEqual(mc.free_now(("/no/such/path/for/this/test",)), (0, 0))

    def test_harness_gets_a_runner_owned_tmpdir(self):
        import inspect
        src = inspect.getsource(mc.harness)
        self.assertIn('"TMPDIR": str(parent)', src)
        self.assertIn('tempfile.mkdtemp(prefix="crd-run.", dir=d)', src)


if __name__ == "__main__":
    unittest.main(verbosity=2)
