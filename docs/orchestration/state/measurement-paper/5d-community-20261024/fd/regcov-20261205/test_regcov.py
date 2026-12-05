#!/usr/bin/env python3
"""Tests for regcov.py. No test forms a region value or runs C-REP on the real products: the region matrix is
checked by cell counts and masks, and C-REP's comparison is exercised with stubbed blocks.

Run: REGCOV_REPO=<worktree> python3 -I test_regcov.py
"""
from __future__ import annotations

import importlib.util
import json
import os
import shutil
import subprocess
import tempfile
import types
import unittest
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
REPO = Path(os.environ.get("REGCOV_REPO", HERE.parents[6])).resolve()
spec = importlib.util.spec_from_file_location("regcov", HERE / "regcov.py")
G = importlib.util.module_from_spec(spec)
spec.loader.exec_module(G)
FETCHED = HERE / "fetch" / "run-1" / "out-rcf.ugPCte" / "files"


class TestInputs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.inp = G.Inputs(REPO, FETCHED)

    def test_pins_and_fetched(self):
        self.assertEqual(set(self.inp.p), set(G.PINS))
        self.assertEqual(len(self.inp.fpins), 32)
        self.assertTrue(self.inp.got("data_b-_j-.npz").is_file())

    def test_need_refuses_mismatch(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "x"
            p.write_bytes(b"x")
            with self.assertRaisesRegex(G.Stop, "C-IN"):
                G.need(p, "0" * 64, "x")
            with self.assertRaisesRegex(G.Stop, "C-IN"):
                G.need(Path(t) / "missing", "0" * 64, "x")

    def test_unlisted_names_refused(self):
        with self.assertRaisesRegex(G.Stop, "not in FILES.tsv"):
            self.inp.s1("nope.npz")
        with self.assertRaisesRegex(G.Stop, "not in fetch-list"):
            self.inp.got("nope.npz")

    def test_universes(self):
        u = G.universe_names(self.inp)
        self.assertEqual(sum(len(v) for v in u.values()), 175)
        self.assertEqual(len(u["Flux"]), 100)
        self.assertEqual(len(u["2p2h"]), 3)
        self.assertNotIn("Rvp1pi", u)

    def test_universe_missing_refused(self):
        inp = types.SimpleNamespace(files=dict(self.inp.files), s1a=self.inp.s1a)
        del inp.files["S1_MaRES_1.npz"]
        with self.assertRaisesRegex(G.Stop, "universe products"):
            G.universe_names(inp)

    def test_region_matrix(self):
        s5p = self.inp.s5p
        U = G.region_matrix(s5p)
        n_other = 14 * 16
        self.assertEqual(int((U[0] > 0).sum()), n_other * 3 * 3 * 6)        # (a): 3 E bins x 3 q3 bins x all W
        self.assertEqual(int((U[1] > 0).sum()), n_other * 2 * 7 * 3)        # (b): 2 E bins x all q3 x 3 W bins
        self.assertEqual(int((U[2] > 0).sum()), n_other * 3 * 1 * 6)
        self.assertEqual(int((U[3] > 0).sum()), n_other * 3 * 2 * 6)
        shape = s5p.fine_shape()
        idx = np.unravel_index(np.arange(int(np.prod(shape))), shape)
        e, q, w = (np.asarray(s5p.FINE[a]) for a in ("eavail", "q3", "W"))
        on = U[1] > 0
        self.assertTrue(np.all(e[idx[2][on]] >= 1.5) and np.all(w[idx[4][on]] >= 1.8))
        on = U[0] > 0
        self.assertTrue(np.all(e[idx[2][on] + 1] <= 0.4) and np.all(q[idx[3][on]] >= 0.4)
                        and np.all(q[idx[3][on] + 1] <= 1.2))
        np.testing.assert_array_equal(U[U > 0], np.broadcast_to(s5p.fine_volume(), U.shape)[U > 0])

    def test_region_off_edge_refused(self):
        saved = G.REGIONS["b"]
        G.REGIONS["b"] = {"eavail": (1.6, 100.0), "W": (1.8, 100.0)}
        try:
            with self.assertRaisesRegex(G.Stop, "C-REGION"):
                G.region_matrix(self.inp.s5p)
        finally:
            G.REGIONS["b"] = saved

    def test_prediction_shapes(self):
        U = np.zeros((4, 65856))
        g, vg = G.prediction(self.inp, U, "nuwro_ch")
        self.assertEqual(g.shape, (4,))
        with self.assertRaisesRegex(G.Stop, "shapes"):
            G.prediction(self.inp, np.zeros((4, 10)), "tune")


class TestCrepLogic(unittest.TestCase):
    """stage_crep's comparison with stubbed inputs: 2 cells, recorded sigma = computed, then perturbed."""

    def make(self, td: Path, rel_shift=0.0, drop=None, f_shift=0.0):
        f = np.array([2.0, 4.0])
        blocks = {k: np.diag([0.01 * (i + 1), 0.04 * (i + 1)]) for i, k in enumerate(
            ["stat", "band:Flux", "band:MaRES", "band:GEANT_Pion", "lat:BeamAngleX", "normalization", "seed"])}
        g = {}
        for k, v in blocks.items():
            name = {"band:Flux": "flux", "band:MaRES": "interaction", "band:GEANT_Pion": "detector",
                    "lat:BeamAngleX": "lateral"}.get(k, k)
            g[name] = v
        rel = {k: (np.sqrt(np.diag(v)) / f * (1 + rel_shift)).tolist() for k, v in g.items()}
        rel["C_e"] = (np.sqrt(np.diag(sum(g.values()))) / f).tolist()
        if drop:
            del rel[drop]
        (td / "dp.json").write_text(json.dumps({"f": f.tolist()}))
        (td / "s1.json").write_text(json.dumps({"relative_sigma": rel}))
        s1a = types.SimpleNamespace(
            functional_matrix=lambda fm: np.eye(2), fine_map=lambda p: None,
            xs=lambda p: f * (1 + f_shift),
            group_of=lambda k: {"band:Flux": "flux", "band:MaRES": "interaction", "band:GEANT_Pion": "detector",
                                "lat:BeamAngleX": "lateral"}.get(k, k))
        inp = types.SimpleNamespace(s1a=s1a, p={"H2": None, "DP": td / "dp.json", "S1J": td / "s1.json"},
                                    got=lambda n: None)
        saved = G.blocks_on
        G.blocks_on = lambda U, inp, s, c: blocks
        try:
            return G.stage_crep(inp)
        finally:
            G.blocks_on = saved

    def test_pass(self):
        with tempfile.TemporaryDirectory() as t:
            self.assertTrue(self.make(Path(t))["pass"])

    def test_shift_fails(self):
        with tempfile.TemporaryDirectory() as t:
            self.assertFalse(self.make(Path(t), rel_shift=1e-7)["pass"])

    def test_missing_group_fails(self):
        with tempfile.TemporaryDirectory() as t:
            self.assertFalse(self.make(Path(t), drop="lateral")["pass"])

    def test_central_mismatch_fails(self):
        with tempfile.TemporaryDirectory() as t:
            self.assertFalse(self.make(Path(t), f_shift=1e-10)["pass"])


class TestRegionsGate(unittest.TestCase):
    def test_refuses_uncommitted_or_failed_crep(self):
        inp = types.SimpleNamespace(repo=REPO)
        with tempfile.TemporaryDirectory(dir=HERE) as t:
            p = Path(t) / "crep.json"
            p.write_text(json.dumps({"crep": {"pass": True}}))
            with self.assertRaisesRegex(G.Stop, "C-REP"):
                G.stage_regions(inp, p)          # untracked
            p.write_text(json.dumps({"crep": {"pass": False}}))
            with self.assertRaisesRegex(G.Stop, "C-REP"):
                G.stage_regions(inp, p)

    def test_main_requires_crep_arg_and_fresh_out(self):
        with tempfile.TemporaryDirectory() as t:
            out = Path(t) / "o"
            rc = G.main(["--repo", str(REPO), "--fetched", str(FETCHED), "--stage", "regions", "--out", str(out)])
            self.assertEqual(rc, 3)
            self.assertIn("--crep is required", json.loads((out / "regions.json").read_text())["stop"])
            self.assertEqual(G.main(["--repo", str(REPO), "--fetched", str(FETCHED), "--stage", "crep",
                                     "--out", str(out)]), 2)


if __name__ == "__main__":
    unittest.main(verbosity=2)
