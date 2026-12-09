"""Tests for b2c5_whitened: the rev 3 narrow read's K = 16 case and the delta read's K = 224 case STOP, a legitimately
built matrix at a correlation condition number near 1e10 passes, and the accumulation is exact where a float sum is
not."""
from __future__ import annotations

import decimal
import math
import sys
import unittest
from pathlib import Path

import numpy as np

_ND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_ND))
import b2c5_whitened as bw  # noqa: E402  (first, so the module under test is the one beside these tests)
import fd_1b_null as fn  # noqa: E402

EPS = np.finfo(np.float64).eps


def clipped_factor(G):
    lam, V = np.linalg.eigh(G)
    return V[:, lam > 0] * np.sqrt(lam[lam > 0])


def reader_k16(reverse=False):
    """The narrow read's construction, verbatim (its laws, G and C_eff), with an option to list the laws reversed."""
    K = 16
    v, u = np.eye(K)[:2]
    strong, weak, small = v + u, v - u, 7 * 2.0 ** -30
    support = np.eye(K) * 4.0
    support[:2] = 0
    laws = [fn.Discrete.two_point(2 * strong), fn.Discrete.two_point(2.0 ** -15 * weak),
            fn.Discrete.centred(np.vstack((support, -support)), np.full(32, 1 / 32))]
    laws += [fn.Discrete.two_point(2 * small * weak) for _ in range(8)]
    norm = np.full(K, 2.0 ** -10)
    G = np.outer(norm, norm)
    C_eff = sum(law.cov() for law in laws) + G
    R = clipped_factor(G)
    return R, (laws[::-1] if reverse else laws), C_eff


def reader_oracle(R, laws, C_eff):
    """The read's own oracle, in Decimal at 65 digits: the relative excess of the sampled variance of e0 - e1."""
    D = decimal.Decimal.from_float
    with decimal.localcontext() as ctx:
        ctx.prec = 65
        actual = sum((D(float(a)) - D(float(b))) ** 2 for a, b in zip(*R[:2]))
        for law in laws:
            y = [D(float(a)) - D(float(b)) for a, b in law.values[:, :2]]
            p = [D(float(q)) for q in law.probs]
            actual += sum(pi * yi * yi for pi, yi in zip(p, y)) - sum(pi * yi for pi, yi in zip(p, y)) ** 2
        nominal = D(C_eff[0, 0]) + D(C_eff[1, 1]) - 2 * D(C_eff[0, 1])
        return float(actual / nominal - 1)


def delta_read_k224(reflect):
    """The delta read's case rebuilt on one low-variance bin: G accepted at tau_K with eigenvalue -tau_K/2 on bin 0,
    and a two-point block bringing C_eff's bin-0 variance to 1.01e-12. reflect=True samples |lambda| (rev 2's eigh)."""
    K = 224
    tau = 10 * K * EPS
    lamG = np.ones(K)
    lamG[0] = -tau / 2
    G = np.diag(lamG)
    u = np.zeros(K)
    u[0] = math.sqrt(1.01e-12 + tau / 2)
    laws = [fn.Discrete.centred(np.stack([u, -u]), [0.5, 0.5])]
    C_eff = G + laws[0].cov()
    lam, V = np.linalg.eigh(G)
    R = V * np.sqrt(np.abs(lam)) if reflect else clipped_factor(G)
    return R, laws, C_eff


def legitimate(cond, seed=1):
    """A Gaussian with log-spaced eigenvalues and 60 two-point laws, C_eff their float sum (whitened-roundoff.txt)."""
    K = 224
    rng = np.random.default_rng(seed)
    Q, _ = np.linalg.qr(rng.standard_normal((K, K)))
    lam = np.logspace(0, -np.log10(cond), K)
    G = (Q * lam) @ Q.T
    G = (G + G.T) / 2
    laws = [fn.Discrete.two_point(2e-6 * rng.standard_normal(K) * np.sqrt(lam)) for _ in range(60)]
    C_eff = G + sum(law.cov() for law in laws[::-1])
    return clipped_factor(G), laws, C_eff


def corr_cond(C):
    d = np.sqrt(np.diag(C))
    lam = np.linalg.eigvalsh(C / d[:, None] / d[None, :])
    return lam.max() / lam.min()


class ReaderCase(unittest.TestCase):
    def test_stops_and_matches_the_oracle(self):
        R, laws, C = reader_k16()
        oracle = reader_oracle(R, laws, C)
        self.assertAlmostEqual(oracle, 1.4603e-6, delta=1e-10)
        m = bw.whitened_miss(R, laws, C)
        self.assertLess(abs(m / oracle - 1), 1e-3)
        with self.assertRaises(bw.Refusal):
            bw.check_whitened(R, laws, C)

    def test_float_sum_whitening_misses_it(self):
        """The rev 3 check (whiten S - C_eff with S a float sum) sees nothing here: the case is a real separation."""
        R, laws, C = reader_k16()
        S = R @ R.T + sum(law.cov() for law in laws)
        d = np.sqrt(np.diag(C))
        lam, W = np.linalg.eigh(C / d[:, None] / d[None, :])
        A = (W / np.sqrt(lam)) / d[:, None]
        self.assertLess(np.linalg.norm(A.T @ (S - C) @ A, 2), 1e-12)

    def test_order_of_laws_does_not_matter(self):
        f, r = reader_k16(), reader_k16(reverse=True)
        mf, mr = bw.whitened_miss(*f), bw.whitened_miss(*r)
        self.assertLess(abs(mf / mr - 1), 1e-9)
        with self.assertRaises(bw.Refusal):
            bw.check_whitened(*r)


class DeltaReadCase(unittest.TestCase):
    def test_clipped_and_reflected_both_stop(self):
        for reflect, expect in ((False, 0.2462), (True, 0.4925)):
            R, laws, C = delta_read_k224(reflect)
            self.assertAlmostEqual(bw.whitened_miss(R, laws, C), expect, delta=1e-3)
            with self.assertRaises(bw.Refusal):
                bw.check_whitened(R, laws, C)


class Legitimate(unittest.TestCase):
    def test_passes_near_cond_1e10(self):
        R, laws, C = legitimate(1e10)
        self.assertGreater(corr_cond(C), 5e9)
        m = bw.check_whitened(R, laws, C)
        self.assertGreater(m, 0)
        self.assertLess(m, 1e-6)


class Exactness(unittest.TestCase):
    def test_products_and_sums_are_error_free(self):
        x = 1 + 2.0 ** -30                         # x*x = 1 + 2**-29 + 2**-60, not a float64
        R = np.array([[x]])
        laws = [fn.Discrete(np.array([[2.0 ** -40], [-2.0 ** -40]]), np.array([0.5, 0.5]))] * 3
        C = np.array([[1 + 2.0 ** -29]])
        self.assertEqual(bw.discrepancy(R, laws, C)[0, 0], 2.0 ** -60 + 3 * 2.0 ** -80)

    def test_residual_mean_is_removed(self):
        law = fn.Discrete(np.array([[3.0], [1.0]]), np.array([0.5, 0.5]))      # mean 2, variance 1
        self.assertEqual(bw.discrepancy(np.zeros((1, 0)), [law], np.array([[1.0]]))[0, 0], 0.0)

    def test_only_kept_modes_are_whitened(self):
        """A correlation matrix of rank 1: its null mode is dropped, as chi2_nonnull drops it, so an exact match is 0."""
        R = np.array([[1.0], [1.0]])
        self.assertEqual(bw.check_whitened(R, [], R @ R.T), 0.0)

    def test_exact_match_is_zero(self):
        R = np.diag([1.0, 2.0, 0.5])
        self.assertEqual(bw.check_whitened(R, [], R @ R.T), 0.0)


class FailClosed(unittest.TestCase):
    def test_not_formed_without_positive_diagonal(self):
        C = np.diag([1.0, 0.0])
        self.assertIsNone(bw.whitened_miss(np.eye(2), [], C))
        self.assertIsNone(bw.check_whitened(np.eye(2), [], C))

    def test_non_finite_target_or_norm_stops(self):
        with self.assertRaises(bw.Refusal):
            bw.check_whitened(np.eye(2), [], np.array([[1.0, np.nan], [np.nan, 1.0]]))
        with self.assertRaises(bw.Refusal):
            bw.check_whitened(np.array([[np.nan, 0.0], [0.0, 1.0]]), [], np.eye(2))

    def test_tolerance_is_inclusive(self):
        R = np.array([[math.sqrt(1 + 2.0 ** -20)]])
        m = bw.whitened_miss(R, [], np.eye(1))
        self.assertEqual(bw.check_whitened(R, [], np.eye(1), tol=m), m)
        with self.assertRaises(bw.Refusal):
            bw.check_whitened(R, [], np.eye(1), tol=m * (1 - 1e-6))


if __name__ == "__main__":
    unittest.main()
