#!/usr/bin/env python3
"""Isolated smooth-wrapper tests with staged files and stand-in fit runners."""
import argparse
import contextlib
import importlib
import io
import json
import os
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.dont_write_bytecode = True

import fs4_sm_entry as sm
import fs4_t0_entry as t0


class SmoothRefusal(Exception):
    pass


class ExpectationRNG:
    pass


class SmoothEntryTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.inputs = self.root / "inputs.npz"
        self.bkg = self.root / "bkg.npz"
        self.config = self.root / "frozen:config.json"
        self.out = self.root / "product.json"
        self.config.write_text("{}")
        self.config_pin = t0.sha256_path(self.config)
        self.edges = [[0, 1]] * 5
        self.coords = np.array([[.3] * 5, [.2] * 4 + [1], [-.01] + [.3] * 4, [0] * 5, [.8] * 5])
        self.weights = np.array([2, 3, 5, 7, 11], dtype=np.int32)
        np.savez(self.inputs, edges=self.edges, observed=np.array([123]))
        np.savez(self.bkg, bkg_reco=self.coords, bkg_w=self.weights)
        self.staged = dict(npz=str(self.inputs), bkg=str(self.bkg), bank=str(self.root / "bank"),
                           detector_dir=str(self.root / "detector"), ratios_root=str(self.root / "ratios"),
                           ratios={}, forbid=[str(self.root / "original")])
        self.start_patch(patch.object(t0, "roots", return_value=self.staged))
        self.start_patch(patch.dict(os.environ, {"FS4_TASK_ID": "queue-row-12"}))

        self.events = []
        self.input_keys = []
        self.installs = []
        self.base_installs = []
        self.templates = []
        self.no_background = []
        self.after_install = lambda: None
        self.change_evidence = lambda ev: None
        self.change_meta = lambda meta: None
        self.expectation = True
        self.smooth_refusal = None
        self.truths = ["nominal"]

        unfold = types.ModuleType("s5c_unfold")
        unfold.load_inputs = self.load_inputs
        unfold.config_params = lambda *args: {}
        core = types.ModuleType("omnifold_nn_core")
        core.make_estimators = lambda *args, **kwargs: ()
        pseudo = self.pseudo = types.ModuleType("s5n_pseudo")
        pseudo.np, pseudo.s5c_unfold, pseudo.TRUTHS = np, unfold, self.truths
        pseudo.fid_mask = self.fid_mask
        pseudo.build_data = self.build_data
        pseudo.build_pseudo = self.build_pseudo
        pseudo.refine = lambda: (None, {"ran": True})
        pseudo.refine_params = lambda *args: {}
        pseudo.recorded_classifier = self.recorded_classifier
        pseudo.code_digests = lambda: {}
        pseudo.truth_weight = lambda *args: None
        pseudo.sha256_path = t0.sha256_path
        pseudo.write_product = self.write_product
        pseudo.main = lambda args: self.runner(args, "s5e")
        deform = types.ModuleType("s5e_deform")
        deform.install_ratio_truth = self.install_ratio_truth
        truths = types.ModuleType("s5p_truths")
        truths.load_fine_rho = lambda ratio: ratio["rho_npz"]
        stability = types.ModuleType("s5p_numerics")
        stability.main = lambda args: self.runner(args, "stability")
        closure = types.ModuleType("s5p_nullexp")
        closure.ExpectationRNG = ExpectationRNG
        closure.main = lambda args: self.runner(args, "closure")
        smooth = types.ModuleType("smooth_candidate")
        smooth.SmoothRefusal, smooth.N_ROWS = SmoothRefusal, 3
        smooth.template_rows = self.template_rows
        smooth.install = self.install_smooth
        modules = (unfold, core, pseudo, deform, truths, stability, closure, smooth)
        self.start_patch(patch.dict(sys.modules, {module.__name__: module for module in modules}))
        sys.modules.pop("s5e_candidate", None)
        sys.modules.pop("estimator_stability_probe", None)
        self.s5e = importlib.import_module("s5e_candidate")
        self.probe = importlib.import_module("estimator_stability_probe")
        self.originals = [(self.s5e, "install", self.s5e.install), (truths, "load_fine_rho", truths.load_fine_rho),
                          (argparse.ArgumentParser, "parse_args", argparse.ArgumentParser.parse_args),
                          (unfold, "config_params", unfold.config_params), (core, "make_estimators", core.make_estimators),
                          (np.random, "default_rng", np.random.default_rng)]
        self.originals.extend((pseudo, key, getattr(pseudo, key)) for key in (
            "refine", "refine_params", "code_digests", "truth_weight", "TRUTHS",
            "recorded_classifier", "build_pseudo", "write_product",
        ))

    def start_patch(self, mock):
        self.addCleanup(mock.stop)
        return mock.start()

    def load_inputs(self, path):
        self.events.append("load_inputs")
        self.assertEqual(path, self.inputs)
        test = self

        class EdgesOnly:
            def __getitem__(self, key):
                test.input_keys.append(key)
                test.assertEqual(key, "edges")
                return test.edges

        return EdgesOnly()

    @staticmethod
    def fid_mask(coords, edges):
        return ((coords >= np.asarray(edges)[:, 0]) & (coords < np.asarray(edges)[:, -1])).all(axis=1)

    def template_rows(self, exp):
        self.events.append("template_rows")
        self.assertEqual(set(exp), {"tmpl", "tmpl_w"})
        self.templates.append(exp)
        return exp["tmpl"] + exp["tmpl_w"][:, None], sys.modules["smooth_candidate"].N_ROWS

    def build_data(self, *args, **kwargs):
        self.fail("accessed observed data")

    def build_pseudo(self, *args, no_background=False):
        self.no_background.append(no_background)
        return {"pseudo_background_events": 0.0 if no_background else 2.0}

    def install_ratio_truth(self, pseudo):
        self.base_installs.append("B0")
        self.assertIs(pseudo.TRUTHS, self.truths)
        pseudo.TRUTHS.append("ratio_nd")
        pseudo.truth_weight = lambda *args: "ratio_nd"

    def install_smooth(self, candidate, config, sha, template_feat, n_rows):
        self.installs.append((candidate, config, sha, template_feat, n_rows))
        if self.smooth_refusal is not None:
            raise SmoothRefusal(self.smooth_refusal)
        self.assertEqual(t0.sha256_path(config), sha)
        self.assertEqual(self.s5e.install("B0"), {})
        base_digests = self.pseudo.code_digests
        self.pseudo.code_digests = lambda: dict(base_digests(), candidate=candidate, config_sha256=sha)

        def refine():
            record = []
            with self.pseudo.recorded_classifier(None, record):
                record.append({"max_depth": 4})
            evidence = {"ran": True, "identity": {"candidate": candidate, "config_sha256": sha,
                        "overlap_path": "subsample", "overlap_k": 5, "overlap_seed": 3, "overlap_n_rows": n_rows}}
            self.change_evidence(evidence)
            return None, evidence

        self.pseudo.refine = refine

    @contextlib.contextmanager
    def recorded_classifier(self, u2d, record):
        yield

    @staticmethod
    def write_product(out, arrays, meta):
        with out.open("x") as file:
            json.dump(meta, file)
        return 0

    def runner(self, args, route):
        self.events.append("entry")
        ap = argparse.ArgumentParser()
        for key in ("npz", "bkg", "out", "bank", "detector-dir"):
            ap.add_argument(f"--{key}", type=Path)
        for key in ("expect-npz-sha256", "expect-bkg-sha256", "construction", "pseudo-seeds", "pairs", "mc-fraction"):
            ap.add_argument(f"--{key}")
        ap.add_argument("--pseudo-seed", type=int)
        ap.add_argument("--config", default="R")
        ap.add_argument("--truth", choices=self.pseudo.TRUTHS)
        # --data models a parsed data=True on all routes, including closure,
        # whose real parser has no observed-data option.
        for key in ("data", "expectation", "no-nuisance"):
            ap.add_argument(f"--{key}", action="store_true")
        ns = ap.parse_args(args)
        if route != "s5e":
            self.s5e.install(ns.config)
        self.after_install()
        if ns.data or ns.construction == "data":
            self.pseudo.build_data()
        if route == "closure" and self.expectation:
            with patch.object(np.random, "default_rng", ExpectationRNG):
                experiment = self.pseudo.build_pseudo()
        else:
            experiment = self.pseudo.build_pseudo()
        if experiment["pseudo_background_events"]:
            _, refinement = self.pseudo.refine()
            refinement["n_template_rows"] = 1
        else:
            refinement = {"ran": False, "n_template_rows": 0}
        meta = dict(experiment=experiment, refinement=refinement, code_sha256=self.pseudo.code_digests())
        self.change_meta(meta)
        return self.pseudo.write_product(ns.out, {}, meta)

    def argv(self, route="stability", *, signal_only=False, npz_pin=None, bkg_pin=None, out=None):
        args = ["--candidate", "C2", "--config", f"{self.config}:{self.config_pin}"]
        if signal_only:
            args.append("--signal-only")
        args.append("--")
        if route in ("stability", "closure"):
            args += [t0.PROBE, "--candidate", "control", route, "--"]
        else:
            args += [t0.S5E, "--candidate", route, "--", "--truth", "ratio_nd"]
        args += ["--npz", str(self.inputs), "--bkg", str(self.bkg), "--out", str(out or self.out),
                 "--expect-npz-sha256", npz_pin or t0.sha256_path(self.inputs),
                 "--expect-bkg-sha256", bkg_pin or t0.sha256_path(self.bkg)]
        if route == "stability":
            args += ["--construction", "pseudo", "--pseudo-seed", str(self.probe.STABILITY_PSEUDO_SEED), "--pairs=-:1"]
        if route == "closure":
            args += ["--bank", self.staged["bank"], "--detector-dir", self.staged["detector_dir"],
                     "--pseudo-seeds", f"{self.probe.CLOSURE_SEED}:{self.probe.CLOSURE_SEED}", "--expectation",
                     "--no-nuisance", "--mc-fraction", self.probe.CLOSURE_MC_FRACTION]
        return args

    def invoke(self, args):
        error = io.StringIO()
        with contextlib.redirect_stderr(error):
            try:
                rc = sm.main(args)
            except SystemExit as exc:
                rc = exc.code
        return rc, error.getvalue()

    def assert_restored(self):
        for module, key, original in self.originals:
            self.assertIs(getattr(module, key), original, key)
        self.assertEqual(self.pseudo.TRUTHS, ["nominal"])

    def test_a_f_install_recursion_and_restoration(self):
        paths = [HERE / name for name in ("fs4_t0_entry.py", "s5e_candidate.py")]
        before = [t0.sha256_path(path) for path in paths]
        self.assertEqual(self.invoke(self.argv("B0")), (0, ""))
        candidate, path, sha, _, n_rows = self.installs[0]
        self.assertEqual((candidate, path, sha, n_rows), ("C2", self.config, self.config_pin, 3))
        self.assertEqual(self.base_installs, ["B0"])
        self.assert_restored()
        self.after_install = lambda: self.s5e.install("R")
        with self.assertRaisesRegex(RuntimeError, "once"):
            self.invoke(self.argv("R"))
        self.assertEqual(len(self.installs), 2)
        self.assertEqual(self.base_installs, ["B0", "B0"])
        self.assert_restored()
        self.assertEqual([t0.sha256_path(path) for path in paths], before)

    def test_a_rejects_wrong_or_repeated_inner_install(self):
        smooth = sys.modules["smooth_candidate"]
        for label in ("R", "B0"):
            with self.subTest(label=label):
                def invalid_install(*args):
                    self.install_smooth(*args)
                    self.s5e.install(label)

                with patch.object(smooth, "install", invalid_install):
                    with self.assertRaisesRegex(RuntimeError, "saved B0 install once"):
                        self.invoke(self.argv())
                self.assertFalse(self.out.exists())
                self.assert_restored()
        self.assertEqual(self.base_installs, ["B0", "B0"])

    def test_b_nominal_template_before_entry_ignores_jitter_and_seed(self):
        args = self.argv()
        self.assertEqual(self.invoke(args), (0, ""))
        args[args.index("--pairs=-:1")] = "--pairs=-:19"
        args[args.index("--out") + 1] = str(self.root / "jitter.json")
        self.assertEqual(self.invoke(args), (0, ""))
        with patch.object(self.probe, "STABILITY_PSEUDO_SEED", 19):
            self.assertEqual(self.invoke(self.argv(out=self.root / "seed.json")), (0, ""))
        self.assertEqual(self.events, ["load_inputs", "template_rows", "entry"] * 3)
        self.assertEqual(self.input_keys, ["edges"] * 3)
        for exp in self.templates:
            np.testing.assert_array_equal(exp["tmpl"], self.coords[[0, 3, 4]])
            np.testing.assert_array_equal(exp["tmpl_w"], [2., 7., 11.])
            self.assertEqual(exp["tmpl_w"].dtype, np.dtype(float))
        for install in self.installs[1:]:
            np.testing.assert_array_equal(self.installs[0][3], install[3])

    def test_b_bad_input_digest_refuses_before_loading(self):
        for key in ("npz_pin", "bkg_pin"):
            with self.subTest(key=key):
                rc, error = self.invoke(self.argv(**{key: "0" * 64}))
                self.assertEqual(rc, 4)
                self.assertIn("digest", error)
        self.assertEqual(self.events, [])
        self.assertEqual(self.installs, [])
        self.assertFalse(self.out.exists())
        self.assert_restored()

    def test_c_signal_only_expectation(self):
        args = self.argv("closure", signal_only=True)
        self.assertEqual(self.invoke(args), (0, ""))
        self.assertTrue(json.loads(self.out.read_text())["fs4"]["signal_only"])
        self.assertEqual(self.no_background, [True])
        self.assertEqual(self.base_installs, ["B0"])
        self.out.unlink()
        for block, key, value in (("experiment", "pseudo_background_events", 2), ("refinement", "ran", True)):
            with self.subTest(key=key):
                self.change_meta = lambda meta: meta[block].update({key: value})
                rc, error = self.invoke(args)
                self.assertEqual(rc, 4)
                self.assertIn("signal-only", error)
                self.assertFalse(self.out.exists())
        self.expectation = False
        self.assertIn("expectation branch", self.invoke(args)[1])
        self.assertFalse(self.out.exists())
        self.assert_restored()

    def test_c_signal_only_requires_closure(self):
        for route in ("stability", "B0", "R"):
            with self.subTest(route=route):
                self.assertEqual(self.invoke(self.argv(route, signal_only=True))[0], 2)
        self.assertEqual(self.installs, [])
        self.assertFalse(self.out.exists())

    def test_d_refuses_bad_product_or_fit_identity(self):
        for key, value in (("identity", None), ("candidate", "R"), ("config_sha256", "wrong"),
                           ("overlap_path", None), ("overlap_path", "axis_gap"), ("overlap_k", None),
                           ("overlap_k", "5"), ("overlap_seed", False), ("overlap_n_rows", 3.0)):
            with self.subTest(key=key, value=value):
                def change(ev):
                    fields = ev if key == "identity" else ev["identity"]
                    if value is None:
                        fields.pop(key)
                    else:
                        fields[key] = value

                self.change_evidence = change
                rc, error = self.invoke(self.argv())
                self.assertEqual(rc, 4)
                self.assertIn(key, error)
                self.assertFalse(self.out.exists())
                self.assert_restored()
        self.change_evidence = lambda ev: None
        self.change_meta = lambda meta: meta["code_sha256"].update(candidate="R")
        rc, error = self.invoke(self.argv())
        self.assertEqual(rc, 4)
        self.assertIn("code_sha256.candidate", error)
        self.assertFalse(self.out.exists())
        self.change_meta = lambda meta: meta["refinement"].pop("identity")
        self.assertEqual(self.invoke(self.argv())[0], 4)
        self.assertFalse(self.out.exists())

    def test_d_metadata_keys_extend_t0(self):
        self.change_evidence = lambda ev: ev["identity"].update(overlap_path="full")
        self.assertEqual(self.invoke(self.argv()), (0, ""))
        block = json.loads(self.out.read_text())["fs4"]
        reference = self.root / "t0.json"
        args = self.argv(out=reference)
        try:
            self.assertEqual(t0.run(["--install", "B0", *args[4:]], self.root), 0)
        finally:
            for module, key, original in self.originals:
                setattr(module, key, original)
            self.truths[:] = ["nominal"]
        t0_block = json.loads(reference.read_text())["fs4"]
        self.assertEqual(set(block), set(t0_block) | {"cell", "task_id", "config_sha256", "candidate", "n_rows"})
        self.assertEqual(block["entry"], t0_block["entry"])
        self.assertEqual(block["schema"], "fs4-sm-product/1")
        self.assertEqual(block["cell"], "T0,C2")
        self.assertEqual(block["task_id"], "queue-row-12")
        self.assertEqual(block["config_sha256"], self.config_pin)
        self.assertEqual(block["candidate"], "C2")
        self.assertEqual(block["n_rows"], 3)
        self.assertEqual(block["install_calls"], 1)
        self.assertEqual(block["refine_fits"], [{"max_depth": 4}])

    def test_e_cli_errors_and_smooth_refusal(self):
        for bad in ("no-separator", ":" + "a" * 64, "path:short", "path:" + "z" * 64):
            with self.subTest(config=bad):
                args = self.argv()
                args[3] = bad
                rc, error = self.invoke(args)
                self.assertEqual(rc, 2)
                self.assertIn("PATH:SHA256", error)
        for candidate in ("C3P", "C4"):
            args = self.argv()
            args[1] = candidate
            rc, error = self.invoke(args)
            self.assertEqual(rc, 2)
            self.assertIn("not wired", error)
        args = self.argv()
        args[5] = "s5p_numerics.py"
        self.assertEqual(self.invoke(args)[0], 2)
        self.assertEqual(self.events, [])
        self.smooth_refusal = "frozen config refuses"
        rc, error = self.invoke(self.argv("R"))
        self.assertEqual(rc, 4)
        self.assertIn(self.smooth_refusal, error)
        self.assertEqual(self.base_installs, [])
        self.assertFalse(self.out.exists())
        self.assert_restored()

    def test_g_observed_data_on_every_route(self):
        for route, signal_only in (("stability", False), ("closure", False), ("closure", True), ("B0", False), ("R", False)):
            with self.subTest(route=route, signal_only=signal_only):
                out = self.root / f"{route}-{signal_only}.json"
                args = self.argv(route, signal_only=signal_only, out=out)
                previous = len(self.installs)
                rc, error = self.invoke([*args, "--data"])
                self.assertEqual(rc, 2)
                self.assertIn("M5-hybrid", error)
                self.assertFalse(out.exists())
                self.assertEqual(len(self.installs), previous)
                self.assertEqual(len(self.base_installs), previous)
                self.assert_restored()
                self.assertEqual(self.invoke(args), (0, ""))
                self.assertTrue(out.is_file())
                self.assertEqual(len(self.installs), previous + 1)
                self.assert_restored()

    def test_g_probe_data_construction_in_parsed_namespace(self):
        # PROBE has an earlier argv guard. Bypass it to exercise the smooth
        # wrapper on the namespace returned by the runner's argparse parser.
        with patch.object(self.probe, "_refuse", return_value=None):
            for route in ("stability", "closure"):
                with self.subTest(route=route):
                    rc, error = self.invoke([*self.argv(route), "--construction", "data"])
                    self.assertEqual(rc, 2)
                    self.assertIn("M5-hybrid", error)
                    self.assertFalse(self.out.exists())
                    self.assertEqual(self.installs, [])
                    self.assert_restored()
        self.assertEqual(self.invoke(self.argv()), (0, ""))
        self.assertTrue(self.out.is_file())

    def test_t0_audit_and_fine_ratio_relocation(self):
        bank = Path(self.staged["bank"])
        ratios = Path(self.staged["ratios_root"])
        original = Path(self.staged["forbid"][0])
        for folder in (bank, ratios, original):
            folder.mkdir()
        nominal = bank / "cv.npz"
        staged_ratio = ratios / "rho.npz"
        original_ratio = original / staged_ratio.name
        for path in (nominal, staged_ratio, original_ratio):
            path.write_bytes(b"placeholder")
        sha = t0.sha256_path(staged_ratio)
        self.staged["ratios"][str(original_ratio)] = (str(staged_ratio), sha)

        def open_staged():
            nominal.read_bytes()
            rho = sys.modules["s5p_truths"].load_fine_rho({"rho_npz": {"path": str(original_ratio), "sha256": sha}})
            Path(rho["path"]).read_bytes()

        self.after_install = open_staged
        self.assertEqual(self.invoke(self.argv()), (0, ""))
        block = json.loads(self.out.read_text())["fs4"]
        self.assertEqual(block["opened"], [str(nominal), str(staged_ratio)])
        self.assertEqual(block["opened_roots"], t0.opened_roots(self.staged))
        self.after_install = original_ratio.read_bytes
        denied_out = self.root / "denied.json"
        with self.assertRaisesRegex(PermissionError, "original path"):
            self.invoke(self.argv(out=denied_out))
        self.assertFalse(denied_out.exists())
        self.assertEqual(original_ratio.read_bytes(), b"placeholder")
        self.assert_restored()


if __name__ == "__main__":
    unittest.main()
