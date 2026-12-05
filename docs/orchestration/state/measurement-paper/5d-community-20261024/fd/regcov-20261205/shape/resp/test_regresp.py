#!/usr/bin/env python3
"""Tests for regresp.py. No test forms a data region value or share: the response propagation, the controls and the
wording are exercised on synthetic inputs; the real products only through C-REP-RESP on the 16 committed cells
(which reproduces numbers cresp.json already records) and the pins.

Run: REGCOV_REPO=<worktree> python3 -I test_regresp.py      (REGRESP_PATH=<copy> for the mutant receipt)
"""
from __future__ import annotations

import importlib.util
import json
import math
import os
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
SHAPE = HERE.parent
REPO = Path(os.environ.get("REGCOV_REPO", HERE.parents[8])).resolve()
spec = importlib.util.spec_from_file_location("regresp", os.environ.get("REGRESP_PATH", HERE / "regresp.py"))
R = importlib.util.module_from_spec(spec)
spec.loader.exec_module(R)
M = R.load_module("regshape", SHAPE / "regshape.py", R.REGSHAPE_SHA)


def synthetic(seed=3, tune_scale=None):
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
    A = rng.normal(size=(n, 4)) * 0.01 * x[:, None]
    V5 = U @ (A @ A.T) @ U.T + np.outer(0.014 * f5, 0.014 * f5)
    preds = {}
    for key, s in (("tune", 0.9 if tune_scale is None else tune_scale), ("nuwro_ch", 0.8)):
        g = U @ (x * s)
        preds[key] = (g, (U * ((0.01 * x) ** 2)[None, :]) @ U.T)
    products = {"zero": x}
    for s in R.PRIMARY + R.BESIDE:
        k = rng.normal(size=n) * 0.02
        products[f"{s}_p1"] = x * (1 + k)
        products[f"{s}_m1"] = x * (1 - k)
    return U, x, f5, V5, preds, products


def base_for(f5, V5, preds):
    groups = {"stat": V5, "normalization": np.zeros_like(V5)}
    return M.assemble(f5, V5, groups, preds, tuple(groups))


class TestPropagation(unittest.TestCase):
    def test_shifts_and_blocks(self):
        U, x, f5, V5, preds, P = synthetic()
        d = R.species_shifts(U, P)
        for s in R.PRIMARY + R.BESIDE:
            np.testing.assert_allclose(d[s], U @ (P[f"{s}_p1"] - P[f"{s}_m1"]) / 2)
        C = R.blocks(d)
        np.testing.assert_allclose(C["V_resp"], sum(np.outer(d[s], d[s]) for s in R.PRIMARY))
        self.assertFalse(np.allclose(C["V_resp"], C["V_resp"] + np.outer(d["xtalk"], d["xtalk"])))  # xtalk not summed
        self.assertEqual(R.rank_check(C)["V_resp"], 4)

    def test_rank_refusals(self):
        C = {s: np.eye(5) * 0 for s in R.PRIMARY + R.BESIDE}
        C["proton"] = np.diag([1.0, 1.0, 0, 0, 0])
        C["V_resp"] = C["proton"]
        with self.assertRaisesRegex(R.Stop, "C-RANK: proton"):
            R.rank_check(C)
        C = {s: np.outer(v, v) for s, v in zip(R.PRIMARY + R.BESIDE, np.eye(5))}
        C["V_resp"] = np.eye(5)
        with self.assertRaisesRegex(R.Stop, "C-RANK: V_resp"):
            R.rank_check(C)

    def test_combined_contrast(self):
        tune = np.full(40, 0.9)
        tune[25:33] = 0.8                  # a non-uniform Tune v1, so every z and D is away from 0 and 1
        U, x, f5, V5, preds, P = synthetic(tune_scale=tune)
        base = base_for(f5, V5, preds)
        d5 = R.species_shifts(U, P)
        out = R.combine(M, f5, V5, preds, d5, base)
        J = M.jacobian(f5)
        Vr = M.propagate(J, V5)
        Vrr = M.propagate(J, R.blocks(d5)["V_resp"])
        for i, reg in enumerate(M.SHAPE_REGIONS):
            row = out["regions"][reg]
            self.assertAlmostEqual(row["sigma_r_resp"] ** 2 / Vrr[i, i], 1, places=12)
            self.assertAlmostEqual(row["sigma_r_combined"] ** 2 / (Vr[i, i] + Vrr[i, i]), 1, places=12)
            g, Vg = preds["tune"]
            rho = g[i] / g[4]
            vrho = M.propagate(M.jacobian(g), Vg)[i, i]
            r = f5[i] / f5[4]
            z = (r - rho) / math.sqrt(Vr[i, i] + Vrr[i, i] + vrho)
            self.assertNotEqual(z, 0.0)
            self.assertAlmostEqual(row["z_shape_combined_tune"] / z, 1, places=12)
            D = r / rho
            self.assertAlmostEqual(row["sigma_double_ratio_combined_tune"] /
                                   (D * math.sqrt((Vr[i, i] + Vrr[i, i]) / r ** 2 + vrho / rho ** 2)), 1, places=12)
            for s in R.PRIMARY:
                self.assertAlmostEqual(row["species_share_shift_rel"][s], (J @ d5[s])[i] / r, places=12)
            self.assertEqual(row["wording_class"], M.wording_class(row["z_shape_combined_tune"]))
            self.assertEqual(row["class_changed_by_response"], row["wording_class"] != row["wording_class_field_v12"])
        self.assertAlmostEqual(out["total"]["rel_sigma_resp"], math.sqrt(R.blocks(d5)["V_resp"][4, 4]) / f5[4])

    def test_common_scale_response_cancels_in_shares(self):
        U, x, f5, V5, preds, P = synthetic()
        for s in R.PRIMARY + R.BESIDE:   # every species a pure common scale: no share moves
            P[f"{s}_p1"], P[f"{s}_m1"] = x * 1.03, x * 0.97
        out = R.combine(M, f5, V5, preds, R.species_shifts(U, P), base_for(f5, V5, preds))
        for reg in M.SHAPE_REGIONS:
            # rounding only: against 3% shifts on every species, a share sigma below 1e-7 of the share is zero
            self.assertLess(out["regions"][reg]["sigma_r_resp"], 1e-7 * out["regions"][reg]["r"])
        self.assertAlmostEqual(out["total"]["rel_sigma_resp"], 0.03 * 2, places=12)   # four species of 3% in quadrature

    def test_class_from_combined_and_change_flag(self):
        up = np.full(40, 0.9)
        up[:20] = 0.85                     # Tune v1 slightly low in (a): field z above 2, response pulls it under
        U, x, f5, V5, preds, P = synthetic(tune_scale=up)
        for s in R.PRIMARY:                # a large differential response in (a)
            k = np.zeros(40)
            k[:20] = 0.06
            P[f"{s}_p1"], P[f"{s}_m1"] = x * (1 + k), x * (1 - k)
        base = base_for(f5, V5, preds)
        out = R.combine(M, f5, V5, preds, R.species_shifts(U, P), base)
        row = out["regions"]["a"]
        self.assertGreaterEqual(base["regions"]["a"]["z_shape_tune"], 2)
        self.assertLess(row["z_shape_combined_tune"], 2)
        self.assertEqual(row["wording_class"], "CONSISTENT-WITH-NORMALIZATION")
        self.assertEqual(row["wording_class_field_v12"], "SHARE-ABOVE-MODEL")
        self.assertTrue(row["class_changed_by_response"])


class TestControls(unittest.TestCase):
    def test_crep_resp(self):
        rng = np.random.default_rng(5)
        f16 = rng.uniform(1, 2, 16)
        d = {s: rng.normal(size=16) * 0.02 for s in R.PRIMARY + R.BESIDE}
        C = R.blocks(d)
        rec = {f"C_resp_{s}": (np.abs(d[s]) / f16).tolist() for s in R.PRIMARY + R.BESIDE}
        rec["C_resp"] = (np.sqrt(np.diag(C["V_resp"])) / f16).tolist()
        self.assertLessEqual(max(R.crep_resp(C, f16, rec)["max_rel_dev"].values()), 1e-12)
        for key in ("C_resp_meson", "C_resp_xtalk", "C_resp"):
            bad = json.loads(json.dumps(rec))
            bad[key][7] *= 1 + 1e-8
            with self.assertRaisesRegex(R.Stop, "C-REP-RESP"):
                R.crep_resp(C, f16, bad)

    def test_prev2(self):
        U, x, f5, V5, preds, P = synthetic()
        base = base_for(f5, V5, preds)
        v12 = {"shape": json.loads(json.dumps({k: base[k] for k in ("V5", "V_r", "total", "regions")}))}
        self.assertIn("compared", R.prev2(M, v12, base))
        for path in (("V5",), ("total", "f_T"), ("regions", "b", "z_shape_tune"), ("regions", "a1", "rho_nuwro_ch")):
            bad = json.loads(json.dumps(v12))
            node = bad["shape"]
            for k in path[:-1]:
                node = node[k]
            if isinstance(node[path[-1]], list):
                node[path[-1]][0][0] *= 1 + 1e-9
            else:   # additive: a synthetic z can be exactly 0
                node[path[-1]] += 1e-9 * max(1.0, abs(node[path[-1]]))
            with self.assertRaisesRegex(R.Stop, "C-PREV2"):
                R.prev2(M, bad, base)
        bad = json.loads(json.dumps(v12))
        bad["shape"]["regions"]["a"]["wording_class"] = "SHARE-BELOW-MODEL"
        with self.assertRaisesRegex(R.Stop, "C-PREV2.*wording_class"):
            R.prev2(M, bad, base)

    def test_caveat(self):
        c = R.caveat(M.CAVEAT)
        self.assertIn("energy-response term (four species) added", c)
        self.assertIn("prior-shape", c)
        with self.assertRaisesRegex(R.Stop, "CAVEAT"):
            R.caveat("something else")


class TestPinned(unittest.TestCase):
    def test_module_pins(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "m.py"
            p.write_bytes((SHAPE / "regshape.py").read_bytes() + b"\n")
            with self.assertRaisesRegex(R.Stop, "C-IN"):
                R.load_module("regshape", p, R.REGSHAPE_SHA)
        self.assertEqual(R.sha256_file(REPO / "nd-unfolding" / "build_cresp.py"), R.BUILD_CRESP_SHA)
        self.assertEqual(R.sha256_file(REPO / R.CRESP_JSON), R.CRESP_JSON_SHA)
        self.assertEqual(R.sha256_file(SHAPE / "run-1" / "shape.json"), R.V12_SHA)

    def test_crep_resp_on_the_committed_cells(self):
        """C-REP-RESP on the real products: the 16 cells reproduce cresp.json (already recorded numbers)."""
        G = M.load_regcov()
        inp = G.Inputs(REPO, SHAPE.parent / "fetch" / "run-1" / "out-rcf.ugPCte" / "files")
        bc = R.load_module("build_cresp", REPO / "nd-unfolding" / "build_cresp.py", R.BUILD_CRESP_SHA)
        P = {v: bc.load_product(bc.product_path(REPO / R.PRODUCTS_DIR, v), v)
             for v in tuple(f"{s}_{e}" for s in R.PRIMARY + R.BESIDE for e in ("m1", "p1"))}
        s1a = inp.s1a
        U16 = s1a.functional_matrix(s1a.fine_map(inp.p["H2"]))
        f16 = np.asarray(json.loads(inp.p["DP"].read_text())["f"], float)
        rec = M.read_pinned_json(REPO / R.CRESP_JSON, R.CRESP_JSON_SHA, "cresp.json")["relative_sigma"]
        ok = R.crep_resp(R.blocks(R.species_shifts(U16, P)), f16, rec)
        self.assertLessEqual(max(ok["max_rel_dev"].values()), R.REL_CREP)


class TestMain(unittest.TestCase):
    def test_own_stop_is_recorded(self):
        keep = R.REGSHAPE_SHA
        try:
            R.REGSHAPE_SHA = "0" * 64       # regresp's own C-IN refusal, before regshape is imported
            with tempfile.TemporaryDirectory() as t:
                out = Path(t) / "o"
                rc = R.main(["--repo", str(REPO), "--fetched", "f", "--crep", "c", "--prev", "p", "--v12", "v",
                             "--out", str(out)])
                self.assertEqual(rc, 3)
                self.assertIn("C-IN regshape", json.loads((out / "resp.json").read_text())["stop"])
        finally:
            R.REGSHAPE_SHA = keep

    def test_nonempty_out(self):
        with tempfile.TemporaryDirectory() as t:
            (Path(t) / "x").write_text("x")
            self.assertEqual(R.main(["--repo", str(REPO), "--fetched", "f", "--crep", "c", "--prev", "p",
                                     "--v12", "v", "--out", t]), 2)

    def test_missing_v12_stops_with_a_record(self):
        with tempfile.TemporaryDirectory() as t:
            out = Path(t) / "o"
            rc = R.main(["--repo", str(REPO), "--fetched", str(SHAPE.parent / "fetch/run-1/out-rcf.ugPCte/files"),
                         "--crep", str(SHAPE.parent / "crep-2/crep.json"),
                         "--prev", str(SHAPE.parent / "regions-2/regions.json"),
                         "--v12", str(Path(t) / "missing.json"), "--out", str(out)])
            self.assertEqual(rc, 3)
            self.assertIn("C-IN v1.2 run-1: missing", json.loads((out / "resp.json").read_text())["stop"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
