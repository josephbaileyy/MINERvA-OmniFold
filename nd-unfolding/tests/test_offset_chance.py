"""offset_chance.py (by tier3-design) on made-up numbers, against integrals and sums of their own.

    python3 -B nd-unfolding/tests/test_offset_chance.py
"""
import math
import sys
import unittest
from pathlib import Path

import numpy as np
from scipy.stats import binom, chi2, norm

sys.path.insert(1, str(Path(__file__).resolve().parents[1] / "ensemble" / "ll5d139"))
import offset_chance as o  # noqa: E402


def simulate(laws, gauss, n, rng):
    E = rng.multivariate_normal(np.zeros(len(gauss)), gauss, size=n, method="eigh")
    for v, p in laws:
        E += v[rng.choice(len(p), size=n, p=p)]
    return E


def case(k=5, share=.5, scale=1.0, seed=3):
    rng = np.random.default_rng(seed)
    d = rng.normal(size=(3, k)); d *= np.sqrt(share / (d ** 2).sum(axis=0))
    A = np.eye(k) * (1 - share)
    s = scale * np.arange(1, k + 1)
    return d * s, (A + d.T @ d) * np.outer(s, s)


class T(unittest.TestCase):
    def test_binomial(self):
        for k, p in ((175, .6827), (0, .01), (299, .9), (300, .5), (-1, .5)):
            self.assertAlmostEqual(float(o.below(k, np.array(p))), binom.cdf(k, 300, p), 9)

    def test_no_offset_is_the_old_chance(self):
        _, C = case()
        r = o.offset_chance([], C, np.zeros((3, 5)), C, simulate, 1, [176] * 5, [230] * 5, n_offsets=50, n_sets=50)
        np.testing.assert_allclose(r["low_fixed"], r["low_anew"], rtol=1e-6)
        np.testing.assert_allclose(r["covered_on_average"], .6827, atol=.01)

    def test_single_bins_against_an_integral(self):
        d, C = case(share=.5)
        r = o.offset_chance([], C, d, C, simulate, 2, [176] * 5, [230] * 5, [150] * 5, n_errors=200_000, n_offsets=40_000, n_sets=50)
        z, w = np.polynomial.hermite_e.hermegauss(200); w /= w.sum()
        b, s = z * math.sqrt(.5), math.sqrt(.5)
        p = norm.cdf((1 - b) / s) - norm.cdf((-1 - b) / s)
        np.testing.assert_allclose(r["low_fixed"], (w * binom.cdf(176, 300, p)).sum(), rtol=.04)
        np.testing.assert_allclose(r["high_fixed"], (w * binom.sf(229, 300, p)).sum(), rtol=.04)
        np.testing.assert_allclose(r["this_low_fixed"], (w * binom.cdf(150, 300, p)).sum(), rtol=.05)
        np.testing.assert_allclose(r["this_high_fixed"], (w * binom.sf(149, 300, p)).sum(), rtol=.04)
        np.testing.assert_allclose(r["covered_on_average"], .6827, atol=.008)       # the mean doesn't change
        np.testing.assert_allclose(r["share_of_variance"], .5, rtol=1e-9)

    def test_joint_against_noncentral_chi2(self):
        d, C = case(k=7, share=.4)
        cut = chi2.ppf(o.P0, 7)
        r = o.offset_chance([], C, d, C, simulate, 4, [176] * 7, joint_cut=cut, low_joint=183, joint_count=150, n_errors=40_000, n_offsets=4_000, n_sets=50)["joint"]
        # the same by hand: whiten with the drawn part, average over offsets
        rng = np.random.default_rng(9)
        z = rng.standard_normal((1500, 3)) @ d
        E = rng.multivariate_normal(np.zeros(7), C - d.T @ d, size=20_000)
        I = np.linalg.inv(C)
        q = np.array([(np.einsum("ij,jk,ik->i", E + x, I, E + x) <= cut).mean() for x in z])
        self.assertAlmostEqual(r["covered_on_average"], .6827, delta=.02)
        self.assertAlmostEqual(r["low_fixed"]["value"], binom.cdf(183, 300, q).mean(), delta=.035)
        self.assertAlmostEqual(r["this_low_fixed"]["value"], binom.cdf(150, 300, q).mean(), delta=.025)
        self.assertLess(r["low_anew"], .01)

    def test_rare_counts(self):
        """Chances far below what plain draws resolve, against the integral (one bin) and against a sum over chi2 (joint)."""
        d, C = case(share=.1)
        r = o.offset_chance([], C, d, C, simulate, 11, [176] * 5, counts=[60] * 5, n_sets=20)
        z = np.linspace(-14, 14, 20001); w = norm.pdf(z); w /= w.sum()
        p = norm.cdf((1 - z * .1 ** .5) / .9 ** .5) - norm.cdf((-1 - z * .1 ** .5) / .9 ** .5)
        want = (w * binom.cdf(60, 300, p)).sum()
        self.assertLess(want, 1e-6)
        np.testing.assert_allclose(np.log10(r["this_low_fixed"]), math.log10(want), atol=.1)
        k = 12; d = np.eye(k)[:3]; C = np.eye(k)                    # the term is all of three directions
        cut = chi2.ppf(o.P0, k)
        j = o.offset_chance([], C, d, C, simulate, 12, [176] * k, joint_cut=cut, low_joint=183, joint_count=0, n_sets=20)["joint"]
        y = np.linspace(0, 80, 40001); g = chi2.pdf(y, 3); g /= g.sum(); q = chi2.cdf(np.maximum(cut - y, 0), k - 3)
        for name, c in (("low_fixed", 183), ("this_low_fixed", 0)):
            want = (g * binom.cdf(c, 300, q)).sum()
            self.assertAlmostEqual(j[name]["value"] / want, 1, delta=max(.15, 5 * j[name]["se"] / want))
        self.assertAlmostEqual(j["offset_chi2_on_average"], 3, delta=.15)

    def test_below_where_the_draws_end(self):
        d, C = case(k=40, share=.02)
        j = o.offset_chance([], C, d, C, simulate, 13, [176] * 40, joint_cut=chi2.ppf(o.P0, 40), joint_count=0, n_sets=5, n_offsets=1500)["joint"]
        self.assertTrue("below" in j["this_low_fixed"] or j["this_low_fixed"]["value"] < 1e-6)

    def test_control(self):
        d, C = case(share=.5)
        r = o.offset_chance([], C, d, C, simulate, 14, [176] * 5, n_sets=5)
        self.assertLess(o.control_anew(r["covered_on_average"], [o.P0] * 5, o.N_ERRORS, 2_000_000), 4)
        with self.assertRaises(SystemExit):
            o.control_anew(r["covered_on_average"], [o.P0 + .01] * 5, o.N_ERRORS, 2_000_000)
        with self.assertRaises(SystemExit):
            o.control_anew(r["covered_on_average"], [o.P0] * 4, o.N_ERRORS, 2_000_000)

    def test_units_and_order_of_bins(self):
        d, C = case(share=.6)
        a = o.offset_chance([], C, d, C, simulate, 5, [176] * 5, n_offsets=3000, n_sets=400)
        d2, C2 = case(share=.6, scale=1e-40)
        b = o.offset_chance([], C2, d2, C2, simulate, 5, [176] * 5, n_offsets=3000, n_sets=400)
        np.testing.assert_allclose(a["low_fixed"], b["low_fixed"], atol=.03)

    def test_laws_are_drawn_anew(self):
        d, C = case(share=.3)
        v = np.array([[1., 2, 3, 4, 5], [-1, -2, -3, -4, -5]]) * .5
        C2 = C + v.T @ v / 2
        r = o.offset_chance([(v, [.5, .5])], C, d, C2, simulate, 6, [176] * 5, n_offsets=4000, n_sets=100)
        np.testing.assert_allclose(r["covered_on_average"], .68, atol=.04)
        self.assertGreater(min(r["low_fixed"]), 2 * max(r["low_anew"]))

    def test_number_of_low_bins(self):
        d, C = case(share=.5)
        r = o.offset_chance([], C, d, C, simulate, 7, [176] * 5, [230] * 5, n_offsets=8000, n_sets=8000)
        self.assertAlmostEqual(r["bins_low_in_a_set"]["mean"], sum(r["low_fixed"]), delta=.1)
        self.assertAlmostEqual(r["bins_high_in_a_set"]["mean"], sum(r["high_fixed"]), delta=.1)

    def test_stops(self):
        d, C = case()
        for a in ((C, 2 * d), (C, d[:, :4])):
            with self.assertRaises(SystemExit):
                o.offset_chance([], a[0], a[1], C, simulate, 1, [176] * 5, n_offsets=10, n_sets=10)


if __name__ == "__main__":
    unittest.main()
