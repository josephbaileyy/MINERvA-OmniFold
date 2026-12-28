#!/usr/bin/env python3
"""Tests of lp_rules on made-up numbers, each limit on both sides. Run: python test_lp_rules.py"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lp_rules as R  # noqa: E402

SIGMA = {s: np.full(n, 0.1) for s, n in R.BINS.items()}
TRUE = {s: np.arange(1.0, n + 1) for s, n in R.BINS.items()}


def result(e):
    """A result whose error is ``e`` (a number, or one per set) in every bin."""
    e = e if isinstance(e, dict) else dict.fromkeys(R.SETS, e)
    return {s: TRUE[s] * np.exp(0.1 * e[s]) for s in R.SETS}


def row(new, ref):
    return R.errors(result(new), result(ref), TRUE, SIGMA)


def data(new, ref=1.0, truths=("q3", "gibuu", "gibuu_old", "nuwro", "protons")):
    """Both splits; ``new``: one number, or {truth: number or {set: number}}."""
    return {s: {t: row(new.get(t, 1.0) if isinstance(new, dict) else new, ref) for t in truths} for s in (997000, 997001)}


class Errors(unittest.TestCase):
    def test_by_hand(self):
        new, ref = result(0.5), result(-2.0)
        new["cells"][3] = TRUE["cells"][3] * np.exp(0.1 * 4.5)
        got = R.errors(new, ref, TRUE, SIGMA)
        self.assertAlmostEqual(got["cells"]["new"], np.sqrt((15 * 0.25 + 4.5 ** 2) / 16))
        self.assertAlmostEqual(got["E_avail,W"]["new"], 0.5)
        self.assertAlmostEqual(got["E_avail,q3"]["ref"], 2.0)

    def test_the_uncertainty_divides(self):
        got = R.errors(result(1.0), result(1.0), TRUE, {s: 2 * x for s, x in SIGMA.items()})
        self.assertAlmostEqual(got["cells"]["new"], 0.5)

    def test_bins_without_a_value(self):
        for v in (0.0, -1.0, np.nan, np.inf):
            new, ref = result(1.0), result(3.0)
            new["cells"][2] = v
            got = R.errors(new, ref, TRUE, SIGMA)["cells"]
            self.assertEqual((got["new"], got["bad_new"], got["bad_ref"]), (None, 1, 0))
            new, ref = result(1.0), result(3.0)
            ref["cells"][2] = v
            got = R.errors(new, ref, TRUE, SIGMA)["cells"]
            self.assertAlmostEqual(got["ref"], np.sqrt((15 * 9 + 1) / 16))
            self.assertEqual((got["bad_new"], got["bad_ref"]), (0, 1))

    def test_refusals(self):
        for t, w in ((dict(TRUE, cells=np.zeros(16)), SIGMA), (TRUE, dict(SIGMA, cells=np.zeros(16))),
                     (dict(TRUE, cells=np.ones(15)), SIGMA)):
            with self.assertRaises(R.RuleError):
                R.errors(result(1.0), result(1.0), t, w)


class Gain(unittest.TestCase):
    def test_logs_over_sets_and_splits_and_squares_over_truths(self):
        d = {1: {"a": row({"cells": 0.5, "E_avail,W": 1.0, "E_avail,q3": 1.0}, 1.0), "b": row(1.0, 1.0)},
             2: {"a": row(1.0, 1.0), "b": row(1.0, 1.0)}}
        got = R.gain(d, ["a", "b"])
        x = np.sqrt((0.25 + 1) / 2)
        self.assertAlmostEqual(got["ratio"], x ** (1 / 6))
        self.assertAlmostEqual(got["sets"]["cells"], x ** 0.5)
        self.assertAlmostEqual(got["splits"][1], x ** (1 / 3))
        self.assertAlmostEqual(got["splits"][2], 1.0)

    def test_small_errors_count_as_a_fifth(self):
        self.assertAlmostEqual(R.gain(data(0.01, 0.1), ["q3"])["ratio"], 1.0)
        self.assertAlmostEqual(R.gain(data(0.01, 0.4), ["q3"])["ratio"], 0.5)
        self.assertAlmostEqual(R.gain(data(0.25, 0.1), ["q3"])["ratio"], 1.25)

    def test_a_set_that_gets_worse_is_named(self):
        for x, want in ((1.04, []), (1.06, ["cells"])):
            self.assertEqual(R.gain(data({"q3": {"cells": x, "E_avail,W": 0.5, "E_avail,q3": 1.0}}), ["q3"])["worse_sets"], want)


class Rules(unittest.TestCase):
    def test_ten_percent_on_both_sides(self):
        for judge in (R.judge_a, R.judge_d):
            self.assertEqual(judge(data(0.899))["verdict"], R.IN)
            self.assertEqual(judge(data(0.901))["verdict"], R.OUT)

    def test_gibuu_alone_is_printed_and_decides_nothing(self):
        got = R.judge_a(data({"gibuu": 0.5, "q3": 1.1, "gibuu_old": 1.1}))
        self.assertEqual((got["verdict"], got["notes"]), (R.OUT, [R.A_NOTE]))
        self.assertAlmostEqual(got["at_gibuu_alone"], 0.5)

    def test_a_reads_only_its_three_truths(self):
        a = R.judge_a(data({"nuwro": 9.0, "protons": 9.0, "q3": 0.8, "gibuu": 0.8, "gibuu_old": 0.8}))
        self.assertEqual(a["verdict"], R.IN)

    def test_d_at_more_protons_in_any_set(self):
        good = {t: 0.5 for t in ("q3", "gibuu", "nuwro")}
        for x, want in ((1.099, R.IN), (1.101, R.OUT)):
            for s in R.SETS:
                p = {**dict.fromkeys(R.SETS, 0.5), s: x}
                got = R.judge_d(data({**good, "protons": p}))
                self.assertEqual(got["verdict"], want)
                if want == R.OUT:
                    self.assertEqual(got["lost_sets"], [s])

    def test_d_at_more_protons_is_the_mean_of_the_logs_of_two_splits_with_the_lower_limit(self):
        good = {t: 0.5 for t in ("q3", "gibuu", "nuwro")}
        for second, want in ((1.0, R.IN), (1.01, R.OUT)):  # exp of the mean log: sqrt(1.21 x second)
            d = data({**good, "protons": 1.0})
            d[997000]["protons"], d[997001]["protons"] = row(1.209, 1.0), row(second, 1.0)
            self.assertEqual(R.judge_d(d)["verdict"], want)
        d = data({**good, "protons": 1.0})
        for s in d:
            d[s]["protons"] = row(0.19, 0.05)  # nearly four times worse, but both count as 0.2
        self.assertEqual(R.judge_d(d)["verdict"], R.IN)

    def test_c_survives_if_either_passes_and_says_its_limits(self):
        good, bad = data(0.899), data(0.901)
        for five, ten, want, notes in ((good, bad, R.IN, 1), (bad, good, R.IN, 2), (bad, bad, R.OUT, 0), (good, good, R.IN, 1)):
            got = R.judge_c({5: five, 10: ten})
            self.assertEqual((got["verdict"], len(got["notes"])), (want, notes))
        with self.assertRaises(R.RuleError):
            R.judge_c({5: good})

    def test_a_missing_run_is_no_result(self):
        for judge, t in ((R.judge_a, "gibuu_old"), (R.judge_d, "protons")):
            d = data(0.5)
            d[997001][t] = None
            self.assertEqual(judge(d)["verdict"], R.NONE)
            d = data(0.5)
            del d[997001]
            self.assertEqual(judge(d)["verdict"], R.NONE)
        lost = data(0.5)
        lost[997000]["q3"] = None
        self.assertEqual(R.judge_c({5: data(0.95), 10: lost})["verdict"], R.NONE)

    def test_a_bin_without_a_value_rules_the_change_out(self):
        new = result(0.1)
        new["E_avail,q3"][7] = 0.0
        d = data(0.1)
        d[997000]["q3"] = R.errors(new, result(1.0), TRUE, SIGMA)
        for judge in (R.judge_a, R.judge_d):
            self.assertEqual(judge(d)["verdict"], R.OUT)
        new, ref = result(0.1), result(1.0)
        ref["E_avail,q3"][7] = 0.0
        d[997000]["q3"] = R.errors(new, ref, TRUE, SIGMA)
        self.assertEqual(R.judge_a(d)["verdict"], R.IN)


class Network(unittest.TestCase):
    @staticmethod
    def rows(tilt, steps, large=1.0, small=2.0, seeds=3):
        """The variant's error at the two truths: a number, or one per seed."""
        def one(x):
            x = x if isinstance(x, (list, tuple)) else [x] * seeds
            return [{"large": row(e, large), "small": row(e, small)} for e in x]
        return {"net2": {"q3": one(tilt), "gibuu": one(steps)}}

    def test_half_at_the_tilt_is_enough_and_gibuu_is_printed(self):
        for x, want in ((0.499, R.IN), (0.501, R.OUT)):
            got = R.judge_n(self.rows(x, 5.0))
            self.assertEqual(got["verdict"], want)
            self.assertTrue(got["variants"]["net2"]["more_than_small_trees_at_gibuu"])

    def test_half_at_gibuu_needs_no_more_than_small_trees_at_the_tilt(self):
        for tilt, steps, want in ((1.99, 0.499, R.IN), (2.01, 0.499, R.OUT), (1.99, 0.501, R.OUT)):
            self.assertEqual(R.judge_n(self.rows(tilt, steps))["verdict"], want)

    def test_seeds_are_averaged_as_logs(self):
        for third, want in ((0.99, R.IN), (1.01, R.OUT)):  # (0.25 x 0.5 x third)^(1/3) against 0.5
            got = R.judge_n(self.rows([0.25, 0.5, third], 5.0))
            self.assertEqual(got["verdict"], want)
            self.assertAlmostEqual(got["variants"]["net2"]["ratios"]["q3"]["large"]["largest"], third)

    def test_no_lower_limit_but_the_number_with_it_is_printed(self):
        got = R.judge_n(self.rows(0.05, 0.05, large=0.2, small=0.4))
        self.assertEqual(got["verdict"], R.IN)
        self.assertAlmostEqual(got["variants"]["net2"]["with_floor"]["q3"], 1.0)

    def test_one_variant_is_enough_and_a_lost_one_is_no_result(self):
        good, bad = self.rows(0.4, 0.4)["net2"], self.rows(3.0, 3.0)["net2"]
        self.assertEqual(R.judge_n({"net1": bad, "net2": good})["verdict"], R.IN)
        self.assertEqual(R.judge_n({"net1": bad, "net2": bad})["verdict"], R.OUT)
        gone = {"q3": [None], "gibuu": bad["gibuu"]}
        self.assertEqual(R.judge_n({"net1": bad, "net2": gone})["verdict"], R.NONE)
        self.assertEqual(R.judge_n({"net1": good, "net2": gone})["verdict"], R.IN)
        self.assertEqual(R.judge_n({})["verdict"], R.NONE)

    def test_a_bin_without_a_value(self):
        r = self.rows(0.1, 0.1)
        new = result(0.1)
        new["cells"][0] = -1
        r["net2"]["gibuu"][1] = {"large": R.errors(new, result(1.0), TRUE, SIGMA), "small": R.errors(new, result(2.0), TRUE, SIGMA)}
        self.assertEqual(R.judge_n(r)["verdict"], R.OUT)


if __name__ == "__main__":
    unittest.main()
