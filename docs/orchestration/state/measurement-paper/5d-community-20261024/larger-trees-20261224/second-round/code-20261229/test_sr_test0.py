"""Tests of sr_test0.py with LightGBM on made-up events. Expected numbers are typed or worked out here. Run: python3 -B test_sr_test0.py"""
import copy
import sys
import unittest
import warnings
from pathlib import Path
from unittest import mock

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[7] / "nd-unfolding/loop_tests")]
import sr_design as D  # noqa: E402
import sr_test0 as Z  # noqa: E402
import test_lp_arms as T  # noqa: E402  (its made-up events)
from s5e_trace import TraceError, flat_index  # noqa: E402

warnings.filterwarnings("ignore", message="X does not have valid feature names")
N = 12000
rng = np.random.default_rng(3)
EV_IN, _ = T.made_up(N, 5)
EV_IN["pass_reco"] = EV_IN["pass_reco"] & EV_IN["pass_truth"]
DET = EV_IN["pass_reco"]
EV_IN["MCgen"] = np.array(EV_IN["MCgen"])
EV_IN["MCgen"][::50, 3] = 7.0  # off the grid: a detected event without a true bin
PROTONS = rng.integers(0, 5, N)
FIFTEEN = np.column_stack([rng.random(DET.sum()), PROTONS[DET] + rng.normal(0, .3, DET.sum()), rng.random((DET.sum(), 13))]).astype("f4")
EV = Z.events(EV_IN, FIFTEEN, PROTONS)
SIDE = np.random.default_rng(9).random(len(EV["w"])) < .5
NCELL = int(np.prod([len(e) - 1 for e in EV_IN["edges"]]))
R = 1.3 ** EV["n_protons"].astype(float)


class Events(unittest.TestCase):
    def test_only_detected_events_with_a_true_bin(self):
        cell = flat_index(np.asarray(EV_IN["MCgen"]), EV_IN["edges"])
        self.assertTrue(np.array_equal(EV["rows"], np.flatnonzero(DET & EV_IN["pass_truth"] & (cell >= 0))))
        self.assertTrue(np.array_equal(EV["cell"], cell[EV["rows"]]))
        self.assertLess(len(EV["rows"]), DET.sum() - 50)
        self.assertTrue(np.array_equal(EV["w"], EV_IN["w_reco"][EV["rows"]]))
        full = np.zeros((N, 15), "f4")
        full[DET] = FIFTEEN
        self.assertTrue(np.array_equal(EV["fifteen"], full[EV["rows"]]))

    def test_other_events_are_refused(self):
        self.assertRaises(TraceError, Z.events, EV_IN, FIFTEEN[1:], PROTONS)
        self.assertRaises(TraceError, Z.events, EV_IN, FIFTEEN, PROTONS[1:])
        self.assertRaises(TraceError, Z.events, EV_IN, np.where(np.arange(len(FIFTEEN))[:, None] == 5, np.nan, FIFTEEN), PROTONS)
        self.assertRaises(TraceError, Z.events, dict(EV_IN, w_reco=-EV_IN["w_reco"]), FIFTEEN, PROTONS)

    def test_the_columns(self):
        m = {x: Z.matrix(EV, SIDE, x) for x in (*Z.INPUTS, Z.COUNTED)}
        self.assertEqual({k: v.shape[1] for k, v in m.items()}, {"five": 5, "five2": 7, "five15": 20, "shuffled15": 20, "shuffled13": 20, "true": 5, "counted15": 20})
        for x in ("five", "five2", "five15", "shuffled15", "shuffled13", "counted15"):
            self.assertTrue(np.array_equal(m[x][:, :5], EV["five"]), x)
        self.assertTrue(np.array_equal(m["true"], EV["true"]))
        self.assertTrue(np.array_equal(m["five15"][:, 5:], EV["fifteen"]) and np.array_equal(m["five2"][:, 5:], EV["fifteen"][:, :2]))
        s = m["shuffled15"][:, 5:]
        for side in (SIDE, ~SIDE):  # whole rows are swapped, inside each half
            self.assertEqual(sorted(map(tuple, s[side])), sorted(map(tuple, EV["fifteen"][side])))
        self.assertGreater(np.mean(s[:, 0] != EV["fifteen"][:, 0]), .9)
        self.assertTrue(np.array_equal(m["shuffled13"][:, 5:7], EV["fifteen"][:, :2]) and np.array_equal(m["shuffled13"][:, 7:], s[:, 2:]))
        self.assertTrue(np.array_equal(m["counted15"][:, 6], EV["n_protons"]))
        self.assertTrue(np.array_equal(np.delete(m["counted15"], 6, 1), np.delete(m["shuffled15"], 6, 1)))
        self.assertRaises(ValueError, Z.matrix, EV, SIDE, "cloud")


class Fits(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with mock.patch.dict(Z.SETTINGS, n_estimators=300):
            cls.got = {x: Z.fit(EV, SIDE, R, x, 2, NCELL) for x in ("five", "five15", "shuffled15", Z.COUNTED)}

    def test_the_learner_is_the_rules(self):
        self.assertEqual({k: v for k, v in Z.SETTINGS.items() if k in ("n_estimators", "num_leaves", "learning_rate", "random_state")},
                         {"n_estimators": 2000, "num_leaves": 63, "learning_rate": .05, "random_state": 42})
        self.assertEqual((Z.PATIENCE, Z.HELD_OUT, Z.HELD_OUT_SEED), (50, .1, 42))
        rec = self.got["five15"][1]
        self.assertTrue(rec["objective"].startswith("regression"))
        self.assertNotIn("sqrt", rec["objective"])
        self.assertLess(rec["trees"], 300)  # it stopped early
        self.assertEqual((rec["trained_on"] + rec["held_out"], rec["judged"]), (SIDE.sum(), (~SIDE).sum()))
        self.assertAlmostEqual(rec["held_out"] / SIDE.sum(), .1, places=3)
        self.assertEqual(len(rec["gain_by_column"]), 20)
        self.assertEqual(int(np.argmax(rec["gain_by_column"])), 6)

    def test_the_runner_accepts_lightgbms_own_record(self):
        import json
        import sr_probe as Q
        for x in ("five", "five15"):
            p, rec = Z.fit(EV, SIDE, R, x, Q.L.THREADS, NCELL)
            meta = json.loads(json.dumps({"sr": {"evidence": rec}}))
            self.assertIsNone(Q.fit_problem(meta, Z.Fit(x, "protons", 997000)))
            self.assertIsNotNone(Q.fit_problem(meta, Z.Fit("true", "protons", 997000)))

    def test_no_event_trains_and_is_judged(self):
        import lightgbm
        seen = {}

        class Spy(lightgbm.LGBMRegressor):
            def fit(self, X, y, sample_weight=None, eval_set=None, eval_sample_weight=None, **kw):
                seen.update(train=X, held=eval_set[0][0], w=sample_weight, wh=eval_sample_weight[0], metric=kw["eval_metric"])
                return super().fit(X, y, sample_weight=sample_weight, eval_set=eval_set, eval_sample_weight=eval_sample_weight, **kw)

            def predict(self, X, **kw):
                seen["judged"] = X
                return super().predict(X, **kw)
        ev = dict(EV, five=np.column_stack([np.arange(len(SIDE)), EV["five"][:, 1:]]).astype("f4"))
        with mock.patch.object(lightgbm, "LGBMRegressor", Spy), mock.patch.dict(Z.SETTINGS, n_estimators=5):
            Z.fit(ev, SIDE, R, "five", 2, NCELL)
        ids = {k: set(seen[k][:, 0].astype(int)) for k in ("train", "held", "judged")}
        self.assertEqual(ids["judged"], set(np.flatnonzero(~SIDE)))
        self.assertEqual(ids["train"] | ids["held"], set(np.flatnonzero(SIDE)))
        self.assertFalse(ids["train"] & ids["held"])
        self.assertTrue(np.array_equal(seen["w"], EV["w"][seen["train"][:, 0].astype(int)]) and np.array_equal(seen["wh"], EV["w"][seen["held"][:, 0].astype(int)]))
        self.assertEqual(seen["metric"], "l2")

    def test_the_sums(self):
        p, _ = self.got["five"]
        j = ~SIDE
        np.testing.assert_allclose(p["wr"], np.bincount(EV["cell"][j], EV["w"][j] * R[j], NCELL), rtol=1e-12)
        np.testing.assert_allclose(p["w"], np.bincount(EV["cell"][j], EV["w"][j], NCELL), rtol=1e-12)
        q = Z.sums(EV["cell"][j], EV["w"][j], R[j], R[j], NCELL)
        self.assertTrue(np.array_equal(q["wm"], q["wr"]) and Z.explained(q) == 1)
        mean = np.average(R[j], weights=EV["w"][j])
        self.assertAlmostEqual(Z.explained(Z.sums(EV["cell"][j], EV["w"][j], R[j], np.full(j.sum(), mean), NCELL)), 0, places=12)

    def test_an_informative_column_is_used(self):
        e = {k: Z.explained(p) for k, (p, _) in self.got.items()}
        self.assertGreater(e["five15"], .8)
        self.assertGreater(e[Z.COUNTED], .95)
        self.assertLess(max(e["five"], e["shuffled15"]), .1)

    def test_bad_weights_are_refused(self):
        for bad in (R[1:], np.where(np.arange(len(R)) == 4, 0, R), np.where(np.arange(len(R)) == 4, np.nan, R)):
            self.assertRaises(TraceError, Z.fit, EV, SIDE, bad, "five", 2, NCELL)


SHAPE = (2, 2, 7, 6, 7)
SPECTRA = {"E_avail,W": {"cells": list(range(42))}, "E_avail,q3": {"cells": list(range(5, 39))}}
FM = np.where(np.arange(1176) < 1120, np.arange(1176) % 16, -1)
SIGMA = {"cells": np.full(16, .1), "E_avail,W": np.full(42, .05), "E_avail,q3": np.full(34, .2)}
TRUE_SUMS = np.random.default_rng(1).uniform(50, 100, 1176)


def made(size: dict) -> dict:
    """Products in which every bin's ln(guess / true) is ``size[inputs]``, or ``size[inputs, truth]``, or ``size[inputs, split]``."""
    out = {}
    for f in Z.fits():
        s = size.get((f.inputs, f.truth), size.get((f.inputs, f.seed), size.get(f.inputs, .04)))
        out[f] = {"wm": TRUE_SUMS * np.exp(s), "wr": TRUE_SUMS, "w": TRUE_SUMS * np.exp(.08), "variance": np.array([1.0, .3 if f.inputs == Z.COUNTED else .9])}
    return out


def judged(size, change=None):
    p = made({"true": .004, **size})
    if change:
        change(p)
    return Z.judge(p, lambda t: SIGMA, FM, SHAPE, SPECTRA)


class Words(unittest.TestCase):
    def test_the_58(self):
        f = Z.fits()
        self.assertEqual((len(f), sum(x.inputs == "first" for x in f), sum(x.inputs == "counted15" for x in f)), (58, 8, 2))
        self.assertEqual({x.truth for x in f}, {"q3", "gibuu", "nuwro", "protons"})
        self.assertEqual({x.truth for x in f if x.inputs == "counted15"}, {"protons"})

    def test_the_sets(self):
        x = np.arange(1176.0)
        got = Z.in_sets(x, FM, SHAPE, SPECTRA)
        h = x.reshape(SHAPE)
        self.assertEqual(got["cells"][3], sum(v for v in range(1120) if v % 16 == 3))
        self.assertEqual(got["E_avail,W"][7 * 2 + 4], h[:, :, 2, :, 4].sum())
        self.assertEqual(got["E_avail,q3"][6 * 3 + 1 - 5], h[:, :, 3, 1, :].sum())

    def test_one_error(self):
        t = Z.in_sets(TRUE_SUMS, FM, SHAPE, SPECTRA)
        e = Z.error({k: v * np.exp(.04) for k, v in t.items()}, t, SIGMA)
        np.testing.assert_allclose([e[k] for k in ("cells", "E_avail,W", "E_avail,q3")], [.4, .8, .2])
        for v in (0, -1, np.nan):
            bad = copy.deepcopy(t)
            bad["cells"][2] = v
            self.assertRaises(TraceError, Z.error, bad, t, SIGMA)
            self.assertRaises(TraceError, Z.error, t, bad, SIGMA)

    def test_the_words_on_both_sides(self):
        for x, want in ((.9499, "clearly more"), (.9501, "a little more"), (.9799, "a little more"), (.9801, "hardly more"), (1.2, "hardly more")):
            r = judged({"five15": .04 * x})
            self.assertEqual(r["compared"]["five15 / shuffled15"]["word"], want, x)
            self.assertAlmostEqual(r["compared"]["five15 / shuffled15"]["ratio"], x)
        one, two = D.SPLITS
        for a, b, want in ((.94, .96, "a little more"), (.5, .96, "a little more"), (.99, .97, "a little more")):
            self.assertEqual(judged({("five15", one): .04 * a, ("five15", two): .04 * b})["compared"]["five15 / shuffled15"]["word"], want)

    def test_pooled_over_truths_as_mean_square(self):
        r = judged({("five15", "q3"): .02, ("five15", "gibuu"): .06})["compared"]["five15 / shuffled15"]
        self.assertAlmostEqual(r["ratio"], np.sqrt((.02 ** 2 + .06 ** 2 + 2 * .04 ** 2) / 4) / .04)
        self.assertAlmostEqual(r["each_truth"]["q3"]["ratio"], .5)
        self.assertAlmostEqual(r["without"]["gibuu"]["ratio"], np.sqrt((.02 ** 2 + 2 * .04 ** 2) / 3) / .04)

    def test_the_truth_that_carries_it_is_named(self):
        r = judged({("five15", "nuwro"): .01})["compared"]["five15 / shuffled15"]
        self.assertEqual((r["word"], r["rests_on"]), ("clearly more", ["nuwro"]))
        self.assertEqual(judged({"five15": .03})["compared"]["five15 / shuffled15"]["rests_on"], [])

    def test_which_is_compared_with_which(self):
        r = judged({"five15": .01, "shuffled15": .02, "shuffled13": .04, "five": .08, "five2": .16, "first": .32, "true": .001})
        self.assertEqual({k: round(v["ratio"], 6) for k, v in {**r["compared"], **r["printed"]}.items()},
                         {"five15 / shuffled15": .5, "five15 / shuffled13": .25, "five / first": .25, "shuffled15 / five": .25, "five2 / five": 2,
                          "five15 / five": .125, "true / five": .0125})
        self.assertAlmostEqual(r["over_the_change"]["five"]["997000"]["q3"]["cells"], 1)
        self.assertNotIn("protons", r["over_the_change"]["five"]["997000"])

    def test_a_weak_learner_may_only_say_clearly_more(self):
        for true, ok in ((.00999, True), (.01001, False)):
            r = judged({"true": true, "five15": .03})
            self.assertEqual((r["learner"]["true values"]["pass"], r["learner"]["strong"]), (ok, ok))
            self.assertEqual([v["word"] for v in r["compared"].values()], ["clearly more", "clearly more", "hardly more" if ok else None])
        self.assertTrue(judged({("true", "protons"): .04})["learner"]["strong"])  # pooled over the other three truths

    def test_the_learner_can_use_a_column(self):
        def left(useless, counted, only=None):
            def change(p):
                for f in p:
                    if f.truth == "protons" and f.inputs in ("shuffled15", "counted15") and only in (None, f.seed):
                        p[f]["variance"] = np.array([1.0, 1 - (counted if f.inputs == "counted15" else useless)])
            return change
        for useless, counted, only, ok in ((.1, .5001, None, True), (.1, .4999, None, False), (.3, .6001, None, True), (.3, .5999, None, False), (.1, .4, D.SPLITS[1], False)):
            self.assertEqual(judged({}, left(useless, counted, only))["learner"]["an extra column"]["pass"], ok, (useless, counted))

    def test_missing_or_other_events(self):
        r = judged({}, lambda p: p.pop(Z.Fit("first", "q3", D.SPLITS[1])))
        self.assertEqual((r["result"], r["lost"]), (None, ["t0_first_q3_s997001"]))

        def other(p):
            f = Z.Fit("first", "q3", D.SPLITS[1])
            p[f] = dict(p[f], wr=p[f]["wr"] * (1 + 1e-6))
        self.assertRaisesRegex(TraceError, "other events", judged, {}, other)


if __name__ == "__main__":
    unittest.main()
