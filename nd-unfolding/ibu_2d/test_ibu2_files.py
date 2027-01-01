#!/usr/bin/env python3
"""ibu2_files.py on the made-up runs of covariance/test_cov_2d.py: from two sets of runs through cov_2d.py to the two files, and into the bound rule's ``prepare``. Needs scipy.

    python3 -B test_ibu2_files.py"""
import contextlib
import copy
import hashlib
import io
import json
import sys
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "rule205")]
import ibu2_files as f2  # noqa: E402
import test_cov_2d as tc  # noqa: E402  (its folder is on the path since ibu2_files)
import diff205  # noqa: E402

c, v, N = f2.c, f2.v, tc.N


def runs(factor, skip=()):
    """The made-up runs with replicas that say what they drew; ``factor`` makes another result of them."""
    out = []
    for m in tc.ALL:
        if m[0] in skip:
            continue
        m = copy.deepcopy(m[:4])
        if m[0].startswith("data_b"):
            b = m[2]["replica"]["replica"]
            m[2]["replica"] |= {"paired_with_five_variables": True, "seeds": {"data": b, "simulation": b + 10_000_000}}
        if factor != 1:
            free = m[1]["class"] not in ("response",) and m[0] != "ms139_tune_v1"          # these must equal their reference
            m[3]["xsec"] = m[3]["xsec"] * factor * (1 + (0.002 * tc.rng_of("ibu" + m[0]).standard_normal(tc.GRID) if free else 0))
        out.append((*m, tc.finish(m[2], m[3])))
    return out


def with_central(tar, factor):
    """ibu2.py's archive of the first replicas also holds the central value."""
    rec = {"verdict": "PASS", "controls": {"side": {"pass": True}}, "w_sha256": "w", "product": {"sha256": "p"}}
    side = tc.finish(rec, {"xsec": tc.BASE * factor, "edges_pt": tc.PT, "edges_pz": tc.PZ, "meta": {"w_sha256": "w", "product_sha256": "p"}})
    b = io.BytesIO(tar)
    with tc.tarfile.open(fileobj=b, mode="a") as t:
        for name, raw in (("record.json", json.dumps(rec).encode()), ("record.side.npz", side)):
            i = tc.tarfile.TarInfo(f"central/{name}")
            i.size = len(raw)
            t.addfile(i, io.BytesIO(raw))
    return b.getvalue()


class Files(tc.Case):
    @classmethod
    def setUpClass(cls):
        cls.one, cls.ibu = runs(1), runs(1.03)
        cls.enterClassContext(mock.patch.object(v.pj, "STATUS", v.pj.MADE_UP))

    def setUp(self):
        super().setUp()
        self.plan = self.d / "PLAN.md"
        self.plan.write_text("no scale factors")
        self.trial, self.part1 = self.d / "trial", self.d / "part1"
        few = {m[0] for m in self.ibu[::40]} | {f"data_b{b}_j{100 + b}" for b in (1, 2, 3)}
        reps = lambda m: m[0].startswith("data_b")  # noqa: E731
        for folder, name, ms in ((self.trial, "part-0", [m for m in self.ibu if m[0] in few and not reps(m)]), (self.trial, "part-replicas-1-3", [m for m in self.ibu if m[0] in few and reps(m)]),
                                 (self.part1, "part-0", [m for m in self.ibu if m[0] not in few and not reps(m)]), (self.part1, "part-replicas-4-230", [m for m in self.ibu if m[0] not in few and reps(m)])):
            folder.mkdir(exist_ok=True)
            tsv, tar = tc.archive(ms)
            (folder / f"{name}.tsv").write_bytes(tsv)
            (folder / f"{name}.tar").write_bytes(with_central(tar, 1.03) if name == "part-replicas-1-3" else tar)
        (self.trial / "results.tar").write_bytes(b"not an archive of runs")
        d = self.inputs(parts=[tc.archive(self.one)], periods=self.periods(), scale={"rule": self.pin(b"added"), "kind": "added", "matrix": self.pin(tc.npz(matrix=np.eye(205) * 1e-4))})
        self.omnifold = self.file("omnifold.json", json.dumps(d).encode())

    def file(self, name, raw):
        (self.d / name).write_bytes(raw)
        return [str(self.d / name), tc.sha(raw)]

    def sum(self, path):
        return [str(path), hashlib.sha256(Path(path).read_bytes()).hexdigest()]

    def go(self, *argv, main=f2.main):
        with contextlib.redirect_stdout(io.StringIO()) as said:
            self.assertEqual(main([str(a) for a in argv]), 0)
        return said.getvalue()

    def make(self, name="ibu", **k):
        steps = k.get("steps", (self.trial, self.part1))
        said = self.go("inputs", "--omnifold", *k.get("omnifold", self.omnifold), "--plan", *self.sum(self.plan), *[x for s in steps for x in ("--step", s)], "--out", self.d / name)
        return self.sum(self.d / name / "inputs.json"), said

    def cov(self, inputs, name):
        with mock.patch.object(c, "noise_study", lambda *a: {}):       # it has its own tests, and nothing here reads it
            self.go("--inputs", inputs[0], "--expect-inputs-sha256", inputs[1], "--out", self.d / name, main=c.main)
        return self.sum(self.d / name / "cov2d.npz")

    def vectors(self, ibu, cov_o, cov_i, name="v", n=N, omnifold=None):
        return self.go("vectors", "--omnifold", *(omnifold or self.omnifold), "--omnifold-cov", *cov_o, "--ibu", *ibu, "--ibu-cov", *cov_i, "--replicas", n, "--out", self.d / name)

    def stops(self, words, call, *a, **k):
        with self.assertRaises(SystemExit) as e, contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            call(*a, **k)
        self.assertRegex(str(e.exception), words)

    def test_the_whole_chain(self):
        ibu, said = self.make()
        self.assertIn("4 archives", said)
        d, o = json.loads(Path(ibu[0]).read_text()), json.loads(Path(self.omnifold[0]).read_text())
        for k in ("schema", "status", "replicas", "noise"):
            self.assertEqual(d[k], o[k])
        for k in ("runs", "flux_constraint", "x01"):
            self.assertEqual((d[k]["sha256"], Path(d[k]["path"])), (o[k]["sha256"], (self.d / o[k]["path"]).resolve()))
        self.assertEqual(d["periods"]["truths"]["PB"]["sha256"], o["periods"]["truths"]["PB"]["sha256"])
        self.assertEqual((d["scale"]["kind"], d["scale"]["matrix"], d["scale"]["rule"]["sha256"]), ("none", None, tc.sha(self.plan.read_bytes())))
        cov_o, cov_i = self.cov(self.omnifold, "cov-o"), self.cov(ibu, "cov-i")
        said += self.vectors(ibu, cov_o, cov_i)
        own = [x for x in said.splitlines() if not x.startswith(("relative weight of the events", "of the 205 reported bins"))]      # cov_2d.py says how heavy some simulated events are
        self.assertNotRegex("\n".join(own), r"\de[-+]\d\d|\d\.\d")                                                                 # no number of a result
        self.assertEqual(len(own), 8)
        for folder in ("ibu", "v"):
            self.assertEqual((self.d / folder).stat().st_mode & 0o777, 0o700)
        A, B = (dict(np.load(self.d / "v" / f"{x}.npz")) for x in "AB")
        for x, ms, factor in ((A, self.one, 1), (B, self.ibu, 1.03)):
            dens = {m[0]: m[3]["xsec"] for m in ms}
            np.testing.assert_allclose(x["central"], tc.integral(tc.BASE * factor), rtol=1e-12)
            np.testing.assert_allclose(x["replicas"], [tc.integral(dens[f"data_b{b}_j{100 + b}"]) for b in range(1, N + 1)], rtol=1e-12)
            at = x["runs"].tolist().index("ms139_nuwro")
            np.testing.assert_allclose(x["variations"][at], tc.integral(dens["ms139_nuwro"]), rtol=1e-12)
            np.testing.assert_allclose(x["periods"][1], tc.integral(dens["5b_PB_b-_j-"]), rtol=1e-12)
        np.testing.assert_array_equal(A["V_with"], np.load(cov_o[0])["V_with"])
        np.testing.assert_array_equal(B["V_without"], np.load(cov_i[0])["V_without"])
        self.assertGreater(np.abs(A["V_with"] - A["V_without"]).max(), 0)
        for x, name in ((A, "cov-o"), (B, "cov-i")):                           # the units: cov_2d.py stores absolute covariances, and diff205.py divides them by the central values once
            want = json.loads((self.d / name / "readout.json").read_text())["percent_of_the_cross_section"]
            for k in ("without", "with"):
                self.assertAlmostEqual(100 * np.median(diff205.relative(x, x[f"V_{k}"])[:-1]) / want[f"total {k} the scale factors"]["median"], 1, delta=1e-9)
        self.assertEqual([json.loads(str(x["meta"]))["result"] for x in (A, B)], ["muon only", "binned IBU"])
        self.assertEqual({json.loads(str(x["meta"]))["status"] for x in (A, B)}, {"MADE UP"})
        self.go("prepare", "--first", self.d / "v/A.npz", "--second", self.d / "v/B.npz", "--use", "second", "--out", self.d / "prepared", main=diff205.main)      # the bound program takes them

    def test_what_stops_the_inputs(self):
        self.stops("central value is there 0 times", self.make, steps=(self.part1,))
        self.stops("exists|sha256", self.make, omnifold=[self.omnifold[0], "0" * 64])
        (self.part1 / "part-1.tsv").write_text("x")
        self.stops("an archive for each table", self.make)
        (self.part1 / "part-1.tsv").unlink()
        (self.d / "none").mkdir()
        self.stops("an archive for each table", self.make, steps=(self.trial, self.d / "none"))
        (self.part1 / "part-replicas-4-230.tar").write_bytes(with_central((self.part1 / "part-replicas-4-230.tar").read_bytes(), 1.03))
        self.stops("central value is there 2 times", self.make)
        self.assertFalse((self.d / "ibu").exists())

    def test_what_stops_the_vectors(self):
        ibu = self.make()[0]
        cov_o, cov_i = self.cov(self.omnifold, "cov-o"), self.cov(ibu, "cov-i")
        self.stops("another central value", self.vectors, ibu, cov_i, cov_o)
        self.stops("given twice", self.vectors, ibu, cov_o, cov_o)
        self.stops("not 229 on both sides", self.vectors, ibu, cov_o, cov_i, n=229)
        d = json.loads(Path(ibu[0]).read_text())
        other = self.file("grown.json", json.dumps(d | {"scale": json.loads(json.dumps(f2.absolute(json.loads(Path(self.omnifold[0]).read_text())["scale"], self.d)))}).encode())
        self.stops("has scale factors", self.vectors, other, cov_o, self.cov(other, "cov-grown"))
        z = dict(np.load(cov_i[0]))
        off = self.file("off.npz", tc.npz(**(z | {"V_without": z["V_without"] * (1 + 1e-7), "V_with": z["V_with"] * (1 + 1e-7)})))
        self.stops("doesn't come out again", self.vectors, ibu, cov_o, off)
        for by, passes in ((1 + 3e-16, True), (1 - 9e-13, True), (1 + 2e-12, False), (1 - 2e-12, False)):      # rounding is allowed, in both directions, and nothing more
            f = z["f"].copy()
            f[7] *= by
            near = self.file(f"near{by!r}.npz", tc.npz(**(z | {"f": f})))
            if passes:
                self.vectors(ibu, cov_o, near, name=f"near{by!r}")
            else:
                self.stops(r"another central value, off by 2\.0e-12", self.vectors, ibu, cov_o, near)
        far = self.file("far.npz", tc.npz(**(z | {"f": z["f"] * 1.03})))
        self.stops("another central value, off by more than 1e-6$", self.vectors, ibu, cov_o, far)
        self.stops("another central value", self.vectors, ibu, cov_o, self.file("nan.npz", tc.npz(**(z | {"f": z["f"] * np.nan}))))
        self.stops("other bins", self.vectors, ibu, cov_o, self.file("bins.npz", tc.npz(**(z | {"bins": z["bins"][::-1]}))))
        self.stops("other bins", self.vectors, ibu, cov_o, self.file("short.npz", tc.npz(**(z | {"f": z["f"][:1]}))))
        bare = self.file("bare.json", json.dumps(d | {"periods": None}).encode())
        self.stops("no run periods", self.vectors, bare, cov_o, self.cov(bare, "cov-bare"))
        real = self.file("real.json", json.dumps(d | {"status": "REAL"}).encode())
        self.stops("one side is REAL", self.vectors, real, cov_o, cov_i)
        self.assertFalse((self.d / "v").exists())


def load_tests(loader, tests, pattern):
    return loader.loadTestsFromTestCase(Files)


if __name__ == "__main__":
    unittest.main()
