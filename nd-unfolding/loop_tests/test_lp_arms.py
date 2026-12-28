#!/usr/bin/env python3
"""Tests of lp_arms on made-up events, through the real loop. Run: python test_lp_arms.py (needs lightgbm)."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path
from unittest import mock

import lightgbm as lgb
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lp_arms as L  # noqa: E402
import met_arms as MA  # noqa: E402
import s5c_pseudo  # noqa: E402
import s5e_trace  # noqa: E402
import s5n_pseudo  # noqa: E402
from s5e_trace import TraceError  # noqa: E402

EDGES = [np.linspace(0.0, 1.0, k + 1) for k in (2, 2, 2, 2, 3)]
NCELL = 48
FM = np.arange(NCELL) % 16
THREADS = 2


def made_up(n=6000, seed=1):
    rng = np.random.default_rng(seed)
    gen = rng.random((n, 5))
    reco = np.clip(gen + rng.normal(0, 0.08, gen.shape), 0.0, 0.999)
    truth = rng.random(n) < 0.95
    d = {"MCgen": gen.astype(np.float32), "MCreco": reco.astype(np.float32), "pass_truth": truth,
         "pass_reco": truth & (rng.random(n) < 0.3 + 0.6 * gen[:, 3]), "w_truth": rng.uniform(0.5, 1.5, n), "edges": EDGES,
         "flux": np.array([1.0, 2.0]), "data_pot": 1e4, "n_nucleons": 1.0}
    d["w_reco"] = d["w_truth"] * rng.uniform(0.9, 1.1, n)
    h, _ = np.histogramdd(gen[truth], bins=EDGES, weights=d["w_truth"][truth])
    d["denom_nd"] = h * 1.25
    bkg = {"bkg_reco": rng.random((300, 5)).astype(np.float32), "bkg_w": np.full(300, 0.1)}
    return d, bkg


class _Means:
    """Poisson draws replaced by their means, as in the runner's noise-free line."""

    def __init__(self, seed=None):
        pass

    def poisson(self, lam, size=None):
        return np.array(lam, float)


def experiment(d, bkg, r, split=11):
    saved = s5n_pseudo.np.random.default_rng, s5n_pseudo.truth_weight
    s5n_pseudo.truth_weight = lambda *a: r
    half = s5c_pseudo.half_mask(len(r), split)
    s5n_pseudo.np.random.default_rng, keep = _Means, s5n_pseudo.np.random.default_rng
    s5c_mask = s5c_pseudo.half_mask
    s5c_pseudo.half_mask = lambda n, key: half if n == len(r) else np.arange(n) % 2 == 0
    try:
        exp, x_true, _ = s5n_pseudo.build_pseudo(d, bkg, "x", 1.0, split, 0, None, no_background=True)
    finally:
        s5n_pseudo.np.random.default_rng, s5n_pseudo.truth_weight = keep, saved[1]
        s5c_pseudo.half_mask = s5c_mask
    return exp, x_true, half


def unfold(exp, r_a, iters=3, **change):
    feat, w, _ = s5e_trace.measured_side(exp, 42, THREADS, None)
    unf_in = s5e_trace.unf_inputs(exp, feat, w)
    vol = np.vstack([(FM == c).astype(float) for c in range(16)])
    rec = MA.MetRecorder(unf_in, r_a, vol, FM, iters)
    if change.pop("today", False):
        xs, _, tr = MA.traced_unfold(unf_in, rec, 42, THREADS, iters, change.pop("arm", "B0"), r_a)
    else:
        xs, _, tr = L.traced_unfold(unf_in, rec, 42, THREADS, iters, r_a, **change)
    return xs, rec, tr


def tilt(d):
    return np.exp(0.6 * (np.asarray(d["MCgen"], float)[:, 3] - 0.5))


class OracleNet:
    """Stands in for a network: knows the smooth weight."""

    def __init__(self, regression):
        self.regression, self.fits = regression, 0

    def fit(self, X, y, sample_weight=None):
        self.fits, self.rows, self.w = self.fits + 1, len(X), np.array(sample_weight)
        return self

    def get_params(self):
        return {"regression": self.regression}

    def _w(self, X):
        return np.exp(0.6 * (np.asarray(X, float)[:, 3] - 0.5))

    def predict(self, X):
        return self._w(X)

    def predict_proba(self, X):
        return L._as_proba(self._w(X))


class LastFit(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d, cls.bkg = made_up()
        cls.r = tilt(cls.d)
        cls.exp, cls.x_true, half = experiment(cls.d, cls.bkg, cls.r)
        cls.r_a = cls.r[~half]
        cls.today, cls.today_rec, _ = unfold(cls.exp, cls.r_a, today=True)

    def test_nothing_changed_is_today_bit_for_bit(self):
        xs, rec, tr = unfold(self.exp, self.r_a)
        self.assertEqual(xs.tobytes(), self.today.tobytes())
        self.assertEqual([m["trees"] for m in tr.models], [100] * 3)
        self.assertLessEqual(max(m["most_leaves"] for m in tr.models), 8)

    def test_continued_first_iteration_is_today_and_later_ones_are_not(self):
        xs, rec, tr = unfold(self.exp, self.r_a, continued=True)
        for k in ("wtpull_det", "wtpull_miss"):
            self.assertEqual(rec.sums[k][0].tobytes(), self.today_rec.sums[k][0].tobytes())
        self.assertEqual(rec.out["fn_push"][0].tobytes(), self.today_rec.out["fn_push"][0].tobytes())
        self.assertNotEqual(rec.out["fn_push"][1].tobytes(), self.today_rec.out["fn_push"][1].tobytes())
        self.assertEqual(tr.checks, {"step1_mc_weights": 3, "step2_pull_weights": 3})

    def test_continued_fit_sees_the_previous_result_and_multiplies_it(self):
        seen = []

        class Spy(OracleNet):
            def predict_proba(self, X):
                return L._as_proba(np.full(len(X), 1.5))

            def fit(self, X, y, sample_weight=None):
                seen.append(np.array(sample_weight))
                return super().fit(X, y, sample_weight)
        _, rec, tr = unfold(self.exp, self.r_a, continued=True, last="net", net=lambda: Spy(False))
        n, wt = tr.n, tr.w_truth
        for k in range(3):
            np.testing.assert_allclose(seen[k][:n], wt * 1.5 ** k, rtol=1e-12)
        np.testing.assert_allclose(tr.w_push, 1.5 ** 3, rtol=1e-12)

    def test_continued_with_true_weights_comes_closer_each_round(self):
        gaps = []
        for iters in (1, 5):
            _, _, tr = unfold(self.exp, self.r_a, iters=iters, continued=True, true_weights=True)
            gaps.append(np.sqrt(np.average((tr.w_push / tr.r - 1) ** 2, weights=tr.w_truth)))
        self.assertLess(gaps[1], gaps[0])

    def test_true_weights_are_tier3s_arm(self):
        a, _, _ = unfold(self.exp, self.r_a, iters=2, today=True, arm="OP")
        b, _, tr = unfold(self.exp, self.r_a, iters=2, true_weights=True)
        self.assertEqual(a.tobytes(), b.tobytes())
        self.assertLessEqual(max(tr.evidence["max_rel_oracle"]), 1e-12)

    def test_large_trees_are_large_and_only_in_the_last_fit(self):
        for last, kind in (("large", "LGBMClassifier"), ("large_regression", "LGBMRegressor")):
            _, _, tr = unfold(self.exp, self.r_a, iters=1, true_weights=True, last=last)
            m = tr.models[0]
            self.assertEqual((m["class"], m["trees"], m["num_leaves"]), (kind, 400, 31))
            self.assertGreater(m["most_leaves"], 8)
            gap = np.sqrt(np.average((tr.w_push / tr.r - 1) ** 2, weights=tr.w_truth))
            self.assertLess(gap, 0.1)

    def test_with_nothing_to_learn_one_empty_tree_leaves_the_starting_simulation(self):
        """True weights that are all 1. If this LightGBM made more trees, or another answer than 1, control 5 would have to change."""
        ones = np.ones_like(self.r_a)
        for change, iters in (({}, 2), ({"last": "large"}, 2), ({"last": "large_regression"}, 2), ({"continued": True}, 5)):
            xs, _, tr = unfold(self.exp, ones, iters=iters, true_weights=True, **change)
            self.assertEqual([(m["trees"], m["most_leaves"]) for m in tr.models], [(1, 1)] * iters, change)
            self.assertEqual(tr.record()["last_from_one"], [0.0] * iters)
            self.assertTrue(np.all(tr.w_push == 1.0))
        ask = lgb.LGBMClassifier.predict_proba
        with mock.patch.object(lgb.LGBMClassifier, "predict_proba", lambda m, X: ask(m, X) + np.outer(np.arange(len(X)) == 0, [1e-3, -1e-3])):
            _, _, tr = unfold(self.exp, ones, iters=2, true_weights=True)  # the answer for one event lies below 1
        np.testing.assert_allclose(tr.record()["last_from_one"], [1 - 0.499 / 0.501] * 2, rtol=1e-9)
        almost = ones.copy()
        almost[0] = 1 + 1e-9
        for r, change in ((almost, {"true_weights": True}), (self.r_a, {"true_weights": True}), (ones, {}),
                          (ones, {"true_weights": True, "last": "net", "net": lambda: OracleNet(False)})):
            _, _, tr = unfold(self.exp, r, iters=1, **change)
            self.assertEqual(tr.record()["last_from_one"], [])

    def test_network_takes_the_last_fit_both_ways(self):
        for last, rows in (("net", 2), ("net_regression", 1)):
            made = []

            def net():
                made.append(OracleNet(last == "net_regression"))
                return made[-1]
            _, _, tr = unfold(self.exp, self.r_a, iters=1, true_weights=True, last=last, net=net)
            self.assertEqual((len(made), made[0].fits, made[0].rows), (1, 1, rows * tr.n))
            np.testing.assert_allclose(tr.w_push, tr.r, rtol=1e-6)
            if last == "net_regression":
                np.testing.assert_array_equal(made[0].w, tr.w_truth)

    def test_a_network_never_sees_an_undefined_value_and_trees_keep_it(self):
        exp = dict(self.exp, MCgen=np.array(self.exp["MCgen"], copy=True))
        rows = np.flatnonzero(exp["pass_truth"])[:5]
        exp["MCgen"][rows, 3] = L.UNDEFINED
        seen = []

        class Watch(OracleNet):
            def fit(self, X, y, sample_weight=None):
                seen.append(X.min())
                return super().fit(X, y, sample_weight)

            def predict_proba(self, X):
                seen.append(X.min())
                return super().predict_proba(X)
        _, _, tr = unfold(exp, self.r_a, iters=1, true_weights=True, last="net", net=lambda: Watch(False))
        self.assertEqual((len(seen), tr.undefined), (2, [5]))
        self.assertGreaterEqual(min(seen), 0)
        self.assertEqual(int(np.sum(exp["MCgen"] == L.UNDEFINED)), 5)
        _, _, tr = unfold(exp, self.r_a, iters=1, true_weights=True)
        self.assertEqual(tr.undefined, [])

    def test_a_regression_below_the_smallest_weight_is_counted(self):
        class Low(OracleNet):
            def predict(self, X):
                return np.where(np.arange(len(X)) < 7, -1.0, 1.0)
        _, _, tr = unfold(self.exp, self.r_a, iters=1, true_weights=True, last="net_regression", net=lambda: Low(True))
        self.assertEqual(tr.low, [7])
        self.assertGreater(tr.w_push.min(), 0)

    def test_refused_combinations(self):
        for change in ({"last": "net"}, {"last": "small", "net": lambda: None}, {"last": "x"},
                       {"last": "large_regression", "continued": True}):
            with self.assertRaises(ValueError):
                unfold(self.exp, self.r_a, iters=1, **change)


class Inputs(unittest.TestCase):
    def setUp(self):
        self.d, self.bkg = made_up()

    def test_extra_columns_reach_only_the_first_fit_and_stay_with_their_events(self):
        d, r = self.d, tilt(self.d)
        extra = np.column_stack([np.arange(len(r)), -np.arange(len(r))]).astype(float)
        wide, bkg = L.widen(d, self.bkg, extra)
        exp, x_true, half = experiment(wide, bkg, r)
        plain, x_plain, _ = experiment(d, self.bkg, r)
        self.assertEqual(x_true.tobytes(), x_plain.tobytes())
        want = np.flatnonzero(half & d["pass_reco"])  # noise-free: every detected event of the half is a fake-data event
        want = want[s5n_pseudo.fid_mask(d["MCreco"][want], EDGES)]
        np.testing.assert_array_equal(exp["obs"][:, 5], want)
        np.testing.assert_array_equal(exp["obs"][:, :5], plain["obs"])
        np.testing.assert_array_equal(exp["MCreco"][:, 6], -np.flatnonzero(~half))
        _, _, tr = unfold(exp, r[~half], iters=2)
        self.assertEqual(tr.seen_columns, {"step1": [7, 7], "step2": [5, 5], "reg": [5, 5]})

    def test_true_columns_help_and_shuffled_ones_keep_their_values(self):
        d = self.d
        t = L.true_columns(d)
        np.testing.assert_array_equal(t, d["MCgen"][:, 3:5])
        s = L.shuffled(t, d["pass_reco"])
        det = d["pass_reco"]
        self.assertFalse(np.array_equal(s[det], t[det]))
        np.testing.assert_array_equal(s[~det], t[~det])
        np.testing.assert_array_equal(np.sort(s[det], axis=0), np.sort(t[det], axis=0))
        rows = {tuple(x) for x in t[det]}
        self.assertTrue(all(tuple(x) in rows for x in s[det]))  # the pairs stay together
        bad = dict(d, pass_truth=d["pass_truth"] & (np.arange(len(det)) > 50))
        with self.assertRaises(TraceError):
            L.true_columns(bad)

    def test_widen_refuses_wrong_columns(self):
        n = len(self.d["MCgen"])
        for bad in (np.zeros((n, 1)), np.zeros((n - 1, 2)), np.full((n, 2), np.nan)):
            with self.assertRaises(TraceError):
                L.widen(self.d, self.bkg, bad)

    def test_more_protons_changes_no_cell_in_either_half(self):
        d = self.d
        rng = np.random.default_rng(3)
        N = rng.poisson(1.0 + 2.0 * d["MCgen"][:, 2])
        half = s5c_pseudo.half_mask(len(N), 11)
        r = L.more_protons(N, d, half)
        self.assertGreater(np.std(r), 0.1)
        self.assertTrue(np.all(r[~d["pass_truth"]] == 1))
        for side in (half, ~half):
            sel = side & d["pass_truth"]
            a, _ = np.histogramdd(d["MCgen"][sel], bins=EDGES, weights=d["w_truth"][sel])
            b, _ = np.histogramdd(d["MCgen"][sel], bins=EDGES, weights=(d["w_truth"] * r)[sel])
            np.testing.assert_allclose(b, a, rtol=1e-9)
        _, x_r, _ = experiment(d, self.bkg, r)
        _, x_1, _ = experiment(d, self.bkg, np.ones(len(r)))
        np.testing.assert_allclose(x_r, x_1, rtol=1e-9)
        one = np.flatnonzero(half & d["pass_truth"])  # inside a cell the weights still go as 1.3^N
        cell = s5e_trace.flat_index(d["MCgen"][one], EDGES)
        i = one[cell == cell[0]]
        np.testing.assert_allclose(r[i] / r[i[0]], 1.3 ** (N[i] - N[i[0]]), rtol=1e-12)
        with self.assertRaises(TraceError):
            L.more_protons(N + 0.5, d, half)

    def test_change_of_start_keeps_the_efficiency_and_leaves_nothing_to_find_at_its_own_truth(self):
        d, r = self.d, tilt(self.d)
        exp, _, half = experiment(d, self.bkg, r)
        moved = L.change_start(exp, r[~half])
        np.testing.assert_allclose(moved["w_truth"], exp["w_truth"] * r[~half])
        np.testing.assert_allclose(moved["w_reco"], exp["w_reco"] * r[~half])
        np.testing.assert_array_equal(moved["obs"], exp["obs"])
        np.testing.assert_allclose(L.completeness(moved), L.completeness(exp), rtol=1e-12)
        # at the right start the loop has almost nothing to change; the size of the gap to the truth itself is mostly chance here
        _, _, far = unfold(exp, r[~half], iters=1)
        _, _, near = unfold(moved, np.ones(len(moved["MCgen"])), iters=1)

        def slope(tr):
            q3 = np.asarray(exp["MCgen"], float)[exp["pass_truth"], 3]
            return np.polyfit(q3, np.log(tr.w_push), 1)[0]
        self.assertGreater(slope(far), 0.3)  # the truth's own slope is 0.6
        self.assertLess(abs(slope(near)), 0.15)
        with self.assertRaises(TraceError):
            L.change_start(exp, np.zeros(len(moved["MCgen"])))


if __name__ == "__main__":
    unittest.main()
