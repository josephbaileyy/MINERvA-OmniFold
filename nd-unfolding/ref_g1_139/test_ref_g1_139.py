#!/usr/bin/env python3
"""Controls for ``ref_g1_139.py`` and ``ref_g1_139_read.py`` (REF-G1-DECLARATION.md §3.3, §4, §7): each mechanism fires on
its defect and stays silent on the clean case.

The driver tests use the real 5D grid, IBU-1's real J partition, the real H2 definition and fine map, and IBU-1's
synthetic events (``ibu1/test_ibu1.py``), through the real parsers: ``s5c_unfold.load_inputs`` on an of_inputs-format
npz, ``s5p_universe.weights`` on bank-format files, ``pvl_ratios.write_ratio`` for the ratios. The reader tests use
hand-made products whose cell integrals are set exactly, so every reading can be checked by hand. Nothing here reads
an analysis input."""
from __future__ import annotations

import copy
import hashlib
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "ibu1"))
import ref_g1_139 as G  # noqa: E402
import ref_g1_139_read as R  # noqa: E402

# O_NOATIME, substituted explicitly (A1 §2.2: the code refuses a plain read where the platform has no O_NOATIME, as
# macOS has none). O_NONBLOCK is inert on a regular file's open, so a guarded open reads as a plain one here; the
# substitution is the same on every platform.
NOATIME_SUB = mock.patch.object(os, "O_NOATIME", os.O_NONBLOCK, create=True)
NOATIME_SUB.start()

V2, CFG135 = G.load_config(G.CONFIG), G.load_config(G.CONFIGS["replay135"])  # as committed
# the suite's configuration: version 2's, with 50 replicas in the fixtures and the closures as after their class verdict
CFG = {**copy.deepcopy(V2), "replicas": {**V2["replicas"], "last": 50}, "closures": V2["closures_when_verified"],
       "unit_environment": {"interpreter": sys.executable, "python_version": sys.version}}
LIB = G.Lib(CFG)
with mock.patch.object(G.ibu1, "Producers", lambda cfg: LIB.prod):  # IBU-1's own test module pins the modules of its day
    from test_ibu1 import synthetic_bkg, synthetic_inputs  # noqa: E402  (IBU-1's own fixture, not retyped)
CONTRACT = json.loads((G.REPO / LIB.ibu1_cfg["contract"]["path"]).read_text())
INPUTS, BKG = synthetic_inputs(), synthetic_bkg()
RUN = G.Run(LIB, CFG, INPUTS, BKG, CONTRACT, chunk=7_000)
U = RUN.gw.U
KS = CFG["iterations"]["reported"]
import pvl_ratios  # noqa: E402  (pv-ladder is on sys.path after ref_g1_139's import)
import s5c_unfold  # noqa: E402


def unit_ratio(d: Path, name: str, r: np.ndarray | None = None) -> str:
    n = int(np.prod([len(LIB.pvl.FINE[a]) - 1 for a in LIB.pvl.AXES5]))
    _, sha = pvl_ratios.write_ratio(d, name, f"{name} (test)", LIB.pvl.AXES5, np.ones(n) if r is None else r,
                                    {"k": 1.0, "stat_max": 0.05})
    return sha


def cfg_with(**over) -> dict:
    c = copy.deepcopy(CFG)
    for path, v in over.items():
        node = c
        keys = path.split("__")
        for k in keys[:-1]:
            node = node[k]
        node[keys[-1]] = v
    return c


# ============================================================================== driver


class World(unittest.TestCase):
    def test_the_g1_world_is_ibu1s_with_the_h2_cells_and_s1s_rows(self):
        cmap, n = LIB.s1.coarse_map(LIB.s1.H2_EDGES)
        np.testing.assert_array_equal(RUN.gw.coarse_of, cmap)
        self.assertEqual(RUN.gw.n_coarse, n)
        np.testing.assert_array_equal(U, LIB.s1a.functional_matrix(LIB.s1a.fine_map(G.REPO / CFG["definition"]["path"])))
        self.assertEqual(RUN.gw.names, [f"R{c:02d}" for c in range(16)])
        # the rows are the J world's: only the coarse map and the functional rows differ
        self.assertIs(RUN.gw.tflat, RUN.jw.tflat)
        self.assertIs(RUN.gw.pairs, RUN.jw.pairs)
        self.assertEqual(len(RUN.jw.names), 153)

    def test_the_noise_free_closure_is_a_fixed_point_at_every_k(self):
        exp, x_true = LIB.pvl.closure_inputs(INPUTS, np.ones(RUN.n))
        F, _ = G.unfold_experiment(RUN.gw, G.full_half(RUN.n, INPUTS["w_truth"], INPUTS["w_reco"]), exp, KS)
        X = RUN.gw.functionals(x_true)
        nz = X != 0
        self.assertGreater(int(nz.sum()), 8)
        for row in F["F_fold"]:
            np.testing.assert_allclose(row[nz], X[nz], rtol=1e-12, atol=0)
            self.assertTrue(np.all(row[~nz] == 0))

    def test_gibu1_is_ibu1s_data_unit_bitwise(self):
        """G-IBU1's mechanism: this driver on IBU-1's J world returns what ibu1.run_data writes."""
        tmp = Path(tempfile.mkdtemp())
        try:
            G.ibu1.run_data(RUN.jw, LIB.ibu1_cfg, BKG, {"name": "D_N", "arm": "N"}, tmp)
            ref, _ = R.load(tmp / "D_N.npz")
            got, _ = RUN.gibu1()
            for k in ("ks", "F_fold", "F_sub"):
                np.testing.assert_array_equal(got[k], ref[k])
        finally:
            shutil.rmtree(tmp)


class Replicas(unittest.TestCase):
    def test_the_replica_is_es_construction_and_g_draw_is_silent(self):
        off = CFG["replicas"]["jitter_offset"]
        rep = G.replica_experiment(LIB, INPUTS, BKG, RUN.base_cells, 7, off)
        ji, jb = LIB.num.jittered(INPUTS, BKG, off + 7)
        ref = LIB.s5n.bootstrap_replica(LIB.s5n.build_data(ji, jb), 7)
        for k in ("obs_counts", "w_truth", "w_reco", "tmpl_w"):  # G-draw's list (REF-G1 §3.3)
            np.testing.assert_array_equal(rep[k], ref[k])
        half = lambda e: G.full_half(RUN.n, e["w_truth"], e["w_reco"])  # noqa: E731
        got, _ = G.unfold_experiment(RUN.gw, half(rep), rep, KS)
        want, _ = G.unfold_experiment(RUN.gw, half(ref), ref, KS)
        for k in ("F_fold", "F_sub"):  # what IBU returns is (e)'s construction's
            np.testing.assert_array_equal(got[k], want[k])
        self.assertTrue(G.g_draw(LIB, INPUTS, BKG, 7, off, rep)["pass"])
        _, meta = RUN.replica(7)
        self.assertEqual((meta["bootstrap_seed"], meta["jitter_seed"]), (7, off + 7))
        self.assertTrue(meta["g_draw"]["pass"])

    def test_g_draw_fires_on_a_replica_that_is_not_es(self):
        off = CFG["replicas"]["jitter_offset"]
        rep = G.replica_experiment(LIB, INPUTS, BKG, RUN.base_cells, 7, off)
        for key in ("obs_counts", "w_truth", "tmpl_w"):
            bad = dict(rep)
            bad[key] = np.array(rep[key], float)
            bad[key][3] += 1.0
            with self.subTest(key=key):
                self.assertFalse(G.g_draw(LIB, INPUTS, BKG, 7, off, bad)["pass"])
        other = G.replica_experiment(LIB, INPUTS, BKG, RUN.base_cells, 8, off)  # a neighbouring seed
        self.assertFalse(G.g_draw(LIB, INPUTS, BKG, 7, off, other)["pass"])

    def test_a_jitter_that_moves_membership_is_refused_before_any_replica(self):
        """The refusal (e)'s loop applies (s5p_numerics.py:188-191). Edge-safe jitter cannot move a row across an
        edge (it leaves float32(edge) in place, and every other float32 value is at least 1/2 ulp away), so the
        crossing is injected by substituting the jitter, the only way to reach the guard."""
        real = LIB.num.jittered
        edge = INPUTS["edges"][0][3]
        calls = []

        def crossing(inputs, bkg, seed):
            calls.append(seed)  # the director's condition: the test proves the substitution ran
            ji, jb = real(inputs, bkg, seed)
            ji = dict(ji)
            ji["MCreco"] = np.array(ji["MCreco"], copy=True)
            row = int(np.flatnonzero(RUN.base_cells["MCreco"] >= 0)[0])
            ji["MCreco"][row, 0] = np.nextafter(edge, -np.inf) if ji["MCreco"][row, 0] >= edge else edge
            return ji, jb

        with mock.patch.object(LIB.num, "jittered", crossing):
            ji, jb = LIB.num.jittered(INPUTS, BKG, 101)
            moved = {k: int((v != RUN.base_cells[k]).sum()) for k, v in LIB.num.cell_membership(ji, jb["bkg_reco"]).items()}
            self.assertTrue(any(moved.values()))  # (e)'s loop would refuse here, rc 5
            self.assertEqual(len(calls), 1)
            with self.assertRaises(G.MembershipMoved):
                G.replica_experiment(LIB, INPUTS, BKG, RUN.base_cells, 1, 100)
            self.assertEqual(len(calls), 2)  # the substitution reached the builder
            tmp = Path(tempfile.mkdtemp())
            try:
                self.assertEqual(G.run_unit(RUN, ("replica", 1), tmp), G.RC_MOVED)
                self.assertEqual(list(tmp.iterdir()), [])
                self.assertEqual(len(calls), 3)
            finally:
                shutil.rmtree(tmp)


class Units(unittest.TestCase):
    def test_gibu1_runs_only_in_ibu1s_environment(self):
        """The interpreter and Python version, and (A1 §1) IBU-1's thread environment and CPU count."""
        env = G.environment()
        self.assertNotIn("gibu1_environment", CFG)
        here = {**CFG135["gibu1_environment"], "interpreter": env["interpreter"], "python_version": env["python_version"],
                "thread_env": env["thread_env"], "cpus": env["cpus"]}
        cases = (({}, 0), ({"python_version": env["python_version"] + " (another build)"}, G.RC_GATE),
                 ({"thread_env": {**env["thread_env"], "OMP_NUM_THREADS": "32"}}, G.RC_GATE),
                 ({"thread_env": {**env["thread_env"], "MKL_NUM_THREADS": "32"}}, G.RC_GATE),
                 ({"cpus": env["cpus"] + 1}, G.RC_GATE))
        for over, rc in cases:
            tmp = Path(tempfile.mkdtemp())
            try:
                run = copy.copy(RUN)
                run.cfg = {**CFG135, "gibu1_environment": {**here, **over}}
                for unit in ("gibu1", "central"):  # both units of the replay
                    with self.subTest(over=over, rc=rc, unit=unit):
                        self.assertEqual(G.run_unit(run, (unit,), tmp), rc)
                        self.assertEqual((tmp / f"{unit}.npz").exists(), rc == 0)
                        if rc == 0:
                            _, meta = R.load(tmp / f"{unit}.npz")
                            self.assertEqual(meta["environment"], env)
                            self.assertEqual(meta["config_sha256"], G.sha256(G.CONFIGS["replay135"]))
                            self.assertEqual((meta["unit"], meta["origin"]), (unit, G.unit_origin(run.cfg)))
            finally:
                shutil.rmtree(tmp)
        self.assertEqual(CFG135["gibu1_environment"]["python_version"][:7], "3.11.14")
        self.assertEqual(CFG135["gibu1_environment"]["thread_env"],  # sbatch_ibu1.sh:25 @ 7ea30e3d
                         {"OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1", "MKL_NUM_THREADS": "1"})
        self.assertEqual(CFG135["gibu1_environment"]["cpus"], 2)  # sacct 60130813.0, cpu=2

    def test_a_unit_that_failed_g_draw_is_never_done(self):
        tmp = Path(tempfile.mkdtemp())
        try:
            failed = {"checks": {"keep_observed": False}, "pass": False}
            with mock.patch.object(G, "g_draw", lambda *a, **k: failed):
                self.assertEqual(G.run_unit(RUN, ("replica", 4), tmp), G.RC_DRAW)
            self.assertEqual(json.loads((tmp / "replica_b4.done").read_text())["verdict"], "FAIL")
            before = G.sha256(tmp / "replica_b4.npz")
            self.assertEqual(G.run_unit(RUN, ("replica", 4), tmp), G.RC_DRAW)  # refused, not skipped with rc 0
            self.assertEqual(G.sha256(tmp / "replica_b4.npz"), before)
            self.assertEqual(G.run_unit(RUN, ("replica", 5), tmp), 0)
            self.assertEqual(json.loads((tmp / "replica_b5.done").read_text())["verdict"], "PASS")
            self.assertEqual(G.run_unit(RUN, ("replica", 5), tmp), 0)  # a PASS unit is skipped
        finally:
            shutil.rmtree(tmp)

    def test_a_finished_unit_of_another_origin_is_not_skipped(self):
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp, True)
        self.assertEqual(G.run_unit(RUN, ("central",), tmp), 0)
        self.assertEqual(G.run_unit(RUN, ("central",), tmp), 0)
        p, before = tmp / "central.npz", G.sha256(tmp / "central.npz")
        other = copy.copy(RUN)
        other.cfg = cfg_with(iterations__primary=4)
        self.assertEqual(G.run_unit(other, ("central",), tmp), G.RC_GATE)  # other settings
        real = G.unit_origin
        with mock.patch.object(G, "unit_origin", lambda c: {**real(c), "driver_sha256": "0" * 64}):  # another driver
            self.assertEqual(G.run_unit(RUN, ("central",), tmp), G.RC_GATE)
        self.assertEqual(G.sha256(p), before)
        arrays, meta = R.load(p)
        p.unlink()
        G.ibu1.write(p, {**arrays, "F_fold": arrays["F_fold"] * 2}, meta)  # not the product that the marker names
        self.assertEqual(G.run_unit(RUN, ("central",), tmp), G.RC_GATE)

    def test_version_2s_units_run_only_in_a1s_python(self):
        self.assertEqual({k: V2["unit_environment"][k] for k in ("interpreter", "python_version")},
                         {k: CFG135["gibu1_environment"][k] for k in ("interpreter", "python_version")})
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp, True)
        for k in ("interpreter", "python_version"):
            run = copy.copy(RUN)
            run.cfg = cfg_with(**{f"unit_environment__{k}": "other"})
            with self.subTest(k=k):
                self.assertEqual(G.run_unit(run, ("central",), tmp), G.RC_GATE)
                self.assertFalse((tmp / "central.npz").exists())

    def test_a_replica_is_unfolded_with_its_own_reco_weights(self):
        rep = G.replica_experiment(LIB, INPUTS, BKG, RUN.base_cells, 7, 100)
        self.assertFalse(np.array_equal(rep["w_reco"], INPUTS["w_reco"]))
        got, _ = RUN.replica(7)
        want, _ = G.unfold_experiment(RUN.gw, G.ibu1.Half(np.arange(RUN.n), rep["w_truth"], rep["w_reco"]), rep, KS)
        for k in ("F_fold", "F_sub"):
            np.testing.assert_array_equal(got[k], want[k])

    def test_the_cv_universe_is_the_central_bitwise(self):
        a, _ = RUN.central()
        b, meta = RUN.universe("CV", "-")
        for k in ("ks", "F_fold", "F_sub"):
            np.testing.assert_array_equal(a[k], b[k])
        self.assertEqual(meta["weight_sha256"], {})

    def test_a_detector_universe_through_the_bank_parsers(self):
        tmp = Path(tempfile.mkdtemp())
        try:
            bank, det = tmp / "bank", tmp / "det"
            bank.mkdir()
            det.mkdir()
            gen = np.asarray(INPUTS["MCgen"], float).copy()
            gen[np.any(gen < -9000, axis=1)] = np.nan
            np.savez(bank / "cv.npz", MCgen=gen, MCreco=INPUTS["MCreco"], pass_reco=INPUTS["pass_reco"],
                     pass_truth=INPUTS["pass_truth"], measured=INPUTS["measured"], bkg_cols=BKG["bkg_reco"])
            rng = np.random.default_rng(4)
            w = {"wt": INPUTS["w_truth"] * rng.uniform(0.9, 1.1, RUN.n), "denom_nd": INPUTS["denom_nd"] * 1.02,
                 "bkgw": BKG["bkg_w"] * 1.05}
            w["wr"] = w["wt"] * INPUTS["w_reco"] / INPUTS["w_truth"]
            for k, v in w.items():
                np.save(det / f"GEANT_Pion_0_{k}.npy", v)
            cfg = cfg_with(inputs__bank=str(bank), inputs__detector_dir=str(det), inputs__bank_cv_sha256=G.sha256(bank / "cv.npz"))
            run = copy.copy(RUN)
            run.cfg, run._bank_cv = cfg, None
            n_sent = int(np.any(np.asarray(INPUTS["MCgen"]) < -9000, axis=1).sum())
            run.staged = G.Staged(tmp / "stage")
            with mock.patch.object(LIB.uni, "SENTINEL_ROWS", n_sent), \
                    G.read_guards((bank, det), (G.REPO, tmp / "stage"), root=False):  # A1: the bank is read only as copies
                arrays, meta = run.universe("GEANT_Pion", "0")
            self.assertEqual(set(meta["weight_sha256"]), {"wt", "wr", "denom_nd", "bkgw"})
            self.assertEqual(meta["weight_sha256"], {k: G.sha256(det / f"GEANT_Pion_0_{k}.npy") for k in w})
            self.assertEqual(set(run.staged.sha), {p for _, p in G.unit_reads(LIB, cfg, [("universe", "GEANT_Pion", "0")])
                                                   if p not in (cfg["inputs"]["of_inputs_5d"], cfg["inputs"]["bkg_dump"])})
            self.assertEqual(list((tmp / "stage" / "GEANT_Pion_0").iterdir()), [])  # the unit's weight copies removed
            c, _ = RUN.central()
            self.assertFalse(np.array_equal(arrays["F_fold"], c["F_fold"]))
            # directly: the universe's own inputs in a world built from them, so its own flux and denominator
            ui, ub, _ = LIB.uni.universe_inputs(INPUTS, BKG, run.bank_cv(), w, "GEANT_Pion", "0", None)
            world = copy.copy(RUN.gw)
            world.inputs = ui
            self.assertFalse(np.array_equal(ui["denom_nd"], INPUTS["denom_nd"]))
            want, _ = G.unfold_experiment(world, G.ibu1.Half(np.arange(RUN.n), ui["w_truth"], ui["w_reco"]),
                                          LIB.s5n.build_data(ui, ub), KS)
            for k in ("F_fold", "F_sub"):
                np.testing.assert_array_equal(arrays[k], want[k])
            run.cfg, run._bank_cv, run.staged = cfg_with(inputs__bank=str(bank)), None, G.Staged(tmp / "stage2")
            with self.assertRaises(G.GateFailure):  # another cv.npz than version 2's
                run.bank_cv()
        finally:
            shutil.rmtree(tmp)

    def test_vertex_and_closure_read_the_pinned_ratio(self):
        tmp = Path(tempfile.mkdtemp())
        try:
            sha = unit_ratio(tmp, "genie_mec")
            sha_n = unit_ratio(tmp, "nuwro")
            cfg = cfg_with(ratios__dir=str(tmp), ratios__sha256={"genie_mec": sha, "nuwro": sha_n})
            run = copy.copy(RUN)
            run.cfg, run.staged = cfg, G.Staged(tmp / "stage")
            with G.read_guards((tmp,), (G.REPO, tmp / "stage"), root=False):  # A1: the ratio is read only as its copy
                a, meta = run.vertex("genie_mec")  # r = 1: the prior is unchanged, so the vertex is the central
            c, _ = RUN.central()
            for k in ("F_fold", "F_sub"):
                np.testing.assert_array_equal(a[k], c[k])
            self.assertEqual(meta["ratio_sha256"], sha)
            cl, _ = run.closure("nuwro")
            nz = cl["X_true"] != 0
            np.testing.assert_allclose(cl["F_fold"][:, nz], np.broadcast_to(cl["X_true"][nz], cl["F_fold"][:, nz].shape),
                                       rtol=1e-12)
            run.cfg = cfg_with(ratios__dir=str(tmp), ratios__sha256={"genie_mec": "0" * 64})
            with self.assertRaises(G.GateFailure):
                run.vertex("genie_mec")
        finally:
            shutil.rmtree(tmp)

    def test_the_real_format_inputs_load_to_the_same_central(self):
        tmp = Path(tempfile.mkdtemp())
        try:
            keys = ("MCgen", "MCreco", "measured", "pass_reco", "pass_truth", "w_truth", "w_reco", "measured_weights",
                    "denom_nd", "flux", "data_pot", "n_nucleons", "nedges")
            np.savez(tmp / "in.npz", **{k: INPUTS[k] for k in keys},
                     **{f"edges_{i}": e for i, e in enumerate(INPUTS["edges"])})
            loaded = s5c_unfold.load_inputs(tmp / "in.npz")
            run = G.Run(LIB, CFG, loaded, BKG, CONTRACT, chunk=7_000)
            a, _ = run.central()
            b, _ = RUN.central()
            for k in ("F_fold", "F_sub"):
                np.testing.assert_array_equal(a[k], b[k])
        finally:
            shutil.rmtree(tmp)

    def test_units_outside_the_declaration_are_refused(self):
        self.assertEqual(G.parse_units(CFG, ["replicas:1-3"]), [("replica", 1), ("replica", 2), ("replica", 3)])
        self.assertEqual(len(G.parse_units(CFG, ["universes:all"])), 175)
        self.assertEqual(len(G.parse_units(V2, ["replicas:1-2000"])), 2000)
        for bad in ("replica:0", "replica:2001", "replicas:1990-2010", "universe:Flux:100", "vertex:tune_v1", "closure:W1",
                    "closure:nuwro", "central:x", "nominal", "gibu1"):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                G.parse_units(V2, [bad])
        self.assertEqual(G.parse_units(CFG135, ["gibu1", "central"]), [("gibu1",), ("central",)])
        for bad in ("replica:1", "replicas:1-2", "universe:CV", "universes:all", "vertex:nuwro", "closure:nuwro"):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                G.parse_units(CFG135, [bad])


# ============================================================================== reader


E_META = {"config": "R", "capacity": None, "iters": 5, "estimator_seed": 42,
          "estimator_params": [{"n_estimators": 100, "num_leaves": 8, "random_state": 42}] * 3,
          "refinement": {"classifier_params": {"n_estimators": 400, "num_leaves": 31, "random_state": 45}}}


UNIT_ENV = {k: G.environment()[k] for k in ("python_version", "numpy", "scipy")}


def xsec_for(cells: np.ndarray) -> np.ndarray:
    """A fine-grid cross section whose R00-R15 integrals are ``cells``: one fine cell per reporting cell."""
    x = np.zeros(U.shape[1])
    for c in range(16):
        f = int(np.flatnonzero(U[c] > 0)[0])
        x[f] = cells[c] / U[c, f]
    return x


def replay_record(**over) -> dict:
    return {"schema": "ref-g1-replay/1", "verdict": "PASS", "max_abs_difference": 1e-16, "gibu1": {"made": True, "pass": True},
            "driver_sha256": G.sha256(Path(G.__file__).resolve()), "code_sha256": {**CFG["code_sha256"], **CFG["ibu1_code_repinned"]},
            "config_sha256": G.sha256(G.CONFIGS["replay135"]), "reader_sha256": G.sha256(Path(R.__file__).resolve()), **over}


class Fixture:
    """A run directory of IBU units and the (e) products they pair with, written in the producers' formats."""

    BANDS = {"Flux": 100, "MaRES": 2, "LowQ2": 2, "GEANT_Pion": 2}

    def __init__(self, shift: float = 0.0, flux_scale: float = 1e-3, seed: int = 0, draws: int = 20_000):
        rng = np.random.default_rng(seed)
        self.tmp = Path(tempfile.mkdtemp())
        self.run, e = self.tmp / "run", self.tmp / "e"
        self.run.mkdir()
        e.mkdir()
        self.v0 = 1e-39 * np.linspace(1, 3, 16)
        self.wflux = rng.uniform(0.5, 1.5, 100)
        lis = {g: [] for g in ("e_central", "e_replicas", "e_universes", "e_ladder_unfolds", "e_f0b_closures")}
        sig = 0.01 * self.v0

        def e_write(path, cells, meta, group, extra=None):
            np.savez(path, xsec_flat=xsec_for(cells), meta=json.dumps({**E_META, **meta}), **(extra or {}))
            lis[group].append({"path": str(path), "pin": G.sha256(path)})

        def ibu_write(name, cells, meta=None, extra=None):
            F = np.tile(cells, (len(KS), 1))
            G.ibu1.write(self.run / f"{name}.npz", {"ks": np.array(KS), "F_fold": F, "F_sub": F * 1.001, **(extra or {})},
                         {"unit": name, "origin": G.unit_origin(CFG), "environment": UNIT_ENV, **(meta or {})})

        inp = {"input_npz_sha256": CFG["inputs"]["of_inputs_5d_sha256"], "bkg_dump_sha256": CFG["inputs"]["bkg_dump_sha256"]}
        e_write(e / "data_b-_j-.npz", self.v0, {"schema": "s5p-numerics/1", "bootstrap_seed": None, **inp}, "e_central")
        self.x_ibu = self.v0 * (1 + shift)
        ibu_write("central", self.x_ibu)
        ibu_write("universe_CV", self.x_ibu)
        for b in range(1, 51):
            eb = self.v0 + sig * rng.standard_normal(16)
            e_write(e / f"data_b{b}_j{100 + b}.npz", eb, {"schema": "s5p-numerics/1", "bootstrap_seed": b,
                                                          "jitter_seed": 100 + b, "coords": "float64", **inp}, "e_replicas")
            ibu_write(f"replica_b{b}", eb + sig * rng.standard_normal(16),
                      {"bootstrap_seed": b, "jitter_seed": 100 + b, "g_draw": {"pass": True}})
        for band, n in self.BANDS.items():
            for i in range(n):
                det = band in LIB.s1a.DETECTOR_BANDS
                ws = {k: f"{band}{i}{k}" for k in ("wt", "wr", "bkgw", "denom_nd" if det else "tdw")}
                um = {"schema": "s5p-universe/1", "universe": f"{band}:{i}", "bank_weight_sha256": ws, "bank": "B",
                      "alignment": {"sentinel_rows": 2801}, **inp}
                if band == "Flux":
                    um.update(flux_universe_file="f.root", universe_info={"flux_ratio_mean": 1.0})
                scale = flux_scale if band == "Flux" else 1e-3
                eu = self.v0 * (1 + scale * rng.standard_normal(16))
                e_write(e / f"S1_{band}_{i}.npz", eu, um, "e_universes")
                ibu_write(f"universe_{band}_{i}", eu + 0.2 * scale * self.v0 * rng.standard_normal(16),
                          {"universe": f"{band}:{i}", "weight_sha256": ws})
        for v in CFG["vertices"]:
            cells = self.v0 * (1 + 0.02 * rng.standard_normal(16))
            e_write(e / f"L-5D-PV_e_{v}.npz", cells, {}, "e_ladder_unfolds")
            ibu_write(f"vertex_{v}", cells * (1 + 0.001 * rng.standard_normal(16)))
        for name, product in CFG["closures"].items():
            truth = self.v0 * 1.1
            e_write(e / f"{product}.npz", truth * (1 + 0.004 * np.sign(rng.standard_normal(16))), {}, "e_f0b_closures",
                    {"xtrue_flat": xsec_for(truth)})
            ibu_write(f"closure_{name}", truth * (1 + 0.002 * np.sign(rng.standard_normal(16))), extra={"X_true": truth})
        np.savez(self.tmp / "assembly.npz", f=U @ xsec_for(self.v0))
        listing = self.tmp / "listing.json"
        listing.write_text(json.dumps({"files": lis}))
        self.replay = self.tmp / "replay.json"
        self.replay.write_text(json.dumps(replay_record()))
        self.cfg = cfg_with(listing__path=str(listing),
                            assembly={"path": str(self.tmp / "assembly.npz"), "sha256": G.sha256(self.tmp / "assembly.npz")},
                            replay={"path": str(self.replay), "sha256": G.sha256(self.replay)})
        self.cfg["readings"]["bars"].update(draws=draws, batch=2000)
        self.out = self.tmp / "out"
        # the declared inputs a run on the cluster finds on pscratch: read only as staged O_NOATIME copies
        self.protected = (e, self.tmp / "assembly.npz")
        self.n_staged = 0

    def staged(self) -> G.Staged:
        self.n_staged += 1
        return G.Staged(self.out / f"inputs-{self.n_staged}")

    def bars(self):
        with G.read_guards(self.protected, (G.REPO, self.run, self.out), root=False):
            return R.bars(LIB, self.cfg, self.run, self.out / "bars.json", U, self.wflux, self.staged())

    def read(self, sha=None, name="readout.json"):
        p = self.out / "bars.json"
        with G.read_guards(self.protected, (G.REPO, self.run, self.out), root=False):
            return R.read(LIB, self.cfg, self.run, p, sha or G.sha256(p), self.out / name, U, self.wflux,
                          self.staged())

    def close(self):
        shutil.rmtree(self.tmp)


class Readings(unittest.TestCase):
    def test_the_bars_are_ts_simulated_null_not_chi2(self):
        """Stat-dominated: T's null is Hotelling's, (49*16/34) F(16, 34), whose 0.95 point is about 45, far above
        chi2_16's 26.30; the self-check holds."""
        fx = Fixture(flux_scale=1e-6)
        try:
            rec = fx.bars()
            self.assertTrue(rec["self_check"]["pass"])
            law = R.hotelling_quantiles([0.95, 0.997], 50, 16)
            self.assertGreater(rec["bars"][0], 35.0)
            self.assertLess(abs(rec["bars"][0] / law[0] - 1), 0.08)
            self.assertGreater(rec["bars"][1], rec["bars"][0])
        finally:
            fx.close()

    def test_the_flux_block_is_resampled(self):
        fx = Fixture(flux_scale=0.05, draws=40_000)
        try:
            rec = fx.bars()
            p = R.Paired(LIB, fx.cfg, fx.run, U, fx.staged())
            dR, _ = p.replica_deltas()
            dU, _ = p.universe_deltas()
            cs = np.cov(dR, rowvar=False, ddof=1)
            cf, cx = R.universe_blocks(LIB, dU, fx.wflux)
            b = fx.cfg["readings"]["bars"]
            fixed = R.null_t(cs, cf, fx.wflux, cx, 50, b["draws"], b["seed"], b["batch"], 0.014, resample_flux=False)
            self.assertGreater(rec["bars"][1], 1.03 * float(np.quantile(fixed, 0.997)))
        finally:
            fx.close()

    def test_the_bars_never_read_the_central_difference(self):
        fx = Fixture(flux_scale=1e-3)
        try:
            a = fx.bars()
            (fx.out / "bars.json").unlink()
            arrays, meta = R.load(fx.run / "central.npz")
            (fx.run / "central.npz").unlink()
            G.ibu1.write(fx.run / "central.npz", {**arrays, "F_fold": arrays["F_fold"] * 1.5}, meta)
            b = fx.bars()
            self.assertEqual(a["bars"], b["bars"])
            self.assertEqual(a["sensitivity_stat_only_null"], b["sensitivity_stat_only_null"])
        finally:
            fx.close()

    def test_a_failed_self_check_writes_no_bars(self):
        fx = Fixture()
        try:
            real = R.hotelling_quantiles
            with mock.patch.object(R, "hotelling_quantiles", lambda qs, n, p: [1.3 * v for v in real(qs, n, p)]):
                with self.assertRaises(R.Refused):
                    fx.bars()
            self.assertFalse((fx.out / "bars.json").exists())
        finally:
            fx.close()

    def test_the_order_guard_and_the_bars_identity(self):
        fx = Fixture()
        try:
            fx.bars()
            rec = fx.read()
            self.assertTrue(rec["controls_pass"], rec["controls"])
            with self.assertRaises(R.Refused):  # the readout exists: no new bars beside it
                fx.bars()
            (fx.out / "readout.json").unlink()
            with self.assertRaises(R.Refused):
                fx.read(sha="0" * 64)
            arrays, meta = R.load(fx.run / "replica_b3.npz")
            (fx.run / "replica_b3.npz").unlink()
            G.ibu1.write(fx.run / "replica_b3.npz", {**arrays, "F_fold": arrays["F_fold"] * 1.01}, meta)
            with self.assertRaises(R.Refused):  # the bars came from other products
                fx.read()
        finally:
            fx.close()

    def test_a_reading_has_one_name_and_is_never_replaced(self):
        fx = Fixture()
        try:
            fx.bars()
            with self.assertRaises(R.Refused):
                fx.read(name="readout2.json")
            self.assertFalse((fx.out / "readout2.json").exists())
            fx.read()
            before = (fx.out / "readout.json").read_bytes()
            with self.assertRaises(R.Refused):
                fx.read()
            self.assertEqual((fx.out / "readout.json").read_bytes(), before)
        finally:
            fx.close()

    def test_the_null_with_large_fixed_bands_is_the_direct_simulations(self):
        """Every replica and flux vector drawn, numpy.cov and S1's mat_cov: no shortcut of null_t. The fixed bands are
        large, so leaving them out of Delta* or of C* moves the quantiles by far more than the tolerance."""
        rng = np.random.default_rng(31)
        p, n, m = 3, 20, 20_000
        cs = np.array([[1.0, 0.3, 0.0], [0.3, 0.8, -0.2], [0.0, -0.2, 0.5]])
        cf, cx = 0.5 * np.eye(p) + 0.2, 4.0 * np.diag([1.0, 2.0, 0.5]) + 0.5
        w, norm = rng.uniform(0.5, 1.5, 12), 0.05
        rs, rf, rt = (np.linalg.cholesky(c) for c in (cs, cf, cs + cf + cx))
        want = np.empty(m)
        for i in range(m):
            d = rt @ rng.standard_normal(p)
            C = np.cov(rng.standard_normal((n, p)) @ rs.T, rowvar=False, ddof=1) + cx + norm ** 2 * np.outer(d, d)
            C = C + LIB.s1a.mat_cov(rng.standard_normal((w.size, p)) @ rf.T, w)
            want[i] = d @ np.linalg.solve(C, d)
        got = R.null_t(cs, cf, w, cx, n, 200_000, 17, 4000, norm)
        for q in (0.5, 0.95):
            with self.subTest(q=q):
                self.assertLess(abs(np.quantile(got, q) / np.quantile(want, q) - 1), 0.05)

    def test_r3s_sigma_is_the_sum_of_its_blocks_by_hand(self):
        rng = np.random.default_rng(8)
        x0 = np.linspace(1, 3, 16)
        reps = x0 + 0.02 * rng.standard_normal((30, 16))
        univ = {LIB.s1a.FLUX: x0 * (1 + 0.03 * rng.standard_normal((100, 16))), "MaRES": x0 * (1 + 0.04 * rng.standard_normal((2, 16))),
                "LowQ2": x0 * (1 + 0.05 * rng.standard_normal((2, 16)))}
        wf = rng.uniform(0.5, 1.5, 100)
        vert = x0 * (1 + 0.06 * rng.standard_normal((3, 16)))
        blocks = [((reps - reps.mean(axis=0)) ** 2).sum(axis=0) / 29]  # statistics
        for band, X in univ.items():
            v = wf if band == LIB.s1a.FLUX else np.ones(len(X))
            blocks.append((v[:, None] * (X - (v[:, None] * X).sum(axis=0) / v.sum()) ** 2).sum(axis=0) / v.sum())
        blocks += [(0.014 * x0) ** 2, ((vert - x0) ** 2).sum(axis=0)]  # normalisation; the three model unfolds
        got = R.block_sigma(LIB, x0, reps, univ, wf, vert, 0.014)
        np.testing.assert_allclose(got ** 2, sum(blocks), rtol=1e-12)
        for i, b in enumerate(blocks):  # each block is large enough to be missed
            self.assertGreater(float(np.max(b / sum(blocks))), 1e-3, i)

    def test_the_limits_need_every_unit_from_one_environment(self):
        fx = Fixture()

        def put(name, meta_over):
            arrays, meta = R.load(fx.run / f"{name}.npz")
            (fx.run / f"{name}.npz").unlink()
            G.ibu1.write(fx.run / f"{name}.npz", arrays, {**meta, **meta_over})
        try:
            for name, k in (("replica_b7", "numpy"), ("vertex_nuwro", "scipy"), ("central", "python_version")):
                put(name, {"environment": {**UNIT_ENV, k: "0.0"}})
                with self.subTest(name=name, k=k), self.assertRaises(R.Refused):
                    fx.bars()
                put(name, {"environment": UNIT_ENV})
            fx.cfg["unit_environment"]["python_version"] = "3.0"  # all alike, but not the declared Python
            with self.assertRaises(R.Refused):
                fx.bars()
            fx.cfg["unit_environment"]["python_version"] = UNIT_ENV["python_version"]
            put("vertex_gibuu", {"origin": {**G.unit_origin(CFG), "settings_sha256": "0" * 64}})
            with self.assertRaises(R.Refused):  # a unit that only the read uses
                fx.bars()
            put("vertex_gibuu", {"origin": G.unit_origin(CFG)})
            (fx.run / "vertex_gibuu.npz").rename(fx.run / "away.npz")
            with self.assertRaises(R.Refused):
                fx.bars()
            (fx.run / "away.npz").rename(fx.run / "vertex_gibuu.npz")
            self.assertFalse((fx.out / "bars.json").exists())
            self.assertEqual(fx.bars()["units_environment"], {"units": 2 + 50 + 106 + 3 + 2, **UNIT_ENV})
        finally:
            fx.close()

    def test_bars_from_another_reader_or_config_are_refused(self):
        fx = Fixture()
        try:
            fx.bars()
            p = fx.out / "bars.json"
            good = json.loads(p.read_text())
            for key in ("reader_sha256", "config_sha256"):
                with self.subTest(key=key):
                    p.write_text(json.dumps({**good, key: "0" * 64}))
                    with self.assertRaises(R.Refused):
                        fx.read(sha=G.sha256(p))
                    self.assertFalse((fx.out / "readout.json").exists())
            p.write_text(json.dumps(good))
            self.assertIn("R1", fx.read(sha=G.sha256(p)))  # silent on a match
        finally:
            fx.close()

    def test_the_batch_weighted_covariance_is_s1s_mat_cov(self):
        rng = np.random.default_rng(9)
        Y = rng.standard_normal((5, 100, 16))
        w = rng.uniform(0.5, 1.5, 100)
        got = R.weighted_cov_batch(Y, w)
        for m in range(5):
            np.testing.assert_allclose(got[m], LIB.s1a.mat_cov(Y[m], w), rtol=1e-12, atol=1e-15)

    def test_r1_reads_agree_on_no_difference_and_differ_on_a_large_one(self):
        for shift, want in ((0.0, "agree"), (0.2, "differ")):
            fx = Fixture(shift=shift)
            try:
                fx.bars()
                rec = fx.read()
                with self.subTest(shift=shift):
                    self.assertEqual(rec["R1"]["reading"], want)
                    self.assertTrue(rec["controls_pass"], rec["controls"])
                    beside = rec["printed_beside_R1"]
                    self.assertAlmostEqual(beside["chi2_bars"][0], 26.2962, places=3)
                    np.testing.assert_allclose(beside["hartlap"]["F_bars"], [29.39, 46.09], rtol=2e-3)
                    self.assertEqual(len(beside["pulls"]), 16)
                    self.assertIn("leans toward 'agree'", beside["stated_direction"])
            finally:
                fx.close()

    def test_r1_is_not_formed_on_a_singular_covariance(self):
        C = np.eye(16)
        C[0, 0] = 0.0
        self.assertFalse(R.formed(C, 1e10)["pass"])
        C[0, 0] = 1e-11
        self.assertFalse(R.formed(C, 1e10)["pass"])
        self.assertTrue(R.formed(np.eye(16), 1e10)["pass"])

    def test_the_reading_words_at_their_bars(self):
        self.assertEqual(R.classify_r1(10.0, 10.0, 20.0), "agree")
        self.assertEqual(R.classify_r1(10.0 + 1e-9, 10.0, 20.0), "marginal")
        self.assertEqual(R.classify_r1(20.0, 10.0, 20.0), "marginal")
        self.assertEqual(R.classify_r1(20.0 + 1e-9, 10.0, 20.0), "differ")
        self.assertEqual(R.classify_r2(0.5, (0.5, 2.0)), "within")
        self.assertEqual(R.classify_r2(2.0, (0.5, 2.0)), "within")
        self.assertEqual(R.classify_r2(0.4999, (0.5, 2.0)), "IBU better")
        self.assertEqual(R.classify_r2(2.0001, (0.5, 2.0)), "IBU worse")

    def test_r2_and_r3_on_hand_set_products(self):
        fx = Fixture()
        try:
            fx.bars()
            rec = fx.read()
            for name in CFG["closures"]:
                r2 = rec["R2"][name]
                self.assertAlmostEqual(r2["median_abs_residual_ibu"], 0.002, places=12)
                self.assertAlmostEqual(r2["median_abs_residual_e"], 0.004, places=12)
                self.assertEqual(r2["reading"], "within")
                self.assertLess(r2["truths_agree_rel"], 1e-13)
            self.assertEqual(len(rec["R3"]["sigma_ibu_over_e"]), 16)
            self.assertGreater(rec["R3"]["median"], 0)
        finally:
            fx.close()


class Controls(unittest.TestCase):
    def tamper(self, fx, name, key, factor):
        arrays, meta = R.load(fx.run / f"{name}.npz") if not name.startswith("/") else R.load(Path(name))
        path = fx.run / f"{name}.npz" if not name.startswith("/") else Path(name)
        path.unlink()
        G.ibu1.write(path, {**arrays, key: arrays[key] * factor}, meta)

    def bars_unchecked(self, fx):
        """Limits as if G-draw and G-pair had passed, so the read's own controls are reached."""
        with mock.patch.object(R, "g_draw", lambda m: {"pass": True}), mock.patch.object(R, "g_pair", lambda *a: {"pass": True}):
            fx.bars()

    def control(self, fx, name):
        if name in ("G-draw", "G-pair"):  # these two stop the limits step already
            with self.assertRaisesRegex(R.Refused, name):
                fx.bars()
            self.assertFalse((fx.out / "bars.json").exists())
        self.bars_unchecked(fx)
        rec = fx.read()
        if not rec["controls"][name]["pass"]:  # §3.3: a failed control stops the run, with no reading written
            self.assertTrue(rec.get("stopped"))
            self.assertIn(name, rec["stopped_by"])
            self.assertFalse((fx.out / "readout.json").exists())
            self.assertTrue((fx.out / "STOP.json").exists())
        return rec["controls"][name]

    def test_a_failed_control_stops_the_run_with_no_readings(self):
        fx = Fixture()
        try:
            arrays, meta = R.load(fx.run / "replica_b2.npz")
            (fx.run / "replica_b2.npz").unlink()
            G.ibu1.write(fx.run / "replica_b2.npz", arrays, {**meta, "g_draw": {"pass": False}})
            self.bars_unchecked(fx)
            rec = fx.read()
            self.assertEqual(rec["stopped_by"], ["G-draw"])
            self.assertNotIn("R1", rec)
            self.assertFalse((fx.out / "readout.json").exists())
            stop = json.loads((fx.out / "STOP.json").read_text())
            self.assertEqual(stop["stopped_by"], ["G-draw"])
            argv = ["read", "--run", str(fx.run), "--bars", str(fx.out / "bars.json"), "--bars-sha256", "0" * 64,
                    "--out", str(fx.out / "readout.json"), "--work", str(fx.tmp / "work")]
            with mock.patch.object(R, "command", lambda *a, **k: rec), mock.patch.object(G, "Lib", lambda cfg: LIB), \
                    mock.patch.object(R, "check_place", lambda cfg: None), mock.patch.object(R, "check_pushed", lambda *a: None), \
                    mock.patch.object(G, "check_verdicts", lambda cfg: None), mock.patch.object(G, "check_replay", lambda cfg: None):
                self.assertEqual(R.main(argv), 1)
            self.assertFalse((fx.tmp / "work").exists())
        finally:
            fx.close()

    def test_g_cv_fires_on_either_variant(self):
        for key in ("F_fold", "F_sub"):
            fx = Fixture()
            try:
                self.tamper(fx, "universe_CV", key, 1 + 1e-15 * 8)
                with self.subTest(key=key):
                    self.assertFalse(self.control(fx, "G-CV")["pass"])
            finally:
                fx.close()

    def test_g_ibu1_is_the_committed_replays(self):
        for over in ({"verdict": "FAIL"}, {"driver_sha256": "0" * 64}, None):
            fx = Fixture()
            try:
                if over:
                    fx.replay.write_text(json.dumps(replay_record(**over)))
                fx.cfg["replay"]["sha256"] = G.sha256(fx.replay) if over else "0" * 64
                with self.subTest(over=over):
                    self.assertFalse(self.control(fx, "G-IBU1")["pass"])
            finally:
                fx.close()

    def test_g_cells_holds_at_its_tolerance(self):
        for rel, ok in ((1e-10, False), (1e-14, True)):
            fx = Fixture()
            try:
                p = Path(fx.cfg["assembly"]["path"])
                f = np.load(p)["f"] * (1 + rel)
                np.savez(p, f=f)
                fx.cfg["assembly"]["sha256"] = G.sha256(p)
                with self.subTest(rel=rel):
                    self.assertEqual(self.control(fx, "G-cells")["pass"], ok)
            finally:
                fx.close()

    def test_g_pair_fires_on_a_pin_a_swapped_replica_and_a_universe_from_other_weights(self):
        fx = Fixture()
        try:
            e = R.central_path(fx.cfg).parent
            a, b = e / "data_b4_j104.npz", e / "data_b5_j105.npz"
            tmp = e / "swap.npz"
            a.rename(tmp)
            b.rename(a)
            tmp.rename(b)
            self.assertFalse(self.control(fx, "G-pair")["pass"])
        finally:
            fx.close()
        fx = Fixture()
        try:
            listing = json.loads(Path(fx.cfg["listing"]["path"]).read_text())
            listing["files"]["e_ladder_unfolds"][0]["pin"] = "0" * 64
            Path(fx.cfg["listing"]["path"]).write_text(json.dumps(listing))
            self.assertFalse(self.control(fx, "G-pair")["pass"])
        finally:
            fx.close()
        fx = Fixture()
        try:
            arrays, meta = R.load(fx.run / "universe_MaRES_1.npz")
            (fx.run / "universe_MaRES_1.npz").unlink()
            G.ibu1.write(fx.run / "universe_MaRES_1.npz", arrays, {**meta, "weight_sha256": {"wt": "x"}})
            self.assertFalse(self.control(fx, "G-pair")["pass"])
        finally:
            fx.close()

    def test_g_draw_fires_on_one_failed_replica(self):
        fx = Fixture()
        try:
            arrays, meta = R.load(fx.run / "replica_b9.npz")
            (fx.run / "replica_b9.npz").unlink()
            G.ibu1.write(fx.run / "replica_b9.npz", arrays, {**meta, "g_draw": {"pass": False}})
            self.assertFalse(self.control(fx, "G-draw")["pass"])
        finally:
            fx.close()


class Reads(unittest.TestCase):
    """A1 §2: O_NOATIME or a refusal; declared inputs read only as staged copies; the audit hook and the TFile guard
    fire on a plain read and stay silent on the allowed ones."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def test_o_noatime_absent_is_refused(self):
        f = self.tmp / "a.bin"
        f.write_bytes(b"x")
        with mock.patch.object(os, "O_NOATIME", 0, create=True):
            del os.O_NOATIME  # the platform has none
            with self.assertRaises(G.GateFailure):
                G.copy_noatime(f, self.tmp / "copy.bin")
        self.assertFalse((self.tmp / "copy.bin").exists())
        self.assertEqual(G.copy_noatime(f, self.tmp / "copy.bin"), G.sha256(f))

    def test_the_audit_guard_fires_on_a_plain_read_and_is_silent_otherwise(self):
        prot, ok = self.tmp / "protected", self.tmp / "allowed"
        prot.mkdir()
        ok.mkdir()
        for d in (prot, ok, self.tmp):
            np.save(d / "a.npy", np.arange(3))
        with G.read_guards((prot,), (ok,), root=False):
            for plain in (lambda: np.load(prot / "a.npy"), lambda: np.load(prot / "a.npy", mmap_mode="r"),
                          lambda: open(prot / "a.npy", "rb").close(), lambda: G.sha256(prot / "a.npy"),
                          lambda: (prot / "a.npy").read_bytes()):
                with self.assertRaises(G.GateFailure):
                    plain()
            st = G.Staged(ok / "stage")
            np.testing.assert_array_equal(np.load(st(prot / "a.npy")), np.arange(3))  # through O_NOATIME, then the copy
            (prot / "new.txt").write_text("written")  # a write is not a read
            np.load(ok / "a.npy")
            np.load(self.tmp / "a.npy")
        np.load(prot / "a.npy")  # inactive outside the block

    def test_the_tfile_guard_refuses_root_reads_outside_the_roots(self):
        """ROOT is not in this suite's environment; a stand-in module carries TFile.Open, so the guard's own logic runs."""
        opened = []
        fake = type(sys)("ROOT")
        fake.TFile = type("TFile", (), {"Open": staticmethod(lambda path, mode="READ": opened.append((path, mode)))})
        run, other = self.tmp / "run", self.tmp / "other"
        run.mkdir()
        other.mkdir()
        with mock.patch.dict(sys.modules, {"ROOT": fake}):
            with G.read_guards((), (run,), root=True):
                with self.assertRaises(G.GateFailure):
                    fake.TFile.Open(str(other / "f.root"))
                for mode in ("UPDATE", "READ_WITHOUT_GLOBALREGISTRATION", "RECREATE"):  # any mode, outside
                    with self.assertRaises(G.GateFailure):
                        fake.TFile.Open(str(other / "f.root"), mode)
                fake.TFile.Open(str(run / "f.root"))
            fake.TFile.Open(str(other / "f.root"))
        self.assertEqual([p for p, _ in opened], [str(run / "f.root"), str(other / "f.root")])

    def test_a_block_without_the_tfile_guard_refuses_a_root_import(self):
        """Without ``root`` the guard does not import ROOT, and the block fails if anything does (L2 on #806); the
        gibu1 unit's set needs no ROOT, a Flux universe's does."""
        fake = type(sys)("ROOT")
        with self.assertRaises(G.GateFailure):
            with mock.patch.dict(sys.modules):
                with G.read_guards((), (self.tmp,), root=False):
                    sys.modules["ROOT"] = fake  # as `import ROOT` inside the block would
        with mock.patch.dict(sys.modules):
            with G.read_guards((), (self.tmp,), root=False):
                pass  # silent when nothing imports ROOT
        self.assertNotIn("ROOT", sys.modules)
        self.assertFalse(G.needs_root([("gibu1",), ("central",), ("universe", "MaRES", "0")]))
        self.assertTrue(G.needs_root([("universe", "Flux", "3")]))
        self.assertIs(G.environment()["root_loaded"], False)

    def test_a_staging_directory_is_new(self):
        G.Staged(self.tmp / "s")
        with self.assertRaises(G.GateFailure):
            G.Staged(self.tmp / "s")

    def test_the_reader_stages_its_declared_set_and_the_digest_is_unchanged(self):
        fx = Fixture()
        try:
            st = G.Staged(fx.out / "inputs-x")
            paired = R.Paired(LIB, fx.cfg, fx.run, U, st)
            old = hashlib.sha256()  # Paired.digest as bound at M: every file hashed in place
            for b in paired.bs:
                for p in (fx.run / f"replica_b{b}.npz", paired.replica_paths[b]):
                    old.update(G.sha256(p).encode())
            for t in paired.tags:
                b, i = t.split(":")
                for p in (fx.run / f"universe_{b}_{i}.npz", paired.universe_paths[t]):
                    old.update(G.sha256(p).encode())
            self.assertEqual(paired.digest(), old.hexdigest())
            fx.bars()
            rec = fx.read()
            self.assertTrue(rec["controls_pass"], rec["controls"])
            declared = {f["path"] for g in R.listed(fx.cfg).values() for f in g.values()} | {fx.cfg["assembly"]["path"]}
            self.assertEqual(rec["staged_sha256"], {p: G.sha256(Path(p)) for p in declared})  # every declared file, only those
        finally:
            fx.close()

    def test_the_units_load_the_staged_inputs(self):
        """run_units hands ibu1.load_inputs (which checks the pins and loads) the O_NOATIME copies, never the
        originals; under the guard a plain read of an original would raise."""
        src = self.tmp / "src"
        src.mkdir()
        (src / "in.npz").write_bytes(b"npz bytes")
        (src / "bkg.npz").write_bytes(b"bkg bytes")
        cfg = cfg_with(inputs__of_inputs_5d=str(src / "in.npz"), inputs__bkg_dump=str(src / "bkg.npz"), class_verdicts={})
        with mock.patch.object(G.ibu1, "load_inputs", lambda *a: self.fail("opened an input without a replay")):
            open_pin = {**cfg, "replay": {**cfg["replay"], "sha256": None}}
            self.assertEqual(G.run_units(open_pin, [("central",)], self.tmp / "out", None), G.RC_GATE)  # no replay is pinned
        rec = self.tmp / "replay.json"
        rec.write_text(json.dumps(replay_record()))
        cfg["replay"] = {"path": str(rec), "sha256": G.sha256(rec)}
        got = []

        def load_inputs(prod, icfg, npz, bkg):
            self.assertEqual(icfg["inputs"]["of_inputs_5d_sha256"], V2["inputs"]["of_inputs_5d_sha256"])
            self.assertEqual(icfg["inputs"]["bkg_dump_sha256"], V2["inputs"]["bkg_dump_sha256"])
            got.append((Path(npz), Path(bkg), npz.read_bytes(), bkg.read_bytes()))
            return INPUTS, BKG
        st = G.Staged(self.tmp / "stage")
        with mock.patch.object(G.ibu1, "load_inputs", load_inputs), \
                G.read_guards((src,), (G.REPO, self.tmp / "out", self.tmp / "stage"), root=False):
            self.assertEqual(G.run_units(cfg, [("central",)], self.tmp / "out", st), 0)
        (npz, bkg, nb, bb), = got
        self.assertTrue(G.under(npz, st.root.resolve()) and G.under(bkg, st.root.resolve()))
        self.assertEqual((nb, bb), (b"npz bytes", b"bkg bytes"))
        self.assertEqual(set(st.sha), {p for _, p in G.unit_reads(LIB, cfg, [("central",)])})
        self.assertTrue((self.tmp / "out" / "central.npz").exists())

    def test_the_constraint_is_read_as_a_copy(self):
        fx = Fixture()
        try:
            c = fx.tmp / "constraint.txt"
            c.write_text("".join(f"Flux {i} {float(w)!r}\n" for i, w in enumerate(fx.wflux)) + "Other 0 1.0\n")
            fx.cfg["flux_constraint"] = str(c)
            a = type("A", (), {"cmd": "bars", "run": fx.run, "out": fx.out / "bars.json"})
            with mock.patch.object(LIB.s1a, "CONSTRAINT_SHA256", G.sha256(c)), \
                    G.read_guards((*fx.protected, c), (G.REPO, fx.run, fx.out), root=False):
                rec = R.command(LIB, fx.cfg, a, G.Staged(fx.out / "inputs-cmd"))
            self.assertIn(str(c), rec["staged_sha256"])
            self.assertEqual(rec["flux_universes"], 100)
        finally:
            fx.close()


# ============================================================================== version 2 (REF-G1-139)


class Completeness(unittest.TestCase):
    """KNOWN_ISSUES 113 on IBU's side: a replica's completeness is the central's; its prior, response and shares are not."""

    def spied(self, exp, half):
        """(completeness truth handed to the extraction, the half's own truth per fine cell, F_fold)."""
        seen, real = [], G.ibu1.extract

        def spy(world, unf, c_fine):
            seen.append(np.array(c_fine))
            return real(world, unf, c_fine)
        with mock.patch.object(G.ibu1, "extract", spy):
            F, _ = G.unfold_experiment(RUN.gw, half, exp, KS)
        ok = RUN.gw.tflat >= 0
        own = np.bincount(RUN.gw.tflat[ok], weights=half.w_truth[ok], minlength=RUN.gw.n_fine)
        self.assertEqual(len(seen), 2 * len(KS))
        for c in seen[1:]:
            np.testing.assert_array_equal(c, seen[0])
        return seen[0], own, F["F_fold"]

    def setUp(self):
        self.central = G.full_half(RUN.n, INPUTS["w_truth"], INPUTS["w_reco"])
        self.rep = G.replica_experiment(LIB, INPUTS, BKG, RUN.base_cells, 7, 100)
        self.half = G.full_half(RUN.n, self.rep["w_truth"], self.rep["w_reco"])

    def test_a_replicas_completeness_is_the_centrals(self):
        c0, own0, _ = self.spied(LIB.s5n.build_data(INPUTS, BKG), self.central)
        c, own, F = self.spied(self.rep, self.half)
        np.testing.assert_array_equal(c0, own0)
        np.testing.assert_array_equal(c, c0)
        self.assertFalse(np.array_equal(own, c0))
        old = G.ibu1.unfold_ibu(RUN.gw, self.half, *G.ibu1.n_variants(RUN.gw, self.rep)["fold"], KS)["F"]  # as at 135
        self.assertGreater(float(np.nanmax(np.abs(old / np.where(F > 0, F, np.nan) - 1))), 1e-4)

    def test_the_replica_is_unfold_ibu_times_the_ratio_of_the_two_completenesses(self):
        """By hand, on fine cells: xsec = yield / completeness, so the change is own / central in each fine cell."""
        captured = []
        real = G.ibu1.extract
        with mock.patch.object(G.ibu1, "extract", lambda w, unf, c: captured.append(np.array(unf)) or real(w, unf, c)):
            F, _ = G.unfold_experiment(RUN.gw, self.half, self.rep, KS)
        ok = RUN.gw.tflat >= 0
        c = np.bincount(RUN.gw.tflat[ok], weights=INPUTS["w_truth"][ok], minlength=RUN.gw.n_fine)
        dn = np.asarray(INPUTS["denom_nd"], float)
        comp = np.divide(c.reshape(dn.shape), dn, out=np.zeros(dn.shape), where=dn > 0)
        xs, _ = LIB.prod.xsec_nd.extract_cross_section_nd(captured[4].reshape(dn.shape), comp, INPUTS["flux"],
                                                          float(INPUTS["data_pot"]), float(INPUTS["n_nucleons"]), INPUTS["edges"])
        np.testing.assert_array_equal(F["F_fold"][4], U @ xs.ravel())

    def test_a_replica_without_its_central_weights_is_refused(self):
        bad = {k: v for k, v in self.rep.items() if k != LIB.s5c.COMP_KEY}
        with self.assertRaises((RuntimeError, G.GateFailure)):
            G.unfold_experiment(RUN.gw, self.half, bad, KS)
        copied = {**bad, "w_truth": np.array(INPUTS["w_truth"])}  # the central's truth beside a resampled half
        with self.assertRaises(G.GateFailure):
            G.unfold_experiment(RUN.gw, self.half, copied, KS)

    def test_g_draw_compares_the_completeness_weights(self):
        good = G.g_draw(LIB, INPUTS, BKG, 7, 100, self.rep)
        self.assertTrue(good["checks"]["completeness_weights"])
        for w in (None, np.array(self.rep["w_truth"])):
            bad = {**self.rep, LIB.s5c.COMP_KEY: w}
            r = G.g_draw(LIB, INPUTS, BKG, 7, 100, bad)
            self.assertEqual((r["pass"], r["checks"]["completeness_weights"]), (False, False))


class Wishart(unittest.TestCase):
    def test_its_moments_are_those_of_a_sample_covariance(self):
        """E C = S, var C_ij = (S_ij^2 + S_ii S_jj) / (n - 1), and E log det from the chi2 law; n is small so that a
        wrong number of degrees of freedom shows."""
        from scipy.special import digamma
        S = np.array([[2.0, 0.6, -0.3], [0.6, 1.0, 0.2], [-0.3, 0.2, 0.5]])
        n, m = 8, 400_000
        C = R.wishart_cov(np.random.default_rng(3), R.psd_root(S), m, n)
        d = np.sqrt(np.diag(S))
        np.testing.assert_allclose(C.mean(axis=0) / np.outer(d, d), S / np.outer(d, d), atol=0.005)
        var = (S ** 2 + np.outer(np.diag(S), np.diag(S))) / (n - 1)
        np.testing.assert_allclose(C.var(axis=0) / var, 1, atol=0.02)
        want = np.log(np.linalg.det(S)) + sum(digamma((n - 1 - i) / 2) + np.log(2 / (n - 1)) for i in range(3))
        self.assertAlmostEqual(float(np.linalg.slogdet(C)[1].mean()), want, delta=0.01)
        np.testing.assert_array_equal(C, np.swapaxes(C, 1, 2))

    def test_the_declared_replicas_pass_the_f_law_and_too_few_are_refused(self):
        A = np.random.default_rng(1).standard_normal((16, 40))
        c = self_c = A @ A.T / 40
        self.assertTrue(R.self_check(self_c, 2000, 200_000, 20261105, 4000, [0.95, 0.997], 4.0)["pass"])
        self.assertIn("(2000-1)*16/(2000-16) F(16, 1984)", R.self_check(c, 2000, 4000, 1, 4000, [0.95], 9.0)["law"])
        with self.assertRaises(R.Refused):
            R.wishart_cov(np.random.default_rng(0), np.eye(16), 2, 16)


class Gates(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def test_version_2_waits_for_the_replay_made_with_this_code(self):
        p = self.tmp / "replay.json"

        def cfg(**over):
            p.write_text(json.dumps(replay_record(**over)))
            return cfg_with(replay={"path": str(p), "sha256": G.sha256(p)})
        self.assertEqual(G.check_replay(cfg())["sha256"], G.sha256(p))
        self.assertIsNone(G.check_replay(CFG135))
        bad_code = {**CFG["code_sha256"], **CFG["ibu1_code_repinned"], "nd-unfolding/s5c_pseudo.py": "0" * 64}
        for over in ({"verdict": "FAIL"}, {"schema": "x"}, {"driver_sha256": "0" * 64}, {"code_sha256": bad_code},
                     {"config_sha256": V2["_sha256"]}, {"config_sha256": None}, {"reader_sha256": "0" * 64},
                     {"gibu1": {"made": False, "why": "x"}}, {"gibu1": {"made": True, "pass": False}}, {"gibu1": None}):
            with self.subTest(over=over), self.assertRaises(G.GateFailure):
                G.check_replay(cfg(**over))
        c = cfg()
        for pin in ({"sha256": None}, {"sha256": "0" * 64}, {"path": str(self.tmp / "none.json")}):
            with self.subTest(pin=pin), self.assertRaises(G.GateFailure):
                G.check_replay({**c, "replay": {**c["replay"], **pin}})

    def test_an_open_or_changed_class_verdict_refuses(self):
        for name in ("central", "setA", "universes"):
            G.check_verdicts({"class_verdicts": {name: V2["class_verdicts"][name]}})
        v = V2["class_verdicts"]["setA"]
        for pin in ({**v, "sha256": None}, {**v, "sha256": "0" * 64}):
            with self.assertRaises(G.GateFailure):
                G.check_verdicts({"class_verdicts": {"setA": pin}})

    def test_a_class_report_that_says_fail_refuses(self):
        p = self.tmp / "report.json"

        def check(rec, fields):
            p.write_text(json.dumps(rec))
            G.check_verdicts({"class_verdicts": {"x": {"path": str(p), "sha256": G.sha256(p), "pass": fields}}})
        both = ["C-COMPLETE.pass", "C-REPEAT.pass"]
        check({"C-COMPLETE": {"pass": True}, "C-REPEAT": {"pass": True}}, both)
        check({"pass": True}, ["pass"])
        for rec, fields in (({"C-COMPLETE": {"pass": True}, "C-REPEAT": {"pass": False}}, both), ({"C-COMPLETE": {"pass": True}}, both),
                            ({"pass": False}, ["pass"]), ({"pass": "true"}, ["pass"]), ({"pass": True}, [])):
            with self.subTest(rec=rec, fields=fields), self.assertRaises(G.GateFailure):
                check(rec, fields)

    def test_the_model_unfolds_are_the_ones_their_class_report_judged(self):
        self.assertEqual(V2["class_verdicts"]["model_unfolds"]["manifest"]["group"], "e_ladder_unfolds")
        files = json.loads((G.REPO / V2["listing"]["path"]).read_text())["files"]["e_ladder_unfolds"]
        self.assertEqual({Path(f["path"]).name for f in files}, {f"L-5D-PV_e_{v}.npz" for v in V2["vertices"]})
        rep, man = self.tmp / "report.json", self.tmp / "class-manifest.tsv"
        rep.write_text(json.dumps({"pass": True}))
        rows = [(Path(f["path"]).name, "r" * 64, f["pin"]) for f in files]

        def check(rows, **over):
            man.write_text("# ensemble-class-manifest/2\n" + "".join("\t".join(r) + "\n" for r in [("member", "reference_sha256", "product_sha256"), *rows]))
            pin = {"path": str(man), "sha256": G.sha256(man), "group": "e_ladder_unfolds", **over}
            G.check_verdicts({"listing": V2["listing"], "class_verdicts": {"model_unfolds": {
                "path": str(rep), "sha256": G.sha256(rep), "pass": ["pass"], "manifest": pin}}})
        check(rows)
        swapped = [(rows[0][0], "r" * 64, rows[1][2]), *rows[1:]]
        for bad, over in ((swapped, {}), (rows[1:], {}), ([*rows, rows[0]], {}), (rows, {"sha256": None}), (rows, {"sha256": "0" * 64}),
                          (rows, {"group": "none"})):
            with self.subTest(n=len(bad), over=over), self.assertRaises(G.GateFailure):
                check(bad, **over)

    def test_the_committed_configurations(self):
        """The two read the same code; each one's inputs are its own; the declared numbers are there."""
        for k in ("code_sha256", "ibu1_code_repinned", "definition", "iterations", "background", "reader_environment"):
            self.assertEqual(V2[k], CFG135[k], k)
        self.assertEqual({k: G.sha256(G.REPO / k) for k in {**V2["code_sha256"], **V2["ibu1_code_repinned"]}},
                         {**V2["code_sha256"], **V2["ibu1_code_repinned"]})
        for k in ("of_inputs_5d_sha256", "bkg_dump_sha256"):
            self.assertNotEqual(V2["inputs"][k], CFG135["inputs"][k])
        self.assertTrue(V2["inputs"]["bkg_dump_sha256"].startswith("d1ea28f5"))
        self.assertEqual((V2["replicas"], V2["iterations"]["primary"], V2["background"]["primary"]),
                         ({"first": 1, "last": 2000, "jitter_offset": 100}, 5, "fold"))
        self.assertEqual((V2["readings"]["bars"]["draws"], V2["readings"]["bars"]["seed"]), (1_000_000, 20261104))
        self.assertEqual(CFG135["replay_reference"]["atol"], 1e-12)
        for c in (V2, CFG135):
            self.assertEqual(G.sha256(G.REPO / c["declaration"]), c["declaration_sha256"])
            self.assertEqual(G.sha256(G.REPO / c["listing"]["path"]), c["listing"]["sha256"])
        prep = (G.REPO / V2["ratios"]["note"]).read_text()
        for name, sha in V2["ratios"]["sha256"].items():
            self.assertIn(f"{sha}  ./ratios/L-5D-PV/{name}.json", prep)
        inputs = [json.loads((G.REPO / p).read_text())["inputs"] for p in (
            "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/inputs-139-20261211/inputs-139.json",)][0]
        pins = {i["name"]: i["sha256"] for i in inputs}
        root = "/pscratch/sd/j/josephrb/"
        for path, key in (("of_inputs_5d", "of_inputs_5d_sha256"), ("bkg_dump", "bkg_dump_sha256"), ("flux_universe_file", "flux_universe_file_sha256")):
            self.assertEqual(pins[V2["inputs"][path].removeprefix(root)], V2["inputs"][key])
        self.assertEqual(pins["bank_v2/cv.npz"], V2["inputs"]["bank_cv_sha256"])

    def test_the_listing_is_what_its_sources_give(self):
        import subprocess
        tool = G.REPO / Path(V2["listing"]["path"]).parent / "make_listing_139.py"
        r = subprocess.run([sys.executable, "-I", "-B", str(tool), "--check"], capture_output=True, text=True)
        self.assertEqual((r.returncode, r.stdout.split()[:1]), (0, [V2["listing"]["sha256"]]), r.stderr)
        got = R.listed(V2)
        self.assertEqual(set(got["e_replicas"]), {f"data_b{b}_j{100 + b}.npz" for b in range(1, 2001)})
        self.assertEqual(len(got["e_universes"]), 175)
        with self.assertRaises(R.Refused):
            R.e_path(V2, "e_replicas", "data_b2001_j2101.npz")
        twice = self.tmp / "twice.json"
        twice.write_text(json.dumps({"files": {"e_replicas": [{"path": "/a/x.npz", "pin": "1"}, {"path": "/b/x.npz", "pin": "2"}]}}))
        with self.assertRaises(R.Refused):
            R.listed({"listing": {"path": str(twice)}})

    def test_the_reader_runs_in_one_place(self):
        here = R.reader_environment()
        R.check_place({"reader_environment": here})
        for k in here:
            with self.subTest(k=k), self.assertRaises(R.Refused):
                R.check_place({"reader_environment": {**here, k: "other"}})
        with mock.patch.object(R, "check_place", side_effect=R.Refused("place")), mock.patch.object(G, "Lib", lambda c: self.fail("went on")):
            self.assertEqual(R.main(["bars", "--run", "x", "--out", "y", "--work", str(self.tmp / "w")]), 4)

    def test_the_bars_must_be_committed_and_pushed_before_the_read(self):
        import subprocess

        def git(*a, cwd):
            subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t.invalid", "-c", "core.hooksPath=/dev/null", *a], cwd=cwd,
                           check=True, capture_output=True)
        remote, repo = self.tmp / "remote.git", self.tmp / "repo"
        git("init", "-q", "--bare", str(remote), cwd=self.tmp)
        git("init", "-q", "-b", "main", str(repo), cwd=self.tmp)
        git("remote", "add", "origin", str(remote), cwd=repo)
        bars = repo / "rec" / "bars.json"
        bars.parent.mkdir()
        bars.write_text("{}\n")
        sha = G.sha256(bars)

        def refused():
            with self.assertRaises(R.Refused):
                R.check_pushed(bars, sha, repo)
        (repo / "a").write_text("a")
        git("add", "a", cwd=repo)
        git("commit", "-q", "-m", "a", cwd=repo)
        git("push", "-q", "origin", "main", cwd=repo)
        refused()  # written, not committed
        git("add", "rec", cwd=repo)
        git("commit", "-q", "-m", "bars", cwd=repo)
        refused()  # committed, not pushed
        git("push", "-q", "origin", "main", cwd=repo)
        R.check_pushed(bars, sha, repo)
        for path, s in ((bars, "0" * 64), (self.tmp / "elsewhere.json", sha)):
            with self.assertRaises(R.Refused):
                R.check_pushed(path, s, repo)

    def test_the_read_stops_at_unpushed_bars_before_it_loads_anything(self):
        argv = ["read", "--run", "x", "--bars", str(self.tmp / "bars.json"), "--bars-sha256", "0" * 64,
                "--out", str(self.tmp / "readout.json"), "--work", str(self.tmp / "w")]
        with mock.patch.object(R, "check_place", lambda c: None), mock.patch.object(G, "Lib", lambda c: self.fail("went on")), \
                mock.patch.object(G, "check_verdicts", lambda c: self.fail("went on")), \
                mock.patch.object(G, "check_replay", lambda c: self.fail("went on")):
            self.assertEqual(R.main(argv), 4)

    def test_a_unit_of_another_origin_or_name_is_refused(self):
        fx = Fixture()

        def put(name, arrays, meta):
            (fx.run / f"{name}.npz").unlink()  # the writer never replaces a product
            G.ibu1.write(fx.run / f"{name}.npz", arrays, meta)
        try:
            fx.bars()
            other = {**G.unit_origin(CFG), "settings_sha256": "0" * 64}
            for name in ("replica_b7", "universe_MaRES_1"):  # the limits check too
                arrays, meta = R.load(fx.run / f"{name}.npz")
                for bad in ({"origin": other}, {"origin": {**G.unit_origin(CFG), "driver_sha256": "0" * 64}}, {"unit": "replica_b8"}):
                    put(name, arrays, {**meta, **bad})
                    with self.subTest(name=name, bad=bad), self.assertRaises(R.Refused):
                        fx.bars()
                put(name, arrays, meta)
            fx.bars()
            for name in ("central", "universe_CV", "vertex_nuwro", "closure_nuwro"):
                arrays, meta = R.load(fx.run / f"{name}.npz")
                put(name, arrays, {**meta, "origin": other})
                with self.subTest(name=name), self.assertRaises(R.Refused):
                    fx.read()
                put(name, arrays, meta)
            self.assertFalse((fx.out / "readout.json").exists())
            self.assertTrue(fx.read()["controls_pass"])
        finally:
            fx.close()

    def test_a_units_origin_changes_with_its_settings_and_not_with_a_later_pin(self):
        base = G.unit_origin(V2)
        self.assertEqual(set(G.UNIT_KEYS) - set(V2), set())
        for k in G.UNIT_KEYS:
            with self.subTest(k=k):
                self.assertNotEqual(G.unit_origin({**V2, k: "other"}), base)
        for k in ("closures", "class_verdicts", "replay", "listing", "_sha256"):
            with self.subTest(k=k):
                self.assertEqual(G.unit_origin({**V2, k: "other"}), base)

    def test_r2_is_not_made_without_the_closures_verdict(self):
        fx = Fixture()
        try:
            fx.cfg["closures"] = {}
            for name in CFG["closures"]:
                (fx.run / f"closure_{name}.npz").unlink()
            fx.bars()
            rec = fx.read()
            self.assertEqual(rec["R2"], {"made": False, "why": V2["closures_note"]})
            self.assertTrue(rec["controls_pass"], rec["controls"])
            self.assertIn("reading", rec["R1"])
        finally:
            fx.close()


class Replay(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.run, self.n = self.tmp / "run", 0
        self.run.mkdir()
        rng = np.random.default_rng(5)
        self.e = 1e-39 * np.linspace(1, 3, 16)
        self.delta = 0.1 * rng.standard_normal(16)
        np.savez(self.tmp / "data_b-_j-.npz", xsec_flat=xsec_for(self.e))
        self.x_e = U @ xsec_for(self.e)
        self.gib = {"ks": np.array(KS), "F_fold": rng.random((len(KS), 153)), "F_sub": rng.random((len(KS), 153))}
        G.ibu1.write(self.tmp / "D_N.npz", self.gib, {})
        self.readout = self.tmp / "readout.json"
        self.cfg = {**copy.deepcopy(CFG135), "gibu1_reference": {"path": str(self.tmp / "D_N.npz"), "sha256": G.sha256(self.tmp / "D_N.npz")}}
        F = np.array([self.x_e * (1 + self.delta * (1 if k == 5 else 2)) for k in KS])
        self.write("central", {"ks": np.array(KS), "F_fold": F, "F_sub": 3 * F})
        self.write("gibu1", self.gib)
        self.want((F[KS.index(5)] - self.x_e) / self.x_e)

    def write(self, name, arrays, **meta):
        (self.run / f"{name}.npz").unlink(missing_ok=True)
        G.ibu1.write(self.run / f"{name}.npz", arrays, {"unit": name, "origin": G.unit_origin(self.cfg), "config_sha256": self.cfg["_sha256"],
                                                        "driver_sha256": G.sha256(Path(G.__file__).resolve()), **meta})

    def want(self, values):
        self.readout.write_text(json.dumps({"printed_beside_R1": {"every_k_and_variant_delta_over_e": {"fold_K5": list(values)}}}))
        p = self.tmp / "data_b-_j-.npz"
        self.cfg["replay_reference"] = {**CFG135["replay_reference"], "readout": str(self.readout), "readout_sha256": G.sha256(self.readout),
                                        "e_central": str(p), "e_central_sha256": G.sha256(p)}

    def go(self):
        self.n += 1
        return R.replay(LIB, self.cfg, self.run, self.tmp / f"replay{self.n}.json", U, G.Staged(self.tmp / f"st{self.n}"))

    def test_a_replay_that_reproduces_the_record_passes_and_opens_version_2(self):
        rec = self.go()
        self.assertEqual((rec["verdict"], rec["gibu1"]), ("PASS", {"made": True, "pass": True, "arrays": {"ks": True, "F_fold": True, "F_sub": True}}))
        p = self.tmp / "replay1.json"
        self.assertEqual(json.loads(p.read_text()), json.loads(json.dumps(rec)))
        G.check_replay(cfg_with(replay={"path": str(p), "sha256": G.sha256(p)}))

    def test_the_tolerance_is_absolute_1e12(self):
        base = json.loads(self.readout.read_text())["printed_beside_R1"]["every_k_and_variant_delta_over_e"]["fold_K5"]
        for shift, verdict in ((5e-13, "PASS"), (-2e-12, "FAIL"), (2e-12, "FAIL")):
            self.want([v + (shift if i == 11 else 0) for i, v in enumerate(base)])
            with self.subTest(shift=shift):
                self.assertEqual(self.go()["verdict"], verdict)
        self.want(base[:15])
        self.assertEqual(self.go()["verdict"], "FAIL")

    def test_g_ibu1_is_bit_for_bit_on_every_array(self):
        for key in ("F_fold", "F_sub"):
            a = np.array(self.gib[key])
            a[3, 40] = np.nextafter(a[3, 40], 2)
            self.write("gibu1", {**self.gib, key: a})
            with self.subTest(key=key):
                rec = self.go()
                self.assertEqual((rec["verdict"], rec["gibu1"]["arrays"][key]), ("FAIL", False))

    def test_without_ibu1s_reference_the_replay_stands_alone_and_says_so(self):
        self.cfg["gibu1_reference"] = None
        (self.run / "gibu1.npz").unlink()
        rec = self.go()
        self.assertEqual((rec["verdict"], rec["gibu1"]["made"]), ("PASS", False))

    def test_other_products_are_refused(self):
        arrays, _ = R.load(self.run / "central.npz")
        for meta in ({"config_sha256": V2["_sha256"]}, {"driver_sha256": "0" * 64}):
            self.write("central", arrays, **meta)
            with self.subTest(meta=meta), self.assertRaises(R.Refused):
                self.go()
        self.write("central", arrays)
        (self.run / "gibu1.npz").unlink()
        with self.assertRaises(R.Refused):
            self.go()
        self.write("gibu1", self.gib)
        self.cfg["replay_reference"]["readout_sha256"] = "0" * 64
        with self.assertRaises(R.Refused):
            self.go()


def tearDownModule():
    NOATIME_SUB.stop()


if __name__ == "__main__":
    unittest.main()
