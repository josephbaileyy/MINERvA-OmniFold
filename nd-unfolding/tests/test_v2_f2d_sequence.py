"""Tests for v2_f2d_sequence.coverage_freeze: section 4.6's steps 2-5 on small synthetic C_T (section 7.2, "The
sequence of section 4.6", and the K = 1, zero-diagonal, all-zero and non-finite edge cases)."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

_ND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_ND))
import v2_f2d_sequence as sq  # noqa: E402  (first, so the module under test is the one beside these tests)
import v2_f2d_grade as g  # noqa: E402
import fd_1b_null as fn  # noqa: E402

SMALL = {"n_mc": 4000, "n_mat": 12, "n_vec": 400}
N = 40


def case(C_stat, gauss_rest=None, deltas=()):
    C_stat = np.asarray(C_stat, float)
    gauss_rest = np.zeros_like(C_stat) if gauss_rest is None else np.asarray(gauss_rest, float)
    laws = [fn.Discrete.two_point(np.asarray(d, float)) for d in deltas]
    gauss = gauss_rest + C_stat
    C_T = gauss + sum((law.cov() for law in laws), np.zeros_like(gauss))
    return C_T, laws, gauss, gauss_rest, C_stat


def root(k=0):
    return g.stream_root(3_000_000 + k, 2, 0)


GOOD = case(np.diag([0.5, 0.4, 0.6]), np.diag([0.1, 0.1, 0.1]), deltas=([0.3, 0.2, 0.1], [0.0, 0.25, -0.2]))


class Sequence(unittest.TestCase):
    def test_all_formed(self):
        out = sq.coverage_freeze(*GOOD, N, root(), True, **SMALL)
        self.assertEqual((out["per_bin"], out["joint"]), ("formed", "formed"))
        self.assertEqual(out["reference"]["seed"], g.streams(root())[0])
        self.assertIsNotNone(out["reference"]["q_used"])
        self.assertTrue(np.all(np.isfinite(out["reference"]["p_used"])))
        self.assertGreater(out["diagnostic"]["joint_divisor"], 0)
        self.assertTrue(np.all(out["diagnostic"]["cell_divisor"] == SMALL["n_mat"]))
        again = sq.coverage_freeze(*GOOD, N, root(), True, **SMALL)
        self.assertEqual(again["diagnostic"]["digest"], out["diagnostic"]["digest"])
        other = sq.coverage_freeze(*GOOD, N, root(1), True, **SMALL)
        self.assertNotEqual(other["diagnostic"]["digest"], out["diagnostic"]["digest"])

    def test_per_bin_draws_do_not_depend_on_the_joint(self):
        a = sq.coverage_freeze(*GOOD, N, root(), True, **SMALL)
        b = sq.coverage_freeze(*GOOD, N, root(), False, **SMALL)
        self.assertTrue(np.array_equal(a["reference"]["p_cell"], b["reference"]["p_cell"]))
        direct = g.fixed_reference(GOOD[1], GOOD[2], GOOD[0], g.streams(root())[0], joint=False, n_mc=SMALL["n_mc"])
        self.assertTrue(np.array_equal(a["reference"]["p_cell"], direct["p_cell"]))

    def test_joint_gate_fails_on_a_gradable_matrix(self):
        """A gradable marginal bin and an existing joint family that fails a matrix gate: the per-bin family is graded,
        the joint is INCONCLUSIVE, and neither q(T) nor a joint diagnostic is computed."""
        C = case([[1.0, 1.0, 0.0], [1.0, 1.0, 0.0], [0.0, 0.0, 1.0]])
        with mock.patch.object(g, "_joint_inside", side_effect=AssertionError("joint content computed")):
            out = sq.coverage_freeze(*C, N, root(), True, **SMALL)
        self.assertEqual((out["per_bin"], out["joint"]), ("formed", "INCONCLUSIVE"))
        self.assertIsNone(out["reference"]["q_used"])
        self.assertTrue(np.all(np.isnan(out["diagnostic"]["q"])))
        self.assertEqual(out["diagnostic"]["joint_divisor"], 0)
        with mock.patch.object(g, "noise_diagnostic", wraps=g.noise_diagnostic) as spy:
            sq.coverage_freeze(*C, N, root(), True, **SMALL)
        self.assertIs(spy.call_args.args[6], False)                    # no joint contents asked for

    def test_a_simulated_content_in_an_ungradable_bin_stops(self):
        C = case(np.diag([1.0, 0.7, 0.0]))
        real = g.noise_diagnostic

        def leaky(*a, **k):
            d = real(*a, **k)
            d["pi"][:, 2] = 0.5
            return d
        with mock.patch.object(g, "noise_diagnostic", side_effect=leaky):
            with self.assertRaises(sq.SequenceStop):
                sq.coverage_freeze(*C, N, root(), False, **SMALL)

    def test_a_zero_diagonal_bin(self):
        C = case(np.diag([1.0, 0.7, 0.0]))
        with mock.patch.object(g, "_joint_inside", side_effect=AssertionError("joint content computed")):
            out = sq.coverage_freeze(*C, N, root(), True, **SMALL)
        self.assertEqual(out["gradable"], [True, True, False])
        self.assertEqual(out["joint"], "INCONCLUSIVE")
        p = out["reference"]["p_used"]
        self.assertTrue(np.isnan(p[2]) and np.all(np.isfinite(p[:2])))
        self.assertTrue(np.all(np.isnan(out["diagnostic"]["pi"][:, 2])))
        self.assertEqual(out["diagnostic"]["cell_divisor"].tolist(), [SMALL["n_mat"], SMALL["n_mat"], 0])

    def test_no_gradable_bin_draws_nothing(self):
        C = case(np.zeros((3, 3)))
        with mock.patch.object(fn, "check_matched", side_effect=AssertionError("check_matched called")), \
                mock.patch.object(g, "noise_diagnostic", side_effect=AssertionError("matrices drawn")), \
                mock.patch.object(g, "fixed_reference", side_effect=AssertionError("reference drawn")):
            for joint_exists in (True, False):
                out = sq.coverage_freeze(*C, N, root(), joint_exists, **SMALL)
                self.assertEqual(out["per_bin"], "INCONCLUSIVE")
                self.assertEqual(out["joint"], "INCONCLUSIVE" if joint_exists else "absent")
                self.assertIsNone(out["reference"])
                self.assertIsNone(out["diagnostic"])

    def test_joint_absent(self):
        out = sq.coverage_freeze(*GOOD, N, root(), False, **SMALL)
        self.assertEqual(out["joint"], "absent")
        self.assertIsNone(out["reference"]["q_used"])
        self.assertTrue(np.all(np.isnan(out["diagnostic"]["q"])))
        self.assertEqual(out["diagnostic"]["joint_divisor"], 0)

    def test_k_equal_one(self):
        C = case([[0.8]], [[0.2]], deltas=([0.4],))
        out = sq.coverage_freeze(*C, N, root(), False, **SMALL)
        self.assertEqual(out["per_bin"], "formed")
        self.assertEqual(out["reference"]["p_used"].shape, (1,))

    def test_non_finite_or_misshapen_stops(self):
        C = list(GOOD)
        C[0] = GOOD[0].copy()
        C[0][1, 2] = np.inf
        with self.assertRaises(sq.SequenceStop):
            sq.coverage_freeze(*C, N, root(), True, **SMALL)
        for bad in (np.zeros((2, 3)), np.zeros((0, 0)), np.zeros(3)):
            C[0] = bad
            with self.assertRaises(sq.SequenceStop):
                sq.coverage_freeze(*C, N, root(), True, **SMALL)


if __name__ == "__main__":
    unittest.main()
