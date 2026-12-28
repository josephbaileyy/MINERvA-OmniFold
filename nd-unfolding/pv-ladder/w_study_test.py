"""Synthetic checks for #2197. Run with python3 -m unittest w_study_test."""

from contextlib import ExitStack, nullcontext, redirect_stdout
from io import StringIO
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import numpy as np

import pvl_lib as L
import pvl_unfold as P
import w_study_analyze as A
import w_study_unfold as W


def pair(x, y=None):
    return {"median": x, "p90": x if y is None else y}


class Limits(unittest.TestCase):
    def test_c1_strict_and_checks_both_cell_sets(self):
        baseline = {s: np.ones(1) for s in ("J", "EW")}
        for s in baseline:
            for delta, passes in ((0.999e-5, True), (1.001e-5, False)):
                replay = baseline | {s: np.array([1 + delta])}
                self.assertEqual(A.c1(replay, baseline)["pass"], passes)
        with patch.object(A, "C1_MAX", 0.125):
            self.assertFalse(A.c1(baseline | {"EW": np.array([1.125])}, baseline)["pass"])

    def test_c2_counts_actual_fits_and_checks_each(self):
        for arm, n in zip(W.ARMS, (5, 4)):
            base = dict(arm=arm, features="all" if n == 5 else "pt,pz,eavail,q3",
                        mode="data", missed_reco=True, iters=5)
            fits = {"omnifold": [n] * 15, "refinement": [n]}
            self.assertTrue(A.c2(dict(base, estimator_config={"n_features_in_": fits}))["pass"])
            for role in fits:
                for index in range(len(fits[role])):
                    wrong = fits[role].copy()
                    wrong[index] = 9 - n
                    config = {"n_features_in_": fits | {role: wrong}}
                    self.assertFalse(A.c2(dict(base, estimator_config=config))["pass"])
                config = {"n_features_in_": fits | {role: fits[role][1:]}}
                self.assertFalse(A.c2(dict(base, estimator_config=config))["pass"])

    def test_c3_inclusive(self):
        for mean, passes in ((1.00999, False), (1.01, True), (1.01001, True)):
            self.assertEqual(A.c3(mean)["pass"], passes)

    def test_r1_relative_and_absolute_limits(self):
        self.boundaries(A.R1_FACTOR, A.R1_FLOOR, True, [(0.1, 0.11), (0.01, 0.012)])

    def test_r2_both_absolute_limits_and_relative_limit(self):
        for five, four, passes in ((0.19999, 0.19, True), (0.20001, 0.19, False),
                                   (0.19, 0.19999, True), (0.19, 0.20001, False),
                                   (0.15, 0.16999, True), (0.15, 0.17001, False),
                                   (0.20, 0.20, True), (0.15, 0.15 + 0.02, True)):
            self.assertEqual(A.r2(five, four)["pass"], passes)

    def test_r3_relative_and_absolute_limits(self):
        self.boundaries(A.R3_FACTOR, A.R3_FLOOR, True, [(0.2, 0.22), (0.005, 0.007)])

    def test_r4_relative_and_absolute_limits(self):
        self.boundaries(A.R4_FACTOR, A.R4_FLOOR, False, [(0.2, 0.30), (0.01, 0.10)])

    def boundaries(self, factor, floor, additive, cases):
        for five, limit in cases:
            for key in ("median", "p90"):
                for delta, passes in ((-1e-6, True), (1e-6, False)):
                    four = pair(limit - 1e-6) | {key: limit + delta}
                    self.assertEqual(A.compare(pair(five), four, factor, floor, additive=additive)["pass"], passes)

    def test_verdict_failure_precedence(self):
        controls = {c: {"test": {"pass": True}} for c in ("C1", "C2", "C3")}
        rules = {r: {"pass": True} for r in ("R1", "R2", "R3", "R4")}
        self.assertEqual(A.verdict([], controls, rules), ("NOT WORSE", []))
        for r in rules:
            self.assertEqual(A.verdict([], controls, rules | {r: {"pass": False}}), (f"WORSE on {r}", []))
        rules["R2"]["pass"] = False
        rules["R4"]["pass"] = False
        self.assertEqual(A.verdict([], controls, rules), ("WORSE on R2, R4", []))
        for c in controls:
            self.assertEqual(A.verdict([], controls | {c: {"test": {"pass": False}}}, rules),
                             ("INCONCLUSIVE", [f"{c} failed for test"]))


def toy():
    base = np.array([[0, 2.13, 0.15, 0.31, 1.23],
                     [0.12, 2.27, 0.15, 0.33, 1.38],
                     [0.13, 2.31, 0.16, 0.34, 1.23]], dtype=np.float32)
    edges = [np.array(L.FINE[a]) for a in L.AXES5]
    gen = base.copy()
    reco = base.copy()
    reco[:, 4] += 0.02
    measured = base.copy()
    measured[:, 4] += 0.03
    passing = np.array([True, True, False])
    w = np.array([1.0, 3.0, 7.0])
    denom = np.histogramdd(gen[passing], bins=edges, weights=w[passing])[0]
    inputs = dict(MCgen=gen, MCreco=reco, measured=measured, pass_truth=passing,
                  pass_reco=np.array([True, False, True]), w_truth=w, w_reco=w.copy(), edges=edges,
                  denom_nd=denom, flux=np.ones(W.SHAPE[0]), data_pot=1., n_nucleons=1.)
    bkg = dict(bkg_reco=measured[1:2].copy(), bkg_w=np.array([0.25]), bkg_nd=np.zeros(W.SHAPE))
    ratio = dict(schema=L.RATIO_SCHEMA, axes=list(L.AXES5), r=np.ones(np.prod(W.SHAPE)))
    return inputs, bkg, ratio


class Estimator:
    calls = []

    def __init__(self, **params):
        self.params = params

    def get_params(self):
        return self.params.copy()

    def set_params(self, **params):
        self.params.update(params)

    def record(self, x):
        self.n_features_in_ = x.shape[1]
        self.calls.append((self.params.copy(), x.copy()))
        return self

    def predict_proba(self, x):
        return np.tile([0.25, 0.75], (len(x), 1))

    def predict(self, x):
        return np.ones(len(x))


class Classifier(Estimator):
    def fit(self, x, y, sample_weight=None):
        return self.record(x)


class Regressor(Estimator):
    def fit(self, x, y, sample_weight=None):
        return self.record(x)


def fake_root():
    return SimpleNamespace(gROOT=Mock(), TH1=Mock())


class Driver(unittest.TestCase):
    def test_bump_truth_pass_only_formula_plain_mean_and_stop(self):
        inputs, bkg, ratio = toy()
        inputs["MCgen"] = inputs["MCgen"].astype(float)
        inputs["MCgen"][:, 4] = [1.23, 1.38, 1.23]
        factors, mean = W.injected_weights(inputs)
        np.testing.assert_allclose(factors, [1.3, 1 + 0.3 / np.e, 1.0], rtol=1e-15)
        self.assertAlmostEqual(mean, (1.3 + 1 + 0.3 / np.e) / 2)
        inputs["MCgen"][:, 4] = 3
        plan, plan_sha = W.load_plan()
        with patch.object(L, "closure_inputs") as closure, self.assertRaisesRegex(ValueError, "C3"):
            W.unfold_run(inputs, bkg, ratio, W.run_identity(plan, plan_sha, "4D-bump"))
        closure.assert_not_called()

    def test_bump_changes_closure_target_and_pseudo_data_only(self):
        inputs, bkg, ratio = toy()
        plan, sha = W.load_plan()
        run = W.run_identity(plan, sha, "4D-bump")
        with (patch.object(W, "record_fits", side_effect=lambda: nullcontext([])),
              patch.object(P, "unfold", return_value=(np.zeros(W.SHAPE), [])) as unfold):
            arrays, evidence = W.unfold_run(inputs, bkg, ratio, run)
        passed, cols, *_ = unfold.call_args.args
        self.assertEqual(cols, [0, 1, 2, 3])
        self.assertIs(passed["w_truth"], inputs["w_truth"])
        self.assertIs(passed["w_reco"], inputs["w_reco"])
        self.assertIs(passed["denom_nd"], inputs["denom_nd"])
        self.assertAlmostEqual(passed["measured_weights"][0], 1.3)
        self.assertGreater(evidence["bump_mean"], 1.01)
        _, nominal = L.closure_inputs(inputs, np.ones(3))
        mask = nominal.ravel() > 0
        self.assertTrue(np.all(arrays["xtrue_flat"][mask] > nominal.ravel()[mask]))

    def test_rounding_reaches_refinement_steps_and_regressor(self):
        inputs, bkg, ratio = toy()
        plan, plan_sha = W.load_plan()
        with ExitStack() as stack:
            stack.enter_context(patch.dict(sys.modules, {"ROOT": fake_root(), "lightgbm": SimpleNamespace(
                LGBMClassifier=Classifier, LGBMRegressor=Regressor)}))
            stack.enter_context(patch.object(W.s5n_pseudo, "refine_params", W.s5n_pseudo.refine_params))
            stack.enter_context(patch.object(W.s5n_pseudo, "code_digests", W.s5n_pseudo.code_digests))
            stack.enter_context(patch.object(W.s5n_pseudo, "TRUTHS", W.s5n_pseudo.TRUTHS))
            stack.enter_context(patch.object(W.s5n_pseudo, "truth_weight", W.s5n_pseudo.truth_weight))
            W.s5e_candidate.install("R")
            for arm, width in (("4D", 4), ("5D", 5)):
                for seed in W.SEEDS:
                    Classifier.calls.clear()
                    run = W.run_identity(plan, plan_sha, f"{arm}-round-{seed}")
                    arrays, evidence = W.unfold_run(inputs, bkg, ratio, run)
                    self.assertTrue(A.c2(run | evidence)["pass"])
                    self.assertEqual(tuple(arrays["shape"]), W.SHAPE)
                    ji, jb = W.s5p_numerics.jittered(inputs, bkg, seed)
                    gen = ji["MCgen"][:2, :width]
                    reco = ji["MCreco"][:1, :width]
                    obs = ji["measured"][:, :width]
                    tmpl = jb["bkg_reco"][:, :width]
                    measured = np.concatenate([obs, tmpl])
                    expected = [measured, np.concatenate([reco, measured]), gen[:1], np.vstack([gen, gen])]
                    self.assertEqual(len(Classifier.calls), 16)
                    self.assertEqual(Classifier.calls[0][0]["num_leaves"], 31)
                    self.assertEqual(Classifier.calls[0][0]["n_estimators"], 400)
                    for i, (params, seen) in enumerate(Classifier.calls):
                        want = expected[0 if i == 0 else (i - 1) % 3 + 1]
                        self.assertEqual(seen.dtype, np.float64)
                        np.testing.assert_array_equal(seen, want)
                        self.assertTrue(np.any(seen != seen.astype(np.float32)))
                        if i:
                            self.assertEqual((params["n_estimators"], params["num_leaves"]), (100, 8))
                    self.assertEqual(gen[0, 0], inputs["MCgen"][0, 0])

    def test_all_feature_nominal_passes_legacy_arguments(self):
        inputs, bkg, ratio = toy()
        plan, plan_sha = W.load_plan()
        run = W.run_identity(plan, plan_sha, "replay")
        out = np.zeros(W.SHAPE)
        arrays = {"axes": np.array(L.AXES5[2:]), "nedges": 5}
        backgrounds = bkg | {"meta": json.dumps({"npz_sha256": "toy"})}
        with TemporaryDirectory() as tmp, ExitStack() as stack:
            tmp = Path(tmp)
            np.savez(tmp / "input.npz", **arrays)
            np.savez(tmp / "bkg.npz", **backgrounds)
            stack.enter_context(patch.object(P.s5c_unfold, "load_inputs", return_value=inputs))
            stack.enter_context(patch.object(L, "sha256_path", return_value="toy"))
            stack.enter_context(patch.object(L, "load_json", return_value=ratio))
            stack.enter_context(patch.object(W.s5e_candidate, "install"))
            stack.enter_context(patch.object(W.s5n_pseudo, "write_product", return_value=0))
            stack.enter_context(patch.dict(sys.modules, {"lightgbm": SimpleNamespace(__version__="toy")}))
            stack.enter_context(patch.object(W, "record_fits", side_effect=lambda: nullcontext([])))
            calls = {}
            for mod, name in ((L, "row_weight"), (L, "prior_inputs"), (W.s5n_pseudo, "build_data"),
                              (P, "measured_negweight"), (P, "unfold")):
                if name == "measured_negweight":
                    mock = patch.object(mod, name, return_value=(inputs["measured"], np.ones(3), {}))
                elif name == "unfold":
                    mock = patch.object(mod, name, return_value=(out, []))
                else:
                    mock = patch.object(mod, name, wraps=getattr(mod, name))
                calls[name] = stack.enter_context(mock)
            with redirect_stdout(StringIO()):
                rc = P.main(["--rung", "L-5D-PV", "--arm", "e", "--features", "all",
                             "--npz", str(tmp / "input.npz"), "--bkg", str(tmp / "bkg.npz"),
                             "--ratio", "toy.json", "--expect-npz-sha256", "toy", "--expect-bkg-sha256", "toy",
                             "--expect-ratio-sha256", "toy", "--out", str(tmp / "out.npz")])
            self.assertEqual(rc, 0)
            W.unfold_run(inputs, {k: backgrounds[k] for k in bkg}, ratio, run)
            for name, spy in calls.items():
                with self.subTest(name=name):
                    legacy, study = [item.args for item in spy.call_args_list]
                    self.assertEqual(len(legacy), len(study))
                    for x, y in zip(legacy, study):
                        if isinstance(x, dict):
                            self.assertEqual(x.keys(), y.keys())
                            for k in x:
                                np.testing.assert_equal(x[k], y[k])
                        else:
                            np.testing.assert_equal(x, y)

    def test_run_list_matches_declared_inputs_and_pairing(self):
        plan, _ = W.load_plan()
        config = L.load_json(W.HERE / "config.json")["rungs"]["L-5D-PV"]
        for k in ("npz", "bkg"):
            self.assertEqual(plan["inputs"][k], {"sha256": config[k]["sha256"], "path": Path(config[k]["path"]).name})
        for prefix in ("5D", "4D"):
            rows = [r for name, r in plan["runs"].items() if name.startswith(prefix + "-")]
            self.assertEqual(len(rows), 16)
            self.assertEqual([r["rounding_seed"] for r in rows if r["rounding_seed"] is not None], list(range(10)))
            self.assertEqual([r["ratio"] for r in rows if r["ratio"] != "tune_v1"], list(W.VERTICES))


class Products(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)
        self.plan, self.plan_sha = W.load_plan()
        self.base = np.ones(W.SHAPE)
        self.ids = {"J": list(range(109)), "EW": L.ew_headline().tolist(), "PTPZ": list(range(205))}
        sha = self.plan["inputs"]["npz"]["sha256"]
        cells = {"rung": "L-5D-PV", "inputs": {"npz": {"sha256": sha}}, "spaces": {
            s: {"n_space": n, "cells": self.ids[s]} for s, n in (("J", 243), ("EW", 42), ("PTPZ", 224))}}
        sig = {"schema": "w-study-sigma-stat/1", "input_npz_sha256": sha}
        for s in ("J", "EW"):
            sig[s] = {"cells": self.ids[s], "sigma_stat": [1.0] * len(self.ids[s])}
        for filename, doc in (("cells.json", cells), ("sigma.json", sig)):
            (self.path / filename).write_text(json.dumps(doc))
        np.savez_compressed(self.path / "reference.npz", xsec_flat=self.base.ravel())
        for name in self.plan["runs"]:
            self.write(name)

    def write(self, name, changes=None, nonfinite=False, scale=1.0):
        run = W.run_identity(self.plan, self.plan_sha, name)
        n = 5 if run["features"] == "all" else 4
        fits = {"omnifold": [n] * 15, "refinement": [n] if run["mode"] == "data" else []}
        meta = dict(run, missed_reco=True, estimator_config={"n_features_in_": fits}, bump_mean=1.1)
        meta.update(changes or {})
        target = self.base.copy()
        if run["mode"] == "bump":
            target[..., 1] *= 1.3
        y = target * scale
        if nonfinite:
            y[0, 0, 0, 0, 0] = np.nan
        arrays = {"xtrue_flat": target.ravel()} if run["mode"] != "data" else {}
        np.savez_compressed(self.path / f"{name}.npz", shape=W.SHAPE, xsec_flat=y.ravel(),
                            meta=json.dumps(meta), **arrays)

    def analyze(self):
        with patch.object(A, "input_path", side_effect=lambda plan, base, key: self.path /
                          (key + (".npz" if key == "reference" else ".json"))), patch.dict(
                              sys.modules, {"ROOT": fake_root()}):
            return A.analyze(self.plan, self.plan_sha, self.path, self.path)

    def test_complete_and_missing_keep_available_readouts(self):
        report = self.analyze()
        self.assertEqual(report["verdict"], "NOT WORSE", report["reasons"])
        self.assertEqual(report["readouts"]["5D"]["2"]["bottom_line"]["ratio"], 0.0)
        (self.path / "4D-round-9.npz").unlink()
        report = self.analyze()
        self.assertEqual(report["verdict"], "INCONCLUSIVE")
        self.assertTrue(any("4D-round-9" in reason for reason in report["reasons"]))
        self.assertIn("J_sd_over_sigma_stat", report["readouts"]["5D"]["4"])
        self.assertIn("bottom_line", report["readouts"]["4D+W-reported"]["2"])

    def test_wrong_arm_seed_or_input(self):
        name = "4D-round-5"
        for key, value in (("arm", "5D"), ("rounding_seed", 3), ("input_sha256", {"npz": "wrong"})):
            with self.subTest(key=key):
                self.write(name, {key: value})
                report = self.analyze()
                self.assertEqual(report["verdict"], "INCONCLUSIVE")
                self.assertIn(f"{name}: mismatched {key}", report["reasons"])

    def test_rounding_spread_uses_sample_sd_and_cell_integrals(self):
        self.write("4D-round-9", scale=2.0)
        report = self.analyze()
        self.assertEqual(report["verdict"], "WORSE on R4")
        integrals = L.integrated(self.base, L.AXES5)
        j = L.readout_space(integrals, L.AXES5, "J")[self.ids["J"]]
        median = report["readouts"]["4D+W-reported"]["4"]["J_sd_over_sigma_stat"]["median"]
        self.assertAlmostEqual(median / np.median(j), 1 / np.sqrt(10))

    def test_unreadable_and_nonfinite_product(self):
        name = "5D-bump"
        self.write(name, nonfinite=True)
        report = self.analyze()
        self.assertEqual(report["verdict"], "INCONCLUSIVE")
        self.assertIn(f"{name}: invalid or non-finite xsec_flat", report["reasons"])
        (self.path / f"{name}.npz").write_bytes(b"unreadable")
        report = self.analyze()
        self.assertEqual(report["verdict"], "INCONCLUSIVE")
        self.assertTrue(any(r.startswith(name + ":") for r in report["reasons"]))


if __name__ == "__main__":
    unittest.main()
