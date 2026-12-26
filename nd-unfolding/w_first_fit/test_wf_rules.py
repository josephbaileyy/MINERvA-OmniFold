"""Tests of wf_design.py and wf_rules.py: the note's sixteen runs, and each limit of its section 3 on both sides.

Run: python3 -B nd-unfolding/w_first_fit/test_wf_rules.py      What is expected is typed here, not read from the code.
"""
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(1, str(Path(__file__).resolve().parent))
import wf_design as W  # noqa: E402
import wf_rules as WR  # noqa: E402

BINS = {"cells": 16, "E_avail,W": 42, "E_avail,q3": 34}
SIGMA = {s: np.full(n, 0.05) for s, n in BINS.items()}
TRUTHS, SPLITS = ("q3", "gibuu", "nuwro"), (997000, 997001)


def flat(c):
    """A result that is exp(c) times the truth everywhere; ``c`` is a number or {set: number}."""
    return {s: np.full(n, np.exp(c[s] if isinstance(c, dict) else c)) for s, n in BINS.items()}


def judge(new, today=0.1, rounding=1e-4, edit=None):
    """``new``, ``today``: ln(result / true) of the runs, a number or a function of (split, truth); ``rounding``: the repeats' shift."""
    at = lambda x, k, t: x(k, t) if callable(x) else x  # noqa: E731
    shift, rep, err = {}, {}, {}
    for k in SPLITS:
        shift[k], rep[k], err[k] = {}, {}, {}
        for t in TRUTHS:
            n, r = flat(at(new, k, t)), flat(at(today, k, t))
            seeds = {j: {s: x * np.exp(at(rounding, k, t) if j == 1 else at(rounding, k, "2" + t)) for s, x in r.items()} for j in ((1, 2) if k == 997000 else (1,))}
            if edit:
                edit(k, t, n, r, seeds)
            shift[k][t] = WR.shifts(n, r, SIGMA)
            rep[k][t] = {j: WR.shifts(x, r, SIGMA) for j, x in seeds.items()}
            err[k][t] = WR.R.errors(n, r, flat(0.0), SIGMA)
    return WR.judge(shift, rep, err)


class Design(unittest.TestCase):
    def test_the_sixteen_runs(self):
        want = {f"lp_{k}_{t}_s{s}" for k in ("wless", "round1") for t in TRUTHS for s in SPLITS} | {f"lp_round2_{t}_s997000" for t in TRUTHS}
        self.assertEqual({t.tid for t in W.tasks()}, want | {"lp_again_gibuu_s997000"})
        self.assertEqual(len(W.tasks()), 16)
        self.assertEqual({t.tid: j for t, j in W.references().items()},
                         {**{f"lp_today_{t}_s{s}": "trees" for t in TRUTHS for s in SPLITS}, "lp_today_gibuu_s997000": "first"})
        self.assertEqual(W.reference(W.CONTROL).tid, "lp_today_gibuu_s997000")

    def test_the_loop_tests_runs_stay_the_declared_ones(self):
        self.assertEqual([len(W.D.tasks_of(j)) for j in ("first", "trees", "nets")], [9, 61, 16])
        for k in W.CHANGES:
            self.assertEqual({**W.D.KINDS[k]}, {**W.D.KINDS["today"]}, k)

    def test_the_changes(self):
        four, five = ("pt", "pz", "eavail", "q3"), ("pt", "pz", "eavail", "q3", "W")
        self.assertEqual({k: (c["first_fit"], c["jitter"]) for k, c in W.CHANGES.items()},
                         {"wless": (four, None), "round1": (five, 1), "round2": (five, 2), "again": (five, None)})
        self.assertEqual((W.LIMIT_MIN, W.LANES, W.JOB_NAME), (36, 8, "loop_w"))
        self.assertEqual(W.NOTE_SHA256, "bc51091890d15c535640e3766577644f2aca0dbc66e1d94c6ec8df60f3a00579")


class Rules(unittest.TestCase):
    def outcome(self, *a, **k):
        return judge(*a, **k)["outcome"]

    def test_outcome_1_on_both_sides(self):
        for x, says in ((1.49, 1), (1.51, 2)):
            self.assertEqual(self.outcome(0.1 + x * 1e-3, rounding=1e-3), says)
        self.assertEqual(self.outcome(lambda k, t: {"cells": 0.1, "E_avail,W": 0.1 + 1.51e-3, "E_avail,q3": 0.1}, rounding=1e-3), 2)

    def test_the_shift_of_outcome_2_on_both_sides(self):
        for z, says in ((0.099, 2), (0.101, 3)):  # units of the uncertainty; the errors hardly change: 0.5 against 20
            got = judge(1.0 + z * 0.05, today=1.0)
            self.assertEqual(got["outcome"], says)
            self.assertAlmostEqual(got["S"]["E_avail,W"], z, places=9)

    def test_the_error_ratio_of_outcome_2_on_both_sides(self):
        for q, says in ((0.951, 2), (0.949, 3), (1.049, 2), (1.051, 3)):  # today's error is 0.5: 5% of it is 0.025, below 0.1
            got = judge(0.025 * q, today=0.025)
            self.assertEqual(got["outcome"], says, q)
            self.assertAlmostEqual(got["Q"]["cells"], q, places=9)
            if says == 3:
                self.assertIn("grows" if q > 1 else "falls", got["why"])

    def test_one_set_is_enough_for_outcome_3_and_is_named(self):
        for s in BINS:
            got = judge(lambda k, t, s=s: {x: 0.1 + (0.0052 if x == s else 0) for x in BINS}, rounding=1e-3)
            self.assertEqual((got["outcome"], got["sets"], got["above_rounding"]), (3, [s], [s]))
            self.assertTrue(got["why"].startswith(s))

    def test_a_small_error_counts_as_a_fifth(self):
        got = judge(0.001, today=0.005)  # errors 0.02 and 0.1, both below 0.2
        self.assertEqual((got["outcome"], got["Q"]["cells"]), (2, 1.0))

    def test_the_shift_is_pooled_as_squares(self):
        got = judge(lambda k, t: 0.1 + (0.012 if (k, t) == (997001, "nuwro") else 0))
        self.assertAlmostEqual(got["S"]["cells"], 0.24 / np.sqrt(6), places=9)

    def test_seeds_are_averaged_as_squares_first(self):
        got = judge(0.1, rounding=lambda k, t: 0.004 if t == "2gibuu" else 0.003 if (k, t) == (997000, "gibuu") else 0.0)
        # GiBUU, first split: seeds 0.06 and 0.08 -> mean square 0.005; the five other pairs 0
        self.assertAlmostEqual(got["S_round"]["cells"], np.sqrt(0.005 / 6), places=9)

    def test_the_error_is_pooled_over_the_truths_and_averaged_over_the_splits(self):
        c = {(997000, "q3"): 0.06, (997001, "q3"): 0.03}
        got = judge(lambda k, t: c.get((k, t), 0.05), today=0.05)
        want = np.exp(np.mean([np.log(np.sqrt((1.2 ** 2 + 2) / 3)), np.log(np.sqrt((0.6 ** 2 + 2) / 3))]))
        self.assertAlmostEqual(got["Q"]["cells"], want, places=9)

    def test_a_bin_without_a_value(self):
        def broken(where, value):
            def edit(k, t, n, r, seeds):
                if (k, t) == (997001, "gibuu"):
                    {"new": n, "ref": r, "rep": seeds[1]}[where]["E_avail,W"][7] = value
            return edit
        for v in (0.0, -1.0, np.nan, np.inf):
            got = judge(0.1, edit=broken("new", v))
            self.assertEqual((got["outcome"], got["sets"]), (3, ["E_avail,W"]))
            for where in ("ref", "rep"):
                got = judge(0.1, edit=broken(where, v))
                self.assertEqual((got["outcome"], got["verdict"]), (None, "no result"), where)
                self.assertNotIn("S", got)

    def test_a_reference_without_a_value_counts_by_itself(self):
        """The bin is lost only where the run without W is compared; the rounding repeats' own comparison is whole."""
        z, lost = WR.shifts(flat(0.1), flat(0.1), SIGMA), flat(0.1)
        lost["cells"][3] = 0.0
        shift = {k: {t: z for t in TRUTHS} for k in SPLITS}
        rep = {k: {t: {j: z for j in ((1, 2) if k == 997000 else (1,))} for t in TRUTHS} for k in SPLITS}
        err = {k: {t: WR.R.errors(flat(0.1), flat(0.1), flat(0.0), SIGMA) for t in TRUTHS} for k in SPLITS}
        self.assertEqual(WR.judge(shift, rep, err)["outcome"], 1)
        shift[997000]["q3"] = WR.shifts(flat(0.1), lost, SIGMA)
        self.assertEqual(WR.judge(shift, rep, err)["outcome"], None)

    def test_a_missing_run_is_an_error(self):
        z = WR.shifts(flat(0.1), flat(0.1), SIGMA)
        with self.assertRaises(WR.R.RuleError):
            WR.judge({997000: {"q3": z}}, {997000: {"q3": {1: z}}}, {})
        with self.assertRaises(WR.R.RuleError):
            WR.shifts({**flat(0.1), "cells": np.ones(15)}, flat(0.1), SIGMA)


if __name__ == "__main__":
    unittest.main()
