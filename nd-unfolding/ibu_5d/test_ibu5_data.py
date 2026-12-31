#!/usr/bin/env python3
"""Tests of ibu5_data.py on made-up events, against a textbook unfolding written here (needs lightgbm, which the writers import; no real input, no NERSC).
python3 -B test_ibu5_data.py"""
import contextlib
import csv
import hashlib
import importlib
import io
import json
import shutil
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import ibu5_data as D  # noqa: E402
import test_ibu5_grid as TG  # noqa: E402

M, T, R, fv, fv_batch = D.M, D.T, D.R, D.fv, D.fv_batch
EDGES, CELLS, TT, NAMES = TG.EDGES, TG.OURS["cells"], TG.TT, fv.FIVE
S1 = TG.BENCH.lib.s1
N_DATA = 20_000
PUBLISHED_PT = [0, 0.075, 0.15, 0.25, 0.325, 0.4, 0.475, 0.55, 0.7, 0.85, 1.0, 1.25, 1.5, 2.5, 4.5]    # MINERvA's; our own rows end at 0.07, 0.33 and 0.47
DATA = ["--config", "R", "--iters", "5", "--construction", "data", "--pairs=-:-", "--tag", "data", "--threads", "1"]
CELL16 = R.Lib(R.load_config(R.CONFIGS["v2"]))


def file_sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def coarse_edges(grid):
    c = {"fine": None, "2x2x2": S1.H2_EDGES, "3x3x3": S1.J_EDGES, "own": S1.H2_EDGES}[grid]
    return EDGES if c is None else [np.asarray(c[k], float) for k in NAMES] if grid == "own" else [EDGES[0], EDGES[1], *(np.asarray(c[k], float) for k in ("eavail", "q3", "W"))]


def textbook(a, b, grid="2x2x2", w_truth=None, w_reco=None, counts=None, w_bkg=None, denom=None, measured_grid=None):
    """D'Agostini's update, event by event: the cross section in fine bins, and every array of the pass-back. The completeness always comes from ``a``'s own weights or w_truth."""
    te, me = coarse_edges(grid), coarse_edges(measured_grid or grid)
    nt, nm, n = (int(np.prod([len(e) - 1 for e in x])) for x in (te, me, EDGES))
    wt, wr = a["w_truth"] if w_truth is None else w_truth, a["w_reco"] if w_reco is None else w_reco
    fine = TT.bins(a["MCgen"], EDGES)
    true = np.where(fine >= 0, TT.bins(a["MCgen"], te), -1)
    reco = np.where(a["pass_reco"], TT.bins(a["MCreco"], me, False), -1)
    hist = lambda c, w, m: np.bincount(c[c >= 0], weights=np.broadcast_to(np.asarray(w, float), c.shape)[c >= 0], minlength=m)  # noqa: E731
    y = hist(TT.bins(a["measured"], me, False), 1.0 if counts is None else counts, nm)
    back = hist(TT.bins(b["bkg_reco"], me, False), b["bkg_w"] if w_bkg is None else w_bkg, nm)
    known, prior, m = hist(np.where(true < 0, reco, -1), wr, nm), hist(true, wt, nt), np.flatnonzero((reco >= 0) & (true >= 0))
    p = np.divide(wr[m], prior[true[m]], out=np.zeros(m.size), where=prior[true[m]] > 0)
    t, eff = prior.copy(), hist(true[m], p, nt)
    for _ in range(5):
        fold = known + back + hist(reco[m], p * t[true[m]], nm)
        ratio = np.divide(y, fold, out=np.zeros(nm), where=fold > 0)
        t = np.where(eff > 0, t * hist(true[m], p * ratio[reco[m]], nt) / np.where(eff > 0, eff, 1), t)
    factor = np.divide(t, prior, out=np.zeros(nt), where=prior > 0)
    complete = hist(fine, a["w_truth"] if denom is None else wt, n) / np.where(a["denom_nd"].ravel() > 0, (a["denom_nd"] if denom is None else denom).ravel(), 1)
    events = hist(fine, wt * np.where(true >= 0, factor[np.maximum(true, 0)], 0), n)
    flux = np.asarray(a["flux"], float).ravel()[np.arange(n) // (n // (len(EDGES[0]) - 1))] * float(a["data_pot"]) * float(a["n_nucleons"])
    x = np.divide(events, complete, out=np.zeros(n), where=complete > 0) / flux * 1e4      # integrals over the fine bins
    per_event = np.where(fine >= 0, np.divide(x, hist(fine, wt, n), out=np.zeros(n), where=hist(fine, wt, n) > 0)[np.maximum(fine, 0)] * wt, 0)
    pt, pz = np.asarray(a["MCgen"][:, 0], float), np.asarray(a["MCgen"][:, 1], float)
    muon_bins = lambda edges: np.array([[per_event[(pt >= lo) & (pt < hi) & (pz >= p) & (pz < q)].sum() for p, q in zip(EDGES[1], EDGES[1][1:])] for lo, hi in zip(edges, edges[1:])]).ravel()  # noqa: E731
    return {"values": muon_bins(PUBLISHED_PT)[CELLS], "side": muon_bins(sorted({*PUBLISHED_PT, *EDGES[0]})), "x": x, "data": y, "background": back, "known": known, "simulated": prior, "unfolded": t,
            "predicted": known + back + hist(reco[m], p * t[true[m]], nm)}


def regions(x):
    """The sixteen regions of a cross section in fine bins."""
    fm = CELL16.s1a.fine_map(R.REPO / R.load_config(R.CONFIGS["v2"])["definition"]["path"])
    return np.array([x[fm.ravel() == c].sum() for c in range(16)])


def table(path):
    with open(path) as f:
        return list(csv.DictReader(f, delimiter="\t"))


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = Path(tempfile.mkdtemp()).resolve()
        cls.addClassCleanup(shutil.rmtree, cls.base)
        rng = np.random.default_rng(3)
        d, b = TG.made_up(40_000)
        gen, reco = np.asarray(d["MCgen"], np.float32), np.asarray(d["MCreco"], np.float32)
        gen[:2000, 0] = rng.choice(np.float32(sorted({*PUBLISHED_PT[:-1], *EDGES[0][:-1]})), 2000)     # on the edges of both sets of pT rows
        gen[2000:2080, 3:] = -9999.0                                              # no true q3 or W; some of them are reconstructed
        reco[np.flatnonzero(d["pass_reco"])[:3], 1] = np.float32(EDGES[1][-1])    # a measured value on the last edge isn't used
        w = np.asarray(d["w_truth"], float)
        measured = reco[rng.choice(len(gen), N_DATA)] * rng.normal(1, 0.05, (N_DATA, 5)).astype(np.float32)
        measured[::50, 4] = -9999.0                                               # measured without W: outside with five observables, inside with two
        counts = np.histogramdd(gen.astype(float), bins=EDGES, weights=w)[0]
        cls.a = {"MCgen": gen, "MCreco": reco, "measured": measured, "pass_reco": d["pass_reco"], "pass_truth": d["pass_truth"], "w_truth": w, "w_reco": np.asarray(d["w_reco"], float),
                 "flux": d["flux"], "data_pot": d["data_pot"], "n_nucleons": d["n_nucleons"], "denom_nd": counts * (1 + rng.random(counts.shape))}
        cls.b = {"bkg_reco": np.asarray(b["bkg_reco"], np.float32), "bkg_w": np.asarray(b["bkg_w"], float)}
        cls.files = cls.inputs("five")
        cls.released = cls.base / "released.w.npz"
        np.savez(cls.released, w=w.astype(np.float32), meta=np.array(json.dumps({"definition": "139", "table_sha256": "a" * 64, "n_rows": len(w), "input_npz_sha256": cls.files[2],
                                                                               "entry_sha256": hashlib.sha256(np.arange(len(w)).astype("<u4").tobytes()).hexdigest()})))

    @classmethod
    def inputs(cls, name, d=5):
        a, edges = dict(cls.a), EDGES[:d]
        for k in ("MCgen", "MCreco", "measured"):
            a[k] = a[k][:, :d]
        if d < 5:
            a["denom_nd"] = np.histogramdd(a["MCgen"].astype(float), bins=edges, weights=a["w_truth"])[0]
        f, bk = cls.base / f"{name}.npz", cls.base / f"{name}-bkg.npz"
        np.savez(f, **a, measured_weights=np.ones(N_DATA), nedges=d, axes=np.array(NAMES[2:d]), **{f"edges_{i}": e for i, e in enumerate(edges)})
        reco = cls.b["bkg_reco"][:, :d]
        np.savez(bk, bkg_reco=reco, bkg_w=cls.b["bkg_w"], bkg_nd=np.histogramdd(reco.astype(float), bins=edges, weights=cls.b["bkg_w"])[0], meta=np.array(json.dumps({"npz_sha256": file_sha(f)})))
        return f, bk, file_sha(f), file_sha(bk)

    def setUp(self):
        self.d = Path(tempfile.mkdtemp(dir=self.base))
        self.enterContext(mock.patch.object(importlib.import_module("s5p_universe"), "SENTINEL_ROWS", 0))
        self.choice = self.d / "choice.json"
        self.enterContext(mock.patch.object(D, "CHOICE", self.choice))
        self.choose()

    def choose(self, chosen="2x2x2", **change):
        self.choice.write_text(json.dumps({"schema": "ibu5-grid-choose/1", "rules": M.RULES, "code_sha256": {"nd-unfolding/ibu_5d/ibu5_grid.py": D.GRID_PROGRAM}, "chosen": chosen} | change))

    def variation(self, name, argv, writer="s5p_numerics", rows=None, files=None, variables="pt,pz,eavail,q3,W"):
        """(exit code, record or what was said, the stored arrays)"""
        d, (f, b, fs, bs) = self.d / name, files or self.files
        (d / "store").mkdir(parents=True)
        given = ["--released", str(self.released), "--expect-released-sha256", file_sha(self.released)] if rows is None else ["--rows", str(rows)]
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()) as err:
            rc = D.main(["run", "--variables", variables, "--writer", writer, "--record", str(d / "record.json"), "--run", name, *given, "--weights-dir", str(d / "store"),
                         "--", *argv, "--npz", str(f), "--expect-npz-sha256", fs, "--bkg", str(b), "--expect-bkg-sha256", bs, "--out", str(d / ("out.npz" if writer == "pvl_unfold" else "out"))])
        if not (d / "record.json").is_file():
            return rc, err.getvalue(), None
        rec = json.loads((d / "record.json").read_text())
        return rc, rec, dict(np.load(rec["weights"]["path"])) if rec["weights"] else None

    def same(self, got, want):
        np.testing.assert_allclose(got["values"], want["values"], rtol=1e-9, atol=0)
        np.testing.assert_allclose(got["side"], want["side"], rtol=1e-9, atol=0)
        np.testing.assert_allclose(got["regions"], regions(want["x"]), rtol=1e-9, atol=0)


class One(Base):
    def test_the_central_value_in_every_grid_with_the_arrays_for_the_pass_back(self):
        for grid in M.GRIDS:
            self.choose(grid)
            with mock.patch.object(D, "CENTRAL", f"c-{grid}"):
                rc, rec, got = self.variation(f"c-{grid}", DATA)
            self.assertEqual((rc, rec["verdict"], rec["grid"], rec["choice_sha256"], rec["iterations"]), (0, "PASS", grid, file_sha(self.choice), 5), rec)
            want = textbook(self.a, self.b, grid)
            self.same(got, want)
            for k in ("data", "background", "known", "simulated", "unfolded", "predicted"):
                np.testing.assert_allclose(got[k], want[k], rtol=1e-9, atol=1e-9, err_msg=k)
                self.assertGreater(want[k].sum(), 0)
            np.testing.assert_array_equal(got["empty"], np.flatnonzero(want["simulated"] == 0))
            self.assertEqual(rec["facts"]["true bins without simulated events"], len(got["empty"]))
            np.testing.assert_allclose(got["own_grid_regions"], regions(textbook(self.a, self.b, "own", measured_grid="fine")["x"]), rtol=1e-9, atol=0)
            np.testing.assert_array_equal(got["bin_of_fine_bin"], TG.BENCH.grids[grid][0])
            for k, e in zip(NAMES, EDGES):
                np.testing.assert_array_equal(got[f"edges_{k}"], e)
        self.assertEqual(rec["facts"]["events"]["data"], int((TT.bins(self.a["measured"], EDGES, False) >= 0).sum()))
        true, reco = TT.bins(self.a["MCgen"], EDGES), np.where(self.a["pass_reco"], TT.bins(self.a["MCreco"], EDGES, False), -1)
        self.assertEqual(rec["facts"]["simulated events reconstructed in the grid without a true bin"], int(((true < 0) & (reco >= 0)).sum()))

    def test_the_own_grid_is_ref_g1s_own_test_bit_for_bit(self):
        exp = dict(T.ne.s5n_pseudo.build_data(self.a | {"edges": EDGES}, self.b))
        b = D.Bins(exp, "2x2x2")
        got = D.unfold(exp, b, True)[0]
        cfg = R.load_config(R.CONFIGS["v2"])
        contract = CELL16.ibu1_cfg["contract"]
        world = R.worlds(CELL16, cfg, exp, json.loads((T.REPO / contract["path"]).read_text()))[1]
        want = R.unfold_experiment(world, R.full_half(len(exp["w_truth"]), exp["w_truth"], exp["w_reco"]), exp, [5])[0]["F_fold"][0]
        np.testing.assert_array_equal(got["own_grid_regions"], want)

    def test_a_shifted_file(self):
        n = len(self.a["w_truth"])
        rc, rec, got = self.variation("lat_X_0", DATA, rows=n)
        self.assertEqual((rc, rec["controls"]["rows"], set(got)), (0, {"n": n, "pass": True}, {"values", "side", "regions", "meta"}))
        self.same(got, textbook(self.a, self.b))
        rc, rec, got = self.variation("rows", DATA, rows=n - 1)
        self.assertEqual((rc, rec["verdict"], got), (1, "FAIL", None))

    def universe(self, r, rb):
        a, bank = self.a, self.d / "bank"
        bank.mkdir()
        np.savez(bank / "cv.npz", **{k: a[k] for k in ("MCgen", "MCreco", "measured", "pass_reco", "pass_truth")}, bkg_cols=self.b["bkg_reco"])
        w = {"wt": a["w_truth"] * r, "wr": a["w_reco"] * r, "bkgw": self.b["bkg_w"] * rb}
        w["denom_nd"] = 1.5 * np.histogramdd(a["MCgen"].astype(float), bins=EDGES, weights=w["wt"])[0]
        for k, v in w.items():
            np.save(bank / f"Band_0_{k}.npy", v)
        return w, bank, ["--config", "R", "--iters", "5", "--threads", "1", "--tag", "S1", "--universes", "Band:0", "--bank", str(bank), "--weights-dir", str(bank)]

    def test_a_weight_variation(self):
        rng = np.random.default_rng(5)
        w, bank, argv = self.universe(rng.uniform(0.8, 1.2, len(self.a["w_truth"])), rng.uniform(0.8, 1.2, len(self.b["bkg_w"])))
        rc, rec, got = self.variation("S1_Band_0", argv, writer="s5p_universe")
        self.assertEqual((rc, rec["verdict"]), (0, "PASS"), rec)
        self.same(got, textbook(self.a, self.b, w_truth=w["wt"], w_reco=w["wr"], w_bkg=w["bkgw"], denom=w["denom_nd"]))
        self.assertEqual(rec["bank_weight_sha256"], {k: file_sha(bank / f"Band_0_{k}.npy") for k in w})
        argv[argv.index("--universes"):argv.index("--universes") + 2] = ["--universes=Band:0"]
        self.assertIn("stand alone", self.variation("other", argv, writer="s5p_universe")[1])

    def generator(self, name, r):
        ratio = self.d / f"{name}.json"
        ratio.write_text(json.dumps({"schema": "pvl-ratio/1", "axes": list(NAMES), "r": r.ravel().tolist()}))
        return self.variation(name, ["--rung", "L-5D-PV", "--arm", "e", "--features", "all", "--estimator-seed", "42", "--threads", "1", "--iters", "5", "--ratio", str(ratio),
                                     "--expect-ratio-sha256", file_sha(ratio)], writer="pvl_unfold")

    def test_another_generator(self):
        cells = [len(e) - 1 for e in EDGES]
        central, one = self.variation("central", DATA)[2], self.generator("one", np.ones(cells))
        self.assertEqual(one[0], 0, one[1])
        self.assertTrue(np.array_equal(one[2]["values"], central["values"]))    # Tune v1 must be the central value, bit for bit
        r, fine = np.random.default_rng(7).uniform(0.5, 2.0, cells), TT.bins(self.a["MCgen"], EDGES)
        rc, rec, got = self.generator("other", r)
        self.assertEqual((rc, rec["verdict"]), (0, "PASS"))
        f = np.where(fine >= 0, r.ravel()[np.maximum(fine, 0)], 1.0)            # the events without a true q3 or W keep their weight: they are known, not unfolded
        denom = self.a["denom_nd"] * r
        self.same(got, textbook(self.a, self.b, w_truth=self.a["w_truth"] * f, w_reco=self.a["w_reco"] * f, denom=denom))

    def test_refusals(self):
        change = lambda x: [x if y == "--pairs=-:-" else y for y in DATA]  # noqa: E731
        for pairs in ("--pairs=3:-", "--pairs=-:101", "--pairs"):
            self.assertIn("rounding step", self.variation(f"x{pairs[-3:]}", change(pairs))[1])
        self.assertIn("all five observables", self.variation("two", DATA, files=self.inputs("two", 2))[1])
        self.assertIn("only all five", self.variation("muon", DATA, variables="pt,pz")[1])

    def test_nothing_runs_without_a_chosen_grid(self):
        for change in ({"schema": "x"}, {"rules": "x"}, {"code_sha256": {}}, {"chosen": None}, {"chosen": "own"}):
            self.choose(**change)
            with mock.patch.object(D, "experiment", side_effect=AssertionError("went on")):
                rc, said, _ = self.variation(f"c{len(str(change))}{list(change)[0]}", DATA)
            self.assertEqual((rc, said[:7]), (1, "refused"), change)
        self.choose()
        with mock.patch.object(D, "GRID_PROGRAM", "0" * 64):
            self.assertIn("isn't the one", self.variation("program", DATA)[1])
        self.choice.unlink()
        self.assertIn("hasn't been chosen", self.variation("none", DATA)[1])

    def test_a_failed_check_leaves_no_result(self):
        real = M.unfold
        with mock.patch.object(M, "unfold", lambda *a: (lambda x: (x[0], x[1] * (1 + 1e-9)))(real(*a))):
            rc, rec, got = self.variation("off", DATA)
        self.assertEqual((rc, rec["verdict"], got), (1, "FAIL", None))
        self.assertFalse(rec["controls"]["the simulation gives itself back"]["pass"])
        with mock.patch.object(D.Bins, "sides", lambda *a, real=D.Bins.sides: real(*a) * (1 + 1e-9)):
            rc, rec, got = self.variation("lost", DATA)
        self.assertEqual((rc, rec["verdict"], got), (1, "FAIL", None))
        self.assertEqual({k for k, v in rec["controls"].items() if not v["pass"]}, {"the parts add up to our own pT rows"})
        with mock.patch.object(D, "OWN", D.PUBLISHED):
            self.assertIn("in the part of its own pT row", self.variation("row", DATA)[1])
        with mock.patch.object(D.ibu1, "extract", lambda w, e, c, real=D.ibu1.extract: np.where(np.arange(65856) // 294 == CELLS[-1], 0, real(w, e, c))), np.errstate(invalid="ignore"):
            rc, rec, got = self.variation("zero", DATA)
        self.assertEqual((rc, rec["verdict"], rec["controls"]["finite and positive"]["pass"], got), (1, "FAIL", False, None))
        self.assertEqual(list((self.d / "off/store").iterdir()), [])


class Replicas(Base):
    def runs(self):
        f, b, fs, bs = self.files
        shared, rel = [["--npz", str(f), fs], ["--bkg", str(b), bs]], [str(self.released), file_sha(self.released)]
        rows = [{"run": "lat_Shift_0_b-_j-", "class": "shifted", "first": "1", "shared": shared, "released": {"rows": len(self.a["w_truth"])}, "argv": DATA, "variables": ",".join(NAMES)},
                {"run": "data_b{B}_j{J}", "class": "replica", "first": "1", "shared": shared, "released": rel, "argv": [x.replace("-:-", "{B}:{J}") for x in DATA], "variables": "pt,pz"}]
        path = self.d / "runs.tsv"
        with open(path, "w") as h:
            h.write("\t".join(fv_batch.COLUMNS) + "\n")
            for r in rows:
                r = {"writer": "s5p_numerics", "swap": 0, "limit": None, "known": {"weights": False, "xsec": None}, "own": []} | r
                h.write("\t".join(r[c] if isinstance(r[c], str) else json.dumps(r[c]) for c in fv_batch.COLUMNS) + "\n")
        return path

    def go(self, numbers, runs=None):
        out = Path(tempfile.mkdtemp(dir=self.d))
        with contextlib.redirect_stdout(io.StringIO()) as said, contextlib.redirect_stderr(io.StringIO()) as err:
            rc = D.main(["replicas", "--runs", str(runs or self.runs()), "--numbers", numbers, "--workers", "2", "--out", str(out), "--memory", str(self.d)])
        return rc, out, said.getvalue() + err.getvalue()

    def read(self, archive, name):
        with tarfile.open(archive) as t:
            return json.loads(t.extractfile(f"{name}/record.json").read()), dict(np.load(io.BytesIO(t.extractfile(f"{name}/{name}.w.npz").read())))

    def test_the_replicas_and_the_central_value(self):
        rc, out, said = self.go("1-3")
        self.assertEqual(rc, 0, said)
        tar, rows = out / "part-replicas-1-3.tar", table(out / "part-replicas-1-3.tsv")
        rec, got = self.read(tar, "central")
        self.same(got, textbook(self.a, self.b))
        self.assertIn("predicted", got)
        self.assertNotIn("replica", rec)
        self.assertEqual(sorted((r["run"], r["class"], r["state"]) for r in rows), [("central", "central", "PASS"), *((f"data_b{b}_j{100 + b}", "replica", "PASS") for b in (1, 2, 3))])
        paired = importlib.import_module("paired_replica")
        used = paired.used_rows({"edges": EDGES, "measured": self.a["measured"]}, self.b, range(5))
        version2 = T.ne.s5n_pseudo.bootstrap_replica(T.ne.s5n_pseudo.build_data(self.a | {"edges": EDGES}, self.b), 2)
        for b in (1, 2, 3):
            rec, got = self.read(tar, f"data_b{b}_j{100 + b}")
            n = paired.numbers(b, used, len(self.a["w_truth"]))
            draw, a = {k: np.maximum(v, 0).astype(float) for k, v in n.items()}, self.a
            self.same(got, textbook(a, self.b, w_truth=a["w_truth"] * draw["simulation"], w_reco=a["w_reco"] * draw["simulation"], counts=draw["data"], w_bkg=self.b["bkg_w"] * draw["background"]))
            self.assertEqual((rec["replica"]["replica"], rec["replica"]["numbers_sha256"]["data"]), (b, D.sha(n["data"].astype("<i8"))))
            self.assertEqual(rec["replica"]["rows"]["data"]["only_fewer_variables"], 0)
            self.assertIn(f"--pairs={b}:{100 + b}", rec["writer_argv"])
            if b == 2:                                                             # our result's own replica, not only paired_replica.py's
                np.testing.assert_array_equal(version2["obs_counts"], draw["data"][used["data"]["five"]])
        self.assertEqual(list(self.d.glob("ibu5d.*")), [])

    def test_a_later_part_and_a_failed_replica(self):
        real = D.unfold

        def broken(exp, b, everything=False):
            if (exp["obs_counts"] != 1).any() and exp["obs_counts"][:9].tolist() == second[:9].tolist():
                raise ValueError("made up")
            return real(exp, b, everything)
        paired = importlib.import_module("paired_replica")
        used = paired.used_rows({"edges": EDGES, "measured": self.a["measured"]}, self.b, range(5))
        second = paired.numbers(2, used, 10)["data"][used["data"]["five"]].astype(float)
        with mock.patch.object(D, "unfold", broken):
            rc, out, said = self.go("2-3")
        self.assertEqual((rc, "1 of 2 passed" in said), (1, True))
        self.assertEqual({r["run"]: r["state"] for r in table(out / "part-replicas-2-3.tsv")}, {"data_b2_j102": "ValueError: made up", "data_b3_j103": "PASS"})

    def test_a_variation_through_the_batch_program(self):
        runs, out, store = self.runs(), self.d / "out", self.d / "store"
        out.mkdir()
        store.mkdir()
        lines = runs.read_text().splitlines(keepends=True)
        runs.write_text("".join(lines[:-1]))                        # the list of the variations has no row for the replicas
        starter = self.d / "member.py"                              # the member runs in a process of its own, where only this file can name the made-up choice
        starter.write_text(f"import sys\nfrom pathlib import Path\nsys.path.insert(0, {str(HERE)!r})\nimport ibu5_data\nibu5_data.CHOICE = Path({str(self.choice)!r})\nsys.exit(ibu5_data.main(sys.argv[1:]))\n")
        with contextlib.redirect_stdout(io.StringIO()) as said:
            rc = fv_batch.main(["--runs", str(runs), "--select", "first", "--part", "0/1", "--out", str(out), "--store", str(store), "--lanes", "1", "--last-start", "100", "--memory", str(self.d),
                                "--member", str(starter), "--launcher-json", "[]", "--poll", "0.1"])
        self.assertEqual(rc, 0, said.getvalue())
        row, = table(out / "part-0.tsv")
        with tarfile.open(out / "part-0.tar") as t:
            rec = json.loads(t.extractfile(f"{row['run']}/record.json").read())
        stored = store / "shifted" / "lat_Shift_0_b-_j-.w.npz"
        self.same(dict(np.load(stored)), textbook(self.a, self.b))
        self.assertEqual((row["state"], row["w_sha256"], row["weights_sha256"], rec["weights"]["sha256"]), ("PASS", rec["w_sha256"], file_sha(stored), file_sha(stored)))

    def test_refusals(self):
        self.assertIn("replicas 0-3", self.go("0-3")[2])
        runs = self.runs()
        runs.write_text(runs.read_text().replace(self.files[2], "0" * 64))
        self.assertIn("has sha256", self.go("1-1", runs)[2])
        self.choice.unlink()
        self.assertIn("hasn't been chosen", self.go("1-1")[2])


if __name__ == "__main__":
    unittest.main()
