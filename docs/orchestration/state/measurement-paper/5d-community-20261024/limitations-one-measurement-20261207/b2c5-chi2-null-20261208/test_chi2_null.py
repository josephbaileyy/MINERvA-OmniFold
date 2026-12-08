"""Tests of chi2_null.py with known answers. Run: python3 -B test_chi2_null.py"""
import math
import os
import sys
import unittest

import numpy as np
from scipy import stats

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import chi2_null as M  # noqa: E402

KW = dict(rank_rel=1e-12, eig_ratio=1e-10, self_check_n=400, self_check_z=4.0)


def spd(K, seed, floor=0.3):
    X = np.random.default_rng(seed).standard_normal((K, K))
    return X @ X.T / K + floor * np.eye(K)


def gauss(C):
    L = M.stat_factor(C)
    return lambda rng, m: rng.standard_normal((m, L.shape[1])) @ L.T


def run(delta, C_rest, C_stat, N, draw=None, n_null=500, root=None, **kw):
    a = dict(KW, **kw)
    return M.chi2_null(delta, C_rest, C_stat, N, draw=draw if draw is not None else gauss(C_rest + C_stat),
                       n_null=n_null, root=root if root is not None else np.random.SeedSequence(11), **a)


class Laws(unittest.TestCase):
    def test_pure_null_is_hotelling(self):
        # C_rest = 0 and delta* ~ N(0, C_stat): T* = x^T S*^-1 x, Hotelling's law exactly, at any C_stat
        K, N, n = 6, 20, 20000
        C = spd(K, 1)
        r = run(np.zeros(K), np.zeros((K, K)), C, N, n_null=n, root=np.random.SeedSequence(3))
        for lev, q in r["quantiles"].items():
            p = float(lev)
            law = M.hotelling_ppf(p, N, K)
            # the law's CDF at the empirical quantile must be within 5 binomial SE of the level
            F = stats.f.cdf(q * (N - K) / ((N - 1) * K), K, N - K)
            self.assertLess(abs(F - p), 5 * math.sqrt(p * (1 - p) / n), (lev, q, law))
        # and it is NOT chi2(K): at N = 20, K = 6 the 0.95 quantiles differ by far more than MC error
        self.assertGreater(r["quantiles"]["0.95"], 1.5 * stats.chi2.ppf(0.95, K))

    def test_fixed_block_dominates_gives_chi2(self):
        # C_rest >> C_stat: C* ~ C_rest, delta* ~ N(0, C_rest + C_stat): T* ~ chi2(K) nearly; kills "C_rest dropped"
        K, N, n = 6, 10, 20000
        C_rest, C_stat = 100 * spd(K, 2), 1e-3 * spd(K, 3)
        r = run(np.zeros(K), C_rest, C_stat, N, n_null=n)
        self.assertAlmostEqual(r["quantiles"]["0.95"] / stats.chi2.ppf(0.95, K), 1.0, delta=0.05)

    def test_p_uniform_under_the_null(self):
        # pure case: Hotelling's T is pivotal, so the plug-in null is exact and p is uniform (up to MC)
        K, N = 5, 30
        truth = spd(K, 4)
        L = M.stat_factor(truth)
        rng = np.random.default_rng(99)
        ps = []
        for e in range(150):
            S = M.sample_cov(L, N, rng)
            d = rng.standard_normal(K) @ L.T
            ps.append(run(d, np.zeros((K, K)), S, N, n_null=300, root=np.random.SeedSequence([5, e]),
                          self_check_n=10)["p_emp"])
        self.assertGreater(stats.kstest(ps, "uniform").pvalue, 1e-3)

    def test_p_convention_and_se(self):
        K, N = 4, 40
        C = spd(K, 5)
        big = run(1e3 * np.ones(K), np.zeros((K, K)), C, N, n_null=200)
        self.assertEqual(big["p_emp"], 1 / 201)              # (1 + 0) / (1 + n_null)
        self.assertAlmostEqual(big["p_se"], math.sqrt((1 / 201) * (200 / 201) / 200))
        zero = run(np.zeros(K), np.zeros((K, K)), C, N, n_null=200)
        self.assertEqual(zero["p_emp"], 1.0)                 # every T* >= 0 = T_obs
        tie = run(np.zeros(K), np.zeros((K, K)), C, N, draw=lambda rng, m: np.zeros((m, K)), n_null=200)
        self.assertEqual(tie["p_emp"], 1.0)                  # T* == T_obs == 0 counts (>=), not 1/201


class Hartlap(unittest.TestCase):
    def test_pure_sample_covariance(self):
        K, N = 8, 50
        r = run(np.zeros(K), np.zeros((K, K)), spd(K, 6), N, n_null=10)
        self.assertEqual(r["hartlap"], (N - K - 2) / (N - 1))

    def test_block_sum_not_applicable(self):
        K = 8
        r = run(np.zeros(K), 1e-9 * np.eye(K), spd(K, 6), 50, n_null=10)
        self.assertEqual(r["hartlap"], "not applicable (block sum)")

    def test_undefined_at_small_n(self):
        K = 8
        r = run(np.zeros(K), np.zeros((K, K)), spd(K, 6), K + 2, n_null=10)
        self.assertTrue(str(r["hartlap"]).startswith("undefined"))

    def test_hartlap_law_by_mc(self):
        # E[S^-1] = (N-1)/(N-K-2) C^-1 for the module's own sample covariance (the B2 row's statement)
        K, N, m = 6, 30, 6000
        C = spd(K, 7)
        L, rng = M.stat_factor(C), np.random.default_rng(8)
        acc = np.zeros((K, K))
        for _ in range(m):
            acc += np.linalg.inv(M.sample_cov(L, N, rng))
        ratio = np.trace(acc / m @ C) / K
        self.assertAlmostEqual(ratio, (N - 1) / (N - K - 2), delta=0.02)


class Conditioning(unittest.TestCase):
    def test_printed_for_a_good_binning(self):
        K = 5
        C = spd(K, 9)
        r = run(np.zeros(K), np.zeros((K, K)), C, 40, n_null=10)
        lam = np.linalg.eigvalsh(C)
        self.assertEqual(r["rank"], K)
        self.assertAlmostEqual(r["cond"], lam.max() / lam.min())
        self.assertTrue(r["conditioned"])

    def test_ill_conditioned_binning_is_not_graded(self):
        K = 5
        C = spd(K, 9)
        C[0, 1] = C[1, 0] = math.sqrt(C[0, 0] * C[1, 1]) * (1 - 1e-13)     # a correlation of 1 - 1e-13
        r = run(np.zeros(K), np.zeros((K, K)), C, 40, n_null=10, eig_ratio=1e-10)
        self.assertFalse(r["conditioned"])
        self.assertLess(r["corr_eig_ratio"], 1e-10)
        for k in ("T_obs", "p_emp", "p_se", "quantiles"):
            self.assertIsNone(r[k])
        self.assertIn("not conditioned", r["reason"])

    def test_correlation_ratio_alone_refuses(self):
        K = 5
        C = spd(K, 9)
        r = run(np.zeros(K), np.zeros((K, K)), C, 40, n_null=10, eig_ratio=0.99)
        self.assertEqual(r["rank"], K)
        self.assertLess(r["corr_eig_ratio"], 0.99)
        self.assertFalse(r["conditioned"])
        self.assertIsNone(r["p_emp"])

    def test_rank_alone_refuses(self):
        K = 4
        C = np.diag([1.0, 1.0, 1.0, 0.1])                     # correlation matrix = I (ratio 1)
        r = run(np.zeros(K), np.zeros((K, K)), C, 40, n_null=10, rank_rel=0.5)
        self.assertAlmostEqual(r["corr_eig_ratio"], 1.0)
        self.assertEqual(r["rank"], 3)
        self.assertFalse(r["conditioned"])
        self.assertIsNone(r["p_emp"])

    def test_rank_deficient_is_not_graded(self):
        K = 5
        v = np.arange(1.0, K + 1)
        C = np.outer(v, v) + np.diag([1, 1, 1, 1, 0.0])
        C[-1, :] = C[:, -1] = 0.0
        C[-1, -1] = 0.0
        r = run(np.zeros(K), np.zeros((K, K)), C, 40, n_null=10)
        self.assertEqual(r["rank"], K - 1)
        self.assertFalse(r["conditioned"])
        self.assertIsNone(r["p_emp"])

    def test_chi2_refuses_a_rank_cut(self):
        with self.assertRaises(M.Chi2NullRefusal):
            M.chi2(np.ones((1, 3)), np.diag([1.0, 1.0, 0.0]), 3)


class SelfCheck(unittest.TestCase):
    def test_passes_and_records(self):
        K, N = 6, 25
        sc = run(np.zeros(K), np.zeros((K, K)), spd(K, 10), N, n_null=10, self_check_n=3000)["self_check"]
        self.assertEqual(sc["verdict"], "pass")
        self.assertEqual([r["level"] for r in sc["rows"]], [0.68, 0.95, 0.99])
        for r in sc["rows"]:
            self.assertAlmostEqual(r["law_quantile"], M.hotelling_ppf(r["level"], N, K))

    def test_fails_on_a_wrong_law(self):
        # the self-check must be able to fail: compare against chi2(K) by swapping the law
        K, N = 6, 12
        orig = M.hotelling_ppf
        try:
            M.hotelling_ppf = lambda q, N, K: float(stats.chi2.ppf(q, K))
            sc = run(np.zeros(K), np.zeros((K, K)), spd(K, 10), N, n_null=10, self_check_n=3000)["self_check"]
        finally:
            M.hotelling_ppf = orig
        self.assertEqual(sc["verdict"], "fail")

    def test_ignores_c_rest(self):
        K, N = 6, 25
        a = run(np.zeros(K), np.zeros((K, K)), spd(K, 10), N, n_null=10)["self_check"]
        b = run(np.zeros(K), 50 * spd(K, 11), spd(K, 10), N, n_null=10)["self_check"]
        self.assertEqual(a, b)

    def test_skipped_when_n_le_k(self):
        K = 6
        sc = run(np.zeros(K), spd(K, 12), spd(K, 10), K, n_null=10)["self_check"]
        self.assertEqual(sc["verdict"], "skipped")
        self.assertIn("N - K = 0", sc["reason"])

    def test_skipped_when_c_stat_rank_deficient(self):
        K = 4
        C_stat = np.diag([1.0, 1.0, 1.0, 0.0])
        sc = run(np.zeros(K), spd(K, 12), C_stat, 40, n_null=10)["self_check"]
        self.assertEqual(sc["verdict"], "skipped")
        self.assertIn("rank 3 < K = 4", sc["reason"])


class Streams(unittest.TestCase):
    def test_reproducible_from_the_root(self):
        K = 4
        a = run(np.ones(K), np.zeros((K, K)), spd(K, 13), 30, n_null=300, root=np.random.SeedSequence(21))
        b = run(np.ones(K), np.zeros((K, K)), spd(K, 13), 30, n_null=300, root=np.random.SeedSequence(21))
        self.assertEqual(a, b)
        self.assertEqual(a["root"], {"entropy": 21, "spawn_key": []})

    def test_self_check_cannot_move_the_main_draws(self):
        K = 4
        a = run(np.ones(K), np.zeros((K, K)), spd(K, 13), 30, n_null=300, self_check_n=50)
        b = run(np.ones(K), np.zeros((K, K)), spd(K, 13), 30, n_null=300, self_check_n=900)
        for k in ("T_obs", "p_emp", "quantiles"):
            self.assertEqual(a[k], b[k])

    def test_self_check_is_child_2(self):
        K, N, n = 4, 30, 50
        C = spd(K, 13)
        root = np.random.SeedSequence(41)
        c2 = np.random.SeedSequence(41).spawn(3)[2]
        r = run(np.ones(K), np.zeros((K, K)), C, N, n_null=10, root=root, self_check_n=n)
        self.assertEqual(r["self_check"], M.self_check(C, N, n, KW["self_check_z"], np.random.default_rng(c2)))

    def test_children_order(self):
        # child 0 feeds draw; child 1 the matrices: the vectors draw sees are default_rng(child 0)'s
        K, seen = 3, []
        root = np.random.SeedSequence(31)
        c0 = root.spawn(3)[0]
        root = np.random.SeedSequence(31)

        def draw(rng, m):
            x = rng.standard_normal((m, K))
            seen.append(x)
            return x
        run(np.ones(K), np.zeros((K, K)), np.eye(K), 30, draw=draw, n_null=20, root=root)
        np.testing.assert_array_equal(seen[0], np.random.default_rng(c0).standard_normal((20, K)))

    def test_draw_in_chunks(self):
        K, sizes = 3, []
        orig = M.fn.CHUNK
        try:
            M.fn.CHUNK = 7

            def draw(rng, m):
                sizes.append(m)
                return rng.standard_normal((m, K))
            run(np.ones(K), np.zeros((K, K)), np.eye(K), 30, draw=draw, n_null=23)
        finally:
            M.fn.CHUNK = orig
        self.assertEqual(sizes, [7, 7, 7, 2])

    def test_uses_ll5d_chi2(self):
        # T_obs is fd_1b_null.chi2_nonnull's on C_rest + C_stat
        K = 4
        C_rest, C_stat, d = spd(K, 14), spd(K, 15), np.arange(1.0, K + 1)
        r = run(d, C_rest, C_stat, 30, n_null=10)
        t, ndf = M.fn.chi2_nonnull(d[None, :], C_rest + C_stat)
        self.assertEqual(r["T_obs"], float(t[0]))
        self.assertEqual(ndf, K)


class Refusals(unittest.TestCase):
    K = 3

    def args(self):
        K = self.K
        return dict(delta=np.ones(K), C_rest=np.zeros((K, K)), C_stat=np.eye(K), N=20)

    def refuses(self, **over):
        a = self.args()
        kw = dict(KW, draw=gauss(np.eye(self.K)), n_null=10, root=np.random.SeedSequence(1))
        for k, v in over.items():
            (a if k in a else kw)[k] = v
        with self.assertRaises(M.Chi2NullRefusal):
            M.chi2_null(a["delta"], a["C_rest"], a["C_stat"], a["N"], **kw)

    def test_missing_generator(self):
        self.refuses(draw=None)
        self.refuses(draw="N(0, C)")

    def test_counts_required(self):
        for k in ("n_null", "self_check_n", "N"):
            self.refuses(**{k: None})
            self.refuses(**{k: 0})
            self.refuses(**{k: 2.5})
            self.refuses(**{k: True})
        for k in ("self_check_z", "rank_rel", "eig_ratio"):
            self.refuses(**{k: None})
            self.refuses(**{k: float("nan")})

    def test_root_must_be_a_seed_sequence(self):
        self.refuses(root=11)
        self.refuses(root=np.random.default_rng(11))

    def test_non_finite_and_shapes(self):
        K = self.K
        self.refuses(delta=np.array([1.0, np.nan, 1.0]))
        self.refuses(delta=np.ones(K, dtype=np.float32))
        self.refuses(C_stat=np.eye(K + 1))
        self.refuses(C_rest=np.full((K, K), np.inf))
        bad = np.eye(K)
        bad[0, 1] = 0.5
        self.refuses(C_stat=bad)

    def test_draw_output_checked(self):
        K = self.K
        self.refuses(draw=lambda rng, m: np.ones((m, K + 1)))
        self.refuses(draw=lambda rng, m: np.full((m, K), np.nan))
        self.refuses(draw=lambda rng, m: np.ones((m - 1, K)))


if __name__ == "__main__":
    unittest.main(verbosity=2)
