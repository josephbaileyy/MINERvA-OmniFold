#!/usr/bin/env python3
"""Tests of ibu2.py on made-up events, against a textbook unfolding written here (needs lightgbm, which the writers import; no real input, no NERSC).

    python3 -I -B test_ibu2.py"""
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
import ibu2  # noqa: E402

fv, fv_batch, common = ibu2.fv, ibu2.fv_batch, ibu2.common

PZ = np.array([1.5, 2, 2.5, 3, 3.5, 4, 4.5, 5, 6, 7, 8, 9, 10, 15, 20, 40, 60.])
EDGES = [np.asarray(common.OUR_PT), PZ, np.array([0.0, 0.4, 3.0]), np.array([0.0, 0.8, 5.0]), np.array([0.0, 1.8, 5.0])]
AXES = ("pt", "pz", "eavail", "q3", "W")
N_MC, N_DATA, N_BKG, NONE = 40000, 20000, 3000, 80


def file_sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def events(rng, n):
    return np.column_stack([rng.gamma(2.0, 0.4, n), 1.5 + rng.gamma(1.5, 6.0, n), rng.exponential(0.8, n), rng.gamma(2.0, 0.6, n), 0.9 + rng.exponential(0.8, n)]).astype(np.float32)


def place(x, edges, top):
    """Each value's bin by comparing it with every edge, -1 outside; ``top``: the last edge belongs to the last bin."""
    x, out = np.asarray(x, float), np.full(len(x), -1)
    for i, (lo, hi) in enumerate(zip(edges, edges[1:])):
        out[(x >= lo) & (x < hi)] = i
    if top:
        out[x == edges[-1]] = len(edges) - 2
    return out


def textbook(a, bkg, w_truth, w_reco, n_data, w_bkg, comp=None, k_max=10):
    """{(way, iterations): density in the bins of both pT grids}: D'Agostini's formula in loops over the bins, without a line of ibu2.py."""
    pub, side, own = common.PUB_PT, common.UNION_PT, common.OUR_PT
    n, nz = len(pub) - 1, len(PZ) - 1

    def two(x, top, pt=pub):
        i, k = place(x[:, 0], pt, top), place(x[:, 1], PZ, top)
        return np.where((i >= 0) & (k >= 0), i * nz + k, -1)
    t, r = np.where(a["pass_truth"], two(a["MCgen"], True), -1), np.where(a["pass_reco"], two(a["MCreco"], False), -1)
    y, B = np.zeros(n * nz), np.zeros(n * nz)
    for x, w, into in ((a["measured"], n_data, y), (bkg["bkg_reco"], w_bkg, B)):
        i = two(x, False)
        np.add.at(into, i[i >= 0], np.asarray(w, float)[i >= 0])
    truth, joint, known = np.zeros(n * nz), np.zeros((n * nz, n * nz)), np.zeros(n * nz)
    np.add.at(truth, t[t >= 0], w_truth[t >= 0])
    np.add.at(joint, (r[(r >= 0) & (t >= 0)], t[(r >= 0) & (t >= 0)]), w_reco[(r >= 0) & (t >= 0)])
    np.add.at(known, r[(r >= 0) & (t < 0)], w_reco[(r >= 0) & (t < 0)])
    P = joint / np.where(truth > 0, truth, 1)
    eff, out = P.sum(0), {}
    comp = w_truth if comp is None else comp
    gen, ok = a["MCgen"], a["pass_truth"]
    s_pt, o_pt, pz = (np.where(ok, place(gen[:, c], e, True), -1) for c, e in ((0, side), (0, own), (1, PZ)))
    for way, seen, extra in (("subtracted", np.where(y - B < 0, 0, y - B), known), ("added", y, known + B)):
        u = truth.copy()
        for k in range(1, k_max + 1):
            expected = P @ u + extra
            new = u.copy()
            for j in range(u.size):
                if eff[j] > 0:
                    good = expected > 0
                    new[j] = u[j] / eff[j] * np.sum(P[good, j] * seen[good] / expected[good])
            u = new
            if k not in (5, 10):
                continue
            x = np.zeros((len(side) - 1, nz))
            for i in range(len(side) - 1):
                p, o = max(j for j in range(n) if pub[j] <= side[i]), max(j for j in range(n) if own[j] <= side[i])
                for z in range(nz):
                    here = (s_pt == i) & (pz == z)
                    mine = (o_pt == o) & (pz == z)
                    if not here.any():
                        continue
                    c = comp[mine].sum() / a["true_counts"][o, z]
                    x[i, z] = u[p * nz + z] * w_truth[here].sum() / truth[p * nz + z] / c * 1e4 / (a["flux"][o] * a["n_nucleons"] * a["data_pot"]) \
                        / ((side[i + 1] - side[i]) * (PZ[z + 1] - PZ[z]))
            out[way, k] = x
    return out


def table(path):
    with open(path) as f:
        return list(csv.DictReader(f, delimiter="\t"))


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = Path(tempfile.mkdtemp()).resolve()
        cls.addClassCleanup(shutil.rmtree, cls.base)
        rng = np.random.default_rng(3)
        gen = events(rng, N_MC)
        gen[:3000, 0] = rng.choice(np.array(common.UNION_PT, np.float32), 3000)    # on the pT edges of both grids
        reco = (gen * rng.normal(1.0, 0.08, gen.shape)).astype(np.float32)
        pt, pr = np.ones(N_MC, bool), rng.random(N_MC) < 0.8
        gen[1000:1000 + NONE, 3:] = -9999.0                                       # no true q3 or W
        reco[np.flatnonzero(~pr)[::2]] = -9999.0                                  # the others keep values that nobody may use
        reco[np.flatnonzero(pr)[:3], 1] = 60.0                                    # a measured value on the last edge isn't used
        w = rng.uniform(0.2, 0.6, N_MC)
        measured, breco = events(rng, N_DATA), events(rng, N_BKG)
        measured[::50, 4] = breco[::40, 2] = -9999.0                              # used with two variables only
        breco[:200, :2] = [0.02, 45.0]                                            # more background than data here: a bin below zero
        dn = np.histogramdd(gen[:, :2].astype(float), bins=EDGES[:2], weights=w)[0]
        cls.a = {"MCgen": gen, "MCreco": reco, "measured": measured, "pass_reco": pr, "pass_truth": pt, "w_truth": w, "w_reco": w * rng.uniform(0.9, 1.1, N_MC),
                 "flux": rng.uniform(5e-8, 7e-8, len(EDGES[0]) - 1), "data_pot": 1.0e21, "n_nucleons": 3.0e30, "true_counts": dn}
        cls.b = {"bkg_reco": breco, "bkg_w": rng.uniform(0.1, 0.3, N_BKG)}
        cls.five, cls.two = cls.inputs("five", 5), cls.inputs("two", 2)
        entry = np.arange(N_MC)
        cls.released = cls.base / "released.w.npz"
        np.savez(cls.released, w=w.astype(np.float32), meta=np.array(json.dumps({"definition": "139", "table_sha256": "a" * 64, "n_rows": N_MC, "input_npz_sha256": cls.five[2],
                                                                               "entry_sha256": hashlib.sha256(entry.astype("<u4").tobytes()).hexdigest()})))
        ones = np.ones(N_DATA)
        cls.want = textbook(cls.a, cls.b, w, cls.a["w_reco"], ones, cls.b["bkg_w"])

    @classmethod
    def inputs(cls, name, d, more=1.0):
        """An event file and its background file with the first ``d`` variables. ``more``: how many true events there are for each one in the file."""
        a, edges = {k: v for k, v in cls.a.items() if k != "true_counts"}, EDGES[:d]
        for k in ("MCgen", "MCreco", "measured"):
            a[k] = a[k][:, :d]
        a |= {"measured_weights": np.ones(N_DATA), "denom_nd": np.histogramdd(a["MCgen"].astype(float), bins=edges, weights=a["w_truth"])[0] * more}
        f, b = cls.base / f"{name}.npz", cls.base / f"{name}-bkg.npz"
        np.savez(f, **a, nedges=d, axes=np.array(AXES[2:d]), **{f"edges_{i}": e for i, e in enumerate(edges)})
        reco = cls.b["bkg_reco"][:, :d]
        np.savez(b, bkg_reco=reco, bkg_w=cls.b["bkg_w"], bkg_nd=np.histogramdd(reco.astype(float), bins=edges, weights=cls.b["bkg_w"])[0], meta=np.array(json.dumps({"npz_sha256": file_sha(f)})))
        return f, b, file_sha(f), file_sha(b)

    def setUp(self):
        self.d = Path(tempfile.mkdtemp(dir=self.base))
        sentinels = mock.patch.object(importlib.import_module("s5p_universe"), "SENTINEL_ROWS", 0)
        fine = mock.patch.object(importlib.import_module("pvl_lib"), "FINE", dict(zip(AXES, EDGES)))
        for p in (sentinels, fine):
            p.start()
            self.addCleanup(p.stop)

    def files(self, files):
        f, b, fs, bs = files
        return ["--npz", str(f), "--expect-npz-sha256", fs, "--bkg", str(b), "--expect-bkg-sha256", bs]

    def variation(self, name, argv, writer="s5p_numerics", rows=None, files=None):
        """(exit code, record, the stored arrays)"""
        d = self.d / name
        (d / "store").mkdir(parents=True)
        given = ["--released", str(self.released), "--expect-released-sha256", file_sha(self.released)] if rows is None else ["--rows", str(rows)]
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()) as err:
            rc = ibu2.main(["run", "--variables", "pt,pz", "--writer", writer, "--record", str(d / "record.json"), "--run", name, *given, "--weights-dir", str(d / "store"),
                            "--", *argv, *self.files(files or self.five), "--out", str(d / ("out.npz" if writer == "pvl_unfold" else "out"))])
        if not (d / "record.json").is_file():
            return rc, err.getvalue(), None
        rec = json.loads((d / "record.json").read_text())
        return rc, rec, dict(np.load(rec["weights"]["path"])) if rec["weights"] else None

    def same(self, got, want):
        for i, way in enumerate(("subtracted", "added")):
            for j, k in enumerate((5, 10)):
                np.testing.assert_allclose(got["xsec"][i, j], want[way, k], rtol=1e-10, atol=0)


DATA = ["--config", "R", "--iters", "5", "--construction", "data", "--pairs=-:-", "--tag", "data", "--threads", "1"]


class One(Base):
    def test_the_central_value_is_the_textbook_one(self):
        rc, rec, got = self.variation("central", DATA)
        self.assertEqual((rc, rec["verdict"]), (0, "PASS"), rec)
        self.same(got, self.want)
        side = np.load(self.d / "central/record.side.npz")
        self.assertTrue(np.array_equal(side["xsec"], got["xsec"][0, 1]))
        self.assertEqual(rec["facts"]["events"]["data"], int(((place(self.a["measured"][:, 0], common.PUB_PT, False) >= 0) & (place(self.a["measured"][:, 1], PZ, False) >= 0)).sum()))

    def test_bins_below_zero_are_set_to_zero_and_counted(self):
        rec, got = self.variation("central", DATA)[1:]
        below = got["data"] - got["background"] < 0
        self.assertTrue(below[15])                                 # pT 0 to 0.075, p-parallel 40 to 60
        self.assertEqual(rec["facts"]["published bins below zero after the subtraction"], np.flatnonzero(below).tolist())
        self.assertAlmostEqual(rec["facts"]["their events, set to zero"], float((got["data"] - got["background"])[below].sum()))

    def test_a_file_made_again_with_two_variables(self):
        want, (rc, rec, got) = self.variation("five", DATA)[2], self.variation("two", DATA, rows=N_MC, files=self.two)
        self.assertEqual((rc, rec["controls"]["rows"]), (0, {"n": N_MC, "pass": True}))
        self.assertTrue(np.array_equal(got["xsec"], want["xsec"]))
        more = np.random.default_rng(9).uniform(1.0, 1.3, (len(EDGES[0]) - 1, len(PZ) - 1))
        got = self.variation("more", DATA, rows=N_MC, files=self.inputs("more", 2, more))[2]
        self.same(got, textbook(self.a | {"true_counts": self.a["true_counts"] * more}, self.b, self.a["w_truth"], self.a["w_reco"], np.ones(N_DATA), self.b["bkg_w"]))
        rc, rec, got = self.variation("rows", DATA, rows=N_MC - 1, files=self.two)
        self.assertEqual((rc, rec["verdict"], got), (1, "FAIL", None))
        self.assertEqual(self.variation("rows-five", DATA, rows=N_MC)[1]["verdict"], "FAIL")

    def universe(self, name, r, rb):
        a, bank = self.a, self.d / f"bank-{name}"
        bank.mkdir()
        np.savez(bank / "cv.npz", **{k: a[k] for k in ("MCgen", "MCreco", "measured", "pass_reco", "pass_truth")}, bkg_cols=self.b["bkg_reco"])
        w = {"wt": a["w_truth"] * r, "wr": a["w_reco"] * r, "bkgw": self.b["bkg_w"] * rb}
        w["denom_nd"] = np.histogramdd(a["MCgen"].astype(float), bins=EDGES, weights=w["wt"])[0]
        for k, v in w.items():
            np.save(bank / f"Band_0_{k}.npy", v)
        return w, bank, ["--config", "R", "--iters", "5", "--threads", "1", "--tag", "S1", "--universes", "Band:0", "--bank", str(bank), "--weights-dir", str(bank)]

    def test_a_weight_variation(self):
        rng = np.random.default_rng(5)
        w, bank, argv = self.universe("u", rng.uniform(0.8, 1.2, N_MC), rng.uniform(0.8, 1.2, N_BKG))
        rc, rec, got = self.variation("S1_Band_0", argv, writer="s5p_universe")
        self.assertEqual((rc, rec["verdict"]), (0, "PASS"))
        dn = np.histogramdd(self.a["MCgen"][:, :2].astype(float), bins=EDGES[:2], weights=w["wt"])[0]
        self.same(got, textbook(self.a | {"true_counts": dn}, self.b, w["wt"], w["wr"], np.ones(N_DATA), w["bkgw"]))
        self.assertEqual(rec["bank_weight_sha256"], {k: file_sha(bank / f"Band_0_{k}.npy") for k in w})

    def generator(self, name, r):
        ratio = self.d / f"{name}.json"
        ratio.write_text(json.dumps({"schema": "pvl-ratio/1", "axes": list(AXES), "r": r.ravel().tolist()}))
        return self.variation(name, ["--rung", "L-5D-PV", "--arm", "e", "--features", "all", "--estimator-seed", "42", "--threads", "1", "--iters", "5", "--ratio", str(ratio),
                                     "--expect-ratio-sha256", file_sha(ratio)], writer="pvl_unfold")

    def test_another_generator(self):
        cells = [len(e) - 1 for e in EDGES]
        central, one = self.variation("central", DATA)[2], self.generator("one", np.ones(cells))
        self.assertTrue(np.array_equal(one[2]["xsec"], central["xsec"]))        # Tune v1 must be the central value, bit for bit
        self.assertEqual(one[1]["ratio_rule"]["events without a true value"], NONE)
        r = np.random.default_rng(7).uniform(0.5, 2.0, cells)
        rc, rec, got = self.generator("other", r)
        self.assertEqual((rc, rec["verdict"]), (0, "PASS"))
        a, at = self.a, [place(self.a["MCgen"][:, k], e, True) for k, e in enumerate(EDGES)]
        inside = np.logical_and.reduce([i >= 0 for i in at])
        f = np.ones(N_MC)
        f[inside] = r[tuple(i[inside] for i in at)]
        for i in range(1000, 1000 + NONE):
            same = inside & (at[0] == at[0][i]) & (at[1] == at[1][i])
            if at[0][i] >= 0 and at[1][i] >= 0 and same.any():
                f[i] = np.sum(f[same] * a["w_truth"][same]) / np.sum(a["w_truth"][same])
        wt = a["w_truth"] * f
        dn = np.histogramdd(a["MCgen"][:, :2].astype(float), bins=EDGES[:2], weights=wt)[0]
        self.same(got, textbook(a | {"true_counts": dn}, self.b, wt, a["w_reco"] * f, np.ones(N_DATA), self.b["bkg_w"]))

    def test_refusals(self):
        self.assertIn("neither", self.variation("replica", ["--pairs=3:-" if x == "--pairs=-:-" else x for x in DATA])[1])
        w, bank, argv = self.universe("zero", np.ones(N_MC), np.ones(N_BKG))
        wt = np.where(self.a["MCgen"][:, 0] > 2.0, 0.0, w["wt"])     # bins whose reconstructed events have weight, and whose true ones have none
        np.save(bank / "Band_0_wt.npy", wt)
        np.save(bank / "Band_0_denom_nd.npy", np.histogramdd(self.a["MCgen"].astype(float), bins=EDGES, weights=wt)[0])
        self.assertIn("without truth weight", self.variation("S1_Band_0", argv, writer="s5p_universe")[1])
        with contextlib.redirect_stderr(io.StringIO()) as err:
            self.assertEqual(ibu2.main(["run", "--variables", "pt,pz,eavail,q3,W", "--writer", "s5p_numerics", "--record", str(self.d / "x"), "--run", "x", "--rows", "1", "--weights-dir", str(self.d),
                                        "--", "--npz", "x"]), 1)
        self.assertIn("only pT and p-parallel", err.getvalue())

    def test_a_failed_check_leaves_no_result(self):
        real = ibu2.iterate
        with mock.patch.object(ibu2, "iterate", lambda R, y, known, prior: {k: v * (1 + 1e-9) for k, v in real(R, y, known, prior).items()}):
            rc, rec, got = self.variation("off", DATA)
        self.assertEqual((rc, rec["verdict"], got), (1, "FAIL", None))
        self.assertFalse(rec["controls"]["the simulation gives itself back"]["pass"])
        self.assertEqual(list((self.d / "off/store").iterdir()), [])
        self.assertFalse((self.d / "off/record.side.npz").exists())


class Replicas(Base):
    """The list with its pattern row, the replicas, and a variation through fv_batch.py."""
    def reads(self, row, rec, side, want, xsec, b):
        """What the covariance program will read; test_ibu2_cov.py asks that program itself."""
        z = np.load(io.BytesIO(side))
        self.assertTrue(np.array_equal(z["xsec"], xsec))
        self.assertEqual((rec["run"], rec["side"]["sha256"], (rec.get("replica") or {}).get("replica")), (row["run"], hashlib.sha256(side).hexdigest(), b))

    def runs(self):
        f, b, fs, bs = self.five
        shared = [["--npz", str(f), fs], ["--bkg", str(b), bs]]
        rel = [str(self.released), file_sha(self.released)]
        two = [["--npz", str(self.two[0]), self.two[2]], ["--bkg", str(self.two[1]), self.two[3]]]
        rows = [{"run": "lat_Shift_0_b-_j-", "class": "shifted", "first": "1", "shared": two, "released": {"rows": N_MC}, "argv": DATA},
                {"run": "data_b{B}_j{J}", "class": "replica", "first": "1", "shared": shared, "released": rel, "argv": [x.replace("-:-", "{B}:{J}") for x in DATA]}]
        path = self.d / "runs.tsv"
        with open(path, "w") as h:
            h.write("\t".join(fv_batch.COLUMNS) + "\n")
            for r in rows:
                r = {"writer": "s5p_numerics", "variables": "pt,pz", "swap": 0, "limit": None, "known": {"weights": False, "xsec": None}, "own": []} | r
                h.write("\t".join(r[c] if isinstance(r[c], str) else json.dumps(r[c]) for c in fv_batch.COLUMNS) + "\n")
        return path

    def go(self, numbers, runs=None, **k):
        out = Path(tempfile.mkdtemp(dir=self.d))
        with contextlib.redirect_stdout(io.StringIO()) as said, contextlib.redirect_stderr(io.StringIO()) as err:
            rc = ibu2.main(["replicas", "--runs", str(runs or self.runs()), "--numbers", numbers, "--workers", "2", "--out", str(out), "--memory", str(self.d)])
        return rc, out, said.getvalue() + err.getvalue()

    def read(self, archive, name):
        with tarfile.open(archive) as t:
            rec = json.loads(t.extractfile(f"{name}/record.json").read())
            return rec, t.extractfile(f"{name}/record.side.npz").read(), dict(np.load(io.BytesIO(t.extractfile(f"{name}/{name}.w.npz").read())))

    def test_the_replicas_and_the_central_value(self):
        runs = self.runs()
        rc, out, said = self.go("1-3", runs)
        self.assertEqual(rc, 0, said)
        tar, rows = out / "part-replicas-1-3.tar", table(out / "part-replicas-1-3.tsv")
        self.same(self.read(tar, "central")[2], self.want)
        self.assertEqual(sorted(r["run"] for r in rows), ["data_b1_j101", "data_b2_j102", "data_b3_j103"])
        paired, pattern = importlib.import_module("paired_replica"), table(runs)[-1]
        used = paired.used_rows({"edges": EDGES, "measured": self.a["measured"]}, self.b, [0, 1])
        for row in rows:
            b = int(row["run"][6:].split("_")[0])
            rec, side, got = self.read(tar, row["run"])
            self.reads(row, rec, side, pattern, got["xsec"][0, 1], b)
            self.assertNotIn("response", got)
            n = paired.numbers(b, used, N_MC)
            draw = {k: np.maximum(v, 0).astype(float) for k, v in n.items()}
            a = self.a
            self.same(got, textbook(a, self.b, a["w_truth"] * draw["simulation"], a["w_reco"] * draw["simulation"], draw["data"], self.b["bkg_w"] * draw["background"], comp=a["w_truth"]))
            self.assertEqual(rec["replica"]["numbers_sha256"]["data"], ibu2.sha(n["data"].astype("<i8")))
            self.assertIn("not used", rec["replica"]["rounding_shift"])
        self.assertEqual([p.name for p in self.d.glob("ibu2d.*")], [])

    def test_a_later_part_has_no_central_value_and_the_same_replica(self):
        a, b = (self.go(x)[1] for x in ("1-2", "2-2"))
        with tarfile.open(b / "part-replicas-2-2.tar") as t:
            self.assertFalse(any(n.startswith("central") for n in t.getnames()))
        x, y = self.read(a / "part-replicas-1-2.tar", "data_b2_j102"), self.read(b / "part-replicas-2-2.tar", "data_b2_j102")
        self.assertEqual((x[0]["xsec_sha256"], x[0]["replica"]), (y[0]["xsec_sha256"], y[0]["replica"]))

    def test_a_failed_replica_is_in_the_table_and_the_others_go_on(self):
        real = ibu2.unfold

        def broken(exp, b):
            if (exp["obs_counts"] != 1).any() and exp["obs_counts"][:5].tolist() == second[:5].tolist():
                raise ValueError("made up")
            return real(exp, b)
        paired = importlib.import_module("paired_replica")
        used = paired.used_rows({"edges": EDGES, "measured": self.a["measured"]}, self.b, [0, 1])
        second = paired.numbers(2, used, 10)["data"][used["data"]["small"]].astype(float)
        with mock.patch.object(ibu2, "unfold", broken):
            rc, out, said = self.go("1-3")
        self.assertEqual(rc, 1)
        states = {r["run"]: r["state"] for r in table(out / "part-replicas-1-3.tsv")}
        self.assertEqual(states, {"data_b1_j101": "PASS", "data_b2_j102": "ValueError: made up", "data_b3_j103": "PASS"})

    def test_refusals(self):
        self.assertIn("replicas 0-3", self.go("0-3")[2])
        runs = self.runs()
        runs.write_text(runs.read_text().replace(self.five[2], "0" * 64))
        rc, _, said = self.go("1-1", runs)
        self.assertEqual(rc, 1)
        self.assertIn("has sha256", said)

    def test_a_variation_through_the_batch_program(self):
        runs, out, store = self.runs(), self.d / "out", self.d / "store"
        out.mkdir()
        store.mkdir()
        lines = runs.read_text().splitlines(keepends=True)
        runs.write_text("".join(lines[:-1]))                        # the list of the variations has no row for the replicas
        with contextlib.redirect_stdout(io.StringIO()) as said:
            rc = fv_batch.main(["--runs", str(runs), "--select", "first", "--part", "0/1", "--out", str(out), "--store", str(store), "--lanes", "1", "--last-start", "100", "--memory", str(self.d),
                                "--member", str(HERE / "ibu2.py"), "--launcher-json", "[]", "--poll", "0.1"])
        self.assertEqual(rc, 0, said.getvalue())
        row, = table(out / "part-0.tsv")
        want, = table(runs)
        with tarfile.open(out / "part-0.tar") as t:
            rec, side = (t.extractfile(f"{row['run']}/{x}").read() for x in ("record.json", "record.side.npz"))
        rec = json.loads(rec)
        stored = np.load(store / "shifted" / "lat_Shift_0_b-_j-.w.npz")
        self.reads(row, rec, side, want, stored["xsec"][0, 1], None)
        self.same(stored, self.want)
        self.assertEqual(file_sha(store / "shifted" / "lat_Shift_0_b-_j-.w.npz"), row["weights_sha256"])


if __name__ == "__main__":
    unittest.main()
