"""Tests of the second missed-event test's arms and runner (mt2_arms.py, mt2_probe.py).

Run: python3 -B nd-unfolding/missed_event_2/test_mt2_probe.py (no LightGBM, no ROOT, no cluster, no real event). The stand-ins,
the made-up events and the copy of the code with made-up inputs are the first test's (missed_event/test_met_probe.py). The
four ratios in all fine bins are the real files; some made-up events lie in their bins with ratio 0. What needs real
trees is in mt2_selftest.py.
"""
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

HERE = Path(__file__).resolve().parent
ND = HERE.parent
REPO = ND.parent
for _p in (HERE, ND / "missed_event"):
    if str(_p) not in sys.path:
        sys.path.insert(1, str(_p))
import test_met_probe as B  # noqa: E402  (first: it puts the stand-ins for LightGBM and ROOT in place)
import mt2_arms as MA2  # noqa: E402
import mt2_probe as M2  # noqa: E402

MA, M, T, onc = B.MA, B.M, B.T, B.onc
N_FINE, EDGES = B.N_FINE, B.EDGES
FINE, SHAPES = ("nuwro_cv", "gibuu_cv", "genie_cv", "genie_mec_cv"), ("stage0c_gibuu", "W1", "W2", "W3")  # typed here
EIGHT, OLD, FOUR = FINE + SHAPES, ("gibuu", "q3", "nuwro"), (991000, 994001, 994002, 994003)
DECLARED = {(a, t, s) for a in ("B0", "OD") for t in EIGHT for s in B.SEEDS} | {("CA", t, s) for t in EIGHT + ("q3", "nuwro") for s in FOUR} | \
    {("OW", t, s) for t in EIGHT + OLD for s in FOUR} | {("B0", "gibuu", 991000), ("OD", "gibuu", 991000)}


def rho(name):
    return np.load(REPO / M2._RATIOS / f"rho-F-{name}-139.npz")["rho"]


# ============================================================================================ the arms
class Arms(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        B.Arms.setUpClass.__func__(cls)
        cls.zero_r = cls.r.copy()
        cls.zero_r[::7] = 0.0

    def traced(self, arm, r=None, unit=False, module=MA2, unf=None):
        unf, r = self.unf if unf is None else unf, self.r if r is None else r
        rec = (MA2.Recorder if module is MA2 else MA.MetRecorder)(unf, r, self.M16, self.fm, 5)
        seen, made, on_iteration, make = [], [], rec.on_iteration, onc.make_estimators

        def keep(k, w_pull, w_push, new_w):
            seen.append((w_pull.copy(), new_w.copy(), w_push.copy()))
            on_iteration(k, w_pull, w_push, new_w)

        def make_kept(*a, **k):
            made.append(make(*a, **k))
            return made[-1]
        rec.on_iteration, onc.make_estimators = keep, make_kept
        try:
            xs, _, tr = module.traced_unfold(unf, rec, 42, 1, 5, arm, r, *([unit] if module is MA2 else []))
        finally:
            onc.make_estimators = make
        return xs, rec.arrays(tr), tr, seen, made[0]

    def equal(self, a, b):
        self.assertEqual(a[0].tobytes(), b[0].tobytes())
        for k in b[1]:
            self.assertTrue(T.same(a[1][k], b[1][k])["pass"], k)

    def test_without_a_weight_of_0_the_three_old_arms_are_the_first_tests(self):
        for arm in ("B0", "OD", "CA"):
            self.equal(self.traced(arm), self.traced(arm, module=MA))
        self.assertIs(MA.MetTracer, MA2.Tracer.__bases__[0])  # put back

    def test_a_weight_of_0_is_exact(self):
        zero = self.zero_r[self.unf["pass_truth"]] == 0
        with self.assertRaises(MA2.TraceError):
            self.traced("OD", self.zero_r, module=MA)
        for arm in MA2.ARMS:
            _, p, tr, seen, _ = self.traced(arm, self.zero_r)
            self.assertEqual(tr.evidence["zero_weight_events"], {"det": int((zero & self.pr).sum()), "miss": int((zero & ~self.pr).sum())})
            true = self.zero_r[self.unf["pass_truth"]]
            for w_pull, _, _ in seen:
                if arm in ("OD", "OW"):
                    np.testing.assert_array_equal(w_pull[zero & self.pr], 0.0)
                    np.testing.assert_allclose(w_pull[self.pr], true[self.pr], rtol=1e-12)
            if arm in ("OD", "OW"):
                self.assertLessEqual(max(tr.evidence["max_rel_oracle"]), 1e-12)
                np.testing.assert_allclose(p["wtpull_det"][4], p["wtr_det"], rtol=1e-11)

    def test_a_negative_or_missing_weight_stops(self):
        for bad in (-0.1, np.nan, np.inf):
            r = self.r.copy()
            r[np.flatnonzero(self.unf["pass_truth"])[0]] = bad
            for arm in ("B0", "OW"):
                with self.assertRaises(MA2.TraceError):
                    self.traced(arm, r)

    def test_a_detected_event_of_weight_0_that_gets_another_one_stops(self):
        exact = MA2.Tracer.oracle_new_w
        with mock.patch.object(MA2.Tracer, "oracle_new_w", lambda t, pass_side: np.maximum(exact(t, pass_side), 1e-300)):
            with self.assertRaisesRegex(MA2.TraceError, "true weight 0"):
                self.traced("OD", self.zero_r)

    def test_ow_fits_the_regressor_with_push_times_truth_times_odds(self):
        _, p, tr, seen, (step1, step2, reg) = self.traced("OW")
        gen, missed = self.unf["MCgen"][self.unf["pass_truth"]], (~self.pr).astype(float)
        clf = type(step2)(**step2.get_params()).fit(gen, missed, sample_weight=self.wt)
        q = clf.predict_proba(gen)[:, 1]
        odds = np.minimum(q / (1 - q), 50.0)[self.pr]
        np.testing.assert_allclose(tr.odds, odds, rtol=1e-12)
        push = np.ones(len(self.pr))
        self.assertEqual(len(reg.given), 5)
        for (X, w), y, (_, new_w, after) in zip(reg.given, reg.fits, seen):
            np.testing.assert_array_equal(X, gen[self.pr])
            np.testing.assert_array_equal(y, new_w[self.pr])
            np.testing.assert_allclose(w, push[self.pr] * self.wt[self.pr] * odds, rtol=1e-12)
            push = after
        self.assertGreater(np.max(np.abs(seen[0][2] - 1)), 0.01)  # w_push does move
        cell = self.cell[self.pr]
        want = np.bincount(cell[cell >= 0], weights=(self.wt[self.pr] * odds)[cell >= 0], minlength=N_FINE)
        np.testing.assert_allclose(p["wtodds_det"], want, rtol=1e-12)
        self.assertAlmostEqual(float(p["wtodds_off_det"]) / (self.wt[self.pr] * odds)[cell < 0].sum(), 1, delta=1e-12)
        ev = tr.evidence["odds"]
        f = self.wt[self.pr] * odds
        self.assertEqual((ev["detected"], ev["at_cut"], tr.evidence["ow_fits"]), (int(self.pr.sum()), 0, 5))
        self.assertAlmostEqual(ev["effective_number"], f.sum() ** 2 / (f ** 2).sum(), delta=1e-6)

    def test_the_classifier_is_step_2s_fitted_once_before_anything_else_and_sees_no_truth(self):
        import lightgbm
        order, fit, init = [], lightgbm.LGBMClassifier.fit, lightgbm._Linear.__init__

        def kept(est, X, y, sample_weight=None):
            order.append((est, len(X), np.array(y, float), np.array(sample_weight, float)))
            return fit(est, X, y, sample_weight=sample_weight)
        with mock.patch.object(lightgbm.LGBMClassifier, "fit", kept):
            _, _, a, _, (step1, step2, _) = self.traced("OW")
            first, n = order[0], len(order)
            _, _, b, _, _ = self.traced("OW", self.zero_r)
        self.assertEqual(n, 11)  # the classifier, then steps 1 and 2 five times
        self.assertNotIn(first[0], (step1, step2))
        self.assertEqual(first[0].get_params(), step2.get_params())
        self.assertEqual(step2.get_params()["num_threads"], 1)  # the settings that the unfold sets after making the estimators
        np.testing.assert_array_equal(first[2], ~self.pr)
        np.testing.assert_array_equal(first[3], self.wt)
        self.assertEqual(a.evidence["odds"], b.evidence["odds"])  # another truth
        self.assertIs(lightgbm._Linear.__init__, init)

    def test_unit_weights_are_od_and_ows_are_not(self):
        od = self.traced("OD")
        self.equal(self.traced("OW", unit=True), od)
        self.assertFalse(T.same(self.traced("OW")[0], od[0])["pass"])
        with self.assertRaises(ValueError):
            self.traced("OD", unit=True)

    def test_the_odds_are_cut_at_50(self):
        import lightgbm

        def proba(est, X):  # nearly everything is called missed
            q = np.full(len(X), 0.99 if est.params.get("odds_now") else 0.5)
            return np.column_stack([1 - q, q])
        train = MA2.Tracer.train_odds

        def with_high_odds(t):
            t.step2.params["odds_now"] = True
            try:
                train(t)
            finally:
                del t.step2.params["odds_now"]
        with mock.patch.object(lightgbm.LGBMClassifier, "predict_proba", proba), mock.patch.object(MA2.Tracer, "train_odds", with_high_odds):
            _, _, tr, _, _ = self.traced("OW")
        self.assertEqual(set(tr.odds.tolist()), {50.0})
        self.assertEqual((tr.evidence["odds"]["at_cut"], tr.evidence["odds"]["weight_share_at_cut"]), (int(self.pr.sum()), 1.0))

    def test_ow_stops_if_its_weights_are_not_the_ones_used(self):
        real = MA2.Tracer.regressor_weight
        calls = []

        def drifting(t):  # right when the regressor is fitted, off when it is checked
            calls.append(1)
            return real(t) * (1.0 if len(calls) % 2 else 1.0 + 1e-9)
        with mock.patch.object(MA2.Tracer, "regressor_weight", drifting), self.assertRaisesRegex(MA2.TraceError, "w_push x w_truth x odds"):
            self.traced("OW")
        fit = MA2.OddsWrapped.fit
        with mock.patch.object(MA2.OddsWrapped, "fit", lambda w, X, y, sample_weight=None: fit(w, X, y, np.ones(len(y)) if w._role == "reg" else sample_weight)):
            with self.assertRaisesRegex(MA2.TraceError, "replaces none"):
                self.traced("OW")


# ============================================================================================ the design
class Design(unittest.TestCase):
    def test_the_214_tasks(self):
        tasks = M2.all_tasks()
        self.assertEqual((len(tasks), set(tasks)), (214, DECLARED))
        dry, main = M2.job_tasks("dry"), M2.job_tasks("main")
        self.assertEqual((len(dry), len(main), set(dry) | set(main)), (8, 206, DECLARED))
        self.assertEqual({t[0] for t in dry}, set(MA2.ARMS))  # each arm gets a measured time
        self.assertLessEqual({("B0", "gibuu", 991000), ("OD", "gibuu", 991000)}, set(dry))
        ids = [M.task_id(*t) for t in tasks]
        self.assertEqual(len(set(ids)), 214)
        self.assertEqual({i.split("_")[1] for i in ids}, set(MA2.ARMS))  # the gate reads the arm from the name

    def test_the_time_fits(self):
        price = M2.price()
        self.assertAlmostEqual(sum(v["limit_h"] for v in price.values()), 7.5)
        for v in price.values():
            self.assertLessEqual(v["wall_h"], v["limit_h"])
        self.assertLess(M.P.pack([0.0224 * 3600 * 8] * 206) / 3600, M.GATE_FRACTION * M2.JOB_LIMIT_H["main"])  # at the first test's measured time

    def test_the_rules_are_the_bound_ones(self):
        self.assertEqual(MA2.RULES_SHA256, "fe42778c44e5aaa5f70ba8aa58d85c182495bd5be19c4499c97783f2b8587c27")
        self.assertEqual((MA2.ODDS_CUT, MA.MIN_DETECTED, set(MA2.ITERS.values())), (50.0, 20, {5}))

    def test_every_pin_is_this_repositorys_file(self):
        M.P.check_pins(M2.CODE_PINS, REPO)
        self.assertLess(set(M.CODE_PINS), set(M2.CODE_PINS))
        for t in FINE:  # the array beside each hypothesis is pinned too, and is the one that the file names
            f = REPO / M2.FINE[t]
            r = json.loads(f.read_text())["rho_npz_def139"]
            self.assertEqual(M2.CODE_PINS[f"{M2._RATIOS}/{r['path']}"], r["sha256"])

    def test_the_139_check_passes_and_can_fail(self):
        M2.check_139()
        with mock.patch.dict(M2.SHAPES, W1=(M2.SHAPES["W1"][0], "0" * 64, "eavail_shape")), self.assertRaises(M2.Refused):
            M2.check_139()
        with mock.patch.dict(M2.FINE, nuwro_cv=M.HYPOTHESIS), self.assertRaises(M2.Refused):
            M2.check_139()

    def test_settings_puts_everything_back(self):
        def state():
            return [dict(vars(x)) for x in (M, MA, M2.s5p_truths, M2.s5n_pseudo)]
        before = state()
        with M2.settings("nuwro_cv"):
            self.assertEqual((M.SCHEMA, M.HYPOTHESIS), (M2.SCHEMA, M2.FINE["nuwro_cv"]))
        with self.assertRaises(RuntimeError), M2.settings("W2"):
            raise RuntimeError
        for a, b in zip(before, state()):
            self.assertEqual([k for k in b if a.get(k) is not b[k]], [])


# ============================================================================================ the made-up run
def shape_files(scratch: Path) -> dict[str, str]:
    """Four made-up shape files in the 139.57 MeV format at the folder the submit writes to: name -> sha256."""
    rng = np.random.default_rng(12)
    side = {"path": "x", "sha256": "0" * 64, "eavail_label": "gamma +E, pi+- +E-0.13957, pi0 +E"}
    both = {"eavail_definition": {"name": "139", "mass_pi_pm_gev": 0.13957}, "numerator": side, "denominator": side,
            "order3_receipt": {"sha256": "0" * 64}}
    out, folder = {}, scratch / Path(M2.SENT).relative_to(M.SCRATCH)
    folder.mkdir(parents=True)
    for t, axes in (("stage0c_gibuu", None), ("W1", None), ("W2", (2, 4)), ("W3", (0, 1, 2))):
        shape = [7] if axes is None else [len(EDGES[a]) - 1 for a in axes]
        r = {**both, "shape_ratio_def139": rng.uniform(0.5, 1.8, int(np.prod(shape))).tolist()}
        r |= {"schema": "s5n-eavail-ratio/2", "eavail_edges": EDGES[2].tolist()} if axes is None else \
            {"schema": "s5e-shape-ratio/2", "axes": list(axes), "edges": [EDGES[a].tolist() for a in axes]}
        f = folder / M2.SHAPES[t][0]
        f.write_text(json.dumps(r))
        out[t] = M.sha256_path(f)
    return out


class MadeUp(B.MadeUp):
    """The first test's made-up deploy, plus this test's files. ``self.M`` stays the first test's program there."""

    def __init__(self, root: Path):
        cells = B.reported_cells
        zero = np.concatenate([np.flatnonzero((rho(n) == 0))[:2] for n in ("nuwro_cv", "gibuu_cv", "genie_cv")])
        self.zero_cells = np.unique(zero)
        with mock.patch.object(B, "reported_cells", lambda n, rng: np.r_[cells(n - len(self.zero_cells), rng), self.zero_cells]):
            super().__init__(root)
        shapes = shape_files(self.scratch)
        for rel in (*M2.CODE_PINS, *(f"nd-unfolding/missed_event_2/{n}" for n in (*M2.OWN_CODE, "sbatch_mt2.sh"))):
            if not (self.deploy / rel).exists():
                (self.deploy / rel).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(REPO / rel, self.deploy / rel)
        swap = {M2.SHAPES[t][1]: sha for t, sha in shapes.items()}
        swap[M2.CODE_PINS[M2.SHAPE_LIST]] = self.replace(M2.SHAPE_LIST, swap)
        for rel in ("nd-unfolding/missed_event/met_probe.py", *(r for r in (M.INPUTS_139, M.RATIOS_139, M.MASS_LOG))):
            swap[M2.CODE_PINS[rel]] = M.sha256_path(self.deploy / rel)
        probe = "nd-unfolding/missed_event_2/mt2_probe.py"
        self.replace(probe, swap)
        self.pin = self.commit()
        keep, path = sys.modules["met_probe"], list(sys.path)
        sys.modules["met_probe"] = self.M
        try:
            spec = importlib.util.spec_from_file_location("mt2_probe_made_up", self.deploy / probe)
            self.M2 = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(self.M2)
        finally:
            sys.modules["met_probe"], sys.path[:] = keep, path
        self.first = self.M

    def call(self, *argv, first=False):
        """``main`` of this test's program in the deploy, or of the first test's."""
        self.M = self.first if first else self.M2
        try:
            return super().call(*argv)
        finally:
            self.M = self.first


NUM = B.NUM
ALLOWED = [re.compile(p) for p in (  # every line the code may print, whole
    r'\{"out": "met_[A-Za-z0-9_]+\.npz", "rc": 0, "seconds": [0-9.]+\}', r'\{"queued": \{"dry": 8, "main": 206\}\}', r'\{"staged": 9\}',
    r'\{"control": "(?:product|inputs-139|same-start|same-truth|OD|CA|same-odds|zero-weights|sums)", "pass": true, "checked": [0-9]+, '
    rf'"largest_deviation": ({NUM}), "failed": 0(?:, "missed_kept": [0-9]+)?\}}', r'\{"job": "(?:dry|main)", "tasks": [0-9]+, "pass": true\}')]
RUN: dict = {}


def made_up() -> MadeUp:
    if "d" not in RUN:
        root = Path(B.TMP.name).resolve() / "second"
        root.mkdir()
        RUN["d"] = MadeUp(root)
    return RUN["d"]


def full_run():
    """All 214 tasks on the made-up inputs through ``main``, as the job script calls it, and both control checks."""
    if "out" not in RUN:
        d = made_up()
        out = d.root / "out"
        said = d.prepare(out) + [d.call("preflight", "--run-dir", out, "--job", "dry"), d.call("stage", "--run-dir", out)]
        for job in ("dry", "main"):
            said += [d.call("preflight", "--run-dir", out, "--job", job), d.call("verify-stage", "--run-dir", out)]
            said += [d.call(*argv) for argv in d.lines(out, job).values()]
            said += [d.call("controls", "--run-dir", out, "--job", job, "--out", out / f"controls-{job}.json")]
        RUN.update(out=out, said=said)
    return RUN["d"], RUN["out"], RUN["said"]


class FullRun(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d, cls.out, cls.said = full_run()

    def load(self, *t):
        return M.load_product(M.product_path(self.out / "runs", *t))

    def test_every_task_ran_and_every_control_passed(self):
        self.assertEqual([x for x in self.said if x[0] != 0], [])
        self.assertEqual(len(list((self.out / "runs").rglob("*.npz"))), 214)
        res = json.loads((self.out / "controls-main.json").read_text())
        self.assertTrue(res["pass"])
        places = len({t[1:] for t in DECLARED})
        self.assertEqual({k: v["checked"] for k, v in res["controls"].items()},
                         {"product": 214, "inputs-139": 1, "same-start": 206, "same-truth": 214 - places, "OD": 65 + 44, "CA": 40,
                          "same-odds": 44, "zero-weights": 214, "sums": 214})
        self.assertGreater(res["controls"]["CA"]["missed_kept"], 0)

    def test_nothing_printed_is_an_error_a_spread_or_a_weight_sum(self):
        for _, text in self.said:
            for line in text.splitlines():
                hit = next((m for m in (p.fullmatch(line) for p in ALLOWED) if m), None)
                self.assertIsNotNone(hit, f"a line that is not on the list: {line!r}")
                if hit.groups():
                    self.assertLessEqual(float(hit.group(1)), 1e-10, line)

    def test_every_truth_is_the_declared_weight(self):
        """w_truth x r per fine cell, made again from the input files and the ratio files alone."""
        z = np.load(self.d.scratch / M.EVENT_FILE[len(M.SCRATCH) + 1:])
        gen, seed = z["MCgen"].astype(float), 991000
        a = ~B.s5c_pseudo.half_mask(len(gen), B.s5c_pseudo.split_key_for(seed)) & z["pass_truth"]
        cell, wt = B.fine_cell(gen), z["w_truth"]
        idx = np.array(np.unravel_index(np.maximum(cell, 0), B.SHAPE))
        zeros = {}
        for truth in EIGHT:
            if truth in FINE:
                raw = rho("genie_mec" if truth == "genie_mec_cv" else truth)[cell]
            else:
                ratio = json.loads((self.d.scratch / Path(M2.SENT).relative_to(M.SCRATCH) / M2.SHAPES[truth][0]).read_text())
                axes = ratio.get("axes", [2])
                raw = np.asarray(ratio["shape_ratio_def139"]).reshape([len(EDGES[k]) - 1 for k in axes])[tuple(idx[k] for k in axes)]
                raw = raw * wt[cell >= 0].sum() / (wt * raw)[cell >= 0].sum()
            r = np.where(cell >= 0, raw, 1.0)
            p, meta = self.load("B0", truth, seed)
            for s, side in (("det", z["pass_reco"]), ("miss", ~z["pass_reco"])):
                on = a & side & (cell >= 0)
                np.testing.assert_allclose(p[f"wtr_{s}"], np.bincount(cell[on], weights=(2 * wt * r)[on], minlength=N_FINE), rtol=1e-11, err_msg=truth)
            zeros[truth] = meta["met"]["evidence"]["zero_weight_events"]
            self.assertEqual(zeros[truth], {"det": int((a & z["pass_reco"] & (r == 0)).sum()), "miss": int((a & ~z["pass_reco"] & (r == 0)).sum())})
            self.assertEqual((meta["hypothesis"]["path"], meta["alternative"] and (meta["alternative"]["truth"], meta["alternative"]["amplitude"])),
                             (M2.FINE.get(truth, M.HYPOTHESIS), None if truth in FINE else (M2.SHAPES[truth][2], 1.0)))
        self.assertEqual({t for t, n in zeros.items() if min(n.values()) > 0}, {"nuwro_cv", "gibuu_cv", "genie_cv"})

    def test_at_the_old_truth_the_product_is_the_first_tests_program_s_bit_for_bit(self):
        old = self.out.parent / "old"
        d = self.d
        for argv in (("tasks", "--run-dir", old), ("manifest", "--run-dir", old), ("stage", "--run-dir", old)):
            self.assertEqual(d.call(*argv, first=True)[0], 0)
        lines = d.lines(old, "dry")
        for t in M2.STORED:
            self.assertEqual(d.call(*lines[M.task_id(*t)], first=True)[0], 0)
        stored = {t: M.sha256_path(M.product_path(old / "runs", *t)) for t in M2.STORED}
        rc, text = d.call("pair", "--run-dir", self.out, "--old", old / "runs", "--out", old / "wrong.json")
        self.assertEqual(rc, 2, text)  # not the pinned files
        with mock.patch.object(d.M2, "STORED", stored):
            rc, text = d.call("pair", "--run-dir", self.out, "--old", old / "runs", "--out", old / "pair.json")
            self.assertEqual((rc, text.count(" arrays equal")), (0, 2), text)
            f = M.product_path(old / "runs", "OD", "gibuu", 991000)
            p, meta = M.load_product(f)
            i = np.flatnonzero(p["wtpull_miss"][4])[0]
            p["wtpull_miss"][4, i] = np.nextafter(p["wtpull_miss"][4, i], np.inf)
            np.savez(f, **p, meta=json.dumps(meta))
            stored["OD", "gibuu", 991000] = M.sha256_path(f)
            rc, text = d.call("pair", "--run-dir", self.out, "--old", old / "runs", "--out", old / "pair2.json")
            self.assertEqual((rc, text.count(" arrays equal"), text.count("NOT equal")), (1, 1, 1), text)

    def test_every_project_file_the_run_loaded_is_pinned(self):
        own = {"test_met_probe.py", "test_mt2_probe.py", *M2.OWN_CODE}
        seen = set()
        for m in list(sys.modules.values()):
            f = getattr(m, "__file__", None)
            for root in (REPO, self.d.deploy, Path(B.TMP.name).resolve() / "deploy"):
                if f and Path(f).resolve().is_relative_to(root.resolve()) and Path(f).name not in own:
                    seen.add(str(Path(f).resolve().relative_to(root.resolve())))
        self.assertEqual({x for x in seen if x.endswith(".py")} - set(M2.CODE_PINS), set())
        self.assertIn("nd-unfolding/joint139/ratios139.py", seen)

    def test_a_task_that_is_not_declared_or_has_another_file_refuses(self):
        lines = self.d.lines(self.out, "main")
        argv = lines["met_OW_W2_s994002"]
        for change in (lambda a: [x.replace("994002", "994005") for x in a],  # OW has four splits
                       lambda a: ["W1" if x == "W2" else x for x in a],
                       lambda a: [x if x != M.HYPOTHESIS else M2.FINE["nuwro_cv"] for x in a],
                       lambda a: ["0" * 64 if i and a[i - 1] == "--code" else x for i, x in enumerate(a)],
                       lambda a: [x if x != "5" else "4" for x in a]):
            rc, text = self.d.call(*change(argv))
            self.assertEqual(rc, 2, text)
            self.assertIn("refusing", text)
        rc, text = self.d.call(*argv)
        self.assertEqual((rc, "exists" in text), (2, True))  # nothing is written twice

    # -- the controls can fail ------------------------------------------------------------------------------------
    def tampered(self, task, change=None, meta_change=None):
        """The dry job's failed controls after one product was changed (None: removed)."""
        with tempfile.TemporaryDirectory() as tmp:
            for x in M2.DRY:
                f = M.product_path(Path(tmp) / "runs", *x)
                f.parent.mkdir(parents=True, exist_ok=True)
                f.symlink_to(M.product_path(self.out / "runs", *x))
            f = M.product_path(Path(tmp) / "runs", *task)
            p, meta = self.load(*task)
            f.unlink()
            if change is not None:
                change(p)
                if meta_change:
                    meta_change(meta["met"]["evidence"])
                np.savez(f, **p, meta=json.dumps(meta))
            res = self.d.M2.controls(Path(tmp), "dry")
            self.assertEqual(res["pass"], all(c["pass"] for c in res["controls"].values()))
            return {k for k, c in res["controls"].items() if not c["pass"]}

    def test_the_controls_fail_on_a_changed_product(self):
        def bump(name, by=None):
            def change(p):
                x = p[name] = p[name].copy()
                i = np.flatnonzero(x.reshape(-1))[-1]
                x.reshape(-1)[i] = np.nextafter(x.reshape(-1)[i], np.inf) if by is None else x.reshape(-1)[i] * by
            return change
        ow, od, ca = (("OW", "W3", 991000), ("OD", "gibuu_cv", 991000), ("CA", "gibuu_cv", 991000))
        self.assertEqual(self.tampered(od, lambda p: None), set())
        self.assertEqual(self.tampered(ow, lambda p: None), set())
        self.assertLessEqual({"product", "OD", "same-odds"}, self.tampered(ow))  # missing: every control that needs it
        self.assertEqual(self.tampered(ow, bump("wt_miss")), {"same-start"})
        self.assertEqual(self.tampered(ow, bump("xtrue_flat")), {"same-truth"})
        self.assertEqual(self.tampered(od, bump("wtpull_det", 1 + 1e-9)), {"OD", "sums"})
        self.assertIn("CA", self.tampered(ca, lambda p: p.update(wtpull_miss=p["wtpull_miss"] * (1 + 1e-9))))
        self.assertEqual(self.tampered(ow, lambda p: None, lambda e: e["odds"].update(sha256="1" * 64)), {"same-odds"})
        self.assertEqual(self.tampered(ow, lambda p: None, lambda e: e["zero_weight_events"].update(det=1)), {"zero-weights"})
        self.assertEqual(self.tampered(od, lambda p: None, lambda e: e["zero_weight_events"].update(det=0)), {"zero-weights"})
        for change in (lambda e: e.update(ow_fits=4), lambda e: e["odds"].update(cut=40.0), lambda e: e["odds"].update(same_settings_as_step2=False),
                       lambda e: e["odds"].update(detected=7), lambda e: e.update(odds=None)):
            self.assertIn("product", self.tampered(ow, lambda p: None, change))
        self.assertIn("product", self.tampered(od, lambda p: None, lambda e: e.update(ow_fits=5)))
        self.assertIn("product", self.tampered(ow, lambda p: p.pop("wtodds_det")))


# ============================================================================================ the job script
class JobScript(unittest.TestCase):
    """sbatch_mt2.sh, run locally (MT2_SMOKE) in the made-up deploy. The made-up events need real trees: a stand-in here."""

    setUp0, tearDown, tool, squeue, refused = (getattr(B.JobScript, k) for k in ("setUp", "tearDown", "tool", "squeue", "refused"))

    def setUp(self):
        with mock.patch.object(B, "made_up", made_up):
            self.setUp0()
        self.self_test = self.bin / "self_test.py"
        self.self_test.write_text("print('made-up events ok')\n")

    def sh(self, mode, pin=None, deploy=None, timeout=100, **env):
        e = {**os.environ, "MT2_SMOKE": "1", "MT2_LANES": "1", "MT2_TIME_BIN": str(self.bin / "time"), "MT2_SELFTEST": str(self.self_test),
             "PYTHONPATH": str(B.STUBS), "PYTHONWARNINGS": "ignore", "PATH": f"{self.bin}:{os.environ['PATH']}", **env}
        e.pop("SLURM_JOB_ID", None)
        if not e["MT2_SMOKE"]:
            del e["MT2_SMOKE"]
        before = sorted(self.out.rglob("*"))
        p = subprocess.run(["bash", str(HERE / "sbatch_mt2.sh"), mode, str(deploy or self.d.deploy), pin or self.d.pin, str(self.out)],
                           capture_output=True, text=True, env=e, timeout=timeout)
        if p.returncode == 2:  # a refusal writes nothing
            self.assertEqual(sorted(self.out.rglob("*")), before)
        return p

    def ready(self):
        self.assertEqual([rc for rc, _ in self.d.prepare(self.out)], [0, 0])
        (self.out / "fence.txt").write_text("other_\n")

    def test_what_refuses(self):
        self.refused("dry", "deploy HEAD", pin="0" * 40)
        self.refused("partb", "mode partb")
        self.refused("dry", "job name", MT2_NAME="mt2_main")
        self.refused("dry", "not inside a Slurm job", MT2_SMOKE="")
        self.refused("dry", "exceeds", MT2_TIMELIMIT="0:45:01")
        self.refused("main", "exceeds", MT2_TIMELIMIT="6:45:01")
        self.refused("main", "no DONE receipt from the dry job", MT2_TIMELIMIT="6:45:00")
        self.refused("dry", "manifest.json")
        self.ready()
        (self.out / "fence.txt").write_text("mt2_x\ncov_")
        self.squeue("cov_1|PENDING")
        self.refused("dry", "fenced jobs")
        self.squeue("", rc=1)
        self.refused("dry", "squeue failed")
        self.squeue("")
        q = self.out / "queues/dry.tsv"
        q.write_text(q.read_text().replace("met_CA", "met_CB"))
        self.refused("dry", "the dry queue is not the declared 8 tasks")

    def test_a_changed_shape_file_refuses(self):
        self.ready()
        f = self.d.scratch / Path(M2.SENT).relative_to(M.SCRATCH) / M2.SHAPES["W3"][0]
        keep = f.read_bytes()
        try:
            f.write_bytes(keep + b" ")
            self.refused("dry", "is not its pinned file")
        finally:
            f.write_bytes(keep)

    def test_the_made_up_events_stop_the_job_before_the_staging(self):
        self.ready()
        self.self_test.write_text("raise SystemExit(1)\n")
        p = self.sh("dry")
        self.assertEqual(p.returncode, 1)
        self.assertIn("made-up events failed", p.stderr)
        self.assertFalse((self.out / "stage").exists() or (self.out / "runs").exists() or (self.out / "log-dry/DONE").exists())

    def test_a_dry_job_from_the_made_up_events_to_its_receipt(self):
        self.ready()
        p = self.sh("dry")
        self.assertEqual((p.returncode, p.stderr), (0, ""), p.stdout)
        L = self.out / "log-dry"
        done = json.loads((L / "DONE").read_text())
        self.assertEqual((done["tasks"], done["ended"], done["rules_sha256"]), (8, 8, MA2.RULES_SHA256))
        self.assertIn("are not compared here", p.stdout)
        for f in (L / "stage.log", L / "controls.log", *(L / "tasks").glob("*.log")):
            for line in f.read_text().splitlines():
                self.assertTrue(any(a.fullmatch(line) for a in ALLOWED), line)
        self.refused("dry", "exists")

    def test_a_repeated_product_that_cant_be_compared_stops_the_job(self):
        self.ready()
        (self.out / "old-runs.txt").write_text(f"{self.out}/nowhere\n")
        p = self.sh("dry")
        self.assertEqual((p.returncode, "can't be compared" in p.stderr, (self.out / "log-dry/DONE").exists()), (1, True, False))

    def test_the_script_is_the_declared_one(self):
        text = (HERE / "sbatch_mt2.sh").read_text()
        self.assertIn("#SBATCH --account=m5425\n", text)
        self.assertIn(f"DECL={MA2.RULES_SHA256}\n", text)
        for word in ("ssh", "sbatch ", "srun", "salloc ", "scancel"):
            self.assertNotIn(word, text.replace("setup_salloc_env", ""), word)


if __name__ == "__main__":
    unittest.main()
