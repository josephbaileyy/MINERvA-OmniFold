#!/usr/bin/env python3
"""Tests for regen.py. No test forms a data region value: the readout, C-PREV3 and the loader are exercised on
synthetic inputs; the real grid only for the added rows' cell counts, and the real files only by their pins.

Run: REGCOV_REPO=<worktree> python3 -I test_regen.py      (REGEN_PATH=<copy> for the mutant receipt)
"""
from __future__ import annotations

import hashlib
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
SHAPE = HERE.parent
REPO = Path(os.environ.get("REGCOV_REPO", HERE.parents[8])).resolve()
spec = importlib.util.spec_from_file_location("regen", os.environ.get("REGEN_PATH", HERE / "regen.py"))
E = importlib.util.module_from_spec(spec)
spec.loader.exec_module(E)
R = E.load_module("regresp", SHAPE / "resp" / "regresp.py", E.REGRESP_SHA)
M = R.load_module("regshape", SHAPE / "regshape.py", R.REGSHAPE_SHA)


def synthetic(seed=7, scales=None):
    """Nine rows in ORDER with (a)=(a1)+(a2), (b)=(b1)+(b2), controls disjoint from (a), every row inside T."""
    rng = np.random.default_rng(seed)
    n = 60
    x = rng.uniform(1, 2, n)
    U = np.zeros((9, n))
    U[2, 0:8] = 1           # a1
    U[3, 8:20] = 1          # a2
    U[0] = U[2] + U[3]      # a
    U[4, 25:30] = 1         # b1
    U[5, 30:38] = 1         # b2
    U[1] = U[4] + U[5]      # b
    U[6, 40:46] = 1         # c1
    U[7, 46:52] = 1         # c2
    U[8] = 1                # T
    f = U @ x
    A = rng.normal(size=(n, 5)) * 0.01 * x[:, None]
    Vf = U @ (A @ A.T) @ U.T + np.outer(0.014 * f, 0.014 * f)
    B = rng.normal(size=(n, 4)) * 0.01 * x[:, None]
    Vresp = U @ (B @ B.T) @ U.T
    scales = scales or {}
    preds = {}
    for k, s in zip(E.PREDS, (0.9, 0.85, 0.95, 0.8, 0.7)):
        sc = scales.get(k, np.full(n, s))
        preds[k] = ((U @ (x * sc)), (U * ((0.01 * x) ** 2)[None, :]) @ U.T)
    return U, x, f, Vf, Vresp, preds


class TestReadout(unittest.TestCase):
    def test_formulas_and_classes(self):
        tune = np.full(60, 0.9)
        tune[25:30] = 0.6                   # Tune v1 low in (b1): its share is above the model's
        U, x, f, Vf, Vresp, preds = synthetic(scales={"tune": tune})
        Vc = Vf + Vresp
        out = E.readout(M, f, Vc, preds)
        J = M.jacobian(f)
        Vr = M.propagate(J, Vc)
        for i, reg in enumerate(E.ORDER[:-1]):
            row = out["regions"][reg]
            r = f[i] / f[-1]
            for k in E.PREDS:
                g, Vg = preds[k]
                c = row["contrasts"][k]
                rho = g[i] / g[-1]
                vrho = M.propagate(M.jacobian(g), Vg)[i, i]
                self.assertAlmostEqual(c["z_raw"] / ((f[i] - g[i]) / math.sqrt(Vc[i, i] + Vg[i, i])), 1, places=12)
                zs = (r - rho) / math.sqrt(Vr[i, i] + vrho)
                if abs(zs) > 1e-9:
                    self.assertAlmostEqual(c["z_shape"] / zs, 1, places=10)
                D = r / rho
                self.assertAlmostEqual(c["sigma_double_ratio"] / (D * math.sqrt(Vr[i, i] / r ** 2 + vrho / rho ** 2)),
                                       1, places=12)
                self.assertEqual(c["label"], E.LABELS[k])
            if reg in E.CONTEXT:
                self.assertEqual(row["wording_class"], "CONTEXT-ONLY")
            else:
                self.assertEqual(row["wording_class"], M.wording_class(row["contrasts"]["tune"]["z_shape"]))
            gm, gc = preds["gmec"][0], preds["gcv"][0]
            self.assertAlmostEqual(row["valencia_mec"]["g_mec_minus_g_cv"], gm[i] - gc[i], places=12)
            self.assertAlmostEqual(row["valencia_mec"]["sigma_mc"],
                                   math.sqrt(preds["gmec"][1][i, i] + preds["gcv"][1][i, i]), places=14)
        self.assertEqual(out["regions"]["b1"]["wording_class"], "SHARE-ABOVE-MODEL")
        self.assertIn("support-limited", out["regions"]["b"]["contrasts"]["gib"]["label"])
        self.assertIn("analysis convention", out["regions"]["b"]["contrasts"]["nuh"]["label"])
        sr = np.sqrt(np.diag(Vr))
        self.assertAlmostEqual(out["corr_share_b1_b2"], Vr[4, 5] / (sr[4] * sr[5]), places=12)
        self.assertAlmostEqual(out["totals"]["tune"]["f_T_over_g_T"], f[-1] / preds["tune"][0][-1], places=12)

    def test_context_region_never_classed(self):
        tune = np.full(60, 0.9)
        tune[40:46] = 0.3                   # a huge contrast in (c1) must still be context only
        U, x, f, Vf, Vresp, preds = synthetic(scales={"tune": tune})
        out = E.readout(M, f, Vf + Vresp, preds)
        self.assertGreater(out["regions"]["c1"]["contrasts"]["tune"]["z_shape"], 2)
        self.assertEqual(out["regions"]["c1"]["wording_class"], "CONTEXT-ONLY")


class TestRows(unittest.TestCase):
    def test_nine_rows_checks(self):
        U, *_ = synthetic()
        U5 = U[[0, 1, 2, 3, 8]]
        np.testing.assert_array_equal(E.nine_rows(U5, U[4:8]), U)
        bad = U[4:8].copy()
        bad[0, 25] = 0
        with self.assertRaisesRegex(E.Stop, r"\(b1\) \+ \(b2\)"):
            E.nine_rows(U5, bad)
        big = U[4:8].copy()
        big[2, 40] = 2.0
        with self.assertRaisesRegex(E.Stop, "exceeds T"):
            E.nine_rows(U5, big)

    def test_extra_rows_on_the_real_grid(self):
        G = M.load_regcov()
        inp = G.Inputs(REPO, SHAPE.parent / "fetch" / "run-1" / "out-rcf.ugPCte" / "files")
        X = E.extra_rows(inp.s5p)
        self.assertEqual([int((r > 0).sum()) for r in X], [3136, 6272, 4032, 4032])
        U = E.nine_rows(M.five_rows(G, inp.s5p), X)
        self.assertEqual(U.shape, (9, 65856))
        fake = types.SimpleNamespace(AXES=inp.s5p.AXES, fine_shape=inp.s5p.fine_shape,
                                     fine_volume=inp.s5p.fine_volume, FINE=dict(inp.s5p.FINE))
        fake.FINE["W"] = [w for w in fake.FINE["W"] if w != 2.2]
        with self.assertRaisesRegex(E.Stop, "C-REGION"):
            E.extra_rows(fake)
        keep = dict(E.EXTRA_CELLS)
        try:                                 # a wrong literal count must stop, whatever the selectors give
            E.EXTRA_CELLS["c2"] = 4033
            with self.assertRaisesRegex(E.Stop, "C-REGION: c2 has 4032 cells, expected 4033"):
                E.extra_rows(inp.s5p)
        finally:
            E.EXTRA_CELLS.clear()
            E.EXTRA_CELLS.update(keep)


class TestLoader(unittest.TestCase):
    def write(self, d, **arrays):
        p = Path(d) / "h.npz"
        base = {"shape": np.array([2, 3], np.int64), "xsec_flat": np.ones(6), "sumw2_flat": np.full(6, 0.1)}
        base.update(arrays)
        np.savez(p, **{k: v for k, v in base.items() if v is not None})
        return p, hashlib.sha256(p.read_bytes()).hexdigest()

    def test_accepts_and_refuses(self):
        with tempfile.TemporaryDirectory() as d:
            p, s = self.write(d)
            x, s2 = E.load_harmonized(p, s, 6, (2, 3))
            self.assertEqual(x.shape, (6,))
            with self.assertRaisesRegex(E.Stop, "C-IN harmonized"):
                E.load_harmonized(p, "0" * 64, 6, (2, 3))
        cases = {"shape field": {"shape": np.array([2.0, 3.0])}, "lengths": {"xsec_flat": np.ones(5)},
                 "non-finite": {"xsec_flat": np.array([1, 1, np.nan, 1, 1, 1.0])},
                 "negative sumw2": {"sumw2_flat": np.array([0.1, -0.1, 0.1, 0.1, 0.1, 0.1])},
                 "has no sumw2_flat": {"sumw2_flat": None}}
        for msg, arr in cases.items():
            with tempfile.TemporaryDirectory() as d:
                p, s = self.write(d, **arr)
                with self.assertRaisesRegex(E.Stop, "C-PRED-H"):
                    E.load_harmonized(p, s, 6, (2, 3))
        with tempfile.TemporaryDirectory() as d:
            p, s = self.write(d, shape=np.array([2, 4], np.int64))
            with self.assertRaisesRegex(E.Stop, "not the fine grid"):
                E.load_harmonized(p, s, 6, (2, 3))

    def test_total_must_be_positive(self):
        U = np.vstack([np.eye(3)[:2], np.ones(3)])
        with self.assertRaisesRegex(E.Stop, "g_T"):
            E.pred_moments(U, np.zeros(3), np.zeros(3), "x")

    def test_pins_are_the_committed_files(self):
        for k, (rel, want) in E.HARMONIZED.items():
            self.assertEqual(E.sha256_file(REPO / rel), want, k)
        self.assertEqual(E.sha256_file(SHAPE / "resp" / "run-1" / "resp.json"), E.V13_SHA)
        self.assertEqual(E.sha256_file(SHAPE / "run-1" / "shape.json"), E.V12_SHA)


class TestPrev3(unittest.TestCase):
    def records(self, f, Vf, Vresp, preds):
        rows = list(E.V13_ROWS)
        J5 = M.jacobian(f[rows])
        Vr_c = M.propagate(J5, Vf[np.ix_(rows, rows)] + Vresp[np.ix_(rows, rows)])
        g, Vg = preds["tune"]
        gg, VV = g[rows], Vg[np.ix_(rows, rows)]
        regions = {}
        for i, reg in enumerate(("a", "b", "a1", "a2")):
            r, rho = f[rows][i] / f[rows][4], gg[i] / gg[4]
            regions[reg] = {"r": r, "z_shape_combined_tune":
                            (r - rho) / math.sqrt(Vr_c[i, i] + M.propagate(M.jacobian(gg), VV)[i, i])}
        v12 = {"shape": {"V5": Vf[np.ix_(rows, rows)].tolist()}}
        v13 = {"resp": {"V_resp5": Vresp[np.ix_(rows, rows)].tolist(), "V_r_combined": Vr_c.tolist(),
                        "regions": regions}}
        return json.loads(json.dumps(v12)), json.loads(json.dumps(v13))

    def test_reproduced_and_perturbed(self):
        tune = np.full(60, 0.9)
        tune[0:20] = 0.8
        U, x, f, Vf, Vresp, preds = synthetic(scales={"tune": tune})
        v12, v13 = self.records(f, Vf, Vresp, preds)
        self.assertIn("compared", E.prev3(M, f, Vf, Vresp, preds, v12, v13))
        perturb = [(lambda a, b: a["shape"]["V5"][0].__setitem__(0, a["shape"]["V5"][0][0] * (1 + 1e-9)), "V5"),
                   (lambda a, b: b["resp"]["V_resp5"][1].__setitem__(1, b["resp"]["V_resp5"][1][1] * (1 + 1e-9)),
                    "V_resp5"),
                   (lambda a, b: b["resp"]["V_r_combined"][2].__setitem__(2, b["resp"]["V_r_combined"][2][2] * (1 + 1e-9)),
                    "V_r_combined"),
                   (lambda a, b: b["resp"]["regions"]["b"].__setitem__("r", b["resp"]["regions"]["b"]["r"] + 1e-9),
                    "b.r"),
                   (lambda a, b: b["resp"]["regions"]["a"].__setitem__(
                       "z_shape_combined_tune", b["resp"]["regions"]["a"]["z_shape_combined_tune"] + 1e-9),
                    "a.z_shape_combined_tune")]
        for fn, what in perturb:
            a, b = json.loads(json.dumps(v12)), json.loads(json.dumps(v13))
            fn(a, b)
            with self.assertRaisesRegex(E.Stop, "C-PREV3.*" + what.replace(".", r"\.")):
                E.prev3(M, f, Vf, Vresp, preds, a, b)


class TestMain(unittest.TestCase):
    def test_nonempty_out(self):
        with tempfile.TemporaryDirectory() as t:
            (Path(t) / "x").write_text("x")
            args = sum([[f"--{k}", "z"] for k in ("repo", "fetched", "crep", "prev", "v12", "v13")], []) + ["--out", t]
            self.assertEqual(E.main(args), 2)

    def test_own_stop_recorded(self):
        keep = E.REGRESP_SHA
        try:
            E.REGRESP_SHA = "0" * 64
            with tempfile.TemporaryDirectory() as t:
                out = Path(t) / "o"
                args = sum([[f"--{k}", "z"] for k in ("repo", "fetched", "crep", "prev", "v12", "v13")], [])
                self.assertEqual(E.main(args + ["--out", str(out)]), 3)
                self.assertIn("C-IN regresp", json.loads((out / "gen.json").read_text())["stop"])
        finally:
            E.REGRESP_SHA = keep

    def test_imported_module_stop_recorded(self):
        with tempfile.TemporaryDirectory() as t:
            out = Path(t) / "o"
            rc = E.main(["--repo", str(REPO), "--fetched", str(SHAPE.parent / "fetch/run-1/out-rcf.ugPCte/files"),
                         "--crep", str(SHAPE.parent / "crep-2/crep.json"),
                         "--prev", str(SHAPE.parent / "regions-2/regions.json"),
                         "--v12", str(Path(t) / "missing.json"), "--v13", "z", "--out", str(out)])
            self.assertEqual(rc, 3)
            self.assertIn("C-IN v1.2 run-1: missing", json.loads((out / "gen.json").read_text())["stop"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
