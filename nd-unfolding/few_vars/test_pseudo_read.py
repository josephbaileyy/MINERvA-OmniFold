#!/usr/bin/env python3
"""Tests of pseudo_read.py on made-up numbers: each formula against a second way to the same number, and the five tests on experiments with correct uncertainties, with too much scatter,
and with an offset beyond C_model.    python3 -B test_pseudo_read.py"""
import dataclasses
import sys
import unittest
from pathlib import Path

import numpy as np
from scipy import special, stats

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(1, str(Path(__file__).resolve().parents[1]))
import pseudo_read as p  # noqa: E402
import s1_assemble as sa  # noqa: E402

SETS = 1500


def tune(seed=1, stat=.03, model=.02):
    """Smooth variations of a smooth spectrum in 205 of 14 x 16 bins."""
    g = np.random.default_rng(seed)
    i, k = np.divmod(np.sort(g.choice(224, 205, replace=False)), 16)
    f = 1e-39 * np.exp(-((i - 5) / 5) ** 2 - ((k - 4) / 6) ** 2) + 1e-41
    smooth = lambda n, a: a * np.array([np.cos(g.uniform(0, .5) * i + g.uniform(0, .4) * k + g.uniform(0, 6)) * g.normal() for _ in range(n)])  # noqa: E731
    bands = {f"b{j}": f * (1 + smooth(n, .012)) for j, n in enumerate([3] + [2] * 36)} | {"Flux": f * (1 + smooth(100, .03))}
    w = g.uniform(.2, 1, 100)
    sums = np.vstack([(i[None] == np.arange(14)[:, None]) * 1., (k[None] == np.arange(16)[:, None]) * 1.])
    return p.Tune(f, bands, w / w.sum(), f * (1 + stat * g.normal(size=(50, 205))), smooth(5, .01), smooth(3, model), sums)


T = tune()
CHANCE = p.ChanceOfCount()
SIM = p.simulate(T, 1, SETS, workers=4)
LIM = p.limits(SIM, CHANCE)


def made_up(rng, wrong=None, t=T):
    return p.one_set(t, rng, wrong=wrong)


class Formulas(unittest.TestCase):
    def test_the_uncertainties(self):
        """With the full matrices, made by version 2's own function for a band."""
        bands = sum(sa.mat_cov(x, T.flux_p if b == "Flux" else None) for b, x in T.bands.items())
        s = np.cov(T.stat, rowvar=False, ddof=1)
        rest = sum(np.outer(x, x) for x in T.lateral * T.centre) + np.outer(.014 * T.centre, .014 * T.centre)
        model = (T.models * T.centre).T @ (T.models * T.centre)
        M = np.vstack([T.sums, np.eye(205)])
        d = lambda C: np.diag(M @ C @ M.T)  # noqa: E731
        for k in (1.0, 1.3):
            P, g, ce, h = T.variances(T.stat, k)
            np.testing.assert_allclose(P, k * k * d(s + bands), rtol=1e-10)
            np.testing.assert_allclose(g, d(s) / d(s + bands), rtol=1e-10)
            np.testing.assert_allclose(ce, k * k * d(s + bands + rest), rtol=1e-10)
            np.testing.assert_allclose(h, d(model) / d(k * k * (s + bands + rest) + model), rtol=1e-10)

    def test_ratio_and_count_by_hand(self):
        rng = np.random.default_rng(3)
        true = T.centre * (1 + .01 * rng.normal(size=(300, 205)))
        got = true + T.centre * .05 * rng.normal(size=true.shape)
        signs, z = rng.choice([-1., 1.], size=(300, 5)), rng.normal(size=300)
        P, _, ce, _ = T.variances(T.stat)
        for scale in (1.0, 1.4):
            r, count, _, _ = p.summary(T, got, true, signs, z, T.stat, scale=scale)
            for b in (0, 13, 14, 29, 30, 100, 234):
                on = np.flatnonzero(T.M[b])
                e, inside = [], 0
                for n in range(300):
                    x = got[n] + scale * sum(signs[n, j] * T.lateral[j] * T.centre for j in range(5))
                    x = x * (1 + scale * .014 * z[n])
                    e.append(sum(got[n, i] - true[n, i] for i in on))
                    inside += abs(sum(x[i] - true[n, i] for i in on)) <= np.sqrt(ce[b] + sum(sum(T.models[m, i] * T.centre[i] for i in on) ** 2 for m in range(3)))
                self.assertAlmostEqual(r[b], sum((np.array(e) - np.mean(e)) ** 2) / 299 / P[b], 9)
                self.assertEqual(count[b], inside)

    def test_the_chance_of_a_ratio(self):
        rng = np.random.default_rng(5)
        a, b = stats.chi2.rvs(299, size=400000, random_state=rng) / 299, stats.chi2.rvs(49, size=400000, random_state=rng) / 49
        for g, r in ((0, 1.1), (.3, 1.2), (.6, .9), (1, 1.3)):
            q = np.mean(a / (1 - g + g * b) >= r)
            self.assertLess(abs(p.chance_of_ratio(r, g) - q), 5 * np.sqrt(q * (1 - q) / 400000))
        np.testing.assert_allclose(p.chance_of_ratio([1.0, 1.3], 0.0), stats.chi2.sf(299 * np.array([1.0, 1.3]), 299), rtol=1e-12)
        np.testing.assert_allclose(p.chance_of_ratio([.8, 1.1, 1.5], 1.0, nodes=150), stats.f.sf([.8, 1.1, 1.5], 299, 49), rtol=1e-6)
        np.testing.assert_allclose(p.chance_of_ratio([[1.4]], .5), p.chance_of_ratio(1.4, .5, nodes=150), rtol=1e-5)

    def test_the_chance_of_a_count(self):
        z = np.linspace(-9, 9, 6001)
        w = stats.norm.pdf(z) / stats.norm.pdf(z).sum()
        for h in (0, .0007, .0123, .05, .21, .63):
            q = stats.norm.cdf((1 - np.sqrt(h) * z) / np.sqrt(1 - h)) - stats.norm.cdf((-1 - np.sqrt(h) * z) / np.sqrt(1 - h))
            for k in (150, 180, 205, 240):
                self.assertAlmostEqual(CHANCE(k, h) / (special.bdtr(k, 300, q) @ w), 1, 2)
        self.assertEqual([int(np.argmax(CHANCE(np.arange(301), h) > .005 / 235)) - 1 for h in (0, .02, .05, .1, .2)], [170, 166, 142, 100, 43])       # tier3-design's own program
        with self.assertRaises(p.Refused):
            CHANCE(200, .99)

    def test_the_error_of_k(self):
        """Against the scatter of k over the simulated sets, for normal errors with the uncertainty's own variance."""
        rng = np.random.default_rng(7)
        t = dataclasses.replace(T, stat=T.centre * (1 + .03 * rng.normal(size=(50, 205))))
        e = rng.normal(size=(300, 205)) * np.sqrt(t.variances(t.stat)[0][30:])
        got = p.error_of_k(t, t.centre + e, np.broadcast_to(t.centre, e.shape), 1.0, repeats=300)
        ks = []
        for i in range(300):
            s = t.centre * (1 + .03 * rng.normal(size=(50, 205)))
            x = rng.normal(size=(300, 205)) * np.sqrt((.03 * t.centre) ** 2 + t.v_band[30:])
            ks.append(np.sqrt(np.mean(np.var(x, axis=0, ddof=1) / (np.var(s, axis=0, ddof=1) + t.v_band[30:]))))
        self.assertLess(abs(got / np.std(ks, ddof=1) - 1), .25)
        few = np.ones(235, bool)
        few[40:] = False
        self.assertGreater(p.error_of_k(t, t.centre + e, np.broadcast_to(t.centre, e.shape), 1.0, few, repeats=300), 2 * got)

        # all bins move together, so the scatter is known: only the experiments' number matters, then only the replicas'
        one, x, y = np.ones(205), rng.normal(size=300), rng.normal(size=50)
        no_bands = {b: np.repeat(t.centre[None], len(v), axis=0) for b, v in t.bands.items()}
        steady = np.where(np.arange(300) % 2, 1., -1.)              # a variance that drawing with replacement hardly changes
        small = dataclasses.replace(t, stat=t.centre * (1 + 1e-6 * np.outer(y, one)))
        large = dataclasses.replace(t, stat=t.centre * (1 + .03 * np.outer(y, one)), bands=no_bands)
        for u, e, kurtosis, n in ((small, np.outer(x, np.sqrt(t.v_band[30:])), stats.kurtosis(x, fisher=False), 300), (large, np.outer(steady, .03 * t.centre), stats.kurtosis(y, fisher=False), 50)):
            k = np.sqrt(np.mean(np.var(e, axis=0, ddof=1) / (np.var(u.stat, axis=0, ddof=1) + u.v_band[30:])))
            got = p.error_of_k(u, u.centre + e, np.broadcast_to(u.centre, e.shape), 1.0)
            self.assertLess(abs(got / k / (.5 * np.sqrt((kurtosis - 1) / n)) - 1), .25)


class Simulation(unittest.TestCase):
    def test_the_sets_are_correct_experiments(self):
        r, count, g, h = SIM
        self.assertLess(np.abs(r.mean(0) / (1 + 2 / 49 * g.mean(0) ** 2) - 1).max(), .02)                   # the error's variance is what the uncertainty says
        self.assertLess(np.abs(count.mean(0) / 300 - .69).max(), .035)
        noise = (g / (1 - g)).std(0) / (g / (1 - g)).mean(0)                                                # each set has replicas of its own: 50 give a variance to 20 %
        self.assertTrue(np.all((.16 < noise) & (noise < .25)))
        s = np.array([np.var(np.random.default_rng(i).normal(size=(50, 50)) @ T.R / 7, axis=0, ddof=1) for i in range(400)]).mean(0)
        np.testing.assert_allclose(s, np.var(T.stat, axis=0, ddof=1), rtol=.05)
        lone = p.simulate(T, 1, 300, workers=1)
        for a, b in zip(lone, p.simulate(T, 1, 300, workers=3)):
            np.testing.assert_array_equal(a, b)                                                             # the number of processes changes nothing
        self.assertFalse(np.array_equal(lone[0], p.simulate(T, 2, 300)[0]))

    def test_one_offset_for_all(self):
        """With C_model alone nearly all of the uncertainty, a set's experiments are nearly all inside or all outside."""
        t = tune(model=.5)
        count = p.simulate(t, 3, 200)[1]
        self.assertGreater(np.mean((count < 30) | (count > 270)), .85)
        self.assertLess(np.mean((SIM[1] < 30) | (SIM[1] > 270)), .02)

    def test_enlarged_sets(self):
        a, b = p.simulate(T, 4, 200), p.simulate(T, 4, 200, k=1.5)
        np.testing.assert_allclose(a[0], b[0], rtol=1e-9)                                                    # all of C_e grows, so the ratios don't change
        np.testing.assert_allclose(a[2], b[2], rtol=1e-12)
        self.assertTrue(np.all(b[3] < a[3]))
        free = p.simulate(tune(model=0), 4, 200), p.simulate(tune(model=0), 4, 200, k=1.5)
        self.assertLess(np.abs(free[0][1] - free[1][1]).max(), 30)
        self.assertLess(abs(free[0][1].mean() - free[1][1].mean()), 1)

    def test_the_draws_of_a_band(self):
        """One variation of each band for each experiment, with its probability."""
        t = dataclasses.replace(T, bands={"b": np.vstack([T.centre * 1.2, T.centre, T.centre]), "Flux": np.vstack([T.centre * 1.1, T.centre])}, flux_p=np.array([.25, .75]), stat=np.tile(T.centre, (50, 1)) + 1e-60)
        rng = np.random.default_rng(1)
        t.lat, t.nrm, t.mod = t.lat * 0, t.nrm * 0, t.mod * 0
        seen = []
        real = p.summary
        p.summary = lambda tt, unfolded, true, *a: seen.append((unfolded - true)[:, 5] / T.centre[5])
        try:
            for _ in range(60):
                p.one_set(t, rng)
        finally:
            p.summary = real
        x, n = np.unique(np.round(np.concatenate(seen) + .2 / 3 + .1 / 4, 6), return_counts=True)
        np.testing.assert_allclose(x, [0, .1, .2, .3])
        np.testing.assert_allclose(n / n.sum(), [2 / 3 * .75, 2 / 3 * .25, .75 / 3, .25 / 3], atol=.015)


class Tests(unittest.TestCase):
    def found(self, wrong, n=60, seed=100):
        got = [p.tests(made_up(np.random.default_rng([seed, i]), wrong), LIM, CHANCE) for i in range(n)]
        return {k: np.mean([g["beyond"][k] for g in got]) for k in p.NAMES}, got

    def test_the_limits(self):
        self.assertEqual(p.limit_of(np.arange(1000.), .005, True), 994)                                      # five are above it
        self.assertEqual(p.limit_of(np.arange(1000.), .005, False), 5)
        self.assertLess(LIM["beyond_any"], .03)
        v = p.values(SIM[0], SIM[1], p.chance_of_ratio(SIM[0], SIM[2]), CHANCE(SIM[1], SIM[3]), LIM["mean_r"])
        for i, n in enumerate(p.NAMES):
            share = np.mean(p.beyond(v[:, i], LIM["limits"][n], p.LARGE[i]))
            self.assertTrue(.003 < share <= .005, (n, share))
        self.assertLess(abs(np.mean(v[:, 3] > LIM["more_inside_than"]) - .025), .002)
        self.assertAlmostEqual(float(np.mean(v[:, 0] ** 2)), 1, 9)                                           # k is divided by the simulated sets' own mean
        fresh = p.simulate(T, 9, 1000, workers=4)
        v = p.values(fresh[0], fresh[1], p.chance_of_ratio(fresh[0], fresh[2]), CHANCE(fresh[1], fresh[3]), LIM["mean_r"])
        self.assertLess(np.mean([[p.beyond(v[:, i], LIM["limits"][n], p.LARGE[i])] for i, n in enumerate(p.NAMES)]), .012)

    def test_correct_uncertainties(self):
        share, got = self.found({})
        self.assertLess(max(share.values()), .06)
        self.assertLess(abs(np.mean([g["k"] for g in got]) - 1), .01)

    def test_too_much_scatter(self):
        share, got = self.found({"scatter": 1.25})
        self.assertGreater(min(share[n] for n in p.NAMES[:3]), .95)
        self.assertLess(abs(np.mean([g["k"] for g in got]) - 1.25), .01)

    def test_an_offset_beyond_the_generators(self):
        share, _ = self.found({"offset": 8.0})
        self.assertGreater(share["coverage, single bins"], .7)
        self.assertLess(max(share[n] for n in p.NAMES[:3]), .06)                                             # an offset isn't scatter

    def test_scatter_in_one_bin(self):
        rng = np.random.default_rng(8)
        r, count, g, h = made_up(rng)
        r = r.copy()
        r[77] *= 2.2
        got = p.tests((r, count, g, h), LIM, CHANCE)
        self.assertEqual((got["beyond"]["scatter, single bins"], got["beyond"]["scatter, spectra"], got["worst_ratio_bin"]), (True, False, 77))
        used = np.ones(235, bool)
        used[77] = False
        lim = p.limits(SIM, CHANCE, used)
        got = p.tests((r, count, g, h), lim, CHANCE, used)
        self.assertFalse(any(got["beyond"].values()))
        self.assertNotEqual(got["worst_ratio_bin"], 77)
        count = count.copy()
        count[90] = 0
        self.assertEqual(p.tests((r, count, g, h), LIM, CHANCE)["lowest_count_bin"], 90)
        used[90] = False
        self.assertNotEqual(p.tests((r, count, g, h), lim, CHANCE, used)["lowest_count_bin"], 90)

    def test_bins_left_out(self):
        used = np.ones(235, bool)
        used[[50, 60, 70]] = False
        lim = p.limits(SIM, CHANCE, used)
        for n in (p.NAMES[1], p.NAMES[2], p.NAMES[4]):
            self.assertEqual(lim["limits"][n], LIM["limits"][n])                                             # made with all bins
        self.assertNotEqual(lim["mean_r"], LIM["mean_r"])
        self.assertAlmostEqual(lim["mean_r"], SIM[0][:, 30:][:, used[30:]].mean(), 12)
        # sets in which just these bins are the worst: the limits of the smallest chances see them, those of k and of the mean count don't
        worst = [x.copy() for x in SIM]
        some = slice(None, None, 10)
        worst[0][some, 50] = np.linspace(3, 4, len(worst[0][some]))
        worst[1][some, 60] = 0
        lim2, full = p.limits(worst, CHANCE, used), p.limits(worst, CHANCE)
        for n in (p.NAMES[2], p.NAMES[4]):
            self.assertEqual(lim2["limits"][n], full["limits"][n])
            self.assertLess(lim2["limits"][n], 1e-3 * LIM["limits"][n])
        for n in (p.NAMES[0], p.NAMES[3]):
            self.assertEqual(lim2["limits"][n], lim["limits"][n])
            self.assertNotEqual(full["limits"][n], lim["limits"][n])
        k = np.sort(np.sqrt(SIM[0][:, 30:][:, used[30:]].mean(1) / lim["mean_r"]))[::-1]
        self.assertAlmostEqual(lim["limits"][p.NAMES[0]], k[int(np.floor(.005 * SETS))], 12)
        one = [x.copy() for x in made_up(np.random.default_rng(1))]
        before = p.tests(one, lim, CHANCE, used)["values"]
        one[0][[50, 60, 70]] = 300
        one[1][[50, 60, 70]] = 0
        self.assertEqual(p.tests(one, lim, CHANCE, used)["values"], before)
        used[3] = False
        with self.assertRaises(p.Refused):
            p.tests(one, lim, CHANCE, used)

    def test_printed_beside(self):
        one = made_up(np.random.default_rng(1))
        got = p.tests(one, LIM, CHANCE)
        np.testing.assert_allclose(got["chance_of_count_new_offset"], stats.binom.cdf(one[1], 300, SIM[1].mean(0) / 300))
        self.assertEqual(got["values"][p.NAMES[4]], got["chance_of_count"].min())
        self.assertEqual(got["limits"], LIM["limits"])
        self.assertFalse(got["more_inside_than_expected"])
        self.assertTrue(p.tests((one[0], np.full(235, 300), *one[2:]), LIM, CHANCE)["more_inside_than_expected"])


class Follows(unittest.TestCase):
    def test_the_enlargement_is_checked(self):
        """Too much scatter by 1.3 at a tune: with k = 1.3 no scatter test is beyond its limit, with 1 all are."""
        sim = p.simulate(T, 11, SETS, k=1.3, workers=4)
        lim = p.limits(sim, CHANCE)
        rng = np.random.default_rng(12)
        t = T
        e = rng.normal(size=(300, len(t.R))) @ t.R / np.sqrt(len(t.R) - 1) + sum(x[rng.choice(len(x), 300, p=t.p[b])] for b, x in t.Z.items())
        x = [t.centre + 1.3 * e, np.broadcast_to(t.centre, e.shape), rng.choice([-1., 1.], size=(300, 5)), rng.normal(size=300), t.stat]
        self.assertTrue(all(p.tests(p.summary(t, *x), LIM, CHANCE)["beyond"][n] for n in p.NAMES[:3]))
        got = p.tests(p.summary(t, *x, k=1.3), lim, CHANCE)
        self.assertFalse(any(got["beyond"][n] for n in p.NAMES[:3]))
        self.assertLess(abs(got["k"] - 1), .05)

    def test_clipping(self):
        ok, no = np.ones(235), {"spectra": .05, "single bins": .02}
        zero = np.zeros(235)
        got = p.clipping(ok, no, zero, ok, ok * 2)
        self.assertEqual((got["left_out"], got["stop"], bool(got["used"].all())), ([], [], True))
        r, s = ok.copy(), zero.copy()
        r[40], r[41], r[42], s[43], s[44] = 1.21, .79, 1.19, -.26, .24
        got = p.clipping(r, no, s, ok, ok * 2)
        self.assertEqual((got["left_out"], got["stop"]), ([40, 41, 43], []))
        np.testing.assert_array_equal(got["ratio"], r)             # printed for every bin, left out or not
        self.assertAlmostEqual(got["mean"]["single bins"]["e^m"], np.exp(np.log([1.21, .79, 1.19]).sum() / 205), 12)             # with the bins that are left out
        self.assertEqual((got["shift_over_C_e"][43], got["shift_over_all"][43]), (-.26, -.13))
        r = ok.copy()
        r[30:40] = 1.3
        self.assertEqual(p.clipping(r, {"spectra": 1, "single bins": 1}, zero, ok, ok)["stop"], [])
        r[40] = 1.3
        self.assertEqual(len(p.clipping(r, {"spectra": 1, "single bins": 1}, zero, ok, ok)["stop"]), 1)
        s[29] = .3
        self.assertIn("a bin of a spectrum is over a limit", p.clipping(ok, no, s, ok, ok)["stop"])
        for part, n in ((slice(0, 30), "spectra"), (slice(30, 235), "single bins")):
            for x in (1.1, .9):
                r = ok.copy()
                r[part] = x
                self.assertEqual(p.clipping(r, no, zero, ok, ok)["stop"], [f"the mean over the {n} is over its limit"])
            # beyond the noise limit: 1.0505 and 0.9495 stop, 1.0495 and 0.9505 (its logarithm is beyond 0.05) don't. Within the noise limit nothing stops
            for x, limit, beyond, stops in ((1.0505, .02, True, True), (.9495, .02, True, True), (1.0495, .02, True, False), (.9505, .02, True, False), (1.1, .2, False, False), (1.001, .02, False, False)):
                r = ok.copy()
                r[part] = x
                got = p.clipping(r, {"spectra": limit, "single bins": limit}, zero, ok, ok)
                self.assertEqual((bool(got["stop"]), got["mean"][n]["stops"], got["mean"][n]["beyond_noise"]), (stops, stops, beyond), (n, x))
                self.assertAlmostEqual(got["mean"][n]["e^m"], x, 12)
                other = got["mean"]["spectra" if n == "single bins" else "single bins"]
                self.assertEqual(other, {"e^m": 1.0, "beyond_noise": False, "stops": False})

    def test_the_row(self):
        def res(*bad, more=False):
            return {"beyond": {n: n in bad for n in p.NAMES}, "more_inside_than_expected": more}
        self.assertEqual(p.outcome({"g18": res(), "ar23": res()})["row"], "A")
        self.assertEqual(p.outcome({"g18": res(), "ar23": res(p.NAMES[4])})["row"], "C")
        got = p.outcome({"g18": res(p.NAMES[3], more=True), "ar23": res(p.NAMES[1])})
        self.assertEqual((got["row"], got["too much scatter"], got["too low"], got["more inside than expected"]), ("B", ["ar23: scatter, spectra"], ["g18: coverage, mean"], ["g18"]))
        self.assertEqual(p.outcome({"g18": res(p.NAMES[0]), "ar23": res()})["row"], "B")
        self.assertEqual(p.enlargements({"g18": 1.2, "ar23": .97}), {"checked_with": {"g18": 1.0, "ar23": 1.2}, "for_C_A": 1.2, "nothing_enlarged": False})
        self.assertTrue(p.enlargements({"g18": .99, "ar23": 1.0})["nothing_enlarged"])

    def test_refusals(self):
        for change in ({"centre": -T.centre}, {"flux_p": T.flux_p * 2}, {"stat": T.stat[:, 1:]}, {"models": T.models * np.nan}, {"sums": T.sums * .5}, {"sums": np.vstack([T.sums[:-1], T.sums[:1] * 0])}):
            with self.assertRaises(p.Refused):
                dataclasses.replace(T, **change)


if __name__ == "__main__":
    unittest.main()
