#!/usr/bin/env python3
"""Tests of ibu5_read.py on made-up numbers: every value by hand, both bit-for-bit controls, every outcome's words, and files that must be refused.   python3 -B test_ibu5_read.py"""
import contextlib
import copy
import hashlib
import io
import json
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import ibu5_read as M  # noqa: E402

sys.path.insert(0, str(HERE.parent / "tests"))
import test_vectors_205 as tv  # noqa: E402

c, D, v = M.c, M.D, M.v
CELLS, N = c.KEEP, 40
UNION = [0, 0.07, 0.075, 0.15, 0.25, 0.325, 0.33, 0.4, 0.47, 0.475, 0.55, 0.7, 0.85, 1.0, 1.25, 1.5, 2.5, 4.5]
PUB = [0, 0.075, 0.15, 0.25, 0.325, 0.4, 0.475, 0.55, 0.7, 0.85, 1.0, 1.25, 1.5, 2.5, 4.5]
OWN = [0, 0.07, 0.15, 0.25, 0.33, 0.4, 0.47, 0.55, 0.7, 0.85, 1.0, 1.25, 1.5, 2.5, 4.5]
RNG = np.random.default_rng(8)
BASE = np.exp(RNG.normal(0, .5, (17, 16))) * 1e-40
FLUX_ROW = np.linspace(.9, 1.1, 28).reshape(2, 14)
GRID = "3x3x3"


def sha(b):
    return hashlib.sha256(b if isinstance(b, bytes) else np.ascontiguousarray(b).tobytes()).hexdigest()


def by_hand(side, up=None):
    """The 205 bins, part by part."""
    out = []
    for cell in CELLS:
        lo, hi, k, s = PUB[cell // 16], PUB[cell // 16 + 1], cell % 16, 0.0
        for i, low in enumerate(UNION[:-1]):
            if lo <= low < hi:
                s += side[i][k] * (1 if up is None else up[max(j for j, e in enumerate(OWN[:-1]) if e <= low)])
        out.append(s)
    return np.array(out)


def savez(**a):
    buf = io.BytesIO()
    np.savez(buf, **{k: np.array(json.dumps(x)) if k == "meta" else x for k, x in a.items()})
    return buf.getvalue()


def tar(files, dot=""):
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w") as t:
        for name, raw in files:
            m = tarfile.TarInfo(dot + name)
            m.size = len(raw)
            t.addfile(m, io.BytesIO(raw))
    return buf.getvalue()


def names():
    """[(run, class)] as in the run list."""
    out = []
    for n in v.NAMES:
        cls = "shifted" if n.startswith("lat") else "response" if n.startswith("mp1") else "generator" if n.startswith("ms139") else "detector-weight" if n[3:].rpartition("_")[0] in c.sa.DETECTOR_BANDS else "weight"
        out.append((n + ("_b-_j-" if cls in ("shifted", "response") else ""), cls))
    return out + [(f"5b_{P}_b-_j-", "period") for P in ("PA", "PB", "PC")]


ARGV = ["--config", "R", "--pairs={B}:{J}"]
COLS = ("run", "class", "first", "writer", "variables", "swap", "limit", "known", "shared", "own", "released", "argv")


def listed(run, cls, argv):
    return {"run": run, "class": cls, "first": "0", "writer": "s5p_numerics", "variables": "pt,pz,eavail,q3,W", "swap": "0", "limit": "null", "known": "{}", "shared": json.dumps([["--npz", "/x", "f" * 64]]),
            "own": "[]", "released": "[]", "argv": json.dumps(argv)}


def lines(rows, cols):
    return ("\t".join(cols) + "\n" + "".join("\t".join(str(r[k]) for k in cols) + "\n" for r in rows)).encode()


def run(name, cls, side, choice, b=None, **more):
    """(table row, record, npz) of one run as ibu5_data.py writes them."""
    values = more.pop("values", by_hand(side))
    argv = [x.replace("{B}:{J}", f"{b}:{100 + b}" if b else "-:-") for x in (ARGV if cls in ("replica", "central") else ["--tag", name])]
    raw = savez(values=values, side=side.ravel(), meta={"run": name, "values_sha256": sha(values)}, **more)
    rec = {"schema": "ibu-5d/1", "run": name, "grid": GRID, "choice_sha256": choice, "iterations": 5, "verdict": "PASS", "controls": {"finite": {"pass": True}}, "writer": "s5p_numerics",
           "writer_argv": [*argv, "--npz", f"/mem/{'f' * 64}/x.npz"], "bank_weight_sha256": None, "w_sha256": sha(values), "xsec_sha256": sha(values), "weights": {"sha256": sha(raw)}}
    if b:
        rec["replica"] = {"replica": b, "paired_with_five_variables": True}
    row = {"run": name, "class": cls, "state": "PASS", "w_sha256": rec["w_sha256"], "xsec_sha256": rec["xsec_sha256"], "weights_sha256": rec["weights"]["sha256"], "own_wt_sha256": "-"}
    return [row, rec, raw]


class Case(unittest.TestCase):
    def setUp(self):
        self.at = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.n = 0

    def pin(self, raw):
        self.n += 1
        p = self.at / f"f{self.n}"
        p.write_bytes(raw)
        return {"path": str(p), "sha256": sha(raw)}

    def stops(self, words, call, *a, **k):
        with self.assertRaises(SystemExit) as e:
            call(*a, **k)
        self.assertRegex(str(e.exception), words)


def our_file(n=N):
    r = np.random.default_rng(4)
    f = by_hand(BASE)
    out = {"cells": CELLS, "runs": np.array(v.NAMES), "variations": f * np.exp(.02 * r.standard_normal((len(v.NAMES), 1)) + .001 * r.standard_normal((len(v.NAMES), 205))), "central": f,
           "replicas": f * np.exp(.01 * r.standard_normal((n, 205))), "seeds": np.array([[b, 100 + b] for b in range(1, n + 1)]), "periods": f * np.array([[1.], [1.01], [.99]]),
           "period_truths": f * np.array([[1.], [1.], [1.02]]), "exposure": np.array([.5, .3, .2]), "flux_weights": np.linspace(.5, 1.5, 100), "added_share": np.linspace(0, .01, 205),
           "V_without": np.diag((.05 * f) ** 2) + np.outer(.03 * f, .03 * f), "meta": {"result": "five variables", "status": "MADE UP"}}
    return out | {"V_with": 1.44 * out["V_without"]}


class Vectors(Case):
    def setUp(self):
        super().setUp()
        self.ours, self.r = our_file(), np.random.default_rng(6)
        self.factor = 1 + .01 * self.r.random((len(v.NAMES), 205))
        self.scale = 1 + .01 * self.r.random(205)
        self.choice = self.pin(json.dumps({"chosen": GRID, "rules": M.RULES}).encode())
        self.sides, self.runs, self.reps = {}, {}, {}
        for name, cls in names():
            self.sides[name] = BASE.copy() if name == "ms139_tune_v1" else BASE * np.exp(.05 * self.r.standard_normal((17, 16)))
            self.runs[name] = run(name, cls, self.sides[name], self.choice["sha256"])
        own = self.r.random(16)
        self.reps["central"] = run("central", "central", BASE, self.choice["sha256"], own_grid_regions=own)
        self.g1 = {"F_fold": np.array([own * 2, own, own * 3]), "meta": {"unit": "central", "ks": [4, 5, 10]}}
        for b in range(1, N + 1):
            self.sides[b] = BASE * np.exp(.05 * self.r.standard_normal((17, 16)))
            self.reps[f"data_b{b}_j{100 + b}"] = run(f"data_b{b}_j{100 + b}", "replica", self.sides[b], self.choice["sha256"], b)

    def doc(self, **more):
        rows = ("run", "class", "state", "w_sha256", "xsec_sha256", "weights_sha256", "own_wt_sha256")
        ours, out = self.pin(savez(**self.ours)), []
        items = list(self.runs.items())
        for part in (items[::2], items[1::2]):
            out.append({"tsv": self.pin(lines([r for _, (r, _, _) in part], rows)), "tar": self.pin(tar([(f"{k}/record.json", json.dumps(x).encode()) for k, (_, x, _) in part])),
                        "results": self.pin(tar([(f"{r['class']}/{k}.w.npz", raw) for k, (r, _, raw) in part], "./"))})
        reps = []
        items = list(self.reps.items())
        for part in (items[:9], items[9:]):
            reps.append({"tsv": self.pin(lines([r for _, (r, _, _) in part], rows)),
                         "tar": self.pin(tar([x for k, (r, rec, raw) in part if r["state"] == "PASS" for x in ((f"{k}/record.json", json.dumps(rec).encode()), (f"{k}/{k}.w.npz", raw))]))})
        return {"schema": "ibu5-inputs/1", "runs": self.pin(lines([listed(k, cls, ["--tag", k]) for k, cls in names()], COLS)), "pattern": self.pin(lines([listed("data_b{B}_j{J}", "replica", ARGV)], COLS)),
                "ours": ours, "factors": self.pin(savez(runs=self.ours["runs"], factors=self.factor, scale=self.scale, cells=CELLS, meta={"ours": ours["sha256"]})),
                "x01": self.pin(savez(phi_cv=np.ones(14), scale=FLUX_ROW)), "ref_g1": self.pin(savez(**self.g1)), "choice": self.choice, "parts": out, "replica_parts": reps} | more

    def go(self, **more):
        return M.vectors(self.doc(**more), self.at)

    def test_every_value_by_hand(self):
        got, said = self.go()
        self.assertEqual(got["runs"].tolist(), v.NAMES)
        for name, x, f in zip(v.NAMES, got["variations"], self.factor):
            side = self.sides[name + ("_b-_j-" if name.startswith(("lat", "mp1")) else "")]
            np.testing.assert_allclose(x, by_hand(side, FLUX_ROW[int(name[-1])] if "MINOS_" in name else None) * f, rtol=1e-12, err_msg=name)
        self.assertEqual(sum("MINOS_" in n for n in v.NAMES), 2)
        np.testing.assert_allclose(got["central"], by_hand(BASE) * self.scale, rtol=1e-12)
        np.testing.assert_allclose(got["replicas"], [by_hand(self.sides[b]) * self.scale for b in range(1, N + 1)], rtol=1e-12)
        np.testing.assert_allclose(got["periods"], [by_hand(self.sides[f"5b_{P}_b-_j-"]) for P in ("PA", "PB", "PC")], rtol=1e-12)
        for k in ("period_truths", "exposure", "flux_weights", "cells"):
            np.testing.assert_array_equal(got[k], self.ours[k])
        self.assertEqual(got["seeds"].tolist(), [[b, 100 + b] for b in range(1, N + 1)])
        self.assertEqual((said["variations"], said["replicas"], said["status"], said["grid"]), (200, N, "MADE UP", GRID))

    def test_a_missing_replica_is_left_out_and_a_missing_variation_stops(self):
        self.reps["data_b7_j107"][0]["state"] = "ValueError: x"
        got, said = self.go()
        self.assertEqual((said["replicas"], 7 in got["seeds"][:, 0], len(got["replicas"])), (N - 1, False, N - 1))
        np.testing.assert_allclose(got["replicas"][6], by_hand(self.sides[8]) * self.scale, rtol=1e-12)
        self.runs["S1_Flux_3"][0]["state"] = "FAIL"
        self.stops("S1_Flux_3: FAIL", self.go)
        del self.runs["S1_Flux_3"]
        self.stops("missing.*S1_Flux_3", self.go)

    def test_the_bit_for_bit_controls(self):
        self.g1["F_fold"][1, 3] *= 1 + 1e-15
        self.stops("REF-G1-139", self.go)
        self.g1["F_fold"][1] = np.load(io.BytesIO(self.reps["central"][2]))["own_grid_regions"]
        self.go()
        self.g1["meta"]["unit"] = "replica_1"
        self.stops("REF-G1-139", self.go)
        self.g1["meta"]["unit"] = "central"
        self.runs["ms139_tune_v1"] = run("ms139_tune_v1", "generator", BASE * (1 + 1e-15), self.choice["sha256"])
        self.stops("Tune v1", self.go)

    def test_refusals(self):
        def broken(where, name, words, change):
            keep = copy.deepcopy(where[name])
            change(where[name])
            self.stops(words, self.go)
            where[name] = keep
        rec = lambda **k: lambda x: x[1].update(k)  # noqa: E731
        broken(self.runs, "S1_Flux_1", "grid", rec(grid="fine"))
        broken(self.runs, "S1_Flux_1", "grid", rec(choice_sha256="0" * 64))
        broken(self.runs, "S1_Flux_1", "iterations", rec(iterations=4))
        broken(self.runs, "S1_Flux_1", "another program", rec(schema="ibu-2d/1"))
        broken(self.runs, "S1_Flux_1", "another program", rec(run="S1_Flux_2"))
        broken(self.runs, "S1_Flux_1", "verdict", rec(verdict="FAIL"))
        broken(self.runs, "S1_Flux_1", "arguments", rec(writer_argv=["--tag", "S1_Flux_2"]))
        broken(self.reps, "data_b3_j103", "not paired", rec(replica={"replica": 3}))
        broken(self.reps, "data_b3_j103", "replica 4", rec(replica={"replica": 4, "paired_with_five_variables": True}))
        broken(self.runs, "S1_Flux_1", "the file isn't", lambda x: x.__setitem__(2, self.runs["S1_Flux_2"][2]))

        def swapped(x):                                                   # another run's file, with a record that names it
            x[2] = self.runs["S1_Flux_2"][2]
            x[1]["weights"]["sha256"] = x[0]["weights_sha256"] = sha(x[2])
        broken(self.runs, "S1_Flux_1", "aren't the record's", swapped)
        self.runs["S1_Flux_1"] = run("S1_Flux_1", "weight", self.sides["S1_Flux_1"], self.choice["sha256"], values=by_hand(self.sides["S1_Flux_1"]) * (1 + 1e-9))
        self.stops("sums of its parts", self.go)
        self.runs["S1_Flux_1"] = run("S1_Flux_1", "weight", self.sides["S1_Flux_1"], self.choice["sha256"])
        self.reps["data_b4_j104"] = run("data_b4_j104", "replica", self.sides[3], self.choice["sha256"], 4)
        self.stops("two replicas are equal", self.go)
        self.reps["data_b4_j104"] = run("data_b4_j104", "replica", self.sides[4], self.choice["sha256"], 4)
        self.reps["data_b99_j100"] = run("data_b99_j100", "replica", self.sides[4], self.choice["sha256"], 99)
        self.stops("no replica of the list", self.go)
        del self.reps["data_b99_j100"]
        self.stops("don't belong", self.go, factors=self.pin(savez(runs=self.ours["runs"], factors=self.factor, scale=self.scale, cells=CELLS, meta={"ours": "0" * 64})))
        self.stops("schema", self.go, schema="x")
        self.runs["S1_New_0"] = run("S1_New_0", "weight", BASE, self.choice["sha256"])
        self.stops("isn't in the list", self.go)
        del self.runs["S1_New_0"], self.reps["central"]
        self.stops("no central value", self.go)


class Factors(tv.Both):
    def test_by_hand(self):
        ours = dict(self.A)
        f = M.factors(self.w.doc_own, self.base, self.p, self.view, self.without, ours)
        e, hand = self.m.e, lambda u: tv.tp.by_hand(u, "M205")[self.keep]
        for name, row in zip(f["runs"].tolist(), f["factors"]):
            want = self.s if not name.startswith("S1_") or name[3:].rpartition("_")[0] in c.sa.DETECTOR_BANDS else ours["variations"][ours["runs"].tolist().index(name)] / hand(self.own.u[name])
            np.testing.assert_allclose(row, want, rtol=1e-10, err_msg=name)
        self.assertGreater(np.abs(f["factors"][0] / self.s - 1).max(), 1e-9)
        np.testing.assert_array_equal(f["scale"], self.s)
        for k in ("central", "replicas"):
            self.stops("again", M.factors, self.w.doc_own, self.base, self.p, self.view, self.without, ours | {k: ours[k] * (1 + 1e-15)})


def ibu_file(ours, shift=0.0, bins=0.0, noise=.002, n=None):
    """A made-up IBU: our runs with a little noise of its own, times exp(-shift) and a pattern."""
    r = np.random.default_rng(12)
    move = np.exp(-shift - bins * np.where(np.arange(205) % 2, 1, -1))
    same = lambda x, s: x * np.exp(s * r.standard_normal(x.shape)) * move  # noqa: E731
    out = {k: ours[k] for k in ("cells", "runs", "seeds", "period_truths", "exposure", "flux_weights")}
    out |= {"variations": same(ours["variations"], .0002), "central": ours["central"] * move, "replicas": same(ours["replicas"], noise), "periods": same(ours["periods"], .001)}
    if n:
        out |= {k: out[k][:n] for k in ("replicas", "seeds")}
    return out


class Read(Case):
    N = 1100

    @classmethod
    def setUpClass(cls):
        cls.enterClassContext(mock.patch.object(D, "DRAWS", 300))          # the size expected by chance needs no precision here
        cls.ours = our_file(cls.N)
        k = cls.ours["runs"].tolist().index("ms139_tune_v1")
        cls.ours["variations"][k] = cls.ours["central"]

    def files(self, ibu, chosen=None, low=-.05, high=.05, **meta):
        numbers = {f"{t}, {w}": {"rms_pull_over_u": p, "value": p} for t, w, p in (("gibuu", "bins", .11), ("gibuu", "total", .02), ("nuwro", "bins", .07), ("nuwro", "total", .05))}
        ch = self.pin(json.dumps({"chosen": GRID, "rules": M.RULES, "grids": {GRID: {"numbers": numbers}, "fine": {"numbers": {}}}} | (chosen or {})).encode())
        ends = {"lowest": {"bins": [low] * 205, "total": low}, "highest": {"bins": [high] * 205, "total": high}}
        tr = self.pin(json.dumps({"schema": "ibu5-truths-read/1", "rules": M.RULES, "choice": ch["sha256"], "grid": GRID, "range": ends}).encode())
        ib = self.pin(savez(**ibu, meta={"result": M.RESULT, "status": "MADE UP", "choice": ch["sha256"], "inputs": "a" * 64} | meta))
        ou = self.pin(savez(**self.ours))
        return [x for k, p in (("ours", ou), ("ibu", ib), ("choice", ch), ("truths", tr)) for x in ("--" + k, p["path"], p["sha256"])]

    def go(self, ibu, **k):
        argv, out = self.files(ibu, **k), self.at / f"out{self.n}"
        with contextlib.redirect_stdout(io.StringIO()) as said:
            self.assertEqual(M.main(["prepare", *argv, "--out", str(out)]), 0)
            digest = sha((out / "prepared.json").read_bytes())
            self.argv, self.prepared = argv, (str(out), digest)
            self.assertEqual(M.main(["read", *argv, "--prepared", str(out), digest, "--out", str(out) + "r"]), 0)
        self.assertNotRegex(said.getvalue(), r"\d\.\d")                    # no number of the result on the screen
        return json.loads((Path(str(out) + "r") / "readout.json").read_text()), (Path(str(out) + "r") / "SUMMARY.md").read_text()

    def test_it_is_the_bound_rules_own_calculation(self):
        ibu = ibu_file(self.ours, .0001)
        r, text = self.go(ibu)
        a, b = self.ours, ibu | {"meta": {"result": "muon only", "status": "MADE UP"}}
        two = [self.pin(savez(**x)) for x in (a, b)]
        a, b = (D.load(p["path"], "x") for p in two)
        doc, z = D.prepare(a, b, "main", ())
        want, delta = D.read(a, b, doc, z)
        for k in ("outcome", "tests", "size", "total", "without_the_starting_shape", "with_the_run_period_term", "single_bins_beyond_3.67_sigma"):
            self.assertEqual(r[k], json.loads(json.dumps(want[k])), k)
        self.assertEqual((r["prepared"]["pull_over_our_uncertainty"]["bins"], r["prepared"]["pull_over_our_uncertainty"]["total"], r["prepared"]["grid_bins"]), (.11, .05, 6048))
        self.assertEqual(r["outcome"]["outcome"], 1)
        self.assertEqual(r["inside_the_range_of_the_known_truths"], {"bins": 205, "of": 205, "total": True, "bins_whose_range_is_for_our_own_pT_edges": int(np.isin(CELLS // 16, [0, 1, 3, 4, 5, 6]).sum()),
                                                                     "of_these_inside": int(np.isin(CELLS // 16, [0, 1, 3, 4, 5, 6]).sum())})
        self.assertIn("binned IBU in 6,048 bins of all five", text)
        self.assertIn(r["for_the_note"][-1], text)
        self.assertIn("205 of the 205 differences", text)

    def test_planted_differences(self):
        for shift, bins, want, found in ((.009, 0, 3, "total"), (.05, 0, 4, "total"), (0, .004, 3, "joint"), (0, .05, 4, "joint")):
            r, text = self.go(ibu_file(self.ours, shift, bins))
            self.assertEqual((r["outcome"]["outcome"], found in r["outcome"]["found"]), (want, True), (shift, bins, r["tests"], r["size"]))
            self.assertIn("alone shift the IBU result by about", text)
            self.assertIn({3: "The two results differ by more than", 4: "The two results disagree in"}[want], text)
            self.assertAlmostEqual(r["total"]["delta_percent"], 100 * (np.exp(np.log(self.ours["central"].sum() / ibu_file(self.ours, shift, bins)["central"].sum())) - 1), places=9)

    def test_fewer_replicas(self):
        r, text = self.go(ibu_file(self.ours, .0001, n=900))
        self.assertEqual((r["prepared"]["replicas"], r["tests"]["joint"]), (900, None))
        self.assertIn("Only 900 replicas were usable", text)
        self.assertNotIn("over the 205 bins together. Our", text)

    def test_the_count_in_the_range(self):
        delta = np.append(np.linspace(-1, 1, 205), .3)
        t = {"range": {"lowest": {"bins": [-.5] * 205, "total": -.1}, "highest": {"bins": [delta[150]] * 205, "total": .3}}}
        got = M.within(delta, t, CELLS)
        self.assertEqual((got["bins"], got["total"]), (int(((delta[:-1] >= -.5) & (delta[:-1] <= delta[150])).sum()), True))
        self.assertFalse(M.within(np.append(delta[:-1], .31), t, CELLS)["total"])
        self.assertEqual(got["of_these_inside"], sum(-.5 <= x <= delta[150] and PUB[k // 16:k // 16 + 2] != OWN[k // 16:k // 16 + 2] for x, k in zip(delta, CELLS)))

    def test_refusals(self):
        ibu = ibu_file(self.ours, .001)
        self.go(ibu)
        argv, (out, digest) = self.argv, self.prepared
        self.stops("sha256", M.main, ["read", *argv, "--prepared", out, "0" * 64, "--out", str(self.at / "x")])
        self.stops("exists", M.main, ["prepare", *argv, "--out", out])
        other = self.files(ibu_file(self.ours, .02))
        self.stops("isn't the one that was prepared", M.main, ["read", *other, "--prepared", out, digest, "--out", str(self.at / "x")])
        self.stops("isn't the one that was prepared", M.main, ["read", *self.files(ibu, low=-.04), "--prepared", out, digest, "--out", str(self.at / "x")])       # other known truths, the same V
        for k in ({"result": "muon only"}, {"choice": "0" * 64}):
            self.stops("aren't", M.main, ["prepare", *self.files(ibu, **k), "--out", str(self.at / "y")])
        self.stops("aren't of one grid", M.main, ["prepare", *self.files(ibu, chosen={"chosen": "fine"}), "--out", str(self.at / "y")])
        self.stops("aren't of one grid", M.main, ["prepare", *self.files(ibu, chosen={"rules": "x"}), "--out", str(self.at / "y")])
        with mock.patch.object(M, "DIFF205", "0" * 64):
            self.stops("isn't the program of the bound rule", M.main, ["prepare", *argv, "--out", str(self.at / "z")])


class Words(unittest.TestCase):
    """Every outcome in the bound words."""

    def text(self, found, small, total=.2, bins=.3, n=None, joint=True, **more):
        kinds = ["total", "joint"] if joint else ["total"]
        n = n or ((1 if all(small.values()) else 2) if not found else 3 if all(small[k] for k in found) else 4)
        o = {"outcome": n, "found": found, "small": {k: small[k] for k in kinds}}
        r = {"outcome": o, "size": {"total": total, "bins": bins}, "total": {"delta_percent": -1.26, "interval_95_of_our_uncertainty": [-.31, .1]}, "tests": {"joint": {} if joint else None},
             "with_the_run_period_term": {"outcome": o}, "without_the_starting_shape": {"outcome": o}, "single_bins_beyond_3.67_sigma": [],
             "prepared": {"grid_bins": 1792, "pull_over_our_uncertainty": {"total": .04, "bins": .12}, "size_expected_by_chance": {"without": {"total": .4, "bins": .5}}, "small_can_hardly_be_reached": [],
                          "replicas": 900}}
        r.update({k: x for k, x in more.items() if k != "prepared"})
        r["prepared"].update(more.get("prepared", {}))
        return M.paragraph(r, {"bins": 151})

    def test_outcomes_1_and_2(self):
        t = self.text([], {"total": True, "joint": True})
        self.assertEqual(len(t), 3)
        self.assertEqual(t[1], "The two results agree within the uncertainties that they do not share, both in the total cross section and over the 205 bins together. Our total is 1.3% smaller, and the "
                               "95% interval for the difference runs from -0.31 to +0.10 times our uncertainty.")
        self.assertIn("1,792 bins", t[0])
        self.assertTrue(t[-1].startswith("On the measured data, 151 of the 205 differences lie within the range that the two methods show in simulation for seven known truths; in six of the 14 pT rows, this "
                                         "range belongs to rows whose edges differ by 0.005 GeV/c. Several of these truths are related, so we give no probability."))
        self.assertEqual(sum(a != b for a, b in zip(zip(PUB, PUB[1:]), zip(OWN, OWN[1:]))), 6)
        wide = M.said({"outcome": 1}, {}, {"total": {"delta_percent": 2.0, "interval_95_of_our_uncertainty": [-.1, .33]}}, True)
        self.assertTrue(wide.endswith("times our uncertainty. So a difference larger than 0.32 of our uncertainty is not excluded."))
        self.assertIn("2.0% larger", wide)
        t = self.text([], {"total": True, "joint": False}, bins=.45)
        self.assertEqual(t[1], "The test finds no difference between the two results, but it is too weak to call this agreement. The difference is 0.20 times our uncertainty for the total and typically 0.45 "
                               "times our uncertainty (root mean square) for a single bin, and we had set 0.32 as the largest value that we call small.")

    def test_outcomes_3_and_4(self):
        both = {"total": True, "joint": True}
        t = self.text(["total", "joint"], both)
        self.assertEqual(t[1], "The two results differ by more than the uncertainties that they do not share can explain, in both the total cross section and the 205 bins taken together. The difference is "
                               "small compared with the uncertainty we quote: 0.20 times it for the total and typically 0.30 times it (root mean square) for a single bin. Our reported uncertainty does "
                               "not include this difference.")
        self.assertEqual(t[2], "In simulation, the sparsely filled bins of this binning alone shift the IBU result by about 0.04 times our uncertainty in the total cross section and 0.12 times our "
                               "uncertainty in the 205 bins taken together (root mean square); in six of the 14 pT rows, these numbers belong to rows whose edges differ by 0.005 GeV/c.")
        self.assertTrue(self.text(["total"], both)[1].endswith("In the 205 bins taken together, the test finds no difference."))
        t = self.text(["total"], {"total": True, "joint": False}, bins=.5)
        self.assertTrue(t[1].endswith("In the 205 bins taken together, the test finds no difference, but it is too weak to call this agreement."))
        self.assertNotIn("0.12", t[2])
        t = self.text(["total", "joint"], {"total": True, "joint": False}, bins=.8)
        self.assertEqual(t[1], "The two results disagree in the 205 bins taken together. They differ by typically 0.80 times our uncertainty (root mean square) in a single bin, more than the uncertainties "
                               "that they do not share can explain. Our reported uncertainty does not include this difference. In the total cross section, they differ too, but by little compared with "
                               "our uncertainty (0.20 times it).")
        self.assertIn("0.12 times our uncertainty in the 205 bins", t[2])
        self.assertNotIn("0.04", t[2])
        t = self.text(["total"], {"total": False, "joint": True}, total=.9)
        self.assertIn("The two results disagree in the total cross section. They differ by 0.90 times our uncertainty in the total, more", t[1])
        t = self.text(["total", "joint"], {"total": False, "joint": False}, total=.9)
        self.assertIn("disagree in both the total cross section and the 205 bins taken together", t[1])
        self.assertNotIn("too, but", t[1])
        t = self.text(["total"], {"total": True}, joint=False)
        self.assertTrue(t[1].endswith("0.20 times it for the total. Our reported uncertainty does not include this difference."))

    def test_the_additions(self):
        ok = {"total": True, "joint": True}
        t = self.text([], ok, with_the_run_period_term={"outcome": {"outcome": 2, "found": [], "small": {"total": True, "joint": True}}})
        self.assertTrue(t[2].startswith("With the run-period term, which counts part of the statistics twice, the outcome would be: The test finds no difference"))
        t = self.text([], ok, without_the_starting_shape={"outcome": {"outcome": 3, "found": ["total"]}})
        self.assertEqual(t[2], "This holds only because the choice of the starting simulation counts as an uncertainty. Without that term, the test finds a difference in the total cross section.")
        one = [{"bin": 17, "sigma": 4.}]
        self.assertEqual(self.text([], ok, **{"single_bins_beyond_3.67_sigma": one})[2], "1 single bin differs by more than 3.67 times the uncertainty of the difference, our limit for naming one: "
                                                                                           "pT 0.075 to 0.15 and p∥ 2 to 2.5 GeV/c.")
        self.assertIn("4 single bins differ by more than 3.67 times the uncertainty of the difference, our limit for naming one. [appendix: ", self.text([], ok, **{"single_bins_beyond_3.67_sigma": one * 4})[2])
        t = self.text([], ok, prepared={"small_can_hardly_be_reached": ["total", "bins"]})
        self.assertEqual(t[2:4], ["Chance alone would give about 0.40 in the total cross section, so a small difference could hardly be found there.",
                                  "Chance alone would give about 0.50 in the 205 bins taken together, so a small difference could hardly be found there."])
        self.assertEqual(self.text([], {"total": True}, joint=False)[2], "Only 900 replicas were usable, too few to test the 205 bins together, so we judge the total alone.")
        self.assertEqual([len(self.text(f, ok)) for f in ([], ["total"], ["joint"])], [3, 4, 4])


del tv.Both                                                                 # only its child here runs


if __name__ == "__main__":
    unittest.main()
