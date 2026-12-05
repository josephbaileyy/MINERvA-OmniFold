#!/usr/bin/env python3
"""Tests for regshape.py. No test forms a data region value, a total or a share: the propagation, the controls and
the wording rule are exercised on synthetic matrices; the grid, the region rows and the predictions' plumbing on the
real pinned inputs.

Run: REGCOV_REPO=<worktree> python3 -I test_regshape.py
REGSHAPE_PATH=<copy of regshape.py> runs the same tests against a copy (the mutant receipt does this).
"""
from __future__ import annotations

import importlib.util
import json
import math
import os
import tempfile
import types
import unittest
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
REGCOV_DIR = HERE.parent
REPO = Path(os.environ.get("REGCOV_REPO", HERE.parents[7])).resolve()
FETCHED = REGCOV_DIR / "fetch" / "run-1" / "out-rcf.ugPCte" / "files"
spec = importlib.util.spec_from_file_location("regshape", os.environ.get("REGSHAPE_PATH", HERE / "regshape.py"))
M = importlib.util.module_from_spec(spec)
spec.loader.exec_module(M)


def synthetic(seed: int = 1, tune_scale=None, nuwro_scale=None):
    """Five rows with (a) = (a1) + (a2) and every region inside T, a PSD V5 built from groups, and two predictions."""
    rng = np.random.default_rng(seed)
    n = 40
    x = rng.uniform(1, 2, n)
    U = np.zeros((5, n))
    U[2, :8] = 1
    U[3, 8:20] = 1
    U[0] = U[2] + U[3]
    U[1, 25:33] = 1
    U[4] = 1
    f5 = U @ x
    groups = {}
    for k in ("stat", "flux", "interaction", "detector", "lateral", "seed"):
        A = rng.normal(size=(n, 3)) * 0.02 * x[:, None]
        groups[k] = U @ (A @ A.T) @ U.T
    groups["normalization"] = np.outer(0.014 * f5, 0.014 * f5)
    V5 = sum(groups.values())
    preds = {}
    for key, s in (("tune", 0.9 if tune_scale is None else tune_scale),
                   ("nuwro_ch", 0.8 if nuwro_scale is None else nuwro_scale)):
        g = U @ (x * s)
        s2 = (0.01 * x) ** 2
        preds[key] = (g, (U * s2[None, :]) @ U.T)
    return U, f5, groups, V5, preds


class TestPropagation(unittest.TestCase):
    def test_jacobian_matches_finite_differences(self):
        _, f5, *_ = synthetic()
        J = M.jacobian(f5)
        ratio = lambda f: f[:4] / f[4]
        for j in range(5):
            h = 1e-6 * f5[j]
            up, dn = f5.copy(), f5.copy()
            up[j] += h
            dn[j] -= h
            np.testing.assert_allclose(J[:, j], (ratio(up) - ratio(dn)) / (2 * h), rtol=1e-7, atol=1e-14)

    def test_share_variance_formula(self):
        _, f5, _, V5, _ = synthetic()
        Vr = M.propagate(M.jacobian(f5), V5)
        for i in range(4):
            r = f5[i] / f5[4]
            want = r ** 2 * (V5[i, i] / f5[i] ** 2 + V5[4, 4] / f5[4] ** 2 - 2 * V5[i, 4] / (f5[i] * f5[4]))
            self.assertAlmostEqual(Vr[i, i] / want, 1.0, places=12)

    def test_normalization_cancels_and_jacobian_sign_flip_is_caught(self):
        _, f5, groups, V5, _ = synthetic()
        J = M.jacobian(f5)
        Vr = M.propagate(J, V5)
        self.assertLessEqual(M.norm_cancels(J, groups["normalization"], Vr), 1e-12)
        bad = J.copy()
        bad[:, -1] *= -1
        with self.assertRaisesRegex(M.Stop, "C-NORM"):
            M.norm_cancels(bad, groups["normalization"], Vr)

    def test_shape_rows(self):
        _, f5, groups, V5, preds = synthetic()
        S = M.shape_rows(f5, V5, groups, preds, tuple(groups))
        np.testing.assert_allclose(S["r"], f5[:4] / f5[4])
        self.assertAlmostEqual(S["r"][0], S["r"][2] + S["r"][3], places=14)
        self.assertLess(abs(S["group_share"]["normalization"]).max(), 1e-12)
        np.testing.assert_allclose(sum(S["group_share"].values()), 1.0, rtol=1e-12)
        g, Vg = preds["tune"]
        np.testing.assert_allclose(S["pred"]["tune"]["rho"], g[:4] / g[4])
        np.testing.assert_allclose(S["pred"]["tune"]["Vrho"], M.propagate(M.jacobian(g), Vg))
        self.assertEqual(M.psd(S["Vr"], "V_r", 3)["rank_rel_1e-12"], 3)


class TestAssemble(unittest.TestCase):
    def test_readout_formulas(self):
        nu = np.full(40, 0.8)
        nu[:20] = 0.5                       # NuWro low in (a): its (a) share is far below the data's
        _, f5, groups, V5, preds = synthetic(tune_scale=0.9, nuwro_scale=nu)
        out = M.assemble(f5, V5, groups, preds, tuple(groups))
        Vr = M.propagate(M.jacobian(f5), V5)
        for i, R in enumerate(M.SHAPE_REGIONS):
            row = out["regions"][R]
            r = f5[i] / f5[4]
            self.assertAlmostEqual(row["r"] / r, 1, places=13)
            self.assertAlmostEqual(row["sigma_r"] ** 2 / Vr[i, i], 1, places=12)
            for key, (g, Vg) in preds.items():
                rho = g[i] / g[4]
                vrho = M.propagate(M.jacobian(g), Vg)[i, i]
                z = (r - rho) / math.sqrt(Vr[i, i] + vrho)
                self.assertAlmostEqual(row[f"z_shape_{key}"], z, places=9)
                D = (f5[i] / g[i]) / (f5[4] / g[4])
                self.assertAlmostEqual(row[f"double_ratio_{key}"], D, places=12)
                self.assertAlmostEqual(row[f"sigma_double_ratio_{key}"] / (D * math.sqrt(Vr[i, i] / r ** 2 + vrho / rho ** 2)),
                                       1, places=12)
                self.assertAlmostEqual(row[f"z_raw_{key}"], (f5[i] - g[i]) / math.sqrt(V5[i, i] + Vg[i, i]),
                                       places=9)
            self.assertEqual(row["wording_class"], M.wording_class(row["z_shape_tune"]))
            self.assertAlmostEqual(row["group_share_of_variance"]["normalization"], 0.0, places=12)
        # Tune v1 is a uniform scale: every share equals the data's, so its z_shape is 0 and the class is decided
        # by Tune v1, never by NuWro's large (a) contrast.
        self.assertAlmostEqual(out["regions"]["a"]["z_shape_tune"], 0.0, places=9)
        self.assertGreater(out["regions"]["a"]["z_shape_nuwro_ch"], 2)
        self.assertEqual(out["regions"]["a"]["wording_class"], "CONSISTENT-WITH-NORMALIZATION")
        self.assertEqual(out["regions"]["b"]["printed_predictions"], ["tune"])
        self.assertEqual(out["regions"]["a"]["printed_predictions"], ["tune", "nuwro_ch"])
        self.assertAlmostEqual(out["total"]["f_T_over_g_T_tune"], 1 / 0.9, places=12)
        self.assertEqual(out["psd"]["V_r"]["rank_at_most"], 3)

    def test_tune_share_above_and_below(self):
        up = np.full(40, 0.9)
        up[:20] = 0.6                        # Tune v1 low in (a): the data's (a) share is above the model's
        _, f5, groups, V5, preds = synthetic(tune_scale=up)
        out = M.assemble(f5, V5, groups, preds, tuple(groups))
        self.assertEqual(out["regions"]["a"]["wording_class"], "SHARE-ABOVE-MODEL")
        dn = np.full(40, 0.9)
        dn[:20] = 1.4
        _, f5, groups, V5, preds = synthetic(tune_scale=dn)
        out = M.assemble(f5, V5, groups, preds, tuple(groups))
        self.assertEqual(out["regions"]["a"]["wording_class"], "SHARE-BELOW-MODEL")


class TestPSD(unittest.TestCase):
    def test_refusals(self):
        _, _, _, V5, _ = synthetic()
        self.assertGreaterEqual(M.psd(V5, "V5", 4)["rank_rel_1e-12"], 1)
        A = V5.copy()
        A[0, 1] *= 1.01
        with self.assertRaisesRegex(M.Stop, "not symmetric"):
            M.psd(A, "V5", 4)
        B = V5.copy()
        B[1, 1] = -abs(B[1, 1])
        with self.assertRaisesRegex(M.Stop, "C-PSD"):
            M.psd(B, "V5", 4)
        Z = np.diag([1.0, 0.0])               # PSD and symmetric, but a zero variance: no sigma may be formed
        with self.assertRaisesRegex(M.Stop, "diagonal element is not positive"):
            M.psd(Z, "x", 2)
        C = np.diag([1.0, 1.0]) + np.array([[0, 2.0], [2.0, 0]])
        with self.assertRaisesRegex(M.Stop, "eigenvalue"):
            M.psd(C, "x", 2)
        with self.assertRaisesRegex(M.Stop, "not finite"):
            M.psd(np.array([[np.nan]]), "x", 1)


class TestWording(unittest.TestCase):
    def test_sign_and_threshold(self):
        self.assertEqual(M.wording_class(2.0), "SHARE-ABOVE-MODEL")
        self.assertEqual(M.wording_class(5.1), "SHARE-ABOVE-MODEL")
        self.assertEqual(M.wording_class(-2.0), "SHARE-BELOW-MODEL")
        self.assertEqual(M.wording_class(1.9999), "CONSISTENT-WITH-NORMALIZATION")
        self.assertEqual(M.wording_class(-1.9999), "CONSISTENT-WITH-NORMALIZATION")
        self.assertEqual(M.wording_class(0.0), "CONSISTENT-WITH-NORMALIZATION")
        with self.assertRaisesRegex(M.Stop, "WORDING"):
            M.wording_class(float("nan"))


class TestPrev(unittest.TestCase):
    def record(self, f5, V5, groups, preds):
        regions = {}
        for i, r in enumerate(M.SHAPE_REGIONS):
            sig2 = V5[i, i]
            row = {"f": float(f5[i]), "sigma": math.sqrt(sig2),
                   "group_share_of_variance": {k: float(groups[k][i, i] / sig2) for k in groups}}
            for key, (g, Vg) in preds.items():
                row[f"g_{key}"] = float(g[i])
                row[f"Vg_{key}"] = float(Vg[i, i])
                row[f"z_{key}"] = float((f5[i] - g[i]) / math.sqrt(sig2 + Vg[i, i]))
            regions[r] = row
        return {"schema": "regcov/1", "stage": "regions",
                "regions": {"order": list(M.SHAPE_REGIONS), "V_field": V5[:4, :4].tolist(), "regions": regions}}

    def test_reproduced_and_perturbed(self):
        _, f5, groups, V5, preds = synthetic()
        rec = self.record(f5, V5, groups, preds)
        self.assertIn("compared", M.prev_check(rec, f5, V5, groups, preds))
        for path in (("regions", "regions", "b", "f"), ("regions", "regions", "a1", "z_tune"),
                     ("regions", "regions", "a", "Vg_nuwro_ch")):
            bad = json.loads(json.dumps(rec))
            node = bad
            for k in path[:-1]:
                node = node[k]
            node[path[-1]] *= 1 + 1e-9
            with self.assertRaisesRegex(M.Stop, "C-PREV"):
                M.prev_check(bad, f5, V5, groups, preds)
        bad = json.loads(json.dumps(rec))
        bad["regions"]["V_field"][0][1] *= 1 + 1e-9
        with self.assertRaisesRegex(M.Stop, "C-PREV.*V_field"):
            M.prev_check(bad, f5, V5, groups, preds)
        bad = json.loads(json.dumps(rec))
        bad["regions"]["regions"]["a2"]["group_share_of_variance"]["flux"] *= 1 + 1e-9
        with self.assertRaisesRegex(M.Stop, "C-PREV"):
            M.prev_check(bad, f5, V5, groups, preds)
        bad = json.loads(json.dumps(rec))
        bad["stage"] = "crep"
        with self.assertRaisesRegex(M.Stop, "not v1.1's regions record"):
            M.prev_check(bad, f5, V5, groups, preds)


class TestPinned(unittest.TestCase):
    def test_regcov_import_is_sha_checked(self):
        G = M.load_regcov(REGCOV_DIR / "regcov.py")
        self.assertTrue(hasattr(G, "check_crep"))
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "regcov.py"
            p.write_bytes((REGCOV_DIR / "regcov.py").read_bytes() + b"\n")
            with self.assertRaisesRegex(M.Stop, "C-IN regcov.py"):
                M.load_regcov(p)
            with self.assertRaisesRegex(M.Stop, "C-IN regcov.py"):
                M.load_regcov(Path(t) / "missing.py")

    def test_pinned_json(self):
        prev = REGCOV_DIR / "regions-2" / "regions.json"
        self.assertEqual(M.read_pinned_json(prev, M.PREV_SHA, "regions-2")["stage"], "regions")
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "r.json"
            p.write_bytes(prev.read_bytes().replace(b'"regions"', b'"regionz"', 1))
            with self.assertRaisesRegex(M.Stop, "C-IN regions-2"):
                M.read_pinned_json(p, M.PREV_SHA, "regions-2")

    def test_pins_are_the_committed_records(self):
        self.assertEqual(M.sha256_file(REGCOV_DIR / "crep-2" / "crep.json"), M.CREP_SHA)
        self.assertEqual(json.loads((REGCOV_DIR / "crep-2" / "crep.json").read_text())["code_sha256"], M.REGCOV_SHA)


class TestRealGrid(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.G = M.load_regcov(REGCOV_DIR / "regcov.py")
        cls.inp = cls.G.Inputs(REPO, FETCHED)

    def test_five_rows(self):
        U5 = M.five_rows(self.G, self.inp.s5p)
        self.assertEqual(U5.shape, (5, M.N_CELLS))
        np.testing.assert_array_equal(U5[4], self.inp.s5p.fine_volume())
        np.testing.assert_array_equal(U5[:4], self.G.region_matrix(self.inp.s5p))

    def test_dropped_cell_in_T_is_refused(self):
        s5p = self.inp.s5p
        vol = np.asarray(s5p.fine_volume(), float).copy()
        vol[12345] = 0.0
        fake = types.SimpleNamespace(AXES=s5p.AXES, FINE=s5p.FINE, fine_shape=s5p.fine_shape, fine_volume=lambda: vol)
        with self.assertRaisesRegex(M.Stop, "C-REGION"):
            M.five_rows(self.G, fake)

    def test_outside_20(self):
        m = M.outside_20(self.inp.s5p)
        self.assertEqual(int(m.sum()), M.N_OUTSIDE_20 * 7 * 7 * 6)
        s5p = self.inp.s5p
        fine = dict(s5p.FINE)
        pz = list(fine["pz"])
        pz[1] = 2.4          # the first column's tan20 x p_par_hi moves from 0.728 to 0.874: 0.85 drops out
        fine["pz"] = pz
        fake = types.SimpleNamespace(FINE=fine, fine_shape=s5p.fine_shape)
        with self.assertRaisesRegex(M.Stop, "C-SUPPORT"):
            M.outside_20(fake)

    def test_prediction_full_ties_to_prediction(self):
        U5 = M.five_rows(self.G, self.inp.s5p)
        for key in ("tune", "nuwro_ch"):
            g, Vg = M.prediction_full(self.G, self.inp, U5, key)
            self.assertEqual(Vg.shape, (5, 5))
            self.assertTrue(np.all(Vg[4, :4] > 0))      # the region-total cross term is carried
        real = self.G.prediction
        fake = types.SimpleNamespace(**{k: getattr(self.G, k) for k in dir(self.G) if not k.startswith("__")})
        fake.prediction = lambda inp, U, key: (lambda g, v: (g, v * (1 + 1e-9)))(*real(inp, U, key))
        with self.assertRaisesRegex(M.Stop, "C-PRED"):
            M.prediction_full(fake, self.inp, U5, "tune")

    def test_crep_wrong_sha_refused(self):
        with self.assertRaisesRegex(self.G.Stop, "C-IN C-REP"):
            self.G.check_crep(self.inp, REGCOV_DIR / "crep-2" / "crep.json", "0" * 64)


class TestMain(unittest.TestCase):
    def test_nonempty_out_refused(self):
        with tempfile.TemporaryDirectory() as t:
            (Path(t) / "x").write_text("x")
            rc = M.main(["--repo", str(REPO), "--fetched", str(FETCHED), "--crep", "c", "--prev", "p", "--out", t])
            self.assertEqual(rc, 2)

    def test_wrong_regcov_sha_stops_with_a_record(self):
        keep = M.load_regcov.__defaults__
        try:
            M.load_regcov.__defaults__ = (REGCOV_DIR / "regcov.py", "0" * 64)
            with tempfile.TemporaryDirectory() as t:
                out = Path(t) / "o"
                rc = M.main(["--repo", str(REPO), "--fetched", str(FETCHED), "--crep", "c", "--prev", "p",
                             "--out", str(out)])
                self.assertEqual(rc, 3)
                rec = json.loads((out / "shape.json").read_text())
                self.assertIn("C-IN regcov.py", rec["stop"])
                self.assertNotIn("shape", rec)
                self.assertTrue((out / "stdout.txt").read_text().startswith("REGSHAPE rc=3 STOP"))
        finally:
            M.load_regcov.__defaults__ = keep

    def test_regcov_stop_is_recorded(self):
        with tempfile.TemporaryDirectory() as t:
            out = Path(t) / "o"
            # The real records, so check_crep and C-PREV's read pass; the missing fetched dir then stops C-IN at
            # the central, before any data value is formed.
            rc = M.main(["--repo", str(REPO), "--fetched", str(Path(t) / "nofetch"),
                         "--crep", str(REGCOV_DIR / "crep-2" / "crep.json"),
                         "--prev", str(REGCOV_DIR / "regions-2" / "regions.json"), "--out", str(out)])
            self.assertEqual(rc, 3)
            self.assertIn("C-IN data_b-_j-.npz: missing", json.loads((out / "shape.json").read_text())["stop"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
