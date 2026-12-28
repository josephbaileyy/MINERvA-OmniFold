#!/usr/bin/env python3
"""Tests of the starting-normalization test on made-up numbers.   python3 -I -B test_prior_norm.py"""
import copy
import csv
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE)]
import norm_read as nr  # noqa: E402
import norm_weights as nw  # noqa: E402
import omnifold_nn_core as onc  # noqa: E402
import s5c_unfold  # noqa: E402
import s5p_universe as su  # noqa: E402

EDGES = [np.array([0.0, 1.0, 2.0]), np.array([0.0, 1.0, 2.0, 3.0]), *[np.array([0.0, 1.0])] * 3]


def made_up(n=6000, seed=1):
    r = np.random.default_rng(seed)
    gen = np.column_stack([r.integers(0, 2, n) + 0.5, r.integers(0, 3, n) + 0.5, *[np.full(n, 0.5)] * 3]).astype(np.float32)
    pr = r.random(n) < 0.6
    reco = np.where(pr[:, None], gen, -9999.0).astype(np.float32)
    move = pr & (r.random(n) < 0.2)
    reco[move, 0] = 2.0 - reco[move, 0]
    w = r.uniform(0.5, 1.5, n)
    d = {"MCgen": gen, "MCreco": reco, "pass_reco": pr, "pass_truth": np.ones(n, bool), "w_truth": w, "w_reco": w * r.uniform(0.9, 1.1, n),
         "edges": EDGES, "flux": np.array([2.0, 3.0]), "data_pot": 10.0, "n_nucleons": 5.0}
    d["denom_nd"], _ = np.histogramdd(gen, bins=EDGES, weights=w * 1.0)
    meas = reco[pr][r.random(int(pr.sum())) < 0.7]
    d["measured"], d["measured_weights"] = meas, r.uniform(0.8, 1.6, len(meas)) * (1 + 0.3 * meas[:, 1])
    return d


class Exact:
    """A classifier and regressor that give each distinct point its exact weighted average: what an unlimited fit would learn."""

    def __init__(self, regress=False):
        self.regress = regress

    def set_params(self, **k):
        self.p = k

    def get_params(self):
        return getattr(self, "p", {})

    def fit(self, X, y, sample_weight=None):
        w = np.ones(len(y)) if sample_weight is None else sample_weight
        self.pts, i = np.unique(X, axis=0, return_inverse=True)
        self.v = np.bincount(i.ravel(), weights=w * y) / np.bincount(i.ravel(), weights=w)

    def predict(self, X):
        lut = {p.tobytes(): v for p, v in zip(self.pts, self.v)}
        return np.array([lut[p.tobytes()] for p in X])

    def predict_proba(self, X):
        p = self.predict(X)
        return np.column_stack([1 - p, p])


class Weights(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.addCleanup(self.t.cleanup)
        self.d, self.bkg = made_up(), np.random.default_rng(2).uniform(0, 1, 50)
        self.out = Path(self.t.name) / "w"

    def test_files_reach_the_unfold_through_the_real_reader(self):
        digests = nw.write_all(self.d, self.bkg, self.out)
        self.assertEqual(len(digests), 16)
        for tag, a in nw.SCALES.items():
            self.assertEqual(su.weight_keys(self.out, tag), ("wt", "wr", "denom_nd", "bkgw"))
            ui, ub, info = su.universe_inputs(self.d, {"bkg_w": self.bkg}, None, su.weights(self.out, tag), "Norm", tag[-1], None)
            self.assertTrue(np.array_equal(ub["bkg_w"], self.bkg))
            self.assertAlmostEqual(info["wt_over_cv_median"] / a, 1, delta=2e-5)
            self.assertAlmostEqual(info["denom_over_cv_total"] / a, 1, delta=2e-5)
            if tag == "Norm_0":
                for k in ("w_truth", "w_reco", "denom_nd"):
                    self.assertTrue(np.array_equal(ui[k], self.d[k]), k)
            elif tag != nw.NOISE_ARM:
                self.assertTrue(np.array_equal(ui["w_reco"], a * self.d["w_reco"]))

    def test_noise_is_small_and_keeps_the_completeness(self):
        s = nw.signal_weights(self.d, nw.NOISE_ARM)
        g = s["wt"] / self.d["w_truth"]
        self.assertLessEqual(np.abs(g - 1).max(), 1e-4 * (1 + 1e-9))
        self.assertGreater(np.abs(g - 1).max(), 0.9e-4)
        np.testing.assert_allclose(s["wr"] / self.d["w_reco"], g, rtol=1e-14)
        of, _ = np.histogramdd(self.d["MCgen"], bins=EDGES, weights=s["wt"])
        of0, _ = np.histogramdd(self.d["MCgen"], bins=EDGES, weights=self.d["w_truth"])
        np.testing.assert_allclose(of / s["denom_nd"], of0 / self.d["denom_nd"], rtol=1e-13)

    def test_refusals(self):
        nw.write_all(self.d, self.bkg, self.out)
        with self.assertRaises(FileExistsError):
            nw.write_all(self.d, self.bkg, self.out)
        for key, bad in (("w_truth", np.nan), ("w_reco", -1.0), ("denom_nd", np.inf)):
            d = copy.deepcopy(self.d)
            d[key].flat[0] = bad
            with self.assertRaises(SystemExit):
                nw.write_all(d, self.bkg, Path(self.t.name) / "x")
            self.assertFalse((Path(self.t.name) / "x").exists())
        f = Path(self.t.name) / "other.npz"
        f.write_bytes(b"x")
        with self.assertRaises(SystemExit):
            nw.main(["--npz", str(f), "--bkg", str(f), "--out", str(Path(self.t.name) / "y")])


class Algebra(unittest.TestCase):
    def test_the_scale_cancels_when_the_fits_are_exact(self):
        """The real loop and extraction (s5c_unfold.unfold), five iterations, with exact fits in place of the trees."""
        d = made_up()
        with mock.patch.object(onc, "make_estimators", lambda kind, n, seed=None: (Exact(), Exact(), Exact(True))):
            x = {t: s5c_unfold.unfold({**d, **{{"wt": "w_truth", "wr": "w_reco", "denom_nd": "denom_nd"}[k]: v for k, v in nw.signal_weights(d, t).items()}},
                                      "production", 42, 1, 5)[0] for t in nw.SCALES}
            wrong = s5c_unfold.unfold({**d, "w_reco": 1.25 * d["w_reco"]}, "production", 42, 1, 5)[0]
        self.assertGreater(x["Norm_0"].min(), 0)
        for t in ("Norm_1", "Norm_2"):
            np.testing.assert_allclose(x[t], x["Norm_0"], rtol=1e-11)
        self.assertGreater(np.abs(wrong / x["Norm_0"] - 1).max(), 0.1)     # scaling one of the weights alone doesn't cancel


class Reader(unittest.TestCase):
    def setUp(self):
        r = np.random.default_rng(3)
        self.n = 64
        self.L = np.zeros((16, self.n))
        self.L[np.arange(self.n) % 16, np.arange(self.n)] = r.uniform(1, 2, self.n)
        self.central = r.uniform(1, 2, self.n)
        self.f = self.L @ self.central
        self.C = np.diag((0.1 * self.f) ** 2) + 0.2 * np.outer(0.1 * self.f, 0.1 * self.f)
        self.weights = {"schema": nw.SCHEMA, "scales": dict(nw.SCALES), "npz_sha256": nw.NPZ_SHA256, "bkg_sha256": nw.BKG_SHA256,
                        "noise": {"arm": nw.NOISE_ARM, "size": nw.NOISE_SIZE, "seed": nw.NOISE_SEED},
                        "files": {f"{t}_{k}.npy": f"{t}{k}" for t in nw.SCALES for k in ("wt", "wr", "denom_nd", "bkgw")}}
        self.arms = {}
        for t, a in nw.SCALES.items():
            meta = {**nr.SETTINGS, "universe": t.replace("_", ":"), "code_sha256": {"a": "1"}, "estimator_params": [{"n": 1}],
                    "refinement": {"ran": True, "seconds": r.random()}, "bank_weight_sha256": {k: f"{t}{k}" for k in ("wt", "wr", "denom_nd", "bkgw")},
                    "universe_info": {"wt_over_cv_median": a, "denom_over_cv_total": a, "bkgw_over_cv_total": 1.0}}
            self.arms[t] = (self.central * (1 if t == "Norm_0" else 1 + 1e-4), meta)

    def run_controls(self):
        return nr.controls(self.arms, self.weights, self.central, self.L, self.f)

    def test_controls_pass_and_every_fault_is_caught(self):
        self.assertTrue(self.run_controls()["central_bitwise"])
        good = self.arms, self.weights, self.f

        def fault(change):
            self.arms, self.weights, self.f = copy.deepcopy(good)
            change()
            with self.assertRaises(nr.NoReading):
                self.run_controls()
        for k in nr.SETTINGS:
            fault(lambda: self.arms["Norm_2"][1].__setitem__(k, "other"))
            fault(lambda: self.arms["Norm_0"][1].pop(k))
        for k in nr.SHARED:
            fault(lambda: self.arms["Norm_1"][1].__setitem__(k, {"b": 2}))
        for k in ("wt_over_cv_median", "denom_over_cv_total", "bkgw_over_cv_total"):
            fault(lambda: self.arms["Norm_1"][1]["universe_info"].__setitem__(k, 1.1))
        for k in ("wt", "wr", "denom_nd", "bkgw"):
            fault(lambda: self.arms["Norm_3"][1]["bank_weight_sha256"].__setitem__(k, "other"))
        fault(lambda: self.arms.update(Norm_1=self.arms["Norm_2"]))
        fault(lambda: self.arms["Norm_0"][0].__setitem__(0, np.nextafter(self.central[0], 9)))
        fault(lambda: self.arms.update(Norm_1=(self.central, self.arms["Norm_1"][1])))
        fault(lambda: self.arms["Norm_1"][0].__setitem__(0, np.nan))
        fault(lambda: self.f.__setitem__(4, self.f[4] * (1 + 1e-9)))
        for k in ("schema", "scales", "npz_sha256", "bkg_sha256", "noise"):
            fault(lambda: self.weights.__setitem__(k, "other"))

    def shift(self, tag, cell, sigmas):
        x = self.central.copy()
        x[cell] += sigmas * np.sqrt(self.C[cell, cell]) / self.L[cell, cell]
        self.arms[tag] = (x, self.arms[tag][1])

    def test_the_limit_in_a_region_and_the_sign(self):
        for t in ("Norm_1", "Norm_2", "Norm_3"):
            self.arms[t] = (self.central, self.arms[t][1])
        self.shift("Norm_1", 5, -0.099)
        r = nr.read(self.arms, self.L, self.f, self.C)
        self.assertTrue(r["within_limit"])
        self.assertAlmostEqual(r["arms"]["Norm_1"]["change_over_sigma"][5], -0.099, places=9)
        self.assertIn("| R05 | -0.0990 | +0.0000 | +0.0000 |", nr.table(r))
        self.shift("Norm_2", 7, -0.101)
        r = nr.read(self.arms, self.L, self.f, self.C)
        self.assertFalse(r["within_limit"])
        self.assertEqual(r["outcome"], "the size is printed")

    def test_the_sum_alone_can_break_the_limit_and_the_noise_never_does(self):
        sig = np.sqrt(np.diag(self.C))
        x = self.central.copy()
        x[:16] += 0.09 * sig / self.L[np.arange(16), np.arange(16)]
        for t in ("Norm_1", "Norm_2", "Norm_3"):
            self.arms[t] = (self.central, self.arms[t][1])
        self.arms["Norm_3"] = (x, self.arms["Norm_3"][1])
        r = nr.read(self.arms, self.L, self.f, self.C)
        self.assertTrue(r["within_limit"])
        self.assertAlmostEqual(r["arms"]["Norm_3"]["change_over_sigma"][16], 0.09 * sig.sum() / np.sqrt(self.C.sum()), places=9)
        self.arms["Norm_1"] = self.arms["Norm_3"]
        r = nr.read(self.arms, self.L, self.f, self.C)
        self.assertLess(max(map(abs, r["arms"]["Norm_1"]["change_over_sigma"][:16])), 0.1)
        self.assertFalse(r["within_limit"])

    def test_whole_program(self):
        """main() on files: one reading with both uncertainties, of which the first decides; a second reading refused, a wrong or missing product refused,
        other central values in the second set refused, nothing written on a failure."""
        with tempfile.TemporaryDirectory() as t:
            t = Path(t)
            (t / "p").mkdir()
            for tag, (x, meta) in self.arms.items():
                np.savez_compressed(t / "p" / f"PN_{tag}.npz", xsec_flat=x, meta=json.dumps(meta))
            np.savez_compressed(t / "central.npz", xsec_flat=self.central, meta="{}")
            (t / "weights.json").write_text(json.dumps(self.weights))
            sig = np.sqrt(np.diag(self.C))
            cells = "cell,f_cm2_per_nucleon,sigma_cm2_per_nucleon\n" + "".join(f"{c},{f!r},{s!r}\n" for c, f, s in zip(nr.CELLS, map(float, self.f), map(float, sig)))
            b = io.StringIO()
            csv.writer(b, lineterminator="\n").writerows([["cell", *nr.CELLS], *[[c, *map(float, row)] for c, row in zip(nr.CELLS, self.C)]])
            (t / "cells.csv").write_text(cells)
            (t / "covariance.csv").write_text(b.getvalue())
            (t / "two").mkdir()
            (t / "two" / "cells.csv").write_text(cells + "\n")
            b = io.StringIO()
            csv.writer(b, lineterminator="\n").writerows([["cell", *nr.CELLS], *[[c, *map(float, row / 1e4)] for c, row in zip(nr.CELLS, self.C)]])
            (t / "two" / "covariance.csv").write_text(b.getvalue())                    # uncertainties 100 times smaller: the limit is broken there alone
            (t / "h2.json").write_text("{}")
            pins = {"CENTRAL_SHA256": "central.npz", "CELLS_SHA256": "cells.csv", "COVARIANCE_SHA256": "covariance.csv", "DEFINITION_SHA256": "h2.json",
                    "SECOND_CELLS_SHA256": "two/cells.csv", "SECOND_COVARIANCE_SHA256": "two/covariance.csv"}
            args = ["--products", t / "p", "--weights", t / "weights.json", nw.sha256(t / "weights.json"), "--central", t / "central.npz",
                    "--deposit", t, "--second", t / "two", "--definition", t / "h2.json", "--out"]
            args = list(map(str, args))
            with mock.patch.multiple(nr, **{k: nw.sha256(t / v) for k, v in pins.items()}), mock.patch.object(nr.sa, "fine_map", lambda p: None), \
                    mock.patch.object(nr.sa, "functional_matrix", lambda m: self.L), mock.patch("builtins.print"):
                self.assertEqual(nr.main([*args, str(t / "r.json")]), 0)
                got = json.loads((t / "r.json").read_text())
                self.assertTrue(got["within_limit"])
                self.assertFalse(got["without_scaling"]["within_limit"])
                np.testing.assert_allclose(got["without_scaling"]["arms"]["Norm_1"]["change_over_sigma"], 100 * np.array(got["arms"]["Norm_1"]["change_over_sigma"]), rtol=1e-9)
                self.assertEqual(got["without_scaling"]["arms"]["Norm_1"]["change_percent"], got["arms"]["Norm_1"]["change_percent"])
                right = (t / "two" / "cells.csv").read_text()
                (t / "two" / "cells.csv").write_text(right.replace(repr(float(self.f[3])), repr(float(self.f[3]) * 1.001)))
                with mock.patch.object(nr, "SECOND_CELLS_SHA256", nw.sha256(t / "two" / "cells.csv")), self.assertRaises(nr.NoReading) as e:
                    nr.main([*args, str(t / "s.json")])
                self.assertIn("same sixteen values", str(e.exception))
                (t / "two" / "cells.csv").write_text(right)
                with self.assertRaises(nr.NoReading):
                    nr.main([*args, str(t / "r.json")])
                (t / "p" / "PN_Norm_3.npz").rename(t / "p" / "PN_Norm_9.npz")
                with self.assertRaises(nr.NoReading):
                    nr.main([*args, str(t / "s.json")])
            with mock.patch("builtins.print"), self.assertRaises(nr.NoReading):       # the real pins refuse the made-up files
                nr.main([*args, str(t / "s.json")])
            self.assertFalse((t / "s.json").exists())


if __name__ == "__main__":
    unittest.main()
