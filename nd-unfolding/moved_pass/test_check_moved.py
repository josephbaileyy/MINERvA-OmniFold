#!/usr/bin/env python3
"""check_moved.py on made-up files. Needs ROOT.   python -B test_check_moved.py"""
import contextlib
import hashlib
import importlib.util
import io
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("check_moved", os.environ.get("CHECK_MOVED", HERE / "check_moved.py"))
C = importlib.util.module_from_spec(spec)
spec.loader.exec_module(C)
try:
    import ROOT
except ImportError:
    ROOT = None
DATA_POT, MC_POT = 1.0612e21, 4.9784e21
POT, PERIODS = DATA_POT / MC_POT, ("1A", "1B", "1C")
SHIFTED = [f"Beam_Angle_X_{i}" for i in range(5)] + [f"Muon_Energy_MINOS_{i}" for i in range(5)]
GENIE = ["GENIE_D2_MaRES", "GENIE_EP_MvRES", *(f"GENIE_X{i}" for i in range(35))]
VARIED = [f"Flux_{i}" for i in range(100)] + [f"{g}_{j}" for g in GENIE for j in (0, 1)] + ["HighQ2_0"]
RECOIL = ["q0", "blob_all", "fuzz", *(f"part_{k}" for k in range(10)), *(f"blob_{k}" for k in range(5))]
SHORT = {v: v.replace("GENIE_", "").replace("D2_", "").replace("EP_", "") for v in VARIED}      # as the bank calls them
f32, f64 = np.float32, np.float64
# the number format of each saved array, taken from the program that wrote the real file; not from check_moved.py
FORMAT = {("bkg.npz", "bkg_reco"): f32, ("bkg.npz", "bkg_w"): f64,          # s5c_dump_bkg.py: .astype(np.float32); np.asarray(bkg_w, float)
          ("shifted", "bkg_reco"): f64, ("shifted", "bkg_w"): f64,          # s5p_input_dumps.py, lateral(): np.column_stack of Python floats; np.asarray(bkg_w, float)
          ("signal.npz", "MCreco"): f32, ("signal.npz", "MCgen"): f32,      # nn_dump_inputs.py: .astype(np.float32)
          ("signal.npz", "w_reco"): f64, ("signal.npz", "w_truth"): f64,    # collect_signal_nd: np.asarray of Python floats
          ("bank", "bkgw"): f32}                                            # sweep_bank.py and s5p_input_dumps.py, detector(): .astype(np.float32)


def rows(rng, n):
    """Made-up measured quantities; every seventh muon lies outside the range."""
    d = {"reco_pt": rng.uniform(0, 4.5, n), "reco_pz": rng.uniform(1.5, 60, n), "reco_eavail": rng.uniform(0, 2, n), "reco_q3": rng.uniform(0, 3, n),
         "reco_W": rng.uniform(0, 4, n), "w_reco": rng.uniform(0.5, 1.5, n)}
    d["reco_pz"][::7] = 61
    return d


def truth(rng, may):
    """A true muon, neutrino and current for each row, so that exactly the rows ``may`` may move. The others fail in one of six ways, in turn."""
    n, no, how = len(may), ~may, np.arange(len(may)) % 6
    d = {"true_pt": rng.uniform(0, 4.5, n), "true_pz": rng.uniform(1.5, 60, n), "nu_pdg": np.full(n, 14, np.int32), "current": np.ones(n, np.int32), "may_move": may,
         **{f"true_{a}": rng.uniform(0, 5, n) for a in ("eavail", "q3", "W")}, "w_truth": rng.uniform(0.5, 1.5, n)}
    for k, (name, v) in enumerate((("true_pt", 4.6), ("true_pz", 1.4), ("true_pz", 60.1), ("nu_pdg", -14), ("current", 2), ("true_pt", -0.1))):
        d[name][no & (how == k)] = v
    return d


def recoil(rng, b, may):
    """Recoil energies (MeV) that belong to the reconstructed E_avail, q3 and W of the rows ``may``."""
    ea, q3, W = (b[f"reco_{a}"][may] for a in ("eavail", "q3", "W"))
    fuzz, q0 = rng.uniform(0, 50, may.sum()), 1000 * (np.hypot(q3, W) - (1.5 * 0.93956536 + 0.938272013) / 2.5)
    q0[W == 0] = 7.0                                             # W was cut at zero: q0 can't be told
    d = {"q0": q0, "fuzz": fuzz, "blob_all": 1000 * ea / 1.17 + fuzz}
    part, blob = rng.dirichlet(np.ones(10), may.sum()), rng.dirichlet(np.ones(5), may.sum())
    return d | {f"part_{k}": part[:, k] * (q0 + 2000) for k in range(10)} | {f"blob_{k}": blob[:, k] * d["blob_all"] for k in range(5)}


def inside(d):
    return (d["reco_pt"] <= 4.5) & (d["reco_pz"] <= 60)


def coordinates(ds, names, dtype):
    return np.concatenate([np.column_stack([d[k][inside(d)] for k in names]) for d in ds]).astype(dtype)


RECO = [f"reco_{a}" for a in ("pt", "pz", "eavail", "q3", "W")]
TRUE = [x.replace("reco", "true") for x in RECO]


@unittest.skipUnless(ROOT, "needs ROOT")
class Check(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = Path(tempfile.mkdtemp())
        rng = np.random.default_rng(7)
        cls.d = {}
        for p in PERIODS:
            b = rows(rng, 60)
            may = np.arange(60) % 4 == 1
            b["reco_W"][5] = 0.0
            b |= {"entry": np.arange(60, dtype=np.int64) * 3, **truth(rng, may)}
            m = {"entry": b["entry"][may], **{f"w_reco_{v}": rng.uniform(0, 2, may.sum()) for v in VARIED}, **recoil(rng, b, may)}
            m |= {f"w_truth_{v}": m[f"w_reco_{v}"] * (b["w_truth"] / b["w_reco"])[may] for v in VARIED}
            m["w_reco_Flux_3"][2] = np.nan
            shifted = [rows(rng, 30) | truth(rng, np.arange(30) % 3 == 1) for _ in SHIFTED]
            lat = {k: np.concatenate([x[k] for x in shifted]) for k in shifted[0]}
            lat["u"] = np.repeat(np.arange(10, dtype=np.int32), 30)
            s = rows(rng, 40)
            s |= {k: rng.uniform(0, 5, 40) for k in TRUE} | {"w_truth": rng.uniform(0.5, 1.5, 40)}
            cls.d[p] = {"bkg": b, "moved": m, "lat": lat, "sig": s, "shifted": shifted}
        cls.write(cls.base, cls.d)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.base)

    @classmethod
    def write(cls, to, d, order=("1B", "1A", "1C"), **over):
        for p, x in d.items():
            f = str(to / f"{p}.root")
            for name, columns in (("bkg", x["bkg"]), ("moved", x["moved"]), ("lat", x["lat"]), ("sig", {k: v[::4] for k, v in x["sig"].items()})):
                opt = ROOT.RDF.RSnapshotOptions()
                opt.fMode = "RECREATE" if name == "bkg" else "UPDATE"
                ROOT.RDF.FromNumpy({k: np.ascontiguousarray(v) for k, v in columns.items()}).Snapshot(name, f, "", opt)
            t = ROOT.TFile.Open(f, "UPDATE")
            for k, v in {"playlist": p, "eavail_mass_pion_MeV": "139.57", "lateral_names": ",".join(SHIFTED), **over.get("text", {})}.items():
                ROOT.TNamed(k, v).Write()
            for k, v in {"n_entries": 100, "n_read": 100, **over.get("number", {})}.items():
                ROOT.TParameter("Long64_t")(k, v).Write()
            t.Close()
        b = [d[p]["bkg"] for p in order]
        np.savez(to / "bkg.npz", bkg_reco=coordinates(b, RECO, FORMAT["bkg.npz", "bkg_reco"]), bkg_w=np.concatenate([x["w_reco"][inside(x)] * POT for x in b]),
                 meta=json.dumps({"check": {"data_pot": DATA_POT, "mc_pot": MC_POT}}))
        for v in VARIED:
            a = []
            for p in order:
                x = d[p]["bkg"]
                full = np.full(60, 5.0)
                full[x["may_move"]] = d[p]["moved"][f"w_reco_{v}"] * POT
                a.append(full[inside(x)])
            np.save(to / f"{v}.npy", np.concatenate(a).astype(FORMAT["bank", "bkgw"]))
        for k, n in enumerate(SHIFTED):
            s = [d[p]["shifted"][k] for p in order]
            np.savez(to / f"{n}.npz", bkg_reco=coordinates(s, RECO, FORMAT["shifted", "bkg_reco"]), bkg_w=np.concatenate([x["w_reco"][inside(x)] * POT for x in s]))
        s = [d[p]["sig"] for p in order]
        np.savez(to / "signal.npz", MCreco=coordinates(s, RECO, FORMAT["signal.npz", "MCreco"]), MCgen=coordinates(s, TRUE, FORMAT["signal.npz", "MCgen"]),
                 **{k: np.concatenate([x[k][inside(x)] * POT for x in s]) for k in ("w_reco", "w_truth")})

    def setUp(self):
        self.t = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.t)
        self.w = self.t / "w"
        shutil.copytree(self.base, self.w)

    def config(self, **edit):
        w = self.w
        return {"periods": list(PERIODS), "bkg": str(w / "bkg.npz"), "bank": {SHORT[v]: str(w / f"{v}.npy") for v in VARIED},
                "shifted": {n: str(w / f"{n}.npz") for n in SHIFTED}, "signal": str(w / "signal.npz"),
                "counts": {p: [100, 60] for p in PERIODS},
                "sha256": {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in [*w.glob("*.npy"), *w.glob("*.npz")]}, **edit}

    def run_check(self, files=None, **edit):
        files = {p: self.w / f"{p}.root" for p in PERIODS} if files is None else files
        (self.t / "c.json").write_text(json.dumps(self.config(**edit)))
        (self.t / "out.json").unlink(missing_ok=True)
        with contextlib.redirect_stdout(io.StringIO()):
            rc = C.main([str(self.t / "c.json"), str(self.t / "out.json"), *(f"{p}={f}" for p, f in files.items())])
        return rc, json.loads((self.t / "out.json").read_text())

    def edit(self, name, **columns):
        with np.load(self.w / name) as z:
            a = {k: z[k].copy() for k in z.files}
        for k, f in columns.items():
            r = f(a[k])
            a[k] = a[k] if r is None else r
        np.savez(self.w / name, **a)

    def test_the_same_events_agree(self):
        rc, o = self.run_check()
        self.assertEqual((rc, o["pass"], o["wrong"], o["partial"]), (0, True, [], False))
        n = {p: int(inside(self.d[p]["bkg"]).sum()) for p in PERIODS}
        self.assertEqual(o["bkg"], {"rows": sum(n.values()), "new_rows": sum(n.values()), "first_row": {"1A": n["1B"], "1B": 0, "1C": n["1B"] + n["1A"]}})
        self.assertEqual((o["bank"]["variations"], o["bank"]["rows"]), (175, sum(int((inside(x["bkg"]) & x["bkg"]["may_move"]).sum()) for x in self.d.values())))
        self.assertEqual({v["rows"] for v in o["shifted"].values()}, {75})
        self.assertEqual({(v["new_rows"], v["may_move"], *v["first_row"].values()) for v in o["shifted"].values()}, {(75, 30, 25, 0, 50)})
        self.assertEqual({k: v for k, v in o["new"].items() if k != "recoil"}, {"rows": 45, "no_true_value": {"eavail": 0, "q3": 0, "W": 0}, "other_ratio": {}})
        self.assertEqual(sorted(o["new"]["recoil"]), sorted(PERIODS))
        for v in o["new"]["recoil"].values():
            self.assertEqual(v["rows without W"], 1)
            self.assertLess(v["blobs_miss_blob_all_MeV"], 1e-9)
        self.assertEqual(o["signal"], {"sample": sum(int(inside({k: v[::4] for k, v in self.d[p]["sig"].items()}).sum()) for p in PERIODS), "not_found": 0,
                                       "true_eavail_one_step": 0, "true_eavail_further": 0})
        self.assertEqual(len(o["sha256"]), 3 + 1 + 175 + 10 + 1)

    def test_one_period_alone(self):
        rc, o = self.run_check({"1A": self.w / "1A.root"})
        n = {p: int(inside(self.d[p]["bkg"]).sum()) for p in PERIODS}
        self.assertEqual((rc, o["pass"], o["partial"]), (0, True, True))
        self.assertEqual(o["bkg"], {"rows": sum(n.values()), "new_rows": n["1A"], "first_row": {"1A": n["1B"]}})
        self.assertEqual({(v["rows"], v["new_rows"], v["first_row"]["1A"]) for v in o["shifted"].values()}, {(75, 25, 25)})
        for f in (f"{SHIFTED[0]}.npz",):                         # fewer saved rows than this period alone has
            self.edit(f, bkg_reco=lambda a: a[25:49], bkg_w=lambda a: a[25:49])
            rc, o = self.run_check({"1A": self.w / "1A.root"})
            self.assertEqual((rc, o["shifted"][SHIFTED[0]]["rows"], o["shifted"][SHIFTED[0]]["new_rows"]), (1, 24, 25))
        self.edit("bkg.npz", bkg_w=lambda a: a.__setitem__(n["1B"] + 3, 9.0))
        self.assertEqual(self.run_check({"1A": self.w / "1A.root"})[1]["wrong"][0].split(":")[0], "bkg")

    def wrong(self, what, **edit):
        rc, o = self.run_check(**edit)
        self.assertEqual((rc, o["pass"]), (1, False))
        self.assertEqual({x.split(":")[0] for x in o["wrong"]}, {what}, o["wrong"])
        return o

    def test_background_that_differs(self):
        up = lambda a: a.__setitem__((5, 3), np.nextafter(a[5, 3], f32(9)))
        for name, change in {"one coordinate, one step": {"bkg_reco": up}, "one weight, one step": {"bkg_w": lambda a: a.__setitem__(9, np.nextafter(a[9], 9))},
                             "one row less": {"bkg_reco": lambda a: a[:-1], "bkg_w": lambda a: a[:-1]},
                             "one row more at the end": {"bkg_reco": lambda a: np.r_[a, a[:1]], "bkg_w": lambda a: np.r_[a, 9.0]},
                             "one row more at the start": {"bkg_reco": lambda a: np.r_[a[-1:], a], "bkg_w": lambda a: np.r_[9.0, a]},
                             "two rows exchanged": {"bkg_reco": lambda a: a[[1, 0, *range(2, len(a))]], "bkg_w": lambda a: a[[1, 0, *range(2, len(a))]]}}.items():
            with self.subTest(name):
                self.edit("bkg.npz", **change)
                self.wrong("bkg")
                shutil.copy(self.base / "bkg.npz", self.w)
        self.edit("bkg.npz", meta=lambda _: np.array(json.dumps({"check": {"data_pot": DATA_POT * (1 + 1e-12), "mc_pot": MC_POT}})))
        self.wrong("bkg")

    def test_a_variation_that_differs(self):
        b = [self.d[p]["bkg"] for p in ("1B", "1A", "1C")]
        may = np.flatnonzero(np.concatenate([x["may_move"][inside(x)] for x in b]))
        a = np.load(self.w / "Flux_9.npy")
        a[may[-1]] = np.nextafter(a[may[-1]], f32(9))
        np.save(self.w / "Flux_9.npy", a)
        self.assertEqual(self.wrong("bank")["bank"]["different"], {"Flux_9": 1})
        shutil.copy(self.base / "Flux_9.npy", self.w)
        a = np.load(self.w / "Flux_3.npy")                       # not a number only on one side
        self.assertEqual(np.isnan(a).sum(), 3)
        np.save(self.w / "Flux_3.npy", np.nan_to_num(a, nan=1.0))
        self.assertEqual(self.wrong("bank")["bank"]["different"], {"Flux_3": 3})

    def test_the_marked_rows_are_the_written_ones(self):
        m = self.d["1C"]["moved"]
        shutil.rmtree(self.w)
        self.w.mkdir()
        self.write(self.w, {**self.d, "1C": {**self.d["1C"], "moved": {**m, "entry": m["entry"] + (np.arange(len(m["entry"])) == 3)}}})
        rc, o = self.run_check()
        self.assertEqual((rc, o["wrong"]), (1, ["moved: 1C doesn't hold the marked rows"]))

    def test_a_shifted_version_that_differs(self):
        n = SHIFTED[6]
        self.edit(f"{n}.npz", bkg_w=lambda a: a.__setitem__(slice(None), np.nextafter(a, 9)))
        o = self.wrong("shifted")["shifted"]
        self.assertEqual([k for k, v in o.items() if v["first_row"] is None], [n])
        shutil.copy(self.base / f"{n}.npz", self.w)
        self.edit(f"{n}.npz", bkg_reco=lambda a: np.r_[a, a[:1]], bkg_w=lambda a: np.r_[a, 9.0])            # one row more, found by the count only
        o = self.wrong("shifted")["shifted"][n]
        self.assertEqual((o["rows"], o["new_rows"]), (76, 75))
        shutil.copy(self.base / f"{n}.npz", self.w)
        self.edit(f"{n}.npz", bkg_reco=lambda a: a[::-1], bkg_w=lambda a: a[::-1])
        self.wrong("shifted")

    def test_shifted_rows_are_compared_unrounded(self):
        """1L's first run: the saved shifted files hold float64, and the comparison rounded only the new rows (31 December 2026)."""
        n = SHIFTED[2]
        for name, column, i, f in (("one coordinate, one step", "bkg_reco", (7, 4), lambda v: np.nextafter(v, 9)), ("one weight, one step", "bkg_w", 7, lambda v: np.nextafter(v, 9)),
                                   ("one weight, 1e-15", "bkg_w", 7, lambda v: v * (1 + 1e-15)), ("one coordinate rounded to float32", "bkg_reco", (7, 4), f32)):
            with self.subTest(name):
                def change(a):
                    b = f(a[i])
                    self.assertNotEqual(b, a[i])
                    a[i] = b
                self.edit(f"{n}.npz", **{column: change})
                for files in (None, {"1B": self.w / "1B.root"}):              # row 7 is one of 1B's, the first block
                    rc, o = self.run_check(files)
                    self.assertEqual((rc, [k for k, v in o["shifted"].items() if v["first_row"] is None], len(o["wrong"])), (1, [n], 1))
                    self.assertEqual([k for k, v in o["shifted"].items() if "apart" in v], [n])
                    d = o["shifted"][n]["apart"]
                    if column == "bkg_w":
                        self.assertEqual((d["coordinates"], d["weights_different"]), ("agree", 1))
                        self.assertIn("places", d["weights"])
                        self.assertEqual(d["saved_over_new"][0], 1.0)
                        self.assertTrue(1 < d["saved_over_new"][1] < 1 + 3e-15)
                    else:
                        self.assertEqual((d["weights"], sorted(d)), ("agree", ["coordinates", "weights"]))
                        self.assertIn("places", d["coordinates"])
                shutil.copy(self.base / f"{n}.npz", self.w)

    def test_one_common_factor_in_a_shifted_files_weights_fails_and_shows(self):
        """The exposure added in another order would look like this: all weights of a file off by one factor (ibu-chi, 31 December 2026)."""
        n = SHIFTED[8]
        self.edit(f"{n}.npz", bkg_w=lambda a: a * (1 + 1e-12))
        for files, rows in ((None, 75), ({"1A": self.w / "1A.root"}, 25)):
            rc, o = self.run_check(files)
            d = o["shifted"][n]["apart"]
            self.assertEqual((rc, d["coordinates"], d["weights_different"]), (1, "agree", rows))
            for r in d["saved_over_new"]:
                self.assertAlmostEqual((r - 1) / 1e-12, 1, delta=1e-3)

    def test_another_number_format_is_refused(self):
        self.assertEqual({(k, a): np.dtype(v) for k, d in C.SAVED.items() for a, v in d.items()},
                         {(k.removesuffix(".npz"), a): np.dtype(v) for (k, a), v in FORMAT.items() if k != "bank"})
        for (kind, column), have in FORMAT.items():
            f = {"shifted": f"{SHIFTED[4]}.npz", "bank": "Flux_7.npy"}.get(kind, kind)
            other = {f32: f64, f64: f32}[have]
            with self.subTest(f, column=column):
                if kind == "bank":
                    np.save(self.w / f, np.load(self.w / f).astype(other))
                else:
                    with np.load(self.w / f) as z:
                        self.assertEqual(z[column].dtype, have)
                    self.edit(f, **{column: lambda a: a.astype(other)})
                with self.assertRaises(SystemExit) as x, contextlib.redirect_stderr(io.StringIO()) as e:
                    self.run_check()
                self.assertEqual(x.exception.code, 2)
                self.assertIn(np.dtype(other).name, e.getvalue())
                shutil.copy(self.base / f, self.w)

    def rewritten(self, p, **trees):
        """Period ``p`` written again with other columns in some trees; the saved files stay those of the true events."""
        d = {q: {**self.d[q], **{k: {**self.d[q][k], **v} for k, v in trees.items()}} if q == p else self.d[q] for q in PERIODS}
        to = self.t / "again"
        to.mkdir()
        self.write(to, d)
        shutil.copy(to / f"{p}.root", self.w)
        shutil.rmtree(to)

    def test_a_shifted_row_that_is_missing_is_noticed_in_one_period_alone(self):
        x = self.d["1A"]["lat"]
        for name, there in {"a row that may move": np.arange(300) != 4, "every row that may move": ~x["may_move"], "one version's rows": x["u"] != 3}.items():
            with self.subTest(name):
                self.rewritten("1A")
                d = {**self.d, "1A": {**self.d["1A"], "lat": {k: v[there] for k, v in x.items()}}}
                (to := self.t / "again").mkdir()
                self.write(to, d)
                shutil.copy(to / "1A.root", self.w)
                shutil.rmtree(to)
                if name == "one version's rows":
                    with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
                        self.run_check({"1A": self.w / "1A.root"})
                else:
                    rc, o = self.run_check({"1A": self.w / "1A.root"})
                    self.assertEqual((rc, {w.split(":")[0] for w in o["wrong"]}), (1, {"shifted"}))

    def test_the_marks_are_made_again(self):
        b, x = self.d["1C"]["bkg"], self.d["1C"]["lat"]
        flip = lambda a, i: np.where(np.arange(len(a)) == i, ~a, a)
        for i in (0, 6, 2, 3, 4, 5, 1):                          # one row of each way not to move, and one that moves
            with self.subTest("shifted", row=i):
                self.rewritten("1C", lat={"may_move": flip(x["may_move"], i)})
                self.wrong("marks")
        none = {k: v[:0] for k, v in self.d["1C"]["moved"].items()}
        for name, may, moved in (("a row more", flip(b["may_move"], 0), None), ("no row at all", np.zeros(60, bool), none)):
            with self.subTest(name):
                e = b["entry"][may]
                m = moved if moved is not None else {k: np.r_[v[:1], v] if k != "entry" else e for k, v in self.d["1C"]["moved"].items()}
                self.rewritten("1C", bkg={"may_move": may}, moved=m)
                rc, o = self.run_check()
                self.assertEqual(rc, 1)
                self.assertIn(f"marks: 1C has {may.sum()} marked rows, and 15 may move", o["wrong"])
        self.rewritten("1C", bkg={"may_move": np.zeros(60, bool), "nu_pdg": np.full(60, -14, np.int32)}, moved=none)      # it agrees with itself, but is empty
        self.assertEqual(self.wrong("marks")["new"]["rows"], 30)

    def test_novembers_counts(self):
        good = {p: [100, 60] for p in PERIODS}
        for v in ([101, 60], [100, 61]):
            self.wrong("counts", counts={**good, "1B": v})

    def test_what_is_new(self):
        m, b = self.d["1B"]["moved"], self.d["1B"]["bkg"]
        nan = lambda a, i=4: np.where(np.arange(len(a)) == i, np.nan, a)
        for name in ("w_truth_Flux_7", "q0", "part_3", "blob_all"):
            with self.subTest(name):
                self.rewritten("1B", moved={name: nan(m[name])})
                self.wrong("new")
        may = np.flatnonzero(b["may_move"])
        self.rewritten("1B", bkg={"w_truth": nan(b["w_truth"], may[2])})
        self.wrong("new")
        self.rewritten("1B", bkg={"true_q3": nan(b["true_q3"], may[2]), "true_W": nan(b["true_W"], 0)}, moved={"w_truth_Flux_9": m["w_truth_Flux_9"] * 1.001})
        rc, o = self.run_check()
        o["new"].pop("recoil")
        self.assertEqual((rc, o["new"]), (0, {"rows": 45, "no_true_value": {"eavail": 0, "q3": 1, "W": 0}, "other_ratio": {"Flux_9": 15}}))

    def test_wrong_recoil_energies(self):
        """The four kinds of review's reading, and the two that are only reported."""
        m = self.d["1B"]["moved"]
        two = lambda *names, f=2.0: {k: m[k] * f for k in names}
        for name, new in (("q0 doubled", two("q0")), ("blob_all and fuzz doubled", two("blob_all", "fuzz")), ("fuzz alone", two("fuzz")), ("all zero", two(*RECOIL, f=0.0)),
                          ("from the row before", {k: np.roll(m[k], 1) for k in RECOIL}), ("a millionth", two("q0", f=1 + 1e-6))):
            with self.subTest(name):
                self.rewritten("1B", moved=new)
                self.wrong("new")
        self.rewritten("1B", moved={"blob_2": m["blob_2"] + 3.0, "part_4": m["part_4"][::-1] * 50})
        rc, o = self.run_check()
        self.assertEqual(rc, 0)
        self.assertAlmostEqual(o["new"]["recoil"]["1B"]["blobs_miss_blob_all_MeV"], 3.0, delta=1e-6)
        self.assertGreater(o["new"]["recoil"]["1B"]["q0_falls"], 0)
        self.assertEqual(o["new"]["recoil"]["1A"]["q0_falls"], 0)

    def test_a_file_that_cannot_be_read(self):
        (self.w / "1A.root").write_text("not a ROOT file")
        with self.assertRaises(SystemExit) as x, contextlib.redirect_stderr(io.StringIO()):
            self.run_check()
        self.assertEqual(x.exception.code, 2)
        c = self.config()
        c["sha256"][str(self.w / "gone.npz")] = "0" * 64
        shutil.copy(self.base / "1A.root", self.w)
        with self.assertRaises(SystemExit) as x, contextlib.redirect_stderr(io.StringIO()):
            self.run_check(bkg=str(self.w / "gone.npz"), sha256=c["sha256"])
        self.assertEqual(x.exception.code, 2)

    def test_nothing_to_find(self):
        k = C.keys(np.arange(3.0))
        self.assertEqual((list(C.in_order(k[:0], k)), list(C.in_order(k, k[:0]))), ([], [-1, -1, -1]))
        self.assertEqual((list(C.in_order(k[[0, 2]], k)), list(C.in_order(k[[2, 0]], k))), ([0, 2], [2, -1]))      # found, but not in this order

    def test_signal_that_differs(self):
        for k in ("MCreco", "MCgen", "w_reco", "w_truth"):
            for j in ((0, 1, 3, 4) if k == "MCgen" else range(5) if k == "MCreco" else (...,)):
                def f(a):
                    b = a[3]                                     # event 4, the first one of the sample
                    a[(3, j)] = np.nextafter(b if j is ... else b[j], a.dtype.type(99))
                with self.subTest(k, column=str(j)):
                    self.edit("signal.npz", **{k: f})
                    self.assertEqual(self.wrong("signal")["signal"]["not_found"], 1)
                    shutil.copy(self.base / "signal.npz", self.w)

    def test_true_eavail_may_differ_by_one_step(self):
        def step(n, j=2):
            def f(a):
                for _ in range(abs(n)):
                    a[3, j] = np.nextafter(a[3, j], f32(np.copysign(99, n)))
            return f
        for n in (1, -1):
            self.edit("signal.npz", MCgen=step(n))
            rc, o = self.run_check()
            self.assertEqual((rc, o["signal"]["true_eavail_one_step"], o["signal"]["true_eavail_further"]), (0, 1, 0))
            shutil.copy(self.base / "signal.npz", self.w)
        self.edit("signal.npz", MCgen=step(2))
        o = self.wrong("signal")["signal"]
        self.assertEqual((o["not_found"], o["true_eavail_one_step"], o["true_eavail_further"]), (0, 0, 1))
        shutil.copy(self.base / "signal.npz", self.w)
        self.edit("signal.npz", MCgen=step(1, 3))                # q3 gets no such step
        self.assertEqual(self.wrong("signal")["signal"]["not_found"], 1)

    def test_refusals(self):
        c = self.config()
        more = {k: v for k, v in c["bank"].items() if k != "Flux_0"}
        for name, e in {"a variation without a file": {"bank": more}, "a variation of another name": {"bank": {**more, "Flux_00": c["bank"]["Flux_0"]}},
                        "a file twice": {"bank": {**c["bank"], "Flux_0": c["bank"]["Flux_1"]}},
                        "a shifted version without a file": {"shifted": {n: c["shifted"][n] for n in SHIFTED[1:]}},
                        "a period under another name": {"files": {p: self.w / f"{q}.root" for p, q in zip(PERIODS, ("1B", "1B", "1C"))}},
                        "no file": {"files": {}}, "a period that the configuration lacks": {"periods": ["1A", "1B"]}}.items():
            with self.subTest(name), self.assertRaises(SystemExit) as x, contextlib.redirect_stderr(io.StringIO()):
                self.run_check(**e)
            self.assertEqual(x.exception.code, 2, name)
        good = c["sha256"]
        for f in ("bkg.npz", "signal.npz", "Flux_7.npy", f"{SHIFTED[2]}.npz"):
            for name, v in (("another sum", "0" * 64), ("no sum", None)):
                with self.subTest(f, sum=name), self.assertRaises(SystemExit) as x, contextlib.redirect_stderr(io.StringIO()):
                    self.run_check(sha256={k: s for k, s in {**good, str(self.w / f): v}.items() if s})
                self.assertEqual(x.exception.code, 2)
        for over in ({"number": {"n_read": 99}}, {"text": {"eavail_mass_pion_MeV": "135"}}):
            shutil.rmtree(self.w)
            self.w.mkdir()
            self.write(self.w, self.d, **over)
            with self.subTest(over), self.assertRaises(SystemExit) as x, contextlib.redirect_stderr(io.StringIO()):
                self.run_check()
            self.assertEqual(x.exception.code, 2)
        shutil.rmtree(self.w)
        shutil.copytree(self.base, self.w)
        with self.assertRaises(FileExistsError):                 # it never writes over a report
            (self.t / "there.json").write_text("kept")
            (self.t / "c.json").write_text(json.dumps(self.config()))
            with contextlib.redirect_stdout(io.StringIO()):
                C.main([str(self.t / "c.json"), str(self.t / "there.json"), *(f"{p}={self.w}/{p}.root" for p in PERIODS)])


if __name__ == "__main__":
    unittest.main()
