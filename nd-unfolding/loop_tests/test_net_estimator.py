"""Synthetic contract tests for the CPU OmniFold network."""

import importlib.util
import math
from pathlib import Path
import subprocess
import sys
import unittest
from unittest import mock

import numpy as np

if __package__:
    from . import net_estimator
else:
    import net_estimator

try:
    import torch
except ImportError:
    torch = None


NetEstimator = net_estimator.NetEstimator


def _events(rng, rows):
    unit = rng.uniform(-1, 1, size=(rows, 4))
    X = np.column_stack((unit * [1e-5, 1e4, 0.1, 100], np.full(rows, 300.0)))
    return X, unit.T


def _odds(p):
    return p[:, 1] / (1 - p[:, 1])


class OptionalDependencyTests(unittest.TestCase):
    def test_import_without_torch(self):
        spec = importlib.util.spec_from_file_location("network_without_torch",
                                                       net_estimator.__file__)
        module = importlib.util.module_from_spec(spec)
        with mock.patch.dict(sys.modules, {"torch": None}):
            spec.loader.exec_module(module)
            estimator = module.NetEstimator()
            with self.assertRaisesRegex(ImportError, "fit requires CPU PyTorch"):
                estimator.fit(np.zeros((2, 1)), [0, 1])


@unittest.skipIf(torch is None, "CPU PyTorch is unavailable")
class NetEstimatorTests(unittest.TestCase):
    def test_real_loop_with_unmatched_events(self):
        core_path = Path(__file__).resolve().parents[1] / "omnifold_nn_core.py"
        spec = importlib.util.spec_from_file_location("omnifold_nn_core", core_path)
        core = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(core)
        rng = np.random.default_rng(13)
        gen, (a, b, _, _) = _events(rng, 8_000)
        known = 1 + 0.42 * np.sin(1.5 * a) + 0.13 * b
        matches = rng.random(len(gen)) < 0.8 + 0.1 * b
        reco = gen.copy()
        reco[:, 0] += rng.normal(0, 3e-7, len(gen))
        measured = reco[matches].copy()
        reco[~matches] = np.nan
        options = dict(epochs=24, batch_size=256, lr=0.005, seed=7)
        estimators = [mock.Mock(wraps=NetEstimator(regression=regression, **options))
                      for regression in (False, False, True)]
        with mock.patch.object(core, "make_estimators", return_value=estimators):
            pull, push = core.omnifold_loop(
                gen, reco, measured, matches, np.ones(len(gen), dtype=bool),
                np.ones(len(measured), dtype=bool), num_iterations=2, kind="torch",
                measured_weights=known[matches], verbose=False,
            )
        self.assertTrue(matches.any() and (~matches).any())
        for estimator in estimators:
            self.assertEqual(estimator.fit.call_count, 2)
        self.assertEqual(estimators[2].predict.call_count, 2)
        for unfolded in (pull, push):
            self.assertEqual(unfolded.shape, known.shape)
            self.assertTrue(np.isfinite(unfolded).all())
            self.assertTrue((unfolded > 0).all())
            self.assertLess(np.mean((unfolded - known) ** 2), np.mean((1 - known) ** 2))
        # Check the missed events separately so the matched majority cannot
        # hide poor interpolation by the regressor.
        self.assertLess(np.mean((push[~matches] - known[~matches]) ** 2),
                        np.mean((1 - known[~matches]) ** 2))

    def test_known_weight_and_class_totals(self):
        events, (a, b, c, d) = _events(np.random.default_rng(43), 200_000)
        known = np.exp(0.43 * np.sin(1.6 * a) + 0.12 * b * c - 0.10 * d ** 2 + 0.07)
        self.assertTrue(((known >= 0.5) & (known <= 2)).all())
        X = np.concatenate((events, events))
        y = np.repeat([0, 1], len(events))
        unit = np.ones(len(events))
        estimator = NetEstimator(layer_sizes=(24, 24), epochs=16, batch_size=4096,
                                 lr=0.004, final_lr=0.001, seed=11)
        reference = None
        for multiplier in (1.0, 0.01, 100.0):
            with self.subTest(multiplier=multiplier):
                estimator.fit(X, y, np.concatenate((unit, multiplier * known)))
                proba = estimator.predict_proba(events)
                self.assertEqual(proba.dtype, np.float64)
                self.assertEqual(proba.shape, (len(events), 2))
                np.testing.assert_array_equal(proba.sum(axis=1), unit)
                self.assertTrue(((0 < proba) & (proba < 1)).all())
                ratio = _odds(proba) / multiplier
                rms = np.sqrt(np.mean((ratio / known - 1) ** 2))
                self.assertLessEqual(rms, 0.05)
                total_error = abs(ratio.sum() / known.sum() - 1)
                self.assertLess(total_error, 0.01)
                if reference is None:
                    reference = ratio
                else:
                    np.testing.assert_allclose(ratio, reference, rtol=1e-5)

    def test_classifier_closes_weighted_total(self):
        events, (a, b, c, _) = _events(np.random.default_rng(22), 12_000)
        w0 = np.exp(0.7 * a + 0.25 * b)
        w1 = 3.7 * w0 * np.exp(-0.45 * a + 0.2 * b * c)
        estimator = NetEstimator(epochs=20, batch_size=512, final_lr=0.0008, seed=9)
        estimator.fit(np.concatenate((events, events)), np.repeat([0, 1], len(events)),
                      np.concatenate((w0, w1)))
        predicted_total = np.sum(w0 * _odds(estimator.predict_proba(events)))
        self.assertLess(abs(predicted_total / w1.sum() - 1), 0.01)

    def test_classifier_validation_holds_out_both_copies_of_an_event(self):
        n_pairs = 32
        events = np.arange(n_pairs, dtype=float)[:, None]
        y = np.repeat([0, 1], n_pairs)
        X = np.concatenate((events, events))
        estimator = NetEstimator(epochs=1, validation_fraction=0.25, seed=17)
        with mock.patch.object(net_estimator, "_run_epoch", wraps=net_estimator._run_epoch) as epoch:
            estimator.fit(X, y, np.linspace(1, 2, len(y)))
        self.assertEqual(epoch.call_count, 2)
        train, validation = (call.args[5] for call in epoch.call_args_list)
        self.assertEqual(len(validation), 16)
        for rows in (train, validation):
            np.testing.assert_array_equal(np.sort(rows[rows < n_pairs]),
                                          np.sort(rows[rows >= n_pairs] - n_pairs))
        self.assertEqual(len(np.intersect1d(train % n_pairs, validation % n_pairs)), 0)
        self.assertTrue(np.isfinite(estimator.validation_loss_[0]))

    def test_odds_offset_counts_the_validation_rows(self):
        n_pairs = 32
        X = np.tile(np.arange(n_pairs, dtype=float), 2)[:, None]
        y = np.repeat([0, 1], n_pairs)
        # Weights over three orders of magnitude: any held-out quarter changes the ratio of the class totals.
        weights = np.concatenate((np.ones(n_pairs), np.geomspace(0.01, 10, n_pairs)))
        estimator = NetEstimator(epochs=1, validation_fraction=0.25, seed=3).fit(X, y, weights)
        self.assertAlmostEqual(estimator._log_odds_offset,
                               math.log(weights[n_pairs:].sum() / weights[:n_pairs].sum()), places=12)

    def test_seed_changes_the_order_of_the_training_rows(self):
        X = np.arange(64.0)[:, None]
        orders = []
        for seed in (1, 2, 1):
            estimator = NetEstimator(epochs=1, validation_fraction=0, seed=seed)
            with mock.patch.object(net_estimator, "_run_epoch", wraps=net_estimator._run_epoch) as epoch:
                estimator.fit(X, np.arange(64) % 2)
            orders.append(epoch.call_args.args[5].tolist())
        self.assertEqual(sorted(orders[0]), list(range(64)))
        self.assertNotEqual(orders[0], orders[1])
        self.assertEqual(orders[0], orders[2])

    def test_weighted_regression_on_independent_events(self):
        def target(a, b, c, d):
            return 0.6 * np.sin(1.5 * a) + 0.25 * b * c - 0.35 * d - 0.25

        rng = np.random.default_rng(31)
        X, coords = _events(rng, 16_000)
        truth = target(*coords)
        # The two noisy targets at each X have weighted mean truth and
        # unweighted mean truth - 0.5. A 0.08 RMSE allows interpolation
        # error while distinguishing the two objectives by a wide margin.
        noisy = np.concatenate((truth + 0.5, truth - 1.5))
        weights = np.repeat([3.0, 1.0], len(X))
        estimator = NetEstimator(regression=True, epochs=24, batch_size=512, seed=5)
        estimator.fit(np.concatenate((X, X)), noisy, weights)
        held_out, coords = _events(rng, 3_000)
        prediction = estimator.predict(held_out)
        self.assertEqual(prediction.dtype, np.float64)
        self.assertEqual(prediction.shape, (len(held_out),))
        self.assertLess(np.sqrt(np.mean((prediction - target(*coords)) ** 2)), 0.08)
        order = rng.permutation(len(held_out))
        np.testing.assert_allclose(estimator.predict(held_out[order]), prediction[order], atol=1e-6)

    def test_rare_large_target_does_not_set_target_scale(self):
        rng = np.random.default_rng(103)
        X = rng.uniform(-1, 1, (30_000, 5))
        truth = 1 + 0.15 * np.sin(1.5 * X[:, 0]) + 0.10 * X[:, 1] * X[:, 2]
        y = truth.copy()
        y[0] = 10_000
        estimator = NetEstimator(regression=True, layer_sizes=(128,) * 4,
                                 epochs=16, batch_size=1024, seed=0).fit(X, y)
        # The extreme row contributes about 10,000 / 27,000 to the scale.
        self.assertGreater(estimator._target_scale, 1.2)
        self.assertLess(estimator._target_scale, 1.5)
        error = estimator.predict(X[1:]) / truth[1:] - 1
        self.assertLess(np.sqrt(np.mean(error ** 2)), 0.35)

    def test_get_and_set_all_constructor_settings(self):
        settings = dict(regression=True, layer_sizes=(5, 3), activation="tanh", epochs=4,
                        batch_size=7, lr=0.005, final_lr=0.001, validation_fraction=0.25,
                        patience=3, seed=22, num_threads=2)
        self.assertEqual(NetEstimator(**settings).get_params(), settings)
        estimator = NetEstimator()
        self.assertIs(estimator.set_params(**settings), estimator)
        self.assertEqual(estimator.get_params(), settings)
        with self.assertRaisesRegex(ValueError, "unknown estimator setting: typo"):
            estimator.set_params(epochs=9, typo=1)
        self.assertEqual(estimator.get_params(), settings)

    def test_training_settings_and_each_epochs_statistics(self):
        X = np.zeros((24, 3))
        for final_lr, expected in ((None, [0.005] * 3), (0.001, [0.005, 0.003, 0.001])):
            with self.subTest(final_lr=final_lr):
                estimator = NetEstimator(regression=True, layer_sizes=(5, 3), activation="tanh",
                                         epochs=3, batch_size=7, lr=0.005, final_lr=final_lr,
                                         validation_fraction=0.25, patience=4, num_threads=2)
                steps, batches = [], []
                adam = torch.optim.Adam
                mse = torch.nn.functional.mse_loss

                def record_adam(parameters, **kwargs):
                    optimizer = adam(parameters, **kwargs)
                    step = optimizer.step

                    def record_step():
                        steps.append((optimizer.param_groups[0]["lr"], torch.get_num_threads()))
                        return step()

                    optimizer.step = record_step
                    return optimizer

                def record_loss(output, target, **kwargs):
                    batches.append((torch.is_grad_enabled(), len(target)))
                    return mse(output, target, **kwargs)

                previous_threads = torch.get_num_threads()
                with (mock.patch.object(torch.optim, "Adam", side_effect=record_adam),
                      mock.patch.object(torch.nn.functional, "mse_loss", side_effect=record_loss)):
                    estimator.fit(X, np.linspace(-1, 1, len(X)))
                self.assertEqual(torch.get_num_threads(), previous_threads)
                rates, threads = zip(*steps)
                np.testing.assert_allclose(rates, np.repeat(expected, 3))
                self.assertEqual(threads, (2,) * 9)
                self.assertEqual(batches, [(True, 7), (True, 7), (True, 4), (False, 6)] * 3)
                activations = [layer for layer in estimator._model if isinstance(layer, torch.nn.Tanh)]
                self.assertEqual(len(activations), 2)
                self.assertEqual(estimator.n_parameters_, 42)
                self.assertEqual(estimator.n_epochs_, 3)
                self.assertEqual(len(estimator.train_loss_), 3)
                self.assertEqual(len(estimator.validation_loss_), 3)
                self.assertTrue(np.isfinite(estimator.train_loss_ + estimator.validation_loss_).all())
                self.assertEqual(estimator.best_epoch_, np.argmin(estimator.validation_loss_) + 1)
                self.assertTrue(math.isfinite(estimator.seconds_) and estimator.seconds_ > 0)
                self.assertEqual(len(estimator.epoch_seconds_), 3)
                self.assertGreaterEqual(estimator.seconds_, sum(estimator.epoch_seconds_))

    def test_patience_and_best_weights(self):
        X = np.zeros((20, 1))
        estimator = NetEstimator(regression=True, layer_sizes=(), epochs=9, batch_size=20,
                                 validation_fraction=0.25, patience=2)
        adam = torch.optim.Adam
        biases = iter((0.1, 0.4, 0.6))

        def prescribed_adam(parameters, **kwargs):
            weight, bias = parameters
            optimizer = adam((weight, bias), **kwargs)

            def step():
                with torch.no_grad():
                    bias.fill_(next(biases))

            optimizer.step = step
            return optimizer

        with mock.patch.object(torch.optim, "Adam", side_effect=prescribed_adam):
            estimator.fit(X, np.zeros(len(X)))
        self.assertEqual(estimator.n_epochs_, 3)
        self.assertEqual(estimator.best_epoch_, 1)
        np.testing.assert_allclose(estimator.validation_loss_, [0.01, 0.16, 0.36], rtol=1e-6)
        np.testing.assert_allclose(estimator.predict(X), 0.1)

    def test_no_validation(self):
        X = np.arange(12.0)[:, None]
        estimator = NetEstimator(epochs=3, validation_fraction=0).fit(X, np.arange(12) % 2)
        self.assertEqual(len(estimator.validation_loss_), estimator.n_epochs_)
        self.assertTrue(np.isnan(estimator.validation_loss_).all())
        self.assertEqual(estimator.best_epoch_, np.argmin(estimator.train_loss_) + 1)

    def test_repeatability_refit_and_global_random_state(self):
        X, (a, _, _, _) = _events(np.random.default_rng(44), 500)
        y = (a > 0).astype(float)
        numpy_before = np.random.get_state()
        torch_before = torch.get_rng_state().clone()
        estimator = NetEstimator(epochs=4, batch_size=100, seed=19, num_threads=2)
        self.assertIs(estimator.fit(X, y), estimator)
        first = estimator.predict_proba(X)
        losses = (estimator.train_loss_.copy(), estimator.validation_loss_.copy())
        np.testing.assert_array_equal(estimator.predict(X), (first[:, 1] >= 0.5).astype(float))
        estimator.fit(X[:, :2], 1 - y)
        estimator.fit(X, y)
        self.assertEqual(estimator.predict_proba(X).tobytes(), first.tobytes())
        self.assertEqual((estimator.train_loss_, estimator.validation_loss_), losses)
        clone = NetEstimator(**estimator.get_params()).fit(X, y)
        self.assertEqual(clone.predict_proba(X).tobytes(), first.tobytes())
        clone.set_params(seed=20).fit(X, y)
        self.assertNotEqual(clone.predict_proba(X).tobytes(), first.tobytes())
        numpy_after = np.random.get_state()
        self.assertEqual(numpy_before[0], numpy_after[0])
        np.testing.assert_array_equal(numpy_before[1], numpy_after[1])
        self.assertEqual(numpy_before[2:], numpy_after[2:])
        self.assertTrue(torch.equal(torch_before, torch.get_rng_state()))

    def test_invalid_training_data(self):
        X = np.zeros((4, 2))
        y = np.array([0.0, 0, 1, 1])
        estimator = NetEstimator(epochs=1)
        for bad_value in (np.nan, np.inf, -np.inf):
            for field in ("X", "y", "sample_weight"):
                with self.subTest(field=field, value=bad_value):
                    values = {"X": X.copy(), "y": y.copy(), "sample_weight": np.ones(len(X))}
                    values[field].flat[1] = bad_value
                    with self.assertRaisesRegex(ValueError, field + ".*finite"):
                        estimator.fit(**values)
        for target, weights, message in (
            (y, [1, -1, 1, 1], "nonnegative"),
            (y[:-1], None, "y.*rows"),
            (y, np.ones(3), "sample_weight.*rows"),
            (y, [0, 0, 1, 1], "class 0.*weight"),
            (y, [1, 1, 0, 0], "class 1.*weight"),
            (np.ones(4), None, "class 0.*weight"),
            (np.zeros(4), None, "class 1.*weight"),
            ([0, 0, 1, 2], None, "labels must be 0 or 1"),
        ):
            with self.subTest(message=message), self.assertRaisesRegex(ValueError, message):
                estimator.fit(X, target, weights)

    def test_nonfinite_loss_invalidates_fit(self):
        X = np.zeros((8, 1))
        y = np.zeros(len(X))
        estimator = NetEstimator(regression=True, epochs=2, validation_fraction=0.25)
        mse = torch.nn.functional.mse_loss
        for phase in ("training", "validation"):
            with self.subTest(phase=phase):
                estimator.fit(X, y)

                def bad_loss(output, target, **kwargs):
                    loss = mse(output, target, **kwargs)
                    if torch.is_grad_enabled() == (phase == "training"):
                        return loss * math.inf
                    return loss

                with mock.patch.object(torch.nn.functional, "mse_loss", side_effect=bad_loss):
                    with self.assertRaisesRegex(FloatingPointError, f"non-finite {phase} loss"):
                        estimator.fit(X, y)
                with self.assertRaisesRegex(RuntimeError, "fit must succeed"):
                    estimator.predict(X)

    def test_prediction_input_checks_and_empty_output(self):
        X = np.repeat(np.arange(4.0)[:, None], 3, axis=1)
        for regression in (False, True):
            with self.subTest(regression=regression):
                estimator = NetEstimator(regression=regression, epochs=2)
                methods = (estimator.predict, estimator.predict_proba)
                for method in methods:
                    with self.assertRaisesRegex(RuntimeError, "fit must succeed"):
                        method(X)
                estimator.fit(X, [0, 1, 0, 1])
                for method in methods:
                    with self.assertRaisesRegex(ValueError, "3 columns"):
                        method(X[:, :2])
                    for bad_value in (np.nan, np.inf):
                        bad = X.copy()
                        bad[1, 0] = bad_value
                        with self.assertRaisesRegex(ValueError, "X.*finite"):
                            method(bad)
                self.assertEqual(estimator.predict(X[:0]).shape, (0,))
                if not regression:
                    self.assertEqual(estimator.predict_proba(X[:0]).shape, (0, 2))

    def test_sparse_and_large_weights(self):
        X = np.zeros((12, 1))
        y = np.repeat([0, 1], 6)
        sparse = np.zeros(len(y))
        sparse[[0, 6]] = 1
        options = dict(epochs=2, validation_fraction=0.8, seed=1)
        estimator = NetEstimator(**options).fit(X, y, sparse)
        self.assertTrue(np.isfinite(estimator.predict_proba(X)).all())
        estimator = NetEstimator(**options).fit(X, y, np.full(len(y), 1e308))
        reference = _odds(estimator.predict_proba(X))
        estimator.fit(X, y, np.where(y == 0, 1e308, 1e307))
        np.testing.assert_allclose(_odds(estimator.predict_proba(X)), 0.1 * reference)
        regression = NetEstimator(regression=True, **options)
        X[6] = 1.0
        reference = regression.fit(X, np.ones(len(X)), sparse).predict(X)
        contaminated = X.copy()
        contaminated[sparse == 0] = 1e300
        targets = np.where(sparse > 0, 1.0, -1e300)
        prediction = regression.fit(contaminated, targets, sparse).predict(X)
        np.testing.assert_array_equal(prediction, reference)

    def test_benchmark_reports_wall_cpu_and_peak_memory(self):
        result = subprocess.run(
            [sys.executable, "-B", net_estimator.__file__, "--rows", "2048", "--columns", "3",
             "--epochs", "2", "--batch-size", "128", "--num-threads", "2"],
            check=True, capture_output=True, text=True,
        )
        measures = dict(field.split("=") for field in result.stdout.split())
        self.assertEqual(int(measures["epochs"]), 2)
        for measure in ("seconds_per_epoch", "fit_seconds", "fit_cpu_seconds", "peak_memory_mib"):
            self.assertGreater(float(measures[measure]), 0.0)


if __name__ == "__main__":
    unittest.main()
