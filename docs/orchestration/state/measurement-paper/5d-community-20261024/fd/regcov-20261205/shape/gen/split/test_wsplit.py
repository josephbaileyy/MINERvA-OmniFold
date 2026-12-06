#!/usr/bin/env python3
"""Tests for wsplit.py. No test forms a data value: the readout, C-PREV5 and the controls run on synthetic inputs; the
real grid only for the sub-rows' cell counts and identities, and the real files only by their pins.

Run: REGCOV_REPO=<worktree> python3 -I test_wsplit.py      (WSPLIT_PATH=<copy> for the mutant receipt)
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
GEN = HERE.parent
REPO = Path(os.environ.get("REGCOV_REPO", HERE.parents[9])).resolve()
spec = importlib.util.spec_from_file_location("wsplit", os.environ.get("WSPLIT_PATH", HERE / "wsplit.py"))
W = importlib.util.module_from_spec(spec)
spec.loader.exec_module(W)
E = W.load_module("regen", GEN / "regen.py", W.REGEN_SHA)
R = E.load_module("regresp", GEN.parent / "resp" / "regresp.py", E.REGRESP_SHA)
M = R.load_module("regshape", GEN.parent / "regshape.py", R.REGSHAPE_SHA)
N = 40


def synthetic(seed=3, tune_scale=None, other=None):
    """Eleven rows in ORDER over N cells: (b) = cells 0-17, W bins of 6, E halves of 3, T everything."""
    rng = np.random.default_rng(seed)
    x = rng.uniform(1, 2, N)
    U = np.zeros((11, N))
    for j in range(3):
        U[1 + j, 6 * j:6 * j + 6] = 1               # W1, W2, W3
        U[4 + 2 * j, 6 * j:6 * j + 3] = 1           # WjE1
        U[5 + 2 * j, 6 * j + 3:6 * j + 6] = 1       # WjE2
    U[0] = U[1] + U[2] + U[3]
    U[10] = 1
    f = U @ x
    A = rng.normal(size=(N, 5)) * 0.01 * x[:, None]
    Cn = np.outer(0.014 * f, 0.014 * f)
    Vf = U @ (A @ A.T) @ U.T + Cn
    B = rng.normal(size=(N, 4)) * 0.01 * x[:, None]
    Vresp = U @ (B @ B.T) @ U.T
    wob = 1 + 0.25 * np.sin(np.arange(N) * 0.9)
    preds = {}
    for k, s in zip(E.PREDS, (0.9, 0.85, 0.95, 0.8, 0.7)):
        sc = (tune_scale if k == "tune" and tune_scale is not None else
              (other[k] if other and k in other else (np.full(N, s) if k == "tune" else s * wob)))
        preds[k] = (U @ (x * sc), (U * ((0.01 * x) ** 2)[None, :]) @ U.T)
    return U, x, f, Vf, Vresp, Cn, preds


def run2_from(f, Vc, tune):
    """A run-2-shaped record whose (b), (b1), (b2) values are computed here, independently of prev5."""
    g, Vg = tune
    regions = {}
    T = len(f) - 1
    for name, idx in (("b", [0]), ("b1", [1]), ("b2", [2, 3])):
        a = np.zeros(len(f))
        a[idx] = 1
        fr, gr = a @ f, a @ g
        r, rho = fr / f[T], gr / g[T]
        jr = a / f[T]
        jr[T] -= fr / f[T] ** 2
        jg = a / g[T]
        jg[T] -= gr / g[T] ** 2
        z = (r - rho) / math.sqrt(jr @ Vc @ jr + jg @ Vg @ jg)
        regions[name] = {"r": r, "contrasts": {"tune": {"f_over_g": fr / gr, "z_shape": z}}}
    return json.loads(json.dumps({"gen": {"regions": regions}}))


class TestRows(unittest.TestCase):
    def test_real_grid(self):
        G = M.load_regcov()
        inp = G.Inputs(REPO, GEN.parent.parent / "fetch" / "run-1" / "out-rcf.ugPCte" / "files")
        X = W.sub_rows(inp.s5p)
        self.assertEqual([int((r > 0).sum()) for r in X], [W.CELLS[k] for k in W.SUB])
        U9 = E.nine_rows(M.five_rows(G, inp.s5p), E.extra_rows(inp.s5p))
        U = W.eleven_rows(U9, X)
        self.assertEqual(U.shape, (11, 65856))
        np.testing.assert_array_equal(U[0], U9[1])
        fake = types.SimpleNamespace(AXES=inp.s5p.AXES, fine_shape=inp.s5p.fine_shape,
                                     fine_volume=inp.s5p.fine_volume, FINE=dict(inp.s5p.FINE))
        fake.FINE["eavail"] = [e for e in fake.FINE["eavail"] if e != 3.0]
        with self.assertRaisesRegex(W.Stop, "C-REGION"):
            W.sub_rows(fake)
        keep = dict(W.CELLS)
        try:
            W.CELLS["W3E2"] = 1569
            with self.assertRaisesRegex(W.Stop, "W3E2 has 1568 cells, expected 1569"):
                W.sub_rows(inp.s5p)
        finally:
            W.CELLS.clear()
            W.CELLS.update(keep)

    def test_identities(self):
        U, *_ = synthetic()
        U9 = np.zeros((9, N))
        U9[1], U9[4], U9[5], U9[8] = U[0], U[1], U[2] + U[3], U[10]
        np.testing.assert_array_equal(W.eleven_rows(U9, U[1:10]), U)
        for j, msg in ((1, r"W1\+W2\+W3=\(b\)"), (4, r"W1E1\+W1E2=W1"), (8, r"W3E1\+W3E2=W3")):
            X = U[1:10].copy()
            X[j - 1, 0 if j < 4 else (0 if j == 4 else 12)] = 0
            with self.assertRaisesRegex(W.Stop, msg):
                W.eleven_rows(U9, X)
        moved = U9.copy()                   # regen's (b1)/(b2) differ from W1 and W2 + W3 while (b) still holds
        moved[4, 0], moved[5, 0] = 0, 1
        with self.assertRaisesRegex(W.Stop, r"'W1=\(b1\)', 'W2\+W3=\(b2\)'"):
            W.eleven_rows(moved, U[1:10])
        big = U9.copy()
        big[8, 0] = 0.5
        with self.assertRaisesRegex(W.Stop, "exceeds T"):
            W.eleven_rows(big, U[1:10])


class TestReadout(unittest.TestCase):
    def test_formulas(self):
        U, x, f, Vf, Vresp, Cn, preds = synthetic(tune_scale=0.9 * (1 + 0.1 * np.cos(np.arange(N) * 1.3)))
        Vc = Vf + Vresp
        out = W.readout(M, f, Vc, preds, dict(E.LABELS))
        for i, name in enumerate(W.SUB):
            row = out["rows"][name]
            s = f[1 + i] / f[0]
            a = np.zeros(11)
            a[1 + i], a[0] = 1 / f[0], -f[1 + i] / f[0] ** 2
            vs = a @ Vc @ a
            self.assertAlmostEqual(row["share_of_b"] / s, 1, places=13)
            self.assertAlmostEqual(row["rel_sigma_share_of_b"] / (math.sqrt(vs) / s), 1, places=10)
            for k in E.PREDS:
                g, Vg = preds[k]
                sg = g[1 + i] / g[0]
                ag = np.zeros(11)
                ag[1 + i], ag[0] = 1 / g[0], -g[1 + i] / g[0] ** 2
                vg = ag @ Vg @ ag
                c = row["contrasts"][k]
                kappa = (f[1 + i] / g[1 + i]) / (f[0] / g[0])
                self.assertAlmostEqual(c["kappa"] / kappa, 1, places=12)
                self.assertAlmostEqual(c["sigma_kappa"] / (kappa * math.sqrt(vs / s ** 2 + vg / sg ** 2)), 1, places=9)
                z = (s - sg) / math.sqrt(vs + vg)
                self.assertGreater(abs(z), 1e-6)
                self.assertAlmostEqual(c["z_within"] / z, 1, places=9)
                self.assertAlmostEqual(c["f_over_g"], f[1 + i] / g[1 + i], places=12)
                self.assertEqual(c["label"], E.LABELS[k])
        self.assertAlmostEqual(out["f_over_g_b"]["tune"], f[0] / preds["tune"][0][0], places=12)
        self.assertIn("charm hadrons left undecayed", out["rows"]["W2"]["contrasts"]["gib"]["label"])

    def test_flat_tune_gives_kappa_one(self):
        U, x, f, Vf, Vresp, Cn, preds = synthetic()
        out = W.readout(M, f, Vf + Vresp, preds, dict(E.LABELS))
        for name in W.SUB:
            self.assertAlmostEqual(out["rows"][name]["contrasts"]["tune"]["kappa"], 1, places=12)
            self.assertNotAlmostEqual(out["rows"][name]["contrasts"]["nuh"]["kappa"], 1, places=3)


class TestPrev5AndAssemble(unittest.TestCase):
    def setUp(self):
        tune = np.full(N, 0.9)
        tune[0:6] = 0.8
        self.U, x, self.f, self.Vf, self.Vresp, self.Cn, self.preds = synthetic(tune_scale=tune)
        self.run2 = run2_from(self.f, self.Vf + self.Vresp, self.preds["tune"])

    def go(self, run2=None, Cn=None):
        return W.assemble(M, self.f, self.Vf, self.Vresp, self.Cn if Cn is None else Cn, self.preds,
                          self.run2 if run2 is None else run2, dict(E.LABELS), "caveat")

    def test_success(self):
        out = self.go()
        self.assertIn("(b2) = W2 + W3", out["c_prev5"]["compared"])
        self.assertEqual(out["psd"]["rank_at_most"], 7)
        self.assertLessEqual(out["psd"]["rank_rel_1e-12"], 7)
        self.assertEqual(out["psd_shares_of_b"]["rank_at_most"], 5)
        self.assertLessEqual(out["psd_shares_of_b"]["rank_rel_1e-12"], 5)
        self.assertLess(out["c_norm_max_left"], 1e-12)
        self.assertEqual(out["split_information_beyond_tune_prior"], "UNVERIFIED")
        self.assertIn("FIRST LOOK ONLY", out["first_look"])
        self.assertNotIn("wording_class", json.dumps(out))
        _, Vs = W.within_b(M, self.f, self.Vf + self.Vresp)
        np.testing.assert_array_equal(np.asarray(out["V_share_of_b"]), Vs)

    def test_prev5_perturbed(self):
        for R_, k in (("b", "r"), ("b1", "f_over_g"), ("b2", "z_shape")):
            r2 = json.loads(json.dumps(self.run2))
            node = r2["gen"]["regions"][R_]
            if k == "r":
                node["r"] *= 1 + 1e-9
            else:
                node["contrasts"]["tune"][k] *= 1 + 1e-9
            with self.assertRaisesRegex(W.Stop, f"C-PREV5.*{R_}\\.{k}"):
                self.go(run2=r2)

    def test_norm_wiring(self):
        with self.assertRaisesRegex(M.Stop, "C-NORM"):
            self.go(Cn=np.diag(np.diag(self.Cn)))

    def test_resp_is_added(self):
        a = self.go()
        b = W.assemble(M, self.f, self.Vf, 0 * self.Vresp, self.Cn, self.preds,
                       run2_from(self.f, self.Vf, self.preds["tune"]), dict(E.LABELS), "caveat")
        self.assertNotEqual(a["rows"]["W1"]["rel_sigma_share_of_b"], b["rows"]["W1"]["rel_sigma_share_of_b"])


class TestMain(unittest.TestCase):
    def test_pins(self):
        self.assertEqual(W.sha256_file(GEN / "regen.py"), W.REGEN_SHA)
        self.assertEqual(W.sha256_file(GEN / "run-2" / "gen.json"), W.RUN2_SHA)

    def test_nonempty_out(self):
        with tempfile.TemporaryDirectory() as t:
            (Path(t) / "x").write_text("x")
            args = sum([[f"--{k}", "z"] for k in ("repo", "fetched", "crep", "prev", "run2")], []) + ["--out", t]
            self.assertEqual(W.main(args), 2)

    def test_own_stop_recorded(self):
        keep = W.REGEN_SHA
        try:
            W.REGEN_SHA = "0" * 64
            with tempfile.TemporaryDirectory() as t:
                out = Path(t) / "o"
                args = sum([[f"--{k}", "z"] for k in ("repo", "fetched", "crep", "prev", "run2")], [])
                self.assertEqual(W.main(args + ["--out", str(out)]), 3)
                self.assertIn("C-IN regen", json.loads((out / "wsplit.json").read_text())["stop"])
        finally:
            W.REGEN_SHA = keep


if __name__ == "__main__":
    unittest.main(verbosity=2)
