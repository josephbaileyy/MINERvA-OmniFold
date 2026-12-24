#!/usr/bin/env python3
"""fs4t1_tie_check.py on the made-up world of test_fs4t1_whole_readout.py: the real grid, functionals and calculations; made-up
products, sigma replicas and T0 files.

    OMP_NUM_THREADS=1 python3 -B -W ignore -m unittest -v nd-unfolding/tests/test_fs4t1_tie_check.py
"""
import io
import json
import math
import os
import subprocess
import sys
import tempfile
import unittest
from contextlib import ExitStack, redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
ND = HERE.parent
REPO = ND.parent
for p in (str(ND), str(HERE)):
    if p not in sys.path:
        sys.path.insert(0, p)
import fs4_manifest as M  # noqa: E402
import fs4_readout as R  # noqa: E402
import fs4t1_readout as Rd  # noqa: E402
import fs4t1_tie_check as C  # noqa: E402
import test_fs4t1_whole_readout as W  # noqa: E402

ONE = {k: "1" for k in C.THREADS}
EQUAL = "sigma: equal (153 values)\nT0 closures: equal (36 values)\n"


def ulp(v):
    return math.nextafter(v, math.inf)


class TieCheck(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        stack = ExitStack()
        cls.addClassCleanup(stack.close)
        tmp = stack.enter_context(tempfile.TemporaryDirectory(prefix="fs4t1-tie"))
        cwd = os.getcwd()
        stack.callback(os.chdir, cwd)
        os.chdir(REPO)

        def patch(module, **kw):
            for name, value in kw.items():
                stack.enter_context(mock.patch.object(module, name, value))
        cls.w = W.World(Path(tmp).resolve(), patch)
        patch(Rd, SIGMA_DIR=str(cls.w.base / "sigma"))
        cls.man, cls.read = (cls.w.t0_root / "read" / f"fs4-{n}-full.json" for n in ("manifest", "readout"))

    def run_check(self, read=None, env=ONE, **sha):
        """(exit code, stdout, stderr, the files read through M.read_bytes)"""
        read, seen, real = read or self.read, [], M.read_bytes
        digest = {"manifest": M.sha256_bytes(self.man.read_bytes()), "readout": M.sha256_bytes(read.read_bytes()), **sha}

        def recorded(p):
            seen.append(M.norm(p))
            return real(p)
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.dict(os.environ, env), mock.patch.object(M, "read_bytes", recorded), redirect_stdout(out), redirect_stderr(err):
            rc = C.main(["--t0-manifest", str(self.man), "--t0-manifest-sha256", digest["manifest"],
                         "--t0-readout", str(read), "--t0-readout-sha256", digest["readout"], "--repo", "."])
        return rc, out.getvalue(), err.getvalue(), seen

    def changed_readout(self, change):
        doc = json.loads(self.read.read_text())
        change(doc["closures_for_T1"]["T0R"])
        p = self.w.base / "changed.json"
        p.write_text(json.dumps(doc))
        self.addCleanup(p.unlink)
        return p

    def test_equal_and_it_reads_the_118_products_and_t0s_two_files_only(self):
        rc, out, err, seen = self.run_check()
        self.assertEqual((rc, out, err), (0, EQUAL, ""))
        rows = json.loads(self.man.read_text())["rows"]
        want = [M.norm(self.w.base / "sigma" / f"boot_b{b}.npz") for b in range(1, 101)]
        want += [r["path"] for r in rows if (r["cell"], r["family"]) == ("T0R", "B")]
        self.assertEqual(len(want), 118)
        self.assertEqual(sorted(seen), sorted(want + [str(self.man), str(self.read)]))
        self.assertFalse([p for p in seen if p.startswith(str(self.w.root) + "/")], "none of T1's files")

    def test_it_agrees_with_the_readouts_own_two_comparisons(self):
        """the same inputs through fs4t1_readout.g4b and g4a: a last-bit change that they refuse is one the check reports"""
        import estimator_stability_analyze as esa
        import s5e_analyze_candidate as sac
        receipt = R.read_pinned(REPO, R.SIGMA_RECEIPT, esa.SIGMA_RECEIPT_SHA256)
        near = {**receipt, "sigma_rel_pct": [ulp(receipt["sigma_rel_pct"][0]), *receipt["sigma_rel_pct"][1:]]}
        g = Rd.g4b(sac, [], self.w.U, {}, {}, near, Rd.SIGMA_DIR, (1, 100))
        self.assertEqual((g["reading"], g["sigma_rel_pct_equals_receipt"]), ("INVALID", False))
        pinned = R.read_pinned
        with mock.patch.object(R, "read_pinned", lambda repo, rel, sha: near if rel == R.SIGMA_RECEIPT else pinned(repo, rel, sha)):
            rc, out, err, _ = self.run_check()
        self.assertEqual((rc, err), (1, ""))
        self.assertRegex(out, r"\Asigma: not equal, 1 of 153 values differ, largest relative difference [1-2]\.[0-9]e-16\n"
                              r"T0 closures: equal \(36 values\)\n\Z")

    def test_closures_not_equal_print_the_count_and_the_largest_relative_difference_only(self):
        def change(printed):
            names = sorted(printed)
            printed[names[0]]["rms"] = ulp(printed[names[0]]["rms"])
            printed[names[5]]["max"] *= 1.001
        p = self.changed_readout(change)
        rc, out, err, _ = self.run_check(p)
        self.assertEqual((rc, err), (1, ""))
        self.assertEqual(out, "sigma: equal (153 values)\nT0 closures: not equal, 2 of 36 values differ, largest relative "
                              "difference 1.0e-03\n")

    def test_what_stops_it_prints_no_value(self):
        secret = 0.123456789
        first = M.norm(self.w.base / "sigma" / "boot_b1.npz")
        gone = Path(first).with_suffix(".aside")
        pinned = R.read_pinned

        def bad_exit(*a, **k):
            raise SystemExit(f"value {secret}")

        def bad_error(*a, **k):
            raise ValueError(f"value {secret}")
        one_less = self.changed_readout(lambda printed: printed.pop(sorted(printed)[0]))
        cases = [("another manifest", {"manifest": "0" * 64}, None, "fs4-manifest-full.json is not the pinned file"),
                 ("another readout", {"readout": "0" * 64}, None, "fs4-readout-full.json is not the pinned file"),
                 ("17 closures", {"read": one_less}, None, "do not name the same 18 closures"),
                 ("a module ends the program", {}, (Rd, "closures", bad_exit), "SystemExit"),
                 ("a module raises", {}, (Rd, "closures", bad_error), "ValueError"),
                 ("a value is not finite", {}, (R, "read_pinned", lambda repo, rel, sha: {
                     **pinned(repo, rel, sha), **({"sigma_rel_pct": [float("nan")] * 153} if rel == R.SIGMA_RECEIPT else {})}),
                  "sigma: a value is not a finite float"),
                 ("other functionals", {}, (R, "read_pinned", lambda repo, rel, sha: {
                     **pinned(repo, rel, sha), **({"functional_names": ["x"]} if rel == R.SIGMA_RECEIPT else {})}),
                  "the sigma receipt's functionals are not the reported ones")]
        for name, kw, patch, text in cases:
            with self.subTest(case=name), ExitStack() as stack:
                if patch:
                    stack.enter_context(mock.patch.object(*patch))
                rc, out, err, _ = self.run_check(**kw)
                self.assertEqual((rc, err), (2, ""), out)
                self.assertTrue(out.startswith("check not made: ") and out.count("\n") == 1, out)
                self.assertIn(text, out)
                self.assertNotIn("0.1234", out)
        os.rename(first, gone)
        try:
            rc, out, err, _ = self.run_check()
        finally:
            os.rename(gone, first)
        self.assertEqual((rc, err), (2, ""))
        self.assertRegex(out, r"\Acheck not made: [A-Za-z]+\n\Z")

    def test_a_changed_closure_file_stops_it(self):
        row = next(r for r in json.loads(self.man.read_text())["rows"] if (r["cell"], r["family"]) == ("T0R", "B"))
        p = Path(row["path"])
        data = p.read_bytes()
        try:
            p.write_bytes(data + b"\0")
            rc, out, err, _ = self.run_check()
        finally:
            p.write_bytes(data)
        self.assertEqual((rc, out, err), (2, "check not made: Stop\n", ""))

    def test_another_thread_count_reads_nothing(self):
        for name in C.THREADS:
            with self.subTest(name=name):
                rc, out, err, seen = self.run_check(env={**ONE, name: "2"})
                self.assertEqual((rc, seen, err), (2, [], ""))
                self.assertIn("the thread count is not 1", out)

    def test_it_ends_itself(self):
        """the system's alarm ends the process, also inside a long calculation; the limit is ten minutes"""
        self.assertEqual(C.LIMIT_S, 600)
        code = ("import sys, time; sys.path.insert(0, 'nd-unfolding'); import fs4t1_tie_check as C; C.LIMIT_S = 1\n"
                "C.check = lambda a: time.sleep(30)\nC.main(['--t0-manifest', 'x', '--t0-manifest-sha256', 'x', "
                "'--t0-readout', 'x', '--t0-readout-sha256', 'x'])")
        r = subprocess.run([sys.executable, "-B", "-c", code], cwd=REPO, env={**os.environ, **ONE}, capture_output=True, text=True,
                           timeout=25)
        self.assertEqual((r.returncode, r.stdout), (-14, ""), r.stderr)


if __name__ == "__main__":
    unittest.main()
