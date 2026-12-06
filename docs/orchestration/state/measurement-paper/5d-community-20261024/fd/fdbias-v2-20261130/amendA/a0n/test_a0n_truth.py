#!/usr/bin/env python3
"""Tests for a0n_truth.py on small synthetic products in a temporary directory (never NERSC, never a real product).

Run: python3 -I test_a0n_truth.py        (A0N_TRUTH_PATH=<copy> for the mutant receipt)
"""
from __future__ import annotations

import ast
import hashlib
import importlib.util
import os
import tempfile
import unittest
import zipfile
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("a0n_truth", os.environ.get("A0N_TRUTH_PATH", HERE / "a0n_truth.py"))
T = importlib.util.module_from_spec(spec)
spec.loader.exec_module(T)
N, C = 40, 4


class Base(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.addCleanup(self.td.cleanup)
        self.d = Path(self.td.name)
        self.keep = (T.N_FINE, T.N_CELLS, T.O_NOATIME)
        T.N_FINE, T.N_CELLS = N, C
        self.addCleanup(self.restore)
        rng = np.random.default_rng(5)
        self.base = rng.uniform(1, 2, N)
        self.base[[3, 17]] = 0.0                       # zero bins, as real truths have
        self.fmap = [(i % (C + 1)) - 1 for i in range(N)]   # -1 = not reported
        self.vol = [0.5 + 0.01 * i for i in range(N)]

    def restore(self):
        T.N_FINE, T.N_CELLS, T.O_NOATIME = self.keep

    def product(self, name, xtrue, extra=None):
        p = self.d / name
        arrays = {"xtrue_flat": np.asarray(xtrue, "<f8"), "xsec_flat": np.full(N, 9.0)}
        arrays.update(extra or {})
        np.savez_compressed(p, **arrays, meta="{}")
        return p, hashlib.sha256(p.read_bytes()).hexdigest()

    def row(self, truth, p, sha, mode="plain"):
        return {"truth": truth, "role": "product", "read_mode": mode, "path": str(p), "sha256": sha}


class TestReading(Base):
    def test_reads_only_xtrue(self):
        p, s = self.product("a.npz", self.base)
        opened = []
        keep = zipfile.ZipFile.open
        try:
            zipfile.ZipFile.open = lambda zf, name, *a, **k: opened.append(name) or keep(zf, name, *a, **k)
            x, rec = T.read_truth(str(p), s, False)
        finally:
            zipfile.ZipFile.open = keep
        self.assertEqual(opened, ["xtrue_flat.npy"])
        self.assertEqual(list(x), list(self.base))
        self.assertIn("atime_ns_before", rec)

    def test_allow_list_refuses_other_keys(self):
        p, s = self.product("a.npz", self.base)
        with zipfile.ZipFile(p) as zf:
            for k in ("xsec_flat", "r_cell", "meta"):
                with self.subTest(k=k), self.assertRaisesRegex(T.Refusal, "not on the truth allow-list"):
                    T.read_member(zf, k, N)

    def test_pin_mismatch(self):
        p, _ = self.product("a.npz", self.base)
        with self.assertRaisesRegex(T.Refusal, "!= pin"):
            T.read_truth(str(p), "0" * 64, False)

    def test_header_checks(self):
        for bad, msg in ((np.asarray(self.base, "<f4"), "is not <f8"), (np.zeros(N + 1), "shape")):
            with self.subTest(msg=msg):
                p, s = self.product("b.npz", self.base, extra={"xtrue_flat": bad})
                with self.assertRaisesRegex(T.Refusal, msg):
                    T.read_truth(str(p), s, False)
        p, s = self.product("f.npz", np.asfortranarray(np.zeros((N, 1)))[:, 0])
        x, _ = T.read_truth(str(p), s, False)          # a 1-D slice is C-contiguous when saved; read fine
        self.assertEqual(len(x), N)

    def test_missing_member(self):
        p = self.d / "m.npz"
        np.savez_compressed(p, xsec_flat=np.ones(N))
        with self.assertRaisesRegex(T.Refusal, "has no xtrue_flat"):
            T.read_truth(str(p), hashlib.sha256(p.read_bytes()).hexdigest(), False)

    def test_absent_raises_not_found(self):
        with self.assertRaises(FileNotFoundError):
            T.read_truth(str(self.d / "gone.npz"), "0" * 64, False)

    def test_symlink_refused(self):
        p, s = self.product("a.npz", self.base)
        (self.d / "l.npz").symlink_to(p)
        with self.assertRaisesRegex(T.Refusal, "not a regular file"):
            T.read_truth(str(self.d / "l.npz"), s, False)


class TestIdentity(Base):
    def test_fstat_must_equal_lstat(self):
        p, s = self.product("a.npz", self.base)
        keep = T.os.fstat

        class St:
            def __init__(self, st):
                self._st = st

            def __getattr__(self, k):
                v = getattr(self._st, k)
                return v + 1 if k == "st_ino" else v
        try:
            T.os.fstat = lambda fd: St(keep(fd))
            with self.assertRaisesRegex(T.Refusal, "fstat differs from lstat"):
                T.read_truth(str(p), s, False)
        finally:
            T.os.fstat = keep

    def test_identity_after_read(self):
        p, s = self.product("a.npz", self.base)
        keep = T.os.lstat
        calls = []

        class St:
            def __init__(self, st, bump):
                self._st, self._b = st, bump

            def __getattr__(self, k):
                v = getattr(self._st, k)
                return v + 1 if (k == "st_mtime_ns" and self._b) else v
        try:
            def lst(path):
                calls.append(1)
                return St(keep(path), len(calls) > 1)
            T.os.lstat = lst
            with self.assertRaisesRegex(T.Refusal, "identity changed during the read"):
                T.read_truth(str(p), s, False)
        finally:
            T.os.lstat = keep


class TestRulesAlone(unittest.TestCase):
    """Each rule can fail on its own, with the others passing."""

    def test_mask_alone(self):
        ref = [1.0] + [0.0] * 9
        floor = 1e-15
        ref[1] = 1.0001 * floor                       # just above the support threshold
        a = list(ref)
        a[1] = 0.9999 * floor                         # just below it, yet inside the bin tolerance
        X = [sum(ref)]
        ok, det = T.compare(ref, a, X, [sum(a)])
        self.assertEqual(det["bins_out_of_tolerance"], 0)
        self.assertTrue(det["norm_ok"])
        self.assertFalse(det["masks_equal"])
        self.assertEqual((det["mask_mismatches"], det["first_mask_mismatch"]), (1, 1))
        self.assertFalse(ok)

    def test_norm_alone(self):
        n = 20000
        ref = [1.0] + [0.0] * (n - 1)                 # sum ref = max ref: the per-bin floor adds up past 1e-9
        a = [r * (1 + 0.99e-9) + 0.99e-15 for r in ref]
        X = [sum(ref)]
        ok, det = T.compare(ref, a, X, [sum(ref)])
        self.assertEqual(det["bins_out_of_tolerance"], 0)
        self.assertTrue(det["masks_equal"])
        self.assertFalse(det["norm_ok"])
        self.assertFalse(ok)


class TestStrict(Base):
    def test_strict_needs_noatime(self):
        p, s = self.product("a.npz", self.base)
        T.O_NOATIME = 0
        with self.assertRaisesRegex(T.Refusal, "O_NOATIME is not available"):
            T.read_truth(str(p), s, True)

    def test_strict_no_fallback_when_refused(self):
        p, s = self.product("a.npz", self.base)
        T.O_NOATIME = os.O_CLOEXEC                     # a harmless real flag standing in for O_NOATIME
        keep = os.open
        try:
            def deny(path, flags, *a):
                if flags & T.O_NOATIME:
                    raise PermissionError("EPERM")
                return keep(path, flags, *a)
            os.open = deny
            with self.assertRaisesRegex(T.Refusal, "strict-A: O_NOATIME refused"):
                T.read_truth(str(p), s, True)
            T.read_truth(str(p), s, False)             # a plain row falls back
        finally:
            os.open = keep

    def test_strict_nlink_and_atime(self):
        p, s = self.product("a.npz", self.base)
        T.O_NOATIME = os.O_CLOEXEC
        x, rec = T.read_truth(str(p), s, True)
        self.assertTrue(rec["o_noatime"])
        os.link(p, self.d / "hard.npz")
        with self.assertRaisesRegex(T.Refusal, "st_nlink 2 != 1"):
            T.read_truth(str(p), s, True)
        os.unlink(self.d / "hard.npz")
        keep = T.os.lstat
        calls = []

        class St:
            def __init__(self, st, bump):
                self._st, self._b = st, bump

            def __getattr__(self, k):
                v = getattr(self._st, k)
                return v + 1 if (k == "st_atime_ns" and self._b) else v
        try:
            def lst(path):
                calls.append(1)
                return St(keep(path), len(calls) > 1)
            T.os.lstat = lst
            with self.assertRaisesRegex(T.Refusal, "st_atime_ns changed"):
                T.read_truth(str(p), s, True)
        finally:
            T.os.lstat = keep


class TestCompareAndRun(Base):
    def setUp(self):
        super().setUp()
        self.p0, self.s0 = self.product("t_s1.npz", self.base)

    def compare_to(self, a):
        ref, Xr = list(self.base), T.integrals(list(self.base), self.fmap, self.vol)
        return T.compare(ref, list(a), Xr, T.integrals(list(a), self.fmap, self.vol))

    def test_identical_and_tiny(self):
        self.assertTrue(self.compare_to(self.base)[0])
        self.assertTrue(self.compare_to(self.base * (1 + 5e-10))[0])

    def test_per_bin_rule(self):
        a = self.base.copy()
        a[5] *= 1 + 3e-9
        ok, det = self.compare_to(a)
        self.assertFalse(ok)
        self.assertEqual(det["bins_out_of_tolerance"], 1)
        self.assertEqual(det["first_failing_bin"], 5)
        self.assertIsNone(self.compare_to(self.base)[1]["first_failing_bin"])
        a[20] *= 1 + 3e-9                              # a second failing bin: the first index stays 5
        ok, det = self.compare_to(a)
        self.assertEqual((det["bins_out_of_tolerance"], det["first_failing_bin"]), (2, 5))

    def test_floor_admits_tiny_zero_bin_noise(self):
        a = self.base.copy()
        a[3] = 1e-16 * self.base.max()                 # inside the 1e-15 max floor
        ok, det = self.compare_to(a)
        self.assertEqual(det["bins_out_of_tolerance"], 0)
        self.assertTrue(det["masks_equal"])

    def test_mask_rule(self):
        a = self.base.copy()
        a[3] = 1e-12                                   # crosses the support threshold: the bin tolerance fails too
        ok, det = self.compare_to(a)
        self.assertFalse(det["masks_equal"])
        self.assertFalse(ok)

    def test_norm_rule(self):
        a = self.base * (1 + 2e-9)
        ok, det = self.compare_to(a)
        self.assertFalse(det["norm_ok"])

    def test_integrals_rule(self):
        X = T.integrals(list(self.base), self.fmap, self.vol)
        Xa = list(X)
        Xa[2] *= 1 + 1e-6
        ok, det = T.compare(list(self.base), list(self.base), X, Xa)
        self.assertEqual(det["integrals_out"], 1)
        self.assertFalse(ok)

    def test_integrals_values(self):
        X = T.integrals(list(self.base), self.fmap, self.vol)
        want = [sum(self.vol[i] * self.base[i] for i in range(N) if self.fmap[i] == c) for c in range(C)]
        self.assertEqual(len(X), C)
        for g, w in zip(X, want):
            self.assertAlmostEqual(g, w, places=12)

    def test_run_pass_fail_absent_and_reference(self):
        p1, s1 = self.product("t_s2.npz", self.base)
        bad = self.base.copy()
        bad[9] *= 1.01
        p2, s2 = self.product("t_s3.npz", bad)
        rows = [self.row("A", self.p0, self.s0), self.row("A", p1, s1),
                self.row("B", self.p0, self.s0), self.row("B", p2, s2),
                self.row("C", self.d / "gone.npz", "0" * 64), self.row("C", p1, s1),
                self.row("D", p1, s1)]
        out = T.run(rows, self.fmap, self.vol)
        self.assertEqual(out["verdicts"], {"A": "PASS", "B": "FAIL", "C": "FAIL", "D": "PASS"})
        self.assertEqual(out["truths"]["A"]["reference"], str(self.p0))
        self.assertEqual(out["truths"]["B"]["failures"][0]["path"], str(p2))
        self.assertEqual(out["truths"]["C"]["failures"], [{"path": str(self.d / "gone.npz"), "why": "ABSENT"}])
        self.assertEqual(out["truths"]["D"]["products"], 1)    # a single product is its own reference
        self.assertEqual(out["truths"]["B"]["failures"][0]["first_failing_bin"], 9)
        import json as _j
        self.assertNotIn("X_T", _j.dumps(out))              # no arrays in the output

    def test_run_nonpositive_integral_fails(self):
        z = self.base.copy()
        z[[i for i in range(N) if self.fmap[i] == 1]] = 0.0
        p, s = self.product("z.npz", z)
        out = T.run([self.row("Z", p, s)], self.fmap, self.vol)
        self.assertEqual(out["verdicts"]["Z"], "FAIL")
        self.assertIn("X_T not finite and positive", out["truths"]["Z"]["failures"][0]["why"])

    def test_run_ignores_non_product_rows(self):
        rows = [{"truth": "-", "role": "bank (bank_rowid.py only)", "read_mode": "plain",
                 "path": str(self.d / "never-read"), "sha256": "0" * 64}, self.row("A", self.p0, self.s0)]
        self.assertEqual(T.run(rows, self.fmap, self.vol)["verdicts"], {"A": "PASS"})


class TestPython36(unittest.TestCase):
    def test_runs_on_36(self):
        src = Path(T.__file__).read_text()
        tree = ast.parse(src, feature_version=(3, 6))
        self.assertNotIn("from __future__", src)
        ann = [n for n in ast.walk(tree) if (isinstance(n, ast.arg) and n.annotation is not None)
               or (isinstance(n, ast.FunctionDef) and n.returns is not None) or isinstance(n, ast.AnnAssign)]
        self.assertEqual(ann, [])
        mods = {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
        mods |= {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
        self.assertLessEqual(mods, {"array", "ast", "hashlib", "io", "json", "math", "os", "stat", "struct", "sys",
                                    "zipfile"})


if __name__ == "__main__":
    unittest.main(verbosity=2)
