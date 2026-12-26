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
SHORT = {v: v.replace("GENIE_", "").replace("D2_", "").replace("EP_", "") for v in VARIED}      # as the bank calls them
f32 = np.float32


def rows(rng, n):
    """Made-up measured quantities; every seventh muon lies outside the range."""
    d = {"reco_pt": rng.uniform(0, 4.5, n), "reco_pz": rng.uniform(1.5, 60, n), "reco_eavail": rng.uniform(0, 2, n), "reco_q3": rng.uniform(0, 3, n),
         "reco_W": rng.uniform(0, 4, n), "w_reco": rng.uniform(0.5, 1.5, n)}
    d["reco_pz"][::7] = 61
    return d


def inside(d):
    return (d["reco_pt"] <= 4.5) & (d["reco_pz"] <= 60)


def coordinates(ds, names, dtype=f32):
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
            b["entry"], b["may_move"] = np.arange(60, dtype=np.int64) * 3, np.arange(60) % 4 == 1
            may = b["may_move"]
            m = {"entry": b["entry"][may], **{f"w_reco_{v}": rng.uniform(0, 2, may.sum()) for v in VARIED}}
            m["w_reco_Flux_3"][2] = np.nan
            shifted = [rows(rng, 30) for _ in SHIFTED]                       # every background row of each version …
            lat = {k: np.concatenate([x[k][::2] for x in shifted]) for k in shifted[0]}       # … of which the file has some
            lat["u"] = np.repeat(np.arange(10, dtype=np.int32), 15)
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
            for k, v in {"n_entries": 100, "n_read": 100, **{f"n_window_{n}": int(inside(y).sum()) for n, y in zip(SHIFTED, x["shifted"])}, **over.get("number", {})}.items():
                ROOT.TParameter("Long64_t")(k, v).Write()
            t.Close()
        b = [d[p]["bkg"] for p in order]
        np.savez(to / "bkg.npz", bkg_reco=coordinates(b, RECO), bkg_w=np.concatenate([x["w_reco"][inside(x)] * POT for x in b]),
                 meta=json.dumps({"check": {"data_pot": DATA_POT, "mc_pot": MC_POT}}))
        for v in VARIED:
            a = []
            for p in order:
                x = d[p]["bkg"]
                full = np.full(60, 5.0)
                full[x["may_move"]] = d[p]["moved"][f"w_reco_{v}"] * POT
                a.append(full[inside(x)])
            np.save(to / f"{v}.npy", np.concatenate(a).astype(f32))
        for k, n in enumerate(SHIFTED):
            s = [d[p]["shifted"][k] for p in order]
            np.savez(to / f"{n}.npz", bkg_reco=coordinates(s, RECO), bkg_w=np.concatenate([x["w_reco"][inside(x)] * POT for x in s]))
        s = [d[p]["sig"] for p in order]
        np.savez(to / "signal.npz", MCreco=coordinates(s, RECO), MCgen=coordinates(s, TRUE),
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
        self.assertEqual({v["written"] for v in o["shifted"].values()}, {sum(int(inside({k: v[::2] for k, v in self.d[p]["shifted"][0].items()}).sum()) for p in PERIODS)})
        self.assertEqual(o["signal"], {"sample": sum(int(inside({k: v[::4] for k, v in self.d[p]["sig"].items()}).sum()) for p in PERIODS), "not_found": 0,
                                       "true_eavail_one_step": 0, "true_eavail_further": 0})
        self.assertEqual(len(o["sha256"]), 3 + 1 + 175 + 10 + 1)

    def test_one_period_alone(self):
        rc, o = self.run_check({"1A": self.w / "1A.root"})
        n = {p: int(inside(self.d[p]["bkg"]).sum()) for p in PERIODS}
        self.assertEqual((rc, o["pass"], o["partial"]), (0, True, True))
        self.assertEqual(o["bkg"], {"rows": sum(n.values()), "new_rows": n["1A"], "first_row": {"1A": n["1B"]}})
        self.assertEqual({(v["rows"], v["new_rows"], v["not_found"]) for v in o["shifted"].values()}, {(75, 25, 0)})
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
        self.assertEqual([k for k, v in o.items() if v["not_found"]], [n])
        self.assertEqual(o[n]["not_found"], o[n]["written"])
        shutil.copy(self.base / f"{n}.npz", self.w)
        self.edit(f"{n}.npz", bkg_reco=lambda a: np.r_[a, a[:1]], bkg_w=lambda a: np.r_[a, 9.0])            # one row more, found by the count only
        self.assertEqual((o := self.wrong("shifted")["shifted"][n])["not_found"], 0)
        self.assertEqual((o["rows"], o["new_rows"]), (76, 75))
        shutil.copy(self.base / f"{n}.npz", self.w)
        self.edit(f"{n}.npz", bkg_reco=lambda a: a[::-1], bkg_w=lambda a: a[::-1])
        self.assertGreater(self.wrong("shifted")["shifted"][n]["not_found"], 0)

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
