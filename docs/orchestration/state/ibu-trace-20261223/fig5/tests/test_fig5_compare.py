"""Tests of fig5_compare.py on made-up efficiencies, plus --check on the committed files. Prints no efficiency."""
import contextlib
import importlib.util
import io
import json
import os
import unittest
from pathlib import Path

import numpy as np

SRC = Path(os.environ.get("FIG5", Path(__file__).resolve().parents[1] / "fig5_compare.py"))
spec = importlib.util.spec_from_file_location("fig5_compare", SRC)
F = importlib.util.module_from_spec(spec)
spec.loader.exec_module(F)
PT = np.array([0, .075, .15, .25, .325, .4, .475, .55, .7, .85, 1, 1.25, 1.5, 2.5, 4.5])
PZ = np.array([1.5, 2, 2.5, 3, 3.5, 4, 4.5, 5, 6, 7, 8, 9, 10, 15, 20, 40, 60])
REPORTED = np.ones(224, bool)
REPORTED[[i * 16 + j for i in range(9, 14) for j in range({9: 1, 10: 2, 11: 3, 12: 5, 13: 8}[i])]] = False
COL = np.arange(224) % 16


def world(r=0.03, n=0.02, fig="both"):
    """Our numbers: 0.6 + bin / 1000 now, R adds r and N adds n (numbers or arrays). Fig. 5 is one of the countings."""
    den = np.linspace(1000, 3000, 224)
    base, r, n = 0.6 + np.arange(224) / 1000, np.broadcast_to(r, 224), np.broadcast_to(n, 224)
    e = {"neither": base, "R": base + r, "N": base + n, "both": base + r + n}
    f = e[fig].copy() if isinstance(fig, str) else fig
    f = np.where(REPORTED, f, 0)
    return {"off": {"in": base * den, "out": n * den, "den": den}, "R": {"in": (base + r) * den, "out": n * den, "den": den},
            "fig": f, "pt": PT, "pz": PZ}, e


class Compare(unittest.TestCase):
    def go(self, **k):
        return F.compare(world(**k)[0], REPORTED)

    def test_each_counting_is_recognised_when_it_is_the_papers(self):
        for name in ("neither", "R", "N", "both"):
            r = self.go(fig=name)
            self.assertEqual({k: v["verdict"] for k, v in r["countings"].items()},
                             {k: "AGREES" if k == name else "DOESN'T AGREE" for k in ("neither", "R", "N", "both")})

    def test_the_four_efficiencies_and_the_bin_list(self):
        d, e = world()
        got = F.countings(d)
        for k in e:
            np.testing.assert_allclose(got[k], e[k], rtol=1e-12)
        rows = F.compare(d, REPORTED)["bins"]
        self.assertEqual(len(rows), 205)
        b = rows[40]
        self.assertEqual((b["pt_row"] * 16 + b["pz_column"], b["pz_column"]), (b["bin"], 8))
        self.assertAlmostEqual(b["N"], e["N"][b["bin"]])

    def test_n_and_r_are_tested_against_the_right_partner(self):
        for fig, by_r, by_n, n, r in (("both", 0.03, 0.02, "SUPPORTED", "SUPPORTED"), ("R", 0.06, 0.02, "AGAINST", "SUPPORTED"),
                                      ("N", 0.02, 0.06, "SUPPORTED", "AGAINST"), ("R", 0.03, 0.02, "AGAINST", "AGAINST")):
            x = self.go(fig=fig, r=by_r, n=by_n)
            self.assertEqual((x["test_N"]["reading"], x["test_R"]["reading"]), (n, r), fig)
            self.assertEqual(x["test_N"]["telling_bins"], 191)

    def test_telling_bins_come_from_our_numbers_and_need_ten(self):
        i = np.flatnonzero(REPORTED & (COL != 15))
        for k, want in ((9, "NOT DECIDABLE"), (10, "SUPPORTED")):
            n = np.full(224, 0.0074)
            n[i[:k]] = 0.0076
            t = self.go(n=n)["test_N"]
            self.assertEqual((t["telling_bins"], t["reading"]), (k, want))

    def test_the_shares_of_the_telling_bins(self):
        i = np.flatnonzero(REPORTED & (COL != 15))[:20]
        n = np.zeros(224)
        n[i] = 0.02
        for wrong, want in ((2, "SUPPORTED"), (3, "NOT DECIDABLE"), (9, "NOT DECIDABLE"), (10, "AGAINST"), (20, "AGAINST")):
            e = world(n=n)[1]
            fig = e["both"].copy()
            fig[i[:wrong]] = e["R"][i[:wrong]]
            t = self.go(n=n, fig=fig)["test_N"]
            self.assertEqual((t["reading"], t["closer_to_both"], t["not_closer"]), (want, 20 - wrong, [int(b) for b in i[:wrong]]))

    def test_the_40_60_column_gives_no_verdict(self):
        e = world()[1]
        x = self.go(fig=np.where(COL == 15, 0.1, e["both"]))
        self.assertEqual((x["verdict_bins"], x["countings"]["both"]["verdict"]), (191, "AGREES"))
        self.assertEqual((x["column_40_60"]["both"]["bins"], x["column_40_60"]["both"]["share"]["0.0075"]), (14, 0.0))
        self.assertNotIn("verdict", x["column_40_60"]["both"])
        self.assertTrue(all(b % 16 != 15 for b in x["test_N"]["not_closer"]))

    def test_share_mean_and_the_two_other_limits(self):
        e, i = world()[1]["both"], np.flatnonzero(REPORTED & (COL != 15))
        s = np.where(np.arange(224) % 2, 1, -1)

        def fig(k, size, shift=0.0):
            g = e + shift
            g[i[:k]] += size * s[i[:k]]
            return g
        for k, size, want in ((19, 0.03, "AGREES"), (20, 0.03, "DOESN'T AGREE"), (191, 0.0045, "AGREES"), (191, 0.007, "NOT DECIDABLE"),
                              (191, 0.009, "NOT DECIDABLE"), (191, 0.011, "DOESN'T AGREE")):
            self.assertEqual(self.go(fig=fig(k, size))["countings"]["both"]["verdict"], want, (k, size))
        self.assertEqual(self.go(fig=fig(0, 0, 0.0049))["countings"]["both"]["verdict"], "AGREES")

    def test_the_mean_is_signed_and_weighted_with_the_areas(self):
        e, i = world()[1]["both"], np.flatnonzero(REPORTED & (COL != 15))
        area = np.outer(np.diff(PT), np.diff(PZ)).ravel()
        big = 13 * 16 + 14
        g = e.copy()
        g[big] -= 0.03
        c = self.go(fig=g)["countings"]["both"]
        self.assertAlmostEqual(c["mean"], 0.03 * area[big] / area[i].sum(), places=12)
        self.assertGreater(c["mean"], 0.005)
        self.assertEqual(c["verdict"], "DOESN'T AGREE")
        self.assertAlmostEqual(c["largest"], 0.03)

    def test_bins_changed_by_more_than_005(self):
        r, n = np.zeros(224), np.zeros(224)
        r[[20, 31]], n[[21, 31]] = 0.051, 0.051
        r[22] = n[22] = 0.03
        r[23] = 0.049
        r[13 * 16] = 0.2  # not published
        self.assertEqual(self.go(r=r, n=n)["changed_by_more_than_0.05"], {"R": [20, 31], "N": [21, 31], "both": [20, 21, 22, 31]})

    def test_a_blank_published_bin_stops(self):
        d, _ = world()
        d["fig"][30] = 0
        with self.assertRaises(SystemExit):
            F.compare(d, REPORTED)


class Files(unittest.TestCase):
    def main(self, *a):
        o = io.StringIO()
        with contextlib.redirect_stdout(o), contextlib.redirect_stderr(io.StringIO()):
            rc = F.main(list(a))
        return rc, json.loads(o.getvalue())

    def test_check_passes_and_prints_no_efficiency(self):
        rc, r = self.main("--check")
        self.assertEqual((rc, set(r), set(r["controls"].values())), (0, {"schema", "controls", "controls_pass"}, {True}))

    def test_a_failed_control_prints_nothing_more(self):
        real = F.trace2d

        def spoiled(change):
            t = real()
            load = t.load

            def new():
                d = load()
                change(d)
                return d
            t.load = new
            return t
        for change in (lambda d: d["off"].update(den=d["off"]["den"] * (1 + 1e-9)), lambda d: d.update(pub=d["pub"] * 1.001)):
            F.trace2d = lambda: spoiled(change)
            try:
                rc, r = self.main()
            finally:
                F.trace2d = real
            self.assertEqual((rc, set(r)), (8, {"schema", "controls", "controls_pass"}))

    def test_another_trace2d_is_refused(self):
        old, F.TRACE_SHA = F.TRACE_SHA, "0" * 64
        try:
            with self.assertRaises(SystemExit) as e, contextlib.redirect_stderr(io.StringIO()):
                F.trace2d()
            self.assertEqual(e.exception.code, 7)
        finally:
            F.TRACE_SHA = old


if __name__ == "__main__":
    unittest.main()
