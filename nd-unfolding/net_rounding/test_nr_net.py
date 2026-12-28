"""The networks: on a processor the loop tests' class bit for bit; off it, the same numbers through the moved arrays."""
import unittest
from unittest import mock

import numpy as np

import nr_fake  # noqa: F401
import nr_net as N

try:
    import torch
except ImportError:
    torch = None


def sample(n=3000, seed=3):
    g = np.random.default_rng(seed)
    X = g.normal(size=(n, 5)).astype(np.float32)
    y = np.concatenate([np.zeros(n // 2), np.ones(n - n // 2)])
    return X, y, g.uniform(0.2, 2.0, n)


class NoTorch(unittest.TestCase):
    def test_defined(self):
        X = np.array([[1.0, -9999.0], [2.0, 3.0], [-9999.0, 5.0]])
        self.assertEqual(N.defined(X).tolist(), [[1, 3], [2, 3], [1, 5]])
        self.assertEqual(X[0, 1], -9999.0)
        with self.assertRaises(ValueError):
            N.defined(np.full((2, 1), -9999.0))
        # the shift moves the undefined value too; it still has to be found, and what isn't found has to refuse
        for d in (-4.8e-4, 4.8e-4):
            self.assertEqual(N.defined(X + np.where(X == -9999.0, d, 0)).tolist(), [[1, 3], [2, 3], [1, 5]])
        with self.assertRaisesRegex(ValueError, "still"):
            N.defined(np.array([[1.0], [-9998.0]]))

    def test_reached(self):
        X, _, _ = sample()
        s = N.NE._feature_scaling(X, np.arange(len(X)))
        self.assertEqual(N.reached(X, s), 0)
        self.assertEqual(N.reached(X.astype(np.float64), s), 0)
        g = np.random.default_rng(1)
        moved = X.astype(np.float64) + g.uniform(-0.5, 0.5, X.shape) * np.spacing(np.abs(X))
        self.assertGreater(N.reached(moved, s), 0.2 * X.size)
        one = X.astype(np.float64)
        one[N.NE._FEATURE_CHUNK % len(X), 2] *= 1 + 3e-8
        self.assertLessEqual(N.reached(one, s), 1)

    def test_repeatable_mode_needs_its_setting(self):
        with mock.patch.dict("os.environ", {"CUBLAS_WORKSPACE_CONFIG": ""}), self.assertRaisesRegex(RuntimeError, "CUBLAS"):
            N.repeatable("cuda:0")


@unittest.skipIf(torch is None, "no PyTorch")
class Networks(unittest.TestCase):
    def pair(self, name, regression, device):
        X, y, w = sample()
        if regression:
            y = 1.0 + 0.3 * X[:, 0]
        n, c = N.lp_design.NETS[name], N.lp_design.NET_COMMON
        with mock.patch.dict(n, epochs=3), mock.patch.dict(c, batch_size=700):
            ours = N.make(name, 2, regression, device, 1)
            theirs = N.NE.NetEstimator(regression=regression, layer_sizes=n["layers"], activation="gelu", epochs=3, batch_size=700,
                                       lr=n["learning_rate"], final_lr=n["final_learning_rate"], validation_fraction=0.2,
                                       patience=n["patience"], seed=2, num_threads=1)
        return ours.fit(X, y, w), theirs.fit(X, y, w), X

    def test_same_numbers_as_the_loop_tests_class(self):
        for name in N.lp_design.NETS:
            for regression in (False, True):
                for device in ("cpu", "cpu:0"):  # the second takes the way of a GPU
                    with self.subTest(name=name, regression=regression, device=device):
                        a, b, X = self.pair(name, regression, device)
                        self.assertEqual(a.get_params(), b.get_params())
                        self.assertEqual((a.train_loss_, a.validation_loss_, a.best_epoch_), (b.train_loss_, b.validation_loss_, b.best_epoch_))
                        self.assertEqual(N.model_sha256(a._model), N.model_sha256(b._model))
                        self.assertTrue(np.array_equal(a.predict(X), b.predict(X)))
                        if not regression:
                            self.assertTrue(np.array_equal(a.predict_proba(X), b.predict_proba(X)))

    def test_everything_is_put_back(self):
        before = N.NE._make_model, N.NE._run_epoch
        X, y, w = sample(200)
        with mock.patch.dict(N.lp_design.NETS["net1"], epochs=1):
            net = N.make("net1", 1, False, "cpu:0", 1)
        net.fit(X, y, w)
        model = net._model
        net.predict_proba(X)
        self.assertIs(net._model, model)
        with self.assertRaises(ValueError):
            net.fit(X, y, -w)
        self.assertEqual((N.NE._make_model, N.NE._run_epoch), before)

    def test_a_loss_that_is_not_finite_stops(self):
        X, y, w = sample(200)
        with mock.patch.dict(N.lp_design.NETS["net1"], epochs=2, learning_rate=1e30):
            net = N.make("net1", 1, True, "cpu", 1)
        with self.assertRaisesRegex(FloatingPointError, "loss"):  # at once, not only when the fit is over
            net.fit(X, 1.0 + X[:, 0], w)

    def test_repeatable_mode_is_on(self):
        torch.use_deterministic_algorithms(False)
        N.repeatable("cpu")
        self.assertTrue(torch.are_deterministic_algorithms_enabled())

    def test_the_models_checksum_sees_its_numbers(self):
        a, b = torch.nn.Linear(3, 2), torch.nn.Linear(3, 2)
        self.assertNotEqual(N.model_sha256(a), N.model_sha256(b))
        b.load_state_dict(a.state_dict())
        self.assertEqual(N.model_sha256(a), N.model_sha256(b))

    def test_role(self):
        X, y, w = sample(400)
        X[0, 3] = -9999.0
        log = []
        with mock.patch.dict(N.lp_design.NETS["net1"], epochs=1):
            s1, s2, reg = N.factory("net1", 7, "cpu", 1, log)("lgbm", 5, seed=42)
            s1.fit(X, y, sample_weight=w)
            reg.fit(X, np.where(X[:, 0] > 0, 1.0, -1.0))
        self.assertEqual([s1.role, s2.role, reg.role], ["step1", "step2", "reg"])
        self.assertEqual([(e["role"], e["settings"]["seed"], e["settings"]["regression"]) for e in log], [("step1", 7, False), ("reg", 7, True)])
        out = reg.predict(X)
        self.assertGreaterEqual(out.min(), N.MIN_WEIGHT)
        self.assertEqual(log[1]["below_min_weight"], int(np.sum(out == N.MIN_WEIGHT)))
        self.assertEqual(s2.set_params(num_threads=3).get_params(), {"num_threads": 3})


if __name__ == "__main__":
    unittest.main()
