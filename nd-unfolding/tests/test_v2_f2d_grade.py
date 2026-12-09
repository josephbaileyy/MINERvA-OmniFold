"""Tests for v2_f2d_grade (V2-F2D DECLARATION rev 3), on synthetic fixtures only."""
from __future__ import annotations

import hashlib
import json
import math
import sys
import unittest
from pathlib import Path

import numpy as np
from scipy import stats

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import v2_f2d_grade as g  # noqa: E402
from fd_1b_null import Discrete  # noqa: E402


def c16_stand_in() -> np.ndarray:
    """A 16-cell map with Omega's domain (the real map comes from s1_assemble.fine_map with its digests)."""
    om = g.omega_mask(g.FINE)
    idx = g.axis_indices(g.FINE)
    return np.where(om, (idx[0] % 4) * 4 + (idx[1] % 4), -1)


class Grids(unittest.TestCase):
    def test_union_edges(self):
        self.assertEqual(g.UNION_PT, [0.0, 0.07, 0.075, 0.15, 0.25, 0.325, 0.33, 0.4, 0.47, 0.475, 0.55, 0.7, 0.85,
                                      1.0, 1.25, 1.5, 2.5, 4.5])
        self.assertEqual(g.shape_of(g.UNION), (17, 16, 7, 7, 6))

    def test_two_dimensional_bins_meet_omega(self):
        """Section 2.4: no two-dimensional bin lies wholly outside Omega, and each pair's index is its own."""
        bs = g.binnings(c16_stand_in())
        fidx = g.axis_indices(g.FINE)
        for name, a, b in g.PAIRS_2D:
            idx = bs[name].index
            self.assertEqual(set(np.unique(idx[idx >= 0])), set(range(bs[name].n_bins)), name)
            ia, ib = fidx[g.AXES.index(a)], fidx[g.AXES.index(b)]
            nb = len(g.FINE[b]) - 1
            sel = idx >= 0
            self.assertTrue(np.array_equal(idx[sel], (ia * nb + ib)[sel]), name)

    def test_omega_sizes(self):
        self.assertEqual(int(g.omega_mask(g.FINE).sum()), 63_168)
        self.assertEqual(int((~g.omega_mask(g.FINE)).sum()), 2_688)
        self.assertEqual(int(g.omega_mask(g.UNION).sum()), 76_272)

    def test_binnings_partition_omega(self):
        bs = g.binnings(c16_stand_in())
        self.assertEqual({k: b.n_bins for k, b in bs.items()},
                         {"C16": 16, "M224": 224, "M224-pub": 224, "P-pT": 14, "P-pz": 16, "P-Eav": 7, "P-q3": 7,
                          "P-W": 6, "J-Eav-W": 42, "J-Eav-q3": 49, "J-q3-W": 42, "J-pT-Eav": 98, "J-pT-q3": 98,
                          "J-pT-W": 84, "J-pz-Eav": 112, "J-pz-q3": 112, "J-pz-W": 96})
        self.assertEqual(tuple(bs), g.BINNINGS)
        vf, vu = g.volume(g.FINE), g.volume(g.UNION)
        for b in bs.values():
            vol = vf if b.grid == "fine" else vu
            om = g.omega_mask(g.FINE if b.grid == "fine" else g.UNION)
            self.assertTrue(np.array_equal(b.index >= 0, om), b.name)
            self.assertEqual(set(np.unique(b.index[b.index >= 0])), set(range(b.n_bins)), b.name)
            self.assertTrue(np.allclose(b.matrix(vol).sum(axis=0), np.where(om, vol, 0.0), rtol=0, atol=0), b.name)

    def test_refuses_a_map_off_omega(self):
        fm = c16_stand_in()
        fm[np.flatnonzero(fm < 0)[0]] = 3
        with self.assertRaises(g.Refusal):
            g.binnings(fm)

    def test_muon_grids_share_128_cells(self):
        """Control 10's map, then the 128 / 96 split of section 2.4."""
        bs = g.binnings(c16_stand_in())
        u2f = g.union_to_fine()
        rng = np.random.default_rng(1)
        xf = rng.random(u2f.max() + 1)
        xu = xf[u2f]                                   # a density constant across each fine bin
        self.assertTrue(np.allclose(np.bincount(u2f, weights=xu * g.volume(g.UNION), minlength=xf.size),
                                    xf * g.volume(g.FINE), rtol=1e-12, atol=0))
        ours = g.project(xf, bs["M224"], g.volume(g.FINE)).reshape(14, 16)
        pub = g.project(xu, bs["M224-pub"], g.volume(g.UNION)).reshape(14, 16)
        same = np.isclose(ours, pub, rtol=1e-12, atol=0).all(axis=1)
        self.assertEqual(int(same.sum()) * 16, 128)
        self.assertEqual(list(np.flatnonzero(~same)), [0, 1, 3, 4, 5, 6])

    def test_projection_volume(self):
        bs = g.binnings(c16_stand_in())
        x = np.ones(65_856)
        tot = g.project(x, bs["P-W"], g.volume(g.FINE)).sum()
        ref = float(g.volume(g.FINE)[g.omega_mask(g.FINE)].sum())
        self.assertLess(abs(tot - ref) / ref, 1e-12)

    def test_support_boundary(self):
        self.assertEqual(list(g.support([1000, 999.999, 1000, 2000], [1000, 5000, 999, 1000])),
                         [True, False, False, True])


    def _coords(self, n=20000, seed=21):
        rng = np.random.default_rng(seed)
        cols = []
        for a in g.AXES:
            e = np.asarray(g.UNION[a], float)
            x = rng.uniform(e[0] - 0.1 * (e[-1] - e[0]), e[-1] * 1.1, n)
            hit = rng.random(n) < 0.2
            x[hit] = rng.choice(e, hit.sum())          # values exactly on edges, the last edge included
            cols.append(x)
        return np.stack(cols, axis=1)

    def test_grid_index_equals_fine_index(self):
        c = self._coords()
        self.assertTrue(np.array_equal(g.grid_index(c, g.FINE), g.s1.fine_index(c)))

    def test_union_index_agrees_with_parent(self):
        """A row's union bin lies in its fine bin; out-of-range rows are -1 on both grids."""
        c = self._coords(seed=22)
        u, f = g.grid_index(c, g.UNION), g.s1.fine_index(c)
        self.assertTrue(np.array_equal(u >= 0, f >= 0))
        self.assertTrue(np.array_equal(g.union_to_fine()[u[u >= 0]], f[f >= 0]))

    def test_last_edge_closed_and_range(self):
        top = np.array([[np.asarray(g.UNION[a])[-1] for a in g.AXES]])
        self.assertEqual(int(g.grid_index(top, g.UNION)[0]), int(np.prod(g.shape_of(g.UNION))) - 1)
        low = top.copy()
        low[0, 0] = -1e-9
        self.assertEqual(int(g.grid_index(low, g.UNION)[0]), -1)


class Support(unittest.TestCase):
    def setUp(self):
        rng = np.random.default_rng(51)
        n = 50_000
        def coords():
            cols = []
            for a in g.AXES:
                e = np.asarray(g.UNION[a], float)
                x = rng.uniform(e[0], min(e[-1], e[1] + 3 * (e[-2] - e[1]) / 3 + 1e-9), n)
                hit = rng.random(n) < 0.1
                x[hit] = rng.choice(e, hit.sum())
                cols.append(x)
            return np.stack(cols, axis=1).astype(np.float32)
        self.rows = {"MCreco": coords(), "MCgen": coords(), "w_reco": rng.random(n), "w_truth": rng.random(n),
                     "pass_reco": rng.random(n) < 0.8, "pass_truth": rng.random(n) < 0.9}
        self.bins = g.binnings(self._c16())

    def _c16(self):
        om = g.omega_mask(g.FINE)
        idx = g.axis_indices(g.FINE)
        m = (idx[0] * 7 + idx[2]) % 16
        return np.where(om, m, -1)

    def _direct_pub(self, coords, w, mask):
        """Independent: histogramdd on the published pT edges, then drop the bins outside Omega_u's image."""
        c = np.asarray(coords, float)[mask]
        edges = [g.PUB_PT] + [g.FINE[a] for a in g.AXES[1:]]
        H, _ = np.histogramdd(c, bins=[np.asarray(e, float) for e in edges], weights=np.asarray(w)[mask])
        pt_c = 0.5 * (np.asarray(g.PUB_PT)[:-1] + np.asarray(g.PUB_PT)[1:])
        q3_c = 0.5 * (np.asarray(g.FINE["q3"])[:-1] + np.asarray(g.FINE["q3"])[1:])
        W_c = 0.5 * (np.asarray(g.FINE["W"])[:-1] + np.asarray(g.FINE["W"])[1:])
        cut = (pt_c[:, None, None] < 0.7) & (q3_c[None, :, None] >= 2.0) & (W_c[None, None, :] < 1.8)
        H[cut[:, None, None, :, :].repeat(16, 1).repeat(7, 2)] = 0.0
        return H.sum(axis=(2, 3, 4)).ravel()

    def test_union_support_matches_direct_published_histogram(self):
        reco, truth = g.support_sums(self.rows, self.bins["M224-pub"])
        r = self.rows
        self.assertTrue(np.allclose(reco, self._direct_pub(r["MCreco"], r["w_reco"], r["pass_reco"]), rtol=1e-12))
        self.assertTrue(np.allclose(truth, self._direct_pub(r["MCgen"], r["w_truth"], r["pass_truth"]), rtol=1e-12))

    def test_fine_and_union_agree_on_shared_cells(self):
        """M224 and M224-pub share the 128 cells whose pT bin has no differing edge."""
        a, _ = g.support_sums(self.rows, self.bins["M224"])
        b, _ = g.support_sums(self.rows, self.bins["M224-pub"])
        same_pt = [(i, j) for i, lo in enumerate(g.OUR_PT[:-1]) for j, lo2 in enumerate(g.PUB_PT[:-1])
                   if lo == lo2 and g.OUR_PT[i + 1] == g.PUB_PT[j + 1]]
        for i, j in same_pt:
            self.assertTrue(np.allclose(a[i * 16:(i + 1) * 16], b[j * 16:(j + 1) * 16], rtol=1e-12))
        self.assertEqual(len(same_pt) * 16, 128)

    def test_reproduction_control(self):
        cmap, n = g.s1.coarse_map(g.s1.H2_EDGES)
        box = g.Binning("H2", "fine", np.asarray(cmap, int), n)
        reco, truth = g.support_sums(self.rows, box)
        ref = {"expected_reco_signal": reco.tolist(), "truth_selected": truth.tolist()}
        self.assertEqual(g.support_reproduction(self.rows, ref), 0.0)
        ref["truth_selected"][3] *= 1 + 1e-9
        with self.assertRaises(g.Refusal):
            g.support_reproduction(self.rows, ref)

    def test_one_nan_does_not_hide_a_miss(self):
        """The read's counterexample: one NaN box beside a 75% miss in the same vector."""
        cmap, n = g.s1.coarse_map(g.s1.H2_EDGES)
        reco, truth = g.support_sums(self.rows, g.Binning("H2", "fine", np.asarray(cmap, int), n))
        for key, vec in (("expected_reco_signal", reco), ("truth_selected", truth)):
            with self.subTest(key=key):
                ref = {"expected_reco_signal": reco.tolist(), "truth_selected": truth.tolist()}
                ref[key][0] = float("nan")
                ref[key][1] = 0.25 * vec[1]
                with self.assertRaisesRegex(g.Refusal, "non-finite"):
                    g.support_reproduction(self.rows, ref)


class Holm(unittest.TestCase):
    def test_against_independent_formula(self):
        rng = np.random.default_rng(2)
        for _ in range(200):
            p = rng.random(12) ** 3
            a = 0.01
            order = np.argsort(p, kind="stable")
            ref = np.zeros(12, bool)
            for j, i in enumerate(order):
                if p[i] >= a / (12 - j):
                    break
                ref[i] = True
            self.assertTrue(np.array_equal(g.holm(p, a), ref))

    def test_strict_at_equality(self):
        self.assertFalse(g.holm(np.array([0.01 / 3, 0.5, 0.5]), 0.01)[0])
        self.assertTrue(g.holm(np.array([0.01 / 3 * 0.999, 0.5, 0.5]), 0.01)[0])


class Closure(unittest.TestCase):
    def test_size_and_power(self):
        rng = np.random.default_rng(3)
        a, K, n = 0.05, 8, 40
        fails = sum(g.verdict(g.closure_cells(rng.normal(0, 0.1, (n, K)), a, np.full(K, 1.0)), "closure-cells")
                    == "FAIL" for _ in range(400))
        self.assertLessEqual(fails / 400, a + 3 * math.sqrt(a * (1 - a) / 400))
        r = rng.normal(0, 0.1, (n, K))
        r[:, 2] += 0.2
        self.assertEqual(g.verdict(g.closure_cells(r, a, np.full(K, 1.0)), "closure-cells"), "FAIL")

    def test_p_matches_scipy(self):
        rng = np.random.default_rng(4)
        r = rng.normal(0.01, 0.1, (20, 5))
        out = g.closure_cells(r, 0.01, np.ones(5))
        ref = stats.ttest_1samp(r, 0.0, axis=0).pvalue
        self.assertTrue(np.allclose(out["p"], ref, rtol=1e-12))

    def test_resolution_and_ungradable(self):
        rng = np.random.default_rng(5)
        r = rng.normal(0, 0.1, (16, 4))
        out = g.closure_cells(r, 0.01, np.full(4, 1e-6))
        self.assertEqual(g.verdict(out, "closure-cells"), "INCONCLUSIVE")
        r[:, 1] = 0.0
        out = g.closure_cells(r, 0.01, np.ones(4))
        self.assertTrue(out["ungradable"][1])
        self.assertEqual(out["p"][1], 1.0)
        self.assertEqual(g.verdict(out, "closure-cells"), "INCONCLUSIVE")

    def test_invalid_band_is_unresolved_but_tested(self):
        """Section 4.6 (rev 6): a band that is not positive and finite leaves the bin unresolved; its test still runs."""
        rng = np.random.default_rng(31)
        r = rng.normal(0.5, 0.1, size=(40, 3))
        out = g.closure_cells(r, 0.01, np.array([np.inf, 0.0, np.nan]))
        self.assertFalse(np.any(out["resolved"]))
        self.assertTrue(np.all(out["reject"]))
        self.assertEqual(g.verdict(out, "closure-cells"), "FAIL")
        out = g.closure_cells(rng.normal(0, 0.1, size=(40, 3)), 0.01, np.array([np.inf, 1.0, 1.0]))
        self.assertEqual(g.verdict(out, "closure-cells"), "INCONCLUSIVE")

    def test_resolution_table(self):
        """Section 4.1's table at alpha = 0.01/8."""
        a = g.level(8)
        got = {K: [round(g.t_star(a, K, n) / math.sqrt(n), 2) for n in (16, 20, 40, 300)] for K in (224, 16, 7)}
        self.assertEqual(got, {224: [1.71, 1.39, 0.83, 0.27], 16: [1.34, 1.12, 0.70, 0.23],
                               7: [1.23, 1.04, 0.65, 0.22]})

    def test_joint_gate_and_f(self):
        rng = np.random.default_rng(6)
        self.assertIsNone(g.closure_joint(rng.normal(size=(40, 11)), 0.01))
        self.assertIsNotNone(g.closure_joint(rng.normal(size=(40, 10)), 0.01))
        r = rng.normal(size=(300, 6))
        out = g.closure_joint(r, 0.01)
        S, b = np.cov(r, rowvar=False), r.mean(axis=0)
        T2 = 300 * b @ np.linalg.inv(S) @ b
        self.assertAlmostEqual(out["p"], stats.f.sf((294) / (6 * 299) * T2, 6, 294), places=12)
        r[:, 5] = r[:, 4]
        self.assertEqual(g.verdict(g.closure_joint(r, 0.01), "closure-joint"), "INCONCLUSIVE")

    def test_joint_size(self):
        rng = np.random.default_rng(7)
        a = 0.05
        fails = sum(g.closure_joint(rng.normal(size=(60, 7)), a)["reject"] for _ in range(400))
        self.assertLessEqual(fails / 400, a + 3 * math.sqrt(a * (1 - a) / 400))


class Coverage(unittest.TestCase):
    def setUp(self):
        rng = np.random.default_rng(8)
        K = 5
        A = rng.normal(size=(K, K))
        self.C_stat = A @ A.T * 0.5
        self.gauss_rest = np.eye(K) * 0.2
        self.laws = [Discrete.two_point(rng.normal(size=K))]
        self.C_T = self.gauss_rest + self.C_stat + self.laws[0].cov()
        self.K = K

    def test_inverse_wishart_factor(self):
        rng = np.random.default_rng(9)
        K, N = 16, 50
        acc = np.zeros((K, K))
        for _ in range(3000):
            acc += np.linalg.inv(np.cov(rng.standard_normal((N, K)), rowvar=False))
        self.assertAlmostEqual(np.trace(acc / 3000) / K, (N - 1) / (N - K - 2), delta=0.02)

    def test_cells_and_power(self):
        rng = np.random.default_rng(10)
        sig = np.sqrt(np.diag(self.C_T))
        E = rng.multivariate_normal(np.zeros(self.K), self.C_T, size=300)
        out = g.coverage_cells(E, sig, np.full(self.K, g.P0), 0.01)
        self.assertEqual(g.verdict(out, "coverage-cells"), "PASS")
        out = g.coverage_cells(E * 1.6, sig, np.full(self.K, g.P0), 0.01)
        self.assertEqual(g.verdict(out, "coverage-cells"), "FAIL")
        bad = sig.copy()
        bad[0] = 0.0
        self.assertEqual(g.verdict(g.coverage_cells(E, bad, np.full(self.K, g.P0), 0.01), "coverage-cells"),
                         "INCONCLUSIVE")

    def test_thresholds(self):
        """Section 4.4's Holm first-step thresholds at alpha = 0.01/8."""
        a = g.level(8)
        got = {K: max(k for k in range(301) if stats.binom.cdf(k, 300, 0.6827) < a / K) for K in (224, 16, 7, 6)}
        self.assertEqual(got, {224: 167, 16: 173, 7: 174, 6: 175})

    def test_per_bin_equals_null_contents(self):
        """Same seed and chunking: the per-bin contents equal null_contents' p_cell, and the joint content too."""
        from fd_1b_null import null_contents
        gauss = self.gauss_rest + self.C_stat
        ref = g.fixed_reference(self.laws, gauss, self.C_T, seed=11, joint=True, n_mc=250_000)
        nc = null_contents(self.laws, gauss, self.C_T, n_mc=250_000, seed=11)
        self.assertTrue(np.array_equal(ref["p_cell"], nc["p_cell"]))
        self.assertEqual(ref["q_joint"], nc["q_joint"])

    def test_margin_and_clip(self):
        ref = g.fixed_reference(self.laws, self.gauss_rest + self.C_stat, self.C_T, seed=12, joint=True, n_mc=50_000)
        se = np.sqrt(ref["p_cell"] * (1 - ref["p_cell"]) / 50_000)
        self.assertTrue(np.allclose(ref["p_used"], np.clip(ref["p_cell"] - 3 * se, 0, 1), rtol=0, atol=1e-15))
        self.assertLess(ref["q_used"], ref["q_joint"])

    def test_k1_needs_no_inversion(self):
        laws = [Discrete.two_point(np.array([0.3]))]
        gauss = np.array([[0.5]])
        C_T = gauss + laws[0].cov()
        ref = g.fixed_reference(laws, gauss, C_T, seed=13, joint=False, n_mc=100_000)
        self.assertEqual(ref["p_cell"].shape, (1,))
        self.assertIsNone(ref["q_joint"])

    def test_streams(self):
        a = g.streams(g.stream_root(5, 2, 1))
        b = g.streams(g.stream_root(5, 2, 1))
        self.assertEqual(a[0], b[0])
        self.assertEqual(a[1].random(), b[1].random())
        L = len(g.BINNINGS)
        self.assertEqual(L, 17)
        seeds = {g.streams(g.stream_root(5, i, j))[0] for i in range(L) for j in (0, 1)}
        self.assertEqual(len(seeds), 2 * L)
        for i, j in ((L, 0), (-1, 0), (0, 2)):
            with self.assertRaises(g.Refusal):
                g.stream_root(5, i, j)
        c0, c1, c2 = np.random.SeedSequence(entropy=[5, 2, 1]).spawn(3)
        seed, rm, rv = g.streams(g.stream_root(5, 2, 1))
        self.assertEqual(seed, int(c0.generate_state(1, np.uint32)[0]))
        self.assertEqual(rm.random(), np.random.default_rng(c1).random())
        self.assertEqual(rv.random(), np.random.default_rng(c2).random())

    def test_diagnostic_large_N_tends_to_fixed(self):
        gauss = self.gauss_rest + self.C_stat
        fixed = g.fixed_reference(self.laws, gauss, self.C_T, seed=14, joint=True, n_mc=400_000)
        d = g.noise_diagnostic(self.laws, self.gauss_rest, self.C_stat, 200_000, np.random.default_rng(1),
                               np.random.default_rng(2), joint=True, n_mat=10, n_vec=20_000)
        self.assertTrue(np.allclose(d["pi"].mean(axis=0), fixed["p_cell"], atol=0.01))
        self.assertAlmostEqual(float(np.nanmean(d["q"])), fixed["q_joint"], delta=0.01)

    def test_diagnostic_small_N_lowers_joint_content(self):
        big = g.noise_diagnostic(self.laws, self.gauss_rest, self.C_stat, 100_000, np.random.default_rng(3),
                                 np.random.default_rng(4), joint=True, n_mat=20, n_vec=5_000)
        small = g.noise_diagnostic(self.laws, self.gauss_rest, self.C_stat, 40, np.random.default_rng(3),
                                   np.random.default_rng(4), joint=True, n_mat=200, n_vec=500)
        self.assertLess(np.nanmean(small["q"]), np.nanmean(big["q"]) - 0.01)

    def test_diagnostic_gates_and_divisor(self):
        """A rank-deficient C_T*(l) is dropped from the joint tail only; with none passing the joint tail is None."""
        d = g.noise_diagnostic([], np.zeros((self.K, self.K)), self.C_stat, 3, np.random.default_rng(5),
                               np.random.default_rng(6), joint=True, n_mat=20, n_vec=500)
        self.assertTrue(np.all(np.isnan(d["q"])))
        self.assertTrue(np.all(np.isfinite(d["pi"])))
        t = g.noise_tails(d, np.full(self.K, 200), 190)
        self.assertEqual(t["joint_divisor"], 0)
        self.assertIsNone(t["joint_tail"])
        self.assertEqual(t["cell_tail"].shape, (self.K,))

    def test_tails_average_binomial_tails(self):
        pi = np.array([[0.6, 0.7], [0.7, 0.6], [0.65, 0.65]])
        d = {"pi": pi, "q": np.array([0.6, np.nan, 0.7])}
        t = g.noise_tails(d, np.array([190, 200]), 185)
        self.assertAlmostEqual(t["cell_tail"][0], np.mean(stats.binom.cdf(190, 300, pi[:, 0])), places=14)
        self.assertEqual(t["joint_divisor"], 2)
        self.assertAlmostEqual(t["joint_tail"], np.mean(stats.binom.cdf(185, 300, [0.6, 0.7])), places=14)

    def test_tails_leave_out_invalid_diagonals(self):
        """Section 4.3: a matrix with an invalid diagonal entry in bin m leaves bin m's average; none valid gives an
        omitted tail (NaN) with divisor 0."""
        pi = np.array([[0.6, np.nan], [np.nan, np.nan], [0.7, np.nan]])
        t = g.noise_tails({"pi": pi, "q": np.full(3, np.nan)}, np.array([190, 200]), None)
        self.assertEqual(list(t["cell_divisor"]), [2, 0])
        self.assertAlmostEqual(t["cell_tail"][0], np.mean(stats.binom.cdf(190, 300, [0.6, 0.7])), places=14)
        self.assertTrue(np.isnan(t["cell_tail"][1]))
        self.assertTrue(np.isnan(t["cell_se"][1]))

    def test_diagnostic_marks_a_zero_diagonal(self):
        """A bin with no variance in any block has a zero C_T*(l) diagonal: NaN in pi there, finite elsewhere."""
        C = self.C_stat.copy()
        C[0, :] = 0.0
        C[:, 0] = 0.0
        d = g.noise_diagnostic([], np.zeros((self.K, self.K)), C, 60, np.random.default_rng(7),
                               np.random.default_rng(8), joint=False, n_mat=5, n_vec=200)
        self.assertTrue(np.all(np.isnan(d["pi"][:, 0])))
        self.assertTrue(np.all(np.isfinite(d["pi"][:, 1:])))

    def test_diagnostic_refuses_a_non_finite_matrix(self):
        """Section 4.6: a non-finite entry in a simulated matrix is a STOP, not an omitted bin."""
        rest = np.zeros((self.K, self.K))
        rest[0, 1] = rest[1, 0] = np.inf
        with self.assertRaises(g.Refusal):
            g.noise_diagnostic([], rest, self.C_stat, 60, np.random.default_rng(7), np.random.default_rng(8),
                               joint=False, n_mat=2, n_vec=50)

    def test_freeze_digest(self):
        d = {"pi": np.full((2, 3), 0.5), "q": np.array([0.6, np.nan])}
        h = g.freeze_digest(d)
        self.assertEqual(h, g.freeze_digest({k: v.copy() for k, v in d.items()}))
        d["pi"][0, 0] = 0.5000000001
        self.assertNotEqual(h, g.freeze_digest(d))

    def test_plugin_size_near_count_boundaries(self):
        """Section 7.2: the size of the plug-in test, with p_used from REF_N vectors, at contents whose threshold
        count sits at, just above and just below a boundary. Exact over the reference estimate's normal law."""
        from scipy.optimize import brentq
        n, a, nmc = 300, g.level(8) / 224, g.REF_N
        z = np.linspace(-6, 6, 2001)
        w = stats.norm.pdf(z)
        w /= w.sum()
        for k0 in (160, 167, 175):
            pi_b = brentq(lambda p: stats.binom.cdf(k0, n, p) - a, 0.3, 0.95)
            for pi in (pi_b - 1e-4, pi_b, pi_b + 1e-4):
                se = math.sqrt(pi * (1 - pi) / nmc)
                size = 0.0
                for zi, wi in zip(z, w):
                    ph = pi + zi * se
                    pu = min(max(ph - 3 * math.sqrt(ph * (1 - ph) / nmc), 0.0), 1.0)
                    k = int(stats.binom.ppf(a, n, pu))
                    while k >= 0 and stats.binom.cdf(k, n, pu) >= a:
                        k -= 1
                    size += wi * (stats.binom.cdf(k, n, pi) if k >= 0 else 0.0)
                self.assertLessEqual(size, a * 1.0001, (k0, pi))

    def test_end_to_end_size(self):
        """Sets of 300 toys from the additive model with C_T exact: the per-bin FAIL rate stays within the level."""
        gauss = self.gauss_rest + self.C_stat
        ref = g.fixed_reference(self.laws, gauss, self.C_T, seed=15, joint=True, n_mc=200_000)
        sig = np.sqrt(np.diag(self.C_T))
        rng = np.random.default_rng(16)
        a, sets = 0.05, 400
        fails = sum(g.verdict(g.coverage_cells(g.fn.simulate(self.laws, gauss, 300, rng), sig, ref["p_used"], a),
                              "coverage-cells") == "FAIL" for _ in range(sets))
        self.assertLessEqual(fails / sets, a + 3 * math.sqrt(a * (1 - a) / sets))

    def test_diagnostic_tail_against_its_discrete_reference(self):
        """Sets sharing one estimated block, drawn from the diagnostic's own model: the per-bin tail is
        super-uniform (P(tail <= u) <= u up to Monte Carlo error), as a discrete lower tail is, not uniform."""
        K, N, sets = 2, 40, 150
        C_stat, gauss_rest = np.eye(K) * 0.6, np.eye(K) * 0.4
        L = g.stat_factor(C_stat)
        rng = np.random.default_rng(17)
        tails = []
        for s in range(sets):
            Ct = gauss_rest + np.cov(rng.standard_normal((N, K)) @ L.T, rowvar=False, ddof=1)
            E = rng.multivariate_normal(np.zeros(K), gauss_rest + C_stat, size=300)
            c = np.sum(np.abs(E) <= np.sqrt(np.diag(Ct)), axis=0)
            d = g.noise_diagnostic([], gauss_rest, C_stat, N, np.random.default_rng(100 + s),
                                   np.random.default_rng(1000 + s), joint=False, n_mat=60, n_vec=2_000)
            tails.append(g.noise_tails(d, c, None)["cell_tail"][0])
        tails = np.array(tails)
        for u in (0.1, 0.25, 0.5):
            self.assertLessEqual(np.mean(tails <= u), u + 3 * math.sqrt(u * (1 - u) / sets))

    def test_joint_gate(self):
        E = np.zeros((300, self.K))
        self.assertIsNone(g.coverage_joint(E, self.C_T, 0.68, 0.01, N=self.K + 31))
        self.assertIsNotNone(g.coverage_joint(E, self.C_T, 0.68, 0.01, N=self.K + 32))
        sing = np.ones((self.K, self.K))
        out = g.coverage_joint(E, sing, 0.68, 0.01, N=2000)
        self.assertEqual(g.verdict(out, "coverage-joint"), "INCONCLUSIVE")
        with self.assertRaises(g.Refusal):
            g.coverage_joint(E, self.C_T, None, 0.01, N=2000)
        scaled = np.diag([1.0, 1e-13] + [1.0] * (self.K - 2))
        self.assertAlmostEqual(g.corr_eig_ratio(scaled), 1.0, places=12)
        self.assertFalse(g.full_rank(scaled))
        self.assertFalse(g.joint_conditioned(scaled))
        self.assertTrue(g.joint_conditioned(self.C_T))
        self.assertEqual(g.verdict(g.coverage_joint(E, scaled, 0.68, 0.01, N=2000), "coverage-joint"), "INCONCLUSIVE")

    def test_matrix_report(self):
        r = g.matrix_report(np.diag([4.0, 1.0, 0.5]))
        self.assertEqual((r["K"], r["rank"]), (3, 3))
        self.assertAlmostEqual(r["cond"], 8.0, places=12)
        self.assertAlmostEqual(r["corr_eig_ratio"], 1.0, places=12)
        A = np.random.default_rng(5).standard_normal((40, 6))
        C = A.T @ A
        self.assertAlmostEqual(g.matrix_report(C)["cond"], np.linalg.cond(C, 2), delta=1e-9 * np.linalg.cond(C, 2))
        r = g.matrix_report(np.diag([1.0, 1e-13, 1.0]))
        self.assertEqual(r["rank"], 2)
        self.assertAlmostEqual(r["cond"], 1e13, delta=1e3)
        r = g.matrix_report(np.ones((3, 3)))
        self.assertEqual(r["rank"], 1)
        self.assertTrue(math.isinf(r["cond"]) or r["cond"] > 1e15)
        r = g.matrix_report(np.zeros((2, 2)))
        self.assertEqual(r["rank"], 0)
        self.assertTrue(math.isnan(r["cond"]))
        r = g.matrix_report(np.array([[1.0, np.nan], [np.nan, 1.0]]))
        self.assertIsNone(r["rank"])
        self.assertTrue(math.isnan(r["cond"]))
        r = g.matrix_report(np.diag([-1.0, 2.0]))
        self.assertEqual(r["rank"], 1)
        self.assertTrue(math.isinf(r["cond"]))
        out = g.coverage_joint(np.zeros((300, self.K)), self.C_T, 0.68, 0.01, N=2000)
        self.assertEqual(out["hartlap_note"], g.HARTLAP_NOTE)
        self.assertIn("guide only", g.HARTLAP_NOTE)


class Controls(unittest.TestCase):
    def test_compare_rerun(self):
        a = {"xsec_flat": np.arange(5.0), "xtrue_flat": np.ones(5)}
        m = {"item": "1", "code_sha256": {"x": "a"}, "slurm_job": "1", "refinement": {"ran": True, "seconds": 3.0}}
        m2 = dict(m, slurm_job="2", refinement={"ran": True, "seconds": 9.0})
        self.assertEqual(g.compare_rerun(a, {k: v.copy() for k, v in a.items()}, m, m2), [])
        self.assertTrue(g.compare_rerun(a, {"xsec_flat": a["xsec_flat"]}, m, m2))
        self.assertTrue(g.compare_rerun(a, dict(a, xsec_flat=a["xsec_flat"].astype(np.float32)), m, m2))
        self.assertTrue(g.compare_rerun(a, dict(a, xsec_flat=a["xsec_flat"].view(np.int64)), m, m2))
        self.assertTrue(g.compare_rerun(a, a, m, dict(m2, code_sha256={"x": "b"})))
        self.assertTrue(g.compare_rerun(a, a, m, dict(m2, refinement={"ran": False, "seconds": 3.0})))
        self.assertTrue(g.compare_rerun(a, a, m, dict(m2, threads=8)))

    def test_per_run_keys_equal_ensemble_common(self):
        # ENSEMBLE §5: the per-run list is bound once; ensemble_common.PER_RUN must equal it, and so must the grader's
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ensemble"))
        try:
            import ensemble_common as ec
        finally:
            sys.path.pop(0)
        ours = tuple(".".join(k) if isinstance(k, tuple) else k for k in g.PER_RUN_KEYS)
        self.assertEqual(sorted(ours), sorted(ec.PER_RUN))
        self.assertEqual(len(ours), 6)

    def test_compare_rerun_presence_and_pins(self):
        a = {"xsec_flat": np.arange(5.0)}
        old = "5adcd576eb46f443fe4133b05044cd315c0eeb0f281e21acee5f2318b4bab248"  # A3 §6
        new, other = "a" * 64, "b" * 64
        m = {"item": "1", "slurm_job": "1", "seconds_unfold": 2.0, "pins_sha256": old}
        r = dict(m, slurm_job="7", seconds_unfold=3.0, pins_sha256=new)
        # a correctly relocated rerun: the exact pair and a PASS relocation verdict
        self.assertEqual(g.compare_rerun(a, a, m, r, pins_pair=(old, new), relocation_verdict="PASS"), [])
        # the same substitution without PASS, or with no verdict
        self.assertTrue(g.compare_rerun(a, a, m, r, pins_pair=(old, new), relocation_verdict="FAIL"))
        self.assertTrue(g.compare_rerun(a, a, m, r, pins_pair=(old, new)))
        # a wrong pair with a receipt that says PASS, on either side
        self.assertTrue(g.compare_rerun(a, a, m, dict(r, pins_sha256=other), pins_pair=(old, new),
                                        relocation_verdict="PASS"))
        self.assertTrue(g.compare_rerun(a, a, dict(m, pins_sha256=other), r, pins_pair=(old, new),
                                        relocation_verdict="PASS"))
        # unchanged pins where the pair is bound, and pins absent on the rerun
        self.assertTrue(g.compare_rerun(a, a, m, dict(r, pins_sha256=old), pins_pair=(old, new),
                                        relocation_verdict="PASS"))
        r_nopins = {k: v for k, v in r.items() if k != "pins_sha256"}
        self.assertTrue(g.compare_rerun(a, a, m, r_nopins, pins_pair=(old, new), relocation_verdict="PASS"))
        # with no bound pair, any pins difference is a mismatch even with PASS
        self.assertTrue(g.compare_rerun(a, a, m, r, relocation_verdict="PASS"))
        # a rerun missing a per-run key its reference holds, or adding one its reference lacks
        r_nojob = {k: v for k, v in r.items() if k != "slurm_job"}
        self.assertTrue(g.compare_rerun(a, a, m, r_nojob, pins_pair=(old, new), relocation_verdict="PASS"))
        self.assertTrue(g.compare_rerun(a, a, m, dict(r, peak_rss_kib=5), pins_pair=(old, new),
                                        relocation_verdict="PASS"))
        self.assertTrue(g.compare_rerun(a, a, dict(m, refinement={"ran": True}),
                                        dict(r, refinement={"ran": True, "seconds": 1.0}), pins_pair=(old, new),
                                        relocation_verdict="PASS"))
        # a key absent from the reference is not equal to the rerun's None (ll5d_b writes flux_table_sha256 = None)
        self.assertTrue(g.compare_rerun(a, a, m, dict(r, flux_table_sha256=None), pins_pair=(old, new),
                                        relocation_verdict="PASS"))
        self.assertTrue(g.compare_rerun(a, a, dict(m, flux_table_sha256=None), r, pins_pair=(old, new),
                                        relocation_verdict="PASS"))
        # a per-run key absent on both sides is not a mismatch
        self.assertNotIn("seconds_load", m)
        # a malformed bound pair is refused
        for bad in [(old, old), (old, "a" * 63), (old.upper(), new)]:
            with self.assertRaises(g.Refusal):
                g.compare_rerun(a, a, m, r, pins_pair=bad, relocation_verdict="PASS")

    @staticmethod
    def _attempt(writer="ll5d_b", job="11", verdict="PASS", prod="c" * 64, ident="d" * 64):
        # the fields ensemble_data.publish_verdict writes into run.json that the receipt check reads
        run = {"schema": "ensemble-data/1", "writer": writer, "slurm_job": job, "verdict": verdict,
               "product_sha256": prod, "product_identity_sha256": ident, "controls": {"C-BIND": {"pass": True}}}
        raw = json.dumps(run, sort_keys=True).encode()
        return raw, hashlib.sha256(raw).hexdigest()

    def _receipt(self, run_sha, **kw):
        r = {"writer": "ll5d_b", "role": "HELDOUT-TOY", "item": "7", "attempt": "a2", "rejected_attempts": ["a1"],
             "run_record_sha256": run_sha, "outcome": "PASS", "product_sha256": "c" * 64,
             "product_identity_sha256": "d" * 64, "node": "nid001", "verdicts": {"C-BIND": "PASS", "A3-6": "PASS"}}
        r.update(kw)
        return r

    def test_receipt_attempts(self):
        raw, sha = self._attempt()
        other, other_sha = self._attempt(job="12")
        prod, ident = "c" * 64, "d" * 64
        # a rejected attempt with a STOP.json, then a valid accepted retry: passes; the rejected one is set aside
        staged = {"a1": {"run": None, "stop": True}, "a2": {"run": raw, "stop": False}}
        self.assertEqual(g.receipt_check(self._receipt(sha), staged, prod, ident), ([], ["a1"]))
        # an authentic product and receipt with a run record from a different attempt
        bad, _ = g.receipt_check(self._receipt(sha), dict(staged, a2={"run": other, "stop": False}), prod, ident)
        self.assertTrue(bad)
        # a STOP.json in the accepted attempt's directory
        self.assertTrue(g.receipt_check(self._receipt(sha), dict(staged, a2={"run": raw, "stop": True}),
                                        prod, ident)[0])
        # the accepted attempt not staged, or named rejected too; an attempt the receipt does not name
        self.assertTrue(g.receipt_check(self._receipt(sha), {"a1": staged["a1"]}, prod, ident)[0])
        self.assertTrue(g.receipt_check(self._receipt(sha, rejected_attempts=["a1", "a2"]), staged, prod, ident)[0])
        self.assertTrue(g.receipt_check(self._receipt(sha), dict(staged, a3={"run": other, "stop": False}),
                                        prod, ident)[0])
        # a verdict other than PASS, no verdicts, a non-PASS outcome, a missing field
        self.assertTrue(g.receipt_check(self._receipt(sha, verdicts={"C-BIND": "PASS", "A3-6": "FAIL"}),
                                        staged, prod, ident)[0])
        self.assertTrue(g.receipt_check(self._receipt(sha, verdicts={}), staged, prod, ident)[0])
        self.assertTrue(g.receipt_check(self._receipt(sha, outcome="FAIL"), staged, prod, ident)[0])
        r = self._receipt(sha)
        del r["node"]
        self.assertTrue(g.receipt_check(r, staged, prod, ident)[0])
        # the staged product is not the one the receipt binds (raw sha256 or recomputed identity)
        self.assertTrue(g.receipt_check(self._receipt(sha), staged, "e" * 64, ident)[0])
        self.assertTrue(g.receipt_check(self._receipt(sha), staged, prod, "e" * 64)[0])
        # a run record that is authentic to the receipt but says FAIL, another writer, or another product
        for kw in ({"verdict": "FAIL"}, {"writer": "s5p_universe"}, {"prod": "e" * 64}, {"ident": "e" * 64}):
            raw2, sha2 = self._attempt(**kw)
            self.assertTrue(g.receipt_check(self._receipt(sha2), dict(staged, a2={"run": raw2, "stop": False}),
                                            prod, ident)[0], kw)
        # a run record that is not a JSON object
        junk = b"[1]"
        self.assertTrue(g.receipt_check(self._receipt(hashlib.sha256(junk).hexdigest()),
                                        dict(staged, a2={"run": junk, "stop": False}), prod, ident)[0])

    def test_class_evidence(self):
        _, sha = self._attempt()
        roster = "f" * 64
        r7 = self._receipt(sha)
        r8 = self._receipt("9" * 64, item="8", attempt="a1", rejected_attempts=[], node="nid002")
        out = {"roster_sha256": roster, "c_complete": "PASS",
               "members": {"ll5d_b/HELDOUT-TOY/7": {"attempt": "a2", "run_record_sha256": sha, "node": "nid001",
                                                    "reference_free": True},
                           "ll5d_b/HELDOUT-TOY/8": {"attempt": "a1", "run_record_sha256": "9" * 64,
                                                    "node": "nid002", "reference_free": True},
                           "ll5d_b/HELDOUT-TOY/9": {"attempt": "a1", "run_record_sha256": "8" * 64,
                                                    "node": "nid002", "reference_free": True}},
               "repeats": [{"member": "ll5d_b/HELDOUT-TOY/7", "node": "nid001", "witness_node": "nid003"},
                           {"member": "ll5d_b/HELDOUT-TOY/9", "node": "nid002", "witness_node": "nid001"}]}
        # a staged subset (7 and 8) of a class of three passes
        self.assertEqual(g.class_check(out, roster, [r7, r8]), [])

        def mod(member, **kw):
            o = json.loads(json.dumps(out))
            o["members"][member].update(kw)
            return o
        # class evidence for the same roster from a different set of attempts, run records or nodes
        self.assertTrue(g.class_check(mod("ll5d_b/HELDOUT-TOY/7", attempt="a1"), roster, [r7, r8]))
        self.assertTrue(g.class_check(mod("ll5d_b/HELDOUT-TOY/7", run_record_sha256="7" * 64), roster, [r7, r8]))
        self.assertTrue(g.class_check(mod("ll5d_b/HELDOUT-TOY/8", node="nid009"), roster, [r7, r8]))
        # a node that differs from the receipt's while every node keeps its witness
        self.assertEqual(g.class_check(mod("ll5d_b/HELDOUT-TOY/8", node="nid001"), roster, [r7]), [])
        self.assertTrue(g.class_check(mod("ll5d_b/HELDOUT-TOY/8", node="nid001"), roster, [r7, r8]))
        # a member not in the class output; another roster; C-COMPLETE not PASS; a missing field
        self.assertTrue(g.class_check(out, roster, [r7, self._receipt(sha, item="10")]))
        self.assertTrue(g.class_check(out, "e" * 64, [r7]))
        self.assertTrue(g.class_check(dict(out, c_complete="FAIL"), roster, [r7]))
        self.assertTrue(g.class_check({k: v for k, v in out.items() if k != "repeats"}, roster, [r7]))
        # repeat coverage: a node with no witness, a witness on the same node, one per writer
        self.assertTrue(g.class_check(dict(out, repeats=out["repeats"][:1]), roster, [r7]))
        same = [dict(out["repeats"][0]), dict(out["repeats"][1], witness_node="nid002")]
        self.assertTrue(g.class_check(dict(out, repeats=same), roster, [r7]))
        lied = [dict(out["repeats"][0]), dict(out["repeats"][1], node="nid001")]
        self.assertTrue(g.class_check(dict(out, repeats=lied), roster, [r7]))
        # a witness that claims a node its member did not run on, and is the only cover of that node
        lied = [dict(out["repeats"][0]), dict(out["repeats"][0], node="nid002")]
        self.assertTrue(g.class_check(dict(out, repeats=lied), roster, [r7]))
        o = mod("ll5d_b/HELDOUT-TOY/8")
        o["members"]["s5p_universe/U/1"] = {"attempt": "a1", "run_record_sha256": "6" * 64, "node": "nid001",
                                            "reference_free": False}
        self.assertTrue(g.class_check(o, roster, [r7]))
        # a reference-checked member's node needs no witness, but a node must be named
        o = mod("ll5d_b/HELDOUT-TOY/8", reference_free=False, node="nid004")
        self.assertEqual(g.class_check(o, roster, [r7]), [])
        self.assertTrue(g.class_check(mod("ll5d_b/HELDOUT-TOY/8", node=None, reference_free=False), roster, [r7]))

    @staticmethod
    def _ensemble_modules():
        here = Path(__file__).resolve().parents[1]
        sys.path[:0] = [str(here / "ensemble"), str(here / "evw5d")]
        try:
            import ensemble_data as ed
            import evw5d as evw
        finally:
            del sys.path[:2]
        return ed, evw

    def _published(self, root, name, job="11", verdict="PASS", stop=False):
        # an attempt directory written by the producer's own publish_verdict
        ed, _ = self._ensemble_modules()
        out = Path(root) / name
        (out / "product").mkdir(parents=True)
        if stop:
            (out / "STOP.json").write_text(json.dumps({"verdict": "STOP", "error": "x"}))
            return out
        raw = b"product bytes " + job.encode()
        (out / "product" / "x.npz").write_bytes(raw)
        prod = hashlib.sha256(raw).hexdigest()
        record = {"schema": ed.SCHEMA, "writer": "ll5d_b", "slurm_job": job, "controls": {},
                  "product_sha256": prod, "product_identity_sha256": "d" * 64}
        ed.publish_verdict(out, record, {"product/x.npz": prod}, verdict)
        return out

    def test_parse_sums_equals_evw5d(self):
        _, evw = self._ensemble_modules()
        good = evw.sums_text({"run.json": "a" * 64, "product/x.npz": "b" * 64})
        for text in (good, good[:-1], good.replace("\n", "\r\n"), good + good.splitlines(True)[0],
                     good.replace("  ", " ", 1), ("A" * 64) + "  p\n", "", "\n"):
            self.assertEqual(g.parse_sums(text), evw.parse_sums(text), repr(text))

    def test_read_accepted_attempt(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            out = self._published(d, "a2")
            staged, digests, problems = g.read_accepted_attempt(out)
            self.assertEqual(problems, [])
            self.assertEqual(staged["run"], (out / "run.json").read_bytes())
            self.assertFalse(staged["stop"])
            self.assertEqual(set(digests), {"product/x.npz", "run.json"})
            # a STOP attempt leaves exactly STOP.json
            st, dg, pr = g.read_accepted_attempt(self._published(d, "a1", stop=True))
            self.assertTrue(st["stop"])
            self.assertIsNone(st["run"])
            # a FAIL verdict
            self.assertTrue(g.read_accepted_attempt(self._published(d, "f", verdict="FAIL"))[2])
            # tampered product, extra file, link, rewritten SHA256SUMS, missing done marker
            for i, harm in enumerate(("tamper", "extra", "link", "listedlink", "sums", "donesha", "doneprod", "remove",
                                      "nodone")):
                o = self._published(d, f"h{i}")
                if harm == "tamper":
                    (o / "product" / "x.npz").write_bytes(b"other")
                elif harm == "extra":
                    (o / "product" / "y.npz").write_bytes(b"y")
                elif harm == "link":
                    (o / "product" / "z.npz").symlink_to(o / "product" / "x.npz")
                elif harm == "listedlink":
                    # a listed product replaced by a link to identical bytes: only the link check sees it
                    twin = Path(d) / f"twin{i}.npz"
                    twin.write_bytes((o / "product" / "x.npz").read_bytes())
                    (o / "product" / "x.npz").unlink()
                    (o / "product" / "x.npz").symlink_to(twin)
                elif harm in ("donesha", "doneprod"):
                    done = json.loads((o / "ensemble_data.done").read_text())
                    if harm == "donesha":
                        done["sha256sums_sha256"] = "e" * 64
                    else:
                        done["products"] = dict(done["products"], **{"run.json": "e" * 64})
                    (o / "ensemble_data.done").write_text(json.dumps(done))
                elif harm == "remove":
                    (o / "product" / "x.npz").unlink()
                elif harm == "sums":
                    (o / "SHA256SUMS").write_text((o / "SHA256SUMS").read_text() + ("e" * 64) + "  extra\n")
                else:
                    (o / "ensemble_data.done").unlink()
                self.assertTrue(g.read_accepted_attempt(o)[2], harm)

    def test_member_attempts_end_to_end(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            a1 = self._published(d, "a1", stop=True)
            a2 = self._published(d, "a2", job="12")
            raw = (a2 / "run.json").read_bytes()
            prod = hashlib.sha256((a2 / "product" / "x.npz").read_bytes()).hexdigest()
            r = self._receipt(hashlib.sha256(raw).hexdigest(), product_sha256=prod)
            attempts, digests, problems = g.member_attempts(r, {"a1": a1, "a2": a2})
            self.assertEqual(problems, [])
            self.assertEqual(digests["product/x.npz"], prod)
            # the rejected attempt is not read: its STOP.json is unseen
            self.assertIsNone(attempts["a1"]["stop"])
            self.assertEqual(g.receipt_check(r, attempts, prod, "d" * 64), ([], ["a1"]))
            # a whole, self-consistent attempt directory of another run staged under the accepted id
            a3 = self._published(d, "a3", job="13")
            attempts, _, problems = g.member_attempts(r, {"a1": a1, "a2": a3})
            self.assertEqual(problems, [])
            self.assertTrue(g.receipt_check(r, attempts, prod, "d" * 64)[0])
            # an authentic product and receipt with a run record from a different attempt
            (a2 / "run.json").write_bytes((a3 / "run.json").read_bytes())
            attempts, _, problems = g.member_attempts(r, {"a1": a1, "a2": a2})
            self.assertTrue(problems)
            self.assertTrue(g.receipt_check(r, attempts, prod, "d" * 64)[0])
            # the accepted attempt not staged
            attempts, _, _ = g.member_attempts(r, {"a1": a1})
            self.assertTrue(g.receipt_check(r, attempts, prod, "d" * 64)[0])

    def _fine_union(self, seed=41):
        rng = np.random.default_rng(seed)
        u = rng.random(int(np.prod(g.shape_of(g.UNION))))
        u[rng.random(u.size) < 0.05] = 0.0
        summed = np.bincount(g.union_to_fine(), weights=u * g.volume(g.UNION),
                             minlength=int(np.prod(g.shape_of(g.FINE))))
        return u, summed / g.volume(g.FINE)

    def test_cf_check(self):
        u, f = self._fine_union()
        self.assertTrue(g.cf_check(u, f, 1e-12)["pass"])
        f2 = f.copy()
        f2[10] *= 1 + 1e-9
        self.assertFalse(g.cf_check(u, f2, 1e-12)["pass"])
        self.assertTrue(g.cf_check(u, f2, 1e-6)["pass"])
        f3, u3 = f.copy(), u.copy()
        j = int(np.flatnonzero(g.union_to_fine() == 0)[0])
        f3[0], u3[j] = 0.0, 1e-300
        self.assertFalse(g.cf_check(u3, f3, 1.0)["zero_ok"])
        with self.assertRaises(g.Refusal):
            g.cf_check(u[:-1], f, 1e-12)

    def test_cf_check_zero_parent_needs_every_daughter_zero(self):
        """The read's counterexample: daughters +1 and -1 (equal contributions) under a zero parent sum to zero."""
        u, f = self._fine_union()
        u2f = g.union_to_fine()
        split = next(k for k in range(f.size) if np.count_nonzero(u2f == k) >= 2)
        d = np.flatnonzero(u2f == split)
        u[d] = 0.0
        vu = g.volume(g.UNION)
        u[d[0]], u[d[1]] = 1.0 / vu[d[0]], -1.0 / vu[d[1]]
        f[split] = 0.0
        out = g.cf_check(u, f, 1.0)
        self.assertFalse(out["zero_ok"])
        self.assertFalse(out["pass"])

    def _cancelling(self, fm):
        """A fine array whose parent contributions within each 16-cell cancel at +-10 while each cell sums to about 1
        (small enough that rounding stays inside the bound), and its union split (each daughter at its parent's
        density)."""
        vf = g.volume(g.FINE)
        f = np.zeros(vf.size)
        for c in range(16):
            ks = np.flatnonzero(fm == c)
            for i, k in enumerate(ks[: 2 * (len(ks) // 2)]):
                f[k] = (10.0 if i % 2 == 0 else -10.0) / vf[k]
            f[ks[0]] += 1.0 / vf[ks[0]]
        return f, f[g.union_to_fine()].copy()

    def test_c16_side_check(self):
        fm = c16_stand_in()
        u, f = self._fine_union()
        out = g.c16_side_check(u, f, fm)
        self.assertTrue(out["pass"])
        f, u = self._cancelling(fm)
        self.assertTrue(g.c16_side_check(u, f, fm)["pass"])
        bad = u * (1 + 5e-13 * np.sign(u))               # each parent within 1e-12, magnitudes grown: conservation
        self.assertTrue(g.cf_check(bad, f, 1e-12)["pass"])
        out = g.c16_side_check(bad, f, fm)
        self.assertFalse(out["pass"])                     # the cells cancel: the 16-cell bound sees it
        self.assertGreater(out["max_abs"], 1e-12 * out["scale"])
        mask_err = u.copy()
        mask_err[int(np.flatnonzero(~g.omega_mask(g.UNION))[0])] += 1.0
        self.assertTrue(g.c16_side_check(mask_err, f, fm)["pass"])   # outside Omega_u is not summed
        nan = u.copy()
        nan[int(np.flatnonzero(g.omega_mask(g.UNION))[0])] = np.nan
        self.assertFalse(g.c16_side_check(nan, f, fm)["pass"])

    def test_lateral_resum(self):
        """Delta_b formed independently: the union endpoints summed to the fine grid, the MINOS rescale at each fine
        bin's pT by s1_assemble.pt_index, then the fine 16-cell map."""
        import s1_assemble as sa
        fm = c16_stand_in()
        rng = np.random.default_rng(7)
        n_u = int(np.prod(g.shape_of(g.UNION)))
        npt = len(g.FINE["pt"]) - 1
        scale = 1.0 + 0.1 * rng.random((2, npt))
        ends = {b: (rng.random(n_u), rng.random(n_u)) for b in ("flux", "MINOS")}
        vu, vf = g.volume(g.UNION), g.volume(g.FINE)
        pti = sa.pt_index()

        def fine(x):
            return np.bincount(g.union_to_fine(), weights=x * vu, minlength=vf.size) / vf
        delta = {}
        for b, (x0, x1) in ends.items():
            f0, f1 = fine(x0), fine(x1)
            if b == "MINOS":
                f0, f1 = f0 * scale[0][pti], f1 * scale[1][pti]
            delta[b] = g.project(f1 - f0, g.Binning("C16", "fine", fm, 16), vf)
        out = g.lateral_resum_check(ends, delta, fm, "MINOS", scale)
        self.assertLessEqual(max(out.values()), 1e-12)
        for why, e, d, s in (("endpoint order", {**ends, "flux": ends["flux"][::-1]}, delta, scale),
                             ("MINOS factors swapped", ends, delta, scale[::-1]),
                             ("MINOS unscaled", ends, delta, np.ones_like(scale)),
                             ("a band missing", {"flux": ends["flux"]}, delta, scale)):
            with self.subTest(why), self.assertRaises(g.Refusal):
                g.lateral_resum_check(e, d, fm, "MINOS", s)
        self.assertEqual(g.lateral_resum_check({"flux": ends["flux"]}, {"flux": delta["flux"]}, fm, "MINOS", scale),
                         {"flux": out["flux"]})                 # only the named band is rescaled

    def test_seed_control(self):
        u, f = self._fine_union(42)
        self.assertTrue(g.seed_control(f, f.copy(), u, u.copy()))
        f2 = f.copy()
        f2[int(np.flatnonzero(g.omega_mask(g.FINE))[0])] += 1e-15
        self.assertFalse(g.seed_control(f, f2, u, u))
        u2 = u.copy()
        out = int(np.flatnonzero(~g.omega_mask(g.UNION))[0])
        u2[out] += 1.0                                   # outside Omega_u: not compared
        self.assertTrue(g.seed_control(f, f, u, u2))
        u2[int(np.flatnonzero(g.omega_mask(g.UNION))[0])] += 1e-15
        self.assertFalse(g.seed_control(f, f, u, u2))


class Maps(unittest.TestCase):
    def test_real_fine_map_passes(self):
        import s1_assemble as sa
        fm = sa.fine_map(g.H2_DEFINITION)
        out = g.maps_check(fm, g.binnings(fm))
        self.assertTrue(out["fine_map_sha256"].startswith("930326a3"))
        self.assertEqual(len(out["binnings"]), len(g.BINNINGS))

    def test_refusals(self):
        fm = c16_stand_in()
        bs = g.binnings(fm)
        with self.assertRaises(g.Refusal):
            g.maps_check(fm, bs)                                      # not the pinned map
        pin = g.fine_map_digest(fm)
        self.assertTrue(g.maps_check(fm, bs, pinned=pin)["pass"])
        b = bs["P-W"]
        hole = b.index.copy()
        hole[np.flatnonzero(hole >= 0)[0]] = -1
        over = b.index.copy()
        over[np.flatnonzero(over >= 0)[0]] = b.n_bins
        for idx in (hole, over):
            with self.assertRaisesRegex(g.Refusal, "P-W: not a partition"):
                g.maps_check(fm, dict(bs, **{"P-W": g.Binning("P-W", "fine", idx, b.n_bins)}), pinned=pin)
        u = bs["M224-pub"]
        with self.assertRaisesRegex(g.Refusal, "M224-pub: not a partition"):
            g.maps_check(fm, dict(bs, **{"M224-pub": g.Binning("M224-pub", "fine", u.index, u.n_bins)}), pinned=pin)

    def test_matrix_and_union_relation(self):
        from unittest import mock
        fm = c16_stand_in()
        bs = g.binnings(fm)
        pin = g.fine_map_digest(fm)
        real = g.Binning.matrix
        with mock.patch.object(g.Binning, "matrix", lambda self, vol, keep=None: 1.5 * real(self, vol, keep)):
            with self.assertRaisesRegex(g.Refusal, "do not sum to vol"):
                g.maps_check(fm, bs, pinned=pin)
        parent = g.union_to_fine()
        fom, uom = g.omega_mask(g.FINE), g.omega_mask(g.UNION)
        outside = parent.copy()
        outside[np.flatnonzero(uom)[0]] = np.flatnonzero(~fom)[0]
        with mock.patch.object(g, "union_to_fine", lambda: outside):
            with self.assertRaisesRegex(g.Refusal, "parent outside Omega"):
                g.maps_check(fm, bs, pinned=pin)
        moved = parent.copy()
        i = np.flatnonzero(uom)[0]
        moved[i] = next(int(j) for j in np.flatnonzero(fom) if j != parent[i])
        with mock.patch.object(g, "union_to_fine", lambda: moved):
            with self.assertRaisesRegex(g.Refusal, "daughters' volumes"):
                g.maps_check(fm, bs, pinned=pin)


class InputsAndSigns(unittest.TestCase):
    def _rows(self):
        exp = {"BAND": 2, "HELDOUT-TOY": 1}
        head = "role\tfile_name\tsha256\tbytes"
        body = ["BAND\ta.npz\t" + "a" * 64 + "\t10", "BAND\tb.npz\t" + "b" * 64 + "\t11",
                "HELDOUT-TOY\tc.npz\t" + "c" * 64 + "\t12", "NOT-USED\td.npz\t" + "d" * 64 + "\t13"]
        found = {"a.npz": ("a" * 64, 10), "b.npz": ("b" * 64, 11), "c.npz": ("c" * 64, 12)}
        return g.read_inputs("\n".join([head] + body) + "\n"), found, exp

    def test_inputs_pass(self):
        rows, found, exp = self._rows()
        self.assertEqual(g.inputs_check(rows, found, exp)["counts"], exp)

    def test_inputs_refusals(self):
        rows, found, exp = self._rows()
        for f in ({k: v for k, v in found.items() if k != "a.npz"},          # missing
                  dict(found, **{"d.npz": ("d" * 64, 13)}),                   # unlisted (a NOT-USED file found)
                  dict(found, **{"a.npz": ("e" * 64, 10)}),                   # sha256
                  dict(found, **{"a.npz": ("a" * 64, 9)})):                   # bytes
            with self.assertRaises(g.Refusal):
                g.inputs_check(rows, f, exp)
        with self.assertRaises(g.Refusal):
            g.inputs_check(rows, found, {"BAND": 2, "HELDOUT-TOY": 2})       # counts
        with self.assertRaises(g.Refusal):
            g.inputs_check(rows + [dict(rows[0])], found, {"BAND": 3, "HELDOUT-TOY": 1})   # repeated
        with self.assertRaises(g.Refusal):
            g.read_inputs("role\tfile_name\nBAND\n")

    def test_real_inputs_counts(self):
        p = (Path(__file__).resolve().parents[2] / "docs/orchestration/state/measurement-paper/5d-community-20261024"
             / "v2-fine2d-closure-20261207/INPUTS.tsv")
        if not p.exists():
            self.skipTest("INPUTS.tsv is on the declaration branch")
        rows = g.read_inputs(p.read_text())
        found = {r["file_name"]: (r["sha256"], int(r["bytes"])) for r in rows if r["role"] in g.USED_ROLES}
        self.assertEqual(g.inputs_check(rows, found)["counts"], g.USED_ROLES)

    def test_signs(self):
        K = 4
        tested = np.array([True, True, True, False])
        ok = dict(F=np.ones(K), Xhat=np.ones(K), T=np.ones((3, K)), Ux0=np.ones(K), UTP=np.ones(K), period_mean=1.0)
        self.assertEqual(g.signs_check(tested, **ok)["tested"], 3)
        bad_untested = dict(ok, F=np.array([1.0, 1.0, 1.0, -1.0]))
        self.assertTrue(g.signs_check(tested, **bad_untested)["pass"])
        for k, v in (("F", np.array([1.0, 0.0, 1.0, 1.0])), ("Xhat", np.array([1.0, np.nan, 1.0, 1.0])),
                     ("T", np.array([[1.0] * K, [1.0] * K, [1.0, 1.0, -2.0, 1.0]])),
                     ("Ux0", np.array([np.inf, 1.0, 1.0, 1.0])), ("UTP", np.array([1.0, 1.0, 0.0, 1.0])),
                     ("period_mean", 0.0), ("period_mean", float("nan"))):
            with self.assertRaises(g.Refusal):
                g.signs_check(tested, **dict(ok, **{k: v}))


class Families(unittest.TestCase):
    K_MAX = {"C16": 16, "M224": 224, "M224-pub": 224, "P-pT": 14, "P-pz": 16, "P-Eav": 7, "P-q3": 7, "P-W": 6,
             "J-Eav-W": 42, "J-Eav-q3": 49, "J-q3-W": 42, "J-pT-Eav": 98, "J-pT-q3": 98, "J-pT-W": 84,
             "J-pz-Eav": 112, "J-pz-q3": 112, "J-pz-W": 96}

    def test_counts_of_section_4_6(self):
        f50 = g.family_list(self.K_MAX, {"50": 50})
        self.assertEqual(sum(f.primary for f in f50), 304)
        self.assertEqual(sum(not f.primary for f in f50), 114)
        fN = g.family_list(self.K_MAX, {"N": 2000})
        self.assertEqual(sum(f.primary and f.kind.startswith("coverage") for f in fN), 68)
        self.assertAlmostEqual(304 * g.level(len(g.BINNINGS)), 304 * 0.01 / 17, places=15)

    def test_gate_ceilings(self):
        """Every binning at K = 6 (all gates open): 20 primary per binning in branch 50, 24 with branch N."""
        K = {b: 6 for b in g.BINNINGS}
        self.assertEqual(sum(f.primary for f in g.family_list(K, {"50": 50})), 340)
        self.assertEqual(sum(f.primary for f in g.family_list(K, {"50": 50, "N": 2000})), 408)

    def test_k_zero_drops_binning(self):
        K = dict(self.K_MAX, **{"P-W": 0})
        self.assertFalse(any(f.binning == "P-W" for f in g.family_list(K, {"50": 50})))


class SurrogateC16(unittest.TestCase):
    """Control 5 (b) and (c) against LL5D's own code: fd_1b_score.surrogate, called as ll5d_b.py:613 calls it, with
    rm["deltas"] built as ll5d_b.remade builds it (:445-449) from S1's block (1/4) Delta Delta^T."""

    @classmethod
    def setUpClass(cls):
        import fd_1b_score as fs
        import s1_assemble as sa
        cls.fs, cls.bands, cls.norm = fs, sa.LATERAL_BANDS, sa.NORM_FRACTION

    @staticmethod
    def remade_deltas(blocks: dict) -> dict:
        """ll5d_b.py:445-449: v = B[:, k] / sqrt(B[k, k]) at k = argmax diag(B); deltas = 2 v."""
        out = {}
        for b, B in blocks.items():
            k = int(np.argmax(np.diag(B)))
            v = B[:, k] / math.sqrt(B[k, k]) if B[k, k] > 0 else np.zeros(B.shape[0])
            out[b] = 2 * v
        return out

    def world(self, flip: str | None = None, seed: int = 3, n_toys: int = 6):
        rng = np.random.default_rng(seed)
        K = 16
        X_T, F = rng.uniform(1.0, 2.0, K), rng.uniform(0.8, 1.2, K)
        delta = {}
        for b in self.bands:
            d = rng.normal(0.0, 0.05, K)
            k = int(np.argmax(np.abs(d)))
            d[k] = abs(d[k]) * (-1.0 if b == flip else 1.0)      # the pivot's sign: negative only for ``flip``
            delta[b] = d
        blocks = {b: 0.25 * np.outer(d, d) for b, d in delta.items()}
        X_raw = rng.uniform(1.0, 2.0, (n_toys, K))
        s = {b: rng.choice([-1.0, 1.0], n_toys) for b in self.bands}
        z = rng.normal(0.0, 1.0, n_toys)
        draws = [{"lateral_s": {b: s[b][t] for b in self.bands}, "normalization_z": z[t]} for t in range(n_toys)]
        rm_deltas = self.remade_deltas(blocks)
        ref = self.fs.surrogate(X_raw.copy(), draws, rm_deltas, F, X_T)
        return dict(X_T=X_T, F=F, delta=delta, X_raw=X_raw, s=s, z=z, rm_deltas=rm_deltas, ref=ref)

    def ours(self, w, eps, delta=None):
        return g.surrogate(w["X_raw"], w["s"], w["z"], eps, w["delta"] if delta is None else delta, w["F"],
                           w["X_T"], self.norm)

    def test_matches_ll5d_at_c16(self):
        w = self.world()
        eps = g.lateral_signs({b: d / 2 for b, d in w["rm_deltas"].items()}, w["delta"])
        self.assertEqual(set(eps.values()), {1})
        self.assertLessEqual(g.surrogate_c16_check(self.ours(w, eps), w["ref"]), 1e-12)

    def test_negative_pivot_needs_its_sign(self):
        """A pair whose largest-magnitude entry is negative: rm["deltas"] is flipped against endpoint 1 - 0, so the
        frozen sign is -1; grading with +1 (a C-LAT-only check) fails C-SURR."""
        b0 = self.bands[0]
        w = self.world(flip=b0)
        eps = g.lateral_signs({b: d / 2 for b, d in w["rm_deltas"].items()}, w["delta"])
        self.assertEqual(eps[b0], -1)
        self.assertLessEqual(g.surrogate_c16_check(self.ours(w, eps), w["ref"]), 1e-12)
        with self.assertRaises(g.Refusal):
            g.surrogate_c16_check(self.ours(w, {b: 1 for b in eps}), w["ref"])

    def test_reversed_endpoints_fail(self):
        """A grading path that takes endpoint 0 - 1 while eps_b stays frozen from Delta_ref fails."""
        w = self.world()
        eps = g.lateral_signs({b: d / 2 for b, d in w["rm_deltas"].items()}, w["delta"])
        rev = {b: -d for b, d in w["delta"].items()}
        with self.assertRaises(g.Refusal):
            g.surrogate_c16_check(self.ours(w, eps, rev), w["ref"])

    def test_bound_is_1e12_of_the_toys_largest_entry(self):
        """A miss of 1e-13 of a toy's largest entry passes; 1e-10 is refused."""
        w = self.world()
        ref = w["ref"]
        scale = np.max(np.abs(ref), axis=1)
        near, far = ref.copy(), ref.copy()
        near[2, 5] += 1e-13 * scale[2]
        far[2, 5] += 1e-10 * scale[2]
        self.assertLessEqual(g.surrogate_c16_check(near, ref), 1e-12)
        with self.assertRaises(g.Refusal):
            g.surrogate_c16_check(far, ref)

    def test_union_path_matches_and_transfer_before_projection_fails(self):
        """Control 5 (d): union ingredients whose transfer ratio differs between the slivers of a cell. Projected
        first, the surrogate equals LL5D's on the parent-conserved fine operands; transferred first, it fails."""
        rng = np.random.default_rng(11)
        fm = c16_stand_in()
        bu, bf = g.c16_union(fm), g.Binning("C16", "fine", fm, 16)
        vu, vf = g.volume(g.UNION), g.volume(g.FINE)
        u2f, nf = g.union_to_fine(), vf.size

        def to_fine(xu):                     # parent conservation, C-UNION (a)
            xu = np.atleast_2d(xu)
            out = np.stack([np.bincount(u2f, weights=r * vu, minlength=nf) for r in xu]) / vf
            return out if out.shape[0] > 1 else out[0]

        n = 4
        xT_u, f_u = rng.uniform(1.0, 2.0, vu.size), rng.uniform(0.8, 1.2, vu.size)
        xr_u = rng.uniform(1.0, 2.0, (n, vu.size))
        delta_u = {b: rng.normal(0.0, 0.05, vu.size) for b in self.bands}
        s = {b: rng.choice([-1.0, 1.0], n) for b in self.bands}
        z = rng.normal(0.0, 1.0, n)
        draws = [{"lateral_s": {b: s[b][t] for b in self.bands}, "normalization_z": z[t]} for t in range(n)]
        P = lambda x: g.project(x, bf, vf)
        D16 = {b: P(to_fine(d)) for b, d in delta_u.items()}
        rm_deltas = self.remade_deltas({b: 0.25 * np.outer(d, d) for b, d in D16.items()})
        ref = self.fs.surrogate(P(to_fine(xr_u)), draws, rm_deltas, P(to_fine(f_u)), P(to_fine(xT_u)))
        eps = g.lateral_signs({b: d / 2 for b, d in rm_deltas.items()}, D16)
        ours = g.surrogate_union(bu, xr_u, s, z, eps, delta_u, xT_u, f_u, self.norm)
        self.assertLessEqual(g.surrogate_c16_check(ours, ref), 1e-12)
        Q = lambda x: g.project(x, bu, vu)
        lat = sum(s[b][:, None] * (eps[b] * delta_u[b] * xT_u / f_u / 2.0)[None, :] for b in self.bands)
        before = (Q(xr_u + lat)) * (1.0 + self.norm * z)[:, None]
        with self.assertRaises(g.Refusal):
            g.surrogate_c16_check(before, ref)

    def union_world(self, flip: str | None = None, seed: int = 21, n: int = 4):
        """Union ingredients, their parent-conserved fine counterparts, and LL5D's strict reference at C16."""
        rng = np.random.default_rng(seed)
        fm = c16_stand_in()
        w = dict(bu=g.c16_union(fm), bf=g.Binning("C16", "fine", fm, 16), vu=g.volume(g.UNION), vf=g.volume(g.FINE))
        u2f = g.union_to_fine()

        def to_fine(xu):                     # parent conservation, C-UNION (a)
            xu = np.atleast_2d(xu)
            out = np.stack([np.bincount(u2f, weights=r * w["vu"], minlength=w["vf"].size) for r in xu]) / w["vf"]
            return out if out.shape[0] > 1 else out[0]

        P = lambda x: g.project(x, w["bf"], w["vf"])
        w.update(xT=rng.uniform(1.0, 2.0, w["vu"].size), f=rng.uniform(0.8, 1.2, w["vu"].size),
                 xr=rng.uniform(1.0, 2.0, (n, w["vu"].size)),
                 s={b: rng.choice([-1.0, 1.0], n) for b in self.bands}, z=rng.normal(0.0, 1.0, n))
        delta = {}
        for b in self.bands:
            d = rng.normal(0.0, 0.05, w["vu"].size)
            D = P(to_fine(d))
            k = int(np.argmax(np.abs(D)))
            if (D[k] < 0) != (b == flip):    # make the 16-cell pivot negative only for ``flip``
                d = -d
            delta[b] = d
        w["delta"] = delta
        D16 = {b: P(to_fine(d)) for b, d in delta.items()}
        draws = [{"lateral_s": {b: w["s"][b][t] for b in self.bands}, "normalization_z": w["z"][t]} for t in range(n)]
        w["rm"] = self.remade_deltas({b: 0.25 * np.outer(d, d) for b, d in D16.items()})
        w["ref"] = self.fs.surrogate(P(to_fine(w["xr"])), draws, w["rm"], P(to_fine(w["f"])), P(to_fine(w["xT"])))
        w["eps"] = g.lateral_signs({b: d / 2 for b, d in w["rm"].items()}, D16)
        w["ours"] = lambda xT=None, f=None, eps=None: g.surrogate_union(
            w["bu"], w["xr"], w["s"], w["z"], w["eps"] if eps is None else eps, w["delta"],
            w["xT"] if xT is None else xT, w["f"] if f is None else f, self.norm)
        return w

    def test_union_negative_pivot_and_substituted_centrals(self):
        """Control 5 (d): an isolated negative-pivot band passes only with eps = -1; a distinguishable tune truth for
        x_T, or another data central for f, is refused."""
        b0 = self.bands[0]
        w = self.union_world(flip=b0)
        self.assertEqual(w["eps"][b0], -1)
        self.assertEqual({w["eps"][b] for b in self.bands[1:]}, {1})
        self.assertLessEqual(g.surrogate_c16_check(w["ours"](), w["ref"]), 1e-12)
        with self.assertRaises(g.Refusal):
            g.surrogate_c16_check(w["ours"](eps={b: 1 for b in self.bands}), w["ref"])
        with self.assertRaises(g.Refusal):
            g.surrogate_c16_check(w["ours"](xT=w["xT"] * 1.25), w["ref"])
        with self.assertRaises(g.Refusal):
            g.surrogate_c16_check(w["ours"](f=w["f"][::-1].copy()), w["ref"])

    def test_union_early_transfer_cannot_cancel(self):
        """An early transfer whose change cannot cancel inside a cell: f = 1, every shift Delta_b = 0.01 x_T > 0 and every
        draw s_b = +1. Per cell, early - late = 0.005 n_b (sum x_T^2 vol - (sum x_T vol)^2 / sum vol) > 0 (Cauchy-Schwarz,
        x_T varying), so transferring before projection raises every cell and is refused."""
        w = self.union_world()
        nt, nu = w["xr"].shape
        f = np.ones(nu)
        delta = {b: 0.01 * w["xT"] for b in self.bands}
        s = {b: np.ones(nt) for b in self.bands}
        eps = {b: 1 for b in self.bands}
        late = g.surrogate_union(w["bu"], w["xr"], s, w["z"], eps, delta, w["xT"], f, self.norm)
        Q = lambda x: g.project(x, w["bu"], w["vu"])
        lat = sum(s[b][:, None] * (delta[b] * w["xT"] / f / 2.0)[None, :] for b in self.bands)
        early = Q(w["xr"] + lat) * (1.0 + self.norm * w["z"])[:, None]
        scale = (1.0 + self.norm * w["z"])[:, None]
        self.assertTrue(np.all((early - late) / scale > 0))
        with self.assertRaises(g.Refusal):
            g.surrogate_c16_check(early, late)

    def test_vanished_block_and_no_sign(self):
        w = self.world()
        v = {b: d / 2 for b, d in w["rm_deltas"].items()}
        v[self.bands[1]] = np.zeros(16)
        with self.assertRaises(g.Refusal):           # exact-zero rule: a vanished band needs Delta_ref == 0
            g.lateral_signs(v, w["delta"])
        delta = dict(w["delta"])
        delta[self.bands[1]] = np.zeros(16)
        self.assertIsNone(g.lateral_signs(v, delta)[self.bands[1]])
        delta[self.bands[1]] = np.zeros(16)
        delta[self.bands[1]][3] = 1e-300            # any non-zero entry, however small, fails
        with self.assertRaises(g.Refusal):
            g.lateral_signs(v, delta)
        delta[self.bands[1]] = np.zeros(16)
        v[self.bands[2]] = v[self.bands[2]] * 1.001
        with self.assertRaises(g.Refusal):
            g.lateral_signs(v, delta)


class DeltaRead(unittest.TestCase):
    """The delta read's reproductions (reads/driver-code-delta-1)."""

    def _overflow(self, fm):
        """Three fine bins of one 16-cell cell, at one parent pT that the union grid splits, at +M, +M, -M (density
        times volume, M = 0.9e308): every density and the parent check are finite, the fine cell sum overflows
        (M + M first) and the union cell sum, its half-daughters interleaved, does not."""
        vf, u2f = g.volume(g.FINE), g.union_to_fine()
        pt = g.axis_indices(g.FINE)[0]
        split = np.bincount(u2f, minlength=vf.size) >= 2
        for c in range(16):
            ks = np.flatnonzero((fm == c) & split & (vf >= 1))
            for p in np.unique(pt[ks]):
                row = ks[pt[ks] == p][:3]
                if len(row) == 3:
                    f = np.zeros(vf.size)
                    f[row] = np.array([0.9e308, 0.9e308, -0.9e308]) / vf[row]
                    return f, f[u2f].copy()
        raise AssertionError("no cell with three split bins at one pT")

    def test_c16_refuses_an_infinite_discrepancy(self):
        """BLOCKER 4: finite densities that pass parent conservation and overflow only the fine C16 sum."""
        fm = c16_stand_in()
        f, u = self._overflow(fm)
        self.assertTrue(np.all(np.isfinite(f)) and np.all(np.isfinite(u)))
        self.assertTrue(g.cf_check(u, f, 1e-12)["pass"])
        with np.errstate(over="ignore", invalid="ignore"):
            out = g.c16_side_check(u, f, fm)
        self.assertFalse(out["pass"])
        self.assertFalse(np.isfinite(out["scale"]))

    def test_c16_passes_all_zero(self):
        fm = c16_stand_in()
        z = np.zeros(int(np.prod(g.shape_of(g.UNION))))
        self.assertTrue(g.c16_side_check(z, np.zeros(int(np.prod(g.shape_of(g.FINE)))), fm)["pass"])

    def test_c_lat_refuses_a_surplus_endpoint(self):
        """MAJOR: a third, all-NaN endpoint appended to a valid non-MINOS pair."""
        fm = c16_stand_in()
        rng = np.random.default_rng(9)
        n_u = int(np.prod(g.shape_of(g.UNION)))
        npt = len(g.FINE["pt"]) - 1
        x0, x1 = rng.random(n_u), rng.random(n_u)
        vu, vf = g.volume(g.UNION), g.volume(g.FINE)

        def fine(x):
            return np.bincount(g.union_to_fine(), weights=x * vu, minlength=vf.size) / vf
        delta = {"flux": g.project(fine(x1) - fine(x0), g.Binning("C16", "fine", fm, 16), vf)}
        scale = np.ones((2, npt))
        self.assertLessEqual(g.lateral_resum_check({"flux": (x0, x1)}, delta, fm, "MINOS", scale)["flux"], 1e-12)
        for ends in ((x0, x1, np.full(n_u, np.nan)), (x0,)):
            with self.subTest(n=len(ends)), self.assertRaisesRegex(g.Refusal, "endpoints"):
                g.lateral_resum_check({"flux": ends}, delta, fm, "MINOS", scale)


if __name__ == "__main__":
    unittest.main()
