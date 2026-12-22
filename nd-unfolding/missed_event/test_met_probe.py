"""Tests of the missed-event transfer test's arms, runner and job script (met_arms.py, met_probe.py, sbatch_met.sh).

Run: python3 -B nd-unfolding/missed_event/test_met_probe.py (no LightGBM, no ROOT, no cluster, no real file). The two
packages the project's code needs are stand-ins written to a temporary folder. The made-up run works on a copy of the
code (``MadeUp``) in which only the inputs' folder and digests are replaced, so nothing in the real code is loosened
for a test. Its output is compared with a closed list of allowed lines.
"""
import contextlib
import importlib.util
import io
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

HERE = Path(__file__).resolve().parent
ND = HERE.parent
REPO = ND.parent
for _p in (HERE, ND, ND / "tier3", ND / "pv-ladder", ND / "prior_retention"):
    if str(_p) not in sys.path:
        sys.path.insert(1, str(_p))
TMP = tempfile.TemporaryDirectory(prefix="met-test-")
STUBS = Path(TMP.name).resolve() / "stubs"
STUBS.mkdir()
(STUBS / "ROOT.py").write_text("class gROOT:\n    SetBatch = staticmethod(lambda flag: None)\n")
(STUBS / "lightgbm.py").write_text('''"""Deterministic smooth stand-ins with LightGBM's surface (as Tier 3's Linear); every prediction is kept."""
import numpy as np


class _Linear:
    def __init__(self, **params):
        self.params, self.fits, self.given, self.predictions = dict(params), [], [], []

    def get_params(self, deep=True):
        return dict(self.params)

    def set_params(self, **params):
        self.params.update(params)
        return self

    def _x(self, X):
        return np.c_[np.clip(np.asarray(X, float), -1, 20) / [1, 10, 3, 3, 3], np.ones(len(X))]

    def fit(self, X, y, sample_weight=None):
        w = np.ones(len(X)) if sample_weight is None else np.sqrt(np.asarray(sample_weight, float))
        self.fits.append(np.array(y, float))
        self.given.append((np.array(X, float), None if sample_weight is None else np.array(sample_weight, float)))
        self.coef = np.linalg.lstsq(self._x(X) * w[:, None], np.asarray(y, float) * w, rcond=None)[0]
        return self


class LGBMClassifier(_Linear):
    def predict_proba(self, X):
        p = 1 / (1 + np.exp(-np.clip(3 * (self._x(X) @ self.coef) - 1.5, -5, 5)))
        return np.column_stack([1 - p, p])


class LGBMRegressor(_Linear):
    def predict(self, X):
        out = 1.0 + 0.3 * np.tanh(self._x(X) @ self.coef + 0.2 * np.sin(np.asarray(X, float)[:, 0]))
        self.predictions.append(out.copy())
        return out
''')
sys.path.insert(0, str(STUBS))
import t3p_arms as A  # noqa: E402
import t3p_probe as T  # noqa: E402
import prr_probe as P  # noqa: E402
import met_arms as MA  # noqa: E402
import met_probe as M  # noqa: E402
import omnifold_nn_core as onc  # noqa: E402
import pvl_lib  # noqa: E402
import s5c_pseudo  # noqa: E402
import s5c_unfold  # noqa: E402
import s5n_pseudo  # noqa: E402
import s5e_trace  # noqa: E402

AXES = ("pt", "pz", "eavail", "q3", "W")
EDGES = [np.asarray(pvl_lib.FINE[a], float) for a in AXES]
SHAPE = tuple(len(e) - 1 for e in EDGES)
N_FINE = 65856
SEEDS = (991000, 994001, 994002, 994003, 994004, 994005, 994006, 994007)  # typed here, not read from the code
TRUTHS = ("gibuu", "q3", "nuwro", "genie_mec")
DECLARED = {(a, t, s) for a in ("B0", "OD") for t in TRUTHS for s in SEEDS} | \
    {("CA", "gibuu", s) for s in SEEDS} | {("B0", "nominal", s) for s in SEEDS} | \
    {(a, t, 991000) for a in ("MO", "OP") for t in TRUTHS} | {("B0u", "gibuu", 991000)}
DRY = {("B0", "gibuu", 991000), ("OD", "gibuu", 991000), ("B0", "gibuu", 994001), ("OD", "gibuu", 994001),
       ("CA", "gibuu", 991000), ("OP", "gibuu", 991000), ("B0u", "gibuu", 991000), ("B0", "nominal", 991000)}


def points(cells, rng):
    """One made-up truth point strictly inside each given fine cell (flat C index)."""
    idx = np.unravel_index(np.asarray(cells), SHAPE)
    lo = np.column_stack([EDGES[k][i] for k, i in enumerate(idx)])
    hi = np.column_stack([np.minimum(EDGES[k][i + 1], EDGES[k][i] + 3.0) for k, i in enumerate(idx)])
    return lo + (hi - lo) * rng.uniform(0.05, 0.95, lo.shape)


def reported_cells(n, rng):
    fm = T._fine_map()
    centre = np.unravel_index(np.arange(N_FINE), SHAPE)
    near = (fm >= 0) & (centre[1] < 12) & (centre[2] < 6) & (centre[3] < 6) & (centre[4] < 5)
    return rng.choice(np.flatnonzero(near), n, replace=False)


# ============================================================================================ the arms
def fine_cell(gen):
    """The flat fine cell of each truth point, -1 off the grid: made here, not by the code under test."""
    on = np.all([(x >= e[0]) & (x <= e[-1]) for x, e in zip(gen.T, EDGES)], axis=0)
    idx = [np.clip(np.digitize(x, e) - 1, 0, len(e) - 2) for x, e in zip(gen.T, EDGES)]
    return np.where(on, np.ravel_multi_index(idx, SHAPE), -1)


class Arms(unittest.TestCase):
    """The arms on one made-up unfold with cells of 60, 20, 19 and 0 detected events and events off the grid."""

    @classmethod
    def setUpClass(cls):
        rng = np.random.default_rng(3)
        cls.big, cls.at20, cls.at19, cls.at0, cls.fill = np.split(reported_cells(24, rng), [1, 2, 3, 4])
        cell, det = [], []
        for c, nd, nm in ((cls.big[0], 60, 30), (cls.at20[0], 20, 9), (cls.at19[0], 19, 8), (cls.at0[0], 0, 6),
                          *((c, 30, 15) for c in cls.fill)):
            cell += [c] * (nd + nm)
            det += [True] * nd + [False] * nm
        gen, det = points(cell, rng), np.array(det)
        off = points([cls.big[0]] * 14, rng)
        off[:, 0] = 5.0  # past the last pT edge
        no_truth = points([cls.at19[0]] * 5, rng)  # reconstructed, but outside the truth selection: not "detected"
        cls.gen = np.vstack([gen, off, no_truth])
        n = len(cls.gen)
        pt = np.r_[np.ones(n - 5, bool), np.zeros(5, bool)]
        order = rng.permutation(n)
        cls.gen, pt = cls.gen[order], pt[order]
        pr = np.r_[det, np.arange(14) < 7, np.ones(5, bool)][order]
        reco = cls.gen * rng.normal(1.0, 0.05, cls.gen.shape)
        wt = rng.uniform(0.5, 1.5, n)
        cls.r = rng.uniform(0.6, 1.6, n)
        ofin, _ = np.histogramdd(cls.gen[pt], bins=EDGES, weights=wt[pt])
        cls.unf = {"MCgen": cls.gen, "MCreco": reco, "pass_reco": pr, "pass_truth": pt, "w_truth": wt,
                   "w_reco": wt * rng.uniform(0.9, 1.1, n), "denom_nd": ofin * 1.4, "flux": rng.uniform(1, 2, 14) * 1e-4,
                   "data_pot": 1e21, "n_nucleons": 1e30, "edges": EDGES, "measured": reco[pr],
                   "measured_weights": (wt * cls.r)[pr]}
        cls.fm, cls.M16 = T._fine_map(), T._cell_matrix()
        cls.pr, cls.wt, cls.rt = pr[pt], wt[pt], cls.r[pt]
        cls.cell = fine_cell(cls.gen[pt])

    def traced(self, arm, iters=5, r=None, unf=None):
        """One traced unfold; keeps every iteration's w_pull, new_w, starting w_push and the regressor's stand-in."""
        unf = self.unf if unf is None else unf
        r = self.r if r is None else r
        rec, seen, reg = MA.MetRecorder(unf, r, self.M16, self.fm, iters), [], []
        on_iteration, make = rec.on_iteration, onc.make_estimators

        def keep(k, w_pull, w_push, new_w):
            seen.append((w_pull.copy(), new_w.copy(), w_push.copy()))
            on_iteration(k, w_pull, w_push, new_w)

        def make_kept(*a, **k):
            out = make(*a, **k)
            reg.append(out[2])
            return out
        rec.on_iteration, onc.make_estimators = keep, make_kept
        try:
            xs, _, tr = MA.traced_unfold(unf, rec, 42, 1, iters, arm, r)
        finally:
            onc.make_estimators = make
        return xs, rec.arrays(tr), tr, seen, reg[0]

    def test_the_made_up_cells_are_as_meant(self):
        n = np.bincount(self.cell[self.pr & (self.cell >= 0)], minlength=N_FINE)
        self.assertEqual([int(n[c[0]]) for c in (self.big, self.at20, self.at19, self.at0)], [60, 20, 19, 0])
        self.assertEqual(int(np.sum((self.cell < 0) & ~self.pr)), 7)

    def test_od_detected_events_get_r_and_missed_ones_the_regressors_own_value(self):
        _, _, tr, seen, reg = self.traced("OD")
        self.assertEqual((len(seen), len(reg.predictions)), (5, 5))
        w_push = np.ones(len(self.pr))
        for (w_pull, new_w, after), said in zip(seen, reg.predictions):
            self.assertLessEqual(np.max(np.abs(w_pull[self.pr] / self.rt[self.pr] - 1)), 1e-12)
            self.assertEqual(new_w[~self.pr].tobytes(), said.tobytes())
            np.testing.assert_array_equal(w_pull[~self.pr], w_push[~self.pr] * said)
            w_push = after
        self.assertGreater(np.max(np.abs(seen[-1][0][~self.pr] / self.rt[~self.pr] - 1)), 0.01)  # missed: not r
        np.testing.assert_allclose(reg.fits[1], self.rt[self.pr] / seen[0][2][self.pr], rtol=1e-12)  # fitted to r/w_push
        self.assertEqual(tr.evidence["fill_is_regressors"], [True] * 5)

    def test_the_regressor_is_fitted_as_the_loop_fits_it(self):
        """D18: on the detected events' truth, without weights, in every arm that uses it."""
        gen = self.unf["MCgen"][self.unf["pass_truth"]][self.pr]
        for arm in ("B0", "OD", "CA"):
            _, _, _, seen, reg = self.traced(arm)
            self.assertEqual(len(reg.given), 5)
            for (X, w), y, (_, new_w, _) in zip(reg.given, reg.fits, seen):
                self.assertIsNone(w, arm)
                np.testing.assert_array_equal(X, gen)
                np.testing.assert_array_equal(y, new_w[self.pr])

    def push_of(self, small):
        """Step 2's stand-in gives detected event 0 a push weight of ``small`` from iteration 1 on, as the loop reads it."""
        make, first = onc.make_estimators, int(np.flatnonzero(self.pr)[0])

        def make_small(*a, **k):
            ests = make(*a, **k)
            proba = ests[1].predict_proba

            def predict_proba(X):
                p = proba(X)[:, 1]
                p[first] = small / (1 + small)
                return np.column_stack([1 - p, p])
            ests[1].predict_proba = predict_proba
            return ests
        return make_small, first

    def test_od_is_exact_for_a_small_push_weight(self):
        """D3: r / w_push of 1e5, where p / (1 - p) is off by more than 1e-12, and past the loop's clip at 1e6."""
        for small, clipped in ((1e-5, 0), (1e-7, 1)):
            make, (onc.make_estimators, first) = onc.make_estimators, self.push_of(small)
            r = self.r.copy()
            r[np.flatnonzero(self.unf["pass_truth"])[first]] = 2.0
            try:
                _, p, tr, seen, _ = self.traced("OD", r=r)
            finally:
                onc.make_estimators = make
            for w_pull, _, _ in seen:
                self.assertLessEqual(abs(w_pull[first] / 2.0 - 1), 1e-12)
            self.assertGreater(seen[1][1][first], 1e5)
            self.assertLess(max(tr.evidence["max_rel_oracle"]), 1e-15)
            self.assertEqual(p["clip_step1"][1:, 1].tolist(), [clipped] * 4)
        self.assertEqual(onc._reweight.__module__, "omnifold_nn_core")

    def test_an_unfolding_half_without_missed_events(self):
        """D12: the loop doesn't ask the regressor then."""
        pt = self.unf["pass_truth"]
        unf = {**self.unf, "pass_reco": self.unf["pass_reco"] | pt}
        r = self.r[pt]
        for arm in ("OD", "CA"):
            pr = self.pr
            self.pr = np.ones(len(pr), bool)
            try:
                _, p, _, seen, reg = self.traced(arm, unf=unf)
            finally:
                self.pr = pr
            self.assertEqual((len(reg.predictions), int(p["n_miss"].sum())), (0, 0))
            if arm == "OD":
                np.testing.assert_allclose(seen[-1][0], r, rtol=1e-12)

    def test_a_million_missed_events_at_the_detected_mean_pass_the_control(self):
        """D4: CA's saved product, through the recorder and the control, with equal weights and weights stored in 32 bits."""
        n, tflat = 10 ** 6, np.zeros(10 ** 6 + 20, int)
        det = np.arange(n + 20) < 20
        for w in (0.9, float(np.float32(0.9)), 0.1):
            wt = np.where(det, 1.0, w)
            t = types.SimpleNamespace(tflat=tflat, pr=det, w_truth=wt, ncell=1, max_rel_close=0.0)
            pull = np.full(n + 20, MA.MetTracer.detected_mean(t, np.full(20, 1.3))[0])
            p = {"n_det": np.array([20])}
            for s, side in (("det", det), ("miss", ~det)):
                p[f"wt_{s}"], _ = MA.MetRecorder.split(t, wt, side)
                p[f"wtpull_{s}"] = MA.MetRecorder.split(t, wt * pull, side)[0][None]
            dev, _ = M.arm_deviation(p, {"max_abs_ca": [0.0], "fill_is_regressors": [True]}, "CA")
            self.assertLessEqual(dev, 7e-16 * 1.3, w)  # met_arms.cell_sums: 6u; the declared limit is 1e-12

    def test_the_cell_sums_are_the_exact_ones(self):
        """D4: against math.fsum, with weights over many orders of magnitude and a few negative ones."""
        rng = np.random.default_rng(5)
        w, cell = rng.lognormal(0, 2, 40000) * rng.choice([1, 1, 1, -0.1], 40000), rng.integers(-1, 20, 40000)
        got = MA.cell_sums(cell, w, 20)
        for c in range(20):
            exact = math.fsum(w[cell == c])
            self.assertLessEqual(abs(got[c] / exact - 1), 4e-16)
        np.testing.assert_array_equal(MA.cell_sums(cell, np.zeros(40000), 20), np.zeros(20))

    def test_ca_gives_the_detected_mean_from_20_events_on_and_nothing_else(self):
        _, p, tr, seen, reg = self.traced("CA")
        kept = 0
        for i, ((w_pull, new_w, _), said) in enumerate(zip(seen, reg.predictions)):
            raw = np.zeros(len(self.pr))
            raw[~self.pr] = said
            kept = 0
            for c in np.unique(self.cell):
                det, miss = (self.cell == c) & self.pr, (self.cell == c) & ~self.pr
                if c >= 0 and det.sum() >= 20:
                    m_det = np.sum(self.wt[det] * w_pull[det]) / np.sum(self.wt[det])
                    m_miss = np.sum(self.wt[miss] * w_pull[miss]) / np.sum(self.wt[miss])
                    self.assertLessEqual(abs(m_miss - m_det), 1e-12, f"iteration {i + 1}, cell {c}")
                else:  # 19 detected events, none, or off the grid
                    self.assertEqual(new_w[miss].tobytes(), raw[miss].tobytes(), f"iteration {i + 1}, cell {c}")
                    kept += int(miss.sum())
        self.assertEqual(kept, 8 + 6 + 7)
        self.assertEqual(tr.evidence["ca_missed_kept"], kept)
        on = (p["n_det"] >= 20) & (p["wt_miss"] > 0)
        self.assertEqual(int(on.sum()), 22)
        gap = p["wtpull_miss"][:, on] / p["wt_miss"][on] - p["wtpull_det"][:, on] / p["wt_det"][on]
        self.assertLessEqual(np.max(np.abs(gap)), 1e-12)

    def test_ca_uses_no_true_weight(self):
        a, b = self.traced("CA", 2), self.traced("CA", 2, r=self.r[::-1].copy())
        self.assertEqual(a[0].tobytes(), b[0].tobytes())

    def test_b0_traced_is_the_untraced_unfold_bit_for_bit(self):
        plain, _ = s5c_unfold.unfold(self.unf, "deterministic", 42, 1, 5)
        self.assertTrue(T.same(self.traced("B0")[0], plain)["pass"])
        for arm in ("OD", "CA"):  # the comparison can fail
            self.assertFalse(T.same(self.traced(arm)[0], plain)["pass"], arm)

    def test_b0_mo_and_op_are_tier_3s_own(self):
        for arm in ("B0", "MO", "OP"):
            k = MA.ITERS[arm]
            rec = A.ArmRecorder(self.unf, self.r, self.M16, self.fm, k)
            xs, _, tr = A.traced_unfold_arm(self.unf, rec, 42, 1, k, arm, self.r)
            mine, p, tr_m, _, _ = self.traced(arm, k)
            self.assertTrue(T.same(mine, xs)["pass"], arm)
            for name, x in rec.arrays(tr).items():
                self.assertTrue(T.same(p[name], x)["pass"], f"{arm} {name}")
            self.assertEqual(tr_m.evidence["max_rel_oracle"], tr.evidence["max_rel_oracle"])

    def test_the_fine_cell_sums_add_up_to_the_events(self):
        for arm in ("B0", "OD", "CA", "OP"):
            k = MA.ITERS[arm]
            _, p, _, seen, _ = self.traced(arm, k)
            for s, side in (("det", self.pr), ("miss", ~self.pr)):
                self.assertEqual(int(p[f"n_{s}"].sum() + p[f"n_off_{s}"]), int(side.sum()))
                self.assertEqual(int(p[f"n_off_{s}"]), 7)
                np.testing.assert_array_equal(p[f"n_{s}"], np.bincount(self.cell[side & (self.cell >= 0)], minlength=N_FINE))
                for name, w in [("wt", self.wt), ("wtr", self.wt * self.rt)] + \
                        [(i, self.wt * w_pull) for i, (w_pull, _, _) in enumerate(seen)]:
                    cells, off = (p[f"wtpull_{s}"][name], p[f"wtpull_off_{s}"][name]) if isinstance(name, int) else \
                        (p[f"{name}_{s}"], p[f"{name}_off_{s}"])
                    self.assertAlmostEqual(float(cells.sum() + off) / float(w[side].sum()), 1.0, delta=1e-12)
                    for c in np.unique(self.cell[self.cell >= 0]):  # D19: every cell, not one
                        self.assertAlmostEqual(cells[c], math.fsum(w[side & (self.cell == c)]), delta=1e-12)
                    self.assertEqual(np.count_nonzero(cells), len(np.unique(self.cell[side & (self.cell >= 0)])))

    def test_the_sums_convert_to_the_sixteen_cells(self):
        _, p, _, _, _ = self.traced("B0")
        for i in range(5):
            np.testing.assert_allclose(MA.to_cells(p, p["wtpull_det"][i] + p["wtpull_miss"][i]), p["X16_pull"][i], rtol=1e-12)
        self.assertGreater(np.count_nonzero(p["X16_pull"][0]), 5)

    def test_an_arm_that_breaks_its_own_rule_stops(self):
        saved = MA.MetTracer.detected_mean, A.ArmTracer.oracle_new_w
        calls = []

        def drifting(self, w):  # right when the fill is built, off by 1e-9 when it is checked
            calls.append(1)
            return saved[0](self, w) * (1 + 1e-9 * (len(calls) % 2 == 0))
        MA.MetTracer.detected_mean = drifting
        A.ArmTracer.oracle_new_w = lambda self, pass_side: saved[1](self, pass_side) * (1 + 1e-9)
        try:
            for arm in ("CA", "OD", "MO"):
                with self.assertRaises(s5e_trace.TraceError, msg=arm):
                    self.traced(arm, 2)
        finally:
            MA.MetTracer.detected_mean, A.ArmTracer.oracle_new_w = saved

    def test_a_supported_cell_without_weight_an_unknown_arm_and_a_bad_r_stop(self):
        w = self.unf["w_truth"].copy()
        inside = np.zeros(len(w), bool)
        inside[np.flatnonzero(self.unf["pass_truth"])[self.cell == self.at20[0]]] = True
        w[inside & self.unf["pass_reco"]] = 0.0
        with self.assertRaisesRegex(s5e_trace.TraceError, "hold no weight"):
            self.traced("CA", 2, unf={**self.unf, "w_truth": w})
        with self.assertRaises(ValueError):
            self.traced("MW", 2)
        with self.assertRaises(s5e_trace.TraceError):
            self.traced("OD", 2, r=np.where(np.arange(len(self.r)) == 0, 0.0, self.r) * self.unf["pass_truth"])


# ============================================================================================ the design
class Design(unittest.TestCase):
    def test_the_89_tasks(self):
        tasks = M.all_tasks()
        self.assertEqual((len(tasks), len(set(tasks))), (89, 89))
        self.assertEqual(set(tasks), DECLARED)
        self.assertEqual({t for t in tasks if M.job_of(*t) == "dry"}, DRY)
        self.assertEqual([len(M.job_tasks(j)) for j in ("dry", "main")], [8, 81])
        self.assertEqual(M.SEEDS, SEEDS)
        self.assertEqual(M.ITERS, {"B0": 5, "OD": 5, "CA": 5, "MO": 5, "OP": 2, "B0u": 5})
        self.assertEqual((M.MA.MIN_DETECTED, M.DECLARATION_SHA256),
                         (20, "1fc9f2c603d1f3e2288a26a945ada94275406154f9c177f58cb69d8eeb20ba3c"))

    def test_a_task_list_of_another_size_refuses(self):
        saved = M.SEEDS
        for seeds in (saved[:7], saved[:7] + saved[:1], saved + (994008,)):
            M.SEEDS = seeds
            try:
                with self.assertRaises(M.Refused):
                    M.all_tasks()
            finally:
                M.SEEDS = saved

    def test_the_packed_time_fits_both_limits(self):
        p = M.price()
        self.assertEqual((M.TASK_S, M.LANES), (900.0, 8))
        self.assertEqual((p["dry"]["wall_h"], p["main"]["wall_h"]), (0.25, 2.75))
        self.assertTrue(all(v["wall_h"] < v["limit_h"] for v in p.values()))
        self.assertEqual(M.JOB_LIMIT_H, {"dry": 0.75, "main": 3.0, "partb": 1.0})  # 4.75, the cap
        for job, want in (("dry", "0:45:00"), ("main", "3:00:00"), ("partb", "1:00:00")):
            with contextlib.redirect_stdout(io.StringIO()) as out:
                self.assertEqual(M.main(["limit", job]), 0)
            self.assertEqual(out.getvalue().strip(), want)

    def test_the_nominal_file_is_all_ones(self):
        d = json.loads((REPO / M.HYPOTHESIS).read_text())
        self.assertEqual((len(d["rho"]), set(d["rho"])), (243, {1.0}))
        gen = points(np.arange(0, N_FINE, 97), np.random.default_rng(0))
        import s5p_truths
        self.assertEqual(set(s5p_truths.hypothesis_weight(gen, EDGES, np.ones(len(gen)), d)), {1.0})

    def test_the_input_pins_are_the_139_mev_lists(self):
        M.check_139()
        self.assertEqual(M.pin_of("of_inputs_5d"), "3fcf34c28da5c79ed174a87b2e4342a37d448c64721712c09333402e7685aa0f")
        self.assertEqual(M.pin_of("bkg_dump"), "d1ea28f5b593bf1fe2682c47b5fe76a26cb0a9898c422fbf58d19a2df7f6500a")
        self.assertEqual(M.pin_of("bank_cv"), "a91ada468314a2183bdd77d17cbcee6ef6357c58dee7c7377838f38d758ea8cd")
        self.assertEqual([M.pin_of(f"ratio_{t}")[:8] for t in ("gibuu", "nuwro", "genie_mec")],
                         ["99b3c379", "87c87d69", "ed06b388"])

    def test_the_ratio_files_were_made_at_the_139_mev_mass(self):
        """D8: read from the output of the job that made them; a wrong or missing mass, or another file, refuses."""
        text = (REPO / M.MASS_LOG).read_text()
        gibuu = next(x for x in text.splitlines() if x.startswith("[C-DEF] vertex gibuu"))
        cases = {"as it is": text, "0.135": text.replace("vertex nuwro: m_pi 0.13957", "vertex nuwro: m_pi 0.135"),
                 "0.1396": text.replace("reference: m_pi 0.13957 ", "reference: m_pi 0.1396 "),
                 "no GiBUU line": text.replace(gibuu + "\n", ""),
                 "twice": text + gibuu.replace("0.13957", "0.135") + "\n",
                 "not passed": text.replace("[C-DEF] PASS", "[C-DEF] REFUSED"),
                 "another file": text.replace(M.pin_of("ratio_gibuu"), "0" * 64),
                 "another rung": text.replace("./ratios/L-5D-PV/nuwro.json", "./ratios/L-EW/nuwro.json"),
                 "failed": text.replace("prep rc=0", "prep rc=1"), "missing": None}
        repo = M.REPO
        for name, content in cases.items():
            self.assertTrue(name == "as it is" or content != text, name)
            with tempfile.TemporaryDirectory() as d:
                for rel in (M.INPUTS_139, M.RATIOS_139, M.MASS_LOG):
                    (Path(d) / rel).parent.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(repo / rel, Path(d) / rel)
                (Path(d) / M.MASS_LOG).unlink()
                if content is not None:
                    (Path(d) / M.MASS_LOG).write_text(content)
                M.REPO = Path(d)
                try:
                    if name == "as it is":
                        M.check_139()
                    else:
                        with self.assertRaises(M.Refused, msg=name):
                            M.check_139()
                finally:
                    M.REPO = repo

    def test_no_135_mev_file_or_digest_is_named_in_the_new_files(self):
        old = [e[k] for e in P.SOURCES for k in ("src", "sha256")] + ["s5c-20260924", "bank_sweep_5d_bkgaware"]
        self.assertGreater(len(old), 8)
        for name in ("met_arms.py", "met_probe.py", "sbatch_met.sh"):
            text = (HERE / name).read_text()
            self.assertEqual([x for x in old if x in text], [], name)

    def test_every_pin_is_checked(self):
        M.P.check_pins(M.CODE_PINS, REPO)
        with tempfile.TemporaryDirectory() as d:
            for rel in M.CODE_PINS:
                (Path(d) / rel).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(REPO / rel, Path(d) / rel)
            M.P.check_pins(M.CODE_PINS, Path(d))
            for rel in M.CODE_PINS:
                keep = (Path(d) / rel).read_bytes()
                (Path(d) / rel).write_bytes(keep + b"\n")
                with self.assertRaisesRegex(M.Refused, re.escape(rel)):
                    M.P.check_pins(M.CODE_PINS, Path(d))
                (Path(d) / rel).write_bytes(keep)


# ============================================================================================ the made-up run
def made_up_inputs(scratch: Path):
    """The six input files at their places under ``scratch``: 2,801 sentinel rows, as the bank's check wants, and 5,000
    made-up events in 40 fine cells."""
    rng = np.random.default_rng(11)
    cells = reported_cells(40, rng)
    gen = np.vstack([points(rng.choice(cells, 4960), rng), points([cells[0]] * 40, rng)])
    gen[-40:, 0] = 5.0  # off the grid
    n_s = 2801
    gen = np.vstack([gen, np.full((n_s, 5), -9999.0)]).astype(np.float32)
    n = len(gen)
    order = rng.permutation(n)
    gen = gen[order]
    sentinel = gen[:, 0] < -9000
    reco = np.where(sentinel[:, None], points(rng.choice(cells, n), rng), gen * rng.normal(1, 0.05, gen.shape)).astype(np.float32)
    pt, pr = rng.uniform(size=n) < 0.97, rng.uniform(size=n) < 0.6
    wt = rng.uniform(0.5, 1.5, n)
    ofin, _ = np.histogramdd(gen[pt].astype(float), bins=EDGES, weights=wt[pt])
    measured = reco[:50].copy()
    bkg = points(rng.choice(cells, 600), rng).astype(np.float32)
    files = {e["role"]: scratch / e["src"][len(M.SCRATCH) + 1:] for e in M.SOURCES}
    for f in files.values():
        f.parent.mkdir(parents=True, exist_ok=True)
    np.savez(files["of_inputs_5d"], MCgen=gen, MCreco=reco, measured=measured, pass_reco=pr, pass_truth=pt, w_truth=wt,
             w_reco=wt * rng.uniform(0.9, 1.1, n), measured_weights=np.ones(50), denom_nd=ofin * 1.4,
             flux=rng.uniform(1, 2, 14) * 1e-4, data_pot=1e21, n_nucleons=1e30, nedges=5, axes=np.array(AXES[2:]),
             **{f"edges_{i}": e for i, e in enumerate(EDGES)})
    np.savez(files["bkg_dump"], bkg_reco=bkg, bkg_w=rng.uniform(0.1, 0.5, 600), bkg_nd=np.zeros(SHAPE))
    np.savez(files["bank_cv"], MCgen=np.where(sentinel[:, None], np.nan, gen), MCreco=reco, pass_reco=pr, pass_truth=pt,
             measured=measured, bkg_cols=bkg)
    for f in M.partb_files()[2:]:  # Part B's weight files, which the dry job opens and never reads
        (scratch / f[len(M.SCRATCH) + 1:]).touch()
    for t in ("gibuu", "nuwro", "genie_mec"):
        ratio = {"schema": "pvl-ratio/1", "axes": list(pvl_lib.RUNGS["L-5D-PV"][1]), "r": rng.uniform(0.6, 1.7, N_FINE).tolist()}
        files[f"ratio_{t}"].write_text(json.dumps(ratio))
    return {role: P.sha256_path(f) for role, f in files.items()}


class MadeUp:
    """A git deploy with the pinned files and the new ones, where the inputs' folder and digests are the made-up ones."""

    def __init__(self, root: Path):
        self.root, self.scratch, self.deploy = root, root / "scratch", root / "deploy"
        new = made_up_inputs(self.scratch)
        swap = {M.pin_of(role): sha for role, sha in new.items()}
        for rel in (*M.CODE_PINS, *(f"nd-unfolding/missed_event/{n}" for n in ("met_arms.py", "met_probe.py", "sbatch_met.sh"))):
            (self.deploy / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(REPO / rel, self.deploy / rel)
        for rel in (M.INPUTS_139, M.RATIOS_139, M.MASS_LOG):
            swap[M.CODE_PINS[rel]] = self.replace(rel, swap)
        self.replace("nd-unfolding/missed_event/met_probe.py", {**swap, f'"{M.SCRATCH}"': f'"{self.scratch}"'})
        (self.deploy / "setup_salloc_env.sh").write_text("true\n")
        self.pin = self.commit()
        spec = importlib.util.spec_from_file_location("met_probe_made_up", self.deploy / "nd-unfolding/missed_event/met_probe.py")
        self.M = importlib.util.module_from_spec(spec)
        path = list(sys.path)
        spec.loader.exec_module(self.M)
        sys.path[:] = path

    def replace(self, rel, swap):
        f = self.deploy / rel
        text = f.read_text()
        for a, b in swap.items():
            text = text.replace(a, b)
        f.write_text(text)
        return P.sha256_path(f)

    def commit(self):
        env = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t",
               "GIT_COMMITTER_EMAIL": "t@t"}
        for c in (["init", "-q"], ["add", "-A"], ["commit", "-qm", "deploy"]):
            subprocess.run(["git", "-C", str(self.deploy), *c], check=True, env=env, capture_output=True, timeout=60)
        return subprocess.run(["git", "-C", str(self.deploy), "rev-parse", "HEAD"], capture_output=True, text=True,
                              check=True, timeout=60).stdout.strip()

    def call(self, *argv):
        """``met_probe.main`` in the deploy: (return code, everything it printed on either stream)."""
        out, cwd = io.StringIO(), os.getcwd()
        os.chdir(self.deploy)
        try:
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
                try:
                    rc = self.M.main([str(x) for x in argv])
                except SystemExit as e:
                    rc = e.code
        finally:
            os.chdir(cwd)
        return rc, out.getvalue()

    def prepare(self, out: Path):
        """The queues and the manifest, as the operator writes them."""
        return [self.call("tasks", "--run-dir", out), self.call("manifest", "--run-dir", out)]

    def lines(self, out: Path, job: str):
        return {ln.split("\t")[0]: ln.split("\t")[4:] for ln in (out / "queues" / f"{job}.tsv").read_text().splitlines()
                if not ln.startswith("#")}


NUM = r"[0-9.]+(?:e-[0-9]+)?"
ALLOWED = [re.compile(p) for p in (  # every line the code may print, whole: a line that is not here fails
    r'\{"out": "met_[A-Za-z0-9_]+\.npz", "rc": 0, "seconds": [0-9.]+\}',  # the runner's own line
    r'\{"queued": \{"dry": 8, "main": 81\}\}', r'\{"staged": 6\}',
    r'\{"control": "(?:product|inputs-139|same-estimator|same-truth|OD|CA|MO-OP|sums)", "pass": true, "checked": [0-9]+, '
    rf'"largest_deviation": ({NUM}), "failed": 0(?:, "missed_kept": [0-9]+)?\}}',
    r'\{"job": "(?:dry|main)", "tasks": [0-9]+, "pass": true\}',
    r'\[met\] mode=(?:dry|main|partb) job= host=\S+ pin=[0-9a-f]{40} (?:lanes=\d )?limit=[0-9:]+ start=[0-9TZ:-]+',
    r'\[met\] (?:queue|partb) rc=0 end=[0-9TZ:-]+', r'\[met\] done')]
RUN: dict = {}


def made_up() -> MadeUp:
    if "deploy" not in RUN:
        RUN["deploy"] = MadeUp(Path(TMP.name).resolve())
    return RUN["deploy"]


def full_run():
    """All 89 tasks on the made-up inputs through ``main``, as the job script calls it, and both control checks."""
    if "out" not in RUN:
        d = made_up()
        out = Path(TMP.name).resolve() / "out"
        said = d.prepare(out) + [d.call("preflight", "--run-dir", out, "--job", "dry"), d.call("stage", "--run-dir", out)]
        for job in ("dry", "main"):
            said += [d.call("preflight", "--run-dir", out, "--job", job), d.call("verify-stage", "--run-dir", out)]
            said += [d.call(*argv) for argv in d.lines(out, job).values()]
            said += [d.call("controls", "--run-dir", out, "--job", job, "--out", out / f"controls-{job}.json")]
        RUN.update(out=out, said=said)
    return made_up(), RUN["out"], RUN["said"]


class FullRun(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d, cls.out, cls.said = full_run()

    def load(self, arm, truth, seed):
        return M.load_product(M.product_path(self.out / "runs", arm, truth, seed))

    def test_every_task_ran_and_every_control_passed(self):
        self.assertEqual([(rc, text) for rc, text in self.said if rc != 0], [])
        self.assertEqual(len(list((self.out / "runs").rglob("*.npz"))), 89)
        res = json.loads((self.out / "controls-main.json").read_text())
        self.assertTrue(res["pass"])
        self.assertEqual({k: v["checked"] for k, v in res["controls"].items()},
                         {"product": 89, "inputs-139": 1, "same-estimator": 1, "same-truth": 48, "OD": 32, "CA": 8, "MO-OP": 8, "sums": 88})
        self.assertGreater(res["controls"]["CA"]["missed_kept"], 0)

    def test_nothing_printed_is_an_error_a_spread_or_a_weight_sum(self):
        """REQUIRED (section 11, item 2): every line of the whole run is on the closed list, and the only free numbers
        are times, counts and control deviations within the controls' limits."""
        n = 0
        for _, text in self.said:
            for line in text.splitlines():
                hit = next((m for m in (p.fullmatch(line) for p in ALLOWED) if m), None)
                self.assertIsNotNone(hit, f"a line that is not on the list: {line!r}")
                if hit.groups():
                    self.assertLessEqual(float(hit.group(1)), 1e-10, line)
                n += 1
        self.assertEqual(n, 1 + 1 + 89 + 2 * 9)
        for job in ("dry", "main"):
            res = json.loads((self.out / f"controls-{job}.json").read_text())
            self.assertEqual({k for c in res["controls"].values() for k in c},
                             {"pass", "checked", "largest_deviation", "failed", "missed_kept"})

    def test_say_refuses_an_error(self):
        for rec in ({"rms": 0.1}, {"job": "dry", "spread": 0.1}, {"weight": 3.0},
                    {"missed_kept": 0.125}, {"checked": True}, {"job": "0.013"}, {"control": "error 0.013"},
                    {"pass": 0.013}, {"queued": {"dry": 8, "main": 0.5}}, {"largest_deviation": "0.013"}):  # D17: the value too
            with contextlib.redirect_stdout(io.StringIO()) as out, self.assertRaises(RuntimeError):
                M.say(**rec)
            self.assertEqual(out.getvalue(), "")

    def test_a_product_holds_the_declared_arrays_and_record(self):
        for arm, truth, seed in (("B0", "gibuu", 994007), ("OD", "q3", 994003), ("CA", "gibuu", 991000), ("OP", "nuwro", 991000)):
            p, meta = self.load(arm, truth, seed)
            k = 2 if arm == "OP" else 5
            for s in ("det", "miss"):
                for name, shape in ((f"n_{s}", (N_FINE,)), (f"wt_{s}", (N_FINE,)), (f"wtr_{s}", (N_FINE,)),
                                    (f"wtpull_{s}", (k, N_FINE)), (f"n_off_{s}", ()), (f"wtpull_off_{s}", (k,))):
                    self.assertEqual(p[name].shape, shape, name)
                    self.assertGreater(np.sum(p[name]), 0, name)
            for name in ("completeness", "flux", "data_pot", "n_nucleons", "cell_of_fine"):
                self.assertIn(name, p)
            m = meta["met"]
            self.assertEqual((m["arm"], m["truth"], m["seed"], m["iters"], m["declaration_sha256"]),
                             (arm, truth, seed, k, M.DECLARATION_SHA256))
            self.assertEqual(m["input_sha256"]["of_inputs_5d"], self.d.M.pin_of("of_inputs_5d"))
            self.assertEqual(set(m["code_sha256"]), set(M.CODE_PINS) | {"nd-unfolding/missed_event/met_arms.py",
                                                                          "nd-unfolding/missed_event/met_probe.py"})
        p, _ = self.load("B0u", "gibuu", 991000)
        self.assertEqual(set(p), {"xsec_flat", "xtrue_flat"})

    def test_the_docstring_names_every_array_and_field(self):
        doc = M.__doc__
        for arm in M.ARMS:
            for name in M.product_arrays(arm):
                name = re.sub(r"_(det|miss)$", "_<s>", name)
                self.assertRegex(doc, rf"(?m)[ ]{re.escape(name)}[ ,]", name)
        for field in self.load("CA", "gibuu", 991000)[1]["met"]:
            self.assertRegex(doc, rf"(?m)^[ ].*\b{field}\b", field)

    def test_a_products_sums_are_the_inputs_own(self):
        """The counts and sums of w_truth and w_truth x r, made again from the input files alone."""
        z = np.load(self.d.scratch / M.EVENT_FILE[len(M.SCRATCH) + 1:])
        a = ~s5c_pseudo.half_mask(len(z["MCgen"]), s5c_pseudo.split_key_for(994002)) & z["pass_truth"]
        ratio = json.loads((self.d.scratch / M._RATIO_DIR / "nuwro.json").read_text())
        gen = z["MCgen"].astype(float)
        r = pvl_lib.row_weight(gen, AXES, ratio, z["pass_truth"])
        p, _ = self.load("B0", "nuwro", 994002)
        for s, side in (("det", z["pass_reco"]), ("miss", ~z["pass_reco"])):
            for name, w in (("n", np.ones(len(r))), ("wt", 2 * z["w_truth"]), ("wtr", 2 * z["w_truth"] * r)):
                h, _ = np.histogramdd(gen[a & side], bins=EDGES, weights=w[a & side])
                np.testing.assert_allclose(p[f"{name}_{s}"], h.ravel(), rtol=1e-12)
                self.assertAlmostEqual(float(p[f"{name}_{s}"].sum() + p[f"{name}_off_{s}"]) / w[a & side].sum(), 1, delta=1e-12)

    def test_the_truths_are_the_declared_ones(self):
        for truth, amp, kind in (("gibuu", 1.0, "pvl_ratio"), ("q3", 0.3, "q3_given_eavail_w"), ("nominal", None, None)):
            p, meta = self.load("B0", truth, 991000)
            alt = meta["alternative"]
            self.assertEqual((alt and alt["amplitude"], alt and alt["truth"]), (amp, kind))
            r = (p["wtr_det"] + p["wtr_miss"])[p["n_det"] + p["n_miss"] > 0] / (p["wt_det"] + p["wt_miss"])[p["n_det"] + p["n_miss"] > 0]
            self.assertEqual(bool(np.allclose(r, 1, atol=1e-12)), truth == "nominal")

    def test_every_project_file_the_run_loaded_is_pinned(self):
        """Every module of the project in this process, after the 89 tasks, the staging and the controls."""
        own = {"met_arms.py", "met_probe.py", "test_met_probe.py"}
        seen = set()
        for m in list(sys.modules.values()):
            f = getattr(m, "__file__", None)
            for root in (REPO, self.d.deploy):
                if f and Path(f).resolve().is_relative_to(root.resolve()) and Path(f).name not in own:
                    seen.add(str(Path(f).resolve().relative_to(root.resolve())))
        self.assertIn("nd-unfolding/s5p_nullexp.py", seen)
        data = {M.H2_DEFINITION, M.HYPOTHESIS, M.NO_RATIO, M.INPUTS_139, M.RATIOS_139, M.MASS_LOG}
        self.assertEqual(seen, set(M.CODE_PINS) - data)

    # -- the controls can fail ------------------------------------------------------------------------------------
    def tampered(self, task, change=None, meta_change=None, content=None):
        """The dry job's failed controls after one product was changed (None: removed, or replaced by ``content``)."""
        with tempfile.TemporaryDirectory() as t:
            for x in DRY:
                f = M.product_path(Path(t) / "runs", *x)
                f.parent.mkdir(parents=True, exist_ok=True)
                f.symlink_to(M.product_path(self.out / "runs", *x))
            f = M.product_path(Path(t) / "runs", *task)
            p, meta = self.load(*task)
            f.unlink()
            if change is not None:
                change(p)
                if meta_change:
                    meta_change(meta)
                np.savez(f, **p, meta=json.dumps(meta))
            if content is not None:
                f.write_bytes(content)
            res = self.d.M.controls(Path(t), "dry")
            self.assertEqual(res["pass"], all(c["pass"] for c in res["controls"].values()))
            return {k for k, c in res["controls"].items() if not c["pass"]}

    def test_the_controls_fail_on_a_changed_product(self):
        def bump(name, at, by):
            def change(p):
                p[name] = p[name].copy()
                i = np.flatnonzero(p[name].reshape(-1))[at]
                p[name].reshape(-1)[i] = np.nextafter(p[name].reshape(-1)[i], np.inf) if by is None else p[name].reshape(-1)[i] * by
            return change
        od, ca, b0u = ("OD", "gibuu", 994001), ("CA", "gibuu", 991000), ("B0u", "gibuu", 991000)
        self.assertEqual(self.tampered(od, lambda p: None), set())
        self.assertEqual(self.tampered(b0u, bump("xsec_flat", 3, None)), {"same-estimator"})  # one ulp in one cell
        self.assertEqual(self.tampered(od, bump("wt_miss", 3, None)), {"same-truth"})
        self.assertEqual(self.tampered(od, bump("wtpull_det", 3, 1 + 1e-9)), {"OD", "sums"})
        self.assertIn("CA", self.tampered(ca, lambda p: p.update(wtpull_miss=p["wtpull_miss"] * (1 + 1e-9))))
        self.assertEqual(self.tampered(("OP", "gibuu", 991000), bump("wtpull_miss", 0, 1 + 1e-9)), {"MO-OP", "sums"})

    def test_a_pull_weight_moved_from_detected_to_missed_events_fails(self):
        """D1: their sum per cell stays, so only the missed events' own part of Tier 3's cells can show it."""
        def move(p):
            i, c = 2, np.flatnonzero((p["cell_of_fine"] >= 0) & (p["wtpull_det"][2] > 0) & (p["completeness"] > 0))[0]
            by = 1e-3 * p["wtpull_det"][i, c]
            p["wtpull_det"][i, c] -= by
            p["wtpull_miss"][i, c] += by
        self.assertEqual(self.tampered(("B0", "gibuu", 994001), move), {"sums"})

    def test_the_events_off_the_grid_are_controlled_too(self):
        """D2: the arms' rule; D6: the same truth."""
        def off(name, i=...):
            def change(p):
                p[name] = p[name].copy()
                p[name][i] = p[name][i] + 1
            return change
        od, op = ("OD", "gibuu", 994001), ("OP", "gibuu", 991000)
        self.assertEqual(self.tampered(od, off("wtpull_off_det", 0)), {"OD"})
        self.assertEqual(self.tampered(op, off("wtpull_off_miss", 1)), {"MO-OP"})
        for name in ("n_off_miss", "n_off_det", "wt_off_miss", "wtr_off_miss"):
            self.assertEqual(self.tampered(od, off(name)), {"same-truth"}, name)

    def test_a_record_that_is_incomplete_or_not_finite_fails(self):
        """D5, D10, D11, D17: the product is refused with a verdict, and so is each control that needed it (D14)."""
        od, ca, mo = ("OD", "gibuu", 994001), ("CA", "gibuu", 991000), {"product", "same-truth", "sums"}
        nan = float("nan")

        def ev(**kw):
            return lambda m: m["met"]["evidence"].update(kw)

        def drop(*path):
            def change(m):
                for k in path[:-1]:
                    m = m[k]
                del m[path[-1]]
            return change
        checks = ("met", "evidence", "trace_checks")

        def put(value, *path):
            def change(m):
                for k in path[:-1]:
                    m = m[k]
                m[path[-1]] = value
            return change
        odd = {"D5 NaN": ev(max_rel_oracle=[0, nan, 0, 0, 0]), "four of five": ev(max_rel_oracle=[0.0] * 4),
               "NaN closure": ev(max_rel_close=nan), "four fills": ev(fill_is_regressors=[True] * 4),
               "four checks": put(4, *checks, "step1_mc_weights"), "seed": put(994002, "met", "seed"),
               "input": put("0" * 64, "met", "input_sha256", "bkg_dump"), "D10 split": put(1, "split_key"),
               "D10 amplitude": put(0.5, "alternative", "amplitude"), "D10 threads": put(1, "estimator_params", 2, "num_threads"),
               "D10 hypothesis": put("0" * 64, "hypothesis", "sha256"), "D10 not refined": put(False, "refinement", "ran"),
               "D10 noisy": put(False, "development", "expectation"),
               **{f"no {x[-1]}": drop(*x) for x in (
                   ("refinement",), ("met", "input_columns"), ("met", "evidence"), ("met",), ("split_key",),
                   ("met", "evidence", "max_abs_ca"), ("estimator_params",), ("seconds_unfold",))}}
        for name, change in odd.items():
            with self.subTest(name):
                self.assertEqual(self.tampered(od, lambda p: None, change), mo | {"OD"})
        for name, change in {"D11 no max_abs_ca": drop("met", "evidence", "max_abs_ca"),
                             **{f"D17 kept {x}": ev(ca_missed_kept=x) for x in (0.125, 1, None)}}.items():
            with self.subTest(name):
                self.assertEqual(self.tampered(ca, lambda p: None, change), mo | {"CA"})
        self.assertEqual(self.tampered(od, lambda p: None, ev(fill_is_regressors=[True] * 4 + [False])), {"OD"})
        self.assertEqual(self.tampered(od, lambda p: p.pop("wtpull_miss")), mo | {"OD"})

    def test_a_missing_or_cut_file_fails_every_control_that_needs_it(self):
        """D11, D14."""
        od, b0 = ("OD", "gibuu", 994001), ("B0", "gibuu", 991000)
        self.assertEqual(self.tampered(od), {"product", "OD", "same-truth", "sums"})
        self.assertEqual(self.tampered(b0), {"product", "same-estimator", "same-truth", "sums"})
        whole = M.product_path(self.out / "runs", *od).read_bytes()
        for cut in (b"", whole[:200], whole[:-200], whole[:5000] + bytes(500) + whole[5500:]):
            self.assertEqual(self.tampered(od, content=cut), {"product", "OD", "same-truth", "sums"}, len(cut))

    def test_a_nan_is_not_a_small_deviation(self):
        """D5, in the arm's own comparison."""
        p, meta = self.load("OD", "gibuu", 994001)
        ev = {**meta["met"]["evidence"], "max_rel_oracle": [0, float("nan"), 0, 0, 0]}
        self.assertFalse(M.arm_deviation(p, ev, "OD")[0] <= 1e-12)

    def test_the_controls_fail_on_a_file_too_many(self):
        self.assertFalse(self.d.M.controls(self.out, "dry")["pass"])  # the main job's products are beside the dry ones


# ============================================================================================ the refusals
class Refusals(unittest.TestCase):
    """REQUIRED: a wrong arm, truth, seed, iteration count or input is refused before anything is written."""

    @classmethod
    def setUpClass(cls):
        cls.d, cls.old, _ = full_run()
        cls.new = Path(TMP.name).resolve() / "new"  # a run folder that is staged and never run
        cls.d.prepare(cls.new)
        cls.d.call("stage", "--run-dir", cls.new)
        cls.queue = {**cls.d.lines(cls.new, "dry"), **cls.d.lines(cls.new, "main")}

    def tearDown(self):
        self.assertFalse((self.new / "runs").exists())
        self.assertEqual({p.name for p in self.new.iterdir()}, {"manifest.json", "queues", "stage", "stage.json"})

    def refused(self, argv, rc=2, why="refusing"):
        got, text = self.d.call(*argv)
        self.assertEqual(got, rc, text)
        self.assertIn(why, text)

    def edited(self, tid="met_OD_gibuu_s991000", add=(), **change):
        argv = list(self.queue[tid])
        for k, v in change.items():
            argv[argv.index("--" + k.replace("_", "-")) + 1] = str(v)
        return argv + list(add)

    def test_a_wrong_arm_truth_seed_or_iteration_count(self):
        self.refused(self.edited(arm="MW"), why="invalid choice")
        self.refused(self.edited(truth="A7_gibuu"), why="invalid choice")
        self.refused(self.edited(arm="CA"), why="the product of this task")  # another arm's line
        self.refused(self.edited("met_OD_q3_s991000", arm="CA", tag="met_CA_q3", out=self.new / "runs/CA/q3"), why="not a declared task")
        self.refused(self.edited(truth="nuwro", tag="met_OD_nuwro", out=self.new / "runs/OD/nuwro"), why="not the staged")
        self.refused(self.edited(truth="q3", tag="met_OD_q3", out=self.new / "runs/OD/q3"), why="q3_given_eavail_w at amplitude 0.3")
        self.refused(self.edited("met_OD_q3_s991000", alternative_amplitude=0.2), why="amplitude 0.3")
        self.refused(self.edited("met_CA_gibuu_s994007", pseudo_seeds="994008:994008"), why="not a declared task")
        for other in (self.new.parent / "other", self.new / "x" / ".."):  # D15: another study's folder; an odd spelling
            self.refused(self.edited(out=other / "runs/OD/gibuu"), why="the product of this task")
            self.assertFalse(other.exists())
        self.refused(self.edited("met_MO_gibuu_s991000", pseudo_seeds="994001:994001"), why="not a declared task")
        self.refused(self.edited(pseudo_seeds="991000:991001"), why="one declared split")
        for n in (50, 2, 4):
            self.refused(self.edited(iters=n), why="runs 5 iterations")
        self.refused(self.edited("met_OP_gibuu_s991000", iters=5), why="runs 2 iterations")

    def test_a_wrong_setting(self):
        self.refused(self.edited(threads=8), why="thread count 32")
        self.refused(self.edited(mc_fraction="quarter"), why="half of the simulation")
        self.refused(self.edited(add=["--capacity", "400,31"]), why="half of the simulation")
        self.refused(self.edited(add=["--estimator-seed", "43"]), why="the estimator seed")
        self.refused(self.edited(add=["--iters", "50"]), why="more than once")
        self.refused(self.edited(add=["--expect-npz-s", "0" * 64]), why="not the 139.57 MeV files'")
        self.refused([x for x in self.edited() if x != "--expectation"], why="noise-free")
        self.refused(self.edited("met_B0_nominal_s991000", hypothesis="docs/other.json"), why="the hypothesis is")

    def test_a_135_mev_input(self):
        """REQUIRED: the 135 MeV digests, read from FD-PRR's own list, are refused at every door."""
        old = {e["role"]: e for e in P.SOURCES}
        self.refused(self.edited(expect_npz_sha256=old["of_inputs_5d"]["sha256"]), why="not the 139.57 MeV files'")
        self.refused(self.edited(expect_bkg_sha256=old["bkg_dump"]["sha256"]), why="not the 139.57 MeV files'")
        real = {e["role"]: e for e in M.SOURCES}
        for role, was in (("of_inputs_5d", "of_inputs_5d"), ("bkg_dump", "bkg_dump"), ("bank_cv", "bank_cv"),
                          ("ratio_nuwro", "closure_ratio_nuwro")):
            files = [{**e, "sha256": old[was]["sha256"], "src": old[was]["src"]} if e["role"] == role else e for e in M.SOURCES]
            with self.assertRaises(M.Refused):  # as a manifest
                M.check_manifest({**M.manifest(), "files": files})
            rec = {"declaration_sha256": M.DECLARATION_SHA256, "dest": "/s", "files": [{**e, "copy": f"/s/{e['name']}"} for e in files]}
            with self.assertRaises(M.Refused):  # as a stage record
                M.check_stage(rec)
            saved, M.SOURCES = M.SOURCES, files
            try:
                with self.assertRaises(M.Refused):  # as a pin in the code
                    M.check_139()
            finally:
                M.SOURCES = saved
        self.assertEqual(real["of_inputs_5d"], M.SOURCES[0])

    def test_a_file_with_another_content(self):
        cases = {"of_inputs_5d_v2.npz": (4, "input digests differ"), "bkg_dump.npz": (4, "input digests differ"),
                 "bank/cv.npz": (2, "bank_cv"), "ratios/gibuu.json": (2, "alternative")}
        for name, (rc, why) in cases.items():
            f = self.new / "stage" / name
            keep = f.read_bytes()
            f.write_bytes(keep + b" ")
            try:
                self.refused(self.edited(), rc, why)
                self.refused(["verify-stage", "--run-dir", self.new], why="no longer carries its pin")
            finally:
                f.write_bytes(keep)

    def test_a_file_from_another_place_or_another_stage_record(self):
        other = self.old / "stage"
        for opt, path in (("npz", "of_inputs_5d_v2.npz"), ("bkg", "bkg_dump.npz"), ("bank", "bank"), ("alternative", "ratios/gibuu.json")):
            self.refused(self.edited(**{opt: other / path}), why="not the staged")
        self.refused(self.edited(stage=self.new / "none.json"), why="can't be read")
        with tempfile.TemporaryDirectory() as t:
            shutil.copyfile(self.new / "stage.json", Path(t) / "stage.json")
            self.refused(self.edited(stage=Path(t) / "stage.json"), why="not the stage record of its own run folder")

    def test_changed_code_of_this_study(self):
        """D7: met_arms.py and met_probe.py can't be among their own pins; the queue line carries their digest."""
        for name in ("met_arms.py", "met_probe.py"):
            f = self.d.deploy / "nd-unfolding/missed_event" / name
            keep = f.read_bytes()
            f.write_bytes(keep + b"\n")
            try:
                self.refused(self.edited(), why="is not the file this queue was written with")
                self.refused(["preflight", "--run-dir", self.new, "--job", "main"], why="the main queue is not")
            finally:
                f.write_bytes(keep)

    def test_a_wrong_source_is_refused_before_the_dry_job_writes(self):
        """D16: the last of the six files; the retry with the right one passes."""
        f = self.d.scratch / M.SOURCES[-1]["src"][len(M.SCRATCH) + 1:]
        keep = f.read_bytes()
        out = Path(TMP.name).resolve() / "wrong-source"
        self.d.prepare(out)
        f.write_bytes(keep + b" ")
        try:
            self.refused(["preflight", "--run-dir", out, "--job", "dry"], why="ratio_genie_mec")
        finally:
            f.write_bytes(keep)
        self.assertEqual({p.name for p in out.iterdir()}, {"manifest.json", "queues"})
        self.assertEqual(self.d.call("preflight", "--run-dir", out, "--job", "dry"), (0, ""))

    def test_the_checks_of_the_originals_move_no_access_time(self):
        """The dry job's preflight reads the six originals and Part B's arguments two of them, never plainly; a failing
        O_NOATIME open is refused and not retried; a file that changes meanwhile is refused."""
        out = Path(TMP.name).resolve() / "no-plain-read"
        self.d.prepare(out)
        files = [self.d.scratch / e["src"][len(M.SCRATCH) + 1:] for e in M.SOURCES]
        old, new = 1_600_000_000 * 10**9, 1_700_000_000 * 10**9  # read last before it was written: a read moves it
        times = {f: f.stat() for f in files}

        def moved():
            return [f.name for f in files if f.stat().st_atime_ns != old]
        real = os.open
        jobs = {"preflight": (["preflight", "--run-dir", out, "--job", "dry"], [files[0], files[2], *files]),  # opened, read
                "partb-argv": (["partb-argv", "--run-dir", out], [files[0], files[2]])}
        try:
            for f in files:
                os.utime(f, ns=(old, new))
                f.read_bytes()
                self.assertNotEqual(f.stat().st_atime_ns, old, "this disk doesn't record access times: set TMPDIR to one that does")
                os.utime(f, ns=(old, new))
            for name, (argv, read) in jobs.items():
                opened = []

                def record(path, flags, *a, **k):
                    if str(path) in map(str, files):
                        opened.append((Path(path), bool(flags & os.O_NOATIME)))
                    return real(path, flags, *a, **k)
                with mock.patch.object(os, "open", record):
                    rc, text = self.d.call(*argv)
                self.assertEqual((rc, moved()), (0, []), text)
                self.assertEqual(opened, [(f, True) for f in read], name)

                def refuse(path, flags, *a, **k):
                    if str(path) == str(read[-1]) and flags & os.O_NOATIME:
                        raise PermissionError(1, "Operation not permitted", str(path))
                    return real(path, flags, *a, **k)
                with mock.patch.object(os, "open", refuse):
                    self.refused(argv, why="refusing: PermissionError")
                with mock.patch.object(os, "O_NOATIME", None):
                    self.refused(argv, why="refusing a plain read")
                self.assertEqual(moved(), [], name)

                def meanwhile(path, flags, *a, **k):
                    if str(path) == str(read[-1]):
                        read[-1].read_bytes()
                    return real(path, flags, *a, **k)
                with mock.patch.object(os, "open", meanwhile):
                    self.refused(argv, why="['atime_ns'] moved while it was read")
                os.utime(read[-1], ns=(old, new))
        finally:
            for f, st in times.items():
                os.utime(f, ns=(st.st_atime_ns, st.st_mtime_ns))

    def test_the_dry_job_names_every_file_that_part_b_could_not_open(self):
        """All 136 are opened once with O_NOATIME before anything is read, and each failure is named with its reason."""
        import met_partb
        out = Path(TMP.name).resolve() / "not-openable"
        self.d.prepare(out)
        files = [Path(f) for f in self.d.M.partb_files()]
        bank = files[0].parent / "bank_v2"
        names, _ = met_partb.bank_pins(REPO / M.INPUTS_139)
        self.assertEqual(sorted(files), sorted([files[0], bank / "cv.npz",
                                                *(bank / f"{n}_{s}.npy" for n in names for s in ("wt", "tdw"))]))
        denied, missing = files[40], files[-1]
        real, opened, read = os.open, [], []

        def refuse(path, flags, *a, **k):
            if Path(path) in files:
                opened.append((Path(path), bool(flags & os.O_NOATIME)))
            if Path(path) == denied:
                raise PermissionError(1, "Operation not permitted", str(path))
            return real(path, flags, *a, **k)
        missing.unlink()
        try:
            with mock.patch.object(os, "open", refuse), mock.patch.object(self.d.M, "check_sources", read.append):
                rc, text = self.d.call("preflight", "--run-dir", out, "--job", "dry")
        finally:
            missing.touch()
        self.assertEqual((rc, text), (2, "refusing: 2 of Part B's 136 files can't be opened with O_NOATIME:\n"
                                         f"  {denied}: Operation not permitted\n  {missing}: No such file or directory\n"))
        self.assertEqual((opened, read), ([(f, True) for f in files], []))
        handles = [mock.Mock(spec=["close"]) for _ in files]  # nothing but close exists: a read would be an error
        with mock.patch.object(self.d.M.P._ref_g1(), "open_noatime", side_effect=handles):
            self.d.M.check_openable(self.d.M.partb_files())
        self.assertEqual([h.close.call_count for h in handles], [1] * 136)
        self.assertEqual({p.name for p in out.iterdir()}, {"manifest.json", "queues"})
        self.assertEqual(self.d.call("preflight", "--run-dir", out, "--job", "dry"), (0, ""))

    def test_the_dry_job_tries_part_bs_way_to_publish(self):
        """One tiny file, written, refused the second time and removed, before the inputs are read. Each part that fails
        is named, and nothing stays behind."""
        out = Path(TMP.name).resolve() / "publish"
        self.d.prepare(out)
        m, argv, name = self.d.M, ["preflight", "--run-dir", out, "--job", "dry"], "publish-test.npz"
        B, real, calls, read = m.B, os.link, [], []
        write = B.write_product

        def link(temp, target):
            calls.append((Path(target), Path(target).exists()))
            return real(temp, target)
        with mock.patch.object(os, "link", link), mock.patch.object(m, "check_sources", lambda files: read.append(len(calls))):
            self.assertEqual(self.d.call(*argv), (0, ""))
        self.assertEqual((calls, read), ([(out / name, False), (out / name, True)], [2]))

        def second(then):
            seen = []

            def do(path, arrays):
                seen.append(path)
                return write(path, arrays) if len(seen) == 1 else then(path, arrays)
            return do

        def overwrite(path, arrays):
            path.write_bytes(b"")

        def overwrite_and_refuse(path, arrays):
            path.write_bytes(b"")
            raise FileExistsError(17, "File exists")

        def another_error(path, arrays):
            raise OSError(5, "Input/output error")

        def refuse_and_litter(path, arrays):
            (path.parent / f".{name}.x").touch()
            raise FileExistsError(17, "File exists")
        unlink = Path.unlink

        def stuck(path, **k):
            if path.name == name:
                raise PermissionError(13, "Permission denied")
            unlink(path, **k)
        cases = [(Path, "unlink", stuck, "the removal failed: [Errno 13] Permission denied"),
                 (os, "link", mock.Mock(side_effect=OSError(22, "Invalid argument")), "the first write failed: [Errno 22] Invalid argument"),
                 (B, "write_product", second(overwrite), "the second write: it was not refused"),
                 (B, "write_product", second(overwrite_and_refuse), "the second write: it changed the first file"),
                 (B, "write_product", second(another_error), "not because the file exists: [Errno 5]"),
                 (B, "write_product", second(refuse_and_litter), f"the removal: ['.{name}.x'] stayed behind")]
        for where, attr, new, why in cases:
            with self.subTest(why), mock.patch.object(where, attr, new), mock.patch.object(m, "check_sources", read.append):
                rc, text = self.d.call(*argv)
                self.assertEqual(rc, 2, text)
                self.assertTrue(text.startswith(f"refusing: Part B could not publish its output in {out}: "), text)
                self.assertIn(why, text)
            if "removal" in why:
                (out / (name if "failed" in why else f".{name}.x")).unlink()
            self.assertEqual({p.name for p in out.iterdir()}, {"manifest.json", "queues"})
        self.assertEqual(read, [2])  # no input was read after a failure
        (out / name).write_bytes(b"not ours")
        self.refused(argv, why="the first write failed: [Errno 17] File exists")
        self.assertEqual((out / name).read_bytes(), b"not ours")

    def test_a_run_leaves_no_replaced_function_behind(self):
        """REQUIRED (D9, D20): after a refusal by the runner, an error inside the unfold, and a good run."""
        import argparse
        import s5e_deform  # noqa: F401  (loaded before the first look, as the runner loads it)
        import s5p_nullexp  # noqa: F401
        import s5p_numerics

        def now():
            return [getattr(o, k) for o, ks in (
                (s5n_pseudo, ("refine_params", "code_digests", "truth_weight", "TRUTHS", "build_pseudo", "write_product")),
                (s5p_numerics, ("unfold_one",)), (argparse.ArgumentParser, ("parse_args",)),
                (onc, ("make_estimators", "_reweight")), (A, ("ArmTracer",)), (s5c_unfold, ("config_params",))) for k in ks]
        before = now()
        self.assertEqual(s5n_pseudo.TRUTHS, ("nominal", "eavail_shape", "q3_given_eavail_w"))
        f = self.new / "stage" / "bkg_dump.npz"
        keep = f.read_bytes()
        f.write_bytes(keep + b" ")
        try:
            self.refused(self.edited(), 4, "input digests differ")
        finally:
            f.write_bytes(keep)
        self.assertEqual(now(), before)
        tracer = self.d.M.MA.MetTracer
        saved = tracer.arm_check

        def broken(*a):
            raise s5e_trace.TraceError("planted")
        tracer.arm_check = broken
        try:
            with self.assertRaisesRegex(s5e_trace.TraceError, "planted"):
                self.d.call(*self.edited())
        finally:
            tracer.arm_check = saved
        self.assertEqual(now(), before)
        self.assertEqual([p for p in (self.new / "runs").rglob("*") if p.is_file()], [])
        rc, text = self.d.call(*self.edited())
        self.assertEqual(rc, 0, text)
        self.assertEqual(now(), before)
        shutil.rmtree(self.new / "runs")

    def test_a_changed_pinned_file(self):
        for rel in M.CODE_PINS:
            f = self.d.deploy / rel
            keep = f.read_bytes()
            f.write_bytes(keep + b"\n")
            try:
                self.refused(self.edited(), why=f"C-PINS: {rel}")
                self.refused(["preflight", "--run-dir", self.new, "--job", "dry"], why=f"C-PINS: {rel}")
            finally:
                f.write_bytes(keep)

    def test_a_product_that_exists_and_a_changed_queue_or_manifest(self):
        before = {p: p.stat().st_mtime_ns for p in (self.old / "runs").rglob("*.npz")}
        self.refused(self.d.lines(self.old, "dry")["met_CA_gibuu_s991000"], why="exists")
        self.assertEqual(before, {p: p.stat().st_mtime_ns for p in (self.old / "runs").rglob("*.npz")})
        for name, change, why in (("queues/dry.tsv", lambda t: "\n".join(t.splitlines()[:-1]) + "\n", "8 tasks"),
                                  ("queues/dry.tsv", lambda t: t.replace("\t--iters\t5", "\t--iters\t6", 1), "8 tasks"),
                                  ("manifest.json", lambda t: t.replace("eav139-u1a", "other"), "manifest is not")):
            f = self.new / name
            keep = f.read_text()
            self.assertNotEqual(change(keep), keep)
            f.write_text(change(keep))
            try:
                self.refused(["preflight", "--run-dir", self.new, "--job", "dry"], why=why)
            finally:
                f.write_text(keep)

    def test_no_product_without_the_checks_and_the_steps(self):
        rec = json.loads((self.new / "stage.json").read_text())
        out = self.new / "runs" / "x.npz"
        with self.d.M.install("B0", "gibuu", rec) as state:
            with self.assertRaisesRegex(M.Refused, "never checked"):
                s5n_pseudo.write_product(out, {}, {})
            state["inputs"] = {}
            with self.assertRaisesRegex(M.Refused, "0 builds, 0 unfolds"):
                s5n_pseudo.write_product(out, {}, {})
            state.update(builds=1, unfolds=1)
            with self.assertRaisesRegex(M.Refused, "refinement did not run"):
                s5n_pseudo.write_product(out, {}, {"refinement": {"ran": False}})
            with self.assertRaisesRegex(M.Refused, "not the documented ones"):
                s5n_pseudo.write_product(out, {}, {"refinement": {"ran": True}})
        self.assertEqual(s5n_pseudo.write_product.__module__, "s5n_pseudo")


# ============================================================================================ the gate
class Gate(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.log = Path(self.tmp.name)
        self.q = {}
        for j in M.JOBS:
            self.q[j] = self.log / f"{j}.tsv"
            self.q[j].write_text("\n".join(M.queue_lines(Path("/S"), j)) + "\n")

    def tearDown(self):
        self.tmp.cleanup()

    def dry_times(self, seconds):
        for t in DRY:
            (self.log / f"{M.task_id(*t)}.start").write_text("0\n")
            (self.log / f"{M.task_id(*t)}.end").write_text(f"{seconds}\n")

    def test_the_dry_job_starts_and_records_the_start(self):
        tid = "met_CA_gibuu_s991000"
        self.assertEqual(M.gate(tid, self.q["dry"], self.log, 0.0, 0.75, "dry", now=5.0), 0)
        self.assertEqual((self.log / f"{tid}.start").read_text(), "5.0\n")
        (self.log / f"{tid}.end").write_text("9\n")
        self.assertEqual(M.gate(tid, self.q["dry"], self.log, 0.0, 0.75, "dry", now=10.0), 4)
        self.assertEqual(M.gate("met_XX_q3_s1", self.q["dry"], self.log, 0.0, 0.75, "dry", now=10.0), 3)
        self.assertEqual(M.gate(tid, self.q["dry"], self.log, 0.0, 0.75, "dry", now=10.0), 3)  # STOP holds

    def test_the_main_job_needs_dry_times_and_room(self):
        tid = "met_B0_q3_s994001"
        self.assertEqual(M.gate(tid, self.q["main"], self.log, 0.0, 3.0, "main", now=1.0), 3)
        self.assertIn("no time from the dry run", (self.log / "STOP").read_text())
        (self.log / "STOP").unlink()
        self.dry_times(690)  # the declared 611 s and 13%; MO, which the dry job does not hold, stays at 900 s
        self.assertEqual(M.gate(tid, self.q["main"], self.log, 0.0, 3.0, "main", now=1.0), 0)
        self.dry_times(950)  # 2.89 h
        self.assertEqual(M.gate("met_B0_q3_s994002", self.q["main"], self.log, 0.0, 3.0, "main", now=1.0), 3)
        self.assertIn("exceeds 0.95", (self.log / "STOP").read_text())

    def test_the_declared_price_passes_the_gate_from_the_first_task_to_the_last(self):
        """D13: 900 s per unfold on 8 lanes, with 10 s between two tasks of a lane."""
        for job, limit in M.JOB_LIMIT_H.items():
            if job == "partb":
                continue
            with tempfile.TemporaryDirectory() as t:
                self.log = Path(t)
                if job == "main":
                    self.dry_times(900)
                for i, task in enumerate(M.job_tasks(job)):
                    now = (i // 8) * 910.0
                    rc = M.gate(M.task_id(*task), self.q[job], self.log, 0.0, limit, job, now=now)
                    self.assertEqual(rc, 0, (job, i))
                    (self.log / f"{M.task_id(*task)}.end").write_text(f"{now + 900}\n")


# ============================================================================================ the job script
class JobScript(unittest.TestCase):
    """sbatch_met.sh, run locally (MET_SMOKE) in the made-up deploy: its refusals, one dry job and one Part B job."""

    def setUp(self):
        self.d = made_up()
        self.tmp = tempfile.TemporaryDirectory()
        self.out, self.bin = Path(self.tmp.name).resolve() / "out", Path(self.tmp.name).resolve() / "bin"
        self.out.mkdir()
        self.bin.mkdir()
        self.tool("python3", f'exec {sys.executable} -B "$@"')
        self.tool("time", 'shift 3; exec "$@"')
        self.squeue("")

    def tearDown(self):
        self.tmp.cleanup()

    def tool(self, name, body):
        (self.bin / name).write_text(f"#!/bin/bash\n{body}\n")
        (self.bin / name).chmod(0o755)

    def squeue(self, lines, rc=0):
        self.tool("squeue", f"printf '%s' '{lines}'\nexit {rc}")

    def sh(self, mode, pin=None, deploy=None, timeout=100, **env):
        e = {**os.environ, "MET_SMOKE": "1", "MET_LANES": "1", "MET_TIME_BIN": str(self.bin / "time"),
             "PYTHONPATH": str(STUBS), "PATH": f"{self.bin}:{os.environ['PATH']}", **env}
        e.pop("SLURM_JOB_ID", None)
        if not e["MET_SMOKE"]:
            del e["MET_SMOKE"]
        before = sorted(self.out.rglob("*"))
        p = subprocess.run(["bash", str(HERE / "sbatch_met.sh"), mode, str(deploy or self.d.deploy), pin or self.d.pin, str(self.out)],
                           capture_output=True, text=True, env=e, timeout=timeout)
        if p.returncode == 2:  # a refusal writes nothing
            self.assertEqual(sorted(self.out.rglob("*")), before)
        return p

    def refused(self, mode, why, **kw):
        p = self.sh(mode, **kw)
        self.assertEqual(p.returncode, 2, p.stderr)
        self.assertIn(why, p.stderr)

    def test_a_wrong_pin_mode_name_or_limit(self):
        self.refused("dry", "deploy HEAD", pin="0" * 40)
        self.refused("q3", "mode q3")
        self.refused("dry", "job name", MET_NAME="met_main")
        self.refused("dry", "not inside a Slurm job", MET_SMOKE="")
        self.refused("dry", "exceeds", MET_TIMELIMIT="0:45:01")
        self.refused("main", "exceeds", MET_TIMELIMIT="1-00:00:00")
        self.refused("partb", "exceeds", MET_TIMELIMIT="61")
        self.refused("dry", "could not read", MET_TIMELIMIT="abc")
        for tl in ("45", "45:00", "0:45:00", "0-0:45:00"):
            self.refused("dry", "manifest.json", MET_TIMELIMIT=tl)  # past the limit check, refused at the next one

    def test_a_modified_deploy(self):
        f = self.d.deploy / "nd-unfolding/s5n_pseudo.py"
        keep = f.read_bytes()
        f.write_bytes(keep + b"\n")
        try:
            self.refused("dry", "1 modified tracked files")
        finally:
            f.write_bytes(keep)

    def test_the_fence(self):
        self.d.prepare(self.out)
        self.refused("dry", "naming the fenced job-name prefixes")
        (self.out / "fence.txt").write_text("\n \n")
        self.refused("dry", "naming the fenced job-name prefixes")
        (self.out / "fence.txt").write_text("ll5d_\ncov_x")  # no newline at the end
        for job in ("ll5d_bulk_03|RUNNING", "cov_x1|PENDING"):
            self.squeue(job)
            self.refused("dry", "fenced jobs")
        self.squeue("", rc=1)
        self.refused("dry", "squeue failed")

    def test_the_main_job_without_a_dry_one_an_old_log_and_a_changed_queue(self):
        self.refused("main", "no DONE receipt from the dry job")
        (self.out / "log-main").mkdir()
        self.refused("main", "exists")
        self.d.prepare(self.out)
        (self.out / "fence.txt").write_text("other_\n")
        q = self.out / "queues/dry.tsv"
        q.write_text(q.read_text().replace("met_CA", "met_CB"))
        self.refused("dry", "the dry queue is not the declared 8 tasks")

    def test_the_script_is_the_declared_one(self):
        text = (HERE / "sbatch_met.sh").read_text()
        self.assertIn("#SBATCH --account=m5425\n", text)
        self.assertIn(f"DECL={M.DECLARATION_SHA256}\n", text)
        for word in ("ssh", "sbatch ", "srun", "salloc ", "scancel"):
            self.assertNotIn(word, text.replace("setup_salloc_env", ""), word)

    def test_a_dry_job_from_the_stage_to_its_receipt(self):
        """REQUIRED (section 11, item 2, again): the script's own output and every log are on the closed list."""
        self.d.prepare(self.out)
        (self.out / "fence.txt").write_text("other_\n")
        self.squeue("my_other_x|RUNNING")  # a prefix matches at the start only
        p = self.sh("dry")
        self.assertEqual((p.returncode, p.stderr), (0, ""), p.stdout)
        L = self.out / "log-dry"
        done = json.loads((L / "DONE").read_text())
        self.assertEqual((done["tasks"], done["ended"], done["declaration_sha256"]), (8, 8, M.DECLARATION_SHA256))
        logs = [L / "stage.log", L / "controls.log", L / "env.log", *(L / "tasks").glob("*.log")]
        self.assertEqual(len(logs), 11)
        for text in (p.stdout, *(f.read_text() for f in logs)):
            for line in text.splitlines():
                self.assertTrue(any(a.fullmatch(line) for a in ALLOWED), line)
        self.refused("dry", "exists")

    def test_the_dry_job_stops_on_a_disk_that_refuses_the_link(self):
        """In the job script itself, before its log or anything else is written."""
        self.d.prepare(self.out)
        (self.out / "fence.txt").write_text("other_\n")
        (self.bin / "sitecustomize.py").write_text(
            "import os\ndef link(*a, **k):\n    raise OSError(22, 'Invalid argument')\nos.link = link\n")
        self.refused("dry", "the first write failed: [Errno 22] Invalid argument", PYTHONPATH=f"{self.bin}:{STUBS}")

    def test_part_b_gets_the_five_arguments(self):
        (self.out / "fence.txt").write_text("other_\n")
        stand_in = self.bin / "stand_in.py"  # met_partb.py is pinned, so only the call of it is replaced
        stand_in.write_text("import json, sys\nopen(sys.argv[5], 'w').write(json.dumps(sys.argv[1:]))\n")
        self.tool("python3", f'[[ "$1" == */met_partb.py ]] && {{ shift; set -- {stand_in} "$@"; }}\nexec {sys.executable} -B "$@"')
        ev = self.d.scratch / M.EVENT_FILE[len(M.SCRATCH) + 1:]
        keep = ev.read_bytes()
        try:
            ev.write_bytes(keep + b" ")
            self.refused("partb", "is not its pinned file")
            ev.write_bytes(keep)
            p = self.sh("partb")
        finally:
            ev.write_bytes(keep)
        self.assertEqual((p.returncode, p.stderr), (0, ""))
        for line in p.stdout.splitlines():
            self.assertTrue(any(a.fullmatch(line) for a in ALLOWED), line)
        got = json.loads((self.out / "partb/met_partb.npz").read_text())
        self.assertEqual(got, [str(ev), str(self.d.scratch / M.BANK[len(M.SCRATCH) + 1:]), str(self.d.deploy / M.INPUTS_139),
                               str(self.d.deploy / M.H2_DEFINITION), str(self.out / "partb/met_partb.npz")])
        self.assertTrue((self.out / "log-partb/DONE").exists())


if __name__ == "__main__":
    unittest.main()
