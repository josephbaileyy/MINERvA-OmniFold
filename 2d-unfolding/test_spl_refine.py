"""Synthetic tests for the pinned S-SPL refinement."""

import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

THREAD_VARS = ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS")
for name in THREAD_VARS:
    os.environ[name] = "1"

import numpy as np
from scipy.optimize import OptimizeResult
from scipy.special import expit

# Isolated mode leaves the script's directory out of sys.path.
sys.path.insert(0, str(Path(__file__).resolve().parent))
import spl_refine as spl


def pinned_knots(n_axes, low=0.0, high=1.0):
    return {
        "axis_knots": np.repeat(np.linspace(low, high, 8)[:, None], n_axes, axis=1),
        "pair_knots": np.repeat(np.linspace(low, high, 4)[:, None], n_axes, axis=1),
    }


def weighted_labels(feat, positive, negative):
    """Represent both labels at each point with their respective weights."""
    return np.concatenate((feat, feat)), np.concatenate((positive, -negative))


class TestSPLRefine(unittest.TestCase):
    def setUp(self):
        self.rng = np.random.default_rng(24681357)
        x = self.rng.uniform(0.0, 1.0, size=96)
        self.feat, self.signed_w = weighted_labels(x[:, None], 0.4 + 1.6 * x, np.ones(x.size))
        self.options = dict(**pinned_knots(1), lam=0.08, threads=1, tol=1e-12, max_iter=1000)

    def refine(self, feat=None, signed_w=None, **options):
        return spl.refine_stay_positive_spl(
            self.feat if feat is None else feat,
            self.signed_w if signed_w is None else signed_w,
            **(self.options | options),
        )

    def test_float64_nonnegative_bitwise_repeat(self):
        refined, g, fraction = self.refine()
        for first, second in zip((refined, g, fraction), self.refine()):
            self.assertEqual(first.dtype, np.float64)
            self.assertEqual(first.tobytes(), second.tobytes())
        self.assertTrue(np.all(refined >= 0.0))
        self.assertGreaterEqual(fraction, 0.0)
        self.assertLessEqual(fraction, 1.0)
        self.assertGreater(fraction, 0.0)
        self.assertLess(fraction, 1.0)
        np.testing.assert_array_equal(refined, np.abs(self.signed_w) * np.maximum(0, 2 * g - 1))
        self.assertEqual(fraction, np.mean(2 * g - 1 < 0))

    def test_probability_clips_before_reweighting(self):
        beta = np.zeros(11, dtype=np.float64)
        beta[0] = 1000.0
        beta[1] = -2000.0
        feat = np.array([[0.0], [1.0], [0.0], [1.0]])
        signed_w = np.array([1.0, 1.0, -1.0, -1.0])
        result = OptimizeResult(success=True, nit=2, x=beta, fun=1.0, jac=np.zeros_like(beta))
        with patch.object(spl, "minimize", return_value=result):
            refined, g, fraction = self.refine(feat, signed_w)
        np.testing.assert_array_equal(g, [1e-6, 1 - 1e-6, 1e-6, 1 - 1e-6])
        np.testing.assert_array_equal(refined, [0.0, 2 * (1 - 1e-6) - 1, 0.0, 2 * (1 - 1e-6) - 1])
        self.assertEqual(fraction, 0.5)

    def test_known_density_integral_without_clipping(self):
        count = 1024
        x = (np.arange(count) + self.rng.random(count)) / count
        data, background = 2 + 2 * x, 1 + 0.25 * x
        feat, signed_w = weighted_labels(x[:, None], data / count, background / count)
        refined, g, fraction = self.refine(feat, signed_w)
        self.assertEqual(fraction, 0.0)
        self.assertTrue(np.all(g > 0.5))
        x_rows = feat[:, 0]
        # Closed form: integral on [0, 0.5] of (1 + 1.75*x) dx = 0.5 + 1.75/8 = 0.71875.
        # This partial mass tests the fitted shape: a flat fit (lam 1e6) gives 0.80965.
        self.assertAlmostEqual(refined[x_rows < 0.5].sum(), 0.71875, delta=1e-3)
        # Integral on [0,1] of D(x) - B(x) = 1 + 1.75*x is 1 + 1.75/2.
        # The total is implied by the unpenalized intercept: sum |w| (2g - 1) = sum signed_w
        # whenever nothing is clipped.
        self.assertAlmostEqual(refined.sum(), 1 + 1.75 / 2, delta=1e-3)

    def test_scale_invariance(self):
        refined, g, fraction = self.refine()
        scaled, scaled_g, scaled_fraction = self.refine(signed_w=7.25 * self.signed_w)
        # Probabilities agree to 1e-8 absolute and the clipped row share agrees exactly.
        np.testing.assert_allclose(scaled_g, g, rtol=0.0, atol=1e-8)
        self.assertEqual(scaled_fraction, fraction)
        np.testing.assert_allclose(scaled, 7.25 * refined, rtol=0.0, atol=3e-7)

    def test_minimize_solver_controls(self):
        with patch.object(spl, "minimize", wraps=spl.minimize) as minimize:
            self.refine(tol=2e-10, max_iter=451)
        minimize.assert_called_once()
        args, kwargs = minimize.call_args
        self.assertEqual(kwargs["method"], "L-BFGS-B")
        self.assertIs(kwargs["jac"], True)
        self.assertEqual(kwargs["options"], {"ftol": 2e-10, "gtol": 2e-10, "maxiter": 451})
        self.assertNotIn("tol", kwargs)
        self.assertEqual(args[1].dtype, np.float64)
        np.testing.assert_array_equal(args[1], np.zeros(11))

    def test_gradient_against_central_difference(self):
        feat = self.rng.random((18, 2))
        design = spl._design_matrix(feat, **pinned_knots(2))
        signs = np.tile([1.0, -1.0], 9)
        weights = self.rng.uniform(0.2, 2.0, len(feat))
        weights /= weights.mean()
        beta = self.rng.normal(scale=0.3, size=design.shape[1])
        lam = 0.21

        def objective(coefficients):
            positive = signs > 0
            p = expit(design @ coefficients)
            logloss = -np.log(np.where(positive, p, 1.0 - p))
            return weights @ logloss + (lam / 2) * np.sum(coefficients[1:] ** 2)

        loss, gradient = spl._loss_gradient(beta, design, signs, weights, lam)
        self.assertAlmostEqual(loss, objective(beta), delta=5e-13)
        step = 1e-5
        expected = np.array([
            (objective(beta + shift) - objective(beta - shift)) / (2 * step)
            for shift in step * np.eye(len(beta))
        ])
        np.testing.assert_allclose(gradient, expected, rtol=0.0, atol=5e-9)

    def test_template_knots_linear_and_deterministic(self):
        template = np.array([[12.0, 1.0], [0.0, 19.0], [6.0, 7.0]])
        knots = spl.template_knots(template, 4)
        np.testing.assert_array_equal(knots, [[0.0, 1.0], [4.0, 5.0], [8.0, 11.0], [12.0, 19.0]])
        np.testing.assert_array_equal(knots, spl.template_knots(template[[1, 2, 0]], 4))
        self.assertEqual(knots.dtype, np.float64)
        self.assertTrue(np.all(np.diff(knots, axis=0) > 0))

    def test_template_knots_refusals(self):
        template = np.array([[0.0, 1.0], [1.0, 1.0], [2.0, 3.0]])
        with self.assertRaisesRegex(spl.SPLRefusal, "at least 2"):
            spl.template_knots(template, 1)
        with self.assertRaisesRegex(spl.SPLRefusal, "strictly increasing"):
            spl.template_knots(template, 3)
        for bad in (template.astype(np.float32), template * np.nan, template[:, 0], template[:0]):
            with self.subTest(shape=bad.shape, dtype=bad.dtype), self.assertRaises(spl.SPLRefusal):
                spl.template_knots(bad, 2)

    def test_basis_clamps_and_contains_each_tensor_product(self):
        feat = np.array([[-1.0, 2.0], [0.0, 1.0], [0.29, 0.57]])
        knots = pinned_knots(2)
        design = spl._design_matrix(feat, **knots)
        self.assertEqual(design.shape, (3, 1 + 2 * 10 + 36))
        np.testing.assert_array_equal(design[0], design[1])
        np.testing.assert_array_equal(np.flatnonzero(design[0]), [0, 1, 20, 26])
        np.testing.assert_allclose(design[:, 1:11].sum(axis=1), 1.0)
        np.testing.assert_allclose(design[:, 11:21].sum(axis=1), 1.0)
        left = spl._cubic_basis(feat[:, 0], knots["pair_knots"][:, 0])
        right = spl._cubic_basis(feat[:, 1], knots["pair_knots"][:, 1])
        expected_pair = np.einsum("ni,nj->nij", left, right).reshape(3, 36)
        np.testing.assert_array_equal(design[:, 21:], expected_pair)

    def test_cubic_basis_with_subnormal_knot_range(self):
        knots = np.arange(8, dtype=np.float64) / 8
        x = np.array([-1.0, 0.0, 0.25, 0.375, 0.875, 1.0])
        scale = 2.0 ** -1040
        np.testing.assert_array_equal(
            spl._cubic_basis(x * scale, knots * scale), spl._cubic_basis(x, knots)
        )

    def test_pinned_axis_and_pair_knots_change_predictions(self):
        feat = self.rng.random((220, 2))
        x, y = feat.T
        p = expit(np.sin(9 * x) - 2.5 * x * y)
        feat, signed_w = weighted_labels(feat, p, 1.0 - p)
        knots = pinned_knots(2)
        _, g, _ = self.refine(feat, signed_w, **knots)
        for key in knots:
            with self.subTest(key=key):
                changed = knots | {key: knots[key] ** 2}
                _, new_g, _ = self.refine(feat, signed_w, **changed)
                self.assertGreater(np.max(np.abs(g - new_g)), 1e-3)

    def test_lambda_changes_predictions(self):
        _, low_penalty_g, _ = self.refine(lam=1e-4)
        _, high_penalty_g, _ = self.refine(lam=100)
        self.assertGreater(np.max(np.abs(low_penalty_g - high_penalty_g)), 0.05)

    def test_five_axis_pair_columns_lower_loss(self):
        feat = self.rng.random((420, 5))
        x1, x2, _, x4, x5 = feat.T
        p = expit(0.2 + 0.6 * x1 - 0.5 * x5 + 20 * (x2 - 0.5) * (x4 - 0.5))
        feat, signed_w = weighted_labels(feat, p, 1.0 - p)
        knots = pinned_knots(5)
        lam, tol, max_iter = 0.03, 1e-11, 1700
        _, pair_g, _ = self.refine(feat, signed_w, **knots, lam=lam, tol=tol, max_iter=max_iter)

        design = spl._design_matrix(feat, **knots)
        self.assertEqual(design.shape, (len(feat), 411))
        additive = design[:, :51].copy()
        weights = np.abs(signed_w) / np.mean(np.abs(signed_w))
        signs = np.sign(signed_w)
        beta = spl._fit(additive, signs, weights, lam, tol, max_iter)
        additive_g = expit(additive @ beta)

        def logloss(g):
            return -weights @ np.log(np.where(signs > 0, g, 1.0 - g))

        self.assertLess(logloss(pair_g), 0.85 * logloss(additive_g))

    def test_overlapping_and_touching_hulls_without_duplicate_rows(self):
        cases = (
            ([[0, 0], [2, 0], [0, 2], [1, -1], [3, 1], [1, 3]], [1, 1, 1, -1, -1, -1]),
            ([[0, 0], [2, 0], [1, 0], [1, 1]], [1, 1, -1, -1]),
        )
        for points, weights in cases:
            with self.subTest(points=points):
                feat, signed_w = np.array(points, dtype=np.float64), np.array(weights, dtype=np.float64)
                _, g, _ = self.refine(feat, signed_w, **pinned_knots(2, -1, 3))
                self.assertTrue(np.isfinite(g).all())

    def test_disjoint_3d_hulls_with_overlapping_2d_projections(self):
        # The positive triangle lies on x+y+z=0 and the negative triangle on x+y+z=1.
        positive = np.array([[-2.0, -2.0, 4.0], [2.0, -2.0, 0.0], [0.0, 2.0, -2.0]])
        feat = np.concatenate((positive, positive + [0.0, 0.0, 1.0]))
        signed_w = np.array([1.0, 1.0, 1.0, -1.0, -1.0, -1.0])
        for projection in ((0, 1), (0, 2), (1, 2)):
            with self.subTest(projection=projection):
                self.refine(feat[:, projection], signed_w, **pinned_knots(2, -2, 5))
        with self.assertRaisesRegex(spl.SPLRefusal, "do not intersect"):
            self.refine(feat, signed_w, **pinned_knots(3, -2, 5))

    def test_disjoint_hulls_with_small_normalized_gap(self):
        feat = np.array([[0.0], [1e-9], [1.0]])
        with self.assertRaises(spl.SPLRefusal):
            self.refine(feat, np.array([1.0, -1.0, -1.0]))

    def test_constant_feature_axis(self):
        feat = np.full((2, 1), 0.5)
        _, g, _ = self.refine(feat, np.array([1.0, -1.0]))
        np.testing.assert_array_equal(g, [0.5, 0.5])

    def test_threads_two(self):
        with patch.dict(os.environ, dict.fromkeys(THREAD_VARS, "2")):
            _, g, _ = self.refine(threads=2)
        self.assertTrue(np.isfinite(g).all())

    def test_thread_environment_matches_exactly(self):
        for name in THREAD_VARS:
            for bad in (None, "2", " 1 ", "+1"):
                with self.subTest(name=name, value=bad), patch.dict(os.environ):
                    if bad is None:
                        del os.environ[name]
                    else:
                        os.environ[name] = bad
                    with self.assertRaisesRegex(spl.SPLRefusal, name):
                        self.refine()

    def test_nonpositive_lambda(self):
        for lam in (0.0, -1.0):
            with self.subTest(lam=lam), self.assertRaisesRegex(spl.SPLRefusal, "lam"):
                self.refine(lam=lam)

    def test_nonpositive_tol(self):
        for tol in (0.0, -1.0):
            with self.subTest(tol=tol), self.assertRaisesRegex(spl.SPLRefusal, "tol"):
                self.refine(tol=tol)

    def test_zero_weight_or_empty_class(self):
        weights = self.signed_w.copy()
        weights[-1] = -0.0
        with self.assertRaisesRegex(spl.SPLRefusal, "zero weights"):
            self.refine(signed_w=weights)
        for sign in (1.0, -1.0):
            with self.subTest(sign=sign), self.assertRaisesRegex(spl.SPLRefusal, "both classes"):
                self.refine(signed_w=sign * np.abs(self.signed_w))

    def test_nonfloat64_or_nonfinite_inputs(self):
        arrays = {"feat": self.feat, "signed_w": self.signed_w, **pinned_knots(1)}
        for name, array in arrays.items():
            for bad in (array.astype(np.float32), array.astype(np.int64), array.astype(np.complex128)):
                with self.subTest(name=name, dtype=bad.dtype):
                    with self.assertRaisesRegex(spl.SPLRefusal, name):
                        self.refine(**{name: bad})
            for value in (np.nan, np.inf, -np.inf):
                with self.subTest(name=name, value=value):
                    bad = array.copy()
                    bad.flat[-1] = value
                    with self.assertRaisesRegex(spl.SPLRefusal, name):
                        self.refine(**{name: bad})
        for name in ("lam", "tol"):
            for bad in (np.float32(0.1), "0.1", np.nan, np.inf, -np.inf):
                with self.subTest(name=name, value=bad), self.assertRaisesRegex(spl.SPLRefusal, name):
                    self.refine(**{name: bad})

    def test_shape_mismatches(self):
        cases = {
            "feat": [self.feat.ravel(), self.feat[:, :0], self.feat[:0], self.feat[:, :, None]],
            "signed_w": [self.signed_w[:-1], self.signed_w[:, None]],
            "axis_knots": [self.options["axis_knots"][:-1], pinned_knots(2)["axis_knots"]],
            "pair_knots": [self.options["pair_knots"][:-1], pinned_knots(2)["pair_knots"]],
        }
        for name, bad_arrays in cases.items():
            for bad in bad_arrays:
                with self.subTest(name=name, shape=bad.shape), self.assertRaises(spl.SPLRefusal):
                    self.refine(**{name: bad})

    def test_non_increasing_knots_beyond_first_axis_or_row(self):
        feat = np.column_stack((self.feat[:, 0], self.feat[:, 0] ** 2))
        for key in ("axis_knots", "pair_knots"):
            for row, axis, offset in ((1, 1, 0.0), (3, 0, -0.1)):
                with self.subTest(key=key, row=row, axis=axis):
                    knots = pinned_knots(2)
                    knots[key][row, axis] = knots[key][row - 1, axis] + offset
                    with self.assertRaisesRegex(spl.SPLRefusal, "strictly increasing"):
                        self.refine(feat, **knots)

    def test_linprog_non_infeasible_failure(self):
        with patch.object(spl, "linprog", return_value=OptimizeResult(status=4, success=False)):
            with self.assertRaisesRegex(spl.SPLRefusal, "feasibility solver failed"):
                self.refine()

    def test_nonfinite_linprog_result(self):
        result = OptimizeResult(status=0, success=True, x=np.full(len(self.feat), np.nan), fun=0.0)
        with patch.object(spl, "linprog", return_value=result):
            with self.assertRaisesRegex(spl.SPLRefusal, "non-finite result"):
                self.refine()

    def test_optimizer_failure_and_iteration_cap(self):
        with self.assertRaisesRegex(spl.SPLRefusal, "max_iter"):
            self.refine(max_iter=1)
        for success, nit, message in ((False, 0, "failed"), (True, 9, "max_iter")):
            with self.subTest(success=success, nit=nit):
                result = OptimizeResult(success=success, nit=nit)
                with patch.object(spl, "minimize", return_value=result):
                    with self.assertRaisesRegex(spl.SPLRefusal, message):
                        self.refine(max_iter=9)
        with patch.object(spl, "minimize", return_value=OptimizeResult(success=False)):
            with self.assertRaisesRegex(spl.SPLRefusal, "failed"):
                self.refine()

    def test_nonfinite_optimizer_result(self):
        good = dict(success=True, nit=2, x=np.zeros(11), fun=0.0, jac=np.zeros(11))
        for field, bad in (("x", np.full(11, np.nan)), ("fun", np.inf), ("jac", np.full(11, -np.inf))):
            with self.subTest(field=field):
                result = OptimizeResult(good | {field: bad})
                with patch.object(spl, "minimize", return_value=result):
                    with self.assertRaisesRegex(spl.SPLRefusal, "non-finite result"):
                        self.refine()


if __name__ == "__main__":
    unittest.main()
