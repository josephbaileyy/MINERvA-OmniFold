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


def spread(K, seed, ratio):
    """positive definite, eigenvalues from 1 down to ratio, random (non-diagonal) eigenvectors"""
    Q, _ = np.linalg.qr(np.random.default_rng(seed).standard_normal((K, K)))
    C = (Q * np.geomspace(1.0, ratio, K)) @ Q.T
    return (C + C.T) / 2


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

    def test_pure_t_obs_is_unscaled(self):
        # C_rest = 0: T_obs is delta^T C_stat^-1 delta itself, no Hartlap or other factor
        K = 4
        C, d = spd(K, 17), np.array([0.3, -1.2, 0.8, 2.0])
        r = run(d, np.zeros((K, K)), C, 12, n_null=10)
        t = float(d @ np.linalg.solve(C, d))
        self.assertIsInstance(r["hartlap"], float)
        self.assertAlmostEqual(r["T_obs"], t, delta=1e-10 * t)

    def test_scale_invariant(self):
        # delta and draws times 2**k, both blocks times 4**k: the whole result is identical (exact rescaling)
        K, N = 4, 15
        C_rest, C_stat, d = spread(K, 61, 0.1), spd(K, 62), np.array([0.5, -1.0, 1.5, 0.2])
        base_draw = lambda rng, m: rng.standard_normal((m, K)) * 1.3                 # noqa: E731
        base = run(d, C_rest, C_stat, N, draw=base_draw, n_null=60)
        for k in (-500, 200):
            r = run(np.ldexp(d, k), np.ldexp(C_rest, 2 * k), np.ldexp(C_stat, 2 * k), N,
                    draw=lambda rng, m, k=k: np.ldexp(base_draw(rng, m), k), n_null=60)
            self.assertEqual(r, base)

    def test_no_silent_underflow(self):
        # reader's round-3 fixture: delta = 1e-162 on C = 1e-320. Unscaled, delta^2 underflows to 0 and p = 1; the
        # statistic is about 1e-4, above all four zero null statistics, so p = 1/5
        r = run(np.array([1e-162]), np.array([[1e-320]]), np.zeros((1, 1)), 2,
                draw=lambda rng, m: np.zeros((m, 1)), n_null=4, self_check_n=5)
        expect = (1e-162 / math.sqrt(1e-320)) ** 2
        self.assertAlmostEqual(r["T_obs"], expect, delta=1e-12 * expect)
        self.assertEqual(r["p_emp"], 0.2)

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
        C = spread(K, 9, 1e-14)                                 # positive definite, near singular
        self.assertGreater(np.linalg.eigvalsh(C).min(), 0)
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

    def test_ratio_equal_to_the_cut_is_conditioned(self):
        K = 5
        C = spd(K, 9)
        ratio = M.conditioning(C, 1e-12, 1e-10)["corr_eig_ratio"]
        r = run(np.zeros(K), np.zeros((K, K)), C, 40, n_null=10, eig_ratio=ratio)
        self.assertTrue(r["conditioned"])

    def test_ll5d_rank_cut_refuses_through_the_public_call(self):
        # the caller's cut (1e-15) keeps a mode LL5D's (1e-12) drops: refused, never graded on K - 1 dimensions
        K = 4
        C = spread(K, 9, 1e-13)
        with self.assertRaises(M.Chi2NullRefusal):
            run(np.ones(K), np.zeros((K, K)), C, 40, n_null=10, rank_rel=1e-15, eig_ratio=1e-16)

    def test_simulated_ll5d_rank_cut_refuses_through_the_public_call(self):
        # reader's fixture (round 2): the observed C passes LL5D's cut, a simulated C* does not
        K = 2
        with self.assertRaisesRegex(M.Chi2NullRefusal, "numerical rank 1 < 2"):
            M.chi2_null(np.ones(K), np.diag([0.0, 1e12]), np.diag([2.0, 0.0]), 2, draw=lambda rng, m: np.ones((m, K)),
                        n_null=4, root=np.random.SeedSequence(1), **dict(KW, self_check_n=5))

    def test_subnormal_scalar_is_conditioned(self):
        c = M.conditioning(np.array([[1e-320]]), 1e-12, 1e-10)
        self.assertEqual((c["corr_eig_ratio"], c["conditioned"]), (1.0, True))
        r = run(np.zeros(1), np.array([[1e-320]]), np.zeros((1, 1)), 2, draw=lambda rng, m: np.zeros((m, 1)), n_null=4)
        self.assertTrue(r["conditioned"])
        self.assertEqual(r["p_emp"], 1.0)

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
        for N in (K, K - 1):
            C_stat = np.diag([1.0] * (N - 1) + [0.0] * (K - N + 1))        # rank N - 1, as a sample covariance
            sc = run(np.zeros(K), spd(K, 12), C_stat, N, n_null=10)["self_check"]
            self.assertEqual(sc["verdict"], "skipped")
            self.assertIn("N - K = %d" % (N - K), sc["reason"])

    def test_refused_inside_is_recorded_not_raised(self):
        # rank_rel looser than LL5D's 1e-12: the check runs, LL5D's cut refuses its draws; the binning still grades
        K = 2
        r = run(np.zeros(K), np.eye(K), np.diag([1.0, 1e-13]), 40, n_null=20, rank_rel=1e-15, eig_ratio=1e-16)
        self.assertEqual(r["self_check"]["verdict"], "refused")
        self.assertIn("numerical rank", r["self_check"]["reason"])
        self.assertIsNotNone(r["p_emp"])

    def test_roundoff_mode_is_skipped_not_raised(self):
        K = 2
        r = run(np.zeros(K), np.eye(K), np.diag([1.0, 1e-16]), 40, n_null=20)
        self.assertEqual(r["self_check"]["verdict"], "skipped")
        self.assertIsNotNone(r["p_emp"])

    def test_z_and_fractions_recorded(self):
        K, N, n = 4, 30, 500
        C = spd(K, 10)
        for z in (1e-9, 3.0):
            sc = run(np.zeros(K), np.zeros((K, K)), C, N, n_null=10, self_check_n=n, self_check_z=z)["self_check"]
            self.assertEqual((sc["n"], sc["z"]), (n, z))
            for row in sc["rows"]:
                q = row["level"]
                self.assertAlmostEqual(row["tolerance"], z * math.sqrt(q * (1 - q) / n))
                self.assertEqual(row["pass"], abs(row["observed_fraction"] - q) <= row["tolerance"])
            if z == 1e-9:
                self.assertEqual(sc["verdict"], "fail")         # no finite sample hits all three levels exactly

    def test_fractions_independently(self):
        # child 2's stream replayed here (eigh, np.cov, solve) and the law from scipy directly
        K, N, n = 3, 15, 300
        C = spd(K, 18)
        lam, V = np.linalg.eigh(C)
        Lx = V * np.sqrt(lam)
        g = np.random.default_rng(np.random.SeedSequence(42).spawn(3)[2])
        T = []
        for _ in range(n):
            x = g.standard_normal(K) @ Lx.T
            S = np.cov(g.standard_normal((N, K)) @ Lx.T, rowvar=False, ddof=1)
            T.append(float(x @ np.linalg.solve(S, x)))
        T = np.array(T)
        sc = run(np.zeros(K), np.zeros((K, K)), C, N, n_null=10, root=np.random.SeedSequence(42),
                 self_check_n=n)["self_check"]
        self.assertEqual([row["level"] for row in sc["rows"]], [0.68, 0.95, 0.99])
        for row in sc["rows"]:
            law = (N - 1) * K / (N - K) * stats.f.ppf(row["level"], K, N - K)
            self.assertAlmostEqual(row["law_quantile"], law, delta=1e-12 * law)
            self.assertGreater(np.min(np.abs(T - law)), 1e-8)               # no statistic at the boundary
            self.assertEqual(row["observed_fraction"], float(np.mean(T <= law)))

    def test_non_finite_statistic_is_refused_not_passed(self):
        # a self-check statistic that is not finite (LL5D's chi2 patched to return inf): "refused", never "pass"
        K = 3
        orig = M.fn.chi2_nonnull
        try:
            M.fn.chi2_nonnull = lambda E, C: (np.full(len(E), np.inf), C.shape[0])
            sc = M.self_check(spd(K, 19), 20, 5, 4.0, np.random.default_rng(1), 1e-12, K)
        finally:
            M.fn.chi2_nonnull = orig
        self.assertEqual(sc["verdict"], "refused")
        self.assertIn("not finite", sc["reason"])

    def test_eigensolver_failure_is_recorded_not_raised(self):
        # reader's round-3 fixture: an unconditioned binning (rank_rel 0.2 on diag(1, 0.1)) whose self-check fails in
        # its preliminary rank call; and a conditioned one (rank_rel 1e-12) whose self-check fails in its factor. The
        # result still returns, with the self-check "refused"
        K = 2

        def boom(*a):
            raise np.linalg.LinAlgError("Eigenvalues did not converge")
        for name, cut, graded in (("numerical_rank", 0.2, False), ("stat_factor", 1e-12, True)):
            orig = getattr(M, name)
            try:
                setattr(M, name, boom)
                r = M.chi2_null(np.zeros(K), np.zeros((K, K)), np.diag([1.0, 0.1]), 4,
                                draw=lambda rng, m: np.zeros((m, K)), n_null=4, root=np.random.SeedSequence(1),
                                **dict(KW, rank_rel=cut, self_check_n=5))
            finally:
                setattr(M, name, orig)
            self.assertEqual(r["conditioned"], graded)
            self.assertEqual(r["p_emp"] is not None, graded)
            self.assertEqual(r["self_check"]["verdict"], "refused")
            self.assertIn("did not converge", r["self_check"]["reason"])

    def test_scale_invariant_down_to_subnormal(self):
        # the self-check rescales C_stat to O(1) first: a subnormal C_stat grades as its exact power-of-two rescaling
        K, N, n = 3, 20, 200
        Csub = np.ldexp(spd(K, 20), -1070)                  # about 4 significant bits; unscaled, the fractions move
        self.assertLess(float(np.abs(Csub).max()), np.finfo(np.float64).tiny)          # subnormal entries
        a = M.self_check(Csub, N, n, 4.0, np.random.default_rng(5), 1e-12, K)
        b = M.self_check(np.ldexp(Csub, 1070), N, n, 4.0, np.random.default_rng(5), 1e-12, K)
        self.assertEqual(a, b)
        self.assertEqual(a["verdict"], "pass")

    def test_skipped_when_c_stat_rank_deficient(self):
        K = 4
        C_stat = np.diag([1.0, 1.0, 1.0, 0.0])
        sc = run(np.zeros(K), spd(K, 12), C_stat, 40, n_null=10)["self_check"]
        self.assertEqual(sc["verdict"], "skipped")
        self.assertIn("3 modes < K = 4", sc["reason"])

    def test_skipped_at_the_callers_rank_cut(self):
        # four modes (1e-13 is above roundoff(4) = 1.4e-14) but rank 3 at the caller's rank_rel 1e-12: skipped
        K = 4
        sc = run(np.zeros(K), spd(K, 12), np.diag([1.0, 1.0, 1.0, 1e-13]), 40, n_null=10)["self_check"]
        self.assertEqual(sc["verdict"], "skipped")
        self.assertIn("rank 3 < K = 4 (rank_rel", sc["reason"])


class Streams(unittest.TestCase):
    def test_reproducible_from_the_root(self):
        K = 4
        a = run(np.ones(K), np.zeros((K, K)), spd(K, 13), 30, n_null=300, root=np.random.SeedSequence(21))
        b = run(np.ones(K), np.zeros((K, K)), spd(K, 13), 30, n_null=300, root=np.random.SeedSequence(21))
        self.assertEqual(a, b)
        self.assertEqual(a["root"], {"entropy": 21, "spawn_key": [], "pool_size": 4, "spawn_offset": 0, "children": 3})
        self.assertEqual(a["schema"], "chi2-null/1")
        self.assertEqual(a["p_convention"], "(1 + #{T* >= T_obs}) / (1 + n_null)")

    def test_spawns_exactly_three(self):
        root = np.random.SeedSequence(22)
        run(np.ones(3), np.zeros((3, 3)), np.eye(3), 30, n_null=10, root=root)
        self.assertEqual(root.n_children_spawned, 3)

    def test_mixed_block_oracle(self):
        # comparable, non-commuting blocks; known draw rows served across a forced chunk boundary; the expected
        # T* computed here independently (np.linalg.eigh, np.cov, np.linalg.solve) from child 1's stream
        K, N, n = 4, 12, 23
        C_rest, C_stat = spread(K, 51, 0.2), spd(K, 52)
        self.assertFalse(np.allclose(C_rest @ C_stat, C_stat @ C_rest))
        rows = np.random.default_rng(53).standard_normal((n, K)) * 1.7
        served = []

        def draw(rng, m):
            out = rows[len(served):len(served) + m].copy()
            served.extend(range(m))
            return out
        lam, V = np.linalg.eigh(C_stat)
        Lx = V * np.sqrt(lam)
        g = np.random.default_rng(np.random.SeedSequence(54).spawn(3)[1])
        exp = []
        for i in range(n):
            S = np.cov(g.standard_normal((N, K)) @ Lx.T, rowvar=False, ddof=1)
            exp.append(float(rows[i] @ np.linalg.solve(C_rest + S, rows[i])))
        exp = np.array(exp)
        d = rows[0] * 0.9
        t_obs = float(d @ np.linalg.solve(C_rest + C_stat, d))
        orig = M.fn.CHUNK
        try:
            M.fn.CHUNK = 7
            r = run(d, C_rest, C_stat, N, draw=draw, n_null=n, root=np.random.SeedSequence(54))
        finally:
            M.fn.CHUNK = orig
        self.assertAlmostEqual(r["T_obs"], t_obs, delta=1e-9 * t_obs)
        self.assertGreater(np.min(np.abs(exp - t_obs)), 1e-6)          # no near-tie: the count is exact
        self.assertEqual(r["p_emp"], (1 + int(np.sum(exp >= t_obs))) / (1 + n))
        self.assertTrue(0 < np.sum(exp >= t_obs) < n)                   # an interior count
        self.assertEqual(set(r["quantiles"]), {"0.68", "0.95", "0.99"})   # every required key, no other
        for lev, q in r["quantiles"].items():
            self.assertAlmostEqual(q, float(np.quantile(exp, float(lev))), delta=1e-9 * abs(q))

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
        self.assertEqual(r["self_check"], M.self_check(C, N, n, KW["self_check_z"], np.random.default_rng(c2),
                                                       KW["rank_rel"], K))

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

    def test_child_0_across_chunks(self):
        # the vectors draw sees over 4 chunks, concatenated, are one draw from default_rng(child 0)
        K, seen = 3, []
        c0 = np.random.SeedSequence(32).spawn(3)[0]
        orig = M.fn.CHUNK
        try:
            M.fn.CHUNK = 7

            def draw(rng, m):
                x = rng.standard_normal((m, K))
                seen.append(x)
                return x
            run(np.ones(K), np.zeros((K, K)), np.eye(K), 30, draw=draw, n_null=23, root=np.random.SeedSequence(32))
        finally:
            M.fn.CHUNK = orig
        self.assertEqual([len(x) for x in seen], [7, 7, 7, 2])
        np.testing.assert_array_equal(np.concatenate(seen), np.random.default_rng(c0).standard_normal((23, K)))

    def test_used_root_accepted_and_recorded(self):
        # a root that already spawned one child: accepted, the offset recorded, and the record replays the result
        K = 3
        used = np.random.SeedSequence(7)
        used.spawn(1)
        a = run(np.ones(K), np.eye(K), spd(K, 16), 30, n_null=40, root=used)
        self.assertEqual(a["root"]["spawn_offset"], 1)
        rec = a["root"]
        replay = np.random.SeedSequence(rec["entropy"], spawn_key=rec["spawn_key"], pool_size=rec["pool_size"])
        replay.spawn(rec["spawn_offset"])
        self.assertEqual(run(np.ones(K), np.eye(K), spd(K, 16), 30, n_null=40, root=replay), a)
        fresh = run(np.ones(K), np.eye(K), spd(K, 16), 30, n_null=40, root=np.random.SeedSequence(7))
        self.assertNotEqual(fresh["quantiles"], a["quantiles"])          # the offset matters

    def test_offset_read_from_the_children_spawned(self):
        # another caller takes 2 children between the call's start and its spawn: the record says offset 2, and it
        # replays (reader, round 3)
        class Racy(np.random.SeedSequence):
            def spawn(self, n):
                np.random.SeedSequence.spawn(self, 2)
                return np.random.SeedSequence.spawn(self, n)
        K = 3
        a = run(np.ones(K), np.eye(K), spd(K, 16), 30, n_null=40, root=Racy(7))
        self.assertEqual(a["root"]["spawn_offset"], 2)
        replay = np.random.SeedSequence(7)
        replay.spawn(2)
        self.assertEqual(run(np.ones(K), np.eye(K), spd(K, 16), 30, n_null=40, root=replay), a)

    def test_non_consecutive_children_refused(self):
        class Gappy(np.random.SeedSequence):
            def spawn(self, n):
                return [np.random.SeedSequence.spawn(self, 2)[0] for _ in range(n)]
        with self.assertRaisesRegex(M.Chi2NullRefusal, "not consecutive"):
            run(np.ones(3), np.eye(3), np.eye(3), 30, n_null=10, root=Gappy(7))

    def test_recorded_entropy_is_a_copy(self):
        # a callback that rewrites the caller's entropy list cannot rewrite the record (reader, round 2)
        K, ent = 2, [7]

        def draw(rng, m):
            ent[0] = 8
            return rng.standard_normal((m, K))
        r = run(np.ones(K), np.eye(K), np.eye(K), 30, draw=draw, n_null=20, root=np.random.SeedSequence(ent))
        self.assertEqual(r["root"]["entropy"], [7])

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
        for bad in (dict(delta=np.array([1.0, np.nan, 1.0])), dict(C_stat=np.full((K, K), np.nan)),
                    dict(C_rest=np.diag([np.inf, 0.0, 0.0]))):
            a = self.args()
            a.update(bad)
            with self.assertRaisesRegex(M.Chi2NullRefusal, "has a non-finite entry"):
                M.chi2_null(a["delta"], a["C_rest"], a["C_stat"], a["N"], draw=gauss(np.eye(K)), n_null=10,
                            root=np.random.SeedSequence(1), **KW)
        self.refuses(delta=np.ones(K, dtype=np.float32))
        self.refuses(C_stat=np.eye(K + 1))
        self.refuses(delta=np.ones(K, dtype=int))
        self.refuses(C_rest=np.full((K, K), np.inf))
        bad = np.eye(K)
        bad[0, 1] = 0.5
        self.refuses(C_stat=bad)

    def test_draw_output_checked(self):
        K = self.K
        self.refuses(draw=lambda rng, m: np.ones((m, K + 1)))
        self.refuses(draw=lambda rng, m: np.full((m, K), np.nan))
        self.refuses(draw=lambda rng, m: np.ones((m - 1, K)))
        self.refuses(draw=lambda rng, m: np.full((m, K), 1j))               # complex (reader, 3.2)
        self.refuses(draw=lambda rng, m: np.full((m, K), "x"))
        self.refuses(draw=lambda rng, m: np.ones((m, K), dtype=bool))
        self.refuses(draw=lambda rng, m: [[1.0] * K] + [[1.0]] + [[1.0] * K] * (m - 2))   # ragged (reader, round 2)
        self.refuses(draw=lambda rng, m: np.full((m, K), 2 * M.MAX_ABS))

    def test_real_draws_of_any_dtype_are_cast(self):
        # the interface fixes the draw's shape, not its dtype: float32 and int rows grade as their float64 values
        K = 3
        rows = np.random.default_rng(3).integers(-3, 4, (10, K))
        ref = run(np.ones(K), np.eye(K), np.eye(K), 20, draw=lambda rng, m: rows[:m].astype(np.float64), n_null=10)
        for dt in (np.float32, np.int64, np.int8, np.uint8):
            src = rows if dt != np.uint8 else rows + 3
            exp = ref if dt != np.uint8 else run(np.ones(K), np.eye(K), np.eye(K), 20,
                                                 draw=lambda rng, m: (rows[:m] + 3).astype(np.float64), n_null=10)
            got = run(np.ones(K), np.eye(K), np.eye(K), 20, draw=lambda rng, m, s=src: s[:m].astype(dt), n_null=10)
            self.assertEqual(got, exp)

    def test_magnitude_limit(self):
        K = self.K
        self.refuses(delta=np.full(K, 2 * M.MAX_ABS))
        self.refuses(C_rest=np.eye(K) * 2 * M.MAX_ABS)
        self.refuses(C_stat=np.eye(K) * 2 * M.MAX_ABS)
        r = run(np.full(K, M.MAX_ABS), np.zeros((K, K)), np.eye(K) * M.MAX_ABS, 20, n_null=10)
        self.assertTrue(math.isfinite(r["T_obs"]))                          # the limit itself is accepted

    def test_omitted_arguments_refused(self):
        K = self.K
        full = dict(KW, draw=gauss(np.eye(K)), n_null=10, root=np.random.SeedSequence(1))
        for k in list(full):
            kw = {x: v for x, v in full.items() if x != k}
            with self.assertRaisesRegex(M.Chi2NullRefusal, "%s is required" % k):
                M.chi2_null(np.ones(K), np.zeros((K, K)), np.eye(K), 20, **kw)
        with self.assertRaisesRegex(M.Chi2NullRefusal, "N is required"):
            M.chi2_null(np.ones(K), np.zeros((K, K)), np.eye(K), **full)

    def test_not_a_covariance(self):
        K = 2
        a = dict(delta=np.ones(K), C_rest=2 * np.eye(K), C_stat=np.diag([1.0, -0.5]), N=20)
        kw = dict(KW, draw=gauss(np.eye(K)), n_null=10, root=np.random.SeedSequence(1))
        with self.assertRaises(M.Chi2NullRefusal):                          # reader, 3.1: never clipped
            M.chi2_null(a["delta"], a["C_rest"], a["C_stat"], a["N"], **kw)
        with self.assertRaises(M.Chi2NullRefusal):
            M.chi2_null(a["delta"], np.diag([1.0, -0.5]), np.eye(K) * 2, 20, **kw)
        with self.assertRaisesRegex(M.Chi2NullRefusal, "not positive semidefinite"):   # a loose cut admits nothing
            M.chi2_null(a["delta"], 10 * np.eye(K), np.diag([1.0, -0.5]), 4, **dict(kw, rank_rel=0.6))

    def test_replica_count(self):
        K = 2
        kw = dict(KW, draw=gauss(np.eye(K)), n_null=10, root=np.random.SeedSequence(1))
        with self.assertRaisesRegex(M.Chi2NullRefusal, "N >= 2"):
            M.chi2_null(np.ones(K), np.eye(K), np.eye(K), 1, **kw)
        with self.assertRaisesRegex(M.Chi2NullRefusal, "N >= 2"):          # rank 0 passes the rank bound
            M.chi2_null(np.ones(K), np.eye(K), np.zeros((K, K)), 1, **dict(kw, root=np.random.SeedSequence(1)))
        with self.assertRaises(M.Chi2NullRefusal):                          # rank 2 > N - 1 = 1
            M.chi2_null(np.ones(K), np.eye(K), np.eye(K), 2, **dict(kw, root=np.random.SeedSequence(1)))
        # the sample-rank bound does not use the caller's cut (reader, round 2), in either direction:
        with self.assertRaisesRegex(M.Chi2NullRefusal, "rank 2 > N - 1"):   # a loose cut cannot hide a real mode
            M.chi2_null(np.ones(K), np.eye(K), np.diag([1.0, 0.1]), 2, **dict(kw, rank_rel=0.2))
        v = np.array([1.0, 3.0, 2.0])                                       # nor a tight one count roundoff
        S = np.cov(np.stack([v, -v]), rowvar=False, ddof=1)
        self.assertGreater(np.sum(np.linalg.eigvalsh(S) > 5e-18 * 28), 1)   # the fixture has a roundoff mode
        r = M.chi2_null(np.ones(3), np.eye(3), S, 2, **dict(kw, draw=lambda rng, m: np.ones((m, 3)), rank_rel=5e-18,
                                                              root=np.random.SeedSequence(1)))
        self.assertIsNotNone(r["p_emp"])

    def test_one_definition_of_a_mode(self):
        # reader's round-3 fixture: N = 2, rank_rel 1e-15, C_rest = diag(1, 1e-11), rows [0, 1]. A roundoff-level
        # eigenvalue of C_stat (+1e-15 or -1e-15, relative to 1; roundoff(2) = 1.0e-14) is not a mode: the observed C
        # and the simulation both use diag(1, 0), so the result is that of C_stat = diag(1, 0) exactly. (Round 3 used
        # +-1e-14; the round-4 tolerance, 32 sqrt(K) eps, puts that at the boundary, so the fixture moved to 1e-15.)
        K = 2

        def go(C_stat):
            return M.chi2_null(np.array([0.0, 1.0]), np.diag([1.0, 1e-11]), C_stat, 2,
                               draw=lambda rng, m: np.tile([0.0, 1.0], (m, 1)), n_null=4,
                               root=np.random.SeedSequence(1), **dict(KW, rank_rel=1e-15, eig_ratio=1e-16,
                                                                     self_check_n=5))
        ref = go(np.diag([1.0, 0.0]))
        self.assertEqual(ref["C_stat_rank"], 1)
        for v in (1e-15, -1e-15):
            self.assertEqual(go(np.diag([1.0, v])), ref)
        with self.assertRaisesRegex(M.Chi2NullRefusal, "rank 2 > N - 1"):              # a real mode is a mode
            go(np.diag([1.0, 1e-12]))

    def test_non_finite_statistics(self):
        # inputs within MAX_ABS whose statistics still overflow: delta = 1e150 on a 1e-200 covariance
        K = 2
        tiny = np.eye(K) * 1e-200
        kw = dict(KW, n_null=10)
        with self.assertRaisesRegex(M.Chi2NullRefusal, "T_obs is not finite"):
            M.chi2_null(np.full(K, 1e150), np.zeros((K, K)), tiny, 40, draw=gauss(tiny),
                        **dict(kw, root=np.random.SeedSequence(1)))
        with self.assertRaisesRegex(M.Chi2NullRefusal, "null statistic is not finite"):
            M.chi2_null(np.ones(K), np.zeros((K, K)), tiny, 40, draw=lambda rng, m: np.full((m, K), 1e150),
                        **dict(kw, root=np.random.SeedSequence(1)))

    def test_eigensolver_failure_is_a_refusal(self):
        # an eigensolver failure anywhere in the main path (the observed chi2 at call 1, a simulated one at call 2, the
        # conditioning) is a Chi2NullRefusal, not a raw LinAlgError. N = K = 2 skips the self-check.
        K = 2

        def call():
            M.chi2_null(np.ones(K), np.eye(K), np.diag([1.0, 0.0]), 2, draw=gauss(np.eye(K)), n_null=5,
                        root=np.random.SeedSequence(1), **KW)
        orig = M.fn.chi2_nonnull
        for fail_at in (1, 2):
            calls = []

            def failing(E, C):
                calls.append(1)
                if len(calls) >= fail_at:
                    raise np.linalg.LinAlgError("Eigenvalues did not converge")
                return orig(E, C)
            try:
                M.fn.chi2_nonnull = failing
                with self.assertRaisesRegex(M.Chi2NullRefusal, "an eigendecomposition failed"):
                    call()
            finally:
                M.fn.chi2_nonnull = orig
        orig_c = M.conditioning
        try:
            def boom(*a):
                raise np.linalg.LinAlgError("Eigenvalues did not converge")
            M.conditioning = boom
            with self.assertRaisesRegex(M.Chi2NullRefusal, "an eigendecomposition failed"):
                call()
        finally:
            M.conditioning = orig_c

    def test_inexact_draw_conversion_refused(self):
        # reader's round-3 fixture: int64 2**54 - 1 rounds to 2**54 in float64 and would tie the observed value
        draw = lambda rng, m: np.full((m, 1), 2 ** 54 - 1, dtype=np.int64)          # noqa: E731
        with self.assertRaisesRegex(M.Chi2NullRefusal, "cannot hold exactly"):
            M.chi2_null(np.array([float(2 ** 54)]), np.array([[1.0]]), np.zeros((1, 1)), 2, draw=draw, n_null=4,
                        root=np.random.SeedSequence(1), **dict(KW, self_check_n=5))

    def test_ragged_input_refused(self):
        self.refuses(delta=[1.0, [2.0, 3.0]])

    def test_inputs_are_snapshotted(self):
        K = 3
        C_rest = 0.5 * np.eye(K)

        def mutating(rng, m):
            C_rest[:] = 100.0
            return rng.standard_normal((m, K))
        a = M.chi2_null(np.ones(K), C_rest, np.eye(K), 30, draw=mutating, n_null=50, root=np.random.SeedSequence(2), **KW)
        b = M.chi2_null(np.ones(K), 0.5 * np.eye(K), np.eye(K), 30, draw=lambda rng, m: rng.standard_normal((m, K)),
                        n_null=50, root=np.random.SeedSequence(2), **KW)
        self.assertEqual(a, b)


class Round4(unittest.TestCase):
    """The codex-school round-4 read's reproductions."""

    def test_a_mode_ll5d_keeps_is_never_discarded(self):
        # K = 200, N = 500, C_stat = diag(1, ..., 1, 1e-12), C_rest zero but 4e-12 in the last bin, delta = 2e-6 there.
        # 1e-12 is a real mode (LL5D's own cut is 1e-12): kept, so T_obs = (2e-6)^2 / 5e-12 = 0.8 exactly as given.
        # A tolerance growing like K (64 K eps = 2.8e-12 here) deleted it and gave T_obs = 1.
        K, N = 200, 500
        C_stat = np.eye(K)
        C_stat[-1, -1] = 1e-12
        C_rest = np.zeros((K, K))
        C_rest[-1, -1] = 4e-12
        d = np.zeros(K)
        d[-1] = 2e-6
        draw = lambda rng, m: rng.choice([-1.0, 1.0], size=(m, 1)) * 0.98 * d          # noqa: E731
        r = M.chi2_null(d, C_rest, C_stat, N, draw=draw, n_null=4, root=np.random.SeedSequence(1),
                        **dict(KW, self_check_n=5))
        self.assertEqual(r["C_stat_rank"], K)
        self.assertAlmostEqual(r["T_obs"], 0.8, delta=1e-9)
        self.assertLess(M.roundoff(K), 1e-12 / 5)                    # the tolerance stays well below LL5D's cut

    def test_roundoff_tolerance_covers_measured_roundoff(self):
        # rank-deficient sample covariances: every null-space eigenvalue is below roundoff(K) (measured margin >= 30)
        for K, N, seed in ((3, 2, 1), (50, 10, 2), (205, 100, 3)):
            g = np.random.default_rng(seed)
            for _ in range(20 if K < 100 else 3):
                X = g.standard_normal((N, K)) @ (g.standard_normal((K, K)) * np.geomspace(1, 1e-3, K)).T
                S = np.cov(X, rowvar=False, ddof=1)
                S = (S + S.T) / 2
                L, e_s, r, cleaned = M.stat_modes(S, K)
                self.assertEqual(r, N - 1)

    def test_caller_errors_propagate_unchanged(self):
        # a LinAlgError (or any error) raised inside the caller's draw is the caller's, not "an eigendecomposition
        # failed"
        def singular(rng, m):
            return np.linalg.solve(np.zeros((1, 1)), np.ones((1, m))).T

        def broken(rng, m):
            raise ValueError("caller's own bug")
        for draw, exc in ((singular, np.linalg.LinAlgError), (broken, ValueError)):
            with self.assertRaises(exc) as cm:
                M.chi2_null(np.zeros(1), np.ones((1, 1)), np.zeros((1, 1)), 500, draw=draw, n_null=4,
                            root=np.random.SeedSequence(1), **dict(KW, self_check_n=5))
            self.assertNotIsInstance(cm.exception, M.Chi2NullRefusal)

    def test_no_underflow_after_rescaling(self):
        # C_rest = diag(2^400, 2^362), delta = (0, 2^-350): the statistic is exactly 2^-1062 (subnormal), above the four
        # zero null statistics, so p = 1/5
        r = M.chi2_null(np.array([0.0, 2.0 ** -350]), np.diag([2.0 ** 400, 2.0 ** 362]), np.zeros((2, 2)), 2,
                        draw=lambda rng, m: np.zeros((m, 2)), n_null=4, root=np.random.SeedSequence(1),
                        **dict(KW, self_check_n=5))
        self.assertEqual(r["T_obs"], 2.0 ** -1062)
        self.assertEqual(r["p_emp"], 0.2)

    def test_no_overflow_after_rescaling(self):
        # C_rest = [[2^-401]], delta = 2^311: the statistic is exactly 2^1023, finite; on the observed and the null path
        one = dict(n_null=4, root=np.random.SeedSequence(1), **dict(KW, self_check_n=5))
        r = M.chi2_null(np.array([2.0 ** 311]), np.array([[2.0 ** -401]]), np.zeros((1, 1)), 2,
                        draw=lambda rng, m: np.zeros((m, 1)), **one)
        self.assertEqual((r["T_obs"], r["p_emp"]), (2.0 ** 1023, 0.2))
        one["root"] = np.random.SeedSequence(1)
        r = M.chi2_null(np.zeros(1), np.array([[2.0 ** -401]]), np.zeros((1, 1)), 2,
                        draw=lambda rng, m: np.full((m, 1), 2.0 ** 311), **one)
        self.assertEqual((r["T_obs"], r["p_emp"]), (0.0, 1.0))
        self.assertEqual(r["quantiles"]["0.95"], 2.0 ** 1023)

    def test_chi2_rows_rescaled_exactly(self):
        # the per-row power of two is exact: an O(1) row is unchanged, and a row times 2**k gives chi2 times 4**k
        C = spd(4, 70)
        E = np.random.default_rng(71).standard_normal((3, 4)) * np.array([[0.7], [3.0], [1.5]])
        t = M.chi2(E, C, 4)
        np.testing.assert_array_equal(t, M.fn.chi2_nonnull(E, C)[0])
        for k in (-600, 400):
            np.testing.assert_array_equal(M.chi2(np.ldexp(E, k), C, 4), np.ldexp(t, 2 * k))

    def test_self_check_sees_c_stat_at_its_own_scale(self):
        # C_stat = [[2^-700]] under C_rest = [[2^400]]: the self-check ignores C_rest, so it is identical to the run with
        # C_rest = 0 (it was skipped because the common scale rounded C_stat to zero)
        a, b = (M.chi2_null(np.zeros(1), C_rest, np.array([[2.0 ** -700]]), 30, draw=lambda rng, m: np.zeros((m, 1)),
                            n_null=4, root=np.random.SeedSequence(1), **dict(KW, self_check_n=50))
                for C_rest in (np.array([[2.0 ** 400]]), np.zeros((1, 1))))
        self.assertEqual(a["C_stat_rank"], 1)
        self.assertNotEqual(a["self_check"]["verdict"], "skipped")
        self.assertEqual(a["self_check"], b["self_check"])

    def test_self_check_skips_a_cleaned_c_stat(self):
        # reader's fixture: C_stat = [[1, 5], [5, 25]] (rank one), rank_rel 1e-18: C_stat_rank 1, self-check skipped
        r = M.chi2_null(np.zeros(2), np.eye(2), np.array([[1.0, 5.0], [5.0, 25.0]]), 500,
                        draw=lambda rng, m: np.zeros((m, 2)), n_null=4, root=np.random.SeedSequence(1),
                        **dict(KW, rank_rel=1e-18, self_check_n=5))
        self.assertEqual(r["C_stat_rank"], 1)
        self.assertEqual(r["self_check"]["verdict"], "skipped")
        self.assertIn("1 modes < K = 2", r["self_check"]["reason"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
