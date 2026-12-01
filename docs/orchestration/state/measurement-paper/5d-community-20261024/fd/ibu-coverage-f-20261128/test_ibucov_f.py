"""Tests for IBUCOV-F's core, readout, unit runner and jobs, on synthetic data built with the real COV2D modules at
their pins. Nothing here reads IBUB's, COV2D's or G2R's data, or connects anywhere.
run: OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 python3 -I -B test_ibucov_f.py
"""
import copy
import hashlib
import io
import json
import os
import re
import sys
import tempfile
import types
import unittest
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))


def find_repo() -> Path:
    env = os.environ.get("IBUCOVF_REPO")
    if env:
        return Path(env)
    for p in HERE.parents:
        if (p / "nd-unfolding").is_dir() and (p / "2d-unfolding").is_dir():
            return p
    raise RuntimeError("repository not found; set IBUCOVF_REPO")


REPO = find_repo()
import ibucov_f_core as core      # noqa: E402
import ibucov_f_jobs as jobs      # noqa: E402
import ibucov_f_readout as ro     # noqa: E402
import ibucov_f_unit as un        # noqa: E402

M = ro.load(REPO)
c = M["c"]
T = "G18"
S = 1e-39
N_MC = 20000
N_MC_ORCH = 4000
SUITE_ORDER = ("Core", "NeverReached", "Unit", "Jobs", "Readout", "OFSide", "Orchestration")
rng0 = np.random.default_rng(3)


def spd(n, scale, rng, kappa_exp=-6):
    Q, _ = np.linalg.qr(rng.normal(size=(n, n)))
    lam = scale ** 2 * np.logspace(0, kappa_exp, n)
    C = (Q * lam) @ Q.T
    return (C + C.T) / 2


# ------------------------------------------------------------------------------------------------- core
class Core(unittest.TestCase):
    def test_wcov_is_calccovmx(self):
        rng = np.random.default_rng(1)
        X, w = rng.normal(size=(100, 7)), rng.random(100)
        self.assertTrue(np.allclose(core.wcov(X, w), np.cov(X.T, aweights=w, bias=True), rtol=1e-12, atol=0))

    def test_x01_is_x01s_last_line(self):
        rng = np.random.default_rng(2)
        H, scale = rng.random((2, 224)), rng.random((2, 14))
        rep = np.zeros(224, bool)
        rep[::2] = True
        want = np.stack([np.array([H[u].reshape(14, 16)[i, j] * scale[u][i] for i in range(14) for j in range(16)])[rep]
                         for u in (0, 1)])
        self.assertTrue(np.array_equal(core.x01(H, scale, rep), want))
        with self.assertRaises(core.Refusal):
            core.x01(H, scale[:, :13], rep)

    def test_flux_check(self):
        self.assertFalse(core.flux_check(np.ones(100))["pass"])

    def _bands(self, rng, n=205):
        bands = {b: rng.normal(size=(c.BANDS[b], n)) * S for b in c.ORDER}
        bands.update({b: rng.normal(size=(2, n)) * S for b in c.LATERAL_BANDS})
        return bands

    def _B(self, rng, w=None):
        bands = self._bands(rng)
        w = rng.random(100) if w is None else w
        x_T = (1 + rng.random(205)) * S
        minos_x = rng.normal(size=(2, 205)) * S
        C_univ = sum(np.cov(bands[b].T, aweights=(w if b == c.FLUX else np.ones(len(bands[b]))), bias=True)
                     for b in c.ORDER)
        C_lat = sum(np.cov((minos_x if b == "Muon_Energy_MINOS" else bands[b]).T, bias=True) for b in c.LATERAL_BANDS)
        B = {"x_T": x_T, "w_flux": w, "minos_x": minos_x, "C_univ": C_univ, "C_lat": C_lat,
             "C_norm": np.outer(0.014 * x_T, 0.014 * x_T), **{f"band__{b}": v for b, v in bands.items()}}
        return B

    def test_recon_of_passes_on_the_construction_and_fails_on_perturbation(self):
        rng = np.random.default_rng(4)
        B = self._B(rng)
        r = core.recon_of(B, c.ORDER, c.LATERAL_BANDS, c.FLUX, "Muon_Energy_MINOS")
        self.assertTrue(r["pass"], r)
        for key in ("C_univ", "C_lat", "C_norm"):
            P = copy.deepcopy(B)
            P[key] = P[key] * (1 + 1e-9)
            self.assertFalse(core.recon_of(P, c.ORDER, c.LATERAL_BANDS, c.FLUX, "Muon_Energy_MINOS")["pass"], key)
        P = copy.deepcopy(B)
        P["band__MaRES"] = P["band__MaRES"] * (1 + 1e-6)
        self.assertFalse(core.recon_of(P, c.ORDER, c.LATERAL_BANDS, c.FLUX, "Muon_Energy_MINOS")["pass"])
        P = copy.deepcopy(B)
        P["w_flux"] = np.ones(100)
        self.assertFalse(core.recon_of(P, c.ORDER, c.LATERAL_BANDS, c.FLUX, "Muon_Energy_MINOS")["pass"])

    def test_assemble_blocks(self):
        rng = np.random.default_rng(5)
        bands = self._bands(rng)
        x_T = (1 + rng.random(205)) * S
        minos_x = rng.normal(size=(2, 205)) * S
        w = rng.random(100)
        X_rep = rng.normal(size=(300, 205)) * S
        Y = np.stack([X_rep[:20]] + [rng.normal(size=(20, 205)) * S for _ in range(4)])
        Cm = spd(205, 0.01, rng)
        b = core.assemble(x_T, bands, minos_x, w, X_rep, Y, Cm, c.ORDER, c.LATERAL_BANDS, c.FLUX, "Muon_Energy_MINOS")
        self.assertTrue(np.allclose(b["C_stat"], np.cov(X_rep, rowvar=False), rtol=1e-12, atol=0))
        self.assertTrue(np.allclose(b["C08"], np.cov(Y.mean(axis=1), rowvar=False), rtol=1e-12, atol=0))
        self.assertTrue(np.allclose(b["C_model_abs"], np.outer(x_T, x_T) * Cm, rtol=1e-12, atol=0))
        tot = b["C_univ"] + b["C_lat"] + b["C_norm"] + b["C_stat"] + b["C08"] + b["C_model_abs"]
        self.assertTrue(np.array_equal(b["C_T"], tot))
        Y2 = Y.copy()
        Y2[0, 0, 0] *= 2
        with self.assertRaises(core.Refusal):
            core.assemble(x_T, bands, minos_x, w, X_rep, Y2, Cm, c.ORDER, c.LATERAL_BANDS, c.FLUX, "Muon_Energy_MINOS")
        with self.assertRaises(core.Refusal):
            core.assemble(x_T, bands, minos_x, w, X_rep[:299], Y, Cm, c.ORDER, c.LATERAL_BANDS, c.FLUX,
                          "Muon_Energy_MINOS")

    def test_reduced(self):
        rng = np.random.default_rng(6)
        blocks = {"C_T": spd(5, 1, rng), "C_model_abs": spd(5, 0.1, rng), "C_stat": np.eye(5), "C_T_minus": np.eye(5)}
        orig = copy.deepcopy(blocks)
        r = core.reduced(blocks)
        self.assertTrue(np.array_equal(r["C_T"], orig["C_T"] - orig["C_model_abs"]))
        self.assertTrue(np.array_equal(r["C_model_abs"], np.zeros((5, 5))))
        self.assertNotIn("C_T_minus", r)
        for k in orig:
            self.assertTrue(np.array_equal(blocks[k], orig[k]), k)

    def test_labels(self):
        self.assertEqual(core.label("IBU10", "R", {"verdict": "COVERS"}), "IBU10 COVERS (grade R)")
        self.assertEqual(core.label("IBU10", "F", {"verdict": "COVERS", "weakened_pass": [29]}),
                         "IBU10 COVERS (grade F; weakened cells [29]) (C_model carried from OmniFold)")
        self.assertEqual(core.label("OF", "R", {"verdict": "UNDER-COVERS", "joint_flag": True, "flagged_cells": [1, 2]}),
                         "OF UNDER-COVERS (grade R; joint True, cells 2)")
        self.assertEqual(core.label("IBU5", "F", {"verdict": "INVALID", "joint_flag": True}),
                         "INVALID (C_model carried from OmniFold)")
        self.assertEqual(core.label("IBU5", "R", {"verdict": "INVALID"}), "INVALID")

    def test_declared_flux_constants(self):
        self.assertEqual(core.SIGMA_W, (211.01200325082078, 19.060534772246488))

    def test_comparison(self):
        U = {"verdict": "UNDER-COVERS", "joint_flag": True, "flagged_cells": []}
        Uc = {"verdict": "UNDER-COVERS", "joint_flag": False, "flagged_cells": [3]}
        C = {"verdict": "COVERS", "joint_flag": False, "flagged_cells": []}
        I = {"verdict": "INVALID", "joint_flag": True, "flagged_cells": []}

        def run(a, b, inv=(False, False)):
            return core.comparison({"AR23": {"OF": U, "IBU10": a, "invalid": inv[0]},
                                    "G18": {"OF": U, "IBU10": b, "invalid": inv[1]}})["reading"]
        self.assertEqual(run(U, U), "THE JOINT UNDER-COVERAGE IS ALSO SEEN WITH IBU")
        self.assertEqual(run(C, C), "SEEN WITH OMNIFOLD, NOT WITH IBU")
        self.assertEqual(run(Uc, C), "MIXED")       # cells-only under-coverage is not COVERS
        self.assertEqual(run(U, C), "MIXED")
        self.assertEqual(run(I, U), "NO READING")   # INVALID with joint_flag set never decides
        self.assertEqual(run(U, U, (True, False)), "NO READING")
        self.assertEqual(core.comparison({"AR23": {"OF": U, "IBU10": U, "invalid": False}})["reading"], "NO READING")

    def test_psd(self):
        self.assertTrue(core.psd(np.eye(3))["pass"])
        self.assertFalse(core.psd(np.diag([1.0, 1.0, -1e-6]))["pass"])


class NeverReached(unittest.TestCase):
    """flux_weights() and x01() of re2c_rollup are never called (declaration sections 2, 8 row 11)."""

    def test_sources_never_name_them(self):
        for f in ("ibucov_f_core.py", "ibucov_f_readout.py", "ibucov_f_unit.py", "ibucov_f_jobs.py"):
            src = (HERE / f).read_text()
            code = "\n".join(ln for ln in src.splitlines() if not ln.lstrip().startswith(("#", '"""')))
            self.assertNotIn("import re2c_rollup", code, f)
            self.assertNotIn("flux_weights(", code, f)
            self.assertIsNone(re.search(r"\b(ro|rollup|re2c_rollup)\.x01\(", code), f)

    def test_a_trapped_rollup_is_not_reached(self):
        trap = types.ModuleType("re2c_rollup")

        def boom(*a, **k):
            raise AssertionError("re2c_rollup reached")
        trap.flux_weights = trap.x01 = trap.universe_block = boom
        saved = sys.modules.get("re2c_rollup")
        sys.modules["re2c_rollup"] = trap
        try:
            rng = np.random.default_rng(7)
            core.x01(rng.random((2, 224)), rng.random((2, 14)), np.ones(224, bool))
            bands = {b: rng.normal(size=(c.BANDS[b], 205)) for b in c.ORDER}
            bands.update({b: rng.normal(size=(2, 205)) for b in c.LATERAL_BANDS})
            core.universe_blocks(np.ones(205), bands, rng.random(100), rng.normal(size=(2, 205)), c.ORDER,
                                 c.LATERAL_BANDS, c.FLUX, "Muon_Energy_MINOS")
        finally:
            if saved is None:
                del sys.modules["re2c_rollup"]
            else:
                sys.modules["re2c_rollup"] = saved


# ------------------------------------------------------------------------------------------------- readout
KIND = {"central": "central", "uni": "universe", "lat": "lateral", "rep": "replica"}


def write_unit(tmp: Path, n: str, xs, meta, ks, job="1", deploy="D", verdict="PASS"):
    buf = io.BytesIO()
    np.savez_compressed(buf, ks=np.array(ks), xsec=xs, meta=json.dumps(meta))
    root = f"ROOT {n}".encode()
    (tmp / f"{n}.npz").write_bytes(buf.getvalue())
    (tmp / f"{n}.root").write_bytes(root)
    (tmp / f"{n}.done").write_text(json.dumps({"unit": n, "verdict": verdict, "job": job, "deploy_head": deploy,
                                                "sha256": hashlib.sha256(buf.getvalue()).hexdigest(),
                                                "root_sha256": hashlib.sha256(root).hexdigest()}))


def write_sums(tmp: Path):
    names = sorted(p.name for p in tmp.iterdir() if p.name != "SHA256SUMS")
    (tmp / "SHA256SUMS").write_text("".join(f"{hashlib.sha256((tmp / n).read_bytes()).hexdigest()}  {n}\n"
                                            for n in names))


STAGED_MAP = "5" * 64          # the re-pathed map's digest, as a universe unit's map_check records it


def unit_meta(n, tune, flux):
    kind = KIND[n.split("_", 1)[0]]
    ctl = {k: {"pass": True} for k in ro.UNIT_CONTROLS[kind]}
    ctl["C-DATA"] = {"pass": True, "dataFileSha256": ro.DATA_SHA[tune]}
    meta = {"unit": n, "controls": ctl, "hflux_pt": flux, "miss_map": None, "refinement_random_state": 45,
            "job": "1", "deploy_head": "D", "seconds": 1.0}
    if kind == "universe":
        b, i = n[len(f"uni_{tune}_"):].rsplit("_", 1)
        meta["miss_map"] = {"sha256": STAGED_MAP, "universe": f"{b}:{i}"}
        ctl["C-MAP"] = {"pass": True, "map_check": {"pass": True, "bound_sha256": ro.MAP_SHA, "staged_sha256": STAGED_MAP}}
    m = re.fullmatch(rf"rep_{tune}_s(\d+)_\d+", n)
    if m:
        meta["refinement_random_state"] = int(m[1]) + 3
    return meta


KS_SCAN = [1, 2, 3, 4, 5, 10, 15, 20]


def synth_units(tmp: Path, rng, bound: dict, *, tamper=None, tune: str = T, sums: bool = True) -> dict:
    """566 unit products of a tune at every K of the scan: the declared controls (all pass), the pinned realization
    and map, a .root and its marker digest, and SHA256SUMS over the directory."""
    T = tune
    names = ro.unit_names(T, c)
    rep = np.zeros(224, bool)
    rep[[i for i in range(205) if i != 7] + [c.OUTLIER_CELL]] = True
    x_full = np.zeros(224)
    x_full[rep] = (1 + rng.random(205)) * S
    flux = list(rng.random(14))
    for n in ro.all_names(names):
        xs = np.array([x_full * (1 + 0.003 * rng.normal(size=224)) for _ in KS_SCAN])
        meta = unit_meta(n, T, flux)
        kw = {}
        if tamper:
            kw = tamper(n, meta, xs) or {}
        write_unit(tmp, n, xs, meta, KS_SCAN, **kw)
    if sums:
        write_sums(tmp)
    return {"rep": rep, "x_full": x_full}


def synth_tune(rng, rep, T=T):
    seeds = list(c.TOY_SEEDS[T])
    natures = [{"role": "toy", "seed": s, "lateral_signs": [int(v) for v in rng.choice([-1, 1], 5)],
                "norm_z": float(rng.normal())} for s in seeds]
    x_true = (1 + rng.random((300, 205))) * S
    I = {"x_true": x_true, "E_ibu10": rng.normal(size=(300, 205)) * 0.003 * S,
         "E_ibu5": rng.normal(size=(300, 205)) * 0.003 * S}
    w = rng.random(100)
    d = {"blocks": {"rep": rep, "w_flux": w}, "pseudo_a": {"natures": natures}, "ibub": I}
    of = {"flat": [int(i) for i in np.flatnonzero(rep)], "weak": np.ones(205)}
    return d, of


BOUND = {"jobs": ["1"], "deploy_head": "D"}


class Readout(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.td = tempfile.TemporaryDirectory()
        cls.units = Path(cls.td.name)
        rng = np.random.default_rng(11)
        info = synth_units(cls.units, rng, BOUND)
        cls.rep = info["rep"]
        cls.d, cls.of = synth_tune(rng, cls.rep)
        cls.scale = rng.random((2, 14))
        cls.Cm = spd(205, 0.01, rng)
        cls.res = ro.ibu_tune(T, cls.units, BOUND, cls.scale, cls.Cm, cls.d, cls.of, M, n_mc=N_MC)

    @classmethod
    def tearDownClass(cls):
        cls.td.cleanup()

    def test_unit_names(self):
        names = ro.unit_names(T, c)
        allp = ro.all_names(names)
        self.assertEqual(len(allp), 566)
        self.assertEqual(len(set(allp)), 566)
        self.assertEqual(sum(len(v) for v in names["universe"].values()), 175)
        self.assertEqual(len(names["replica"]), 300)
        self.assertEqual(sum(len(v) for v in names["c08"].values()), 80)
        self.assertEqual(set(allp), set(jobs.tune_units(T, c.BANDS, c.LATERAL_BANDS)))

    def test_good_tune(self):
        r = self.res
        for name in ("C-COMPLETE", "C-MAP", "C-SEED45", "C-X01"):
            self.assertTrue(r["controls"][name]["pass"], name)
        for K in ("10", "5"):
            k = r["K"][K]
            self.assertTrue(k["psd"]["pass"])
            self.assertIn("grade_R", k)
            self.assertIn("grade_F", k)
            self.assertTrue(k["labels"]["F"].endswith("(C_model carried from OmniFold)") or k["labels"]["F"] == "INVALID")
            self.assertTrue(k["labels"]["R"].startswith(f"IBU{K} ") or k["labels"]["R"] == "INVALID")
            self.assertEqual(k["null_red"]["null"]["n_mc"], N_MC)
        json.dumps(r, allow_nan=False)

    def test_the_k5_and_k10_blocks_differ(self):
        self.assertNotEqual(self.res["K"]["10"]["blocks_sha256"]["C_T"], self.res["K"]["5"]["blocks_sha256"]["C_T"])

    def _tampered(self, tamper, bound=BOUND):
        with tempfile.TemporaryDirectory() as td:
            synth_units(Path(td), np.random.default_rng(11), BOUND, tamper=tamper)
            with self.assertRaises(ro.Stop) as cm:
                ro.ibu_tune(T, Path(td), bound, self.scale, self.Cm, self.d, self.of, M, n_mc=N_MC)
            return str(cm.exception)

    def test_wrong_map_fails_C_MAP(self):
        def t(n, meta, xs):
            if n == f"uni_{T}_MaRES_0":
                meta["miss_map"]["sha256"] = "x" * 64
        self.assertIn("C-MAP", self._tampered(t))

    def test_a_failed_map_check_fails_C_MAP(self):
        def t(n, meta, xs):
            if n == f"uni_{T}_MaRES_1":
                meta["controls"]["C-MAP"]["map_check"]["pass"] = False
        self.assertIn("C-MAP", self._tampered(t))

    def test_a_bound_map_other_than_g2rs_fails_C_MAP(self):
        def t(n, meta, xs):
            if n == f"uni_{T}_MaRES_1":
                meta["controls"]["C-MAP"]["map_check"]["bound_sha256"] = "b" * 64
        self.assertIn("C-MAP", self._tampered(t))

    def test_a_driver_map_other_than_the_checked_one_fails_C_MAP(self):
        def t(n, meta, xs):
            if n == f"uni_{T}_NormDISCC_0":
                meta["controls"]["C-MAP"]["map_check"]["staged_sha256"] = "6" * 64
        self.assertIn("C-MAP", self._tampered(t))

    def test_two_re_pathed_maps_fail_C_MAP(self):
        def t(n, meta, xs):
            if n == f"uni_{T}_NormDISCC_0":
                meta["controls"]["C-MAP"]["map_check"]["staged_sha256"] = "6" * 64
                meta["miss_map"]["sha256"] = "6" * 64
        self.assertIn("re-pathed maps, not one", self._tampered(t))

    def test_a_wrong_universe_fails_C_MAP(self):
        def t(n, meta, xs):
            if n == f"uni_{T}_MaRES_1":
                meta["miss_map"]["universe"] = "MaRES:0"
        self.assertIn("C-MAP", self._tampered(t))

    def test_map_on_a_replica_fails_C_MAP(self):
        def t(n, meta, xs):
            if n == f"rep_{T}_s42_7":
                meta["miss_map"] = {"sha256": ro.MAP_SHA, "universe": "MaRES:0"}
        self.assertIn("C-MAP", self._tampered(t))

    def test_stuck_seed_fails_C_SEED45(self):
        def t(n, meta, xs):
            if n == f"rep_{T}_s45_3":
                meta["refinement_random_state"] = 45
        self.assertIn("C-SEED45", self._tampered(t))

    def test_minos_flux_mismatch_fails_C_X01(self):
        def t(n, meta, xs):
            if n == f"lat_{T}_Muon_Energy_MINOS_1":
                meta["hflux_pt"] = [v * (1 + 1e-12) for v in meta["hflux_pt"]]
        self.assertIn("C-X01", self._tampered(t))

    def test_nonfinite_cell_fails_C_CELLS(self):
        def t(n, meta, xs):
            if n == f"rep_{T}_s42_9":
                xs[5, np.flatnonzero(self.rep)[0]] = np.nan     # K = 10 is index 5 of the scan
        self.assertIn("C-CELLS", self._tampered(t))

    def test_failed_unit_control_fails_C_COMPLETE(self):
        def t(n, meta, xs):
            if n == f"central_{T}":
                meta["controls"]["C-FILL"]["pass"] = False
        self.assertIn("C-COMPLETE", self._tampered(t))

    def test_other_job_fails_C_COMPLETE(self):
        self.assertIn("C-COMPLETE", self._tampered(None, {**BOUND, "jobs": ["2"]}))

    def test_missing_or_altered_unit_fails_C_COMPLETE(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td)
            synth_units(p, np.random.default_rng(11), BOUND)
            (p / f"rep_{T}_s42_300.npz").unlink()
            with self.assertRaises(ro.Stop) as cm:
                ro.ibu_tune(T, p, BOUND, self.scale, self.Cm, self.d, self.of, M, n_mc=N_MC)
            self.assertIn("C-COMPLETE", str(cm.exception))
        with tempfile.TemporaryDirectory() as td:
            p = Path(td)
            synth_units(p, np.random.default_rng(11), BOUND)
            b = bytearray((p / f"central_{T}.npz").read_bytes())
            b[-1] ^= 1
            (p / f"central_{T}.npz").write_bytes(bytes(b))
            with self.assertRaises(ro.Stop) as cm:
                ro.ibu_tune(T, p, BOUND, self.scale, self.Cm, self.d, self.of, M, n_mc=N_MC)
            self.assertIn("digest", str(cm.exception))

    def test_non_pass_marker_fails(self):
        self.assertIn("C-COMPLETE", self._tampered(lambda n, meta, xs: {"verdict": "FAIL"} if n == f"rep_{T}_s42_2" else None))

    def test_missing_declared_control_fails(self):
        def t(n, meta, xs):
            if n == f"uni_{T}_MaRES_1":
                meta["controls"].pop("C-ROO")
        self.assertIn("declared set", self._tampered(t))

    def test_empty_controls_fail(self):
        def t(n, meta, xs):
            if n == f"central_{T}":
                meta["controls"] = {}
        self.assertIn("declared set", self._tampered(t))

    def test_another_realization_fails(self):
        def t(n, meta, xs):
            if n == f"lat_{T}_BeamAngleX_0":
                meta["controls"]["C-DATA"]["dataFileSha256"] = "f" * 64
        self.assertIn("realization", self._tampered(t))

    def test_meta_job_differs_from_marker(self):
        def t(n, meta, xs):
            if n == f"rep_{T}_s42_4":
                meta["job"] = "9"
        self.assertIn("C-COMPLETE", self._tampered(t))

    def test_root_digest_checked(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td)
            synth_units(p, np.random.default_rng(11), BOUND)
            (p / f"central_{T}.root").write_bytes(b"other")
            with self.assertRaises(ro.Stop) as cm:
                ro.ibu_tune(T, p, BOUND, self.scale, self.Cm, self.d, self.of, M, n_mc=N_MC)
            self.assertIn(".root", str(cm.exception))

    def test_grades_use_their_own_matrices(self):
        for K in ("10", "5"):
            k = self.res["K"][K]
            self.assertAlmostEqual(k["grade_R"]["chi2_mean_over_ndf"], k["R3_R"]["split"]["mean_chi2_over_ndf"],
                                   delta=1e-9 * k["R3_R"]["split"]["mean_chi2_over_ndf"])
            self.assertAlmostEqual(k["grade_F"]["chi2_mean_over_ndf"], k["R3_F"]["split"]["mean_chi2_over_ndf"],
                                   delta=1e-9 * k["R3_F"]["split"]["mean_chi2_over_ndf"])
            self.assertNotEqual(k["null_red"]["null"]["p_cell"], k["null_full"]["null"]["p_cell"])
            self.assertNotEqual(k["null_red_sha256"], k["null_full_sha256"])

    def test_nulls_are_written_before_any_grade_and_deltas_are_ibus(self):
        events, seen = [], {}
        cs = M["cs"]
        orig_score, orig_errors = cs.score, cs.errors

        def spy_score(*a, **k):
            events.append("score")
            return orig_score(*a, **k)

        def spy_errors(xhat, x_true, natures, D, C):
            events.append("errors")
            seen.setdefault("D", []).append(np.asarray(D))
            return orig_errors(xhat, x_true, natures, D, C)
        cs.score, cs.errors = spy_score, spy_errors
        try:
            ro.ibu_tune(T, self.units, BOUND, self.scale, self.Cm, self.d, self.of, M, n_mc=N_MC,
                        null_sink=lambda T_, K, nulls, shas: events.append(f"null{K}"))
        finally:
            cs.score, cs.errors = orig_score, orig_errors
        self.assertEqual(events[:4], ["null10", "errors", "score", "score"])
        self.assertEqual(events[4:], ["null5", "errors", "score", "score"])
        names = ro.unit_names(T, c)
        for idx, K in enumerate(ro.KS):
            def vec(n):
                with np.load(self.units / f"{n}.npz") as z:
                    return np.asarray(z["xsec"])[list(z["ks"]).index(K)]
            bands = {b: np.stack([vec(n)[self.rep] for n in labs]) for b, labs in names["lateral"].items()}
            minos = core.x01(np.stack([vec(n) for n in names["lateral"]["Muon_Energy_MINOS"]]), self.scale, self.rep)
            self.assertTrue(np.array_equal(seen["D"][idx], cs.lateral_deltas(bands, minos)))
            self.assertGreater(np.abs(seen["D"][idx]).max(), 0)

    def test_verify_fetch(self):
        declared = set(ro.all_names(ro.unit_names(T, c)))
        self.assertTrue(ro.verify_fetch(self.units, declared)["pass"])
        with tempfile.TemporaryDirectory() as td:
            p = Path(td)
            synth_units(p, np.random.default_rng(11), BOUND, sums=False)
            write_unit(p, "rep_G18_s99_1", np.zeros((8, 224)), {"unit": "x"}, KS_SCAN)
            write_sums(p)
            with self.assertRaises(ro.Stop) as cm:
                ro.verify_fetch(p, declared)
            self.assertIn("C-COMPLETE", str(cm.exception))
            (p / "rep_G18_s99_1.done").unlink()
            (p / "rep_G18_s99_1.npz").unlink()
            (p / "rep_G18_s99_1.root").unlink()
            with self.assertRaises(ro.Stop):
                ro.verify_fetch(p, declared)          # SHA256SUMS still lists the removed files
            write_sums(p)
            ro.verify_fetch(p, declared)
            b = bytearray((p / f"central_{T}.npz").read_bytes())
            b[0] ^= 1
            (p / f"central_{T}.npz").write_bytes(bytes(b))
            with self.assertRaises(ro.Stop) as cm:
                ro.verify_fetch(p, declared)
            self.assertIn("digest", str(cm.exception))
            write_sums(p)
            os.rename(p / f"rep_{T}_s42_1.root", p / "real.root")
            os.symlink(p / "real.root", p / f"rep_{T}_s42_1.root")
            write_sums(p)
            with self.assertRaises((ro.Stop, OSError)):
                ro.verify_fetch(p, declared)

    def test_pilot_check(self):
        def pilot_dir(tamper=None):
            td = tempfile.TemporaryDirectory()
            p = Path(td.name)
            rng = np.random.default_rng(41)
            x = np.zeros(224)
            x[self.rep] = (1 + rng.random(205)) * S
            flux = list(rng.random(14))
            for n in ro.PILOT:
                xs = np.array([x * (1 + 0.001 * k) for k in range(len(KS_SCAN))])
                meta = unit_meta(n, "G18", flux)
                if tamper:
                    tamper(n, meta, xs)
                write_unit(p, n, xs, meta, KS_SCAN)
            write_sums(p)
            return td
        with pilot_dir() as d:
            r = ro.pilot_check(Path(d), BOUND, self.rep)
            self.assertTrue(r["pass"], r)

        for name, change in (("check", lambda m: m["controls"]["C-MAP"]["map_check"].update({"pass": False})),
                             ("bound", lambda m: m["controls"]["C-MAP"]["map_check"].update({"bound_sha256": "b" * 64})),
                             ("two maps", lambda m: (m["controls"]["C-MAP"]["map_check"].update({"staged_sha256": "6" * 64}),
                                                     m["miss_map"].update({"sha256": "6" * 64})))):
            def cm(n, meta, xs, change=change):
                if n == "uni_G18_NormDISCC_0":
                    change(meta)
            with self.subTest(name), pilot_dir(cm) as d:
                r = ro.pilot_check(Path(d), BOUND, self.rep)
                self.assertFalse(r["C-MAP"]["pass"])
                self.assertFalse(r["pass"])

        def off(n, meta, xs):
            if n == "uni_G18_NormDISCC_0":
                xs *= 1 + 1e-6
        with pilot_dir(off) as d:
            r = ro.pilot_check(Path(d), BOUND, self.rep)
            self.assertFalse(r["C-NULLU"]["pass"])
            self.assertFalse(r["pass"])

    def test_canonical_is_order_free_and_refuses_nan(self):
        self.assertEqual(ro.canonical({"b": 1, "a": [1.5]}), ro.canonical({"a": [1.5], "b": 1}))
        with self.assertRaises(ValueError):
            ro.canonical({"a": float("nan")})

    def test_c_model_pin(self):
        Cm = ro.c_model(REPO, M["bc"])
        self.assertEqual(M["bc"].matrix_sha256(Cm), ro.C_MODEL_SHA)

    def test_module_pins_hold(self):
        for rel, want in ro.MODULES.items():
            self.assertEqual(ro.sha((REPO / rel).read_bytes()), want, rel)

    def test_write_keeps_a_good_tune_beside_a_nonfinite_one(self):
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "o.json"
            rec = {"status": "OK", "tunes": {"AR23": {"status": "OK", "x": 1.0}, "G18": {"status": "OK", "x": float("nan")}}}
            self.assertEqual(ro.write(rec, out), 8)
            got = json.loads(out.read_text())
            self.assertEqual(got["status"], "STOP")
            self.assertEqual(got["tunes"]["AR23"], {"status": "OK", "x": 1.0})
            self.assertEqual(got["tunes"]["G18"]["status"], "INVALID")
            self.assertIn("C-FINITE", got["tunes"]["G18"]["why"])

    def test_write_refuses_nonfinite(self):
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "o.json"
            self.assertEqual(ro.write({"status": "OK", "x": float("inf")}, out), 8)
            self.assertIn("C-FINITE", json.loads(out.read_text())["why"])

    def test_cli_refuses_a_set_thread_variable(self):
        import subprocess
        env = {k: v for k, v in os.environ.items() if k not in ro.THREAD_VARS}
        env["OPENBLAS_NUM_THREADS"] = "1"
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "o.json"
            r = subprocess.run([sys.executable, "-I", "-B", str(HERE / "ibucov_f_readout.py"), "freeze", "--repo",
                                str(REPO), "--blocks-dir", td, "--out", str(out)], env=env, capture_output=True)
            self.assertEqual(r.returncode, 8, r.stdout + r.stderr)
            self.assertIn("thread variable is set", json.loads(out.read_text())["why"])


# ------------------------------------------------------------------------------------------------- unit runner
CFG = {"staging": {"root": "/stage", "data": {"G18": "data_5721000.root", "AR23": "data_5731000.root"},
                   "map": "g2r_map.npz", "CV": "cv.root", "MC": "mc.root", "FLUXU": "fluxu.root", "lib": "lib.so",
                   "laterals_dir": "/stage/laterals", "map_uni": "/stage/g2r_map_uni-staged.npz", "UNI": "uni-staged.root"},
       "inputs": {"UNI": {"path": "/pscratch/uni.root", "sha256": "u" * 64, "size": 10}, "MAP": {"sha256": "m" * 64},
                  "data": {"G18": {"sha256": "d" * 64}, "AR23": {"sha256": "e" * 64}}},
       "c2": {"primary": 10, "c_fill_rtol": 1e-9, "c_roo_rtol": 1e-9, "c_sim_rtol": 1e-9, "scan": [5, 10]}}


class Unit(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, str(REPO / "2d-unfolding" / "cov2d" / "jobs"))
        import cov2d_jobs
        cls.cj = cov2d_jobs

    def parse(self, n):
        return un.parse_unit(n, c.BANDS, c.LATERAL_BANDS)

    def test_parse(self):
        self.assertEqual(self.parse("uni_G18_MaRES_1")["extra"], "MaRES:1")
        self.assertEqual(self.parse("rep_AR23_s45_20")["seed"], 45)
        self.assertEqual(self.parse("lat_G18_Muon_Energy_MINOS_0")["extra"],
                         "runEventLoopOmniFold_5D_MEFHC_active_Muon_Energy_MINOS_0.root")
        for bad in ("uni_G18_MaRES_2", "rep_G18_s45_21", "rep_G18_s46_1", "rep_G18_s42_301", "lat_G18_X_0",
                    "central_X", "toy_G18_1"):
            with self.assertRaises(ValueError):
                self.parse(bad)

    def test_argv(self):
        a = un.build_argv(self.cj, CFG, self.parse("uni_G18_MaRES_0"))
        self.assertEqual(a.count("--miss-map"), 1)
        self.assertEqual(a[a.index("--miss-map") + 1], "/stage/g2r_map_uni-staged.npz")
        self.assertEqual(a[a.index("--omnifile") + 1], "/stage/uni-staged.root")
        self.assertFalse(any("/pscratch/uni.root" in x for x in a))
        self.assertEqual(a[a.index("--data-file") + 1], "/stage/data_5721000.root")
        self.assertEqual(a[a.index("--universe") + 1], "MaRES:0")
        r = un.build_argv(self.cj, CFG, self.parse("rep_AR23_s48_3"))
        self.assertNotIn("--miss-map", r)
        self.assertEqual(r[r.index("--seed") + 1], "48")
        self.assertEqual(r[r.index("--bootstrap-seed") + 1], "3")
        self.assertEqual(r[r.index("--data-file") + 1], "/stage/data_5731000.root")
        l = un.build_argv(self.cj, CFG, self.parse("lat_G18_BeamAngleX_1"))
        self.assertEqual(l[l.index("--omnifile") + 1],
                         "/stage/laterals/runEventLoopOmniFold_5D_MEFHC_active_BeamAngleX_1.root")
        self.assertNotIn("--miss-map", l)
        cen = un.build_argv(self.cj, CFG, self.parse("central_G18"))
        self.assertEqual(cen[cen.index("--omnifile") + 1], "/stage/cv.root")
        self.assertEqual(cen[cen.index("--seed") + 1], "42")

    def test_g2r_check(self):
        with self.assertRaises(un.GateFailure):
            un.g2r_check(self.parse("central_G18"), ["--miss-map", "x"])
        with self.assertRaises(un.GateFailure):
            un.g2r_check(self.parse("rep_G18_s42_1"), ["--miss-map=x"])
        with self.assertRaises(un.GateFailure):
            un.g2r_check(self.parse("uni_G18_MaRES_0"), [])
        with self.assertRaises(un.GateFailure):
            un.g2r_check(self.parse("uni_G18_MaRES_0"), ["--miss-map", "a", "--miss-map", "b"])
        un.g2r_check(self.parse("uni_G18_MaRES_0"), ["--miss-map", "a"])

    def test_readable(self):
        for n in ("uni_G18_MaRES_0", "central_G18", "lat_G18_BeamAngleX_0", "rep_G18_s42_1"):
            self.assertEqual(un.readable(CFG, self.parse(n)), (Path("/stage"),))

    def _controls(self, name, prov, argv=("a",), root=Path("/o/x.root")):
        rep = np.ones(4, bool)
        xs = {5: np.ones(4), 10: np.ones(4)}
        return un.unit_controls(self.parse(name), CFG, prov, list(argv), root, np.ones(4), xs, 0.0,
                                {"pass": True} if name.startswith("central") else None, rep)

    def test_unit_controls(self):
        base = {"runArgv": json.dumps(["re2_driver.py", "a", "--out", "/o/x.root"]), "dataFileSha256": "d" * 64}
        cen = self._controls("central_G18", base)
        self.assertTrue(all(v["pass"] for v in cen.values()))
        rep = self._controls("rep_G18_s45_1", {**base, "re2Refinement": json.dumps({"params": {"random_state": 48}})})
        self.assertTrue(rep["C-SEED"]["pass"])
        rep = self._controls("rep_G18_s45_1", {**base, "re2Refinement": json.dumps({"params": {"random_state": 45}})})
        self.assertFalse(rep["C-SEED"]["pass"])
        good = {"pass": True, "staged_sha256": "s" * 64, "bound_sha256": "m" * 64}
        saved = un.map_check
        try:
            for mc, sha_, universe, want in ((good, "s", "MaRES:0", True), (good, "s", "MaRES:1", False),
                                             (good, "m", "MaRES:0", False), ({**good, "pass": False}, "s", "MaRES:0", False)):
                un.map_check = lambda cfg, mc=mc: dict(mc)
                uni = self._controls("uni_G18_MaRES_0", {**base, "g2rMissMap": json.dumps({"sha256": sha_ * 64,
                                                                                             "universe": universe})})
                self.assertEqual(uni["C-MAP"]["pass"], want, (mc, sha_, universe))
                self.assertEqual(uni["C-MAP"]["map_check"], mc)
        finally:
            un.map_check = saved
        bad = self._controls("central_G18", {**base, "dataFileSha256": "e" * 64})
        self.assertFalse(bad["C-DATA"]["pass"])
        self.assertEqual(un.max_rel([1.0, np.nan], [1.0, 1.0]), float("inf"))

    def _maps(self, d: Path, bound_change=None, staged_change=None, uni_path="/pscratch/uni.root"):
        """A bound map as g2r_prepare writes it, and its re-pathed copy, in a staging root D; a CFG for D."""
        base = {"miss_rows": np.arange(7, dtype=np.int64), "truth_rows": np.arange(7, 14, dtype=np.int64),
                "n_signal": np.array(20), "n_truth": np.array(30), "omnifile": np.array(uni_path),
                "omnifile_size": np.array(10)}
        b = {**base, **(bound_change or {})}
        st_ = {**base, "omnifile": np.array(str(d / "uni-staged.root")), **(staged_change or {})}
        np.savez(d / "g2r_map.npz", **b)
        np.savez(d / "g2r_map_uni-staged.npz", **st_)
        cfg = json.loads(json.dumps(CFG))
        cfg["staging"]["root"] = str(d)
        cfg["staging"]["map_uni"] = str(d / "g2r_map_uni-staged.npz")
        cfg["inputs"]["MAP"]["sha256"] = hashlib.sha256((d / "g2r_map.npz").read_bytes()).hexdigest()
        un._MAP_CHECK.clear()
        return cfg

    def test_map_check(self):
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            cfg = self._maps(d)
            r = un.map_check(cfg)
            self.assertTrue(r["pass"], r)
            self.assertEqual(r["bound_sha256"], cfg["inputs"]["MAP"]["sha256"])
            self.assertEqual(r["staged_sha256"], hashlib.sha256((d / "g2r_map_uni-staged.npz").read_bytes()).hexdigest())
            self.assertEqual(r["uni_sha256"], "u" * 64)
            self.assertEqual((r["omnifile_was"], r["omnifile"]), ("/pscratch/uni.root", str(d / "uni-staged.root")))
        changes = {
            "an array changed": (None, {"miss_rows": np.array([0, 1, 2, 3, 4, 5, 9], dtype=np.int64)}),
            "a dtype changed": (None, {"truth_rows": np.arange(7, 14, dtype=np.int32)}),
            "a dtype changed, same bytes": (None, {"truth_rows": np.arange(7, 14, dtype=np.uint64)}),
            "a shape changed": (None, {"n_signal": np.array([20])}),
            "the size changed": (None, {"omnifile_size": np.array(11)}),
            "an extra member": (None, {"extra": np.array(1)}),
            "omnifile not the staged copy": (None, {"omnifile": np.array("/elsewhere/uni.root")}),
            "the bound map not of the original": ({"omnifile": np.array("/pscratch/other.root")}, None),
        }
        for name, (bc, sc) in changes.items():
            with self.subTest(name), tempfile.TemporaryDirectory() as td:
                d = Path(td)
                cfg = self._maps(d, bc, sc)
                r = un.map_check(cfg)
                self.assertFalse(r["pass"], r)
        with tempfile.TemporaryDirectory() as td:
            cfg = self._maps(Path(td))
            cfg["inputs"]["MAP"]["sha256"] = "b" * 64
            self.assertFalse(un.map_check(cfg)["pass"])

    def test_out_must_be_under_the_namespace(self):
        with tempfile.TemporaryDirectory() as td:
            ns = Path(os.path.realpath(td)) / "ibucov-f-x"
            (ns / "out").mkdir(parents=True)
            self.assertTrue(un.under_namespace(ns / "out", str(ns)))
            self.assertFalse(un.under_namespace(ns, str(ns)))
            self.assertFalse(un.under_namespace(Path(td) / "elsewhere", str(ns)))
            self.assertFalse(un.under_namespace(Path(str(ns) + "-twin") / "out", str(ns)))
            os.symlink(td, ns / "lnk")
            self.assertFalse(un.under_namespace(ns / "lnk" / "out", str(ns)))


# ------------------------------------------------------------------------------------------------- jobs
class Jobs(unittest.TestCase):
    def test_counts_and_pilot(self):
        u = jobs.tune_units("AR23", c.BANDS, c.LATERAL_BANDS)
        self.assertEqual(len(u), 566)
        self.assertEqual(len(set(u)), 566)
        lanes = jobs.pilot_lanes()
        self.assertEqual(len(lanes), 4)
        self.assertEqual(sum(len(x) for x in lanes), 6)
        self.assertEqual({jobs.kind_of(x[0]) for x in lanes[:3]}, {"universe", "lateral"})
        self.assertEqual({jobs.kind_of(x) for x in lanes[3]}, {"central", "replica"})
        self.assertIn("rep_G18_s45_1", lanes[3])

    def test_limit_and_pack(self):
        self.assertEqual(jobs.limit_s(26356), 33360)          # the b1 example: 09:16:00
        self.assertEqual(jobs.hms(33360), "09:16:00")
        est = {"central": 900, "universe": 1000, "lateral": 1400, "replica": 230}
        js = jobs.pack(jobs.tune_units("G18", c.BANDS, c.LATERAL_BANDS), est)
        got = sorted(u for j in js for ln in j["lanes"] for u in ln)
        self.assertEqual(got, sorted(jobs.tune_units("G18", c.BANDS, c.LATERAL_BANDS)))
        for j in js:
            self.assertEqual(len(j["lanes"]), 4)
            self.assertLessEqual(j["limit_s"], 11 * 3600)
            self.assertEqual(j["limit_s"], jobs.limit_s(j["longest_s"]))
        self.assertAlmostEqual(jobs.held_node_h(js), sum(j["limit_s"] for j in js) / 3600)

    def test_per_unit_node_h(self):
        r = jobs.per_unit_node_h(0.4, {"universe": 600, "replica": 200}, {"universe": 2, "replica": 2})
        self.assertAlmostEqual(r["universe"], 0.4 * 0.75 / 2)
        self.assertAlmostEqual(r["replica"], 0.4 * 0.25 / 2)
        with self.assertRaises(ValueError):
            jobs.per_unit_node_h(0.4, {"universe": 600}, {"universe": 2, "replica": 2})

    def test_reprice(self):
        units = jobs.tune_units("G18", c.BANDS, c.LATERAL_BANDS) + jobs.tune_units("AR23", c.BANDS, c.LATERAL_BANDS)
        good_r = {"central": 0.012, "replica": 0.012, "universe": 0.03, "lateral": 0.05}
        good_w = {"central": 180, "universe": 400, "lateral": 700, "replica": 180}
        ok = jobs.reprice(good_r, good_w, units, 0.3, True)
        self.assertFalse(ok["stop"], ok)
        r1 = jobs.reprice({**good_r, "universe": 0.08}, good_w, units, 0.3, True)
        self.assertTrue(r1["stop"])
        self.assertIn("universe", r1["rule1_over"])
        r2 = jobs.reprice(good_r, {"central": 900, "universe": 1700, "lateral": 2000, "replica": 900}, units, 0.3, True)
        self.assertTrue(r2["stop"])
        self.assertGreater(r2["held_node_h"], jobs.CAP_NODE_H)
        r3 = jobs.reprice(good_r, good_w, units, 0.3, False)
        self.assertTrue(r3["stop"])
        with self.assertRaises(ValueError):
            jobs.reprice({k: v for k, v in good_r.items() if k != "lateral"}, good_w, units, 0.3, True)
        two = jobs.reprice(good_r, good_w, units, 0.3, True, lanes=2)
        self.assertGreater(two["held_node_h"], ok["held_node_h"])
        self.assertEqual(jobs.lanes_allowed({"universe": 60 * 1024 * 1024}), 4)
        ls = jobs.lane_share_node_h({"uni_G18_MaRES_0": 900.0, "uni_G18_NormDISCC_0": 300.0, "central_G18": 180.0,
                                     "rep_G18_s42_1": 100.0, "rep_G18_s45_1": 200.0, "lat_G18_Muon_Energy_MINOS_0": 50.0})
        self.assertEqual(ls, {"universe": 900 / 4 / 3600, "central": 180 / 4 / 3600, "replica": 200 / 4 / 3600,
                              "lateral": 50 / 4 / 3600})
        self.assertEqual(jobs.lanes_allowed({"universe": 200 * 1024 * 1024}), 2)

    def test_fence(self):
        own = {"700"}
        self.assertEqual(jobs.fence(["1|cov2d-x|RUNNING"], [], own), ["1|cov2d-x|RUNNING"])
        self.assertEqual(jobs.fence(["1|cov2d-x|COMPLETED", "2|ptmc_a|CANCELLED by 5", "3|other|RUNNING"], [], own), [])
        self.assertEqual(jobs.fence(["700|ibucovf_G18_1|RUNNING", "700.batch|batch|RUNNING"], [], own), [])
        self.assertEqual(jobs.fence(["701|ibucovf_G18_2|PENDING"], [], own), ["701|ibucovf_G18_2|PENDING"])
        self.assertEqual(jobs.fence([], ["9|geanttw_x|PENDING"], own), ["9|geanttw_x|PENDING"])
        self.assertEqual(jobs.fence([], ["9|unrelated|PENDING"], own), [])
        self.assertEqual(jobs.fence(["short|row"], [], own), ["short|row"])
        self.assertEqual(jobs.fence(["4|C2DNOISE_a|RUNNING"], [], own), ["4|C2DNOISE_a|RUNNING"])

    def test_gate(self):
        g = jobs.gate([{"state": "COMPLETED", "limit_s": 36000, "elapsed_s": 18000},
                       {"state": "RUNNING", "limit_s": 36000, "elapsed_s": 100}])
        self.assertAlmostEqual(g["used_node_h"], 15.0)
        self.assertTrue(g["pass"])
        self.assertFalse(jobs.gate([{"state": "PENDING", "limit_s": 3600 * 57, "elapsed_s": 0}])["pass"])

    def test_attempts_and_submit(self):
        log = {"700": 36000, "701": 36000}
        a = jobs.attempts_from(["700|ibucovf_G18_1|COMPLETED|18000|billing=256", "700.batch|batch|COMPLETED|18000",
                                "5|cov2d_x|RUNNING|100|"], log)
        self.assertEqual(sorted((x["state"], x["limit_s"]) for x in a), [("COMPLETED", 36000), ("PENDING", 36000)])
        with self.assertRaises(ValueError):
            jobs.attempts_from(["999|ibucovf_x|RUNNING|5|"], log)
        with self.assertRaises(ValueError):
            jobs.attempts_from(["700|ibucovf_G18_1|COMPLETED|18000"], log)       # no AllocTRES field
        ok = jobs.submit_ok(["700|ibucovf_G18_1|COMPLETED|18000|billing=256,cpu=256"], [], {"700": 36000}, 30000)
        self.assertTrue(ok["pass"], ok)
        self.assertAlmostEqual(ok["gate"]["used_node_h"], (18000 + 30000) / 3600)
        two = jobs.submit_ok(["700|ibucovf_G18_1|COMPLETED|18000|cpu=512,billing=512"], [], {"700": 36000}, 30000)
        self.assertAlmostEqual(two["gate"]["used_node_h"], (2 * 18000 + 30000) / 3600)
        run2 = jobs.submit_ok(["700|ibucovf_G18_1|RUNNING|100|billing=512"], [], {"700": 36000}, 30000)
        self.assertAlmostEqual(run2["gate"]["used_node_h"], (2 * 36000 + 30000) / 3600)
        self.assertEqual(jobs.billing_nodes(""), 1.0)
        self.assertEqual(jobs.billing_nodes("billing=128,cpu=128"), 1.0)                # never below one node
        self.assertEqual(jobs.billing_nodes("cpu=256,billing=768,node=3"), 3.0)
        self.assertEqual(jobs.billing_nodes("xbilling=512"), 1.0)
        extra = jobs.submit_ok(["9|newfam_a|RUNNING|1|"], [], {}, 1800, families=jobs.FENCED + ("newfam_",))
        self.assertFalse(extra["pass"])
        fenced = jobs.submit_ok(["5|geanttw_a|RUNNING|10|"], [], {}, 30000)
        self.assertFalse(fenced["pass"])
        self.assertIn("fence", fenced)
        over = jobs.submit_ok([], [], {"700": 36000 * 5}, 36000 * 2)
        self.assertFalse(over["pass"])

    def test_sbatch(self):
        s = jobs.sbatch("ibucovf_G18_1", [["central_G18"], ["uni_G18_MaRES_0"], [], []], "09:00:00", "/r/x/cfg.json",
                        "abc", "/out")
        self.assertIn("#SBATCH -J ibucovf_G18_1", s)
        self.assertIn("#SBATCH -t 09:00:00", s)
        self.assertEqual(s.count("srun "), 2)
        self.assertIn("--unit uni_G18_MaRES_0", s)
        self.assertIn('test "$(git rev-parse HEAD)" = "abc"', s)
        self.assertIn("git status --porcelain", s)
        self.assertIn('wait "$p" || rc=1', s)
        self.assertIn('[ "$rc" = 0 ] || exit 1', s)
        self.assertIn("\nset -C\n", s)
        self.assertIn(f"'{jobs.SUMS_PY}' /out \"$SLURM_JOB_ID\" central_G18.done central_G18.npz central_G18.root "
                      "uni_G18_MaRES_0.done", s)
        self.assertLess(s.index('[ "$rc" = 0 ] || exit 1'), s.index("SHA256SUMS-"))
        with self.assertRaises(ValueError):
            jobs.sbatch("cov2d_x", [["central_G18"]], "01:00:00", "/r/cfg.json", "abc", "/out")


# ------------------------------------------------------------------------------------------------- the OmniFold side
def synth_of(rng, T, w=None):
    """A synthetic, internally consistent OmniFold tune in IBUCOV-P read_tune's layout: blocks_g2r-like arrays whose
    C_univ/C_lat/C_norm are the construction's, C_T their sum with stat, C08 and C_model; the committed errors and
    spread-alone readout computed from them."""
    cs, cr, crd = M["cs"], M["cr"], M["crd"]
    rep = np.zeros(224, bool)
    rep[[i for i in range(205) if i != 7] + [c.OUTLIER_CELL]] = True
    Bc = Core()._B(rng, w)
    C_stat = np.cov(rng.normal(size=(300, 205)) * 0.02 * S, rowvar=False)
    C08 = spd(205, 0.002 * S, rng)
    C_model_abs = spd(205, 0.003 * S, rng)
    C_T = Bc["C_univ"] + Bc["C_lat"] + Bc["C_norm"] + C_stat + C08 + C_model_abs
    B = {**Bc, "rep": rep, "C_T": C_T, "C_stat": C_stat, "C08": C08, "C_model_abs": C_model_abs}
    seeds = list(c.TOY_SEEDS[T])
    natures = [{"role": "toy", "seed": s, "lateral_signs": [int(v) for v in rng.choice([-1, 1], 5)],
                "norm_z": float(rng.normal())} for s in seeds]
    x_true = Bc["x_T"] + rng.normal(size=(300, 205)) * 0.01 * S
    x_of = x_true + rng.normal(size=(300, 205)) * 0.01 * S
    bands = {k[len("band__"):]: v for k, v in B.items() if k.startswith("band__")}
    E = np.asarray(cs.errors(x_of, x_true, natures, cs.lateral_deltas(bands, B["minos_x"]), C_T)[0])
    I = {"seeds": np.array(seeds), "x_true": x_true, "x_of": x_of, "E_of": x_of - x_true,
         "E_ibu10": rng.normal(size=(300, 205)) * 0.01 * S, "E_ibu5": rng.normal(size=(300, 205)) * 0.01 * S}
    return {"blocks": B, "ibub": I, "pseudo_a": {"natures": natures}, "E_committed": E, "E_seeds": seeds,
            "score": {"readouts": {"spread_alone": crd.jsonable(cr.spread_alone(E, C_T, C_model_abs))},
                      "grade": {"verdict": "UNDER-COVERS", "joint_count": 0, "k_joint": 190, "ndf": 205,
                                "joint_flag": True, "flagged_cells": [216], "chi2_mean_over_ndf": 16.4}},
            "clip": {"b": {T: {"variance_ratio": {"option_1_clipped": [1.0] * 205}}}}}


class FluxWeights:
    """C-FLUX checks the committed weights' exact sum and n_eff; the synthetic weights carry their own."""
    def __init__(self, w):
        self.want = (float(np.sum(w)), float(np.sum(w) ** 2 / np.sum(np.asarray(w) ** 2)))

    def __enter__(self):
        self.saved = core.SIGMA_W
        core.SIGMA_W = self.want

    def __exit__(self, *a):
        core.SIGMA_W = self.saved


class OFSide(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = synth_of(np.random.default_rng(21), T)

    def run_of(self, d):
        with FluxWeights(d["blocks"]["w_flux"]):
            return ro.of_side(T, d, M, n_mc=N_MC)

    def test_good(self):
        r = self.run_of(copy.deepcopy(self.d))
        for k in ("C-SEEDS", "C-IBUB-ID", "C-FLUX", "C-RECON-OF", "C-OF-E", "C-OF-S"):
            self.assertTrue(r["controls"][k]["pass"], k)
        self.assertEqual(r["grade_R"]["null"]["null"]["n_mc"], N_MC)
        self.assertIn(r["grade_R"]["grade"]["verdict"], ("COVERS", "UNDER-COVERS"))
        self.assertLess(r["grade_R"]["null"]["null"]["match_rel"], 1e-12)

    def stops(self, d, name):
        with self.assertRaises(ro.Stop) as cm:
            self.run_of(d)
        self.assertIn(name, str(cm.exception))

    def test_controls_fail(self):
        d = copy.deepcopy(self.d)
        d["blocks"]["C_univ"] = d["blocks"]["C_univ"] * (1 + 1e-9)
        self.stops(d, "C-RECON-OF")
        d = copy.deepcopy(self.d)
        d["E_committed"] = d["E_committed"] * (1 + 1e-6)
        self.stops(d, "C-OF-E")
        d = copy.deepcopy(self.d)
        d["score"]["readouts"]["spread_alone"]["pull_sd"][0] *= 1 + 1e-9
        self.stops(d, "C-OF-S")
        d = copy.deepcopy(self.d)
        d["ibub"]["x_true"][[0, 1]] = d["ibub"]["x_true"][[1, 0]]
        self.stops(d, "C-IBUB-ID")
        d = copy.deepcopy(self.d)
        d["E_seeds"] = d["E_seeds"][::-1]
        self.stops(d, "C-SEEDS")
        with self.assertRaises(ro.Stop) as cm:
            ro.of_side(T, copy.deepcopy(self.d), M, n_mc=N_MC)       # the committed weights' sums, not these
        self.assertIn("C-FLUX", str(cm.exception))

    def test_grade_r_uses_the_reduced_matrix(self):
        r = self.run_of(copy.deepcopy(self.d))
        B = self.d["blocks"]
        chi2, ndf = M["nl"].chi2_nonnull(self.d["E_committed"], B["C_T"] - B["C_model_abs"])
        self.assertAlmostEqual(r["grade_R"]["grade"]["chi2_mean_over_ndf"], float(chi2.mean() / ndf),
                               delta=1e-9 * float(chi2.mean() / ndf))


class Orchestration(unittest.TestCase):
    """freeze, then readout with C-OF-R, through an injected read_tune (no committed data is read)."""

    @classmethod
    def setUpClass(cls):
        cls.td = tempfile.TemporaryDirectory()
        cls.root = Path(cls.td.name)
        rng = np.random.default_rng(31)
        w = rng.random(100)                               # one set of weights, as the committed blocks have
        cls.ds = {t: synth_of(rng, t, w) for t in ro.TUNES}
        units = cls.root / "units"
        units.mkdir()
        for t in ro.TUNES:
            synth_units(units, rng, BOUND, tune=t, sums=False)
        write_sums(units)
        cls.scale_p = cls.root / "scale.npz"
        np.savez(cls.scale_p, scale=rng.random((2, 14)))
        cls.m = dict(M)
        fake = types.SimpleNamespace(**{k: getattr(M["ip"], k) for k in dir(M["ip"]) if not k.startswith("__")})
        fake.read_tune = lambda t, repo, blocks_dir: copy.deepcopy(cls.ds[t])
        cls.m["ip"] = fake
        cls.fw = FluxWeights(w)
        with cls.fw:
            cls.frozen = ro.freeze(REPO, cls.root, cls.m, n_mc=N_MC_ORCH)

    @classmethod
    def tearDownClass(cls):
        cls.td.cleanup()

    def run_readout(self, frozen):
        fp = self.root / f"frozen-{ro.sha(ro.canonical(frozen))[:8]}.json"
        fp.write_bytes(ro.canonical(frozen))
        saved = ro.SCALE_SHA
        ro.SCALE_SHA = ro.sha(self.scale_p.read_bytes())
        try:
            with self.fw:
                return ro.readout(REPO, self.root, self.root / "units", self.scale_p, fp, ro.sha(fp.read_bytes()),
                                  BOUND, self.m, n_mc=N_MC_ORCH)
        finally:
            ro.SCALE_SHA = saved

    def test_freeze_then_readout(self):
        r = self.run_readout(copy.deepcopy(self.frozen))
        self.assertEqual(r["status"], "OK", {t: r["tunes"][t].get("why") for t in ro.TUNES})
        for t in ro.TUNES:
            tr = r["tunes"][t]
            self.assertTrue(tr["of_controls"]["C-OF-R"]["pass"])
            self.assertEqual(tr["of_label_F"], "OF UNDER-COVERS (grade F; joint True, cells 1) (C_model carried from OmniFold)")
            self.assertEqual(tr["of_grade_F_committed"]["k_joint"], 190)
            self.assertIn("split", tr["of_R3_R"])
        self.assertTrue(r["fetch"]["pass"])
        for K in ro.KS:
            self.assertIn(r["comparison"][f"IBU{K}"]["reading"],
                          ("THE JOINT UNDER-COVERAGE IS ALSO SEEN WITH IBU", "SEEN WITH OMNIFOLD, NOT WITH IBU", "MIXED"))
        json.dumps(r, allow_nan=False)

    def test_a_failed_fetch_invalidates_both_tunes(self):
        units = self.root / "units"
        extra = "rep_G18_s99_1"
        write_unit(units, extra, np.zeros((8, 224)), {"unit": extra}, KS_SCAN)
        write_sums(units)
        try:
            r = self.run_readout(copy.deepcopy(self.frozen))
        finally:
            for ext in ("done", "npz", "root"):
                (units / f"{extra}.{ext}").unlink()
            write_sums(units)
        self.assertFalse(r["fetch"]["pass"])
        self.assertEqual(r["status"], "STOP")
        for t in ro.TUNES:
            self.assertEqual(r["tunes"][t]["status"], "INVALID")
            self.assertIn("C-FETCH/C-COMPLETE", r["tunes"][t]["why"])

    def test_an_ibu_failure_keeps_the_omnifold_side(self):
        bad = self.root / "units-bad"
        bad.mkdir()
        rng = np.random.default_rng(31)
        for t in ro.TUNES:
            def tamper(n, meta, xs, t=t):
                if t == "G18" and n == "lat_G18_Muon_Energy_MINOS_1":
                    meta["hflux_pt"] = [v * 2 for v in meta["hflux_pt"]]
            synth_units(bad, rng, BOUND, tune=t, tamper=tamper, sums=False)
        write_sums(bad)
        saved_units = self.root / "units"
        os.rename(saved_units, self.root / "units-good")
        os.rename(bad, saved_units)
        try:
            r = self.run_readout(copy.deepcopy(self.frozen))
        finally:
            os.rename(saved_units, bad)
            os.rename(self.root / "units-good", saved_units)
        self.assertEqual(r["tunes"]["G18"]["status"], "INVALID")
        self.assertIn("C-X01", r["tunes"]["G18"]["why"])
        self.assertIn("of_grade_R", r["tunes"]["G18"])
        self.assertTrue(r["tunes"]["G18"]["of_controls"]["C-OF-R"]["pass"])

    def test_a_frozen_record_that_differs_fails_C_OF_R(self):
        frozen = copy.deepcopy(self.frozen)
        frozen["tunes"]["G18"]["grade_R"]["grade"]["joint_count"] += 1
        r = self.run_readout(frozen)
        self.assertEqual(r["status"], "STOP")
        self.assertEqual(r["tunes"]["G18"]["status"], "INVALID")
        self.assertIn("C-OF-R", r["tunes"]["G18"]["why"])
        self.assertEqual(r["tunes"]["AR23"]["status"], "OK")
        for K in ro.KS:
            self.assertEqual(r["comparison"][f"IBU{K}"]["reading"], "NO READING")


if __name__ == "__main__":
    unittest.main(verbosity=2)
