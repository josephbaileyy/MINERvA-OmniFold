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
                G.stage_regions(inp, p, "0" * 64)          # untracked

    def test_main_requires_crep_arg_and_fresh_out(self):
        with tempfile.TemporaryDirectory() as t:
            out = Path(t) / "o"
            rc = G.main(["--repo", str(REPO), "--fetched", str(FETCHED), "--stage", "regions", "--out", str(out)])
            self.assertEqual(rc, 3)
            self.assertIn("--crep and --crep-sha are required", json.loads((out / "regions.json").read_text())["stop"])
            self.assertEqual(G.main(["--repo", str(REPO), "--fetched", str(FETCHED), "--stage", "crep",
                                     "--out", str(out)]), 2)


class TestV11(unittest.TestCase):
    """v1.1 (after read r1): the C-REP binding, the scale-relative C-PSD, prediction checks, literal region counts."""

    @classmethod
    def setUpClass(cls):
        cls.inp = G.Inputs(REPO, FETCHED)
        cls.v1crep = HERE / "crep" / "crep.json"   # v1's committed, passing record, made by v1's code

    def test_stale_crep_refused(self):
        sha = G.sha256(self.v1crep)
        with self.assertRaisesRegex(G.Stop, "different code"):
            G.check_crep(self.inp, self.v1crep, sha)
        with self.assertRaisesRegex(G.Stop, "C-IN C-REP record"):
            G.check_crep(self.inp, self.v1crep, "0" * 64)

    def test_crep_fields_checked(self):
        rec = json.loads(self.v1crep.read_text())
        good = {**rec, "code_sha256": G.sha256(HERE / "regcov.py")}
        cases = {"stage": {**good, "stage": "regions"}, "pass": {**good, "crep": {**good["crep"], "pass": False}},
                 "inputs": {**good, "inputs_sha256": {**good["inputs_sha256"], "DP": "0" * 64}}}
        saved = G.committed_unmodified
        G.committed_unmodified = lambda repo, p: True    # these records are temporary; the gate itself is tested above
        try:
            with tempfile.TemporaryDirectory() as t:
                for k, r in cases.items():
                    with self.subTest(k):
                        p = Path(t) / f"{k}.json"
                        p.write_text(json.dumps(r))
                        with self.assertRaisesRegex(G.Stop, "C-REP"):
                            G.check_crep(self.inp, p, G.sha256(p))
                p = Path(t) / "good.json"
                p.write_text(json.dumps(good))
                self.assertEqual(G.check_crep(self.inp, p, G.sha256(p))["stage"], "crep")
        finally:
            G.committed_unmodified = saved

    def test_psd(self):
        v = np.array([1.0, 2.0, 3.0, 1.0 + 2.0])          # rank 1, like (a) = (a1) + (a2) structure
        V = np.outer(v, v) * 1e-80
        V[3, 3] -= 1e-95                                 # roundoff-scale negative eigenvalue: tolerated
        r = G.psd_check(V)
        self.assertEqual(r["rank_rel_1e-12"], 1)
        with self.assertRaisesRegex(G.Stop, "eigenvalue"):
            G.psd_check(np.diag([1.0, 1.0, 1.0, -1e-6]))
        A = np.eye(4)
        A[0, 1] = 1e-3
        with self.assertRaisesRegex(G.Stop, "not symmetric"):
            G.psd_check(A)

    def test_prediction_checks(self):
        src = self.inp.p["NUWRO"]
        z = dict(np.load(src, allow_pickle=False))
        U = np.zeros((4, 65856))
        with tempfile.TemporaryDirectory() as t:
            def run(mod):
                d = {k: np.array(v) for k, v in z.items()}
                mod(d)
                p = Path(t) / "pred.npz"
                np.savez(p, **d)
                inp = types.SimpleNamespace(p={"NUWRO": p}, s5p=self.inp.s5p, got=self.inp.got)
                return G.prediction(inp, U, "nuwro_ch")
            run(lambda d: None)
            for name, mod in {"edges": lambda d: d.__setitem__("edges_W", d["edges_W"] + 0.1),
                              "shape": lambda d: d.__setitem__("shape", d["shape"][::-1].copy()),
                              "nan": lambda d: d["xsec_flat"].__setitem__(5, np.nan),
                              "neg": lambda d: d["sumw2_flat"].__setitem__(5, -1.0)}.items():
                with self.subTest(name):
                    with self.assertRaisesRegex(G.Stop, "prediction"):
                        run(mod)

    def test_region_literals(self):
        self.assertEqual(G.REGION_CELLS, {"a": 224 * 3 * 3 * 6, "b": 224 * 2 * 7 * 3, "a1": 224 * 3 * 1 * 6,
                                          "a2": 224 * 3 * 2 * 6})
        saved = G.REGIONS["b"]
        G.REGIONS["b"] = {"eavail": (1.5, 100.0), "W": (2.2, 100.0)}   # on the grid, but not the bound region
        try:
            with self.assertRaisesRegex(G.Stop, "C-REGION"):
                G.region_matrix(self.inp.s5p)
        finally:
            G.REGIONS["b"] = saved


if __name__ == "__main__":
    unittest.main(verbosity=2)
