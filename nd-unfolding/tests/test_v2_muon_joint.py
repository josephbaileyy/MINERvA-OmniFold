"""The arithmetic of the muon-bins plan, on made-up numbers."""
import math
import sys
import unittest
import unittest.mock
from pathlib import Path

import numpy as np
from scipy import stats

ND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ND))
import v2_covcmp as v  # noqa: E402
import v2_muon_joint as J  # noqa: E402


def matrix(k, seed=1):
    A = np.random.default_rng(seed).normal(size=(k, 2 * k))
    s = np.geomspace(1e-42, 1e-38, k)                          # cross sections: a wide range of sizes
    return (A @ A.T / (2 * k) + 0.1) * np.outer(s, s)


class PartA(unittest.TestCase):
    def setUp(self):
        self.C = matrix(30)
        self.L = np.linalg.cholesky(self.C / 1e-76) * 1e-38
        self.E = np.random.default_rng(2).normal(size=(300, 30)) @ self.L.T + 0.7 * np.sqrt(np.diag(self.C))

    def test_the_split_is_exact_and_matches_plain_sums(self):
        a = J.split(self.E, self.C)
        unit = np.sqrt(np.diag(self.C))
        inv = np.linalg.inv(self.C / np.outer(unit, unit))
        x = self.E / unit
        chi2 = np.array([e @ inv @ e for e in x])
        self.assertAlmostEqual(a["average_chi2"], chi2.mean(), delta=1e-9 * chi2.mean())
        self.assertAlmostEqual(a["S"] + a["B"], chi2.mean(), delta=1e-9 * chi2.mean())
        scatter = np.trace(inv @ np.cov(x.T, ddof=1))
        self.assertAlmostEqual(a["S"], scatter, delta=1e-9 * scatter)
        m = x.mean(0)
        self.assertAlmostEqual(a["B"], m @ inv @ m - scatter / 300, delta=1e-9 * chi2.mean())
        self.assertAlmostEqual(a["B_from_halves"], x[:150].mean(0) @ inv @ x[150:].mean(0), delta=1e-9 * chi2.mean())
        cut = stats.chi2.ppf(math.erf(1 / math.sqrt(2)), 30)
        self.assertEqual(a["covered"], int((chi2 <= cut).sum()))
        away = [x[i] - np.delete(x, i, axis=0).mean(0) for i in range(300)]
        self.assertEqual(a["covered_without_the_others_average"], sum(e @ inv @ e <= cut for e in away))
        self.assertAlmostEqual(a["expected_with_the_shift_alone"], 300 * stats.ncx2.cdf(cut, 30, a["B"]), places=9)
        self.assertEqual([(g["from"], g["to"]) for g in a["groups"]], [(1, 16), (17, 30)])
        for k in "SB":
            self.assertAlmostEqual(sum(g[k] for g in a["groups"]), a[k], delta=1e-9 * chi2.mean())
        b = np.sort(a["m"] ** 2 - a["v"] / 300)[::-1]
        n = a["directions_with_half_of_B"]
        self.assertTrue(b[:n].sum() >= a["B"] / 2 > b[:n - 1].sum())

    def test_when_the_split_is_uncertain(self):
        """The two halves of the pseudo-experiments shifted by different amounts, the same on average."""
        noise = self.E - self.E.mean(0)
        for one, two, want in ((1.0, 1.0, "certain"), (1.3, 0.7, "certain"), (1.6, 0.4, "uncertain"), (2.0, 0.0, "uncertain")):
            m = 3 * np.sqrt(np.diag(self.C)) * np.where(np.arange(300) < 150, one, two)[:, None]
            a = J.split(noise + m, self.C)
            self.assertEqual(a["split_is"], want, (one, two, a["B"], a["B_from_halves"]))

    def test_a_shift_without_noise(self):
        a, d = J.split(self.E, self.C), 0.3 * np.sqrt(np.diag(self.C)) * np.linspace(-1, 1, 30)
        s = np.sqrt(np.diag(self.C))
        want = (d / s) @ np.linalg.solve(self.C / np.outer(s, s), d / s)
        self.assertAlmostEqual(J.shift_of(d, a), want, delta=1e-10 * want)

    def test_the_words(self):
        for S, B, want in ((205, 0, "no excess"), (205, 300, "mostly a shift"), (505, 0, "mostly scatter"), (355, 150, "both"), (305, 200, "mostly a shift"),
                           (305.1, 199.9, "both"), (405, 100, "mostly scatter"), (404.9, 100.1, "both")):
            self.assertEqual(J.word(S, B, 205, 300), want, (S, B))
        self.assertEqual(J.verdict_a({"g18": {"word": "both"}, "ar23": {"word": "both"}}), "both")
        self.assertEqual(J.verdict_a({"g18": {"word": "both"}, "ar23": {"word": "mostly scatter"}}), "g18: both; ar23: mostly scatter")

    def test_the_largest_directions(self):
        cells = np.arange(40, 70)
        out = J.largest(J.split(self.E, self.C), cells)
        self.assertEqual(len(out), 5)
        self.assertTrue(all(abs(out[i]["m"]) >= abs(out[i + 1]["m"]) for i in range(4)))
        for d in out:
            self.assertEqual((len(d["by_pt_row"]), len(d["by_pz_column"])), v.MUON)
            for k in ("by_pt_row", "by_pz_column"):
                self.assertAlmostEqual(d[k].sum(), 1, places=12)
            self.assertFalse(d["by_pt_row"][[0, 1, 5]].any())

    def test_angle(self):
        self.assertAlmostEqual(J.angle(np.array([1.0, 0]), np.array([0, 2.0])), 90)
        self.assertAlmostEqual(J.angle(np.array([1.0, 1]), np.array([2.0, 2])), 0, places=5)


class Scaling(unittest.TestCase):
    def test_added_scales_each_direction(self):
        C = matrix(16, 3)
        D = J.added(C)
        lam, U = np.linalg.eigh(C / 1e-76)
        phi = np.concatenate([np.full(8, 2.977418559678081), np.full(4, 1.29239214321498), np.full(4, 1.0912132646494956)])      # rising eigenvalues
        want = (U * lam * (phi - 1)) @ U.T * 1e-76
        self.assertLess(np.abs(D - want).max(), 1e-12 * np.abs(want).max())
        with self.assertRaisesRegex(v.Stop, "not positive"):
            J.added(np.ones((16, 16)))

    def test_shares_and_control4(self):
        rng = np.random.default_rng(4)
        inside, D = rng.uniform(size=(30, 16)), J.added(matrix(16, 3))
        whole = inside.sum(0)
        W = J.shares(inside, whole)
        self.assertLess(J.control4(D, J.shares(np.diag(whole), whole), {"x": W}), 1e-12)
        one = np.ones(30)
        self.assertAlmostEqual(one @ W @ D @ W.T @ one / D.sum(), 1, places=10)      # finer bins don't change their sum
        for bad in ((J.shares(np.diag(whole) * 1.001, whole), {}), (np.eye(16), {"x": W * 0.999})):
            with self.assertRaisesRegex(v.Stop, "control 4"):
                J.control4(D, *bad)


class PartB(unittest.TestCase):
    def test_the_limit_is_the_plans(self):
        p = math.erf(1 / math.sqrt(2))
        self.assertLess(stats.binom.cdf(J.STILL_LOW, 300, p), 0.025)
        self.assertGreaterEqual(stats.binom.cdf(J.STILL_LOW + 1, 300, p), 0.025)
        for a, b, want in ((188, 300, "still too rarely"), (300, 188, "still too rarely"), (189, 189, "often enough (generous test)")):
            self.assertEqual(J.verdict_b({"g18": a, "ar23": b}), want)

    def test_each_term_counts_once(self):
        C, X = matrix(20, 5), np.geomspace(1e-41, 1e-37, 20)
        rng = np.random.default_rng(6)
        T = {k: 0.02 * (i + 1) * np.outer(d, d) for i, (k, d) in enumerate((k, rng.normal(size=20)) for k in ("scaling", "response", "periods"))}
        E = rng.normal(size=(300, 20)) * np.sqrt(np.diag(C))
        out = J.with_terms(E, C, X, T["scaling"] * np.outer(X, X), T["response"], T["periods"])
        cut = stats.chi2.ppf(math.erf(1 / math.sqrt(2)), 20)

        def count(M):
            s = np.sqrt(np.diag(M))
            inv = np.linalg.inv(M / np.outer(s, s))
            return sum(e @ inv @ e <= cut for e in E / s)
        x = np.outer(X, X)
        self.assertEqual(out["none"], count(C))
        for k in T:
            self.assertEqual(out[k], count(C + T[k] * x), k)
        self.assertEqual(out["all"], count(C + sum(T.values()) * x))
        self.assertGreater(len({out[k] for k in ("none", "all", *T)}), 2)


class PartC(unittest.TestCase):
    def test_the_limits_are_the_plans(self):
        self.assertEqual({f: round(J.limit(f), 3) for f in J.FAMILIES}, {"muon": 1.152, "single": 1.125, "pairs": 1.143})

    def test_the_variances(self):
        rng = np.random.default_rng(7)
        w, flux, other, R = rng.uniform(1, 2, 5), rng.normal(size=(5, 3)), rng.normal(size=(2, 3)), rng.normal(size=(40, 3))
        got = J.drawn_variance({v.s1.FLUX: flux, "MaRES": other}, w, R)
        for b in range(3):
            m = sum(w * flux[:, b]) / sum(w)
            want = sum(w * (flux[:, b] - m) ** 2) / sum(w) + ((other[0, b] - other[1, b]) / 2) ** 2 + R[:, b].var(ddof=1)
            self.assertAlmostEqual(got[b], want, places=12)
        X, T = rng.normal(size=(8, 3)), rng.normal(size=(8, 3))
        np.testing.assert_allclose(J.scatter(X, T), [(X - T)[:, b].var(ddof=1) for b in range(3)])

    def test_sharing_and_the_sentences_facts(self):
        W, D0 = np.zeros((3, 16)), np.eye(16)
        W[0, 0], W[1, 1], W[2, 2:4] = 1, 0.5, 0.5
        r = J.sharing(np.array([2.0, 1.25 * 1.2 ** 2, 1.5]), np.ones(3), W, D0, "single")
        np.testing.assert_allclose(r["with_scaling"], [1, 1.2, 1])
        np.testing.assert_allclose(r["without_scaling"], np.sqrt([2, 1.8, 1.5]))
        self.assertEqual(r["larger"].tolist(), [False, True, False])
        none = {**r, "larger": np.zeros(3, bool)}
        f = J.verdict_c({"g18": {"w": none}, "ar23": {"w": r}}, {"w": [0, 4, 5]})
        self.assertEqual((f["n"], f["of"], f["which"], f["result"]), (1, 3, {"w 4": ["ar23"]}, "some bins larger"))
        self.assertAlmostEqual(f["largest_excess"], 0.2)
        f = J.verdict_c({"g18": {"w": none}, "ar23": {"w": none}}, {"w": [0, 4, 5]})
        self.assertEqual((f["n"], f["largest_excess"], f["result"]), (0, None, "no bin larger"))

    def test_in_the_cells(self):
        W, D0 = np.full((4, 16), 0.25), np.diag(np.arange(1, 17.0))
        drawn, d16 = np.full((4, 16), 0.5), np.full(16, 4.0)
        seen, s16 = np.full((4, 16), 0.75), np.full(16, 6.0)
        out = J.in_the_cells(seen, drawn, s16, d16, W, D0)
        self.assertEqual(out[3], {"cell": 3, "whole": {"added": 1.0, "seen": 0.5}, "sum_of_its_muon_bins": {"added": 0.5, "seen": 0.5}})


class Control5(unittest.TestCase):
    def test_it_passes_and_can_fail(self):
        self.assertTrue(J.control5()["pass"])
        for name, bad in (("word", lambda *a: "both"), ("limit", lambda f: 0.5), ("limit", lambda f: 9.0)):
            with unittest.mock.patch.object(J, name, bad), self.assertRaisesRegex(v.Stop, "control 5"):
                J.control5()


if __name__ == "__main__":
    unittest.main()
