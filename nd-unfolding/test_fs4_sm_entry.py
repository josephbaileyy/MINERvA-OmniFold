#!/usr/bin/env python3
"""Exercise the smooth entry with stand-ins for the experiment and smooth fit."""

import argparse
import contextlib
import hashlib
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from types import ModuleType, SimpleNamespace
from unittest.mock import Mock, patch

sys.dont_write_bytecode = True
ND = Path(__file__).resolve().parent
sys.path.insert(0, str(ND))

import numpy as np

import fs4_sm_entry as sm
import fs4_t0_entry as t0


def module(name, **attrs):
    stub = ModuleType(name)
    vars(stub).update(attrs)
    return stub


class SmoothRefusal(Exception):
    pass


class SmoothEntryTest(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.nominal = self.root / "nominal.npz"
        self.nominal.write_bytes(b"nominal file with a pinned digest")
        self.bkg = self.root / "bkg.npz"
        self.reco = np.array([[0, .3, .3, .3, .3], [.5, .5, .5, .5, .5],
                              [.2, 1, .2, .2, .2], [-.1, .3, .3, .3, .3]])
        np.savez(self.bkg, bkg_reco=self.reco, bkg_w=np.array([2, 3, 5, 7]))
        self.npz_sha = t0.sha256_path(self.nominal)
        self.bkg_sha = t0.sha256_path(self.bkg)
        self.config_sha = "a1" * 32
        self.config = self.root / "config:C2.json"
        self.target = self.root / "product.json"
        self.bank = self.root / "bank"
        self.bank.mkdir()
        self.bank_file = self.bank / "cv.npz"
        self.bank_file.write_bytes(b"bank fixture")
        self.original = self.root / "original"
        self.original.mkdir()
        self.original_file = self.original / "rho.npz"
        self.original_file.write_bytes(b"original fixture")
        self.ratios = self.root / "ratios"
        self.ratios.mkdir()
        self.ratio = self.ratios / self.original_file.name
        self.ratio.write_bytes(b"staged fixture")
        self.ratio_sha = t0.sha256_path(self.ratio)
        self.staged = {"npz": str(self.nominal), "bkg": str(self.bkg), "bank": str(self.bank),
                       "detector_dir": str(self.root / "detector"), "ratios_root": str(self.ratios),
                       "ratios": {str(self.original_file): (str(self.ratio), self.ratio_sha)},
                       "forbid": [str(self.original)]}
        self.enterContext(patch.object(t0, "roots", return_value=self.staged))
        self.enterContext(patch.dict(os.environ, FS4_TASK_ID="smooth-test-row"))

        self.edges = [np.array([0, 1])] * 5
        self.edges_access = Mock(return_value=self.edges)

        class EdgesOnly:
            def __getitem__(inner, key):
                self.assertEqual(key, "edges")
                return self.edges_access(key)

        self.events = []
        self.loaded = Mock(return_value=EdgesOnly())
        self.allowed_background = None
        self.refinement_metadata = None
        self.force_code_candidate = None
        self.expectation = True
        self.second_install = False
        self.entry_error = None
        self.smooth_error = None
        self.inner_calls = ["B0"]
        self.fit_count = 1
        self.identity = {"candidate": "C2", "config_sha256": self.config_sha, "overlap_path": "subsample",
                         "k": 10, "seed": 42, "n_rows": 2}
        self.fit_evidence = lambda: {"ran": True, "identity": dict(self.identity), "n_template_rows": 2}
        self.build = Mock(side_effect=self.build_pseudo)
        self.writer = Mock(side_effect=self.write_product)
        self.pseudo = module(
            "s5n_pseudo", np=np, s5c_unfold=SimpleNamespace(load_inputs=self.loaded),
            fid_mask=self.fid_mask, build_data=Mock(side_effect=AssertionError("build_data was called")),
            build_pseudo=self.build, write_product=self.writer, code_digests=lambda: {},
            refine=lambda *a: (None, {"ran": True}), refine_params=lambda *a: {},
            recorded_classifier=self.recorded_classifier, truth_weight=Mock(),
            main=lambda args: self.runner(args), sha256_path=self.code_digest,
        )
        self.deform = module("s5e_deform", install_ratio_truth=self.install_ratio_truth)
        self.probe = module("estimator_stability_probe", main=Mock(side_effect=self.probe_main))
        self.smooth = module("smooth_candidate", N_ROWS=2, SmoothRefusal=SmoothRefusal,
                             template_rows=Mock(side_effect=self.template_rows),
                             install=Mock(side_effect=self.install_smooth))
        self.truths = module("s5p_truths", load_fine_rho=lambda ratio: Path(ratio["rho_npz"]["path"]).read_bytes())
        self.nullexp = module("s5p_nullexp", ExpectationRNG=type("ExpectationRNG", (), {}))
        self.enterContext(patch.dict(sys.modules, {m.__name__: m for m in (
            self.pseudo, self.deform, self.probe, self.smooth, self.truths, self.nullexp,
        )}))
        import s5e_candidate

        self.s5e = s5e_candidate
        self.original_install = Mock(wraps=s5e_candidate.install)
        self.enterContext(patch.object(s5e_candidate, "install", self.original_install))
        self.saved = [(self.pseudo, key, getattr(self.pseudo, key)) for key in (
            "refine", "refine_params", "code_digests", "recorded_classifier", "build_pseudo", "build_data",
            "truth_weight", "write_product",
        )]
        self.saved += [(self.s5e, "install", self.original_install),
                       (self.truths, "load_fine_rho", self.truths.load_fine_rho),
                       (argparse.ArgumentParser, "parse_args", argparse.ArgumentParser.parse_args)]

    def fid_mask(self, reco, edges):
        self.assertIs(edges, self.edges)
        return ((reco >= 0) & (reco < 1)).all(axis=1)

    def template_rows(self, exp):
        self.events.append("template")
        self.assertEqual(set(exp), {"tmpl", "tmpl_w"})
        np.testing.assert_array_equal(exp["tmpl"], self.reco[:2])
        np.testing.assert_array_equal(exp["tmpl_w"], np.array([2., 3.]))
        self.assertEqual(exp["tmpl_w"].dtype, np.dtype(float))
        return exp["tmpl"].copy(), self.smooth.N_ROWS

    def install_ratio_truth(self, pseudo):
        pseudo.truth_weight = lambda *args: None

    def code_digest(self, path):
        if path == ND / "s5e_deform.py":
            return hashlib.sha256(b"stand-in for s5e_deform").hexdigest()
        return t0.sha256_path(path)

    def install_smooth(self, candidate, config_path, config_sha, template_feat, n_rows):
        self.events.append("install smooth")
        if self.smooth_error:
            raise self.smooth_error
        self.assertEqual((candidate, config_path, config_sha, n_rows), ("C2", self.config, self.config_sha, 2))
        np.testing.assert_array_equal(template_feat, self.reco[:2])
        for arg in self.inner_calls:
            self.s5e.install(arg)
        self.pseudo.refine = lambda *args: (None, self.fit_evidence())
        prior_digests = self.pseudo.code_digests
        self.pseudo.code_digests = lambda: {
            **prior_digests(), "candidate": self.force_code_candidate or candidate, "config_sha256": config_sha,
        }

    @contextlib.contextmanager
    def recorded_classifier(self, model, record):
        yield
        record.append({"random_state": 17})

    def build_pseudo(self, *, no_background=False):
        background = self.allowed_background
        return {"pseudo_background_events": (0.0 if no_background else 1.0) if background is None else background}

    def write_product(self, out, arrays, meta):
        self.assertNotIn("obs", arrays)
        out.write_text(json.dumps(meta))
        return 0

    def probe_main(self, args):
        self.events.append("probe main")
        return self.runner(args[4:], probe=True, closure=args[2] == "closure")

    def runner(self, args, probe=False, closure=False):
        parser = argparse.ArgumentParser()
        for name in ("npz", "bkg", "bank", "detector-dir", "out"):
            parser.add_argument(f"--{name}", type=Path)
        for name in ("expect-npz-sha256", "expect-bkg-sha256", "jitter-seed", "pseudo-seed", "construction"):
            parser.add_argument(f"--{name}")
        ns = parser.parse_args(args)
        if probe:
            self.s5e.install("R")
            if self.second_install:
                self.s5e.install("R")
        if self.entry_error:
            raise self.entry_error
        if ns.bank:
            (ns.bank / self.bank_file.name).read_bytes()
        experiment = {}
        if closure:
            rng = self.nullexp.ExpectationRNG if self.expectation else np.random.default_rng
            with patch.object(np.random, "default_rng", rng):
                experiment = self.pseudo.build_pseudo()
        refinement = {"ran": False, "n_template_rows": 0}
        for _ in range(self.fit_count):
            _, refinement = self.pseudo.refine(None, None, 42, 1)
        if self.refinement_metadata is not None:
            refinement = self.refinement_metadata
        meta = {"code_sha256": self.pseudo.code_digests(), "experiment": experiment, "refinement": refinement}
        return self.pseudo.write_product(ns.out, {}, meta)

    def args(self, candidate="C2", config=None, entry=t0.PROBE, mode="stability", signal_only=False,
             npz_sha=None, bkg_sha=None, jitter=1, pseudo_seed=2):
        front = ["--candidate", candidate, "--config", config if config is not None else f"{self.config}:{self.config_sha}"]
        body = ["--candidate", "control", mode, "--"] if entry == t0.PROBE else ["--candidate", mode, "--"]
        return front + (["--signal-only"] if signal_only else []) + ["--", entry] + body + [
            "--npz", str(self.nominal), "--expect-npz-sha256", npz_sha or self.npz_sha,
            "--bkg", str(self.bkg), "--expect-bkg-sha256", bkg_sha or self.bkg_sha,
            "--bank", self.staged["bank"], "--detector-dir", self.staged["detector_dir"],
            "--jitter-seed", str(jitter), "--pseudo-seed", str(pseudo_seed), "--out", str(self.target),
        ]

    def invoke(self, **kwargs):
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            status = sm.main(self.args(**kwargs))
        return status, err.getvalue()

    def assert_restored(self):
        for obj, key, original in self.saved:
            self.assertIs(getattr(obj, key), original, key)

    def assert_refusal(self, message, status=4, **kwargs):
        actual, err = self.invoke(**kwargs)
        self.assertEqual(actual, status, err)
        self.assertIn(message, err)
        self.assertFalse(self.target.exists())
        self.writer.assert_not_called()
        self.assert_restored()

    def test_install_via_probe_and_both_s5e_labels(self):
        for entry, mode in ((t0.PROBE, "stability"), (t0.S5E, "B0"), (t0.S5E, "R")):
            with self.subTest(entry=entry, mode=mode):
                self.events.clear()
                self.original_install.reset_mock()
                self.smooth.install.reset_mock()
                self.assertEqual(self.invoke(entry=entry, mode=mode), (0, ""))
                self.original_install.assert_called_once_with("B0")
                self.smooth.install.assert_called_once()
                self.assertEqual(self.events[0], "template")
                self.assertEqual(json.loads(self.target.read_text())["fs4"]["install_calls"], 1)
                self.target.unlink()
                self.assert_restored()

    def test_second_entry_install_raises_before_writing(self):
        self.second_install = True
        self.assert_refusal("entry must call install('R') exactly once")
        self.original_install.assert_called_once_with("B0")
        self.smooth.install.assert_called_once()

    def test_inner_install_must_call_b0_once(self):
        for calls in ([], ["R"], ["B0", "B0"]):
            with self.subTest(calls=calls):
                self.inner_calls = calls
                self.original_install.reset_mock()
                self.assert_refusal("original install('B0') exactly once")
                self.assertEqual(self.original_install.call_count, int("B0" in calls))

    def test_restores_names_when_entry_raises(self):
        self.entry_error = RuntimeError("entry failed after install")
        with self.assertRaisesRegex(RuntimeError, "entry failed after install"):
            self.invoke()
        self.original_install.assert_called_once_with("B0")
        self.writer.assert_not_called()
        self.assert_restored()

    def test_nominal_template_does_not_depend_on_jitter_or_seed(self):
        for jitter, seed in ((1, 2), (9, 2), (1, 17)):
            self.assertEqual(self.invoke(jitter=jitter, pseudo_seed=seed), (0, ""))
            self.target.unlink()
        self.assertEqual(self.smooth.template_rows.call_count, 3)
        self.assertEqual(self.loaded.call_count, 3)
        self.assertEqual([call.args for call in self.edges_access.call_args_list], [("edges",)] * 3)
        feats = [call.args[3] for call in self.smooth.install.call_args_list]
        for feat in feats:
            np.testing.assert_array_equal(feat, feats[0])
        self.pseudo.build_data.assert_not_called()
        self.assertEqual(self.events, ["template", "probe main", "install smooth"] * 3)

    def test_both_digests_are_checked_before_loading(self):
        self.assert_refusal("--npz sha256", npz_sha="0" * 64)
        self.assert_refusal("--bkg sha256", bkg_sha="0" * 64)
        self.loaded.assert_not_called()
        self.smooth.template_rows.assert_not_called()
        self.probe.main.assert_not_called()

    def test_unstaged_inputs_and_data_construction_refuse(self):
        with contextlib.redirect_stderr(io.StringIO()) as err:
            self.assertEqual(sm.main([*self.args(), "--npz", str(self.original_file)]), 2)
        self.assertIn("--npz must be the staged input", err.getvalue())
        self.loaded.assert_not_called()
        self.probe.main.assert_not_called()

        with contextlib.redirect_stderr(io.StringIO()) as err:
            with self.assertRaises(SystemExit) as exc:
                sm.main([*self.args(), "--construction", "data"])
        self.assertEqual(exc.exception.code, 2)
        self.assertIn("no --construction data", err.getvalue())
        self.pseudo.build_data.assert_not_called()
        self.writer.assert_not_called()
        self.assert_restored()

    def test_signal_only_expectation_closure(self):
        self.fit_count = 0
        self.assertEqual(self.invoke(mode="closure", signal_only=True), (0, ""))
        meta = json.loads(self.target.read_text())
        self.assertIs(meta["fs4"]["signal_only"], True)
        self.assertEqual(meta["fs4"]["entry"], "probe-closure")
        self.assertEqual(meta["experiment"]["pseudo_background_events"], 0.0)
        self.build.assert_called_once_with(no_background=True)
        self.original_install.assert_called_once_with("B0")

    def test_signal_only_refuses_background_or_refinement(self):
        self.fit_count = 0
        self.allowed_background = 1.0
        self.assert_refusal("background events are not 0", mode="closure", signal_only=True)
        self.allowed_background = 0.0
        self.refinement_metadata = {"ran": True, "n_template_rows": 0}
        self.assert_refusal("the refinement ran", mode="closure", signal_only=True)
        self.fit_count = 1
        self.assert_refusal("must not run refinement", mode="closure", signal_only=True)

    def test_signal_only_refuses_other_entries_and_random_closure(self):
        self.assert_refusal("--signal-only", status=2, signal_only=True)
        self.assert_refusal("--signal-only", status=2, entry=t0.S5E, mode="R", signal_only=True)
        self.expectation = False
        self.assert_refusal("expectation branch only", mode="closure", signal_only=True)
        self.build.assert_not_called()

    def test_bad_product_candidate_refuses(self):
        self.force_code_candidate = "R"
        self.assert_refusal("code_sha256.candidate")

    def test_bad_fit_identity_refuses(self):
        valid = self.identity.copy()
        self.fit_evidence = lambda: {"ran": True}
        self.assert_refusal("missing refinement identity")
        self.fit_evidence = lambda: {"ran": True, "identity": self.identity}
        for key, value, message in (
            ("candidate", "R", "candidate or config_sha256"),
            ("config_sha256", "0" * 64, "candidate or config_sha256"),
            ("overlap_path", None, "overlap_path"),
            ("overlap_path", "axis_gap", "overlap_path"),
            ("k", True, "k must be an int"),
            ("seed", "42", "seed must be an int"),
            ("n_rows", 2.0, "n_rows must be an int"),
        ):
            with self.subTest(key=key, value=value):
                self.identity = valid.copy()
                if value is None:
                    del self.identity[key]
                else:
                    self.identity[key] = value
                self.assert_refusal(message)

    def test_a_bad_earlier_fit_cannot_hide_behind_valid_metadata(self):
        self.fit_count = 2
        self.fit_evidence = Mock(side_effect=[{"ran": True}, {"ran": True, "identity": self.identity}])
        self.refinement_metadata = {"ran": True, "identity": self.identity}
        self.assert_refusal("missing refinement identity")
        self.assertEqual(self.fit_evidence.call_count, 2)

    def test_missing_product_refinement_identity_refuses(self):
        self.refinement_metadata = {"ran": True}
        self.assert_refusal("missing refinement identity")

    def test_metadata_extends_t0_and_records_staged_opens(self):
        self.fit_count = 0
        argv = self.args()
        with contextlib.ExitStack() as restore:
            for name in ("truth_weight", "refine_params", "code_digests"):
                restore.enter_context(patch.object(self.pseudo, name, getattr(self.pseudo, name)))
            self.assertEqual(t0.run(["--install", "B0", *argv[4:]], self.root), 0)
        t0_keys = set(json.loads(self.target.read_text())["fs4"])
        self.target.unlink()

        self.fit_count = 1
        self.identity["overlap_path"] = "full"
        self.assertEqual(self.invoke(), (0, ""))
        fs4 = json.loads(self.target.read_text())["fs4"]
        extra = {"cell": "T0,C2", "task_id": "smooth-test-row", "config_sha256": self.config_sha,
                 "candidate": "C2", "n_rows": 2}
        self.assertEqual(set(fs4), t0_keys | set(extra))
        self.assertEqual({key: fs4[key] for key in extra}, extra)
        self.assertEqual(fs4["schema"], "fs4-sm-product/1")
        self.assertEqual(fs4["entry"], "probe-stability")
        self.assertIs(fs4["signal_only"], False)
        self.assertEqual(fs4["opened"], [str(self.bank_file)])
        self.assertEqual(fs4["opened_roots"], t0.opened_roots(self.staged))
        self.assertIn({"identity": self.identity}, fs4["refine_fits"])

    def test_audit_refuses_original_paths_and_relocates_fine_ratios(self):
        runner = self.probe.main.side_effect

        def read_ratio(args):
            hyp = {"rho_npz": {"path": str(self.original_file), "sha256": self.ratio_sha}}
            self.assertEqual(self.truths.load_fine_rho(hyp), b"staged fixture")
            return runner(args)

        self.probe.main.side_effect = read_ratio
        self.assertEqual(self.invoke(), (0, ""))
        fs4 = json.loads(self.target.read_text())["fs4"]
        self.assertIn(str(self.ratio), fs4["opened"])
        self.target.unlink()

        self.probe.main.side_effect = lambda args: self.original_file.read_bytes()
        with self.assertRaisesRegex(PermissionError, "original path"):
            self.invoke()
        self.assertFalse(self.target.exists())
        self.assertEqual(self.original_file.read_bytes(), b"original fixture")
        self.assert_restored()

    def test_config_split_and_bad_forms(self):
        self.assertEqual(sm.parse(self.args())[:3], ("C2", self.config, self.config_sha))
        for config in ("no-separator", f":{self.config_sha}", "config:", "config:abcdef", "config:" + "g" * 64):
            with self.subTest(config=config):
                self.assert_refusal("--config requires PATH:SHA256", status=2, config=config)

    def test_install_and_template_refusals(self):
        self.smooth_error = SmoothRefusal("smooth config pin disagrees")
        self.assert_refusal("smooth config pin disagrees")
        self.original_install.assert_not_called()
        self.smooth.template_rows.side_effect = SmoothRefusal("template has too few rows")
        self.smooth.install.reset_mock()
        self.assert_refusal("template has too few rows")
        self.smooth.install.assert_not_called()
        self.original_install.assert_not_called()

    def test_unwired_candidates_and_unknown_entry(self):
        for candidate in ("C3P", "C4"):
            self.assert_refusal(f"{candidate} not wired", candidate=candidate)
        self.assert_refusal("unknown entry", status=2, entry="s5p_numerics.py")
        self.smooth.template_rows.assert_not_called()

    def test_source_files_unchanged(self):
        files = [ND / "fs4_t0_entry.py", ND / "s5e_candidate.py"]
        before = [hashlib.sha256(path.read_bytes()).hexdigest() for path in files]
        self.assertEqual(self.invoke(), (0, ""))
        self.assertEqual([hashlib.sha256(path.read_bytes()).hexdigest() for path in files], before)


if __name__ == "__main__":
    unittest.main()
