#!/usr/bin/env python3
"""Tests of v2_projection_check.py on made-up numbers, against direct sums and the existing builders' formulas."""
import hashlib
import re
import sys
import unittest
from pathlib import Path

import numpy as np

ND = Path(__file__).resolve().parents[1]
for p in (ND, ND / "pv-ladder"):
    sys.path.insert(0, str(p))
import build_cmodel5d as B5  # noqa: E402
import build_cresp as CR  # noqa: E402
import v2_projection_check as V  # noqa: E402

MASK = np.ones(V.MUON, bool)
MASK.ravel()[np.r_[15, 30:32, 46:48, 63, 79, 95, 111, 127, 143, 159, 175, 191, 207, 219:224][:19]] = False
RNG = np.random.default_rng(5)


def toy_union(rng=RNG):
    """A positive union histogram with nothing in the unreported muon bins."""
    h = rng.uniform(1, 2, V.SHAPE)
    pub = np.searchsorted(V.PUB_PT, V.UNION[0][:-1], side="right") - 1
    return h * MASK[pub][:, :, None, None, None]


def events(n=20000, bad=300):
    r = np.random.default_rng(6)
    c = np.column_stack([r.uniform(e[0], min(e[-1], 6 if k > 1 else 99), n) for k, e in enumerate(V.UNION)])
    c[:bad, 3] = -9999
    return c, r.uniform(0.5, 1.5, n)


def spd(k, seed, scale=1.0):
    a = np.random.default_rng(seed).normal(size=(k, 3 * k))
    return scale * a @ a.T / (3 * k)


class Binnings(unittest.TestCase):
    def test_sizes_and_edges(self):
        self.assertEqual(int(MASK.sum()), 205)
        n = {b: int(V.union_map(b, MASK).max()) + 1 for b in V.BINNINGS}
        self.assertEqual(n, {"M205": 205, "P-pT": 14, "P-ppar": 16, "TOT": 1, "P-Eav": 7, "P-q3": 7, "P-W": 6, "J-Eav-q3": 49,
                             "J-Eav-W": 42, "LR": 2})
        self.assertTrue(np.all(np.isin(V.PUB_PT, V.UNION[0])))
        for b in V.BINNINGS:
            m = V.union_map(b, MASK)
            self.assertEqual(np.unique(m[m >= 0]).size, n[b])
        with self.assertRaises(V.Stop):
            V.union_map("P-other", MASK)
        with self.assertRaises(V.Stop):
            V.union_map("M205", np.ones(V.MUON, bool))

    def test_the_map_agrees_with_the_events_own_bins(self):
        c, _ = events()
        ok = V.has_hadronic(c)
        self.assertEqual(int((~ok).sum()), 300)
        for b in V.MASKED:
            np.testing.assert_array_equal(V._looked_up(V.union_map(b, MASK), c[ok]), V.event_bins(b, MASK, c[ok, 0], c[ok, 1]))
        lr = V._looked_up(V.union_map("LR", MASK), c)
        want = np.full(len(c), -1)
        soft = (c[:, 2] < 0.4) & (c[:, 1] < 20)
        want[soft & (c[:, 3] >= 0.4) & (c[:, 3] < 0.6)] = 0
        want[soft & (c[:, 3] >= 0.6) & (c[:, 3] < 1.2)] = 1
        np.testing.assert_array_equal(lr, want)
        self.assertGreater(int((lr == 1).sum()), 0)

    def test_projection_is_the_plain_sum(self):
        h = toy_union()
        full = h * V.VOLUME.reshape(V.SHAPE)
        np.testing.assert_allclose(V.project(V.union_map("J-Eav-W", MASK), h), full.sum((0, 1, 3)).ravel(), rtol=1e-12)
        np.testing.assert_allclose(V.project(V.union_map("TOT", MASK), h), [full.sum()], rtol=1e-12)
        m205 = V.project(V.union_map("M205", MASK), h)
        self.assertAlmostEqual(m205[0] / full[:2, 0].sum(), 1, places=12)            # 0-0.07 and 0.07-0.075

    def test_empty_bins_use_the_muon_alone_only_for_the_muon_binnings(self):
        c = np.array([[0.05, 1.7, 0.05, -9999, -9999.0], [0.2, 1.7, 0.05, 0.1, 0.5]])
        self.assertEqual(int((~V.empty_bins("M205", MASK, c, np.ones(2))).sum()), 2)
        self.assertEqual(int((~V.empty_bins("P-q3", MASK, c, np.ones(2))).sum()), 1)


class Central(unittest.TestCase):
    def test_per_event_sum_and_the_added_events(self):
        c, w = events()
        phi = np.linspace(1, 2, 14)
        fac = V.event_factor(c[:, 0], phi, 3.0, 5.0)
        i = np.digitize(c[:, 0], V.FINE[0]) - 1
        np.testing.assert_allclose(fac, 1e4 / (phi[i] * 15), rtol=1e-14)
        eff = np.random.default_rng(7).uniform(0.9, 1, len(c))
        np.testing.assert_allclose(V.event_factor(c[:, 0], phi, 3.0, 5.0, eff), fac / eff, rtol=1e-13)
        H, _, _ = np.histogram2d(c[:, 0], c[:, 1], bins=[V.PUB_PT, V.PUB_PZ], weights=w * fac)
        np.testing.assert_allclose(V.f_events("M205", MASK, c[:, 0], c[:, 1], w, fac), H[MASK], rtol=1e-11)
        keep = V.has_hadronic(c)
        fewer = V.f_events("TOT", MASK, c[:, 0], c[:, 1], w, fac, keep)
        self.assertLess(fewer[0], V.f_events("TOT", MASK, c[:, 0], c[:, 1], w, fac)[0])
        with self.assertRaises(V.Stop):
            V.f_events("P-W", MASK, c[:, 0], c[:, 1], w, fac)

    def test_the_flux_is_the_parent_fine_bins(self):
        phi = np.arange(1.0, 15)
        got = V.event_factor(np.array([0.069, 0.072, 0.327, 0.331, 4.5, 4.6]), phi, 1, 1)
        np.testing.assert_allclose(got, [1e4, 1e4 / 2, 1e4 / 4, 1e4 / 5, 1e4 / 14, 0])


class Blocks(unittest.TestCase):
    def setUp(self):
        r = np.random.default_rng(8)
        self.f = r.uniform(1, 2, 16)
        self.v = {k: self.f * r.normal(1, 0.1, 16) for k in V.VERTICES}

    def test_c_model_is_the_builders(self):
        C, A = V.c_model(self.f, {"tune_v1": self.f.copy(), **self.v})
        S = np.array([B5.P.rel_shift(self.v[k], self.f) for k in B5.VERTICES])
        self.assertEqual(V.VERTICES, B5.VERTICES)
        np.testing.assert_allclose(C, B5.B2.cmodel(S), rtol=1e-13)
        np.testing.assert_allclose(A, B5.B2.absolute(C, self.f), rtol=1e-13)
        with self.assertRaises(V.Stop):
            V.c_model(self.f, {"tune_v1": self.f, "nuwro": self.f})

    def test_c_model_divides_by_tune_v1_and_scales_by_the_central(self):
        tune = self.f * np.random.default_rng(12).normal(1, 0.03, 16)          # the real two differ far less
        C, A = V.c_model(self.f, {"tune_v1": tune, **self.v})
        want = np.zeros((16, 16))
        for k in ("genie_mec", "nuwro", "gibuu"):
            for i in range(16):
                for j in range(16):
                    want[i, j] += (self.v[k][i] / tune[i] - 1) * (self.v[k][j] / tune[j] - 1)
        np.testing.assert_allclose(C, want, rtol=1e-12, atol=1e-16)
        np.testing.assert_allclose(A, want * self.f[:, None] * self.f, rtol=1e-12, atol=1e-16)
        self.assertGreater(np.abs(V.c_model(self.f, {"tune_v1": self.f, **self.v})[0] / want - 1).max(), 0.01)
        for bad in (np.where(np.arange(16) == 3, 0, tune), tune[:15]):
            with self.assertRaises(V.Stop):
                V.c_model(self.f, {"tune_v1": bad, **self.v})

    def test_the_reference_is_exact_on_the_fine_grid_only(self):
        r = np.random.default_rng(13)
        fine, union = r.uniform(1, 2, 65856), r.uniform(1, 2, V.N_UNION)
        fine[5] = union[7] = 0
        self.assertEqual(V.model_reference(fine, fine.copy(), union, union.copy()), 0)
        other = union.copy()
        other[9] *= 1 + 5e-4
        self.assertAlmostEqual(V.model_reference(fine, fine, union, other), 5e-4 / (1 + 5e-4), places=12)
        self.assertAlmostEqual(V.model_reference(fine, fine, other, union), 5e-4 / (1 + 5e-4), places=12)
        other[7] = 1                                                            # filled in one only: reported, not refused
        self.assertEqual(V.model_reference(fine, fine, union, other), 1)
        near = fine.copy()
        near[11] = np.nextafter(near[11], 3)
        with self.assertRaisesRegex(V.Stop, "bit for bit"):
            V.model_reference(near, fine, union, union)
        for args in ((fine[1:], fine[1:], union, union), (fine, fine, union[1:], union), (fine.astype("f4"), fine, union, union),
                     (fine, fine, np.where(np.arange(V.N_UNION) == 2, np.nan, union), union)):
            with self.assertRaises(V.Stop):
                V.model_reference(*args)

    def test_c_resp_is_the_builders(self):
        r = np.random.default_rng(9)
        ends = {s: (r.normal(size=16), r.normal(size=16)) for s in CR.PRIMARY}
        self.assertEqual(V.SPECIES, CR.PRIMARY)
        np.testing.assert_allclose(V.c_resp(ends), sum(CR.species_block(*ends[s]) for s in CR.PRIMARY), rtol=1e-12, atol=1e-14)
        with self.assertRaises(V.Stop):
            V.c_resp({**ends, "xtalk": ends["em"]})

    def test_c_periods_is_the_declared_formula(self):
        r = np.random.default_rng(10)
        X, T = ({p: r.uniform(1, 2, 5) for p in V.PERIODS} for _ in range(2))
        e, f = {"PA": 0.5, "PB": 0.3, "PC": 0.2}, r.uniform(1, 2, 5)
        want = np.zeros((5, 5))
        k = 0.38 / 0.62
        for i in range(5):
            for j in range(5):
                q = {p: [X[p][m] / T[p][m] for m in (i, j)] for p in e}
                bar = [sum(e[p] * q[p][m] for p in e) for m in (0, 1)]
                want[i, j] = k * f[i] * f[j] * sum(e[p] * (q[p][0] / bar[0] - 1) * (q[p][1] / bar[1] - 1) for p in e)
        np.testing.assert_allclose(V.c_periods(X, T, e, f), want, rtol=1e-11, atol=1e-16)
        same = V.c_periods(X, X, e, f)
        self.assertLess(np.abs(same).max(), 1e-28)
        T["PB"][2] = 0
        with self.assertRaisesRegex(V.Stop, "truth is zero"):
            V.c_periods(X, T, e, f)

    def test_the_inflation_spreads_by_content(self):
        h = toy_union()
        m16 = np.random.default_rng(11).integers(-1, 16, V.N_UNION)
        np.testing.assert_allclose(V.spread_matrix(m16, m16, h), np.eye(16), atol=1e-15)
        m = V.union_map("P-Eav", MASK)
        W, g = V.spread_matrix(m, m16, h), h.ravel() * V.VOLUME
        self.assertAlmostEqual(W[3, 7], g[(m == 3) & (m16 == 7)].sum() / g[m16 == 7].sum(), places=13)
        np.testing.assert_allclose(W.sum(0), 1, rtol=1e-12)
        D = spd(16, 12)
        np.testing.assert_allclose(V.inflation(W, D).sum(), D.sum(), rtol=1e-12)     # the total's variance is kept

    def test_rescaling_keeps_the_fractional_covariance(self):
        C, g, f = spd(6, 13), np.arange(1.0, 7), np.arange(1.0, 7) * 1.3
        np.testing.assert_allclose(V.rescale(C, V.ratio(f, g)) / np.outer(f, f), C / np.outer(g, g), rtol=1e-13)
        with self.assertRaises(V.Stop):
            V.ratio(f, g * [1, 1, 1, 1, 1, 0])


class Controls(unittest.TestCase):
    def test_control3(self):
        g = np.array([1.0, 2, 1e-6])
        self.assertLess(V.control3(g * [1, 1.0005, 3], g), 1e-3)                     # the tiny bin is not tested
        with self.assertRaisesRegex(V.Stop, "control 3"):
            V.control3(g * [1, 1.002, 1], g)

    def test_control5(self):
        h = toy_union()
        out = V.control5(h, MASK)
        self.assertLess(max(map(abs, out.values())), 1e-12)
        i, j = np.argwhere(~MASK)[0]
        u = int(np.searchsorted(V.UNION[0], V.PUB_PT[i]))
        h[u, j] = 1e-3
        with self.assertRaisesRegex(V.Stop, "control 5: unreported"):
            V.control5(h, MASK)

    def test_control7(self):
        self.assertGreater(V.control7(spd(5, 14), "V"), 0)
        low = np.diag([1.0, 1, -1e-9])
        for bad, why in ((low, "eigenvalue"), (np.array([[1.0, 0.1], [0.2, 1]]), "symmetric"), (np.array([[np.nan]]), "finite")):
            with self.assertRaisesRegex(V.Stop, why):
                V.control7(bad, "V")


class Statistics(unittest.TestCase):
    K = 12

    def setUp(self):
        r = np.random.default_rng(15)
        self.f = r.uniform(1, 3, self.K)
        self.ref = self.f * r.normal(1, 0.05, self.K)

    def test_the_jacobian_is_the_derivative(self):
        J, eps = V.shape_jacobian(self.f, 3), 1e-6
        num = np.array([(V.shape_difference(self.f + eps * e, self.ref, 3) - V.shape_difference(self.f - eps * e, self.ref, 3))
                        / (2 * eps) for e in np.eye(self.K)]).T
        np.testing.assert_allclose(J, num, atol=1e-9)

    def test_primary_drops_the_largest_and_does_not_depend_on_it(self):
        C = spd(self.K, 16, 0.01)
        got = V.primary_chi2(self.f, self.ref, C)
        self.assertEqual((got["dropped_bin"], got["ndf"]), (int(np.argmax(self.f)), self.K - 1))
        J = V.shape_jacobian(self.ref, 0)
        self.assertAlmostEqual(got["chi2"] / V.chi2(V.shape_difference(self.f, self.ref, 0), J @ C @ J.T), 1, places=9)
        self.assertAlmostEqual(V.primary_chi2(self.f, 1.7 * self.ref, 1.7 ** 2 * C)["chi2"], got["chi2"], places=8)   # shape only

    def test_the_calibration_recovers_the_true_chi2(self):
        d = np.random.default_rng(17).normal(size=8)
        S = spd(8, 18)
        n = 40
        self.assertAlmostEqual(V.rho(d, 0 * S, S, n, 4000), (n - 1) / (n - 8 - 2), delta=0.02)      # the known all-sampled case
        self.assertAlmostEqual(V.rho(d, S, 1e-20 * S, n, 5), 1.0, places=12)                        # nothing sampled
        self.assertEqual(V.rho(d, S, S, n, 5), V.rho(d, S, S, n, 5))                                # restarted every call

    def test_secondary(self):
        r = np.random.default_rng(19)
        F = spd(self.K, 20, 0.004)
        X = self.f + r.multivariate_normal(np.zeros(self.K), spd(self.K, 21, 0.004), 2000)
        got = V.secondary_chi2(self.f, self.ref, F, X, draws=50)
        self.assertEqual(got["verdict"], "evaluated")
        k = got["dropped_bin"]
        J = V.shape_jacobian(self.f, k)
        self.assertAlmostEqual(got["chi2_plain"], V.chi2(V.shape_difference(self.f, self.ref, k), J @ (F + np.cov(X.T)) @ J.T), places=8)
        self.assertAlmostEqual(got["chi2_calibrated"] / got["chi2_plain"], 1, delta=0.02)

    def test_secondary_gives_no_number_when_a_test_fails(self):
        r = np.random.default_rng(22)
        flat = r.normal(size=(2000, 3)) @ r.normal(size=(3, self.K))
        got = V.secondary_chi2(self.f, self.ref, 0 * np.eye(self.K), flat, draws=5)
        self.assertIn("not evaluated", got["verdict"])
        X = r.normal(size=(2000, self.K))
        X[1000:] *= 3                                                                  # two halves that disagree
        got2 = V.secondary_chi2(self.f, self.ref, 0 * np.eye(self.K), X, draws=5)
        self.assertGreater(max(map(abs, got2["half_changes"])), 0.1)
        for g in (got, got2):
            self.assertIn("not evaluated", g["verdict"])
            self.assertFalse([k for k in g if k.startswith("chi2")])

    def test_the_descriptive_numbers(self):
        C = spd(self.K, 23)
        d = self.f - self.ref
        self.assertAlmostEqual(V.distance(self.f, self.ref, C), d @ np.linalg.inv(C) @ d / self.K, places=9)
        self.assertEqual(V.closer_than_prior([1.0, 1, 1], [1.1, 2, 1.5], [1.2, 1.5, 0.5]), 1)
        f, W = np.arange(1.0, 8), spd(7, 24, 0.01)
        share, sig = V.low_eavail_share(f, W)
        self.assertAlmostEqual(share, 10 / 28, places=14)
        x = np.random.default_rng(25).multivariate_normal(f, W, 200000)
        self.assertAlmostEqual(sig / (x[:, :4].sum(1) / x.sum(1)).std(), 1, delta=0.02)

    def test_agreement_limits(self):
        n = 205
        f, C = np.full(n, 100.0), np.eye(n)
        self.assertTrue(V.agreement(f, f, C)["agree"])
        d = np.zeros(n)
        d[:10] = 1.5
        self.assertTrue(V.agreement(f, f + d, C)["agree"])
        d[10] = 1.5
        self.assertFalse(V.agreement(f, f + d, C)["agree"])
        d[:] = 0
        d[0] = 2.5
        self.assertFalse(V.agreement(f, f + d, C)["agree"])
        self.assertFalse(V.agreement(f, f * 1.006, C)["agree"])


class NoData(unittest.TestCase):
    def test_the_library_cannot_read_a_file(self):
        code = Path(V.__file__).read_text().split('"""', 2)[2]
        self.assertIsNone(re.search(r"\bopen\(|np\.load|read_bytes|read_text|uproot|argparse|__main__", code))


class Declaration(unittest.TestCase):
    def test_the_code_names_the_bound_text(self):
        """A revision of the declaration must bring this code back for review."""
        raw = (ND.parent / V.DECLARATION).read_bytes()
        self.assertEqual(hashlib.sha256(raw).hexdigest(), V.DECLARATION_SHA256)
        text = raw.decode()
        for said in ("`standard_normal((N, 204))`", "`numpy.random.default_rng(20261222)`", "one fewer degree of freedom than the number of filled bins"):
            self.assertIn(said, text)


if __name__ == "__main__":
    unittest.main()
