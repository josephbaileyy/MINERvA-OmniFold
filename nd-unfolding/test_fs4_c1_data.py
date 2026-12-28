#!/usr/bin/env python3
"""Isolated C1 command tests for the repository snapshot."""
import argparse
import hashlib
import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from types import ModuleType
from unittest.mock import patch

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import fs4_c1_data as c1
import fs4_t1_members as members

COMMITTED = (HERE.parent / "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207"
             / "fix-study-20261209/step4/c1-g5/c1-config-v1.json")
COMMITTED_SHA256 = "f4aa7ebaa66f2e2cccb6033d816d22eff461034bbf7b351603d6f0861c3b732c"


class C1DataTests(unittest.TestCase):
    def setUp(self):
        scratch = self.enterContext(tempfile.TemporaryDirectory())
        self.root = Path(scratch)
        self.edges = self.root / "edges"
        self.index = self.edges / "INDEX.json"
        self.receipt = self.edges / "c1-data-edges.json"
        self.out = self.root / "dstrad.json"
        self.config = {
            "schema": "c1-config/1", "npz_sha256": "a" * 64, "bkg_sha256": "b" * 64,
            "eavail_ratio_sha256": None, "iters": 7, "threads": 3, "estimator_seed": 11,
            "capacity": None, "refine_config": "R", "edge_set": "E1", "max_bin": 255,
            "offset": 0.0, "lightgbm": "4.6.0",
        }
        self.spec = self.config_spec(self.config)
        self.argv = [
            "--npz", str(self.root / "inputs.npz"), "--bkg", str(self.root / "background.npz"),
            "--expect-npz-sha256", self.config["npz_sha256"], "--expect-bkg-sha256", self.config["bkg_sha256"],
            "--construction", "data", "--pairs=-:-", "--iters", "7",
            "--threads=3", "--estimator-seed", "11", "--tag", "fixture",
        ]
        self.calls = []
        self.forbidden_calls = []
        self.loaded = []
        self.exp = {"marker": "data"}
        self.mats = {r: (np.full((2, 5), 0.5, dtype=np.float32), None) for r in members.ROLES}
        self.mats["clf1"] = (self.mats["clf1"][0], np.full((1, 5), 1.5, dtype=np.float32))
        self.masks = {"clf1": [True, False], "reg": [True, True], "clf2": [True, True], "ref": [False, True]}
        self.masks = {r: np.array(mask) for r, mask in self.masks.items()}
        self.runner = ModuleType("s5p_numerics")
        self.runner.main = self.run_fixture
        self.runner.unfold_one = self.forbidden
        self.probe = ModuleType("fb_pilot_probe")
        self.probe.role_matrices = self.role_matrices
        self.probe.main = self.forbidden
        self.pilot = ModuleType("fb_pilot_s")
        self.pilot.main = self.forbidden
        self.pilot.o3_check = lambda: {"lightgbm": "4.6.0"}
        self.pilot.references = self.references
        self.pilot.prep_rebindings = self.prep_rebindings
        self.pilot.potential = self.potential
        self.edge_module = ModuleType("fb_pilot_edges")
        self.edge_module.SETS = {"E1": {"max_bin": 255, "offset": 0.0}, "E2": {}}
        self.edge_module.place = self.forbidden
        self.edge_module.build_edges = self.forbidden
        self.edge_module.load_intended = self.load_intended
        stability = ModuleType("estimator_stability_probe")
        stability.main = self.forbidden
        self.probe.esp = stability
        self.enterContext(patch.dict(sys.modules, {
            module.__name__: module for module in (
                self.runner, self.probe, self.pilot, self.edge_module, stability, ModuleType("s5n_pseudo"),
            )
        }))
        self.enterContext(patch.dict(os.environ))
        os.environ.pop("SLURM_CPUS_PER_TASK", None)
        self.bindings = [(self.runner, "unfold_one"), (self.edge_module, "place"),
                         (self.edge_module, "build_edges"), (self.pilot, "main"), (self.probe, "main"),
                         (stability, "main"), (argparse.ArgumentParser, "parse_args")]
        self.originals = [getattr(owner, name) for owner, name in self.bindings]
        self.addCleanup(self.check_restored)

    @staticmethod
    def sha(path):
        return hashlib.sha256(path.read_bytes()).hexdigest()

    def config_spec(self, document):
        path = self.root / "config.json"
        path.write_text(document if isinstance(document, str) else json.dumps(document), encoding="utf-8")
        return f"{path}:{self.sha(path)}"

    def check_restored(self):
        self.assertEqual(self.forbidden_calls, [])
        for (owner, name), original in zip(self.bindings, self.originals):
            self.assertIs(getattr(owner, name), original)
        for _, path in self.calls:
            self.assertFalse(path.exists(), path)

    def forbidden(self, *args, **kwargs):
        self.forbidden_calls.append("fit or pseudo-only entry point reached")
        raise AssertionError(self.forbidden_calls[-1])

    def run_fixture(self, argv):
        self.assertEqual(argv.count("--out"), 1)
        self.assertEqual(argv[-2], "--out")
        scratch = Path(argv[-1])
        self.assertTrue(scratch.is_dir())
        (scratch / "runner-scratch").write_text("fixture", encoding="utf-8")
        self.calls.append((argv[:-2], scratch))
        return self.runner.unfold_one(self.exp, np.float32, 11, 3, 7)

    def role_matrices(self, exp, dtype):
        self.assertIs(exp, self.exp)
        self.assertIs(dtype, np.float32)
        return self.mats

    def references(self, exp, mats):
        self.assertIs(exp, self.exp)
        self.assertIs(mats, self.mats)
        return {r: {"sim_fit": mask, "P": mats[r][0][mask]} for r, mask in self.masks.items()}

    def prep_rebindings(self, state):
        mats, refs = state["last"]
        self.assertIs(mats, self.mats)
        self.assertIs(refs["ref"]["sim_fit"], self.masks["ref"])
        self.assertEqual(state["ns"].expect_npz_sha256, self.config["npz_sha256"])
        self.assertEqual(state["ns"].expect_bkg_sha256, self.config["bkg_sha256"])
        self.assertIsNone(state["ns"].pseudo_seed)
        self.assertEqual(state["ns"].truth, "nominal")

        def place():
            return {"intended": [*range(1, 255), float("inf")]}

        def build_edges(matrices, out, sets):
            self.assertIs(matrices, self.mats)
            self.assertEqual(out, self.edges)
            self.assertEqual(sets.keys(), {"E1"})
            self.assertIs(sets["E1"], self.edge_module.SETS["E1"])
            self.assertIs(self.edge_module.place, place)
            self.assertIs(self.edge_module.build_edges, build_edges)
            out.mkdir()
            index = {"sets": {"E1": {"roles": {
                r: {"features": [self.edge_module.place() for _ in range(5)]} for r in members.ROLES
            }}}}
            self.index.write_text(json.dumps(index), encoding="utf-8")
            return index

        return {"place": place, "build_edges": build_edges}, None

    def load_intended(self, index, edge_set, role):
        self.loaded.append((index, edge_set, role))
        entries = json.loads(index.read_bytes())["sets"][edge_set]["roles"][role]["features"]
        return [np.asarray(entry["intended"], dtype=np.float64) for entry in entries]

    @staticmethod
    def potential(fit, scored, sim_fit, intended):
        counts = []
        for f, bounds in enumerate(intended):
            hit = np.isin(fit[:, f], bounds)
            sim = int(hit[sim_fit].sum())
            if scored is not None:
                sim += int(np.isin(scored[:, f], bounds).sum())
            counts.append({"simulation": sim, "observed": int(hit[~sim_fit].sum())})
        return counts

    def command(self, mode="prep", *, argv=None, spec=None):
        args = [mode, "--config", self.spec if spec is None else spec]
        args += (["--edges-out", str(self.edges)] if mode == "prep"
                 else ["--edges", str(self.edges), "--out", str(self.out)])
        log = io.StringIO()
        with redirect_stderr(log), redirect_stdout(log):
            rc = c1.main([*args, "--", *(self.argv if argv is None else argv)])
        self.assertNotIn("Traceback", log.getvalue())
        return rc, log.getvalue()

    def assert_refuses(self, mode, code, **kwargs):
        rc, log = self.command(mode, **kwargs)
        self.assertEqual(rc, code, log)
        self.assertTrue(log)
        return log

    def assert_succeeds(self, mode="prep"):
        rc, log = self.command(mode)
        self.assertEqual(rc, 0, log)

    def update_receipt(self, **changes):
        receipt = json.loads(self.receipt.read_bytes())
        self.receipt.write_text(json.dumps(receipt | changes), encoding="utf-8")

    def test_data_rule_accepts_pinned_namespace_and_refuses_changes(self):
        config, _ = c1.read_config(self.spec)
        c1.check_data_rule(c1.parse_runner_args(self.argv), config)
        other_ratio = self.root / "other-ratio.json"
        other_ratio.write_text("{}", encoding="utf-8")
        invalid = [
            "--construction=pseudo", "--pseudo-seed=0", "--pseudo-seeds=0:0", "--fixed-split-seed=0",
            "--truth=other", "--amplitude=1", "--pairs=-:1", "--pairs=-:-,-:-",
            "--expect-npz-sha256=" + "c" * 64, "--expect-bkg-sha256=" + "d" * 64,
            f"--eavail-ratio={other_ratio}", "--iters=8", "--threads=4", "--estimator-seed=12", "--config=S",
            "--capacity=100,8", "--capacity=1,2", "--capacity=", "--out=somewhere", "--ou=somewhere", "--o=somewhere",
        ]
        for option in invalid:
            with self.subTest(option=option), patch.dict(os.environ, {"SLURM_CPUS_PER_TASK": "3"}):
                self.assert_refuses("prep", 2, argv=[*self.argv, option])
        without_threads = [arg for arg in self.argv if arg != "--threads=3"]
        with patch.dict(os.environ, {"SLURM_CPUS_PER_TASK": "3"}):
            self.assert_refuses("prep", 2, argv=without_threads)
        self.assertEqual(self.calls, [])

    def test_the_committed_config_is_accepted_and_a_ratio_file_refused(self):
        spec = f"{COMMITTED}:{COMMITTED_SHA256}"
        config, digest = c1.read_config(spec)
        self.assertEqual(digest, COMMITTED_SHA256)
        self.assertIsNone(config["eavail_ratio_sha256"])
        argv = ["--npz", "n", "--bkg", "b", "--expect-npz-sha256", config["npz_sha256"],
                "--expect-bkg-sha256", config["bkg_sha256"], "--construction", "data", "--pairs=-:-",
                "--iters", "5", "--threads=32", "--estimator-seed", "42", "--tag", "fixture"]
        c1.check_data_rule(c1.parse_runner_args(argv), config)
        ratio = self.root / "ratio.json"
        ratio.write_text("{}", encoding="utf-8")
        with self.assertRaisesRegex(c1.Refusal, "--eavail-ratio = None"):
            c1.check_data_rule(c1.parse_runner_args([*argv, f"--eavail-ratio={ratio}"]), config)

    def test_f2_nondecimal_slurm_refused_before_runner(self):
        for mode in ("prep", "dstrad"):
            for value in ("", "many", "3.5", "3_2"):
                with self.subTest(mode=mode, value=value), patch.dict(os.environ, {"SLURM_CPUS_PER_TASK": value}):
                    self.assertIn("SLURM_CPUS_PER_TASK", self.assert_refuses(mode, 2))
        self.assertEqual(self.calls, [])

    def test_config_refusals(self):
        path = self.spec.rsplit(":", 1)[0]
        for spec in (path, f"{path}:abc", f"{path}:{'0' * 64}", f"{path}.missing:{'0' * 64}"):
            with self.subTest(spec=spec):
                self.assert_refuses("prep", 2, spec=spec)
        for key, value in self.config.items():
            with self.subTest(missing=key):
                self.assert_refuses("prep", 2, spec=self.config_spec({k: v for k, v in self.config.items() if k != key}))
            wrong_type = {str: 3, int: True, float: 0, type(None): "100,8"}[type(value)]
            with self.subTest(wrong_type=key):
                self.assert_refuses("prep", 2, spec=self.config_spec(self.config | {key: wrong_type}))
        changes = {"schema": "c1-config/2", "refine_config": "S", "edge_set": "E2", "max_bin": 254,
                   "offset": 0.5, "npz_sha256": "bad", "bkg_sha256": "bad", "eavail_ratio_sha256": "c" * 64,
                   "edges_sha256": "a" * 64, "index_sha256": "b" * 64, "extra": None}
        for key, value in changes.items():
            with self.subTest(key=key):
                self.assert_refuses("prep", 2, spec=self.config_spec(self.config | {key: value}))
        for raw in ("[", "[]", json.dumps(self.config)[:-1] + ', "iters": 7}'):
            with self.subTest(raw=raw):
                self.assert_refuses("prep", 2, spec=self.config_spec(raw))
        self.assertEqual(self.calls, [])

    def test_prep_refuses_existing_directory_and_o3_mismatch(self):
        self.edges.mkdir()
        self.assert_refuses("prep", 2)
        self.assertFalse(self.receipt.exists())
        self.edges.rmdir()
        with patch.object(self.pilot, "o3_check", return_value={"lightgbm": "other"}):
            self.assertIn("LightGBM", self.assert_refuses("prep", 5))
        self.assertFalse(self.edges.exists())
        self.assertEqual(self.calls, [])

    def test_prep_receipt_and_zero_counts_with_the_same_runner_args(self):
        self.assert_succeeds()
        self.check_restored()
        receipt = json.loads(self.receipt.read_bytes())
        self.assertEqual(receipt, {
            "config_sha256": self.spec.rsplit(":", 1)[1], "index_sha256": self.sha(self.index),
            "member": members.member_digest(members.components(self.mats, self.masks)),
            "code_sha256": {name: self.sha(HERE / name) for name in (
                "fs4_c1_data.py", "fb_pilot_s.py", "fb_pilot_probe.py", "fb_pilot_edges.py",
            )},
        })
        self.assert_succeeds("dstrad")
        record = json.loads(self.out.read_bytes())
        self.assertEqual(record, {"schema": "c1-dstrad/1", "counts": {
            r: [{"sim": 0, "obs": 0}] * 5 for r in members.ROLES
        }, **{k: v for k, v in receipt.items() if k != "member"}})
        self.assertEqual([argv for argv, _ in self.calls], [self.argv, self.argv])
        self.assertNotEqual(self.calls[0][1], self.calls[1][1])
        self.assertEqual(self.loaded, [(self.index, "E1", r) for r in members.ROLES])

    def test_prep_checks_written_index_for_every_e1_role(self):
        rebindings = self.pilot.prep_rebindings

        def omit_role(state):
            names, original = rebindings(state)

            def incomplete(mats, out, sets):
                out.mkdir()
                self.index.write_text('{"sets":{"E1":{"roles":{"clf1":{},"reg":{},"ref":{}}}}}', encoding="utf-8")
                return {"sets": {"E1": {"roles": dict.fromkeys(members.ROLES)}}}

            return names | {"build_edges": incomplete}, original

        with patch.object(self.pilot, "prep_rebindings", side_effect=omit_role):
            self.assert_refuses("prep", 5)
        self.assertFalse(self.receipt.exists())

    def test_runner_early_returns_and_raised_exit_name_the_code(self):
        with patch.object(self.runner, "main", return_value=0):
            self.assertIn("code 0", self.assert_refuses("prep", 5))
        with patch.object(self.runner, "main", side_effect=SystemExit(19)):
            self.assertIn("code 19", self.assert_refuses("prep", 5))
        self.assertFalse(self.receipt.exists())

    def test_rebindings_restored_when_capture_or_build_raises(self):
        with patch.object(self.probe, "role_matrices", side_effect=RuntimeError("capture failed")):
            self.assertIn("capture failed", self.assert_refuses("prep", 5))
            self.check_restored()
        rebindings = self.pilot.prep_rebindings

        def broken_build(state):
            names, original = rebindings(state)

            def fail(*args):
                self.assertIs(self.edge_module.place, names["place"])
                self.assertIs(self.edge_module.build_edges, fail)
                raise RuntimeError("build failed")

            return names | {"build_edges": fail}, original

        with patch.object(self.pilot, "prep_rebindings", side_effect=broken_build):
            self.assertIn("build failed", self.assert_refuses("prep", 5))
            self.check_restored()
        self.assertFalse(self.receipt.exists())
        self.assert_succeeds()
        with patch.object(self.probe, "role_matrices", side_effect=RuntimeError("capture failed")):
            self.assertIn("capture failed", self.assert_refuses("dstrad", 4))
            self.check_restored()
        self.assertFalse(self.out.exists())

    def test_dstrad_labels_hits_in_fit_and_scored_rows(self):
        self.mats["ref"][0][0, 0] = 1.0
        self.mats["clf1"][0][0, 1] = 1.0
        self.mats["clf1"][1][0, 1] = 1.0
        self.assert_succeeds()
        self.assert_succeeds("dstrad")
        counts = json.loads(self.out.read_bytes())["counts"]
        self.assertEqual(counts["ref"][0], {"sim": 0, "obs": 1})
        self.assertEqual(counts["clf1"][1], {"sim": 2, "obs": 0})
        self.assertEqual(counts["ref"][1], {"sim": 0, "obs": 0})

    def test_dstrad_rejects_config_index_and_member_mismatches(self):
        self.assert_succeeds()
        original = self.receipt.read_bytes()
        for key, message in (("config_sha256", "config"), ("index_sha256", "INDEX.json"), ("member", "member")):
            with self.subTest(key=key):
                self.receipt.write_bytes(original)
                self.update_receipt(**{key: "0" * 64})
                self.assertIn(message, self.assert_refuses("dstrad", 4))
                self.assertFalse(self.out.exists())
        self.assertEqual(len(self.calls), 2)  # Only prep and the member check require capture.

    def test_f3_intended_lists_require_max_bin_bounds_and_positive_infinity(self):
        self.assert_succeeds()
        valid = self.index.read_bytes()
        for bounds in ([], [*range(1, 254), float("inf")], [*range(1, 256), float("inf")],
                       list(range(1, 256)), [*range(1, 255), float("-inf")]):
            with self.subTest(length=len(bounds), last=bounds[-1:]):
                index = json.loads(valid)
                index["sets"]["E1"]["roles"]["ref"]["features"][4]["intended"] = bounds
                self.index.write_text(json.dumps(index), encoding="utf-8")
                self.update_receipt(index_sha256=self.sha(self.index))
                self.assertIn("ref feature 4", self.assert_refuses("dstrad", 4))
                self.assertFalse(self.out.exists())

    def test_f4_receipt_key_set_must_match_prep(self):
        self.assert_succeeds()
        receipt = json.loads(self.receipt.read_bytes())
        variants = [receipt | {"extra": 0}, {}, []]
        variants.extend({k: v for k, v in receipt.items() if k != omit} for omit in receipt)
        for variant in variants:
            with self.subTest(variant=variant):
                self.receipt.write_text(json.dumps(variant), encoding="utf-8")
                self.assertIn("keys", self.assert_refuses("dstrad", 4))
                self.assertFalse(self.out.exists())
        self.assertEqual(len(self.calls), 1)


if __name__ == "__main__":
    unittest.main()
