"""Tests of trace2d.py on made-up results, plus the controls on the committed files. Prints nothing per bin."""
import contextlib
import importlib.util
import io
import json
import os
import unittest
from pathlib import Path

import numpy as np

SRC = Path(os.environ.get("TRACE2D", Path(__file__).resolve().parents[1] / "trace2d.py"))
spec = importlib.util.spec_from_file_location("trace2d", SRC)
T = importlib.util.module_from_spec(spec)
spec.loader.exec_module(T)
PT = np.array([0, .075, .15, .25, .325, .4, .475, .55, .7, .85, 1, 1.25, 1.5, 2.5, 4.5])
PZ = np.array([1.5, 2, 2.5, 3, 3.5, 4, 4.5, 5, 6, 7, 8, 9, 10, 15, 20, 40, 60])
RULE = {"single": 0.4, "block": 0.4}


def world(seed=1):
    """A made-up published result with a correlated covariance and 19 unreported cells."""
    rng = np.random.default_rng(seed)
    pub = np.exp(rng.normal(0, 1, 224)) * 1e-39
    dead = [i * 16 + j for i in range(9, 14) for j in range({9: 1, 10: 2, 11: 3, 12: 5, 13: 8}[i])]
    pub[dead] = 0
    s = 0.05 * pub
    c = np.outer(s, s) * (0.6 + 0.4 * np.eye(224)) + np.outer(0.03 * pub, 0.03 * pub)
    return pub, c, dead


def data(ours, eff, den, fig, pub, cov, eff_in=None):
    """Files' content for a world: R's and off's results are the same."""
    ks = [5, 10, 15]
    n_in = (eff if eff_in is None else eff_in) * den
    u = {"ks": ks, "xsec_N": np.array([ours * 1.01, ours, ours * 0.99]), "in": n_in, "out": eff * den - n_in, "den": den}
    u["xsec"] = u["xsec_N"] * T.ratio(eff * den, n_in)
    return {"off": u, "R": dict(u), "pub": pub, "cov": cov, "pt": PT, "pz": PZ, "fig": fig}


class Chi2AndRegions(unittest.TestCase):
    def setUp(self):
        self.pub, self.cov, self.dead = world()
        self.m = T.Metric(self.cov)

    def test_reported_cells_and_chi2(self):
        self.assertEqual(self.m.n, 205)
        x = np.zeros(224)
        x[100] = self.pub[100] * 0.05
        d = x[self.m.mask]
        self.assertAlmostEqual(self.m.chi2(x), d @ np.linalg.solve(self.m.V * 1e78, d * 1e78), places=6)

    def test_region_names_match_the_numbering(self):
        r = T.regions()
        self.assertEqual(len(r), 31)
        self.assertEqual(list(r["pz15"][:3]), [15, 31, 47])
        self.assertEqual(list(r["pt0"][:3]), [0, 1, 2])
        self.assertEqual(len(r["block"]), 29)

    def test_leaving_cells_out_equals_the_ruler_formula(self):
        x = np.random.default_rng(3).normal(0, 0.05, 224) * self.pub
        P, d = self.m.P, x[self.m.mask]
        for name, g in T.regions().items():
            i = np.flatnonzero(np.isin(self.m.cells, g))
            y = (P @ d)[i]
            want = y @ np.linalg.solve(P[np.ix_(i, i)], y)
            got = self.m.chi2(x) - self.m.without(x, g)
            self.assertGreaterEqual(got, -1e-9)
            self.assertAlmostEqual(got, want, delta=1e-6 * self.m.chi2(x), msg=name)

    def test_terms_add_up(self):
        x = np.random.default_rng(4).normal(0, 0.05, 224) * self.pub
        self.assertAlmostEqual(self.m.terms(x).sum(), self.m.chi2(x), places=6)

    def test_the_ruler_is_a_brute_force_quantile(self):
        got = T.ruler(self.m, T.regions(), draws=60, seed=7)
        rng = np.random.default_rng(7)
        s = np.sqrt(np.diag(self.m.V))
        z = rng.standard_normal((60, 205)) @ np.linalg.cholesky(self.m.V / np.outer(s, s)).T * s
        best, block = [], []
        for v in z:
            x = np.zeros(224)
            x[self.m.mask] = v
            t = self.m.chi2(x)
            f = {k: 1 - self.m.without(x, g) / t for k, g in T.regions().items()}
            block.append(f.pop("block"))
            best.append(max(f.values()))
        self.assertAlmostEqual(got["single"], np.quantile(best, 0.99), places=5)
        self.assertAlmostEqual(got["block"], np.quantile(block, 0.99), places=5)


class Where(unittest.TestCase):
    def setUp(self):
        self.pub, self.cov, _ = world()
        self.m = T.Metric(self.cov)

    def test_a_planted_column_is_found(self):
        x = np.random.default_rng(5).normal(0, 0.002, 224) * self.pub
        x[15::16] += 0.2 * self.pub[15::16] * np.where(np.arange(14) % 2, 1, -1)
        r = T.where(self.m, x, RULE)
        self.assertEqual(r["reading"], "CARRIED")
        self.assertEqual(r["carries"], ["pz15", "block"])

    def test_a_planted_row_is_found(self):
        x = np.random.default_rng(5).normal(0, 0.002, 224) * self.pub
        x[48:64] += 0.2 * self.pub[48:64] * np.where(np.arange(16) % 2, 1, -1)
        self.assertEqual(T.where(self.m, x, RULE)["carries"], ["pt3"])

    def test_noise_everywhere_is_spread_out(self):
        x = np.random.default_rng(6).normal(0, 0.05, 224) * self.pub
        self.assertEqual(T.where(self.m, x, RULE)["reading"], "SPREAD OUT")

    def test_both_limits_are_needed_and_the_block_has_its_own(self):
        x = np.random.default_rng(5).normal(0, 0.002, 224) * self.pub
        x[15::16] += 0.2 * self.pub[15::16] * np.where(np.arange(14) % 2, 1, -1)
        self.assertEqual(T.where(self.m, x, {"single": 1.0, "block": 0.4})["carries"], ["block"])
        self.assertEqual(T.where(self.m, x, {"single": 0.4, "block": 1.0})["carries"], ["pz15"])
        y = np.random.default_rng(6).normal(0, 0.05, 224) * self.pub
        self.assertEqual(T.where(self.m, y, {"single": 0.0, "block": 0.0})["carries"], [])


class Checks(unittest.TestCase):
    def setUp(self):
        self.pub, self.cov, self.dead = world()
        self.m = T.Metric(self.cov)
        self.fig = np.random.default_rng(8).uniform(0.6, 0.95, 224)
        self.fig[self.dead] = 0

    def test_reading_edges(self):
        for new, want in ((0.5, "REMOVES IT"), (0.501, "PART"), (0.9, "PART"), (0.901, "NO"), (1.1, "NO"), (1.101, "WORSE")):
            self.assertEqual(T.reading(new, 1.0), want)

    def test_e_removes_a_wrong_efficiency(self):
        eff = self.fig * np.where(np.arange(224) % 3 == 0, 0.8, 1.1)
        ours = self.pub * T.ratio(self.fig, eff)
        r = T.check_e(self.m, ours, eff, self.fig, self.pub, sets=50)
        self.assertLess(r["chi2_after"], 1e-9 * r["chi2_before"])
        self.assertEqual(r["reading"], "REMOVES IT")

    def test_e_is_unclear_when_random_errors_change_the_reading_but_shifts_do_not(self):
        rng = np.random.default_rng(9)
        s = 0.002 * np.where(self.pub > 0, self.pub, 1e-39)
        cov = np.outer(s, s) * (0.02 * np.eye(224)) + np.outer(0.05 * self.pub, 0.05 * self.pub)
        cov[self.dead, :] = cov[:, self.dead] = 0
        m = T.Metric(cov)
        eff = self.fig * (1 + rng.normal(0, 0.0021, 224))
        ours = self.pub * T.ratio(self.fig, eff)
        r = T.check_e(m, ours, eff, self.fig, self.pub, sets=200)
        self.assertEqual(r["central_reading"], "REMOVES IT")
        self.assertLess(r["random_sets_same_reading"], 0.95)
        self.assertEqual(T.reading(r["all_up"], r["chi2_before"]), "REMOVES IT")
        self.assertEqual(r["reading"], "UNCLEAR")

    def test_e_is_unclear_when_a_common_shift_changes_the_reading_but_random_errors_do_not(self):
        m = T.Metric(np.diag((0.02 * self.pub) ** 2))
        eff = self.fig * (1 + 0.0037 * np.where(np.arange(224) % 2, 1, -1))
        r = T.check_e(m, self.pub * T.ratio(self.fig, eff), eff, self.fig, self.pub, sets=200)
        self.assertEqual((r["central_reading"], r["random_sets_same_reading"]), ("REMOVES IT", 1.0))
        self.assertEqual({T.reading(r[k], r["chi2_before"]) for k in ("all_up", "all_down")} - {"PART", "NO"}, set())
        self.assertEqual(r["reading"], "UNCLEAR")

    def test_e_random_errors_are_uniform_independent_and_repeatable(self):
        seen, real = [], T.swap_eff

        def spy(o, e, f):
            seen.append(np.array(f))
            return real(o, e, f)
        T.swap_eff = spy
        try:
            a = T.check_e(self.m, self.pub * 1.01, self.fig, self.fig, self.pub, sets=300)
        finally:
            T.swap_eff = real
        self.assertEqual(a, T.check_e(self.m, self.pub * 1.01, self.fig, self.fig, self.pub, sets=300))
        e = np.array(seen[1:301]) - self.fig
        self.assertLessEqual(np.abs(e).max(), 0.0025)
        self.assertGreater(np.abs(e).max(), 0.00249)
        self.assertAlmostEqual(e.std(), 0.0025 / 3 ** 0.5, delta=2e-5)
        self.assertLess(abs(np.corrcoef(e[:, 20], e[:, 21])[0, 1]), 0.25)
        self.assertTrue(np.allclose(seen[301] - self.fig, 0.0025) and np.allclose(seen[302] - self.fig, -0.0025))

    def test_e_stops_on_a_blank_reported_cell(self):
        self.fig[self.m.cells[7]] = 0
        with self.assertRaises(SystemExit):
            T.check_e(self.m, self.pub, np.ones(224), self.fig, self.pub, sets=1)

    def test_s_uses_the_ratio_of_the_totals(self):
        area = np.outer(np.diff(PT), np.diff(PZ)).ravel()
        r = T.check_s(self.m, self.pub * 1.07, self.pub, area)
        self.assertAlmostEqual(r["factor"], 1 / 1.07, places=12)
        self.assertEqual(r["reading"], "REMOVES IT")
        ours = self.pub * np.random.default_rng(2).normal(1, 0.05, 224)
        r = T.check_s(self.m, ours, self.pub, area)
        self.assertAlmostEqual(r["factor"], (area * self.pub).sum() / (area * ours).sum(), places=12)
        for f in (0.999, 1.001):
            self.assertLess(r["free_factor_chi2"], self.m.chi2(f * r["free_factor"] * ours - self.pub))


class Whole(unittest.TestCase):
    def test_a_wrong_efficiency_in_one_column_is_found_and_removed(self):
        pub, cov, dead = world()
        fig = np.random.default_rng(8).uniform(0.6, 0.95, 224)
        fig[dead] = 0
        eff = fig.copy()
        eff[15::16] *= np.where(np.arange(14) % 2, 0.8, 1.1)
        ours, den = pub * T.ratio(fig, eff), np.full(224, 1000.0)
        d = data(ours, eff, den, fig, pub, cov, eff_in=0.9 * eff)
        m = T.Metric(cov)
        r = T.everything(d, m, draws=2000, sets=100)
        self.assertEqual(r["answer"]["where"], "CARRIED")
        self.assertIn("pz15", r["answer"]["regions"])
        self.assertEqual((r["answer"]["E"], r["answer"]["removed_by"]), ("REMOVES IT", ["E"]))
        self.assertEqual(r["E"]["R"]["central_reading"], "REMOVES IT")
        b = r["B19"][4]
        self.assertAlmostEqual(b["R_anywhere"], eff[4 * 16 + 15])
        self.assertAlmostEqual(b["R_in"], 0.9 * eff[4 * 16 + 15])
        self.assertAlmostEqual(b["fig5"], fig[4 * 16 + 15])
        self.assertAlmostEqual(r["ratio_to_published"]["RN"][79], ours[79] / pub[79])
        json.dumps(r)


class Files(unittest.TestCase):
    def run_main(self, *a):
        o = io.StringIO()
        with contextlib.redirect_stdout(o), contextlib.redirect_stderr(io.StringIO()):
            rc = T.main(list(a))
        return rc, json.loads(o.getvalue())

    @unittest.skipUnless(all(Path(p).is_file() for p, _ in T.PINS.values()), "committed inputs are not in this tree")
    def test_the_four_known_totals_and_nothing_per_bin(self):
        rc, r = self.run_main("--controls")
        self.assertEqual(rc, 0, r)
        self.assertEqual(set(r), {"schema", "controls", "controls_pass"})
        self.assertAlmostEqual(r["controls"]["RN"]["chi2_per_cell"], 0.20530466618808263, places=10)

    @unittest.skipUnless(all(Path(p).is_file() for p, _ in T.PINS.values()), "committed inputs are not in this tree")
    def test_a_failed_control_prints_nothing_per_bin(self):
        old = dict(T.KNOWN)
        for k in old:
            T.KNOWN[k] = old[k] * (1 + 1e-8)
            try:
                rc, r = self.run_main()
            finally:
                T.KNOWN[k] = old[k]
            self.assertEqual((rc, set(r)), (8, {"schema", "controls", "controls_pass"}))

    def test_a_changed_input_is_refused(self):
        import tempfile
        with tempfile.TemporaryDirectory() as t:
            for k in T.PINS:
                pins = dict(T.PINS)
                bad = Path(t) / k
                bad.write_bytes(b"x")
                pins[k] = (bad, pins[k][1])
                with self.assertRaises(SystemExit) as e, contextlib.redirect_stderr(io.StringIO()):
                    T.load(pins)
                self.assertEqual(e.exception.code, 7)


if __name__ == "__main__":
    unittest.main()
