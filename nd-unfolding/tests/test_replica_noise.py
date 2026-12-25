"""Made-up arrays only; no file is read."""
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from replica_noise import binom_below, replica_noise as r_noise  # noqa: E402
from v2_covcmp import null  # noqa: E402


def world(k, n_stat, share=1.0, seed=1):
    """A rebuilt covariance whose statistical block has ``share`` of the variance; the rest is one Gaussian."""
    A = np.random.default_rng(seed).normal(size=(k, 3 * k))
    S = A @ A.T / (3 * k)
    stat, rest = share * S, (1 - share) * S
    return {"C": stat + rest, "blocks": {"stat": stat}, "gauss": stat + rest, "laws": [], "n_stat": n_stat}


class Binomial(unittest.TestCase):
    def test_binomial(self):
        for k in (0, 150, 183, 299):
            for p in (0.3, 0.55, 0.6827, 0.9):
                self.assertAlmostEqual(float(binom_below(k, p)), null.binom_cdf(k, 300, p), 10)
        self.assertEqual(float(binom_below(-1, 0.5)), 0)


class Noise(unittest.TestCase):
    def test_everything_from_50_replicas(self):
        at = world(7, 50)
        r = r_noise(at, 11, [179] * 7, 184, n_redraws=400)
        self.assertAlmostEqual(r["joint_with"], 0.73, delta=0.05)              # review's own number for 7 bins
        self.assertLess(r["joint_without"], 0.02)
        self.assertGreater(min(r["bins_with"]), 3 * max(r["bins_without"]))

    def test_against_an_independent_calculation(self):
        """All noise: chi2 with a Wishart matrix is Hotelling's T2, so its mean covered share is an F probability; here by plain simulation."""
        k, n, rng = 6, 50, np.random.default_rng(5)
        cut, got = null.chi2_ppf(null.P0, k), []
        for _ in range(400):
            Z = rng.normal(size=(n, k))
            S = np.cov(Z, rowvar=False)
            e = rng.normal(size=(4000, k))
            got.append(null.binom_cdf(184, 300, float(((e @ np.linalg.inv(S) * e).sum(1) <= cut).mean())))
        r = r_noise(world(k, n, seed=8), 12, [179] * k, 184, n_redraws=400)
        self.assertAlmostEqual(r["joint_with"], float(np.mean(got)), delta=0.07)

    def test_no_statistical_part_no_noise(self):
        r = r_noise(world(6, 50, share=0.0), 13, [179] * 6, 184, n_errors=5000, n_redraws=20)
        np.testing.assert_allclose(r["bins_with"], r["bins_without"], rtol=1e-9)
        self.assertAlmostEqual(r["joint_with"], r["joint_without"], 12)

    def test_more_replicas_less_noise(self):
        few, many = (r_noise(world(6, n), 14, [179] * 6, 184, n_errors=20000, n_redraws=100)["joint_with"] for n in (50, 2000))
        self.assertLess(many, few / 5)

    def test_a_block_of_low_rank(self):
        at = world(34, 50, share=0.2)
        R = np.random.default_rng(2).multivariate_normal(np.zeros(34), at["blocks"]["stat"], size=20)
        S = np.cov(R, rowvar=False) - 1e-12 * np.eye(34)
        self.assertLess(np.linalg.eigvalsh(S).min(), 0)
        at = {**at, "C": at["C"] - at["blocks"]["stat"] + S, "blocks": {"stat": S}, "gauss": at["gauss"] - at["blocks"]["stat"] + S}
        r = r_noise(at, 15, [175] * 34, None, n_errors=5000, n_redraws=20)
        self.assertTrue(np.isfinite(r["bins_with"]).all() and r["joint_with"] is None)

    def test_same_seed_same_numbers(self):
        a, b = (r_noise(world(6, 50), 16, [179] * 6, 184, n_errors=3000, n_redraws=5) for _ in range(2))
        self.assertEqual(a, b)

    def test_the_order_of_the_generator(self):
        """Fixed numbers: the errors are drawn first, then the sets in order. One part is not Gaussian. A change in null.simulate shows here too."""
        stat, rest, law = np.diag([1.0, 2.0, 3.5]), np.diag([0.5, 0.25, 1.0]), null.Discrete.two_point([2.0, -1.0, 1.5])
        at = {"C": stat + rest + law.cov(), "blocks": {"stat": stat}, "gauss": stat + rest, "laws": [law], "n_stat": 20}
        r = r_noise(at, 17, [195] * 3, 195, n_errors=4000, n_redraws=30)
        np.testing.assert_allclose(r["bins_without"], [0.19360484105039294, 0.13811340875936146, 0.14440538017163718], rtol=1e-9)
        np.testing.assert_allclose(r["bins_with"], [0.2344252536195422, 0.41352578143514396, 0.23692008154911204], rtol=1e-9)
        np.testing.assert_allclose([r["joint_without"], r["joint_with"]], [0.14440538017163718, 0.35410618392198445], rtol=1e-9)


if __name__ == "__main__":
    unittest.main()
