#!/usr/bin/env python3
"""Tests of vectors_205.py on made-up runs: for A the made-up version 2 of nd-unfolding/tests/test_v2_own_weights.py, for B the made-up runs of ../covariance/test_cov_2d.py.
    python3 -B test_vectors_205.py"""
import contextlib
import copy
import io
import json
import sys
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "covariance"), str(HERE.parents[7] / "nd-unfolding/tests")]
sys.modules["v2_projection_figure"] = mock.MagicMock()            # test_v2_projection.py imports it, and it needs matplotlib; nothing here draws
import test_cov_2d as tc  # noqa: E402
import test_v2_own_weights as tw  # noqa: E402
import vectors_205 as v  # noqa: E402

tp, pj, sa, va, uc = tw.tp, v.pj, v.sa, v.va, v.uc
N = 24                                                          # the made-up version 2's replicas
SHARE = {"PA": .25, "PB": .25, "PC": .5}


def record(name, b):
    m = copy.deepcopy(tc.member(tc.PATTERN, b))
    m[2]["replica"] |= {"paired_with_five_variables": True, "seeds": {"data": b, "simulation": b + 10_000_000}}
    return m


B_RUNS = [m[:4] for m in tc.ALL if not m[0].startswith("data_b")] + [record(None, b) for b in range(1, N + 1)]


def archives(change=None):
    out = []
    for m in B_RUNS:
        m = copy.deepcopy(m)
        if m[0] in (change or {}):
            change[m[0]](m)
        out.append((*m, tc.finish(m[2], m[3])))
    return [tc.archive(out[k::2]) for k in range(2)]


class Both(tc.Case):
    @classmethod
    def setUpClass(cls):
        w = tw.Projection
        w.setUpClass()
        cls.w, cls.m, cls.base, cls.own = w, w.m, w.base, w.own
        cls.p, cls.view = w.p, w.r["views"]["M205"]
        cls.cells = cls.p["M205/cells"]
        cls.enterClassContext(mock.patch.object(v, "CELLS", cls.cells))
        cls.keep = tp.by_hand(cls.m.e.u[va.CENTRAL], "M205") > 0
        cls.s = cls.p["M205/f"] / cls.p["M205/g"]
        added = tp.Measure.hand_blocks(cls, "M205")["inflation"] * np.outer(cls.s, cls.s)
        cls.without = {**{k: cls.p[k] for k in ("M205/f", "M205/g", "M205/cells")}, "M205/V": cls.p["M205/V"] - added}
        cls.flux = (cls.base / cls.m.e.doc["flux_constraint"]["path"]).read_bytes()
        cls.A, cls.said = cls.five()
        cls.PARTS = archives()

    @classmethod
    def five(cls, doc=None, projection=None, view=None, without=None):
        return v.five(doc or cls.w.doc_own, cls.base, projection or cls.p, view or cls.view, without or cls.without)

    def two_inputs(self, change=None, **more):
        return self.inputs(parts=archives(change) if change else self.PARTS, **{"replicas": N, "flux_constraint": self.pin(self.flux), **more})

    def stops(self, words, call, *a, **kw):
        with self.assertRaises(SystemExit) as e:
            call(*a, **kw)
        self.assertRegex(str(e.exception), words)


class Values(Both):
    def rows(self, a):
        return dict(zip(a["runs"].tolist(), a["variations"]))

    def test_a_by_hand(self):
        e, m, o, x = self.m.e, self.m, self.own, self.rows(self.A)
        hand = lambda u: tp.by_hand(u, "M205")[self.keep]  # noqa: E731
        want = {}
        for band, n in sa.EXPECT.items():
            for i in range(n):
                k = f"S1_{band}_{i}"
                if band in sa.DETECTOR_BANDS:
                    want[k] = hand(e.u[k]) * self.s
                else:
                    none, phi = o.none[k]
                    extra = np.zeros(tp.SHAPE)
                    extra[:, :, 0, 0, 0] = none * 1e4 / (phi[uc.parent_pt()][:, None] * tp.NUCLEONS * tp.POT)
                    want[k] = hand(o.u[k] + extra / tp.VOL)
        for band in sa.LATERAL_BANDS:
            for i in (0, 1):
                f = e.scale[i][uc.parent_pt()].reshape(-1, 1, 1, 1, 1) if band == sa.MINOS else 1
                want[f"lat_{band}_{i}"] = hand(e.u[f"lat_{band}_{i}_b-_j-"] * f) * self.s
        want |= {f"mp1s1_{k}": hand(u) * self.s for k, u in m.resp.items() if not k.startswith(("zero", "xtalk"))} | {f"ms139_{k}": hand(u) * self.s for k, u in m.model.items()}
        self.assertEqual(set(x), set(want))
        self.assertEqual(len(x), 175 + 10 + 8 + 4)
        for k in want:
            np.testing.assert_allclose(x[k], want[k], rtol=1e-10, err_msg=k)
        np.testing.assert_array_equal(self.A["central"], self.p["M205/f"])
        np.testing.assert_allclose(self.A["replicas"], [hand(e.u[f"data_b{b}_j{100 + b}"]) * self.s for b in range(1, N + 1)], rtol=1e-10)
        np.testing.assert_allclose(self.A["periods"], [hand(m.per[P]) for P in SHARE], rtol=1e-10)
        np.testing.assert_allclose(self.A["period_truths"], [hand(m.truth[P]) for P in SHARE], rtol=1e-10)
        self.assertEqual(self.A["exposure"].tolist(), list(SHARE.values()))
        self.assertEqual(self.A["seeds"].tolist(), [[b, 100 + b] for b in range(1, N + 1)])
        np.testing.assert_array_equal(self.A["V_with"], self.p["M205/V"])
        self.assertGreater(np.abs(self.A["V_with"] - self.A["V_without"]).max(), 0)
        self.assertEqual(self.A["added_share"].tolist(), self.view["added_share"])
        self.assertLess(self.said["covariance_max_over_sigma"], 1e-10)

    def test_b_by_hand(self):
        with mock.patch.dict(tc.SHARES, SHARE):
            got = {P: tc.truths(P) for P in SHARE}
            b, said = v.two(self.two_inputs(periods=self.periods()), self.d)
        x, dens = self.rows(b), {m[0]: m[3]["xsec"] for m in B_RUNS}
        on = np.isin(v.c.KEEP, self.cells)
        hand = lambda u: tc.integral(u)[on]  # noqa: E731
        self.assertEqual((on.sum(), len(x)), (203, 197))
        up = [int(np.flatnonzero(v.c.OWN_PT <= lo)[-1]) for lo in tc.PT[:-1]]
        for k, row in x.items():
            u = dens[k if k.startswith(("S1_", "ms139_")) else k + "_b-_j-"]
            if "MINOS_" in k:
                u = u * np.array([tc.X01[int(k[-1])][j] for j in up])[:, None]
            np.testing.assert_allclose(row, hand(u), rtol=1e-12, err_msg=k)
        np.testing.assert_allclose(b["central"], hand(tc.BASE), rtol=1e-12)
        np.testing.assert_allclose(b["replicas"], [hand(dens[f"data_b{i}_j{100 + i}"]) for i in range(1, N + 1)], rtol=1e-12)
        self.assertEqual(b["seeds"].tolist(), [[i, 100 + i] for i in range(1, N + 1)])
        np.testing.assert_allclose(b["periods"], [hand(dens[f"5b_{P}_b-_j-"]) for P in SHARE], rtol=1e-12)
        area = np.outer(np.diff(tc.PT), np.diff(tc.PZ))
        np.testing.assert_allclose(b["period_truths"], [hand(got[P][0] / area) for P in SHARE], rtol=1e-10)
        self.assertFalse({"V_without", "V_with", "added_share"} & set(b))
        v.together(self.A, b, N)
        self.assertEqual(said["runs"], {"variations": 203, "replicas": N, "not used": 0})

    def test_b_has_the_covariance_of_cov_2d(self):
        d = self.two_inputs()
        b, _ = v.two(d, self.d)
        self.assertNotIn("periods", b)
        on = np.isin(v.c.KEEP, self.cells)
        with mock.patch.object(v.c, "noise_study", lambda *a: {}):       # 24 replicas have no inverse
            out, _ = v.c.build(d, self.d)
        want = out["V_without"][np.ix_(on, on)]
        self.assertLess(pj.scaled_max(v.covariance(b), want, want), 1e-10)


class Refusals(Both):
    def test_a(self):
        cut = lambda a, k, f: {**a, k: f(a[k].copy())}  # noqa: E731
        moved = lambda V: V * 1.000001  # noqa: E731
        self.stops("does not come out again", self.five, without=cut(self.without, "M205/V", moved))
        self.stops("does not come out again", self.five, without={**self.without, "M205/V": self.p["M205/V"]})      # the set with the scale factors
        self.stops("does not come out again", self.five, projection=cut(self.p, "M205/X_stat", lambda X: X[::-1]))
        self.stops("not of one central value", self.five, without=cut(self.without, "M205/f", moved))
        self.stops("not the projection's", self.five, projection=cut(self.p, "M205/g", moved), without=cut(self.without, "M205/g", moved))
        self.stops("projection.json", self.five, view={**self.view, "f_B": self.view["f_B"][::-1]})
        self.stops("own weights", self.five, doc=self.m.doc)
        with mock.patch.dict(pj.PINS, central_union="0" * 64):
            self.stops("not version 2's", self.five)
        with mock.patch.object(v, "CELLS", v.c.KEEP):
            self.stops("205 reported bins", self.five)

    def test_b(self):
        name = f"data_b7_j{107}"
        def unpaired(m): m[2]["replica"]["paired_with_five_variables"] = False  # noqa: E704
        def zero(m): m[3]["xsec"] = np.zeros_like(m[3]["xsec"])  # noqa: E704
        def other(m): m[3]["xsec"] = m[3]["xsec"] * 1.01  # noqa: E704
        go = lambda change: v.two(self.two_inputs(change), self.d)  # noqa: E731
        self.stops("not paired", go, {name: unpaired})
        self.stops("not positive", go, {"S1_MaRES_0": zero})
        self.stops("response", go, {"mp1s1_em_p1_b-_j-": other})
        self.stops("Tune v1", go, {"ms139_tune_v1": other})

    def test_the_two_sides_must_fit(self):
        b, _ = v.two(self.two_inputs(), self.d)
        v.together(self.A, b, N)
        self.stops("24 and 24 replicas", v.together, self.A, b, 25)
        self.stops("replicas", v.together, self.A, {**b, "replicas": b["replicas"][:-1]}, N)
        self.stops("seeds", v.together, self.A, {**b, "seeds": b["seeds"][::-1]}, N)
        self.stops("seeds", v.together, {**self.A, "seeds": self.A["seeds"] + 1}, b, N)
        self.stops("different runs", v.together, self.A, {**b, "runs": b["runs"][::-1]}, N)
        self.stops("different cells", v.together, self.A, {**b, "cells": b["cells"] + 1}, N)
        self.stops("different flux_weights", v.together, self.A, {**b, "flux_weights": b["flux_weights"] * 1.001}, N)
        self.stops("exposure", v.together, self.A, {**b, "exposure": np.array([.3, .2, .5])}, N)
        x = dict(zip(b["runs"].tolist(), b["variations"]))
        pack = lambda x, X: v.packed(x, b["central"], X, b["seeds"], b["flux_weights"], None)  # noqa: E731
        self.stops("not the declared", pack, {k: r for k, r in x.items() if k != "S1_Flux_3"}, b["replicas"])
        self.stops("two replicas are equal", pack, x, b["replicas"][[0, 0, *range(2, N)]])
        self.stops("202 bins", pack, x, b["replicas"][:, 1:])


class Whole(Both):
    def test_the_command(self):
        files = {"five": self.base / "own-in.json", "projection": self.base / "own-out/projection.npz", "projection-json": self.base / "own-out/projection.json"}
        np.savez(self.d / "without.npz", **self.without)
        (self.d / "two.json").write_text(json.dumps(self.two_inputs()))
        files |= {"without": self.d / "without.npz", "two": self.d / "two.json"}
        argv = [x for k, p in files.items() for x in ("--" + k, str(p), tc.sha(p.read_bytes()))] + ["--replicas", str(N), "--out", str(self.d / "out")]
        said = io.StringIO()
        with contextlib.redirect_stdout(said):
            self.assertEqual(v.main(argv), 0)
        *names, last = said.getvalue().splitlines()
        self.assertEqual(sorted(names), sorted(f"{tc.sha((self.d / 'out' / k).read_bytes())} {self.d / 'out' / k}" for k in ("A.npz", "B.npz", "vectors.json")))
        self.assertEqual(last, "pass: 197 runs and 24 replicas on both sides; run periods in A only")
        self.assertEqual((self.d / "out").stat().st_mode & 0o777, 0o700)
        a, b = (dict(np.load(self.d / f"out/{k}.npz")) for k in "AB")
        for k in self.A:
            np.testing.assert_array_equal(a[k], self.A[k], err_msg=k)
        self.assertEqual(set(a) - set(b), {"periods", "period_truths", "exposure", "V_with", "V_without", "added_share"})
        ma, mb = (json.loads(str(z["meta"])) for z in (a, b))
        self.assertEqual((ma["result"], mb["result"], ma["status"], mb["status"]), ("five variables", "muon only", "MADE UP", "MADE UP"))
        self.assertEqual(ma["inputs_sha256"]["two"], tc.sha((self.d / "two.json").read_bytes()))
        doc = json.loads((self.d / "out/vectors.json").read_text())
        self.assertEqual((doc["runs"], doc["periods_in_B"], doc["files_sha256"]["A.npz"]), (197, False, tc.sha((self.d / "out/A.npz").read_bytes())))
        self.stops("exists", v.main, argv)
        argv[2] = "0" * 64
        self.stops("sha256", v.main, argv)


def load_tests(loader, _tests, _pattern):
    s = unittest.TestSuite()
    for k in (Values, Refusals, Whole):
        s.addTests(loader.loadTestsFromTestCase(k))
    return s


if __name__ == "__main__":
    unittest.main()
