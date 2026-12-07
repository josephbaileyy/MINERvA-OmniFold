"""Tests for v2_f2d_grade (V2-F2D DECLARATION rev 3), on synthetic fixtures only."""
from __future__ import annotations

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

    def test_omega_sizes(self):
        self.assertEqual(int(g.omega_mask(g.FINE).sum()), 63_168)
        self.assertEqual(int((~g.omega_mask(g.FINE)).sum()), 2_688)
        self.assertEqual(int(g.omega_mask(g.UNION).sum()), 76_272)

    def test_binnings_partition_omega(self):
        bs = g.binnings(c16_stand_in())
        self.assertEqual({k: b.n_bins for k, b in bs.items()},
                         {"C16": 16, "M224": 224, "M224-pub": 224, "P-pT": 14, "P-pz": 16, "P-Eav": 7, "P-q3": 7,
                          "P-W": 6})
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

    def test_large_N_matches_fixed_reference(self):
        """With N very large the re-estimated reference equals LL5D's fixed-C_T content."""
        from fd_1b_null import null_contents
        ref = g.coverage_reference(self.laws, self.gauss_rest, self.C_stat, 200_000, np.random.SeedSequence(1),
                                   joint=True, n_outer=20, n_inner=20_000)
        fixed = null_contents(self.laws, self.gauss_rest + self.C_stat, self.C_T, n_mc=400_000, seed=2)
        self.assertTrue(np.allclose(ref["p_cell"], fixed["p_cell"], atol=0.01))
        self.assertAlmostEqual(ref["q_joint"], fixed["q_joint"], delta=0.01)

    def test_small_N_lowers_joint_content(self):
        big = g.coverage_reference(self.laws, self.gauss_rest, self.C_stat, 100_000, np.random.SeedSequence(3),
                                   joint=True, n_outer=20, n_inner=5_000)
        small = g.coverage_reference(self.laws, self.gauss_rest, self.C_stat, 40, np.random.SeedSequence(3),
                                     joint=True, n_outer=200, n_inner=500)
        self.assertLess(small["q_joint"], big["q_joint"] - 0.01)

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

    def test_joint_gate(self):
        E = np.zeros((300, self.K))
        self.assertIsNone(g.coverage_joint(E, self.C_T, 0.68, 0.01, N=self.K + 31, all_conditioned=True))
        self.assertIsNotNone(g.coverage_joint(E, self.C_T, 0.68, 0.01, N=self.K + 32, all_conditioned=True))
        out = g.coverage_joint(E, self.C_T, 0.68, 0.01, N=2000, all_conditioned=False)
        self.assertEqual(g.verdict(out, "coverage-joint"), "INCONCLUSIVE")


class Families(unittest.TestCase):
    K_MAX = {"C16": 16, "M224": 224, "M224-pub": 224, "P-pT": 14, "P-pz": 16, "P-Eav": 7, "P-q3": 7, "P-W": 6}

    def test_counts_of_section_4_6(self):
        f50 = g.family_list(self.K_MAX, {"50": 50})
        self.assertEqual(sum(f.primary for f in f50), 151)
        self.assertEqual(sum(not f.primary for f in f50), 151 - 8 * 11 - 3)
        fN = g.family_list(self.K_MAX, {"N": 2000})
        self.assertEqual(sum(f.primary and f.kind.startswith("coverage") for f in fN), 32)
        self.assertAlmostEqual(151 * g.level(8), 0.18875)

    def test_k_zero_drops_binning(self):
        K = dict(self.K_MAX, **{"P-W": 0})
        self.assertFalse(any(f.binning == "P-W" for f in g.family_list(K, {"50": 50})))


if __name__ == "__main__":
    unittest.main()
