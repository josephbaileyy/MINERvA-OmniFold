"""Tests of sr_loop.py and sr_design.py through the real loop with LightGBM, on made-up events. Run: python3 -B test_sr_loop.py"""
import sys
import unittest
import warnings
from pathlib import Path
from unittest import mock

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[7] / "nd-unfolding/loop_tests")]
import sr_design as D  # noqa: E402
import sr_loop as S  # noqa: E402
import test_lp_arms as T  # noqa: E402  (its made-up events and its noise-free fake data)
from s5e_trace import TraceError  # noqa: E402

warnings.filterwarnings("ignore", message="X does not have valid feature names")


class Made:
    """Events in which a sixth, detector-level quantity shows the hidden true number that changes the detection."""
    d, bkg = T.made_up(5000, 2)
    rng = np.random.default_rng(8)
    hidden = rng.integers(0, 4, 5000)
    d["pass_reco"] = d["pass_truth"] & (rng.random(5000) < .3 + .15 * hidden)
    det = d["pass_reco"]
    four = np.column_stack([hidden, rng.random(5000), rng.integers(0, 3, 5000), rng.random(5000)]).astype("f4")
    fifteen = np.column_stack([hidden[det] + rng.normal(0, .2, det.sum()), rng.random((det.sum(), 14))]).astype("f4")
    r = 1.3 ** hidden.astype(float)


def go(first=None, true=None, iters=2, spoil=None):
    M = Made
    half = T.s5c_pseudo.half_mask(5000, 11)
    inputs, bkg, every = (M.d, M.bkg, None) if first is None else S.widen(M.d, M.bkg, first)
    exp, _, _ = T.experiment(inputs, bkg, M.r)
    want = None if first is None else S.first_rows(M.d, every, half, S.fake_data_rows(M.d, half, M.r, exp["obs"]))
    if spoil:
        spoil(exp)
    feat, w, _ = T.s5e_trace.measured_side(exp, 42, T.THREADS, None)
    unf = T.s5e_trace.unf_inputs(exp, feat, w)
    vol = np.vstack([(T.FM == c).astype(float) for c in range(16)])
    rec = T.MA.MetRecorder(unf, M.r[~half], vol, T.FM, iters)
    xs, _, tr = S.traced_unfold(unf, rec, 42, T.THREADS, iters, M.r[~half], want, None if true is None else true[~half])
    return xs, tr


class Loop(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.today, cls.trace = go()
        exp, _, half = T.experiment(Made.d, Made.bkg, Made.r)
        cls.plain, _, _ = T.unfold(exp, Made.r[~half], iters=2, today=True)

    def test_without_columns_it_is_todays_loop(self):
        self.assertEqual(self.today.tobytes(), self.plain.tobytes())
        self.assertEqual((self.trace.record()["extra_columns_checked"], self.trace.seen_columns), ({}, {"step1": [5, 5], "step2": [5, 5], "reg": [5, 5]}))

    def test_constant_true_columns_change_nothing(self):
        for c in (S.constant(5000), S.constant(5000) + 7):
            xs, tr = go(true=c)
            self.assertEqual(xs.tobytes(), self.today.tobytes())
            self.assertEqual(tr.seen_columns, {"step1": [5, 5], "step2": [9, 9], "reg": [9, 9]})

    def test_every_method_changes_the_result_and_every_fit_is_checked(self):
        got = {"1": go(Made.fifteen), "3": go(None, Made.four), "1 + 3": go(Made.fifteen, Made.four)}
        self.assertEqual(len({x.tobytes() for x, _ in got.values()} | {self.today.tobytes()}), 4)
        for m, (_, tr) in got.items():
            k = D.KINDS[D.METHODS[m]]
            a, b = 5 + D.COLUMNS[k["first"]], 5 + D.COLUMNS[k["true"]]
            self.assertEqual(tr.seen_columns, {"step1": [a, a], "step2": [b, b], "reg": [b, b]})
            roles = (("step1",) if k["first"] else ()) + (("step2", "reg") if k["true"] else ())
            self.assertEqual(tr.record()["extra_columns_checked"], {f"{r} {w}": 2 for r in roles for w in ("fit", "ask")})
            self.assertEqual(tr.record()["trace_checks"], {"step1_mc_weights": 2, "step2_pull_weights": 2})

    def test_the_real_columns_reach_the_trees(self):
        _, tr = go(Made.fifteen, Made.four)
        self.assertEqual([len(m["splits_by_column"]) for m in tr.models], [9, 9])
        self.assertGreater(sum(tr.models[0]["splits_by_column"][5:]), 0)

    def test_a_wrong_column_in_the_first_fit_stops(self):
        def one(exp):
            exp["MCreco"] = np.array(exp["MCreco"])
            i = np.flatnonzero(exp["pass_reco"] & exp["pass_truth"])[3]
            exp["MCreco"][i, 9] += 1

        def fake(exp):
            exp["obs"] = np.array(exp["obs"])
            exp["obs"][5, 19] += 1
        for f in (one, fake):
            with self.assertRaisesRegex(TraceError, "step1: an extra column"):
                go(Made.fifteen, spoil=f)

    def test_true_columns_of_other_events_stop(self):
        real = S.WideTracer.true_rows

        def shifted(self, role, what):
            return np.roll(real(self, role, what), 1, axis=0) if (role, what) == where and hasattr(self, "want") and self.want.get(where) else real(self, role, what)
        for where in (("step2", "fit"), ("step2", "ask"), ("reg", "fit"), ("reg", "ask")):
            with mock.patch.object(S.WideTracer, "true_rows", shifted), self.assertRaisesRegex(TraceError, where[0]):
                go(true=Made.four)


    def test_a_fit_without_a_check_leaves_no_result(self):
        real = S.WideTracer.check_columns
        with mock.patch.object(S.WideTracer, "check_columns", lambda self, role, what, X: None if (role, what) == ("reg", "ask") else real(self, role, what, X)):
            with self.assertRaisesRegex(TraceError, "were checked"):
                go(true=Made.four)


class Inputs(unittest.TestCase):
    def test_shuffled_keeps_rows_and_halves(self):
        side = np.random.default_rng(1).random(400) < .4
        c = np.column_stack([np.arange(400), np.arange(400) * 2.0])
        s = S.shuffled(c, side)
        self.assertTrue(np.array_equal(s[:, 1], 2 * s[:, 0]))
        for h in (True, False):
            self.assertEqual(sorted(s[side == h, 0]), sorted(c[side == h, 0]))
        self.assertGreater(np.mean(s[:, 0] != c[:, 0]), .9)
        self.assertTrue(np.array_equal(s, S.shuffled(c, side)))

    def test_widen(self):
        a, b, every = S.widen(Made.d, Made.bkg, Made.fifteen)
        self.assertEqual((a["MCreco"].shape[1], b["bkg_reco"].shape[1], a["MCreco"].dtype), (20, 20, Made.d["MCreco"].dtype))
        self.assertTrue(np.array_equal(a["MCreco"][Made.det, 5:], Made.fifteen) and not a["MCreco"][~Made.det, 5:].any())
        for bad in (Made.fifteen[1:], np.where(np.arange(len(Made.fifteen))[:, None] == 3, np.nan, Made.fifteen)):
            self.assertRaises(TraceError, S.widen, Made.d, Made.bkg, bad)

    def test_the_fake_datas_events(self):
        half = T.s5c_pseudo.half_mask(5000, 11)
        exp, _, _ = T.experiment(Made.d, Made.bkg, Made.r)
        rows = S.fake_data_rows(Made.d, half, Made.r, exp["obs"])
        self.assertTrue(np.all(half[rows] & Made.det[rows]) and len(rows) == len(exp["obs"]))
        self.assertRaises(TraceError, S.fake_data_rows, Made.d, half, Made.r, exp["obs"][::-1])

    def test_harder_neutrons(self):
        r = np.random.default_rng(2)
        e = r.exponential(.3, 5000)
        half = r.random(5000) < .5
        w = S.harder_neutrons(e, Made.d, half)
        m, g = Made.d["pass_truth"], np.asarray(Made.d["MCgen"])
        for side in (half, ~half):
            s = m & side
            a, b = (np.histogramdd(g[s], bins=T.EDGES, weights=Made.d["w_truth"][s] * x[s])[0] for x in (np.ones(5000), w))
            np.testing.assert_allclose(a, b, rtol=1e-9)
            cell = S.flat_index(g, T.EDGES)
            i = np.flatnonzero(s & (cell == cell[s][0]))                          # within a cell the ratio of two weights is the rule's
            np.testing.assert_allclose(w[i] / w[i[0]], 1.3 ** (np.minimum(e[i] / .2, 5) - min(e[i[0]] / .2, 5)), rtol=1e-9)
        self.assertTrue(np.all(w[~m] == 1))
        self.assertRaises(TraceError, S.harder_neutrons, -e, Made.d, half)


class Design(unittest.TestCase):
    def test_the_three_lists(self):
        for case, n in (("all", 43), ("3 alone", 15), ("3 and 1 + 3", 32)):
            t = D.tasks(case)
            self.assertEqual((len(t), len({x.tid for x in t})), (n, n))
            kinds = {k: sum(x.kind == k for x in t) for k in D.KINDS}
            self.assertEqual((kinds["plain"], kinds["m3c"], kinds["m3"]), (3, 1, 11))
            self.assertEqual([kinds[k] for k in ("m1", "m13", "m1x", "m13x")], {"all": [11, 11, 6, 0], "3 alone": [0] * 4, "3 and 1 + 3": [0, 11, 0, 6]}[case])

    def test_which_truths(self):
        t = D.tasks("all")
        for kind, truths in (("m1x", {"q3", "gibuu", "protons"}), ("m1", {"q3", "gibuu", "nuwro", "protons", "neutrons", "nominal"}), ("plain", {"gibuu", "neutrons"}), ("m3c", {"gibuu"})):
            self.assertEqual({x.truth for x in t if x.kind == kind}, truths, kind)
        self.assertEqual({(x.kind, x.seed) for x in t if x.truth == "nominal"}, {(k, 997000) for k in ("m1", "m3", "m13")})

    def test_the_rules_sums(self):
        self.assertEqual((D.RULES_SHA256[:8], D.ADDENDUM_SHA256[:8]), ("b1b7b75b", "bf0245e7"))
        self.assertEqual((S.SHUFFLE_SEED, S.NEUTRON_BASE, S.NEUTRON_UNIT, S.NEUTRON_MOST), (1, 1.3, .2, 5))


if __name__ == "__main__":
    unittest.main()
