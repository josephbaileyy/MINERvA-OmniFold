"""Run with python3 -B /path/to/test_smooth_fits.py."""

from contextlib import redirect_stderr, redirect_stdout
from ctypes import CDLL
from io import StringIO
import os
import unittest
from unittest.mock import patch

# Set the reference calculation's NumPy BLAS as well as the SciPy BLAS limit
# passed to the fits.
os.environ["OPENBLAS_NUM_THREADS"] = "2"
os.environ["OMP_NUM_THREADS"] = "2"
import numpy as np
from numpy.testing import assert_allclose, assert_array_equal
from scipy.interpolate import BSpline
from scipy.linalg import _fblas
from scipy.special import expit

import smooth_fits as sf


RECO_KNOTS = np.tile([0.0, 0.18, 0.37, 0.58, 0.82, 1.0], (5, 1))
TRUTH_KNOTS = np.tile([0.0, 0.22, 0.41, 0.62, 0.86, 1.0], (5, 1))
SPLINE_COLUMNS = (2, 4)


def events(size, offset=0):
    row = np.arange(offset, offset + size)
    return np.column_stack([
        (row * step % modulus) / (modulus - 1)
        for step, modulus in [(29, 101), (73, 103), (31, 107), (13, 109), (23, 113)]
    ])


def reference_design(rows, points):
    singles = []
    for i, knots in enumerate(points):
        vector = [knots[0]] * 4 + list(knots[1:5]) + [knots[-1]] * 4
        values = np.clip(rows[:, i], knots[0], knots[-1])
        values[np.isnan(values)] = knots[0]
        singles.append(BSpline(vector, np.eye(8), 3)(values))
    pairs = [
        np.einsum("ni,nj->nij", a, b).reshape(len(rows), 64)
        for i, a in enumerate(singles) for b in singles[i+1:]
    ]
    return np.column_stack([*pairs, *singles, np.ones(len(rows))])


def log_factor(design):
    return 0.13 + 0.25 * design[:, 16] - 0.34 * design[:, 661] + 0.09 * design[:, 672]


def check_gradient(record, design, *, target, base=None):
    linear = design @ record.coefficients
    if base is None:
        residual = np.exp(linear) - target
        divisor = len(target)
    else:
        residual = base * expit(linear) - target * expit(-linear)
        divisor = base.sum() + target.sum()
    gradient = design.T @ residual / divisor
    gradient[:-1] += 1e-6 * record.coefficients[:-1]
    assert_allclose(record.last_gradient, gradient, atol=8e-16, rtol=1e-7)
    assert np.max(np.abs(gradient)) < 1e-12


def knot_sample(width=0.2):
    centers = 1.23456 + width * np.arange(23)
    values = np.repeat(centers, 100) + np.tile(np.linspace(-1e-8, 1e-8, 100), 23)
    return values[:, None] + np.arange(5), centers[:, None] + np.arange(5)


class SmoothFitsTests(unittest.TestCase):
    def test_splines_end_values_products_and_rank(self):
        rows = events(850)
        rows[0] = [-2, 0.0, np.nan, 2, np.nan]
        rows[1] = [0.0, -2, -2, 1.0, 0.0]
        rows[2] = RECO_KNOTS[:, 2]
        basis = sf.SplineBasis(RECO_KNOTS, q3_w_columns=SPLINE_COLUMNS)
        actual = basis.design_matrix(rows)
        self.assertEqual(actual.dtype, np.float64)
        self.assertEqual(actual.shape, (850, 681))
        assert_allclose(actual, reference_design(rows, RECO_KNOTS), atol=2e-15, rtol=2e-15)
        assert_array_equal(actual[0], actual[1])
        assert_allclose(actual[:, 640:680].reshape(-1, 5, 8).sum(axis=2), 1, atol=1e-15)
        self.assertEqual(np.linalg.matrix_rank(actual, tol=1e-10), 526)
        rows[0, 0] = np.nan
        with self.assertRaisesRegex(NotImplementedError, "identified q3 or W"):
            basis.design_matrix(rows)

    def test_32_bit_events_like_the_event_file(self):
        # 0.1 and 0.9 have no exact 32-bit form: clipped in 32 bits, an end point would lie outside the knots.
        knots = 0.1 + 0.8 * RECO_KNOTS
        rows = events(850).astype(np.float32)
        rows[0] = [-2, 2, np.nan, 0.1, 0.9]
        basis = sf.SplineBasis(knots, q3_w_columns=SPLINE_COLUMNS)
        actual = basis.design_matrix(rows)
        self.assertEqual(actual.dtype, np.float64)
        assert_array_equal(actual, basis.design_matrix(rows.astype(np.float64)))
        assert_allclose(actual, reference_design(rows.astype(np.float64), knots), atol=2e-15, rtol=2e-15)

    def test_knot_sets_masks_weights_rounding_and_atom(self):
        rows, centers = knot_sample()
        # The recon-only rows exclude the truth population and vice versa.
        truth = np.vstack((rows * 0 - 99, rows + 10, np.full((1, 5), 900)))
        reco = np.vstack((rows, rows * 0 - 99, np.full((1, 5), 900)))
        n = len(rows)
        detected = np.arange(2 * n + 1) < n
        detected[-1] = True
        selected = np.arange(2 * n + 1) >= n
        reco_group_weights = 1 + 0.041 * np.arange(23)
        reco_group_weights[[0, -1]] = [0.13, 0.10]
        truth_group_weights = 1 + 0.036 * np.arange(22, -1, -1)
        rw = np.r_[np.repeat(reco_group_weights, 100), np.full(n, 100.0), 666.]
        tw = np.r_[np.full(n, 100.0), np.repeat(truth_group_weights, 100), 444.]
        knots = sf.compute_knots(truth, reco, detected, selected, rw, tw)

        for actual, weight, offset in [(knots.reco, reco_group_weights, 0),
                                       (knots.truth, truth_group_weights, 10)]:
            fractions = np.cumsum(weight) / weight.sum()
            groups = np.searchsorted(fractions, [0.001, .2, .4, .6, .8, .999])
            wanted = [[float(f"{v + offset:.4g}") for v in col] for col in centers[groups].T]
            assert_array_equal(actual, wanted)
        self.assertFalse(np.array_equal(knots.reco, knots.truth - 10))

    @staticmethod
    def points(column, weight, name="reco", **kwargs):
        """The six points of one quantity; the other four are harmless."""
        rows = np.tile(np.arange(len(column)) + 1.0, (5, 1)).T
        rows[:, 2] = column
        keep = np.ones(len(rows), dtype=bool)
        good = np.full(len(rows), 1.0)
        first, second = (weight, good) if name == "reco" else (good, weight)
        knots = sf.compute_knots(rows, rows, keep, keep, first, second, **kwargs)
        return getattr(knots, name)[2]

    def test_answer_1_smallest_value_that_reaches_the_share(self):
        # 128 equal weights: the shares are reached at 0.128, 25.6, 51.2, 76.8, 102.4 and 127.872.
        values = np.arange(1.0, 129.0)
        for name in ("reco", "truth"):
            assert_array_equal(self.points(values, np.ones(128), name), [1, 26, 52, 77, 103, 128])
            assert_array_equal(self.points(values[::-1], np.ones(128), name), [1, 26, 52, 77, 103, 128])
        assert_array_equal(self.points(np.arange(1.0, 101.0), np.ones(100))[[1, 4]], [20, 80])
        weight = np.where(values <= 64, 3.0, 1.0)               # total 256: shares at 51.2, 102.4, 153.6, 204.8
        assert_array_equal(self.points(values, weight), [1, 18, 35, 52, 77, 128])

    def test_answer_2_undefined_values_are_left_out(self):
        values = np.arange(1.0, 129.0)
        with_gaps = np.r_[np.full(60, np.nan), values]
        weight = np.r_[np.full(60, 9.0), np.ones(128)]
        assert_array_equal(self.points(with_gaps, weight, q3_w_columns=(2, 4)), [1, 26, 52, 77, 103, 128])
        with self.assertRaisesRegex(NotImplementedError, "identified q3 or W"):
            self.points(with_gaps, weight, q3_w_columns=(3, 4))
        # In a fit such an event has the functions' values at the lower end.
        basis = sf.SplineBasis(TRUTH_KNOTS, q3_w_columns=(2, 4))
        rows = np.full((2, 5), 0.5)
        rows[:, 2] = np.nan, TRUTH_KNOTS[2, 0]
        assert_array_equal(*basis.design_matrix(rows))

    def test_answer_3_every_heavy_value_is_left_out_once(self):
        values = np.arange(1.0, 129.0)
        plain = [1, 26, 52, 77, 103, 128]
        two_heavy = np.r_[values, 500.0, -500.0]
        assert_array_equal(self.points(two_heavy, np.r_[np.ones(128), 20, 40]), plain)
        # Exactly 5% isn't more than 5%.
        assert_array_equal(self.points(np.r_[np.arange(1.0, 96.0), 500.0], np.r_[np.ones(95), 5])[-1], 500)
        assert_array_equal(self.points(np.r_[np.arange(1.0, 96.0), 500.0], np.r_[np.ones(95), 5.01])[-1], 95)
        # Many events at one value count together.
        assert_array_equal(self.points(np.r_[values, np.full(20, 500.0)], np.ones(148)), plain)
        # Not repeated: 500 holds 4.2% before, and 6.1% after the heavy value has gone.
        assert_array_equal(self.points(np.r_[values, 500.0, 700.0], np.r_[np.ones(128), 8.3, 60])[-1], 500)
        # Before rounding: twenty values that round to 7.123 don't count as one.
        close = 7.123 + 1e-7 * np.arange(20)
        assert_array_equal(self.points(np.r_[values, close], np.ones(148))[-1], 128)
        self.assertLess(self.points(np.r_[values, close], np.ones(148))[1], 26)
        # The 5% refers to the weight of the events with a defined value: 7 of 135, not of 335.
        heavy = np.r_[values, 500.0, np.full(200, np.nan)]
        weight = np.r_[np.ones(128), 7, np.ones(200)]
        assert_array_equal(self.points(heavy, weight, q3_w_columns=(2, 4)), plain)

    def test_answer_3_equal_is_checked_after_rounding(self):
        with self.assertRaisesRegex(sf.RunStoppedError, "equal points after rounding"):
            self.points(1 + 1e-6 * np.arange(128), np.ones(128))    # different values, no heavy one
        with self.assertRaisesRegex(sf.RunStoppedError, "equal points after rounding"):
            self.points(np.r_[np.arange(5.0), 500.0], np.r_[np.full(5, 0.01), 1])
        with self.assertRaisesRegex(sf.RunStoppedError, "no value is left"):
            self.points(np.arange(5.0), np.ones(5))
        with self.assertRaisesRegex(sf.RunStoppedError, "equal points"):
            sf.SplineBasis(np.zeros((5, 6)))

    def test_first_fit_weighted_logistic_and_factor_record(self):
        rows = events(420)
        design = reference_design(rows, RECO_KNOTS)
        expected = log_factor(design)
        sim_weight = 0.5 + rows[:, 0]
        bg_weight = 0.2 + rows[:, 2]
        data_weight = (sim_weight + bg_weight) * np.exp(expected)
        factors, record = sf.fit_first(
            sf.SplineBasis(RECO_KNOTS), rows, sim_weight, rows, data_weight, rows, bg_weight,
            threads=2,
        )
        check_gradient(record, design, base=sim_weight + bg_weight, target=data_weight)
        self.assertLess(np.sqrt(np.mean((np.log(factors) - expected) ** 2)), 0.01)
        assert_allclose(factors, np.exp(design @ record.coefficients), atol=1e-14, rtol=1e-14)
        self.assertEqual(record.min_factor, factors.min())
        self.assertEqual(record.max_factor, factors.max())
        self.assertGreater(record.steps, 0)
        self.assertEqual(record.halvings, 0)
        self.assertGreater(record.seconds, 0)

    def test_missed_fit_unweighted_poisson_and_uncapped_factor(self):
        rows = events(570)
        design = reference_design(rows, TRUTH_KNOTS)
        expected = log_factor(design[:420])
        factors, record = sf.fit_missed(
            sf.SplineBasis(TRUTH_KNOTS), rows[:420], np.exp(expected), rows[420:], threads=2,
        )
        check_gradient(record, design[:420], target=np.exp(expected))
        self.assertLess(np.sqrt(np.mean((design[:420] @ record.coefficients - expected) ** 2)), 0.01)
        assert_allclose(factors, np.exp(design[420:] @ record.coefficients), atol=1e-14, rtol=1e-14)
        self.assertEqual(record.min_factor, factors.min())
        self.assertEqual(record.max_factor, factors.max())

        start = np.zeros(681)
        start[-1] = 18.0
        factors, record = sf.fit_missed(
            sf.SplineBasis(TRUTH_KNOTS), rows[:10], np.full(10, np.exp(18.0)),
            rows[420:430], start=start, threads=2,
        )
        assert_array_equal(factors, np.full(10, np.exp(18.0)))
        self.assertEqual(record.steps, 0)

    def test_last_fit_weighted_logistic_and_one_design_per_block(self):
        rows = events(430)
        design = reference_design(rows, TRUTH_KNOTS)
        expected = log_factor(design)
        original = 0.5 + rows[:, 0]
        new = original * np.exp(expected)
        basis = sf.SplineBasis(TRUTH_KNOTS)
        factors, record = sf.fit_last(basis, rows, original, new, threads=2)
        check_gradient(record, design, base=original, target=new)
        self.assertLess(np.sqrt(np.mean((np.log(factors) - expected) ** 2)), 0.01)
        assert_allclose(factors, np.exp(design @ record.coefficients), atol=1e-14, rtol=1e-14)

        with patch.object(sf, "_BLOCK_ROWS", 13), patch.object(
            basis, "design_matrix", wraps=basis.design_matrix
        ) as evaluate:
            factors, record = sf.fit_last(basis, rows[:32], original[:32], original[:32], threads=2)
        self.assertEqual(record.steps, 0)
        assert_array_equal(factors, np.ones(32))
        self.assertEqual([len(call.args[0]) for call in evaluate.call_args_list], [13, 13, 6] * 2)

    def test_full_newton_step_and_loss_normalization(self):
        rows = events(117)
        x = reference_design(rows, TRUTH_KNOTS)
        original = 0.4 + rows[:, 1]
        new = original * np.exp(log_factor(x))
        start = 0.001 * np.sin(np.arange(681))
        linear = x @ start
        p, q = expit(linear), expit(-linear)
        total = original.sum() + new.sum()
        penalty = np.r_[np.full(680, 1e-6), 0]
        gradient = x.T @ (original * p - new * q) / total + penalty * start
        hessian = x.T @ (((original + new) * p * q)[:, None] * x) / total + np.diag(penalty)
        expected = start - np.linalg.solve(hessian, gradient)
        objective = sf._objective
        basis = sf.SplineBasis(TRUTH_KNOTS)
        expected_loss = (original @ np.logaddexp(0, linear) + new @ np.logaddexp(0, -linear)) / total
        expected_loss += 0.5 * (penalty * start) @ start
        loss, _, _ = objective(((rows, original, new),), basis, start, total, False)
        self.assertAlmostEqual(loss, expected_loss, places=14)
        poisson_loss, _, _ = objective(((rows, None, new),), basis, start, len(rows), False)
        expected_poisson = np.mean(np.exp(linear) - new * linear) + 0.5 * (penalty * start) @ start
        self.assertAlmostEqual(poisson_loss, expected_poisson, places=14)

        def check_step(blocks, basis, numbers, normalizer, derivatives):
            loss, gradient, hessian = objective(blocks, basis, numbers, normalizer, derivatives)
            if derivatives and not np.array_equal(numbers, start):
                assert_allclose(numbers, expected, rtol=2e-7, atol=2e-9)
                gradient[:] = 0
            return loss, gradient, hessian

        with patch.object(sf, "_objective", side_effect=check_step):
            _, record = sf.fit_last(basis, rows, original, new, start=start, threads=2)
        self.assertEqual(record.steps, 1)
        self.assertEqual(record.halvings, 0)
        assert_allclose(record.coefficients, expected, rtol=2e-7, atol=2e-9)

    def test_halving_margin_and_30_halving_stop(self):
        self.assertTrue(sf._acceptable(2.0, 2.0 + 1.5e-12))
        self.assertFalse(sf._acceptable(2.0, 2.0 + 2.5e-12))
        self.assertFalse(sf._acceptable(2.0, np.nan))
        self.assertFalse(sf._acceptable(2.0, np.inf))
        self.assertTrue(sf._acceptable(-2.0, -2.0 - 0.5e-12))
        self.assertFalse(sf._acceptable(-2.0, -2.0 + 2.5e-12))
        self.assertTrue(sf._acceptable(-2.0, -2.0 + 1.5e-12))       # answer 5: the size of the loss counts
        self.assertTrue(sf._acceptable(0.0, 0.0))
        self.assertFalse(sf._acceptable(0.0, 1e-300))

        def run(reject_count):
            trials = []

            def objective(blocks, basis, numbers, normalizer, derivatives):
                if derivatives:
                    gradient = np.zeros(681)
                    gradient[0] = 0.0 if trials else 1.0
                    return 1.0, gradient, np.eye(681)
                trials.append(numbers[0])
                return (np.inf if len(trials) <= reject_count else 1.0), None, None

            with patch.object(sf, "_objective", side_effect=objective):
                if reject_count > 30:
                    with self.assertRaisesRegex(sf.RunStoppedError, "30 halvings"):
                        sf.fit_last(sf.SplineBasis(TRUTH_KNOTS), events(1), [1], [1], threads=2)
                else:
                    _, record = sf.fit_last(
                        sf.SplineBasis(TRUTH_KNOTS), events(1), [1], [1], threads=2,
                    )
                    self.assertEqual((record.steps, record.halvings), (1, reject_count))
            assert_array_equal(trials, -np.exp2(-np.arange(reject_count + (reject_count == 30))))

        run(30)
        run(31)

    def test_strict_gradient_and_50_step_stop(self):
        def run(make_converge):
            counts = []

            def objective(blocks, basis, numbers, normalizer, derivatives):
                if derivatives:
                    if not counts:
                        assert_array_equal(numbers, np.zeros(681))
                    assert_allclose(numbers[0], -len(counts) * 1e-12, rtol=2e-15, atol=0)
                    counts.append(1)
                    gradient = np.zeros(681)
                    gradient[0] = -np.nextafter(1e-12, 0) if len(counts) == 51 and make_converge else 1e-12
                    return 1.0, gradient, np.eye(681)
                return 1.0, None, None

            with patch.object(sf, "_objective", side_effect=objective):
                if make_converge:
                    _, record = sf.fit_last(
                        sf.SplineBasis(TRUTH_KNOTS), events(1), [1], [1], threads=2,
                    )
                    self.assertEqual(record.steps, 50)
                else:
                    with self.assertRaisesRegex(sf.RunStoppedError, "50 Newton steps"):
                        sf.fit_last(sf.SplineBasis(TRUTH_KNOTS), events(1), [1], [1], threads=2)
            self.assertEqual(len(counts), 51)

        run(True)
        run(False)

    def test_negative_weights_stop_in_each_role(self):
        basis = sf.SplineBasis(TRUTH_KNOTS)
        rows = events(2)
        for weights in (
            ([-1, 1], [1, 1], [1, 1]), ([1, 1], [-1, 1], [1, 1]),
            ([1, 1], [1, 1], [-1, 1]),
        ):
            with self.assertRaisesRegex(sf.RunStoppedError, "negative weight"):
                sf.fit_first(basis, rows, weights[0], rows, weights[1], rows, weights[2])
        for base, new in (([-1, 1], [1, 1]), ([1, 1], [-1, 1])):
            with self.assertRaisesRegex(sf.RunStoppedError, "negative weight"):
                sf.fit_last(basis, rows, base, new)
        with self.assertRaisesRegex(sf.RunStoppedError, "negative weight"):
            sf.fit_missed(basis, rows, [1, -1], rows)
        keep = np.ones(2, dtype=bool)
        with self.assertRaisesRegex(sf.RunStoppedError, "negative weight"):
            sf.compute_knots(rows, rows, keep, keep, [1, -1], [1, 1])

    def test_a_fit_without_a_finite_solution_stops(self):
        # One side of a fit without weight, or only zero targets: the loss falls for ever, and its gradient gets small on the way.
        basis = sf.SplineBasis(TRUTH_KNOTS)
        rows = events(40)
        one, none, no_rows = np.ones(40), np.zeros(40), np.empty((0, 5))
        cases = {
            "first fit: the measured": lambda: sf.fit_first(basis, rows, one, rows, none, rows, one, threads=2),
            "first fit: the simulated": lambda: sf.fit_first(basis, rows, none, rows, one, no_rows, [], threads=2),
            "last fit: the new": lambda: sf.fit_last(basis, rows, one, none, threads=2),
            "last fit: the original": lambda: sf.fit_last(basis, rows, none, one, threads=2),
            "missed-event fit: the targets": lambda: sf.fit_missed(basis, rows, none, rows, threads=2),
        }
        for message, fit in cases.items():
            with self.subTest(message), self.assertRaisesRegex(sf.RunStoppedError, message):
                fit()
        # Background alone is enough for the simulated side.
        factors, _ = sf.fit_first(basis, rows, none, rows, one, rows, one, threads=2)
        assert_allclose(factors, 1, atol=1e-10)

    def test_a_zero_or_infinite_factor_stops(self):
        # A finite solution exists (a factor of 1e14 or 1e-14), but these starts already have a gradient below the tolerance.
        basis = sf.SplineBasis(TRUTH_KNOTS)
        for original, new, constant in ((1e-14, 1.0, 800.0), (1.0, 1e-14, -800.0)):
            start = np.zeros(sf.N_COEFFICIENTS)
            start[-1] = constant
            with self.subTest(constant), self.assertRaisesRegex(sf.RunStoppedError, "zero or infinite factor"):
                sf.fit_last(basis, events(1), [original], [new], start=start, threads=2)

    def test_threads_restored_on_success_and_error(self):
        library = CDLL(_fblas.__file__)
        get = getattr(library, "scipy_openblas_get_num_threads",
                      getattr(library, "openblas_get_num_threads", None))
        self.assertIsNotNone(get)
        before = get()
        basis = sf.SplineBasis(TRUTH_KNOTS)
        actual = basis.design_matrix

        def check_threads(rows):
            self.assertEqual(get(), 1)
            return actual(rows)

        with patch.object(basis, "design_matrix", side_effect=check_threads):
            sf.fit_last(basis, events(2), [1, 1], [1, 1], threads=1)
        self.assertEqual(get(), before)
        with patch.object(basis, "design_matrix", side_effect=RuntimeError("test error")):
            with self.assertRaisesRegex(RuntimeError, "test error"):
                sf.fit_last(basis, events(2), [1, 1], [1, 1], threads=1)
        self.assertEqual(get(), before)

    def test_whole_loop_background_missing_rows_and_overrides(self):
        size = 287
        truth = events(size, 6)
        reco = events(size, 301)
        detected = np.arange(size) % 4 != 0
        selected = np.arange(size) % 11 != 0
        use_reco = detected & selected
        reco_weight = (0.6 + reco[:, 0]) * np.where(selected, 1, 100)
        truth_weight = 0.7 + truth[:, 1]
        reco[7, 2] = np.nan
        truth[4, 4] = np.nan
        background = events(90, 530)
        bg_weight = 0.1 + 0.2 * background[:, 3]
        measured = np.vstack((reco[use_reco], background, reco[~selected]))
        meas_selection = np.arange(len(measured)) < use_reco.sum() + len(background)
        data_design = reference_design(measured[meas_selection], RECO_KNOTS)
        data_weight = np.r_[np.r_[reco_weight[use_reco], bg_weight] * np.exp(log_factor(data_design)),
                            np.full(np.sum(~meas_selection), 200.0)]

        fit_calls = [sf.fit_first, sf.fit_missed, sf.fit_last]
        knobs = dict(knots=sf.Knots(RECO_KNOTS, TRUTH_KNOTS), background=background,
                     background_weights=bg_weight, MCgen_weights=truth_weight,
                     MCreco_weights=reco_weight, measured_weights=data_weight,
                     q3_w_columns=SPLINE_COLUMNS, threads=2)
        inputs = (truth, reco, measured, detected, selected, meas_selection)
        records = []
        output, errors = StringIO(), StringIO()
        with patch.object(sf, "fit_first", wraps=fit_calls[0]) as first, patch.object(
            sf, "fit_missed", wraps=fit_calls[1]
        ) as missed, patch.object(sf, "fit_last", wraps=fit_calls[2]) as last, patch.object(
            sf, "compute_knots", side_effect=AssertionError("loop computed knots")
        ), patch("builtins.open", side_effect=AssertionError("file I/O")), patch(
            "os.open", side_effect=AssertionError("file I/O")
        ), patch("io.open", side_effect=AssertionError("file I/O")), patch(
            "numpy.random.default_rng", side_effect=AssertionError("random number")
        ), redirect_stdout(output), redirect_stderr(errors):
            result = sf.omnifold_loop(*inputs, records=records, **knobs)
        self.assertEqual(output.getvalue() + errors.getvalue(), "")
        self.assertEqual(len(result), 2)
        self.assertEqual(len(records), 5)
        for role, spy in enumerate((first, missed, last)):
            self.assertEqual(spy.call_count, 5)
            self.assertIsNone(spy.call_args_list[0].kwargs["start"])
            for iteration in range(1, 5):
                assert_array_equal(spy.call_args_list[iteration].kwargs["start"],
                                   records[iteration - 1][role].coefficients)
        assert_array_equal(first.call_args_list[0].args[1], reco[use_reco])
        assert_array_equal(last.call_args_list[0].args[1], truth[selected])

        truth_design = reference_design(truth[selected], TRUTH_KNOTS)
        truth_detected = detected[selected]
        reco_design = reference_design(reco[use_reco], RECO_KNOTS)
        bg_design = reference_design(background, RECO_KNOTS)
        all_reco = np.vstack((reco_design, bg_design, data_design))
        positive = np.r_[np.zeros(use_reco.sum() + len(background)), data_weight[meas_selection]]
        push = np.ones(selected.sum())

        for first_record, missed_record, last_record in records:
            negative = np.r_[push[truth_detected] * reco_weight[use_reco], bg_weight,
                             np.zeros(meas_selection.sum())]
            check_gradient(first_record, all_reco, base=negative, target=positive)
            update = np.empty_like(push)
            update[truth_detected] = np.exp(reco_design @ first_record.coefficients)
            check_gradient(missed_record, truth_design[truth_detected], target=update[truth_detected])
            update[~truth_detected] = np.exp(truth_design[~truth_detected] @ missed_record.coefficients)
            pull = push * update
            check_gradient(last_record, truth_design, base=truth_weight[selected],
                           target=pull * truth_weight[selected])
            push = np.exp(truth_design @ last_record.coefficients)
            self.assertAlmostEqual(missed_record.min_factor, update[~truth_detected].min(), places=12)
            self.assertAlmostEqual(missed_record.max_factor, update[~truth_detected].max(), places=12)

        assert_allclose(result[0], pull, rtol=1e-12, atol=1e-12)
        assert_allclose(result[1], push, rtol=1e-12, atol=1e-12)
        overrides = {(i, name): 0.003 * np.cos(np.arange(681) + i + j)
                     for i in range(5) for j, name in enumerate(("first", "missed", "last"))}
        with patch.object(sf, "fit_first", wraps=fit_calls[0]) as first, patch.object(
            sf, "fit_missed", wraps=fit_calls[1]
        ) as missed, patch.object(sf, "fit_last", wraps=fit_calls[2]) as last:
            changed = sf.omnifold_loop(
                *inputs, **knobs, starts=overrides, simulation_order=np.arange(size)[::-1],
                measured_order=np.arange(len(measured))[::-1],
                background_order=np.arange(len(background))[::-1],
            )
        for iteration in range(5):
            for name, spy in zip(("first", "missed", "last"), (first, missed, last)):
                assert_array_equal(spy.call_args_list[iteration].kwargs["start"], overrides[iteration, name])
        assert_array_equal(first.call_args_list[0].args[1], reco[use_reco][::-1])
        assert_array_equal(first.call_args_list[0].args[3], measured[meas_selection][::-1])
        assert_array_equal(first.call_args_list[0].args[5], background[::-1])
        assert_allclose(changed, result, rtol=1e-6, atol=1e-10)

    def test_answer_4_without_missed_rows_the_fit_runs(self):
        rows = events(120)
        keep = np.ones(120, dtype=bool)
        weight = 1 + 0.2 * rows[:, 0]
        records = []
        with patch.object(sf, "fit_missed", wraps=sf.fit_missed) as missed:
            pull, push = sf.omnifold_loop(rows, rows, rows, keep, keep, keep, measured_weights=weight,
                                          knots=sf.Knots(RECO_KNOTS, TRUTH_KNOTS), records=records,
                                          background=rows[:0], background_weights=[], threads=2)
        self.assertEqual(missed.call_count, 5)
        design = reference_design(rows, TRUTH_KNOTS)
        reco = reference_design(rows, RECO_KNOTS)
        previous = np.ones(120)
        for first, second, last in records:
            factor = np.exp(reco @ first.coefficients)
            check_gradient(second, design, target=factor)
            self.assertTrue(np.isnan([second.min_factor, second.max_factor]).all())
            wanted = previous * factor
            previous = np.exp(design @ last.coefficients)
        self.assertGreater(records[0][1].steps, 0)
        assert_allclose(pull, wanted, rtol=1e-12)                 # its result isn't used
        assert_allclose(push, previous, rtol=1e-12)
        with patch.object(sf, "_MAX_STEPS", 0), self.assertRaisesRegex(sf.RunStoppedError, "missed-event fit"):
            sf.fit_missed(sf.SplineBasis(TRUTH_KNOTS), rows, weight, rows[:0], threads=2)


if __name__ == "__main__":
    unittest.main()
