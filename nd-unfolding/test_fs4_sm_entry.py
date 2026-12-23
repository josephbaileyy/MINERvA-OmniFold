#!/usr/bin/env python3
"""Exercise the smooth entry with staged files and stand-ins for the runners."""
from __future__ import annotations

import argparse
import builtins
import contextlib
import copy
import hashlib
import io
import json
import os
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import fs4_sm_entry as sm
import fs4_t0_entry as t0


class SmoothRefusal(Exception):
    pass


class ExpectationRNG:
    pass


class SmoothEntryTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        stage = self.root / "staged"
        stage.mkdir()
        self.input = stage / "input.npz"
        self.bkg = stage / "background.npz"
        self.reco = np.array([[0, 0, 0, 0, 0], [.5, .6, .7, .8, .9], [0, 0, 1, 0, 0],
                              [0, 0, 0, -.1, 0], [.2, .1, 0, .3, .4]], dtype=np.float32)
        self.weights = np.arange(1, 6, dtype=np.int16)
        np.savez(self.input)
        np.savez(self.bkg, bkg_reco=self.reco, bkg_w=self.weights)
        self.config = self.root / "candidate:C2.json"
        self.config.write_text("{}")
        self.input_sha = t0.sha256_path(self.input)
        self.bkg_sha = t0.sha256_path(self.bkg)
        self.config_sha = t0.sha256_path(self.config)
        self.staged = {"npz": str(self.input), "bkg": str(self.bkg), "bank": str(stage / "bank"),
                       "detector_dir": str(stage / "detector"), "ratios_root": str(stage / "ratios"),
                       "ratios": {}, "forbid": [str(self.root / "original")]}
        self.roots = self.enterContext(mock.patch.object(t0, "roots", return_value=self.staged))
        self.enterContext(mock.patch.dict(os.environ))
        os.environ.pop("FS4_TASK_ID", None)

        self.templates = []
        self.edge_reads = []
        self.smooth_calls = []
        self.base_calls = []
        self.entry_calls = []
        self.template_counts_at_entry = []
        self.builds = []
        self.writes = []
        self.refine_calls = 0
        self.runner_rc = 0
        self.write_count = 1
        self.double_install = False
        self.inject_data = False
        self.inject_construction = False
        self.use_expectation_rng = True
        self.force_refine = False
        self.background = None
        self.meta_edit = lambda meta: None
        self.before_write = lambda arrays, meta: None
        self.after_hold = lambda: None
        self.actual_evidence = self.evidence
        self.load_inputs = mock.Mock(side_effect=self.inputs)
        self.build_data = mock.Mock(side_effect=AssertionError("build_data was called"))
        self.original_refine = lambda: (np.ones(1), self.evidence())
        self.pseudo = self.module(
            "s5n_pseudo", np=np, s5c_unfold=types.SimpleNamespace(load_inputs=self.load_inputs),
            fid_mask=self.fid_mask, build_pseudo=self.build_pseudo, build_data=self.build_data,
            refine=self.original_refine, refine_params=lambda: {}, code_digests=lambda: {},
            truth_weight=lambda: 1, TRUTHS=("nominal",), recorded_classifier=self.recorded_classifier,
            write_product=self.write_product,
        )
        self.s5e = self.module("s5e_candidate", install=self.base_install, main=self.s5e_main)
        self.smooth = self.module("smooth_candidate", install=self.smooth_install, template_rows=self.template_rows,
                                  N_ROWS=64, SmoothRefusal=SmoothRefusal)
        self.truths = self.module("s5p_truths", load_fine_rho=lambda ratio: ratio)
        self.module("s5p_nullexp", ExpectationRNG=ExpectationRNG)
        self.module("estimator_stability_probe", main=self.probe_main)
        self.original_truths = self.pseudo.TRUTHS
        self.truth_contents = tuple(self.original_truths)
        self.baseline = [(self.pseudo, key, getattr(self.pseudo, key))
                         for key in ("refine", "refine_params", "code_digests", "truth_weight",
                                     "build_pseudo", "write_product", "recorded_classifier")]
        self.baseline.extend([(self.s5e, "install", self.s5e.install),
                              (self.truths, "load_fine_rho", self.truths.load_fine_rho),
                              (argparse.ArgumentParser, "parse_args", argparse.ArgumentParser.parse_args)])

    def module(self, name, **attrs):
        module = types.ModuleType(name)
        vars(module).update(attrs)
        self.enterContext(mock.patch.dict(sys.modules, {name: module}))
        return module

    def inputs(self, path):
        self.assertEqual(path, self.input)
        self.assertEqual(len(self.templates), self.load_inputs.call_count - 1)
        reads = self.edge_reads

        class EdgesOnly:
            def __getitem__(self, key):
                reads.append(key)
                if key != "edges":
                    raise AssertionError(key)
                return [np.array([0, 1])] * 5

        return EdgesOnly()

    @staticmethod
    def fid_mask(coords, edges):
        low, high = (np.array(bounds) for bounds in zip(*edges))
        return ((coords >= low) & (coords < high)).all(axis=1)

    def template_rows(self, exp):
        self.assertEqual(set(exp), {"tmpl", "tmpl_w"})
        self.assertEqual(exp["tmpl_w"].dtype, np.dtype(float))
        self.templates.append(exp)
        return exp["tmpl"].copy(), self.smooth.N_ROWS

    def base_install(self, label):
        self.base_calls.append(label)
        self.pseudo.refine_params = lambda: {"base": label}
        self.pseudo.code_digests = lambda: {"candidate": label}
        self.pseudo.truth_weight = lambda: 2
        if isinstance(self.pseudo.TRUTHS, list):
            self.pseudo.TRUTHS.append("ratio_nd")
        else:
            self.pseudo.TRUTHS += ("ratio_nd",)
        return {"base": label}

    def smooth_install(self, candidate, path, sha, template, n_rows):
        if t0.sha256_path(path) != sha:
            raise SmoothRefusal("config sha256 mismatch")
        self.assertEqual(len(self.templates), self.load_inputs.call_count)
        self.smooth_calls.append((candidate, path, sha, template, n_rows))
        self.s5e.install("B0")
        base_digests = self.pseudo.code_digests
        self.pseudo.code_digests = lambda: {**base_digests(), "candidate": candidate, "config_sha256": sha}

        def refine():
            self.refine_calls += 1
            record = []
            with self.pseudo.recorded_classifier(None, record):
                record.append({"n_estimators": 11})
            return np.ones(1), self.actual_evidence(candidate)

        self.pseudo.refine = refine

    @staticmethod
    @contextlib.contextmanager
    def recorded_classifier(_u2d, _record):
        yield

    def build_pseudo(self, *args, no_background=False):
        self.builds.append(no_background)
        background = self.background if self.background is not None else float(not no_background)
        return {"pseudo_background_events": background}

    def evidence(self, candidate="C2"):
        identity = {"candidate": candidate, "config_sha256": self.config_sha}
        if candidate == "C4":
            identity.update(torch_num_threads=32, torch_num_interop_threads=1)
        else:
            identity.update(overlap_path="subsample", overlap_k=4, overlap_seed=5,
                            overlap_n_rows=self.smooth.N_ROWS)
        return {"ran": True, "n_template_rows": 3, "identity": identity}

    def write_product(self, out, arrays, meta):
        self.writes.append((out, arrays, meta))
        out.parent.mkdir(parents=True, exist_ok=True)
        np.savez(out, **arrays, meta=json.dumps(meta))
        return 0

    def probe_main(self, args):
        self.assertEqual(args[:2], ["--candidate", "control"])
        self.assertEqual(args[3], "--")
        return self.runner(args[2], "R", args[4:])

    def s5e_main(self, args):
        self.assertEqual(args[0], "--candidate")
        self.assertEqual(args[2], "--")
        return self.runner("s5e", args[1], args[3:])

    def runner(self, route, label, args):
        self.entry_calls.append((route, label))
        self.template_counts_at_entry.append(len(self.templates))
        if route == "s5e":
            self.s5e.install(label)
        parser = argparse.ArgumentParser()
        for key in ("npz", "bkg", "out"):
            parser.add_argument(f"--{key}", type=Path, required=True)
        for name in ("expect-npz-sha256", "expect-bkg-sha256", "pairs", "pseudo-seeds", "bootstrap-seeds", "pseudo-seed"):
            parser.add_argument(f"--{name}")
        if route == "closure":
            parser.add_argument("--bank", type=Path, required=True)
            parser.add_argument("--detector-dir", type=Path, required=True)
        parser.add_argument("--construction", default="data" if self.inject_construction else "pseudo")
        parser.add_argument("--data", action="store_true", default=self.inject_data)
        ns = parser.parse_args(args)
        if route != "s5e":
            self.s5e.install(label)
        if self.double_install:
            self.s5e.install(label)

        rng = ExpectationRNG if route == "closure" and self.use_expectation_rng else np.random.default_rng
        with mock.patch.object(np.random, "default_rng", rng):
            experiment = self.pseudo.build_pseudo({}, {}, "nominal", 0., 2, 3, None)
        no_background = self.builds[-1]
        evidence = {"ran": False, "n_template_rows": 0}
        if not no_background or self.force_refine:
            _, evidence = self.pseudo.refine()
        meta = {"code_sha256": self.pseudo.code_digests(), "refinement": evidence, "experiment": experiment}
        self.meta_edit(meta)
        for i in range(self.write_count):
            arrays = {"xsec_flat": np.ones(1)}
            self.before_write(arrays, meta)
            self.pseudo.write_product(ns.out / f"product-{i}.npz", arrays, meta)
        self.after_hold()
        return self.runner_rc

    def argv(self, route="stability", *, signal_only=False, out=None, candidate="C2"):
        common = ["--candidate", candidate, "--config", f"{self.config}:{self.config_sha}"]
        if signal_only:
            common.append("--signal-only")
        if route in ("stability", "closure"):
            entry = [t0.PROBE, "--candidate", "control", route, "--"]
        else:
            entry = [t0.S5E, "--candidate", route, "--"]
        args = ["--npz", str(self.input), "--bkg", str(self.bkg),
                "--expect-npz-sha256", self.input_sha, "--expect-bkg-sha256", self.bkg_sha,
                "--out", str(out or self.root / "out")]
        if route == "closure":
            args += ["--bank", self.staged["bank"], "--detector-dir", self.staged["detector_dir"],
                     "--pseudo-seeds", "3:3"]
        if route == "stability":
            args += ["--construction", "pseudo", "--pseudo-seed", "3", "--pairs=-:-"]
        return [*common, "--", *entry, *args]

    @staticmethod
    def replace(argv, option, value):
        i = argv.index(option)
        return [*argv[:i + 1], str(value), *argv[i + 2:]]

    def invoke(self, argv, rc=0, message=None):
        with contextlib.redirect_stderr(io.StringIO()) as stderr:
            try:
                result = sm.main(argv)
            except SystemExit as exc:
                result = exc.code
        message_text = stderr.getvalue()
        self.assertEqual(result, rc, message_text)
        if message:
            self.assertIn(message, message_text)
        return message_text

    def assert_restored(self):
        for module, name, original in self.baseline:
            self.assertIs(getattr(module, name), original, name)
        self.assertIs(self.pseudo.TRUTHS, self.original_truths)
        self.assertEqual(tuple(self.pseudo.TRUTHS), self.truth_contents)

    def assert_no_output(self):
        self.assertEqual(self.writes, [])
        self.assertFalse(any(self.root.glob("out*/product-*.npz")))

    def remember_product(self, arrays, meta):
        self.submitted = arrays, meta
        self.expected_product = copy.deepcopy(self.submitted)

    @staticmethod
    def arrays_equal(actual, expected):
        return actual.keys() == expected.keys() and all(
            actual[key].dtype == value.dtype and np.array_equal(actual[key], value)
            for key, value in expected.items()
        )

    def test_r1_install_recursion_and_restoration(self):
        self.invoke(self.argv("R"))
        self.assertEqual(self.entry_calls, [("s5e", "R")])
        self.assertEqual(self.smooth_calls[0][:3], ("C2", self.config, self.config_sha))
        self.assertEqual(self.base_calls, ["B0"])
        self.assert_restored()
        self.double_install = True
        with self.assertRaisesRegex(RuntimeError, "install.*once"):
            sm.main(self.argv("B0", out=self.root / "out-second"))
        self.assertEqual(self.base_calls, ["B0", "B0"])
        self.assertEqual(len(self.smooth_calls), 2)
        self.assertEqual(len(self.writes), 1)
        self.assert_restored()

    def test_r2_template_uses_nominal_dump_and_edges_only(self):
        argv = self.replace(self.argv(), "--npz", f"{self.input.parent}/./{self.input.name}")
        self.invoke(argv)
        changed = self.replace(self.argv(out=self.root / "out-changed"), "--pseudo-seed", "44")
        changed[changed.index("--pairs=-:-")] = "--pairs=-:123"
        self.invoke(changed)
        self.assertEqual(self.edge_reads, ["edges", "edges"])
        self.assertEqual(self.template_counts_at_entry, [1, 2])
        self.assertEqual(self.build_data.call_count, 0)
        for exp in self.templates:
            np.testing.assert_array_equal(exp["tmpl"], self.reco[[0, 1, 4]])
            np.testing.assert_array_equal(exp["tmpl_w"], self.weights[[0, 1, 4]])
        np.testing.assert_array_equal(self.smooth_calls[0][3], self.smooth_calls[1][3])
        self.assertEqual(self.smooth_calls[0][4], self.smooth.N_ROWS)

    def test_r2_refuses_inputs_before_loading(self):
        argv = self.argv()
        self.invoke(self.replace(argv, "--expect-npz-sha256", "0" * 64), 4, "--npz digest")
        self.invoke(self.replace(argv, "--expect-bkg-sha256", "0" * 64), 4, "--bkg digest")
        self.invoke(self.replace(argv, "--npz", self.root / "other.npz"), 2, "staged input")
        self.load_inputs.assert_not_called()
        self.assertEqual(self.templates, [])
        self.assertEqual(self.entry_calls, [])
        self.assert_no_output()

    def test_r2_refuses_unreadable_background(self):
        truncated = self.bkg.read_bytes()[:-16]
        backgrounds = (
            ("missing bkg_w", lambda: np.savez(self.bkg, bkg_reco=self.reco)),
            ("missing bkg_reco", lambda: np.savez(self.bkg, bkg_w=self.weights)),
            ("empty", lambda: self.bkg.write_bytes(b"")),
            ("truncated", lambda: self.bkg.write_bytes(truncated)),
            ("plain text", lambda: self.bkg.write_text("not an npz file\n")),
        )
        for problem, write in backgrounds:
            with self.subTest(problem=problem):
                write()
                self.bkg_sha = t0.sha256_path(self.bkg)
                self.load_inputs.reset_mock()
                self.invoke(self.argv(), 4, "cannot read the staged inputs")
                self.assert_no_output()
                self.assert_restored()

    def test_r3_signal_only_success(self):
        self.invoke(self.argv("closure", signal_only=True))
        self.assertEqual(self.builds, [True])
        self.assertEqual(self.base_calls, ["B0"])
        self.assertEqual(self.refine_calls, 0)
        meta = self.writes[0][2]
        self.assertTrue(meta["fs4"]["signal_only"])
        self.assertFalse(meta["refinement"]["ran"])

    def test_r3_signal_only_refusals(self):
        argv = self.argv("closure", signal_only=True)
        self.background = 1.0
        self.invoke(argv, 4, "background events")
        self.background = None
        self.force_refine = True
        self.invoke(argv, 4, "called refine")
        self.assertEqual(self.refine_calls, 0)
        self.force_refine = False
        self.use_expectation_rng = False
        self.invoke(argv, 4, "expectation branch")
        for route in ("stability", "B0", "R"):
            with self.subTest(route=route):
                self.invoke(self.argv(route, signal_only=True), 2, "--signal-only")
        self.assert_no_output()
        self.assert_restored()

    def test_r3_signal_only_refuses_caught_refine_attempt(self):
        def try_refine(meta):
            with self.assertRaisesRegex(sm.ProductRefusal, "called refine"):
                self.pseudo.refine()
            self.assertIs(meta["refinement"]["ran"], False)

        self.meta_edit = try_refine
        self.invoke(self.argv("closure", signal_only=True), 4, "called refine")
        self.assertEqual(self.builds, [True])
        self.assert_no_output()
        self.assert_restored()

    def test_r3_signal_only_refuses_refine_attempt_after_hold(self):
        def try_refine():
            with self.assertRaisesRegex(sm.ProductRefusal, "called refine"):
                self.pseudo.refine()
            attempts.append("after hold")

        attempts = []
        self.after_hold = try_refine
        self.invoke(self.argv("closure", signal_only=True), 4, "the entry violated the audit, install or signal-only checks")
        self.assertEqual(attempts, ["after hold"])
        self.assertEqual(self.builds, [True])
        self.assert_no_output()
        self.assert_restored()

    def test_r3_signal_only_refuses_second_build_after_hold(self):
        def build_again():
            self.assert_no_output()
            with mock.patch.object(np.random, "default_rng", ExpectationRNG):
                self.pseudo.build_pseudo({}, {}, "nominal", 0., 2, 3, None)

        self.after_hold = build_again
        self.invoke(self.argv("closure", signal_only=True), 4, "the entry violated the audit, install or signal-only checks")
        self.assertEqual(self.builds, [True, True])
        self.assert_no_output()
        self.assert_restored()

    def test_r4_new_candidates_run_all_routes(self):
        for candidate in ("C3P", "C4"):
            for route, signal_only in (("stability", False), ("closure", False), ("closure", True), ("R", False)):
                with self.subTest(candidate=candidate, route=route, signal_only=signal_only):
                    out = self.root / f"out-{candidate}-{route}-{signal_only}"
                    installs, writes, refines = len(self.smooth_calls), len(self.writes), self.refine_calls
                    self.invoke(self.argv(route, candidate=candidate, signal_only=signal_only, out=out))
                    self.assertEqual([call[:3] for call in self.smooth_calls[installs:]],
                                     [(candidate, self.config, self.config_sha)])
                    self.assertEqual(len(self.writes), writes + 1)
                    self.assertEqual(list(out.glob("*.npz")), [out / "product-0.npz"])
                    meta = self.writes[-1][2]
                    self.assertEqual(meta["code_sha256"]["candidate"], candidate)
                    for key, expected in (("install", candidate), ("candidate", candidate),
                                          ("cell", f"T0,{candidate}"), ("config_sha256", self.config_sha)):
                        self.assertEqual(meta["fs4"][key], expected, key)
                    self.assertEqual(self.refine_calls - refines, int(not signal_only))

    def test_r4_witnesses_task_id_and_t0_key_parity(self):
        first = self.argv()
        second = self.replace(first, "--out", self.root / "out-other")
        self.invoke(first)
        self.invoke(second)
        with mock.patch.dict(os.environ, {"FS4_TASK_ID": "queue-row-77"}):
            self.invoke(self.replace(first, "--out", self.root / "out-queue"))
        blocks = [meta["fs4"] for _, _, meta in self.writes]
        self.assertEqual(blocks[0]["task_id"], hashlib.sha256(json.dumps(first).encode()).hexdigest())
        self.assertEqual(blocks[1]["task_id"], hashlib.sha256(json.dumps(second).encode()).hexdigest())
        self.assertNotEqual(blocks[0]["task_id"], blocks[1]["task_id"])
        self.assertEqual(blocks[2]["task_id"], "queue-row-77")
        self.assertEqual(blocks[0]["schema"], "fs4-sm-product/1")
        self.assertEqual(blocks[0]["cell"], "T0,C2")
        self.assertEqual(blocks[0]["candidate"], "C2")
        self.assertEqual(blocks[0]["config_sha256"], self.config_sha)
        self.assertEqual(blocks[0]["n_rows"], self.smooth.N_ROWS)
        self.assertEqual(blocks[0]["refine_fits"], [{"n_estimators": 11}])
        self.assertEqual(blocks[0]["entry"], "probe-stability")
        self.assertFalse(blocks[0]["signal_only"])
        baseline_argv = ["--install", "B0", *self.replace(first, "--out", self.root / "out-t0")[4:]]
        self.assertEqual(t0.main(baseline_argv), 0)
        self.assertEqual(set(blocks[0]), set(self.writes[-1][2]["fs4"]) |
                         {"cell", "task_id", "config_sha256", "candidate", "n_rows"})

    def test_r4_rejects_bad_product_evidence(self):
        def edit_identity(meta, key, value):
            identity = meta["refinement"]["identity"]
            if value is None:
                identity.pop(key)
            else:
                identity[key] = value

        edits = [
            lambda meta: meta["code_sha256"].update(candidate="R"),
            lambda meta: meta["refinement"].pop("identity"),
            lambda meta: meta.update(refinement=None),
            lambda meta: meta["refinement"].update(identity=[]),
        ]
        for key, value in (("candidate", "R"), ("config_sha256", "0" * 64), ("overlap_path", None),
                           ("overlap_path", "axis_gap"), ("overlap_path", np.array(["subsample"])),
                           ("overlap_k", None), ("overlap_k", 4.0), ("overlap_k", True),
                           ("overlap_seed", "5"), ("overlap_n_rows", None)):
            edits.append(lambda meta, k=key, v=value: edit_identity(meta, k, v))
        for candidate in ("C2", "C3P"):
            argv = self.argv(candidate=candidate)
            for i, edit in enumerate(edits):
                with self.subTest(candidate=candidate, edit=i):
                    self.meta_edit = edit
                    self.invoke(argv, 4)
                    self.assert_no_output()
            with self.subTest(candidate=candidate, failure="missing refinement evidence"):
                self.meta_edit = lambda meta: None
                with mock.patch.object(self, "actual_evidence", return_value=None):
                    self.invoke(argv, 4, "identity dict")
                self.assert_no_output()

    def test_r4_rejects_bad_c4_and_swapped_evidence(self):
        def refuse(candidate, evidence, message):
            before = len(self.writes)
            out = self.root / f"out-{before}"
            self.meta_edit = lambda meta: meta.update(refinement=evidence)
            self.invoke(self.argv(candidate=candidate, out=out), 4, message)
            self.assertEqual(len(self.writes), before)
            self.assertFalse(any(out.glob("*.npz")))

        with self.subTest(key="identity"):
            evidence = self.evidence("C4")
            del evidence["identity"]
            refuse("C4", evidence, "identity")

        invalid = {
            "candidate": ("C2",), "config_sha256": ("0" * 64,),
            "torch_num_threads": (None, 32.0, "32", True),
            "torch_num_interop_threads": (None, 1.0, "1", True),
            "overlap_path": ("subsample",), "overlap_k": (4,),
            "overlap_seed": (5,), "overlap_n_rows": (self.smooth.N_ROWS,),
        }
        for key, values in invalid.items():
            for value in values:
                with self.subTest(key=key, value=value):
                    evidence = self.evidence("C4")
                    identity = evidence["identity"]
                    if value is None:
                        del identity[key]
                    else:
                        identity[key] = value
                    refuse("C4", evidence, key)

        for candidate, source in (("C4", "C2"), ("C2", "C4")):
            with self.subTest(candidate=candidate, identity_from=source):
                evidence = self.evidence(source)
                evidence["identity"]["candidate"] = candidate
                refuse(candidate, evidence, "refinement identity")

    def test_r5_config_and_entry_refusals(self):
        argv = self.argv()
        for candidate in ("C2", "C3P", "C4"):
            for bad in ("no-colon", f":{self.config_sha}", f"{self.config}:short", f"{self.config}:" + "g" * 64):
                with self.subTest(candidate=candidate, config=bad):
                    self.invoke(self.replace(self.argv(candidate=candidate), "--config", bad), 2, "PATH:SHA256")
        self.invoke(self.argv(candidate="unknown"), 2, "usage:")
        incorrect = argv.copy()
        incorrect[5] = "s5p_numerics.py"
        self.invoke(incorrect, 2, "unknown entry")
        self.invoke(self.replace(argv, "--config", f"{self.config}:" + "0" * 64), 4, "config sha256")
        self.assertEqual(self.base_calls, [])
        self.assert_no_output()
        self.assert_restored()

    def test_r5_refusal_prints_distinct_cause_once(self):
        message = "unable to import the C4 fit"

        def refuse(*args):
            raise SmoothRefusal(message) from ImportError(cause)

        for cause, suffix in (("no synthetic fit", " (ImportError: no synthetic fit)"), (message, "")):
            with self.subTest(cause=cause), mock.patch.object(self.smooth, "install", side_effect=refuse):
                self.assertEqual(self.invoke(self.argv(candidate="C4"), 4), f"refusing: {message}{suffix}\n")
                self.assert_no_output()

    def test_r6_observed_arguments_before_all_preflight(self):
        options = [("--data",), ("--dat",), ("--d",), ("--data=1",)]
        construction = [("--construction", "data"), ("--construction=data",), ("--cons=data",)]
        for route, signal in (("stability", False), ("closure", False), ("closure", True),
                              ("B0", False), ("R", False)):
            argv = self.argv(route, signal_only=signal, out=self.root / f"out-{route}-{signal}")
            failures = [
                argv,
                self.replace(argv, "--expect-npz-sha256", "0" * 64),
                self.replace(argv, "--expect-bkg-sha256", "0" * 64),
                self.replace(argv, "--npz", self.root / "not-staged.npz"),
                self.replace(argv, "--bkg", self.root / "missing.npz"),
                self.replace(argv, "--config", f"{self.config}:" + "0" * 64),
                self.replace(argv, "--config", "malformed"),
                self.replace(argv, "--candidate", "C3P"),
                self.replace(argv, "--candidate", "C4"),
            ]
            bkg_index = argv.index("--bkg")
            failures.append([*argv[:bkg_index], *argv[bkg_index + 2:]])
            before = len(self.writes)
            entries_before = len(self.entry_calls)
            if route in ("stability", "closure"):
                route_options = options + construction
            else:
                route_options = options
            with contextlib.ExitStack() as stack:
                self.roots.side_effect = AssertionError("roots before observed-data guard")
                stack.callback(setattr, self.roots, "side_effect", None)
                for obj, key in ((t0, "sha256_path"), (np, "load"), (self.pseudo.s5c_unfold, "load_inputs"),
                                 (builtins, "open"), (Path, "open"),
                                 (self.smooth, "install"), (self.s5e, "install")):
                    stack.enter_context(mock.patch.object(obj, key, side_effect=AssertionError(key)))
                for option in route_options:
                    for i, variant in enumerate(failures):
                        with self.subTest(route=route, signal=signal, option=option, failure=i):
                            self.invoke([*variant, *option], 2, "observed data")
                self.assertEqual(len(self.writes), before)
                self.assertEqual(len(self.entry_calls), entries_before)
            self.invoke(argv)
            self.assertEqual(len(self.writes), before + 1)

    def test_r6_namespace_guard(self):
        for route in ("stability", "closure", "B0", "R"):
            with self.subTest(route=route):
                self.inject_data = True
                self.invoke(self.argv(route), 2, "observed data")
        self.inject_data = False
        self.inject_construction = True
        self.invoke(self.argv("closure"), 2, "observed data")
        self.assertEqual(self.builds, [])
        self.assert_no_output()
        self.assert_restored()

    def test_r7_multi_product_namespace(self):
        argv = self.argv()
        self.invoke([*argv, "--pairs=-:1,-:2"], 2, "--pairs")
        self.invoke([*argv, "--pseudo-seeds", "1:2"], 2, "--pseudo-seeds")
        self.invoke([*self.argv("B0"), "--bootstrap-seeds", "0:1"], 2, "--bootstrap-seeds")
        self.assertEqual(self.builds, [])
        self.assert_no_output()

    def test_r7_pair_syntax(self):
        for pairs in ("bogus", "1", "1:2:3", "a:1", "1:a"):
            with self.subTest(pairs=pairs):
                self.invoke([*self.argv()[:-1], f"--pairs={pairs}"], 2, "--pairs")
                self.assertEqual(self.smooth_calls, [])
                self.assertEqual(self.base_calls, [])
                self.assertEqual(self.builds, [])
                self.assert_no_output()
        for pairs in ("-:-", "1:-", "1:101"):
            with self.subTest(pairs=pairs):
                argv = self.argv(out=self.root / f"out-{len(self.writes)}")
                before = len(self.writes)
                self.invoke([*argv[:-1], f"--pairs={pairs}"])
                self.assertEqual(len(self.writes), before + 1)

    def test_r7_refuses_fractional_pair_before_install(self):
        self.invoke([*self.argv()[:-1], "--pairs", "1.5:-"], 2, "--pairs")
        self.assertEqual(self.smooth_calls, [])
        self.assertEqual(self.base_calls, [])
        self.assertEqual(self.builds, [])
        self.assert_no_output()

    def test_r7_publish_only_on_success_with_one_write(self):
        argv = self.argv()
        self.after_hold = self.assert_no_output
        for count in (0, 2):
            with self.subTest(count=count):
                self.write_count = count
                self.invoke(argv, 5, "expected one product")
        self.write_count = 1
        self.runner_rc = 9
        self.invoke(argv, 9)
        self.assert_no_output()
        self.runner_rc = 0
        self.invoke(argv)
        self.assertEqual(len(self.writes), 1)

    def test_r7_publishes_product_as_submitted(self):
        changes = {
            "refinement identity": lambda arrays, meta: meta["refinement"]["identity"].update(overlap_k=99),
            "candidate digest": lambda arrays, meta: meta["code_sha256"].update(candidate="R"),
            "experiment value": lambda arrays, meta: meta["experiment"].update(pseudo_background_events=2.0),
            "experiment key": lambda arrays, meta: meta["experiment"].update(extra=True),
            "array contents": lambda arrays, meta: arrays["xsec_flat"].fill(2),
            "array replacement": lambda arrays, meta: arrays.update(xsec_flat=np.zeros(1)),
            "array key": lambda arrays, meta: arrays.update(extra=np.ones(1)),
        }
        self.before_write = self.remember_product
        for i, (name, change) in enumerate(changes.items()):
            with self.subTest(change=name):
                self.after_hold = lambda: change(*self.submitted)
                self.invoke(self.argv(out=self.root / f"out-{i}"))
                out, arrays, meta = self.writes[-1]
                expected_arrays, expected_meta = self.expected_product
                with np.load(out) as dump:
                    disk_meta = json.loads(dump["meta"].item())
                    disk_arrays = {key: dump[key] for key in dump.files if key != "meta"}
                disk_block = disk_meta.pop("fs4")
                self.assertTrue(disk_block == meta["fs4"], "fs4 metadata differs on disk")
                matches = {
                    "writer metadata": {key: value for key, value in meta.items() if key != "fs4"} == expected_meta,
                    "disk metadata": disk_meta == expected_meta,
                    "writer arrays": self.arrays_equal(arrays, expected_arrays),
                    "disk arrays": self.arrays_equal(disk_arrays, expected_arrays),
                }
                self.assertEqual([key for key, equal in matches.items() if not equal], [])

    def test_r7_leaves_runner_product_alone(self):
        self.before_write = self.remember_product
        self.invoke(self.argv())
        arrays, meta = self.submitted
        expected_arrays, expected_meta = self.expected_product
        self.assertNotIn("fs4", meta.keys())
        self.assertTrue(meta == expected_meta, "runner metadata changed")
        self.assertTrue(self.arrays_equal(arrays, expected_arrays), "runner arrays changed")

    def test_r1_source_hashes_and_truths_on_success_and_exception(self):
        files = [sm._ND / "fs4_t0_entry.py", sm._ND / "s5e_candidate.py"]
        before = [t0.sha256_path(path) for path in files]
        self.invoke(self.argv())
        self.assert_restored()

        def fail_after_hold():
            raise RuntimeError("runner failed")

        self.after_hold = fail_after_hold
        with self.assertRaisesRegex(RuntimeError, "runner failed"):
            sm.main(self.argv(out=self.root / "out-exception"))
        self.assert_restored()
        self.assertEqual(len(self.writes), 1)
        self.assertEqual([t0.sha256_path(path) for path in files], before)

    def test_r1_restores_truths_tuple(self):
        truths = ("nominal", "eavail_shape", "q3_given_eavail_w")

        def check_installed(meta):
            self.assertIsNot(self.pseudo.TRUTHS, truths)
            self.assertIsInstance(self.pseudo.TRUTHS, tuple)
            self.assertEqual(self.pseudo.TRUTHS, truths + ("ratio_nd",))
            if outcome == "refusal":
                meta["code_sha256"]["candidate"] = "R"

        def fail_after_hold():
            raise RuntimeError("runner failed")

        self.meta_edit = mock.Mock(side_effect=check_installed)
        self.original_truths = self.truth_contents = truths
        for outcome in ("success", "exception", "refusal"):
            with self.subTest(outcome=outcome):
                self.pseudo.TRUTHS = truths
                self.meta_edit.reset_mock()
                argv = self.argv(out=self.root / f"out-{outcome}")
                if outcome == "exception":
                    self.after_hold = fail_after_hold
                    with self.assertRaisesRegex(RuntimeError, "runner failed"):
                        sm.main(argv)
                    self.after_hold = lambda: None
                elif outcome == "refusal":
                    self.invoke(argv, 4, "code_sha256.candidate")
                else:
                    self.invoke(argv)
                self.meta_edit.assert_called_once()
                self.assert_restored()

    def test_r1_truths_list_is_restored_in_place(self):
        """The real TRUTHS is a tuple, as in setUp. A list, which the B0 install extends in place, is restored too."""
        truths = self.pseudo.TRUTHS = ["nominal"]
        self.invoke(self.argv())
        self.assertIs(self.pseudo.TRUTHS, truths)
        self.assertEqual(truths, ["nominal"])

    def test_staged_audit_and_fine_ratio_relocation(self):
        original = Path(self.staged["forbid"][0]) / "ratio.npz"
        relocated = Path(self.staged["ratios_root"]) / original.name
        bank_file = Path(self.staged["bank"]) / "cv.npz"
        for path in (original, relocated, bank_file):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b"ratio or bank contents")
        ratio_sha = t0.sha256_path(relocated)
        self.staged["ratios"][str(original)] = (str(relocated), ratio_sha)
        ratio = {"rho_npz": {"path": str(original), "sha256": ratio_sha}}

        def read_ratio(doc):
            self.assertEqual(doc["rho_npz"], {"path": str(relocated), "sha256": ratio_sha})
            return Path(doc["rho_npz"]["path"]).read_bytes()

        def read_staged():
            self.assertEqual(self.truths.load_fine_rho(ratio), b"ratio or bank contents")
            bank_file.read_bytes()

        self.after_hold = read_staged
        with mock.patch.object(self.truths, "load_fine_rho", read_ratio):
            self.invoke(self.argv())
        self.assertEqual(self.writes[0][2]["fs4"]["opened"], sorted(map(str, (relocated, bank_file))))
        self.assertEqual(ratio["rho_npz"]["path"], str(original))

        def attempt_original():
            with self.assertRaises(PermissionError):
                original.read_bytes()

        self.after_hold = attempt_original
        self.invoke(self.argv(out=self.root / "out-refused"), 4, "audit")
        self.assertEqual(len(self.writes), 1)
        self.assert_restored()


class InstallerEvidenceTest(unittest.TestCase):
    def test_real_installer_evidence(self):
        self.enterContext(mock.patch.dict(os.environ))
        import test_smooth_candidate as contract

        for candidate, fixture, threads in (("C2", contract.SmoothCandidateTest, 1),
                                            ("C3P", contract.C3PTest, 1), ("C4", contract.C4Test, 32)):
            with self.subTest(candidate=candidate):
                case = fixture()
                try:
                    case.setUp()
                    getattr(case, f"install_{candidate.lower()}")()
                    _, evidence = case.pseudo.refine(case.feat, case.weights, 91, threads)
                    sm.check_evidence(evidence, candidate, case.pin)
                finally:
                    case.doCleanups()


if __name__ == "__main__":
    unittest.main()
