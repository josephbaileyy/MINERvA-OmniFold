"""Made-up arrays only; no file is read."""
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import v2_covcmp as v  # noqa: E402
import v2_hadronic_cov as h  # noqa: E402
from v2_covcmp import Stop  # noqa: E402


class Sums(unittest.TestCase):
    def setUp(self):
        self.u = np.random.default_rng(3).random(v.SHAPE)

    def test_sizes_and_consistency(self):
        p = h.project(self.u)
        self.assertEqual({k: x.size for k, x in p.items()}, h.N_BINS)
        self.assertLess(h.check_sums(p), 1e-12)

    def test_against_a_plain_loop(self):
        p, w = h.project(self.u), (self.u.ravel() * v.VOLUME).reshape(v.SHAPE)
        for i in range(7):
            self.assertAlmostEqual(p["eavail"][i] / w[:, :, i].sum(), 1, 12)
            for j in range(6):
                self.assertAlmostEqual(p["eavail_w"][6 * i + j] / w[:, :, i, :, j].sum(), 1, 12)
            for j in range(7):
                self.assertAlmostEqual(p["eavail_q3"][7 * i + j] / w[:, :, i, j].sum(), 1, 12)

    def test_a_moved_bin_is_found(self):
        p = h.project(self.u)
        p["eavail_q3"][[3, 11]] = p["eavail_q3"][[11, 3]]
        with self.assertRaises(Stop):
            h.check_sums(p)


class Bins(unittest.TestCase):
    def test_empty_bins(self):
        ne, nq, nw = h.HADRONIC
        cells = np.array([[e, q, w] for e in range(ne) for q in range(nq) for w in range(nw) if not (e == 6 and q < 2)])
        fi = np.ravel_multi_index(cells.T, h.HADRONIC) + ne * nq * nw * 5
        got = h.empty_bins(np.concatenate([fi, [-1, -1]]))
        self.assertEqual(got, {"eavail": [], "q3": [], "w": [], "eavail_q3": [42, 43], "eavail_w": []})

    def test_index_order_is_the_histograms(self):
        shape = (*v.MUON, *h.HADRONIC)
        fi = np.array([np.ravel_multi_index((2, 3, 4, 5, 1), shape)])
        full = {s: set(range(h.N_BINS[s])) - set(x) for s, x in h.empty_bins(fi).items()}
        self.assertEqual(full, {"eavail": {4}, "q3": {5}, "w": {1}, "eavail_q3": {33}, "eavail_w": {25}})

    def test_index_outside(self):
        for bad in ([-2], [14 * 16 * 294], [0.0]):
            with self.assertRaises(Stop):
                h.empty_bins(np.array(bad))

    def test_tested(self):
        c = np.ones((3, 6))
        c[1, 2], c[2, 4], c[:, 0] = 0, -1, 0
        t = h.tested("w", [0], c)
        self.assertEqual((t["use"].tolist(), t["empty"], t["not_evaluated"], t["listed_but_filled"], t["joint_allowed"]),
                         ([False, True, False, True, False, True], [0], [2, 4], [], False))
        t = h.tested("w", [0, 1], np.ones((3, 6)))
        self.assertEqual((t["listed_but_filled"], t["joint_allowed"]), ([0, 1], True))


class Limits(unittest.TestCase):
    def test_the_declared_counts(self):
        five, three = h.family_limits(5), h.family_limits(3)
        t = 0.6827
        self.assertEqual([h.low_count(t, five["bins"][s]) for s in h.SPECTRA], [179, 179, 179, 175, 175])
        self.assertEqual((h.low_count(t, five["joint"]), h.low_count(t, three["joint"])), (183, 184))


class Verdicts(unittest.TestCase):
    """The rule at its edge: a count equal to the largest low count is low, one more is not. One tune is enough."""

    def judge(self, bins=0, joint=0, tune="ar23", drop=None):
        limits, covered, used = h.family_limits(5), {}, {}
        use = {s: np.ones(k, bool) for s, k in h.N_BINS.items()}
        if drop is not None:
            use["eavail_q3"][drop] = False
        for t in v.TUNES:
            covered[t], used[t] = {}, {}
            for s in h.SPECTRA:
                n = int(use[s].sum())
                edge = 179 if s in h.SINGLE else 175
                c = np.full(n, 250)
                if t == tune:
                    c[1] = edge + bins
                covered[t][s] = {"bins": c, "joint": 183 + joint if t == tune else 250}
                used[t][s] = {"bins": np.full(n, 0.6827), "joint": 0.6827}
        return h.verdicts(covered, used, use, limits)

    def test_the_edge(self):
        for tune in v.TUNES:
            for s, x in self.judge(tune=tune).items():
                self.assertEqual((x["low_bins"], x["joint"], x["tunes"][tune]["low_joint"]), ([1], "low", 183), s)
            for s, x in self.judge(bins=1, joint=1, tune=tune).items():
                self.assertEqual((x["low_bins"], x["joint"]), ([], "not low"), s)

    def test_low_bins_have_the_spectrums_own_numbers(self):
        self.assertEqual(self.judge(drop=0)["eavail_q3"]["low_bins"], [2])

    def test_a_joint_test_at_one_tune_only_stops(self):
        one = {t: {s: {"bins": np.full(k, 250), "joint": None if t == "g18" else 250} for s, k in h.N_BINS.items()} for t in v.TUNES}
        used = {t: {s: {"bins": np.full(k, 0.6827), "joint": None if t == "g18" else 0.6827} for s, k in h.N_BINS.items()} for t in v.TUNES}
        with self.assertRaises(Stop):
            h.verdicts(one, used, {s: np.ones(k, bool) for s, k in h.N_BINS.items()}, h.family_limits(5))


if __name__ == "__main__":
    unittest.main()
