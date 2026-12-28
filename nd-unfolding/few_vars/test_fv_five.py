#!/usr/bin/env python3
"""Tests of fv_member.py with all five variables, and of the weight swap in fv_batch.py, on made-up events with version 2's own unfolding programs
(needs lightgbm and ROOT; no real input, no NERSC).

    python3 -I -B test_fv_five.py

The login step asks for "OK" with nothing skipped."""
import contextlib
import hashlib
import importlib.util
import io
import json
import os
import shutil
import sys
import tarfile
import tempfile
import unittest
import warnings
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import fv_batch as FB  # noqa: E402
import fv_member as FV  # noqa: E402
import pvl_lib  # noqa: E402
import s5c_unfold  # noqa: E402
import s5p_numerics  # noqa: E402
import s5p_universe  # noqa: E402

common = FV.common
N, N_DATA, N_BKG, N_NONE = 6000, 3000, 400, 60
EDGES = [np.asarray(common.OUR_PT), np.array([1.5, 3.0, 5.0, 60.0]), np.array([0.0, 0.4, 3.0]), np.array([0.0, 0.8, 5.0]), np.array([0.0, 1.8, 5.0])]
FIVE = "pt,pz,eavail,q3,W"
REAL = HERE.parents[1] / "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/missed-weights-20261226/runs/runs.tsv"
SHAPE = tuple(len(e) - 1 for e in EDGES)


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def events(rng, n):
    return np.column_stack([rng.gamma(2.0, 0.35, n), 1.5 + rng.gamma(2.0, 2.0, n), rng.exponential(0.8, n), rng.gamma(2.0, 0.6, n), 0.9 + rng.exponential(0.8, n)]).astype(np.float32)


def quiet(f, *a):
    with contextlib.redirect_stdout(io.StringIO()):
        return f(*a)


@unittest.skipUnless(importlib.util.find_spec("lightgbm"), "no lightgbm")
class Five(unittest.TestCase):
    """A file like version 2's: every event passes the truth selection, the last ones of the file are missed, and some have no true q3 or W."""
    @classmethod
    def setUpClass(cls):
        cls.base = Path(tempfile.mkdtemp()).resolve()
        cls.addClassCleanup(shutil.rmtree, cls.base)
        rng = np.random.default_rng(11)
        gen = events(rng, N)
        cls.none = np.zeros(N, bool)
        cls.none[rng.choice(N, N_NONE, replace=False)] = True
        cls.missed = np.arange(N) >= 4500
        reco = (gen * rng.normal(1.0, 0.1, gen.shape)).astype(np.float32)
        reco[cls.missed] = -9999.0
        bank_gen = gen.copy()                                       # NaN in the bank, -9999 in the npz
        gen[cls.none, 3], bank_gen[cls.none, 3] = -9999.0, np.nan
        cls.gen, cls.w = gen, rng.uniform(0.2, 0.4, N)
        cls.own = (cls.w * rng.uniform(0.6, 1.5, N)).astype(np.float32)       # one variation's own weights
        cls.order = rng.permutation(N)                                        # the list of true events, in another order
        truth = np.histogramdd(gen, bins=EDGES, weights=cls.w)[0]
        a = {"MCgen": gen, "MCreco": reco, "measured": events(rng, N_DATA), "pass_reco": ~cls.missed, "pass_truth": np.ones(N, bool), "w_truth": cls.w, "w_reco": cls.w * 0.97,
             "measured_weights": np.ones(N_DATA), "flux": np.linspace(5e-8, 7e-8, len(EDGES[0]) - 1), "data_pot": 1.0e21, "n_nucleons": 3.0e30, "denom_nd": truth}
        cls.f, cls.b = cls.base / "in.npz", cls.base / "bkg.npz"
        np.savez(cls.f, **a, nedges=5, axes=np.array(["eavail", "q3", "W"]), **{f"edges_{i}": e for i, e in enumerate(EDGES)})
        bkg, bkg_w = events(rng, N_BKG), rng.uniform(0.1, 0.3, N_BKG)
        np.savez(cls.b, bkg_reco=bkg, bkg_w=bkg_w, bkg_nd=np.histogramdd(bkg, bins=EDGES, weights=bkg_w)[0], meta=np.array(json.dumps({"npz_sha256": sha(cls.f)})))
        cls.bank = cls.base / "bank"
        cls.bank.mkdir()
        td = bank_gen[cls.order]
        np.savez(cls.bank / "cv.npz", MCgen=bank_gen, MCreco=reco, measured=a["measured"], pass_reco=a["pass_reco"], pass_truth=a["pass_truth"], bkg_cols=bkg,
                 **{k: td[:, i] for i, k in enumerate(("td_pt", "td_pz", "td_ea", "td_q3", "td_w"))})
        for k, v in (("wt", np.where(cls.missed, cls.w.astype(np.float32), cls.own)), ("wr", (a["w_reco"] * 1.1).astype(np.float32)), ("tdw", cls.own[cls.order]), ("bkgw", (bkg_w * 1.2).astype(np.float32))):
            np.save(cls.bank / f"Band_0_{k}.npy", v)
        where = np.empty(N, np.int64)
        where[cls.order] = np.arange(N)
        cls.map = cls.base / "miss_map.npz"
        np.savez(cls.map, truth_row=where, missed=cls.missed)
        cls.keep = s5p_universe.SENTINEL_ROWS
        s5p_universe.SENTINEL_ROWS = N_NONE
        cls.addClassCleanup(setattr, s5p_universe, "SENTINEL_ROWS", cls.keep)
        # version 2's central weights and the plain programs' cross sections
        pushes, loop = [], s5c_unfold.onc.omnifold_loop

        def catch(*x, **k):
            pushes.append(loop(*x, **k))
            return pushes[-1]
        s5c_unfold.onc.omnifold_loop = catch
        try:
            assert quiet(s5p_numerics.main, cls.central(cls.base / "plain")) == 0
        finally:
            s5c_unfold.onc.omnifold_loop = loop
        cls.push = pushes[0][1]
        cls.plain = np.load(next((cls.base / "plain").iterdir()))["xsec_flat"]
        entry = np.arange(N, dtype="<u4")
        cls.released = cls.base / "released.w.npz"
        np.savez(cls.released, w=(cls.push * cls.w).astype(np.float32), meta=np.array(json.dumps({"definition": "139", "table_sha256": "a" * 64, "n_rows": N, "input_npz_sha256": sha(cls.f),
                                                                                              "entry_sha256": hashlib.sha256(entry.tobytes()).hexdigest()})))

    @classmethod
    def common_argv(cls, out):
        return ["--npz", str(cls.f), "--bkg", str(cls.b), "--expect-npz-sha256", sha(cls.f), "--expect-bkg-sha256", sha(cls.b), "--config", "R", "--iters", "2", "--threads", "1", "--out", str(out)]

    @classmethod
    def central(cls, out):
        return [*cls.common_argv(out), "--construction", "data", "--pairs=-:-", "--estimator-seed", "42", "--tag", "data"]

    @classmethod
    def variation(cls, out, bank=None):
        return [*cls.common_argv(out), "--bank", str(bank or cls.bank), "--universes", "Band:0", "--tag", "S1"]

    def setUp(self):
        self.d = Path(tempfile.mkdtemp(dir=self.base))
        self.store = self.d / "store"
        self.store.mkdir()

    def member(self, name, writer, argv, *extra):
        rec = self.d / name / "record.json"
        rec.parent.mkdir()
        rc = quiet(FV.main, ["run", "--variables", FIVE, "--writer", writer, "--record", str(rec), "--released", str(self.released), "--expect-released-sha256", sha(self.released),
                             "--weights-dir", str(self.store), *extra, "--", *argv])
        return rc, json.loads(rec.read_text())

    def test_the_central_value_and_its_files(self):
        rc, r = self.member("c", "s5p_numerics", self.central(self.d / "out"), "--must-equal-released", "--expect-xsec-sha256", FV.sha(self.plain), "--completeness-limit", "1e-3")
        self.assertEqual((rc, r["verdict"]), (0, "PASS"))
        self.assertEqual({"released", "xsec", "completeness", "union", "index", "product", "rows", "float32", "coordinates"}, set(r["controls"]))
        self.assertLess(r["controls"]["completeness"]["max_off_one"], 1e-12)
        self.assertEqual(sorted(p.name for p in (self.d / "c").iterdir()), ["record.added.npz", "record.json", "record.union.npz"])
        self.assertEqual(sorted(p.name for p in self.store.iterdir()), ["data_b-_j-.push.txt", "data_b-_j-.w.npz"])
        w = np.load(self.store / "data_b-_j-.w.npz")["w"].astype(float)
        # the side file again, by hand: every event with its own fine bin's factor
        with np.load(r["union"]["path"]) as z:
            ue, H, meta = [z[f"union_edges_{i}"] for i in range(5)], z["union_xsec"], json.loads(str(z["meta"]))
        x, vol = self.plain.reshape(SHAPE), common.volume(EDGES)
        fine = np.histogramdd(self.gen, bins=EDGES, weights=w)[0]
        f = np.divide(x * vol, fine, out=np.zeros(SHAPE), where=fine != 0)
        at = [np.searchsorted(e, self.gen[:, k].astype(float), side="right") - 1 for k, e in enumerate(EDGES)]
        ok = np.logical_and.reduce([(i >= 0) & (i < n) for i, n in zip(at, SHAPE)])
        factor = np.zeros(N)
        factor[ok] = f[tuple(i[ok] for i in at)]
        np.testing.assert_allclose(H * common.volume(ue), np.histogramdd(self.gen, bins=ue, weights=w * factor)[0], rtol=1e-10, atol=0)
        self.assertEqual((H.shape[0], meta["schema"], meta["definition"], meta["table_sha256"]), (17, "ensemble-union/1", "139", "a" * 64))
        with np.load(self.d / "out/data_b-_j-.npz") as z:
            common.check_product_link(meta, {k: z[k] for k in z.files})
        self.assertTrue(common.check_normalization(meta["normalization"], sha(self.f)))
        # the events without a true q3
        with np.load(r["added"]["path"]) as z:
            got = {k: z[k] for k in z.files}
        want = np.histogram2d(self.gen[self.none, 0], self.gen[self.none, 1], bins=[common.UNION_PT, EDGES[1]], weights=(self.push * self.w)[self.none])[0]
        np.testing.assert_allclose(got["sum"], want, rtol=1e-13, atol=0)
        np.testing.assert_allclose(got["sum_stored"], want, rtol=1e-6, atol=0)
        np.testing.assert_array_equal(got["sum_released"], got["sum_stored"])                      # the weights are the released ones here
        self.assertEqual((int(got["without"]), got["sum"].shape), (N_NONE, (17, 3)))
        self.assertGreater(int(got["events"].sum()), N_NONE // 2)
        self.assertEqual((got["flux"].tolist(), float(got["n_nucleons"]), float(got["data_pot"])), (np.linspace(5e-8, 7e-8, 14).tolist(), 3.0e30, 1.0e21))
        # the classifier's text gives every push weight back
        import lightgbm
        p = np.clip(lightgbm.Booster(model_str=Path(r["push_text"]["path"]).read_text()).predict(self.gen), 1e-6, 1 - 1e-6)
        self.assertTrue(r["push_text"]["gives_every_push_weight"])
        np.testing.assert_array_equal(p / (1 - p), self.push)

    def test_another_answer_than_the_known_one_keeps_no_weights(self):
        rc, r = self.member("x", "s5p_numerics", self.central(self.d / "out"), "--expect-xsec-sha256", "0" * 64)
        self.assertEqual((rc, r["verdict"], r["controls"]["xsec"], r["weights"]), (1, "FAIL", {"pass": False}, None))
        self.assertEqual(list(self.store.iterdir()), [])

    def test_a_text_that_reads_back_differently_is_left_out(self):
        import lightgbm
        real = lightgbm.Booster.model_to_string
        lightgbm.Booster.model_to_string = lambda *a, **k: real(*a, **k).replace("leaf_value=0", "leaf_value=1", 1).replace("leaf_value=-0", "leaf_value=-1", 1)
        try:
            rc, r = self.member("t", "s5p_numerics", self.central(self.d / "out"))
        finally:
            lightgbm.Booster.model_to_string = real
        self.assertEqual((rc, r["push_text"]), (0, {"gives_every_push_weight": False}))
        self.assertEqual(list(self.store.glob("*.txt")), [])

    def test_the_pair_of_cells(self):
        dn = np.full((2, 5, 3, 2, 2), 1000.0)
        c = np.ones(dn.shape)
        c[1, 3, 2, 1, 1], c[1, 4, 2, 1, 1] = 1.004, 0.996
        r = FV.completeness(c, dn, 1e-3)
        self.assertEqual((r["pass"], [round(x, 9) for x in r["pair_single"]]), (True, [0.004, 0.004]))
        self.assertLess(r["max_off_one"], 1e-12)
        c[1, 4, 2, 1, 1] = 1.0
        self.assertEqual((FV.completeness(c, dn, 1e-3)["pass"], FV.completeness(c, dn, None)["pass"]), (False, True))
        c = np.ones(dn.shape)
        c[0, 0, 0, 0, 1] = 0.9985
        r = FV.completeness(c, dn, 1e-3)
        self.assertEqual((r["pass"], r["cell"], r["cells_above_1e-3"]), (False, [0, 0, 0, 0, 1], 1))
        dn[0, 0, 0, 0, 1] = 0
        self.assertEqual((FV.completeness(c, dn, 1e-3)["pass"], FV.completeness(c, dn, 1e-3)["filled_without_denominator"]), (True, 1))

    # ---------------------------------------------------------------- through the batch program

    def pin(self, p):
        os.utime(p, (1e9, 1.1e9))
        return [str(p), sha_and_reset(p)]

    def row(self, run, first, swap, limit, known=None, writer="s5p_universe", released=None, ratio=None):
        shared = [["--npz", *self.pin(self.f)], ["--bkg", *self.pin(self.b)]]
        own, argv = [], ["--config", "R", "--iters", "2", "--threads", "1", "--tag", "S1", "--universes", "Band:0"]
        if writer == "s5p_universe":
            shared += [["--bank", *self.pin(self.bank / "cv.npz")], ["--flux-universe-file", *self.pin(self.map)]]       # a stand-in: only a flux variation reads it
            own = [[f"Band_0_{k}.npy", *self.pin(self.bank / f"Band_0_{k}.npy")] for k in ("wt", "wr", "tdw", "bkgw")]
        else:
            shared += [["--ratio", *self.pin(ratio)]]
            argv = ["--rung", "L-5D-PV", "--arm", "e", "--features", "all", "--estimator-seed", "42", "--threads", "1", "--iters", "2"]
        return [run, "weight" if swap else run, str(first), writer, FIVE, *map(json.dumps, (swap, limit, known or {"weights": False, "xsec": None}, shared, own, self.pin(released or self.released), argv))]

    def real_row(self, run, own, flux):
        """A row of the real list with made-up files in place of the real ones. Its options stay, except for the number of threads."""
        c = self.real[run]
        kind = {"--npz": self.f, "--bkg": self.b, "--bank": self.bank / "cv.npz", "--flux-universe-file": flux, "--ratio": self.d / "one.json"}
        c[7] = json.dumps({"weights": False, "xsec": None})
        c[8] = json.dumps([[n, *self.pin(kind[n])] for n, _, _ in json.loads(c[8])])
        c[9] = json.dumps([[n, *self.pin(own[n.removesuffix(".npy").removeprefix(run.removeprefix("S1_") + "_")])] for n, _, _ in json.loads(c[9])])
        c[10] = json.dumps(self.pin(self.released))
        argv = json.loads(c[11])
        argv[argv.index("--threads") + 1] = "1"
        return [*c[:2], "1", *c[3:11], json.dumps(argv)]

    def test_every_kind_of_run_from_the_real_list(self):
        """A flux, a model and a detector variation and a starting shape, each to its end, with the real list's options. The login step runs this in the job's own
        clone, so a program file that is missing there stops the submit."""
        import ROOT
        ROOT.gROOT.SetBatch(True)
        self.real = {x.split("\t")[0]: x.split("\t") for x in REAL.read_text().splitlines()[1:]}
        cv = np.linspace(5e-8, 7e-8, len(EDGES[0]) - 1)
        mine = cv * np.linspace(0.9, 1.2, cv.size)
        flux = self.d / "flux.root"
        f = ROOT.TFile.Open(str(flux), "RECREATE")
        one, many = ROOT.TH1D("hFluxCV", "", cv.size, 0, cv.size), ROOT.TH2D("hFluxUniv", "", cv.size, 0, cv.size, 100, 0, 100)
        for b in range(cv.size):
            one.SetBinContent(b + 1, cv[b])
            for u in range(100):
                many.SetBinContent(b + 1, u + 1, mine[b] if u == 3 else cv[b])
        one.Write()
        many.Write()
        f.Close()
        (self.d / "one.json").write_text(json.dumps({"schema": "pvl-ratio/1", "axes": ["pt", "pz", "eavail", "q3", "W"], "r": np.ones(SHAPE).ravel().tolist()}))
        own = {k: self.bank / f"Band_0_{k}.npy" for k in ("wt", "wr", "tdw", "bkgw")}
        plain = {**own, "wt": self.d / "wt.npy", "denom_nd": self.d / "denom.npy"}
        np.save(plain["wt"], self.w.astype(np.float32))
        np.save(plain["denom_nd"], np.histogramdd(self.gen, bins=EDGES, weights=self.w)[0])
        runs = {"S1_Flux_3": ("own-weights", own), "S1_MaRES_0": ("own-weights", own), "S1_GEANT_Neutron_0": ("detector", plain), "ms139_nuwro": ("starting-shape", {})}
        rc, got = self.batch([self.real_row(r, files, flux) for r, (_, files) in runs.items()], self.map)
        self.assertEqual((rc, {r: (x["class"], x["state"]) for r, x in got.items()}), (0, {r: (c, "PASS") for r, (c, _) in runs.items()}))
        with tarfile.open(self.d / "out/part-0.tar") as t:
            names = t.getnames()
        x, z = {}, {}
        for r in runs:
            name, = [n for n in names if n.startswith(f"{r}/product/") and n.endswith(".npz")]
            with np.load(io.BytesIO(self.in_tar(name))) as p, np.load(io.BytesIO(self.in_tar(f"{r}/record.added.npz"))) as q:
                x[r], z[r] = p["xsec_flat"].reshape(SHAPE), (str(q["run"]), int(q["flux_universe"]), q["flux"].tolist())
        self.assertEqual(z, {r: (r, 3 if r == "S1_Flux_3" else -1, (mine if r == "S1_Flux_3" else cv).tolist()) for r in runs})
        # the flux and the model variation have the same made-up weights, so they differ by the flux alone
        np.testing.assert_allclose(x["S1_Flux_3"] * (mine / cv)[:, None, None, None, None], x["S1_MaRES_0"], rtol=1e-12, atol=0)

    def batch(self, rows, the_map=None, map_sha=None, select="first"):
        (self.d / "runs.tsv").write_text("\n".join("\t".join(r) for r in [FB.COLUMNS, *rows]) + "\n")
        for x in ("mem", "out"):
            (self.d / x).mkdir()
        # the member runs in a process of its own, so the made-up bank's number of events without q3 must reach it
        (self.d / "member.py").write_text(f"import sys\nsys.path.insert(0, {str(HERE)!r})\nimport fv_member as FV, s5p_universe, pvl_lib, numpy as np\ns5p_universe.SENTINEL_ROWS = {N_NONE}\n"
                                          f"pvl_lib.FINE = dict(zip(('pt', 'pz', 'eavail', 'q3', 'W'), map(np.array, {[e.tolist() for e in EDGES]!r})))\nsys.exit(FV.main(sys.argv[1:]))\n")
        given = [] if the_map is None else ["--map", str(the_map), "--map-sha256", map_sha or sha_and_reset(the_map)]
        rc = quiet(FB.main, ["--runs", str(self.d / "runs.tsv"), "--select", select, "--part", "0/1", "--out", str(self.d / "out"), "--store", str(self.store), "--lanes", "4", "--last-start", "100",
                             "--memory", str(self.d / "mem"), "--member", str(self.d / "member.py"), "--launcher-json", "[]", "--poll", "0.05", *given])
        self.assertEqual(list((self.d / "mem").iterdir()), [])
        lines = (self.d / "out/part-0.tsv").read_text().splitlines()
        return rc, {x.split("\t")[0]: dict(zip(lines[0].split("\t"), x.split("\t"), strict=True)) for x in lines[1:]}

    def in_tar(self, name):
        with tarfile.open(self.d / "out/part-0.tar") as t:
            return t.extractfile(name).read()

    def test_the_swap_gives_what_a_bank_with_own_weights_gives(self):
        """Against version 2's unchanged program on a bank whose truth weights are right from the start. Without the swap the limit on c stops the run."""
        good = self.d / "good"
        good.mkdir()
        for p in self.bank.iterdir():
            shutil.copy(p, good / p.name)
        np.save(good / "Band_0_wt.npy", self.own)
        self.assertEqual(quiet(s5p_universe.main, self.variation(self.d / "direct", good)), 0)
        self.assertEqual(quiet(s5p_universe.main, self.variation(self.d / "old")), 0)
        want, old = (np.load(self.d / x / "S1_Band_0.npz")["xsec_flat"] for x in ("direct", "old"))
        self.assertFalse(np.array_equal(want, old))
        before = {p.name: (sha_and_reset(p), p.stat().st_atime) for p in self.bank.iterdir()}
        rc, got = self.batch([self.row("new", 1, 1, 1e-3), self.row("as-before", 1, 0, None, {"weights": False, "xsec": FV.sha(old)}), self.row("not-swapped", 1, 0, 1e-3)], self.map)
        self.assertEqual((rc, [got[x]["state"] for x in ("new", "as-before", "not-swapped")]), (1, ["PASS", "PASS", "exit 1"]))
        self.assertEqual((got["new"]["xsec_sha256"], got["as-before"]["xsec_sha256"]), (FV.sha(want), FV.sha(old)))
        self.assertEqual((got["new"]["own_wt_sha256"], got["as-before"]["own_wt_sha256"]), (sha(good / "Band_0_wt.npy"), "-"))
        rec = {x: json.loads(self.in_tar(f"{x}/record.json")) for x in got}
        self.assertEqual(rec["new"]["bank_weight_sha256"]["wt"], sha(good / "Band_0_wt.npy"))
        self.assertLess(rec["new"]["controls"]["completeness"]["max_off_one"], 1e-6)
        self.assertGreater(rec["not-swapped"]["controls"]["completeness"]["max_off_one"], 1e-2)
        self.assertEqual({p.name: (sha_and_reset(p), p.stat().st_atime) for p in self.bank.iterdir()}, before)
        w = np.load(self.store / "weight/S1_Band_0.w.npz")["w"].astype(float)
        with np.load(io.BytesIO(self.in_tar("new/record.added.npz"))) as z:
            self.assertEqual([str(z[k]) for k in ("run", "product_sha256", "weights_sha256", "own_wt_sha256", "flux_universe")],
                             ["new", hashlib.sha256(self.in_tar("new/product/S1_Band_0.npz")).hexdigest(), sha(self.store / "weight/S1_Band_0.w.npz"), sha(good / "Band_0_wt.npy"), "-1"])
            want = np.histogram2d(self.gen[self.none, 0], self.gen[self.none, 1], bins=[common.UNION_PT, EDGES[1]], weights=w[self.none])[0]
            np.testing.assert_allclose(z["sum"], want, rtol=1e-6, atol=0)

    def test_the_swap_in_two_variables(self):
        """The same through the batch program with the real member in pT and p-parallel, against the member alone on a bank whose truth weights are right from the start.
        Without the swap the member stops, because the events' weights aren't the file's truth denominator."""
        good = self.d / "good"
        good.mkdir()
        for p in self.bank.iterdir():
            shutil.copy(p, good / p.name)
        np.save(good / "Band_0_wt.npy", self.own)
        alone = self.d / "alone.json"
        self.assertEqual(quiet(FV.main, ["run", "--variables", "pt,pz", "--writer", "s5p_universe", "--record", str(alone), "--released", str(self.released), "--expect-released-sha256", sha(self.released),
                                         "--", *self.variation(self.d / "direct", good)]), 0)
        rows = [self.row("new", 1, 1, None), self.row("not-swapped", 1, 0, None)]
        for r in rows:
            r[FB.COLUMNS.index("variables")] = "pt,pz"
        rc, got = self.batch(rows, self.map)
        self.assertEqual((rc, [got[x]["state"] for x in ("new", "not-swapped")]), (1, ["PASS", "exit 1"]))
        self.assertIn("the truth-passing rows are not the file's truth denominator", self.in_tar("not-swapped/log.txt").decode())
        rec = json.loads(self.in_tar("new/record.json"))
        self.assertEqual((got["new"]["own_wt_sha256"], rec["bank_weight_sha256"]["wt"]), (sha(good / "Band_0_wt.npy"),) * 2)
        self.assertEqual(rec["xsec_sha256"], json.loads(alone.read_text())["xsec_sha256"])

    def test_a_wrong_map_stops_the_batch(self):
        with self.assertRaises(SystemExit):
            self.batch([self.row("new", 1, 1, 1e-3)])
        shutil.rmtree(self.d / "mem"), shutil.rmtree(self.d / "out")
        with self.assertRaises(FB.Bad):
            self.batch([self.row("new", 1, 1, 1e-3)], self.map, "0" * 64)
        self.assertEqual(list((self.d / "mem").iterdir()), [])
        shutil.rmtree(self.d / "mem"), shutil.rmtree(self.d / "out")
        short = self.d / "short.npz"
        np.savez(short, truth_row=np.arange(N - 1), missed=self.missed[1:])
        rc, got = self.batch([self.row("new", 1, 1, 1e-3)], short)
        self.assertEqual(rc, 1)
        self.assertIn("don't fit the map's", got["new"]["state"])

    def test_a_shifted_map_is_noticed(self):
        """Every missed event with its neighbour's weight: the limit on c stops it."""
        with np.load(self.map) as z:
            row = z["truth_row"].copy()
        row[self.missed] = np.roll(row[self.missed], 1)
        np.savez(self.d / "wrong.npz", truth_row=row, missed=self.missed)
        rc, got = self.batch([self.row("new", 1, 1, 1e-3)], self.d / "wrong.npz")
        self.assertEqual((rc, got["new"]["state"]), (1, "exit 1"))
        self.assertEqual([p for p in self.store.rglob("*") if p.is_file()], [])

    def test_a_starting_shape(self):
        """Weight 1 for every event gives the central cross section and the central sums of the events without a true q3."""
        ratio = self.d / "one.json"
        ratio.write_text(json.dumps({"schema": "pvl-ratio/1", "axes": ["pt", "pz", "eavail", "q3", "W"], "r": np.ones(SHAPE).ravel().tolist()}))
        rc, got = self.batch([self.row("one", 1, 0, 1e-3, {"weights": True, "xsec": FV.sha(self.plain)}, "pvl_unfold", ratio=ratio)])
        self.assertEqual((rc, got["one"]["state"]), (0, "PASS"))
        with np.load(io.BytesIO(self.in_tar("one/record.added.npz"))) as z:
            self.assertEqual((str(z["run"]), str(z["own_wt_sha256"]), int(z["flux_universe"])), ("one", "", -1))
            want = np.histogram2d(self.gen[self.none, 0], self.gen[self.none, 1], bins=[common.UNION_PT, EDGES[1]], weights=(self.push * self.w)[self.none])[0]
            np.testing.assert_allclose(z["sum"], want, rtol=1e-12, atol=0)
            np.testing.assert_array_equal(z["sum_stored"], z["sum_released"])


def sha_and_reset(p):
    """The sum of a made-up input, with its access time put back to a day long before its last change."""
    got = sha(p)
    os.utime(p, (1e9, 1.1e9))
    return got


if __name__ == "__main__":
    warnings.filterwarnings("ignore", message="X does not have valid feature names")
    unittest.main(warnings="ignore")
