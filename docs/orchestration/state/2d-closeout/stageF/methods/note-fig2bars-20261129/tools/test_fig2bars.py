"""Tests for fig2bars_lib (note-fig2bars-20261129). Synthetic grids and covariances only; no figure, no ROOT.

run: python3 -I -B test_fig2bars.py
"""
import os
import sys
import unittest

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fig2bars_lib as L  # noqa: E402

OURS_PT = np.array([0, 0.07, 0.15, 0.25, 0.33, 0.40, 0.47, 0.55, 0.70, 0.85, 1.00, 1.25, 1.50, 2.50, 4.50])
PUB_PT = np.array([0, 0.075, 0.15, 0.25, 0.325, 0.40, 0.475, 0.55, 0.70, 0.85, 1.00, 1.25, 1.50, 2.50, 4.50])
PZ = np.array([1.5, 2, 2.5, 3, 3.5, 4, 4.5, 5, 6, 7, 8, 9, 10, 15, 20, 40, 60.0])


def cells205():
    """A 205-cell set shaped like the real one: column j reports pT rows 0..last[j]."""
    last = [8, 9, 10, 11, 11, 12, 12, 12] + [13] * 8
    c = [i * 16 + j for j in range(16) for i in range(last[j] + 1)]
    return np.array(sorted(c))


def spd(n, rng, corr=0.6):
    a = rng.standard_normal((n, n)) * 0.1
    d = np.diag(rng.uniform(0.5, 1.5, n))
    return d @ (corr * np.ones((n, n)) + (1 - corr) * np.eye(n) + a @ a.T * 0.01) @ d


class Projection(unittest.TestCase):
    def test_matches_a_brute_force_sum(self):
        rng = np.random.default_rng(1)
        c = cells205()
        x = rng.uniform(1, 2, len(c))
        for axis in ("pt", "pz"):
            J = L.projection(c, OURS_PT, PZ, axis)
            y = J @ x
            brute = np.zeros(14 if axis == "pt" else 16)
            for v, g in zip(x, c):
                i, j = g // 16, g % 16
                if axis == "pt":
                    brute[i] += v * (PZ[j + 1] - PZ[j])
                else:
                    brute[j] += v * (OURS_PT[i + 1] - OURS_PT[i])
            np.testing.assert_allclose(y, brute, rtol=1e-14)

    def test_refuses_bad_cells_and_grids(self):
        with self.assertRaises(ValueError):
            L.projection([1, 1], OURS_PT, PZ, "pt")
        with self.assertRaises(ValueError):
            L.projection([224], OURS_PT, PZ, "pt")
        with self.assertRaises(ValueError):
            L.projection([0], OURS_PT[:-1], PZ, "pt")
        with self.assertRaises(ValueError):
            L.projection([0], OURS_PT, PZ, "x")

    def test_sigma_is_the_quadratic_form(self):
        rng = np.random.default_rng(2)
        c = cells205()
        C = spd(len(c), rng)
        J = L.projection(c, OURS_PT, PZ, "pz")
        full, diag = L.proj_sigma(J, C)
        for k in range(16):
            np.testing.assert_allclose(full[k] ** 2, J[k] @ C @ J[k], rtol=1e-12)
            np.testing.assert_allclose(diag[k] ** 2, (J[k] ** 2) @ np.diag(C), rtol=1e-12)
        self.assertTrue(np.all(full > diag))   # positive correlations


class OurBars(unittest.TestCase):
    def setUp(self):
        rng = np.random.default_rng(3)
        self.c = cells205()
        self.x = rng.uniform(1, 2, len(self.c))
        self.V = spd(len(self.c), rng) * 1e-3
        self.xe = self.x.copy()
        # cells in moved pT rows take other values on the published grid; the others are identical
        rows = self.c // 16
        for r in (0, 1, 3, 4, 5, 6):
            self.xe[rows == r] *= 1.03

    def test_moved_bins_are_the_six(self):
        self.assertEqual(L.moved_bins(OURS_PT, PUB_PT).tolist(), [0, 1, 3, 4, 5, 6])
        self.assertEqual(L.moved_bins(PZ, PZ).tolist(), [])

    def test_pt_rule_exact_and_moved(self):
        o = L.our_bars("pt", self.c, self.x, self.V, OURS_PT, PZ, self.c, self.xe, PUB_PT, PZ)
        J = L.projection(self.c, OURS_PT, PZ, "pt")
        full, _ = L.proj_sigma(J, self.V)
        for k in range(14):
            if k in (0, 1, 3, 4, 5, 6):
                self.assertEqual(o["rule"][k], "moved-edge fractional")
                np.testing.assert_allclose(o["sigma"][k], full[k] / (J @ self.x)[k] * o["y_e"][k], rtol=1e-14)
            else:
                self.assertEqual(o["rule"][k], "exact")
                self.assertEqual(o["sigma"][k], full[k])
        self.assertEqual(o["moved"], [0, 1, 3, 4, 5, 6])

    def test_pz_is_exact_everywhere(self):
        # a density uniform in pT over rows 0-6 of each column (the span the moved edges lie in) has the same p∥
        # projection on both grids, as E's does; the published-grid cells then carry the same densities
        x = self.x.copy()
        rows, cols = self.c // 16, self.c % 16
        for j in range(16):
            sel = (cols == j) & (rows <= 6)
            x[sel] = x[sel][0]
        o = L.our_bars("pz", self.c, x, self.V, OURS_PT, PZ, self.c, x, PUB_PT, PZ)
        self.assertEqual(o["rule"], ["exact"] * 16)
        J = L.projection(self.c, OURS_PT, PZ, "pz")
        np.testing.assert_array_equal(o["sigma"], L.proj_sigma(J, self.V)[0])

    def test_pz_values_that_differ_refuse(self):
        # the same cells' densities on the published widths do not keep the p∥ sums: refused, not drawn
        with self.assertRaises(ValueError):
            L.our_bars("pz", self.c, self.x, self.V, OURS_PT, PZ, self.c, self.x, PUB_PT, PZ)

    def test_an_unmoved_bin_with_a_different_value_refuses(self):
        xe = self.x.copy()
        xe[self.c // 16 == 9] *= 1.001   # row 9 has no moved edge
        with self.assertRaises(ValueError):
            L.our_bars("pt", self.c, self.x, self.V, OURS_PT, PZ, self.c, xe, PUB_PT, PZ)

    def test_differing_pz_edges_refuse(self):
        pz2 = PZ.copy(); pz2[5] += 0.1
        with self.assertRaises(ValueError):
            L.our_bars("pz", self.c, self.x, self.V, OURS_PT, PZ, self.c, self.x, PUB_PT, pz2)


class Published(unittest.TestCase):
    def test_masked_projection(self):
        rng = np.random.default_rng(4)
        c = cells205()
        mask = np.zeros(224, bool); mask[c] = True
        v = np.zeros(224); v[mask] = rng.uniform(1, 2, 205)
        T = np.zeros((224, 224)); T[np.ix_(mask, mask)] = spd(205, rng)
        p = L.published_bars("pt", v, mask, T, PUB_PT, PZ)
        J = L.projection(c, PUB_PT, PZ, "pt")
        np.testing.assert_allclose(p["y"], J @ v[mask], rtol=1e-14)
        np.testing.assert_allclose(p["sigma"], np.sqrt(np.diag(J @ T[np.ix_(mask, mask)] @ J.T)), rtol=1e-14)


class Controls(unittest.TestCase):
    def test_integral_frac_is_the_width_weighted_total(self):
        c = np.array([0, 17])
        x = np.array([2.0, 3.0])
        C = np.array([[0.04, 0.01], [0.01, 0.09]])
        w = np.array([(OURS_PT[1] - OURS_PT[0]) * (PZ[1] - PZ[0]), (OURS_PT[2] - OURS_PT[1]) * (PZ[2] - PZ[1])])
        self.assertAlmostEqual(L.integral_frac(c, x, C, OURS_PT, PZ), np.sqrt(w @ C @ w) / (w @ x), places=15)

    def test_ratio_half_range_is_pubratios_rule_on_points(self):
        self.assertAlmostEqual(L.ratio_half_range([0.96, 1.041]), 0.1)     # 0.041 + 0.02 = 0.061 -> 0.10
        self.assertAlmostEqual(L.ratio_half_range([0.9345, 1.01]), 0.1)    # 0.0655 + 0.02 -> 0.10
        self.assertAlmostEqual(L.ratio_half_range([0.99, 1.02]), 0.05)     # 0.04 -> 0.05
        self.assertAlmostEqual(L.ratio_half_range([1.03]), 0.05)           # exactly 0.05 stays 0.05
        self.assertAlmostEqual(L.ratio_half_range([1.0301]), 0.1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
