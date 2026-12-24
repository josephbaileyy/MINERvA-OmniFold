"""sigma_units on made-up matrices: the units change no result, and a matrix that is really singular still fails."""
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import sigma_units as u
import v2_covcmp as v
from replica_noise import replica_noise

D = np.array([1.0, 1e-7, 30.0, 1e-3, 2.0])                     # from one bin to the next, the size of the cross section


def made(d=np.ones(5), copy=False):
    rng = np.random.default_rng(3)
    A, B = rng.normal(size=(9, 5)), rng.normal(size=(400, 5))
    if copy:
        A[:, 1], B[:, 1] = A[:, 0], B[:, 0]                    # two bins that always move together
    laws = [v.null.Discrete.centred(A * d, np.full(9, 1 / 9))]
    stat = np.cov(B * d, rowvar=False)
    return {"C": stat + laws[0].cov(), "blocks": {"stat": stat}, "laws": laws, "gauss": stat, "n_stat": 400, "X_T": d}


class Units(unittest.TestCase):
    def test_the_size_of_a_bin_changes_nothing(self):
        a, b = u.in_sigma(made()), u.in_sigma(made(D))
        for k in ("C", "gauss"):
            np.testing.assert_allclose(a[k], b[k], rtol=0, atol=1e-13)
        np.testing.assert_allclose(b["sigma"] / a["sigma"], D, rtol=1e-12)
        np.testing.assert_allclose(np.diag(a["C"]), 1, rtol=1e-14)
        np.testing.assert_allclose(a["laws"][0].values, b["laws"][0].values, rtol=0, atol=1e-13)
        np.testing.assert_allclose(a["blocks"]["stat"], b["blocks"]["stat"], rtol=0, atol=1e-13)

    def test_the_conditions(self):
        small, plain = u.conditioning(made(D), 400), u.conditioning(made(), 400)
        self.assertEqual((small["holds"], small["rank"], small["rank_in_cross_sections"]), (True, 5, 4))
        self.assertEqual((plain["holds"], plain["rank"], plain["rank_in_cross_sections"]), (True, 5, 5))
        self.assertFalse(v.conditioning(made(D)["C"], 400)["holds"])                # the earlier form
        self.assertAlmostEqual(small["correlation_eigenvalue_ratio"], plain["correlation_eigenvalue_ratio"], delta=1e-12)
        self.assertFalse(u.conditioning(made(copy=True), 400)["holds"])
        self.assertFalse(u.conditioning(made(), 5 + 31)["holds"])                   # one replica too few

    def test_the_same_chi2_as_the_plain_inverse(self):
        at, rng = made(), np.random.default_rng(5)
        E = rng.multivariate_normal(np.zeros(5), at["C"], size=300)
        x = u.in_sigma(at)
        plain, scaled = v.counts(E, at["C"], True), v.counts(E / x["sigma"], x["C"], True)
        self.assertEqual((plain["joint"], plain["bins"].tolist()), (scaled["joint"], scaled["bins"].tolist()))
        self.assertTrue(150 < plain["joint"] < 250)

    def test_target_and_noise(self):
        plain, scaled = v.targets(made(), 7, True, 200_000), v.targets(u.in_sigma(made(D)), 7, True, 200_000)
        self.assertAlmostEqual(plain["joint"], scaled["joint"], delta=0.006)        # other random vectors, the same probability
        np.testing.assert_allclose(plain["bins"], scaled["bins"], atol=0.006)
        k = [180] * 5
        a, b = (replica_noise(u.in_sigma(made(d)), 9, k, 180, n_errors=4000, n_redraws=20) for d in (np.ones(5), D))
        for q in ("joint_without", "joint_with"):
            self.assertAlmostEqual(a[q], b[q], delta=1e-6 + 0.2 * a[q])

    def test_a_bin_without_uncertainty_stops(self):
        at = made()
        at["C"][2, 2] = 0
        with self.assertRaises(v.Stop):
            u.in_sigma(at)


if __name__ == "__main__":
    unittest.main()
