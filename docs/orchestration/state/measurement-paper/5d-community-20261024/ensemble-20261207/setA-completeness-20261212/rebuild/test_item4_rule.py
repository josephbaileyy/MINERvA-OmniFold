"""Tests for item4_rule.py's floor and verdict (DIR-RULING-KI113-ITEM4-RULE-1221, -FLOOR-1221). Synthetic except the
OI-160 source read. Requires numpy; run: python -m unittest test_item4_rule (from this directory)."""
import os
import sys
import unittest
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
REPO = Path(os.environ.get("ITEM5_REPO") or HERE.parents[7])
sys.path.insert(0, str(HERE))
import item4_rule as I  # noqa: E402


def cov(X, M):
    return np.cov(X @ M.T, rowvar=False, ddof=1)


class FloorSource(unittest.TestCase):
    def test_oi160_eps(self):
        eps = I.oi160_eps(REPO)
        self.assertGreater(eps, 0)
        self.assertLess(eps, 1e-9)          # a floating-point reproduction floor, not a physics-sized one


class FloorBound(unittest.TestCase):
    """Any per-replica perturbation within eps|x| moves sigma_EW by no more than floor_rel (random and adversarial)."""

    def setUp(self):
        rng = np.random.default_rng(5)
        self.X = rng.uniform(0.5, 2.0, (100, 40)) * rng.uniform(0.1, 1, 40)
        self.M = rng.uniform(0, 1, (6, 40)) * (rng.uniform(size=(6, 40)) < 0.4)
        self.rest = np.diag(rng.uniform(0.5, 2.0, 6)) * np.diag(cov(self.X, self.M)).mean()
        self.V = cov(self.X, self.M) + self.rest
        self.eps = 1e-3

    def check(self, Xp):
        sig = np.sqrt(np.diag(self.V))
        Vp = self.V + cov(Xp, self.M) - cov(self.X, self.M)
        rd = np.abs(np.sqrt(np.diag(Vp)) / sig - 1)
        fl = I.floor_rel(self.X, self.M, sig, self.eps)
        self.assertTrue(np.all(rd <= fl), (rd / fl).max())
        return rd / fl

    def test_random(self):
        rng = np.random.default_rng(6)
        for _ in range(50):
            self.check(self.X * (1 + self.eps * rng.uniform(-1, 1, self.X.shape)))

    def test_adversarial(self):
        dev = self.X @ self.M.T - (self.X @ self.M.T).mean(0)
        for j in range(self.M.shape[0]):                # push every replica's deviation in cell j outward
            s = np.sign(dev[:, j])[:, None] * (self.M[j] > 0)[None, :]
            ratio = self.check(self.X * (1 + self.eps * s))
            self.assertLessEqual(ratio[j], 1.0)


class Verdict(unittest.TestCase):
    def test_guard_overrides(self):
        self.assertEqual(I.verdict(np.array([5e-9, 1e-9]), np.array([1e-15, 1e-15])), "UNDECIDED-FLOOR")

    def test_material(self):
        self.assertEqual(I.verdict(np.array([1e-3, 1e-12]), np.array([1e-10, 1e-10])), "material")

    def test_unchanged(self):
        self.assertEqual(I.verdict(np.array([2e-8, 1e-9]), np.array([3e-8, 3e-8])), "unchanged")


class Metrics(unittest.TestCase):
    def test_known(self):
        V = np.diag([4.0, 9.0])
        dV = np.array([[5.0, 0.0], [0.0, 0.0]])
        m = I.metrics(V, dV)
        np.testing.assert_allclose(m["rd"], [0.5, 0.0])
        self.assertAlmostEqual(m["frobenius_ratio"], 5 / np.sqrt(97))
        self.assertTrue(m["psd"])
        m = I.metrics(V, np.array([[0.0, 7.0], [7.0, 0.0]]))      # positive diagonal, not PSD
        self.assertFalse(m["psd"])
        m = I.metrics(V, np.array([[-5.0, 0.0], [0.0, 0.0]]))     # a negative fixed variance
        self.assertTrue(np.isinf(m["rd"][0]))
        self.assertEqual(I.verdict(m["rd"], np.array([1e-10, 1e-10])), "material")


if __name__ == "__main__":
    unittest.main()
