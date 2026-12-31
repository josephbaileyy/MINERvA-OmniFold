#!/usr/bin/env python3
"""ibu_cover139.py over made-up events on the measurement's own bins: OmniFold's writer, its files, the own weights, the controls and the comparisons are the real code; only
OmniFold's two training steps are replaced by a stand-in. Nothing here is a real input.

    python3 -B nd-unfolding/ibu_cover139/test_ibu_cover139.py [Class ...]"""
from __future__ import annotations

import contextlib
import hashlib
import io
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
import ibu_cover139 as C  # noqa: E402

M = C.bind139.modules()
B, L, MC, TOYS, SA = M["ll5d_b"], M["ll5d"], M["mc"], M["toys"], M["sa"]
import s5c_unfold  # noqa: E402
import s5n_pseudo  # noqa: E402
import s5p_universe  # noqa: E402
import s5p_stage1_inspect as S1  # noqa: E402

EDGES = [np.asarray(S1.FINE[a], float) for a in S1.AXES]
SHAPE = tuple(len(e) - 1 for e in EDGES)
LO, HI = np.array([0.1, 2.1, 0.05, 0.1, 0.5]), np.array([1.4, 9.0, 2.5, 1.9, 2.9])
SENTINELS, SEEDS = 12, {"g18": range(4_821_000, 4_821_002), "ar23": range(4_831_000, 4_831_002)}
ONES = {k: "1" for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS")}
SAME = tuple(f"{b}_{i}" for b in ("EtaNCEL", "MaNCEL", "NormDISCC", "NormNCRES") for i in (0, 1))         # as in the real list
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()  # noqa: E731


def quiet(f, *a, **k):
    with contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(io.StringIO()):
        return f(*a, **k), out.getvalue()


class Files:
    """Every file that a run reads, made up and consistent with one another."""

    def __init__(self, root: Path, n: int = 6000, nb: int = 900):
        self.root, rng = root, np.random.default_rng(5)
        gen = (LO + (HI - LO) * rng.random((n, 5))).astype(np.float32)
        reco = (gen * (1 + 0.08 * rng.standard_normal((n, 5)))).astype(np.float32)
        gen[:SENTINELS] = -9999.0
        pass_reco = rng.random(n) < 0.7
        pass_reco[:SENTINELS] = True
        wt = 0.05 * (1 + 0.2 * rng.random(n))
        wr = wt * (1 + 0.01 * rng.standard_normal(n))
        extra = LO + (HI - LO) * rng.random((n // 2, 5))
        td = np.vstack([np.where(gen < -9000, 1.0, gen).astype(float), extra])                      # the true events: the simulated ones first, then those of no simulated event
        self.tdw = np.concatenate([wt, np.full(n // 2, 0.05)])
        tdc = {k: td[:, i] for i, k in enumerate(("td_pt", "td_pz", "td_ea", "td_q3", "td_w"))}
        denom = s5p_universe.denominator(tdc, self.tdw, EDGES)
        flux = np.linspace(1e-4, 2e-4, SHAPE[0])
        self.npz, self.bkg = root / "events.npz", root / "bkg.npz"
        measured = reco[pass_reco][:2500]
        np.savez(self.npz, MCgen=gen, MCreco=reco, measured=measured, pass_reco=pass_reco, pass_truth=np.ones(n, bool), w_truth=wt, w_reco=wr, measured_weights=np.ones(len(measured)),
                 denom_nd=denom, flux=flux, data_pot=np.array(1e20), n_nucleons=np.array(1e30), nedges=np.array(5), **{f"edges_{i}": e for i, e in enumerate(EDGES)})
        breco = (LO + (HI - LO) * rng.random((nb, 5))).astype(np.float32)
        bw = np.full(nb, 0.04)
        np.savez(self.bkg, bkg_reco=breco, bkg_w=bw, bkg_nd=np.zeros(SHAPE), meta=json.dumps({"npz_sha256": sha(self.npz)}))
        self.bank, self.own_bank, self.det = root / "bank", root / "own-bank", root / "det"
        for d in (self.bank, self.own_bank, self.det):
            d.mkdir()
        bgen = gen.copy()
        bgen[:SENTINELS] = np.nan
        np.savez(self.bank / "cv.npz", MCgen=bgen, MCreco=reco, pass_reco=pass_reco, pass_truth=np.ones(n, bool), measured=measured, bkg_cols=breco, **tdc)
        shutil.copy(self.bank / "cv.npz", self.own_bank / "cv.npz")
        missed = ~pass_reco
        row = np.where(missed, np.arange(n), -1)
        self.map = root / "miss_map.npz"
        np.savez(self.map, truth_row=row, missed=missed)
        listed = {}
        for t in sorted(set(TOYS.s1_universes()) | {"Rvp1pi_0", "Rvp1pi_1"}):
            r = np.random.default_rng(int(hashlib.sha256(t.encode()).hexdigest()[:8], 16))
            band, d = t.rpartition("_")[0], self.bank
            u = {"wt": wt * r.uniform(0.9, 1.1, n), "wr": wr * r.uniform(0.9, 1.1, n), "bkgw": bw * r.uniform(0.9, 1.1, nb)}
            u["wt"][20 + r.integers(100)] = u["wr"][200 + r.integers(100)] = -0.02                    # some negative weights: the clipping has something to do
            if band in SA.DETECTOR_BANDS:
                d, u["denom_nd"], kind = self.det, denom, "detector"
                if t in L.GEANT_BANK_TAGS:                                                             # these lie in both folders; of the bank's only the true events' weights are read
                    np.save(self.bank / f"{t}_tdw.npy", self.tdw)
            else:
                u["tdw"] = self.tdw * r.uniform(0.98, 1.02, self.tdw.size)
                if t in SAME:
                    u["wt"][missed] = u["tdw"][row[missed]]
                kind = "same" if t in SAME else "own"
            for k, v in u.items():
                np.save(d / f"{t}_{k}.npy", v)
            if d is self.bank:
                own = np.where(missed, u["tdw"][:n], u["wt"])
                for k, v in {**u, "wt": own}.items():
                    np.save(self.own_bank / f"{t}_{k}.npy", v)
            if band != "Rvp1pi":
                listed[t] = {"kind": kind, "wt_sha256": sha(d / f"{t}_wt.npy"), "own_wt_sha256": None if kind == "detector" else sha(self.own_bank / f"{t}_wt.npy")}
        self.own = root / "own139.json"
        self.own.write_text(json.dumps({"schema": C.own139.SCHEMA, "map": {"path": str(self.map), "sha256": sha(self.map)}, "universes": listed}))
        self.receipt, self.manifest = root / "det.json", root / "manifest.txt"
        self.receipt.write_text(json.dumps({"files_sha256": {p.name: sha(p) for p in sorted(self.det.iterdir())}}))
        self.manifest.write_text("".join(f"{sha(p)}  {p}\n" for p in sorted(self.bank.iterdir())) + f"{sha(self.receipt)}  {self.receipt}\n")
        self.constraint, self.table = root / "constraint.txt", root / "flux.npz"
        self.constraint.write_text("".join(f"Flux {i} {float(w)!r}\n" for i, w in enumerate(rng.uniform(0.5, 4.0, 100))) + "Other 0 1.0\n")
        np.savez(self.table, hFluxCV=flux, hFluxUniv=flux[None] * rng.uniform(0.9, 1.1, (100, flux.size)))
        self.pins = root / "weight-pins.json"
        self.pins.write_text(json.dumps(TOYS.make_pins(self.bank, self.det, self.manifest, self.receipt)))
        self.prep = root / "prep"
        (self.prep / "bridged").mkdir(parents=True)
        names = {"g18": 1, "ar23": 2}
        for t, k in names.items():
            ratio = {"schema": "s5e-shape-ratio/1", "axes": [2], "edges": [EDGES[2].tolist()], "shape_ratio": (1.0 + 0.1 * k * np.cos(np.arange(SHAPE[2]))).tolist()}
            (self.prep / "bridged" / f"{MC.TRUTHS[t]}.json").write_text(json.dumps(ratio))
        given = {"input_npz": sha(self.npz), "bkg_dump": sha(self.bkg), **{f"ratio_{t}": sha(self.prep / "bridged" / f"{MC.TRUTHS[t]}.json") for t in names}}
        self.pins139 = root / "pins139.json"
        self.pins139.write_text(json.dumps({"schema": C.bind139.SCHEMA_PINS, "declaration_sha256": C.bind139.DECLARATION_SHA256, "pins": {
            k: {"sha256": given.get(k, hashlib.sha256(k.encode()).hexdigest()), "path": f"/x/{k}", "source": "a test"} for k in C.bind139.PIN_NAMES}}))
        counts = {f"draws_{r}": 300 for r in ("all",)}
        self.clip = root / "clip-prep.npz"
        np.savez(self.clip, signal_negative_lambda_sum_all=np.where(rng.random(n) < 0.01, 3.0, 0.0), background_negative_lambda_sum_all=np.where(rng.random(nb) < 0.01, 3.0, 0.0), **counts)

    def args(self, truth: str, role: str, items: str, out: Path) -> list[str]:
        clip = ["--clip-prep", str(self.clip), "--expect-clip-prep-sha256", sha(self.clip)] if role == "clipmean" else []
        return ["unfold", "--npz", str(self.npz), "--bkg", str(self.bkg), "--bank", str(self.bank), "--detector-dir", str(self.det), "--pins", str(self.pins), "--expect-pins-sha256", sha(self.pins),
                "--flux-constraint", str(self.constraint), "--flux-table", str(self.table), "--expect-flux-table-sha256", sha(self.table), "--prep", str(self.prep), "--manifest", str(self.manifest),
                "--expect-manifest-sha256", sha(self.manifest), "--truth", truth, "--role", role, "--items", items, "--out", str(out), "--threads", "1", *clip]

    def own_args(self) -> list[str]:
        return ["--own", str(self.own), "--expect-own-sha256", sha(self.own), "--map", str(self.map)]


def stand_in_unfold(unf_in, mode, seed, threads, iters):
    """OmniFold's training replaced by a fixed function of its inputs."""
    h = np.histogramdd(np.asarray(unf_in["measured"], float), bins=unf_in["edges"], weights=unf_in["measured_weights"])[0]
    return 1.0 + np.abs(h), {"stand_in": True}


class Case(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix="ibu-cover-"))
        cls.addClassCleanup(shutil.rmtree, cls.tmp)
        cls.f = Files(cls.tmp)
        cls.config = cls.tmp / "config.json"                        # REF-G1-139's, for these events
        c = json.loads(C.CONFIG.read_text())
        c["inputs"].update(of_inputs_5d=str(cls.f.npz), of_inputs_5d_sha256=sha(cls.f.npz), bkg_dump=str(cls.f.bkg), bkg_dump_sha256=sha(cls.f.bkg), bank_cv_sha256=sha(cls.f.bank / "cv.npz"),
                           bank=str(cls.f.bank), detector_dir=str(cls.f.det), flux_universe_file=str(cls.f.table), flux_universe_file_sha256=sha(cls.f.table))
        cls.config.write_text(json.dumps(c))

    def setUp(self):
        self.ps = [mock.patch.dict(os.environ, ONES), mock.patch.object(C, "CONFIG", self.config), mock.patch.object(C.bind139, "TOY_SEEDS", SEEDS), mock.patch.object(SA, "CONSTRAINT_SHA256", sha(self.f.constraint)),
                   mock.patch.object(s5p_universe, "SENTINEL_ROWS", SENTINELS), *(mock.patch.object(SA, k, getattr(SA, k)) for k in ("INPUT_NPZ_SHA256", "BKG_SHA256")), mock.patch.object(L, "TDW_REF_SHA256", sha(self.f.bank / "GEANT_Neutron_0_tdw.npy"))]
        for p in self.ps:
            p.start()
        self.out = Path(tempfile.mkdtemp(dir=self.tmp))

    def tearDown(self):
        for p in reversed(self.ps):
            p.stop()

    def ours(self, truth, role, items, out=None, own=False, rc=0):
        head = ["unfold", "--pins", str(self.f.pins139), "--expect-pins-sha256", sha(self.f.pins139)] + (self.f.own_args() if own else [])
        got, text = quiet(C.main, [*head, "--", *self.f.args(truth, role, items, out or self.out)])
        self.assertEqual(got, rc, text)
        return text

    def theirs(self, truth, role, items, out):
        pins = C.bind139.read_pins(self.f.pins139)
        with C.bind139.bound("unfold", pins), mock.patch.object(s5n_pseudo, "refine", lambda feat, signed, *a, **k: (np.abs(signed), {"ran": True})), \
                mock.patch.object(s5c_unfold, "unfold", stand_in_unfold):
            got, text = quiet(B.main, self.f.args(truth, role, items, out))
        self.assertEqual(got, 0, text)

    def load(self, truth, role, item, out=None):
        with np.load((out or self.out) / f"ll5d_{truth}_{role}_{item}.npz", allow_pickle=False) as z:
            return {k: z[k] for k in z.files if k != "meta"}, json.loads(str(z["meta"]))

    def inputs(self):
        with np.load(self.f.bkg, allow_pickle=True) as z:
            return s5c_unfold.load_inputs(self.f.npz), {k: z[k] for k in ("bkg_reco", "bkg_w", "bkg_nd")}


class Writer(Case):
    def test_every_role_is_unfolded_by_binned_ibu_and_says_so(self):
        for role, items in (("central", "T"), ("block", "MaRES_0,Flux_3,GEANT_Pion_1,MuonResolution_0"), ("stat", "1"), ("toy", "all_4821000"), ("clipmean", "all")):
            items = items.replace("MuonResolution_0", f"{sorted(SA.DETECTOR_BANDS)[0]}_0")
            self.ours("g18", role, items)
            for item in items.split(","):
                x, m = self.load("g18", role, item)
                self.assertEqual((m["estimator"], m["iterations_graded"], m["background"], m["missed_events"], m["declaration_sha256"]), ("binned IBU", 5, "folded in", "central weights", C.DECLARATION))
                self.assertEqual((m["role"], m["item"], m["input_npz_sha256"]), (role, item, sha(self.f.npz)))
                ks = x["ks"].tolist()
                self.assertEqual(ks, [1, 2, 3, 4, 5, 10, 20])
                U = SA.functional_matrix(SA.fine_map(C.REPO / json.loads(self.config.read_text())["definition"]["path"]))
                np.testing.assert_array_equal(U @ x["xsec_flat"], x["F_fold"][ks.index(5)])         # the graded one is five iterations, folded in
                self.assertFalse(np.array_equal(x["F_fold"][4], x["F_fold"][5]))
                self.assertFalse(np.array_equal(x["F_fold"][4], x["F_sub"][4]))
        self.assertEqual(self.load("g18", "central", "T")[1]["no_draws"]["inputs"], "equal bit by bit")

    def test_without_a_change_of_the_truth_the_noise_free_result_is_the_truth(self):
        with mock.patch.object(L, "truths_r", lambda world, prep, ts: ({t: np.ones(len(world["inputs"]["w_truth"])) for t in ts}, {t: {"passes": True} for t in ts})):
            self.ours("g18", "central", "T")
        x, _ = self.load("g18", "central", "T")
        U = SA.functional_matrix(SA.fine_map(C.REPO / json.loads(self.config.read_text())["definition"]["path"]))
        want = U @ x["xtrue_flat"]
        self.assertGreater(np.count_nonzero(want), 8)
        for row in x["F_fold"]:
            np.testing.assert_allclose(row, want, rtol=1e-11, atol=0)

    def test_the_own_weights_reach_the_unfolding_and_only_it(self):
        self.ours("g18", "block", "MaRES_0,EtaNCEL_0")
        own = self.out / "own"
        for u in ("MaRES_0", "EtaNCEL_0"):
            self.ours("g18", "block", u, out=own, own=True)
        (x, _), (y, m) = self.load("g18", "block", "MaRES_0"), self.load("g18", "block", "MaRES_0", own)
        self.assertFalse(np.array_equal(x["xsec_flat"], y["xsec_flat"]))
        np.testing.assert_array_equal(x["xtrue_flat"], y["xtrue_flat"])
        self.assertEqual((m["missed_events"], m["own_weights"]["kind"], m["own_weights"]["list_sha256"]), ("own weights", "own", sha(self.f.own)))
        self.assertGreater(m["own_weights"]["changed_events"], 1000)
        (x, _), (y, m) = self.load("g18", "block", "EtaNCEL_0"), self.load("g18", "block", "EtaNCEL_0", own)
        np.testing.assert_array_equal(x["xsec_flat"], y["xsec_flat"])                                # a variation of which the list says that nothing changes
        self.assertEqual(m["own_weights"]["changed_events"], 0)

    def test_the_own_weights_are_for_variations_only(self):
        for truth, role, item in (("g18", "toy", "all_4821000"), ("g18", "central", "T"), ("data", "control", "central"), ("g18", "stat", "1")):
            self.assertIn("no variation whose weights", self.ours(truth, role, item, own=True, rc=C.RC_STOP))
        self.assertEqual(list(self.out.glob("*.npz")), [])

    def test_half_an_own_option_and_foreign_arguments_are_refused(self):
        head = ["unfold", "--pins", str(self.f.pins139), "--expect-pins-sha256", sha(self.f.pins139)]
        rest = ["--", *self.f.args("g18", "block", "MaRES_0", self.out)]
        for more in (self.f.own_args()[:2], self.f.own_args()[:4], self.f.own_args()[4:]):
            self.assertIn("go together", quiet(C.main, [*head, *more, *rest])[1])
        self.assertIn("the pins file", quiet(C.main, [*head[:3], "--expect-pins-sha256", "0" * 64, *rest])[1])
        self.assertIn("beginning with unfold", quiet(C.main, [*head, "--", "walls", "--unfolds", str(self.out), "--out", str(self.out / "y")])[1])
        self.assertEqual(list(self.out.glob("*.npz")), [])


class Controls(Case):
    def test_a_draw_that_leaves_something_out_stops_the_run(self):
        real = B.nature_inputs
        for key in ("w_truth", "w_reco", "denom_nd", "flux"):
            def bad(*a, _key=key, **k):
                ui, ub, acc, rec = real(*a, **k)
                ui = dict(ui, **{_key: np.array(ui[_key])})
                ui[_key].flat[np.flatnonzero(ui[_key].ravel())[-1]] *= 1.01
                return ui, ub, acc, rec
            with mock.patch.object(B, "nature_inputs", bad):
                text = quiet(C.main, ["unfold", "--pins", str(self.f.pins139), "--expect-pins-sha256", sha(self.f.pins139), "--", *self.f.args("g18", "central", "T", self.out)])[1]
            self.assertIn("control 4", text, key)
        self.assertEqual(list(self.out.glob("*.npz")), [])

    def test_the_background_of_the_draw_is_compared_too(self):
        real = B.nature_inputs

        def bad(*a, **k):
            ui, ub, acc, rec = real(*a, **k)
            return ui, dict(ub, bkg_w=ub["bkg_w"] * 1.001), acc, rec
        with mock.patch.object(B, "nature_inputs", bad):
            self.assertIn("control 4", self.ours("ar23", "central", "T", rc=C.RC_STOP))

    def test_a_simulated_event_that_changes_its_bin_stops_the_run(self):
        real = MC.stat_experiment

        def moved(*a, **k):
            exp = dict(real(*a, **k))
            exp["MCreco"] = np.array(exp["MCreco"])
            row = np.flatnonzero(exp["pass_reco"])[40]
            exp["MCreco"][row, 0] = 0.05 if exp["MCreco"][row, 0] > 0.6 else 1.1
            return exp
        with mock.patch.object(MC, "stat_experiment", moved):
            self.assertIn("another bin", self.ours("data", "control", "setA_b1", rc=C.RC_STOP))
        self.assertEqual(list(self.out.glob("*.npz")), [])

    def test_the_five_controls_on_data_are_ref_g1_139s_units(self):
        self.ours("data", "control", "central,setA_b1,GEANT_Pion_0")
        for u in ("MaRES_0", "Flux_0"):
            self.ours("data", "control", u, own=True)
        units = self.out / "units"
        units.mkdir()
        cfg = C.R.load_config(self.config)
        inputs, bkg = self.inputs()
        own_cfg = {**cfg, "inputs": {**cfg["inputs"], "bank": str(self.f.own_bank)}}                 # the second road to the own weights: files that hold them
        import flux_universe
        with np.load(self.f.table) as z:
            table = (z["hFluxCV"], z["hFluxUniv"])
        with mock.patch.object(flux_universe, "read_flux_universe_table", lambda path: table):
            lib = C.R.Lib(cfg)
            contract = json.loads((C.REPO / lib.ibu1_cfg["contract"]["path"]).read_text())
            run, own = C.R.Run(lib, cfg, inputs, bkg, contract), C.R.Run(lib, own_cfg, inputs, bkg, contract)
            made = {"central": run.central(), "replica_b1": run.replica(1), "universe_GEANT_Pion_0": run.universe("GEANT_Pion", "0"),
                    "universe_MaRES_0": own.universe("MaRES", "0"), "universe_Flux_0": own.universe("Flux", "0")}
        for name, (arrays, _) in made.items():
            np.savez(units / f"{name}.npz", **arrays, meta="{}")
        self.assertEqual(C.units(self.out, units), {c: [] for c in C.CONTROLS})
        np.savez(units / "central.npz", **{**made["central"][0], "F_sub": np.nextafter(made["central"][0]["F_sub"], 1e9)}, meta="{}")
        self.assertEqual(C.units(self.out, units)["central"], ["F_sub"])
        rc, text = quiet(C.main, ["compare", "units", "--ours", str(self.out), "--theirs", str(units), "--out", str(self.out / "u.json")])
        self.assertEqual((rc, "4 of 5 equal" in text), (C.RC_STOP, True))
        rec = json.loads((self.out / "u.json").read_text())
        self.assertEqual((rec["sha256"]["ours"]["ll5d_data_control_setA_b1.npz"], rec["sha256"]["theirs"]["replica_b1.npz"]), (sha(self.out / "ll5d_data_control_setA_b1.npz"), sha(units / "replica_b1.npz")))

    def test_the_two_controls_with_own_weights_must_have_them(self):
        self.ours("data", "control", "MaRES_0")
        x, _ = self.load("data", "control", "MaRES_0")
        units = self.out / "units"
        units.mkdir()
        np.savez(units / "universe_MaRES_0.npz", **{k: x[k] for k in ("ks", "F_fold", "F_sub")}, meta="{}")
        with mock.patch.object(C, "CONTROLS", {"MaRES_0": "universe_MaRES_0"}):
            self.assertEqual(C.units(self.out, units), {"MaRES_0": ["the missed events' weights"]})


class Compare(Case):
    def test_the_pseudo_experiments_are_omnifolds(self):
        them = self.out / "omnifold"
        for t, seeds in SEEDS.items():
            for where, run in ((None, self.ours), (them, self.theirs)):
                run(t, "toy", ",".join(f"all_{s}" for s in seeds), where or self.out)
                run(t, "central", "T", where or self.out)
        rc, text = quiet(C.main, ["compare", "pseudo", "--ours", str(self.out), "--theirs", str(them), "--out", str(self.out / "p.json")])
        self.assertEqual((rc, text.strip()), (0, "pseudo: PASS, 6 of 6 equal"))
        rec = json.loads((self.out / "p.json").read_text())
        self.assertEqual((rec["verdict"], rec["files"], rec["not_equal"], rec["declaration_sha256"]), ("PASS", 6, {}, C.DECLARATION))
        self.assertEqual(rec["sha256"], {w: {p.name: sha(p) for p in d.glob("*.npz")} for w, d in (("ours", self.out), ("theirs", them))})
        self.assertFalse(np.array_equal(self.load("g18", "toy", "all_4821000")[0]["xsec_flat"], self.load("g18", "toy", "all_4821000", them)[0]["xsec_flat"]))
        name = "ll5d_g18_toy_all_4821001.npz"
        good, meta = self.load("g18", "toy", "all_4821001")
        for k in ("xtrue_flat", *C.CLIPPED):
            bad = np.array(good[k])
            bad.flat[7] += 1
            np.savez(self.out / name, **{**good, k: bad}, meta=json.dumps(meta))
            self.assertEqual({n: v for n, v in C.pseudo(self.out, them).items() if v}, {name: [k]})
        for change, word in (({"universes": meta["universes"][::-1]}, "universes"), ({"draw": {}}, "draw"), ({"n_observed_rows": 1}, "numbers of rows"), ({"n_template_rows": 1}, "numbers of rows")):
            np.savez(self.out / name, **good, meta=json.dumps({**meta, **change}))
            self.assertEqual(C.pseudo(self.out, them)[name], [word])
        (self.out / name).unlink()
        self.assertEqual(C.pseudo(self.out, them)[name], ["missing"])
        shutil.copy(them / name, self.out / name)                                                    # OmniFold's own file in the place of ours
        with self.assertRaises((C.Stop, KeyError)):
            C.pseudo(self.out, them)
        x, m = self.load("ar23", "central", "T")
        np.savez(self.out / "ll5d_ar23_central_T.npz", **{**x, "xtrue_flat": x["xtrue_flat"] * 1.0001}, meta=json.dumps(m))
        shutil.copy(them / name, self.out / name)
        with mock.patch.object(C.bind139, "TOY_SEEDS", {"g18": range(4_821_000, 4_821_001), "ar23": range(4_831_000, 4_831_001)}):
            self.assertEqual({n: v for n, v in C.pseudo(self.out, them).items() if v}, {"ll5d_ar23_central_T.npz": ["xtrue_flat"]})

    def test_only_the_named_arrays_of_omnifolds_files_are_read(self):
        p, asked = self.out / "x.npz", []
        np.savez(p, xsec_flat=np.ones(3), xtrue_flat=np.ones(3), meta="{}")
        real = np.lib.npyio.NpzFile.__getitem__
        with mock.patch.object(np.lib.npyio.NpzFile, "__getitem__", lambda z, k: asked.append(k) or real(z, k)):
            C.fields(p, ("xtrue_flat",))
        self.assertEqual(sorted(asked), ["meta", "xtrue_flat"])

    def test_repeats(self):
        again = self.out / "again"
        for d in (self.out, again):
            self.ours("g18", "block", "MaRES_0", out=d)
            self.ours("g18", "toy", "all_4821000", out=d)
        self.assertEqual(C.again(self.out, again), {"ll5d_g18_block_MaRES_0.npz": [], "ll5d_g18_toy_all_4821000.npz": []})
        x, m = self.load("g18", "block", "MaRES_0")
        p = again / "ll5d_g18_block_MaRES_0.npz"
        for change, word in (({"xsec_flat": np.nextafter(x["xsec_flat"], 1.0)}, ["xsec_flat"]), ({"more": np.ones(1)}, ["other arrays"]), ({"F_sub": x["F_sub"].astype(np.float32)}, ["F_sub"])):
            np.savez(p, **{**x, **change}, meta=json.dumps(m))
            self.assertEqual(C.again(self.out, again)[p.name], word)
        np.savez(p, **x, meta=json.dumps({**m, "missed_events": "own weights"}))
        self.assertEqual(C.again(self.out, again)[p.name], ["missed_events"])
        with self.assertRaisesRegex(C.Stop, "no repeat"):
            C.again(self.out, self.out / "nothing")

    def test_the_detector_variations_are_the_same_on_both_roads(self):
        tags, own = [f"{b}_{i}" for b in SA.DETECTOR_BANDS for i in (0, 1)], self.out / "own"
        self.assertEqual(len(tags), 8)
        for t in SEEDS:
            self.ours(t, "block", ",".join(tags))
            for u in tags:
                self.ours(t, "block", u, out=own, own=True)
        got = C.detector(self.out, own)
        self.assertEqual((len(got), [v for v in got.values() if v]), (16, []))
        name = f"ll5d_ar23_block_{tags[3]}.npz"
        shutil.copy(self.out / name, own / name)                                                     # not made on the own-weights road
        self.assertEqual({k: v for k, v in C.detector(self.out, own).items() if v}, {name: ["the missed events' weights"]})
        x, m = self.load("ar23", "block", tags[3])
        np.savez(own / name, **{**x, "xsec_flat": np.nextafter(x["xsec_flat"], 1.0)}, meta=json.dumps({**m, "missed_events": "own weights"}))
        self.assertEqual(C.detector(self.out, own)[name], ["xsec_flat"])
        (own / name).unlink()
        self.assertEqual(quiet(C.main, ["compare", "detector", "--ours", str(self.out), "--theirs", str(own), "--out", str(self.out / "d.json")])[0], C.RC_STOP)

    def test_a_finished_comparison_is_never_written_over(self):
        (self.out / "c.json").write_text("{}")
        rc, text = quiet(C.main, ["compare", "again", "--ours", str(self.out), "--theirs", str(self.out), "--out", str(self.out / "c.json")])
        self.assertEqual((rc, "exists" in text, (self.out / "c.json").read_text()), (C.RC_STOP, True, "{}"))


class Shifted(Case):
    def argv(self, name="BeamAngleX_0", npz=None, bkg=None):
        return ["shifted", "--npz", npz or f"{self.f.npz}:{sha(self.f.npz)}", "--bkg", bkg or f"{self.f.bkg}:{sha(self.f.bkg)}", "--name", name, "--out", str(self.out)]

    def test_the_central_file_gives_the_central_result(self):
        self.ours("data", "control", "central")
        self.assertEqual(quiet(C.main, self.argv())[0], 0)
        with np.load(self.out / "ibu_shifted_BeamAngleX_0.npz") as z:
            x, m = {k: z[k] for k in z.files if k != "meta"}, json.loads(str(z["meta"]))
        np.testing.assert_array_equal(x["flux"], self.inputs()[0]["flux"])
        for k, v in self.load("data", "control", "central")[0].items():
            np.testing.assert_array_equal(x[k], v)
        self.assertEqual((m["role"], m["item"], m["input_npz_sha256"], m["bkg_dump_sha256"], m["estimator"]), ("shifted", "BeamAngleX_0", sha(self.f.npz), sha(self.f.bkg), "binned IBU"))
        self.assertIn("exists", quiet(C.main, self.argv())[1])

    def test_another_simulation_gives_another_result(self):
        with np.load(self.f.npz) as z:
            d = {k: z[k] for k in z.files}
        d["w_reco"] = d["w_reco"] * np.linspace(0.8, 1.2, len(d["w_reco"]))
        npz, bkg = self.out / "s.npz", self.out / "sb.npz"
        np.savez(npz, **d)
        with np.load(self.f.bkg, allow_pickle=True) as z:
            np.savez(bkg, **{**{k: z[k] for k in z.files}, "meta": json.dumps({"npz_sha256": sha(npz)})})
        self.assertEqual(quiet(C.main, self.argv())[0], 0)
        self.assertEqual(quiet(C.main, self.argv("BeamAngleX_1", f"{npz}:{sha(npz)}", f"{bkg}:{sha(bkg)}"))[0], 0)
        a, b = (np.load(self.out / f"ibu_shifted_BeamAngleX_{i}.npz")["xsec_flat"] for i in (0, 1))
        self.assertFalse(np.array_equal(a, b))
        rc, text = quiet(C.main, self.argv("BeamAngleY_0", f"{npz}:{sha(npz)}"))                       # the background of another event file
        self.assertEqual((rc, "different npz" in text), (C.RC_STOP, True))

    def test_other_files_and_names_are_refused(self):
        self.assertIn("none of the ten", quiet(C.main, self.argv("Flux_0"))[1])
        self.assertIn("isn't at its sha256", quiet(C.main, self.argv(npz=f"{self.f.npz}:{'0' * 64}"))[1])
        self.assertIn("isn't at its sha256", quiet(C.main, self.argv(bkg=f"{self.f.bkg}:{'0' * 64}"))[1])
        self.assertEqual(list(self.out.glob("*.npz")), [])


class Declared(unittest.TestCase):
    def test_equal_means_the_same_bytes_and_the_same_kind_of_number(self):
        x = np.array([0.0, 1.5])
        self.assertTrue(C.same(x, x.copy()))
        for y in (np.array([-0.0, 1.5]), np.nextafter(x, 9), x.astype(np.float32), x[None], x.view(np.int64), x[:1]):
            self.assertFalse(C.same(x, y))

    def test_the_ten_shifted_versions_and_the_controls(self):
        self.assertEqual(sorted(C.SHIFTED), sorted(f"{b}_{i}" for b in SA.LATERAL_BANDS for i in (0, 1)))
        rows = [r.split("\t") for r in (HERE / "shifted-muons.tsv").read_text().splitlines()[1:]]
        self.assertEqual([r[0] for r in rows], list(C.SHIFTED))
        self.assertEqual(len({x for r in rows for x in r[1:]}), 40)
        self.assertTrue(all(r[0] + "_v2.npz" in r[1] and r[0] + "_bkg.npz" in r[3] and len(r[2]) == len(r[4]) == 64 for r in rows))
        self.assertEqual(len(C.CONTROLS), 5)
        self.assertEqual({k for k in C.CONTROLS if k != "central"}, set(B.CONTROLS))
        c = json.loads(C.CONFIG.read_text())
        self.assertEqual((c["iterations"]["primary"], C.K), (5, 5))


if __name__ == "__main__":
    unittest.main()
