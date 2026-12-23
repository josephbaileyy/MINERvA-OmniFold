"""Synthetic tests for stay-positive random Fourier feature refinement."""

import os
import sys
import unittest
from pathlib import Path
from time import perf_counter
from unittest.mock import patch


THREAD_VARIABLES = ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS")
for variable in THREAD_VARIABLES:
    os.environ[variable] = "1"

# Isolated script execution omits the script directory from sys.path.
sys.path.insert(0, str(Path(__file__).resolve().parent))

import numpy as np
from scipy.optimize import OptimizeResult, linprog

import srff_refine
from srff_refine import SRFFRefusal, draw_frequencies, refine_stay_positive_srff


# Reference copy of the merged full-row overlap check.
def _merged_check_overlap(z, positive):
    """Refuse unless the class convex hulls in z intersect; contact counts.

    Documented limit: the check is relative to the per-axis span, with a
    HiGHS primal feasibility tolerance of 1e-10. A gap below about 1e-10 * span,
    or one lost in float64 when the min-shift is >= 2**53 * gap, counts as
    contact, and contact is accepted by design. Production |z| stays small via
    the pinned template standardization.
    """
    # Documented limit: a gap below ~1e-10 * span (HiGHS tolerance, span-relative)
    # or lost to float64 at a min-shift >= 2**53 * gap counts as contact (accepted).
    # An invertible affine rescaling of each axis preserves hull intersection.
    # Halve extreme coordinates before taking a range to keep it finite.
    with np.errstate(under="ignore"):
        largest = np.max(np.abs(z), axis=0)
        coordinates = z * np.where(largest > np.finfo(np.float64).max / 2, 0.5, 1.0)
        coordinates -= coordinates.min(axis=0)
        span = coordinates.max(axis=0)
        coordinates /= np.where(span > 0.0, span, 1.0)

    # Find nonnegative convex coefficients for each class with equal barycenters.
    a_eq = np.vstack((positive, ~positive, coordinates.T))
    a_eq[2:, ~positive] *= -1.0
    b_eq = np.zeros(a_eq.shape[0], dtype=np.float64)
    b_eq[:2] = 1.0
    try:
        result = linprog(
            np.zeros(z.shape[0], dtype=np.float64),
            A_eq=a_eq,
            b_eq=b_eq,
            bounds=(0.0, None),
            method="highs",
            options={"primal_feasibility_tolerance": 1e-10},
        )
    except (ArithmeticError, RuntimeError, ValueError) as exc:
        raise SRFFRefusal("convex hull overlap solver failed") from exc
    if result.status == 2:
        raise SRFFRefusal("the class convex hulls do not intersect")
    if not result.success:
        raise SRFFRefusal(f"convex hull overlap solver failed: {result.message}")
    # A strict gap along any axis certifies disjointness even below the LP tolerance.
    pos_z, neg_z = z[positive], z[~positive]
    if np.any(pos_z.max(axis=0) < neg_z.min(axis=0)) or np.any(neg_z.max(axis=0) < pos_z.min(axis=0)):
        raise SRFFRefusal("the class convex hulls do not intersect")


class SRFFTests(unittest.TestCase):
    def setUp(self):
        self.feat = np.array([[0.0], [1.0], [0.0], [1.0]])
        self.signed_w = np.array([2.0, 3.0, -1.0, -1.0])
        freq, phase = draw_frequencies(1, 8, seed=412)
        self.options = dict(
            mean=np.array([0.5]), sd=np.array([0.25]), freq=freq, phase=phase,
            lam=0.1, threads=1, tol=1e-10, max_iter=500,
        )

    def fit(self, **overrides):
        args = dict(self.options, feat=self.feat, signed_w=self.signed_w)
        args.update(overrides)
        return refine_stay_positive_srff(**args)

    def test_seeded_overlap_equivalence(self):
        rng = np.random.default_rng(845821)
        outcomes = set()
        for case in range(216):
            max_rows = 3000 if case % 11 == 0 else 500
            n_rows = int(rng.integers(50, max_rows + 1))
            n_rows = {0: 50, 6: 3000}.get(case, n_rows)
            n_positive = 2500 if case == 6 else int(rng.integers(n_rows // 5, 4 * n_rows // 5))
            labels = np.arange(n_rows) < n_positive
            feat = rng.uniform(-1.0, 1.0, size=(n_rows, int(rng.integers(2, 5))))
            kind = case % 6
            if kind == 0:
                feat[n_positive] = feat[0]  # Guarantee overlap.
            elif kind in (1, 2, 3):
                gap = {1: 0.2, 2: 1e-9, 3: 1e-11}[kind]
                feat[labels, 0] = rng.uniform(0.0, 0.5, n_positive)
                feat[~labels, 0] = rng.uniform(0.5 + gap, 1.0, n_rows - n_positive)
                feat[[0, 1, n_positive, n_positive + 1], 0] = [0.0, 0.5, 0.5 + gap, 1.0]
                feat[n_positive, 1:] = feat[1, 1:]
            else:
                # Separate along x + y while the individual axis ranges overlap.
                gap = 0.2 if kind == 4 else 1e-11
                feat[:, 1] = -feat[:, 0] + np.where(labels, 0.0, gap)
            order = rng.permutation(n_rows)
            feat, labels = feat[order], labels[order]
            with self.subTest(case=case, n_rows=n_rows, kind=kind):
                try:
                    _merged_check_overlap(feat, labels)
                except SRFFRefusal:
                    expected = False
                else:
                    expected = True
                try:
                    srff_refine._check_overlap(feat, labels)
                except SRFFRefusal:
                    accepted = False
                else:
                    accepted = True
                self.assertEqual(accepted, expected)
                outcomes.add(accepted)
        self.assertEqual(outcomes, {False, True})

    def test_subsample_misses_full_hull_overlap(self):
        labels = np.ones(srff_refine.OVERLAP_K + 3, dtype=bool)
        labels[[0, -1]] = False
        majority = np.flatnonzero(labels)
        rng = np.random.default_rng(srff_refine.OVERLAP_SEED)
        sampled_majority = rng.choice(majority, srff_refine.OVERLAP_K, replace=False)
        omitted, = np.setdiff1d(majority, sampled_majority)
        feat = np.zeros((labels.size, 1))
        feat[~labels] = 1.0
        feat[omitted] = 2.0  # This row sets the full span and makes the hulls meet.

        info = {}
        with patch.object(srff_refine, "linprog", wraps=linprog) as solve:
            srff_refine._check_overlap(feat, labels, overlap_info=info)
        self.assertEqual(solve.call_count, 2)
        sample, full = (call.kwargs for call in solve.call_args_list)
        selected = np.sort(np.concatenate((sampled_majority, np.flatnonzero(~labels))))
        np.testing.assert_array_equal(sample["A_eq"], full["A_eq"][:, selected])
        np.testing.assert_array_equal(sample["b_eq"], full["b_eq"])
        for key in ("bounds", "method", "options"):
            self.assertEqual(sample[key], full[key])
        self.assertEqual(info, dict(overlap_path="full", k=2048, seed=20261221, n_rows=labels.size))

    def test_failed_subsample_certificate_falls_back(self):
        feat = np.array([[0.0], [1.0], [0.0], [1.0]])
        labels = np.array([True, True, False, False])
        for first in (
            OptimizeResult(status=0, success=True, x=np.zeros(4)),
            OptimizeResult(status=0, success=True, x=np.full(4, np.nan)),
            OptimizeResult(status=2, success=False, x=None),
            RuntimeError("subsample solver failed"),
        ):
            with self.subTest(first=first):
                info = {}

                def solve_sample_then_full(c, **kwargs):
                    if solve.call_count == 1:
                        if isinstance(first, RuntimeError):
                            raise first
                        return first
                    return linprog(c, **kwargs)

                with patch.object(srff_refine, "linprog", side_effect=solve_sample_then_full) as solve:
                    srff_refine._check_overlap(feat, labels, overlap_info=info)
                self.assertEqual(solve.call_count, 2)
                self.assertEqual(info["overlap_path"], "full")

    def test_certificate_clamps_negative_roundoff(self):
        feat = np.array([[0.0], [1.0], [0.0], [1.0]])
        labels = np.array([True, True, False, False])
        result = OptimizeResult(status=0, success=True, fun=0.0, x=[1.0, -1e-9, 1.0, 0.0])
        info = {}
        with patch.object(srff_refine, "linprog", return_value=result) as solve:
            srff_refine._check_overlap(feat, labels, overlap_info=info)
        solve.assert_called_once()
        self.assertEqual(info["overlap_path"], "subsample")

    def test_large_overlap_uses_subsample(self):
        n_rows = 200_000
        rng = np.random.default_rng(92531)
        feat = rng.random((n_rows, 3))
        labels = np.arange(n_rows) % 2 == 0
        info = {}

        def bounded_solve(c, **kwargs):
            self.assertEqual(c.size, 4096)
            return linprog(c, **kwargs)

        start = perf_counter()
        with patch.object(srff_refine, "linprog", side_effect=bounded_solve) as solve:
            srff_refine._check_overlap(feat, labels, overlap_info=info)
        self.assertLess(perf_counter() - start, 20.0)
        solve.assert_called_once()
        self.assertEqual(info, dict(overlap_path="subsample", k=2048, seed=20261221, n_rows=n_rows))

    def test_gap_refuses_before_any_lp(self):
        info = {}
        feat = np.array([[0.0], [0.5], [0.5 + 1e-11], [1.0]])
        with patch.object(srff_refine, "linprog") as solve:
            with self.assertRaisesRegex(SRFFRefusal, "the class convex hulls do not intersect"):
                self.fit(feat=feat, overlap_info=info)
        solve.assert_not_called()
        self.assertEqual(info, dict(overlap_path="axis_gap", k=2048, seed=20261221, n_rows=4))

    def test_public_overlap_info_and_default(self):
        info = {}
        baseline = self.fit()
        for values in (self.fit(overlap_info=None), self.fit(overlap_info=info)):
            for before, after in zip(baseline, values):
                self.assertEqual(before.tobytes(), after.tobytes())
        self.assertEqual(info, dict(overlap_path="subsample", k=2048, seed=20261221, n_rows=4))

    def test_lambda_must_be_positive(self):
        for lam in (0.0, -0.5):
            with self.subTest(lam=lam), self.assertRaisesRegex(SRFFRefusal, "lam"):
                self.fit(lam=lam)

    def test_zero_weight_refused(self):
        with self.assertRaisesRegex(SRFFRefusal, "nonzero"):
            self.fit(signed_w=np.array([2.0, 0.0, -1.0, -1.0]))

    def test_both_classes_must_have_positive_total_weight(self):
        for sign in (1.0, -1.0):
            with self.subTest(sign=sign), self.assertRaisesRegex(SRFFRefusal, "each class"):
                self.fit(signed_w=sign * np.abs(self.signed_w))

    def test_nonfinite_inputs_refused(self):
        arrays = dict(self.options, feat=self.feat, signed_w=self.signed_w)
        for name in ("feat", "signed_w", "mean", "sd", "freq", "phase", "lam", "tol"):
            for invalid in (np.nan, np.inf, -np.inf):
                with self.subTest(name=name, invalid=invalid):
                    value = np.array(arrays[name])
                    value.flat[0] = invalid
                    with self.assertRaisesRegex(SRFFRefusal, name):
                        self.fit(**{name: value})
        for name in ("threads", "max_iter"):
            with self.subTest(name=name), self.assertRaisesRegex(SRFFRefusal, name):
                self.fit(**{name: np.inf})

    def test_non_float64_data_refused(self):
        inputs = dict(self.options, feat=self.feat, signed_w=self.signed_w)
        for name in ("feat", "signed_w", "mean", "sd", "freq", "phase", "lam", "tol"):
            for dtype in (np.float32, np.int64):
                with self.subTest(name=name, dtype=dtype):
                    with self.assertRaisesRegex(SRFFRefusal, "float64"):
                        self.fit(**{name: np.asarray(inputs[name], dtype=dtype)})

    def test_shape_mismatches_refused(self):
        for name, value in (
            ("feat", self.feat.ravel()),
            ("feat", np.empty((4, 0))),
            ("signed_w", self.signed_w[:-1]),
            ("signed_w", self.signed_w[:, None]),
            ("mean", np.array(0.5)),
            ("sd", np.array([0.25, 0.25])),
            ("freq", self.options["freq"].ravel()),
            ("freq", np.empty((0, 1))),
            ("freq", np.ones((8, 2))),
            ("phase", self.options["phase"][:, None]),
            ("phase", self.options["phase"][:-1]),
            ("lam", np.array([0.1])),
            ("tol", np.array([1e-10])),
        ):
            with self.subTest(name=name, shape=value.shape), self.assertRaises(SRFFRefusal):
                self.fit(**{name: value})

    def test_nonpositive_sd_refused(self):
        for value in (0.0, -0.25):
            with self.subTest(sd=value), self.assertRaisesRegex(SRFFRefusal, "sd"):
                self.fit(sd=np.array([value]))

    def test_threads_must_match_every_setting(self):
        for variable in THREAD_VARIABLES:
            for value in (None, "2", "invalid"):
                with self.subTest(variable=variable, value=value), patch.dict(os.environ):
                    if value is None:
                        del os.environ[variable]
                    else:
                        os.environ[variable] = value
                    with self.assertRaisesRegex(SRFFRefusal, variable):
                        self.fit()

    def test_iteration_cap_refused(self):
        with self.assertRaisesRegex(SRFFRefusal, "max_iter"):
            self.fit(max_iter=1)
        result = OptimizeResult(success=True, nit=7, x=np.zeros(9))
        with patch.object(srff_refine, "minimize", return_value=result):
            with self.assertRaisesRegex(SRFFRefusal, "max_iter"):
                self.fit(max_iter=7)

    def test_optimizer_failure_refused(self):
        failure = OptimizeResult(success=False, nit=2, message="line search failed")
        with patch.object(srff_refine, "minimize", return_value=failure):
            with self.assertRaisesRegex(SRFFRefusal, "line search failed"):
                self.fit()

    def test_overlap_solver_failure_refused(self):
        failure = OptimizeResult(success=False, status=4, message="numerical failure")
        with patch.object(srff_refine, "linprog", return_value=failure):
            with self.assertRaisesRegex(SRFFRefusal, "overlap solver failed"):
                self.fit()

    def test_disjoint_hulls_refused_even_with_overlapping_axis_ranges(self):
        feat = np.array([[0., 0.], [2., 0.], [0., 2.], [2., 2.], [2., 0.5], [0.5, 2.]])
        freq, phase = draw_frequencies(2, 8, seed=412)
        with self.assertRaisesRegex(SRFFRefusal, "hulls do not intersect"):
            self.fit(feat=feat, signed_w=np.array([1., 1., 1., -1., -1., -1.]),
                     mean=np.array([1., 2.]), sd=np.array([0.5, 2.]), freq=freq, phase=phase)

    def test_small_axial_gap_is_refused(self):
        feat = np.array([[0.0], [0.5], [0.5 + 1e-12], [1.0]])
        with self.assertRaisesRegex(SRFFRefusal, "hulls do not intersect"):
            self.fit(feat=feat)

    def test_hull_boundary_contact_is_accepted(self):
        feat = np.array([[0., 0.], [2., 0.], [1., 0.], [1., 2.]])
        freq, phase = draw_frequencies(2, 8, seed=412)
        w_refined, _, _ = self.fit(feat=feat, mean=np.array([1., 2.]),
                                   sd=np.array([0.5, 2.]), freq=freq, phase=phase)
        self.assertEqual(w_refined.shape, (4,))

    def test_float64_outputs_and_bitwise_repeatability(self):
        first = self.fit()
        second = self.fit()
        for original, repeat in zip(first, second):
            self.assertEqual(original.dtype, np.dtype(np.float64))
            self.assertEqual(original.tobytes(), repeat.tobytes())
        w_refined, g, frac_clipped = first
        self.assertTrue(np.all(w_refined >= 0.0))
        self.assertTrue(np.all((1e-6 <= g) & (g <= 1.0 - 1e-6)))
        self.assertTrue(0.0 <= frac_clipped <= 1.0)

    def test_clipping_and_strictly_negative_fraction(self):
        # With pinned z = (feat - 1) / 2, the angles are 0, pi, 0, and pi/2.
        # The mocked intercept cancels the cosine coefficient at angle zero.
        feat = np.array([[1.0], [1.0 + 2.0 * np.pi], [1.0], [1.0 + np.pi]])
        ratio = 2.0 * (1.0 - 1e-6) - 1.0
        for beta, bound, weights, fraction in (
            (1000.0, 1e-6, [0.0, 0.0, 0.0, 0.0], 0.5),
            (-1000.0, 1.0 - 1e-6, [0.0, 3.0 * ratio, 0.0, ratio], 0.0),
        ):
            result = OptimizeResult(success=True, nit=1, x=np.array([beta, -beta * np.sqrt(2.0)]))
            with self.subTest(beta=beta), patch.object(srff_refine, "minimize", return_value=result):
                w_refined, g, frac_clipped = self.fit(
                    feat=feat, mean=np.array([1.0]), sd=np.array([2.0]),
                    freq=np.array([[1.0]]), phase=np.array([0.0]),
                )
                np.testing.assert_array_equal(g, [0.5, bound, 0.5, bound])
                np.testing.assert_array_equal(w_refined, weights)
                self.assertEqual(frac_clipped, fraction)

    def _check_density(self, density, integral):
        n = 256
        x = (np.arange(n, dtype=np.float64) + 0.5) / n
        background = np.ones(n, dtype=np.float64)
        feat = np.tile(x, 2)[:, None]
        signed_w = np.concatenate((density(x), -background)) / n
        expected = density(feat[:, 0]) / (density(feat[:, 0]) + 1.0)
        # The uniform template on [0, 1] pins the mean and SD for this fixture.
        freq, phase = draw_frequencies(1, 32, seed=9231)
        options = dict(mean=np.array([0.5]), sd=np.array([1.0 / np.sqrt(12.0)]),
                       freq=freq, phase=phase, lam=0.001, tol=1e-13, max_iter=3000)
        w_refined, g, frac_clipped = self.fit(feat=feat, signed_w=signed_w, **options)
        self.assertLessEqual(np.max(np.abs(g - expected)), 0.01)
        self.assertEqual(frac_clipped, 0.0)
        self.assertAlmostEqual(w_refined.sum(), integral, delta=1e-4)

        _, scaled_g, _ = self.fit(feat=feat, signed_w=7.25 * signed_w, **options)
        np.testing.assert_allclose(scaled_g, g, rtol=0.0, atol=1e-6)

    def test_symmetric_density(self):
        # Integral of 1 + (x - 1/2)^2 on [0, 1] is 1 + 1/12.
        self._check_density(lambda x: 2.0 + (x - 0.5) ** 2, 13.0 / 12.0)

    def test_asymmetric_density(self):
        # Integral of 1 + x on [0, 1] is 1 + 1/2.
        self._check_density(lambda x: 2.0 + x, 3.0 / 2.0)

    def test_minimize_receives_explicit_options_and_zero_initial_point(self):
        with patch.object(srff_refine, "minimize", wraps=srff_refine.minimize) as minimize:
            self.fit(tol=2e-11, max_iter=123)
        self.assertEqual(minimize.call_count, 1)
        args, kwargs = minimize.call_args
        self.assertEqual(args[1].dtype, np.dtype(np.float64))
        np.testing.assert_array_equal(args[1], np.zeros(9))
        self.assertEqual(kwargs["method"], "L-BFGS-B")
        self.assertIs(kwargs["jac"], True)
        self.assertEqual(kwargs["options"], {"ftol": 2e-11, "gtol": 2e-11, "maxiter": 123})
        self.assertNotIn("tol", kwargs)
        _, label_sign, v, _ = kwargs["args"]
        np.testing.assert_array_equal(label_sign, [1.0, 1.0, -1.0, -1.0])
        np.testing.assert_array_equal(v, np.abs(self.signed_w) / np.abs(self.signed_w).mean())

    def test_gradient_matches_central_finite_difference(self):
        rng = np.random.default_rng(106)
        phi = rng.normal(size=(9, 4))
        label_sign = np.array([1., -1., -1., 1., 1., -1., -1., 1., -1.])
        weights = rng.uniform(0.25, 3.0, size=9)
        v = weights / weights.mean()
        params = rng.normal(size=5)
        objective_args = (phi, label_sign, v, 0.7)
        _, gradient = srff_refine._objective(params, *objective_args)
        step = 1e-6
        numerical = np.empty_like(params)
        for i, offset in enumerate(step * np.eye(params.size)):
            plus, _ = srff_refine._objective(params + offset, *objective_args)
            minus, _ = srff_refine._objective(params - offset, *objective_args)
            numerical[i] = (plus - minus) / (2.0 * step)
        np.testing.assert_allclose(gradient, numerical, rtol=1e-7, atol=1e-8)

    def test_frequencies_and_phases_follow_one_seeded_generator(self):
        freq, phase = draw_frequencies(3, 12, seed=301)
        repeat_freq, repeat_phase = draw_frequencies(3, 12, seed=301)
        np.testing.assert_array_equal(freq, repeat_freq)
        np.testing.assert_array_equal(phase, repeat_phase)
        self.assertEqual(freq.dtype, np.dtype(np.float64))
        self.assertEqual(phase.dtype, np.dtype(np.float64))
        self.assertEqual(freq.shape, (12, 3))
        self.assertEqual(phase.shape, (12,))
        self.assertTrue(np.all((0.0 <= phase) & (phase < 2.0 * np.pi)))

        rng = np.random.default_rng(301)
        np.testing.assert_array_equal(freq, rng.standard_normal((12, 3)))
        np.testing.assert_array_equal(phase, rng.uniform(0.0, 2.0 * np.pi, 12))
        other_freq, other_phase = draw_frequencies(3, 12, seed=302)
        self.assertFalse(np.array_equal(freq, other_freq))
        self.assertFalse(np.array_equal(phase, other_phase))

    def test_coincident_rows_give_the_weighted_class_share(self):
        # M3(a): both rows sit at z = 0, so beta = 0 and the free intercept reach
        # g = 3 / (3 + 1) exactly; a penalized intercept moves g;
        # test_objective_loss_matches_the_declared_formula covers the lam factor.
        _, g, _ = self.fit(feat=np.array([[0.0], [0.0]]), signed_w=np.array([3.0, -1.0]),
                           mean=np.array([0.0]), sd=np.array([1.0]), freq=np.array([[1.0]]),
                           phase=np.array([0.0]), lam=100.0, tol=1e-12, max_iter=500)
        np.testing.assert_allclose(g, [0.75, 0.75], rtol=0.0, atol=1e-9)

    def test_objective_loss_matches_the_declared_formula(self):
        # M3(b): SUM_i v_i * logloss_i + (lam / 2) * ||beta||^2, intercept excluded.
        rng = np.random.default_rng(2207)
        phi = rng.normal(size=(9, 4))
        label_sign = np.array([1., -1., -1., 1., 1., -1., -1., 1., -1.])
        weights = rng.uniform(0.25, 3.0, size=9)
        v = weights / weights.mean()
        lam = 0.7
        for params in rng.normal(size=(5, 5)):
            with self.subTest(params=params.tolist()):
                beta = params[:-1]
                margins = label_sign * (phi @ beta + params[-1])
                expected = v @ np.logaddexp(0.0, -margins) + (lam / 2.0) * (beta @ beta)
                loss, _ = srff_refine._objective(params, phi, label_sign, v, lam)
                self.assertAlmostEqual(loss, expected, delta=1e-12 * abs(expected))

    def test_unmocked_clipping_fit(self):
        # m4: x = 0 rows lean negative (1 vs 3), so the fit must clip some rows.
        feat = np.array([[0.0], [0.5], [1.0], [0.0], [0.5], [1.0]])
        signed_w = np.array([1.0, 1.0, 3.0, -3.0, -1.0, -1.0])
        w_refined, g, frac_clipped = self.fit(feat=feat, signed_w=signed_w)
        self.assertGreater(frac_clipped, 0.0)
        self.assertEqual(frac_clipped, np.mean(2.0 * g - 1.0 < 0.0))
        expected = np.abs(signed_w) * np.maximum(0.0, 2.0 * g - 1.0)
        self.assertEqual(w_refined.tobytes(), expected.tobytes())

    def test_two_axis_zero_sd_refused(self):
        freq, phase = draw_frequencies(2, 8, seed=412)
        feat = np.array([[0.0, 0.0], [1.0, 0.0], [0.0, 0.0], [1.0, 0.0]])
        with self.assertRaisesRegex(SRFFRefusal, "sd"):
            self.fit(feat=feat, mean=np.array([0.5, 0.0]), sd=np.array([1.0, 0.0]),
                     freq=freq, phase=phase)

    def test_two_axis_density(self):
        n = 16
        centres = (np.arange(n, dtype=np.float64) + 0.5) / n
        x, y = np.meshgrid(centres, centres, indexing="ij")
        grid = np.column_stack((x.ravel(), y.ravel()))
        density = 2.0 + grid[:, 0] + grid[:, 1]
        feat = np.vstack((grid, grid))
        signed_w = np.concatenate((density, -np.ones(n * n))) / (n * n)
        expected = np.tile(density / (density + 1.0), 2)
        # The uniform template on [0, 1]^2 pins mean 1/2 and SD 1/sqrt(12) per axis.
        freq, phase = draw_frequencies(2, 64, seed=2201)
        w_refined, g, frac_clipped = self.fit(
            feat=feat, signed_w=signed_w, mean=np.array([0.5, 0.5]),
            sd=np.full(2, 1.0 / np.sqrt(12.0)), freq=freq, phase=phase,
            lam=0.001, tol=1e-13, max_iter=3000)
        # Tolerance 0.01 (the 1-axis bound): the target logit log(2 + x + y) is smooth
        # and low-frequency, so 64 bandwidth-one features with lam = 0.001 leave only a
        # small bias (measured max |g - D/(D+1)| = 1.2e-3 here, 1.2e-3 to 1.6e-3 over
        # seeds 2201, 2202, 7, 8100). 0.01 is about 8x that, so it is not seed-fragile,
        # and it is still 0.07 below the spread of D/(D+1) over the grid (0.67 to 0.80).
        self.assertLessEqual(np.max(np.abs(g - expected)), 0.01)
        self.assertEqual(frac_clipped, 0.0)

    def test_threads_and_max_iter_type_refusals(self):
        for value in (True, 0, 1.0):
            with self.subTest(threads=value), self.assertRaisesRegex(SRFFRefusal, "threads"):
                self.fit(threads=value)
        for value in (True, 0):
            with self.subTest(max_iter=value), self.assertRaisesRegex(SRFFRefusal, "max_iter"):
                self.fit(max_iter=value)

    def test_thread_variables_must_match_exactly(self):
        # 7a: int() would accept these; the module requires the exact string "1".
        for variable in THREAD_VARIABLES:
            for value in (" 1 ", "+1", "1_0"):
                with self.subTest(variable=variable, value=value), patch.dict(os.environ):
                    os.environ[variable] = value
                    with self.assertRaisesRegex(SRFFRefusal, variable):
                        self.fit()


if __name__ == "__main__":
    unittest.main()
