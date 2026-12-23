#!/usr/bin/env python3
"""Tests of the JOINT-139 rules in s5p_joint.py, s5p_inference.py, s5p_seqstop.py and s5p_form.py, on made-up results in six test cells.

    python3 -B nd-unfolding/joint139/test_evaluate139.py [-v]
"""
import os
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
import contextlib
import copy
import importlib.util
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

HERE = Path(__file__).resolve().parent
ND, REPO = HERE.parent, HERE.parents[1]
sys.path[:0] = [str(HERE), str(ND)]
import design139  # noqa: E402
import ratios139  # noqa: E402
import rounds139  # noqa: E402
import setupjobs139  # noqa: E402
import s5p_form as form  # noqa: E402
import s5p_inference as si  # noqa: E402
import s5p_joint as sj  # noqa: E402
import s5p_seqstop as ss  # noqa: E402

OLD = "e559500c5a81c5627a1228eb38ef6fba44ec1af2"          # main before the JOINT-139 changes
CELLS = [0, 30, 60, 120, 121, 230]                         # 60 and 230 have p_parallel above 6 GeV/c
GRID = {"c": [0.0, 0.5, 1.0], "k": [-1.0, -0.5, 0.0, 0.5, 1.0]}
U, NAMES, PZ = sj.j_matrix({}, CELLS)
DOM = PZ <= 1
assert DOM.sum() == 4
N = U.shape[1]
MODEL, DET, LAT = ["2p2h", "MaRES"], ["MinosEfficiency"], ["B"]


def quiet(fn, *args):
    with contextlib.redirect_stdout(io.StringIO()) as out:
        return fn(*args), out.getvalue()


def own_statistics(f, mu, W):
    """T_total and T_shape, written separately: the shape covariance is inverted with a pseudo-inverse instead of dropping a cell."""
    r = f - mu
    p, q, n = f / f.sum(), mu / mu.sum(), f.size
    J = (np.eye(n) - p[:, None]) / f.sum()
    C = J @ W @ J.T
    return r @ np.linalg.solve(W, r), (p - q) @ np.linalg.pinv(C, rcond=1e-11, hermitian=True) @ (p - q)


REAL_RULES, REAL_DATA, REAL_PILOT = design139.RULES, design139.DATA, design139.PILOT


class Base(unittest.TestCase):
    """Two generators: A (MnvTune's place, no fine-bin step) and G (with one). V, S and d1 are given, as FREEZE.json will give them."""
    B = 200

    def setUp(self):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        d = self.d = Path(td.name)
        r = self.rng = np.random.default_rng(5)
        self.x0 = r.uniform(0.5, 1.5, N) * 1e-39
        self.scale = U @ self.x0
        for sub in ("A", "G", "P", "o"):
            (d / sub).mkdir()
        for g, base in (("A", 1000), ("G", 3000)):
            for i in range(self.B):
                self.product(g, base + i, self.noise())
        for i in range(200):
            self.product("P", 5000 + i, 1.15 * self.noise(), alternative={"sha256": "p" * 64})
        for name, x in (("b0", 0.998), ("b1", 1.002), ("data", 1.015 + 0.3 * r.normal(size=N)), *((f"j{i}", 1 + 1e-3 * r.normal(size=N)) for i in range(3))):
            np.savez(d / "o" / f"{name}.npz", xsec_flat=self.x0 * x)
        for g in "AG":
            np.savez(d / f"pred{g}.npz", xsec_flat=self.x0, sumw2_flat=(0.02 * self.x0) ** 2)
            np.savez(d / f"S{g}.npz", S_J=np.where(DOM | (g == "A"), 0.010 * self.scale * r.normal(size=6), 0))
        np.savez(d / "d1.npz", D_J=np.where(DOM, 0.012 * self.scale * r.normal(size=6), 0))
        L = r.normal(size=(6, 6)) * 0.3 + np.eye(6)
        np.savez(d / "V.npz", V=(L @ L.T) * np.outer(self.scale, self.scale) * 0.01 ** 2)
        cells = {"schema": ratios139.CELLS_SCHEMA, "eavail_definition": ratios139.MASS, "events_sha256": ratios139.EVENTS_SHA, "control_135": "PASS",
                 "edges": ratios139.s5p_stage1_inspect.J_EDGES, "supported_cells": CELLS}
        (d / "cells.json").write_text(json.dumps(cells))
        null = lambda g, base, s0, **kw: {"prediction": str(d / f"pred{g}.npz"), "calibration_glob": str(d / g / "*.npz"), "surrogate_seed0": s0,  # noqa: E731
                                          "calibration_n": {"max": 1999, "min": 200 if g == "A" else 0, "sequential_status": str(d / f"st/{g}-final.json")},
                                          "form": {"seed_base": base, "equal": {"hypothesis.sha256": g * 64, "alternative": None}}, **kw}
        self.design = {"cells": self.pin("cells.json"), "alpha_family": 0.05, "versions": GRID, "factor_report": 3, "looks": [200, 400],
                       "lateral_endpoints": {"B": [str(d / "o/b0.npz"), str(d / "o/b1.npz")]}, "data_jitters": [str(d / f"o/j{i}.npz") for i in range(3)],
                       "data_central": str(d / "o/data.npz"),
                       "product_form": {"equal": {"iters": 5, "joint139.flux_draw.rule": "constraint weights"}, "code_sha256": {"a.py": "1", "b/c.py": "2"},
                                        "nuisance": {"model": MODEL, "detector": DET, "lateral": LAT, "flux_versions": 100}},
                       "process_shift": {g: self.pin(f"S{g}.npz") for g in "AG"},
                       "m1_shift": {"A": {"none": "the hypothesis is the simulation itself"}, "G": self.pin("d1.npz") | {"factor": 2.4}},
                       "nulls": {"A": null("A", 1000, 10), "G": null("G", 3000, 20, domain="pz_lt_6")},
                       "power": {"P": {"glob": str(d / "P/*.npz"), "surrogate_seed0": 30, "n": 200, "null": "A",
                                       "form": {"seed_base": 5000, "equal": {"hypothesis.sha256": "A" * 64, "alternative.sha256": "p" * 64}}}}}
        self.pin_inputs()
        rules = {k: self.design[k] for k in ("alpha_family", "factor_report", "versions", "looks")}
        rules["nulls"] = {g: {"seed_base": n["form"]["seed_base"], "surrogate_seed0": n["surrogate_seed0"], "domain": n.get("domain"), "min": n["calibration_n"]["min"], "max": 1999, "fine_step": g == "G"}
                          for g, n in self.design["nulls"].items()}
        rules["power"] = {"P": {"seed_base": 5000, "surrogate_seed0": 30, "n": 200, "null": "A"}}
        for name, new in (("RULES", copy.deepcopy(rules)), ("DATA", {"lateral_endpoints": ("B",), "data_jitters": 3}), ("PILOT", {"seed_base": 1000, "n": 200})):
            p = mock.patch.object(design139, name, new)
            p.start()
            self.addCleanup(p.stop)
        self.rules = design139.RULES

    def pin_inputs(self):
        self.design["inputs_sha256"] = {str(p): sj.sha256(p) for p in [*(self.d / "o").glob("*.npz"), *self.d.glob("pred*.npz")]}

    def pin(self, name):
        return {"path": str(self.d / name), "sha256": sj.sha256(self.d / name)}

    def noise(self):
        return self.x0 * (1 + 0.01 * self.rng.normal() + 0.3 * self.rng.normal(size=N))

    def product(self, folder, seed, x, name=None, **meta):
        g = folder if folder != "P" else "A"
        m = {"pseudo_seed": seed, "hypothesis": {"sha256": g * 64}, "alternative": None, "iters": 5, "code_sha256": {"a.py": "1"},
             "joint139": {"flux_draw": {"rule": "constraint weights"}, "code_sha256": {"b/c.py": "2"}},
             "nuisance_draw": {"flux": 7, "model": {k: f"{k}_0" for k in MODEL}, "detector": {k: 1 for k in DET}, "lateral_z": {"B": float(self.rng.normal())},
                               "normalization_z": float(self.rng.normal())}, **meta}
        np.savez(self.d / folder / (name or f"t_s{seed}.npz"), xsec_flat=x, meta=json.dumps(m))
        return m

    def final(self, g, B=None, **other):
        (self.d / "st").mkdir(mode=0o700, exist_ok=True)
        st = {"null": g, "B": self.B if B is None else B, "stop": True, "reason": "budget", "forced": "budget", "design_sha256": sj.sha256(self.d / "design.json"), "v_sha256": sj.sha256(self.d / "V.npz")}
        (self.d / f"st/{g}-final.json").write_text(json.dumps(st | other))

    counts = {}

    def evaluate(self, design=None, **other):
        (self.d / "design.json").write_text(json.dumps(design or self.design))
        for g in "AG":
            self.final(g, self.counts.get(g), **other)
        out = self.d / "res.json"
        out.unlink(missing_ok=True)
        rc, _ = quiet(sj.main, ["evaluate", "--design", str(self.d / "design.json"), "--v", str(self.d / "V.npz"), "--out", str(out)])
        self.assertEqual(rc, 0)
        return json.loads(out.read_text())


class Versions(Base):
    def own_p(self, g, shift):
        """The two p-values of one version, from the products, with this file's own statistics."""
        dom = DOM if g == "G" else np.ones(6, bool)
        V, spec = np.load(self.d / "V.npz")["V"], self.design["nulls"][g]
        mu, var = U @ self.x0, (U ** 2) @ (0.02 * self.x0) ** 2
        W = (V + np.diag(var))[np.ix_(dom, dom)]
        delta = (U @ (self.x0 * 1.002) - U @ (self.x0 * 0.998)) / 2
        s_num = np.std([U @ np.load(p)["xsec_flat"] for p in self.design["data_jitters"]], axis=0, ddof=1)
        obs = own_statistics((U @ np.load(self.design["data_central"])["xsec_flat"])[dom], mu[dom], W)
        k = np.zeros(2, int)
        for p in sorted((self.d / g).glob("*.npz")):
            with np.load(p) as z:
                f, m = U @ z["xsec_flat"], json.loads(str(z["meta"]))
            seed, n = m["pseudo_seed"], m["nuisance_draw"]
            f = (f + n["lateral_z"]["B"] * delta) * (1 + 0.014 * n["normalization_z"]) + np.random.default_rng([seed, 0x4A01]).normal(size=6) * s_num
            eps = np.random.default_rng([spec["surrogate_seed0"], seed, 0x4A02]).normal(size=6) * np.sqrt(var)
            k += np.array(own_statistics((f + shift)[dom], (mu + eps)[dom], W)) >= obs
        return tuple((k + 1) / (self.B + 1))

    def test_every_version_is_the_declared_shift(self):
        res = self.evaluate()
        SA, SG, d1 = np.load(self.d / "SA.npz")["S_J"], np.load(self.d / "SG.npz")["S_J"], np.load(self.d / "d1.npz")["D_J"]
        A, G = res["tests"]["A"], res["tests"]["G"]
        self.assertEqual((len(A["variants"]), len(G["variants"]), len(G["robustness_variants"]), A["robustness_variants"]), (3, 15, 15, {}))
        self.assertEqual((next(iter(A["variants"])), next(iter(G["variants"]))), ("c0 k0", "c0 k0"))
        for c in GRID["c"]:
            self.assertEqual(self.own_p("A", c * SA), tuple(A["variants"][f"c{c:g} k0"][s]["p"] for s in ("total", "shape")))
            for k in GRID["k"]:
                for table, F in (("variants", 2.4), ("robustness_variants", 3)):
                    with self.subTest(c=c, k=k, F=F):
                        self.assertEqual(self.own_p("G", c * SG + k * F * d1), tuple(G[table][f"c{c:g} k{k:g}"][s]["p"] for s in ("total", "shape")))
        for s in ("total", "shape"):
            self.assertEqual(G[s]["p"], max(v[s]["p"] for v in G["variants"].values()))
            self.assertEqual(G[s + "_robust"]["p"], max(v[s]["p"] for v in G["robustness_variants"].values()))      # in place of the factor, not added to it
            self.assertEqual(A[s + "_robust"]["p"], A[s]["p"])
        self.assertGreater(len({v["total"]["p"] for v in G["variants"].values()}), 5)                                # the versions do differ

    def test_the_report_can_be_below_the_claim(self):
        """With "replace", the old points drop out. A made-up p-value that is largest at the factor's own points must not enter the report."""
        real = si.mc_pvalue
        calls = []

        def fake(obs, null, *a):
            calls.append(1)
            return real(obs, null) | {"p": 0.9 if 6 < len(calls) <= 36 else 0.1}       # 3 versions of A, then 15 of G, two tests each
        with mock.patch.object(si, "mc_pvalue", fake):
            G = self.evaluate()["tests"]["G"]
        self.assertEqual((G["total"]["p"], G["total_robust"]["p"]), (0.9, 0.1))

    def test_from_factor_3_on_the_claim_is_the_report(self):
        self.design["m1_shift"]["G"]["factor"] = 3
        G = self.evaluate()["tests"]["G"]
        self.assertEqual((G["robustness_variants"], G["shift"]["report"], G["total_robust"]["p"]), ({}, "judged at F", G["total"]["p"]))
        np.savez(self.d / "zero.npz", D_J=np.zeros(6))
        self.design["m1_shift"]["G"] = self.pin("zero.npz") | {"factor": 2}
        G = self.evaluate()["tests"]["G"]
        self.assertEqual((G["robustness_variants"], G["shift"]["report"]), ({}, "the same as the claim, because the fine-bin step is zero"))

    def test_frozen_files_must_be_the_declared_ones(self):
        for change in (lambda D: D["m1_shift"]["G"].update(factor=1.9), lambda D: D["m1_shift"]["G"].update(factor=float("nan")),
                       lambda D: D["process_shift"]["G"].update(sha256="0" * 64), lambda D: D["process_shift"].update(G=self.pin("SA.npz")),   # not zero outside its cells
                       lambda D: D["versions"].update(c=[0.5, 1.0]), lambda D: D["versions"].update(k=[0.0, 0.0]), lambda D: D.pop("cells"),
                       lambda D: D["cells"].update(sha256="0" * 64)):
            D = copy.deepcopy(self.design)
            change(D)
            with self.subTest(D):
                self.assertRaises(SystemExit, self.evaluate, D)

    def test_a_changed_shift_file_is_found_before_a_result_is_opened(self):
        for table in ("process_shift", "m1_shift"):
            D = copy.deepcopy(self.design)
            D[table]["G"]["sha256"] = "0" * 64
            with mock.patch.object(sj, "xs", side_effect=AssertionError("a result was opened")), self.assertRaisesRegex(SystemExit, f"G, {table}: not the frozen file"):
                self.evaluate(D)

    def test_a_design_without_versions_is_no_old_design(self):
        """It has the form of the new products, so it can't go through the old rule with one version."""
        D = copy.deepcopy(self.design)
        del D["versions"]
        D["process_shift"] = D["m1_shift"] = {g: {"none": "x"} for g in "AG"}
        self.assertRaisesRegex(SystemExit, "differs from the declaration", self.evaluate, D)
        (self.d / "design.json").write_text(json.dumps(D))
        self.assertRaisesRegex(SystemExit, "differs from the declaration", ss.main, ["--design", str(self.d / "design.json"), "--v", str(self.d / "V.npz"), "--null", "G", "--status-dir", str(self.d / "s2")])


class States(Base):
    def test_no_claim_and_not_tested_stay_in_the_family(self):
        full = self.evaluate()
        for p in (self.d / "G").glob("*.npz"):
            p.unlink()
        a = copy.deepcopy(self.design)
        a["nulls"]["G"]["no_claim"] = "r = 1.2"
        self.counts = {"G": 0}
        for D, state in ((a, "no claim"), (self.design, "not tested")):
            res = self.evaluate(D)
            for s in ("total", "shape"):
                self.assertEqual((res["decisions"][f"G:{s}"]["decision"], res["decisions"][f"G:{s}"]["p"]), (state, 1.0))
                self.assertEqual(res["decisions_robust_kappa"][f"G:{s}"]["decision"], state)
                self.assertEqual(res["tests"]["A"][s], full["tests"]["A"][s])
            self.assertEqual(sorted(e["threshold"] for e in res["decisions"].values()), [0.0125, 0.05 / 3, 0.025, 0.05])        # four tests, as before
        self.product("G", 3000, self.noise())
        self.assertRaises(SystemExit, self.evaluate, a)             # no experiments may exist for a generator without a claim

    def test_a_fixed_state_decides_nothing_for_the_others(self):
        e = {"x": {"p": 1 / 2001, "k": 0, "B": 2000}, "y": {"p": 1.0, "k": 0, "B": 0, "state": "no claim"}, "z": {"p": 1.0, "k": 2000, "B": 2000}}
        for order in (list(e), list(e)[::-1]):
            d = si.holm_determined({k: e[k] for k in order}, name_unreached=True)
            self.assertEqual({k: v["decision"] for k, v in d.items()}, {"x": "rejected", "y": "no claim", "z": "not rejected"})
            self.assertEqual([d[k]["threshold"] for k in "xzy"], [0.05 / 3, 0.025, 0.05])          # the fixed state comes last, also against another p = 1
        self.assertRaises(ValueError, si.holm_determined, {"y": e["y"] | {"p": 0.5}})

    def test_after_an_undetermined_test_the_next_is_not_reached(self):
        e = {"a": {"p": 11 / 1001, "k": 10, "B": 1000}, "b": {"p": 0.9, "k": 899, "B": 1000}, "c": {"p": 0.95, "k": 949, "B": 1000}}
        self.assertEqual([v["decision"] for v in si.holm_determined(e, name_unreached=True).values()], ["undetermined", "not reached", "not reached"])
        self.assertEqual([v["decision"] for v in si.holm_determined(e).values()], ["undetermined"] * 3)
        e["a"] = {"p": 0.5, "k": 499, "B": 1000}
        self.assertEqual({v["decision"] for v in si.holm_determined(e, name_unreached=True).values()}, {"not rejected"})

    def test_the_evaluation_names_what_was_not_reached(self):
        entries = {"a": {"p": 11 / 1001, "k": 10, "B": 1000}, "b": {"p": 0.9, "k": 899, "B": 1000}, "c": {"p": 0.95, "k": 949, "B": 1000}}
        real, asked = si.holm_determined, []
        with mock.patch.object(si, "holm_determined", lambda e, a, **kw: asked.append(kw) or real(entries, a, **kw) | {k: {"decision": "x"} for k in e}):
            res = self.evaluate()
        self.assertEqual(asked, [{"name_unreached": True}] * 2)
        self.assertEqual((res["decisions"]["a"]["decision"], res["decisions"]["b"]["decision"]), ("undetermined", "not reached"))

    def test_power_needs_all_experiments_and_the_minimum(self):
        P = self.evaluate()["power"]
        self.assertEqual(P["levels"], [0.05, 0.0125])
        self.assertEqual(P["P"]["n"], 200)
        self.assertIn("claim_rule_determined", P["P"]["total"]["0.05"])
        self.assertEqual(set(P["P"]["total"]["0.05"]), {"claim_rule_determined"})       # no share by the point estimate
        D = copy.deepcopy(self.design)
        D["nulls"]["A"]["calibration_n"]["min"] = self.rules["nulls"]["A"]["min"] = 201
        self.assertIn("not_evaluated", self.evaluate(D)["power"]["P"])
        (self.d / "P/t_s5199.npz").unlink()
        self.assertIn("not_evaluated", self.evaluate(D)["power"]["P"])
        self.product("P", 5200, self.noise(), alternative={"sha256": "p" * 64})
        self.assertRaisesRegex(SystemExit, "power P: t_s5200.npz: a seed that is not declared", self.evaluate, D)
        (self.d / "P/t_s5200.npz").unlink()
        x = self.x0.copy()
        x[-1] = np.nan
        self.product("P", 5003, x, alternative={"sha256": "p" * 64})          # a bad file stops it, also in a set that isn't used
        for n, files in ((200, 199), (201, 199)):
            D["nulls"]["A"]["calibration_n"]["min"] = self.rules["nulls"]["A"]["min"] = n
            self.assertRaisesRegex(SystemExit, "power P: t_s5003.npz: a number that is not finite", self.evaluate, D)
        self.product("P", 5199, self.noise(), alternative={"sha256": "p" * 64})
        self.assertRaisesRegex(SystemExit, "power P: t_s5003.npz: a number that is not finite", self.evaluate, D)      # all are there, but the null stopped early


class Finite(Base):
    def test_a_planted_number_stops_the_evaluation(self):
        for name in ("data", "j1", "b0"):
            p = self.d / f"o/{name}.npz"
            body, x = p.read_bytes(), np.load(p)["xsec_flat"]
            for bad in (np.nan, np.inf):
                y = x.copy()
                y[np.flatnonzero(U[2])[0]] = bad
                np.savez(p, xsec_flat=y)
                self.pin_inputs()
                with self.subTest(name), np.errstate(invalid="ignore"), self.assertRaisesRegex(ValueError, "not finite"):
                    self.evaluate()
            p.write_bytes(body)
        self.pin_inputs()
        x = self.x0.copy()
        x[-1] = np.nan                                              # in a fine bin outside every test cell
        self.product("A", 1003, x)
        with self.assertRaisesRegex(SystemExit, "t_s1003.npz: a number that is not finite"):
            self.evaluate()

    def test_a_number_that_breaks_only_in_the_shape_division(self):
        """All cell integrals are finite and T_total is, but their sum is zero, so the result divided by its sum is not finite."""
        f = np.array([[1.0, -1.0, 2.0, -2.0]])
        mu, V = np.ones(4), np.eye(4)
        self.assertTrue(np.isfinite(si.stat_total(f[0], mu, V)))
        with np.errstate(all="ignore"), self.assertRaisesRegex(si.NotFinite, "result over its sum"):
            sj.statistics(f, mu, np.zeros(4), V, np.ones(4, bool), 0, draw=False)

    def test_a_sum_that_is_too_large(self):
        """Every number is finite, but the prediction's sum isn't, and dividing by it would give finite zeros."""
        f, mu = np.array([1e153, 1e153]), np.array([9e307, 9e307])
        with np.errstate(all="ignore"):
            self.assertRaisesRegex(ValueError, "sums over the cells", si.stat_shape, f, mu, 1e308 * np.eye(2))
            self.assertRaisesRegex(ValueError, "sums over the cells", si.stat_shape, mu, f, np.eye(2))

    def test_a_number_outside_the_tested_cells(self):
        """GiBUU is tested in part of the cells. A number that is not finite in another cell stops it as well."""
        f = np.ones((1, 3))
        f[0, 2] = np.nan
        self.assertRaisesRegex(ValueError, "cell integrals", sj.statistics, f, np.full(3, 0.9), np.zeros(3), np.diag([1.0, 2.0, 3.0]), np.array([True, True, False]), 0, draw=False)

    def test_every_p_value_and_power_refuses_it(self):
        good, bad = np.arange(1999.0), np.full(1999, np.nan)
        self.assertEqual(si.mc_pvalue(5000.0, good)["k"], 0)
        for call in (lambda: si.mc_pvalue(1.0, bad), lambda: si.mc_pvalue(np.nan, good), lambda: si.power(good, bad), lambda: si.power(bad, good),
                     lambda: si.power_determined(bad, [good], 0.05), lambda: si.power_determined(good, [good, bad], 0.05), lambda: si.critical_value(bad, 0.05),
                     lambda: si.besag_clifford(1.0, bad, 5, 100), lambda: sj.pvals_against(good, bad), lambda: sj.pvals_against(bad, good),
                     lambda: si.holm_determined({"a": {"p": np.nan, "k": 0, "B": 10}})):
            self.assertRaisesRegex(ValueError, "not finite", call)

    def test_a_metric_that_is_not_positive_definite(self):
        V = np.load(self.d / "V.npz")["V"]
        V[0, 1] = V[1, 0] = 5 * V[0, 0] + 5 * V[1, 1]
        np.savez(self.d / "V.npz", V=V)
        self.assertRaises(np.linalg.LinAlgError, self.evaluate)

    def test_a_metric_that_is_almost_symmetric(self):
        """Its lower triangle is positive definite, but the matrix isn't, and T_total would be about -8e9."""
        W = np.array([[1, 1 + 5e-10], [1 - 1e-12, 1]])
        np.linalg.cholesky(W)
        self.assertRaisesRegex(np.linalg.LinAlgError, "not symmetric", si.positive_definite, W)

    def test_only_an_old_design_may_have_a_rounding_difference_in_its_metric(self):
        """The numbers are from Codex's example. A new design stops."""
        W = np.array([[1, 0.25], [0.25000000000000006, 1]])
        self.assertRaisesRegex(np.linalg.LinAlgError, "not symmetric", si.positive_definite, W)
        sj.statistics(np.array([[2.0, 3.0]]), np.ones(2), np.zeros(2), W, np.ones(2, bool), 0, draw=False)
        V = np.load(self.d / "V.npz")["V"]
        self.assertTrue(np.array_equal(V, V.T))
        V[0, 1] = np.nextafter(V[0, 1], np.inf)
        np.savez(self.d / "V.npz", V=V)
        self.assertRaisesRegex(np.linalg.LinAlgError, "not symmetric", self.evaluate)

    def test_a_metric_that_is_not_symmetric(self):
        """Cholesky reads the lower triangle only and passes this one, whose T_total would be -2."""
        W = np.array([[1.0, 4.0], [0.0, 1.0]])
        np.linalg.cholesky(W)
        with self.assertRaisesRegex(np.linalg.LinAlgError, "not symmetric"):
            sj.statistics(np.full((1, 2), 2.0), np.ones(2), np.zeros(2), W, np.ones(2, bool), 0, draw=False)
        A = np.random.default_rng(1).normal(size=(40, 5))
        si.positive_definite(sj.ledoit_wolf(A * 1e-39)[0])


class Form(Base):
    def refused(self, text):
        with self.assertRaisesRegex(SystemExit, text):
            self.evaluate()

    def test_seeds(self):
        p = self.d / "G/t_s3007.npz"
        body = p.read_bytes()
        p.unlink()
        self.product("G", 3006, self.noise(), name="again_s3006.npz")      # one seed twice, one missing, the number is right
        self.refused("200 products with 199 seeds")
        (self.d / "G/again_s3006.npz").unlink()
        self.product("G", 3200, self.noise())                              # a seed of the next batch
        self.refused("are not the 200 seeds")
        (self.d / "G/t_s3200.npz").unlink()
        self.product("G", 3008, self.noise(), name="t_s3007.npz")          # the file name says another seed
        self.refused("its name and its recorded seed differ")
        p.write_bytes(body[:-40])
        self.refused("unreadable")

    def test_every_declared_value(self):
        ok = json.loads(str(np.load(self.d / "G/t_s3005.npz")["meta"]))
        n = ok["nuisance_draw"]
        for i, bad in enumerate(({"hypothesis": {"sha256": "A" * 64}}, {"alternative": {"sha256": "p" * 64}}, {"iters": 4}, {"code_sha256": {"a.py": "9"}},
                                 {"code_sha256": {"a.py": "1", "more.py": "1"}}, {"joint139": {"flux_draw": {"rule": "equal"}, "code_sha256": {"b/c.py": "2"}}},
                                 {"joint139": {}}, {"nuisance_draw": None}, {"nuisance_draw": n | {"model": {"MaRES": "MaRES_0"}}}, {"nuisance_draw": n | {"detector": {}}},
                                 {"nuisance_draw": n | {"flux": 100}}, {"nuisance_draw": n | {"flux": None}}, {"nuisance_draw": n | {"lateral_z": {"B": float("nan")}}},
                                 {"nuisance_draw": n | {"normalization_z": None}}, {"nuisance_draw": n | {"detector": {DET[0]: float("nan")}}}, {"extra": {"deep": [1, {"x": float("inf")}]}},
                                 {"code_sha256": {"a.py": "1", "b/c.py": "9"}}, {"code_sha256": []}, {"nuisance_draw": n | {"model": MODEL}})):
            with self.subTest(i):
                self.product("G", 3005, self.noise(), **bad)
                self.refused("FORM: 1 of 200 products refused; first: t_s3005.npz")
        m = self.product("G", 3005, self.noise())
        for i, (rec, more) in enumerate((([], {}), (m, {"xtrue_flat": np.array([np.nan, 1.0])}), (m, {"names": np.array(["x"])}))):
            np.savez(self.d / "G/t_s3005.npz", xsec_flat=self.noise(), meta=json.dumps(rec), **more)
            with self.subTest(f"array or record {i}"):
                self.refused("FORM: 1 of 200 products refused; first: t_s3005.npz")
        np.savez(self.d / "G/t_s3005.npz", xsec_flat=self.noise(), meta=json.dumps(m), xtrue_flat=np.ones(3))
        self.evaluate()
        self.product("G", 3005, self.x0[:-1])
        self.refused("another size")

    def test_a_run_without_a_draw(self):
        want = self.design["product_form"]["nuisance"]
        self.assertIsNone(form.draw_problem(None, None))
        self.assertIsNotNone(form.draw_problem({"flux": 1}, None))
        self.assertIsNotNone(form.draw_problem(None, want))

    def test_the_design_must_declare_the_form(self):
        for change in (lambda D: D.pop("product_form"), lambda D: D["nulls"]["G"].pop("form"), lambda D: D["nulls"]["G"]["form"]["equal"].pop("hypothesis.sha256"),
                       lambda D: D["product_form"].update(code_sha256={}), lambda D: D["nulls"]["G"]["form"]["equal"].update(iters=5), lambda D: D["power"]["P"].pop("form"),
                       lambda D: D.update(looks=[400])):
            D = copy.deepcopy(self.design)
            change(D)
            self.assertRaises(SystemExit, self.evaluate, D)
        self.product("G", 3005, self.noise(), code_sha256={}, joint139={})      # a record without code, and a declaration without code
        self.assertRaisesRegex(SystemExit, "not complete", form.check, [str(self.d / "G/t_s3005.npz")], {"seed_base": 3005, "count": 1, "equal": {"iters": 5}, "code_sha256": {}, "nuisance": None}, N)

    def test_the_pilot_is_checked_too(self):
        D = self.design | {"v_ensemble_glob": str(self.d / "A/*.npz"), "v_ensemble_n": 200, "v_ensemble_form": self.design["nulls"]["A"]["form"]}
        args = lambda: ["build-v", "--design", str(self.d / "design.json"), "--out", str(self.d / "V2.npz")]  # noqa: E731
        with mock.patch.object(sj.Model, "symmetry", lambda *a: {}):
            (self.d / "design.json").write_text(json.dumps(D))
            self.assertEqual(quiet(sj.main, args())[0], 0)
            (self.d / "V2.npz").unlink()
            (self.d / "design.json").write_text(json.dumps(D | {"v_ensemble_form": self.design["nulls"]["G"]["form"]}))
            self.assertRaisesRegex(SystemExit, "not the declared 200", quiet, sj.main, args())
        for other in ({"v_ensemble_n": 199}, {"v_ensemble_form": self.design["nulls"]["G"]["form"]}):
            self.assertRaisesRegex(SystemExit, "not the declared 200", design139.check_pilot, D | other)


class Declared(Base):
    """design139.py: a design can't leave out a version or choose a number of the declaration, and names every file with its sum."""

    def test_the_rules_are_the_runs_own(self):
        rules = REAL_RULES
        self.assertEqual(design139.GENERATORS, rounds139.GENERATORS)
        self.assertEqual(rules["looks"], np.cumsum(rounds139.BATCHES).tolist())
        self.assertEqual({k: v["seed_base"] for k, v in rules["nulls"].items()}, {g["key"]: g["first"] for g in rounds139.round_groups(1)})
        self.assertEqual({k: (v["seed_base"], v["n"], v["null"]) for k, v in rules["power"].items()}, {g["key"]: (g["first"], g["count"], g["null"]) for g in rounds139.power_groups()})
        self.assertEqual([v["surrogate_seed0"] for v in rules["nulls"].values()], [2700000, 2720000, 2740000, 2760000, 2780000])
        self.assertEqual([v["surrogate_seed0"] for v in rules["power"].values()], [2951000, 2961000, 2971000, 2981000, 2991000, 3001000])
        self.assertEqual({g for g, v in rules["nulls"].items() if v["min"] == 1200}, {"mnvtune_v1", "genie_cv"})
        self.assertEqual(REAL_PILOT, {"seed_base": setupjobs139.PILOT_SEED, "n": setupjobs139.PILOT_N})
        self.assertEqual(REAL_DATA["lateral_endpoints"], tuple(sorted(rounds139.setup139.nullexp139.ne.LATERAL_BANDS)))

    def test_another_number_than_declared(self):
        self.evaluate()
        for i, change in enumerate((lambda D: D["versions"].update(c=[0.0]), lambda D: D["versions"].update(k=[0.0]), lambda D: D.update(factor_report=2.5), lambda D: D.pop("looks"), lambda D: D.update(looks=[200, 201]),
                                    lambda D: D.update(alpha_family=0.1), lambda D: D["m1_shift"].update(G={"none": "x"}), lambda D: D["nulls"].pop("G"), lambda D: D["nulls"]["G"].pop("domain"),
                                    lambda D: D["nulls"]["G"].update(surrogate_seed0=21), lambda D: D["nulls"]["A"]["calibration_n"].update(min=0), lambda D: D["power"].pop("P"),
                                    lambda D: D["nulls"]["A"].update(no_claim="x"), lambda D: D["data_jitters"].pop(), lambda D: D["inputs_sha256"].popitem(), lambda D: D.pop("inputs_sha256"))):
            D = copy.deepcopy(self.design)
            change(D)
            with self.subTest(i), mock.patch.object(sj, "test_null", side_effect=AssertionError("a result was opened")):
                self.assertRaisesRegex(SystemExit, "the design (differs|has)|sha256 of the design", self.evaluate, D)

    def test_a_changed_input(self):
        for p in ("predG.npz", "o/data.npz", "o/b1.npz", "o/j2.npz"):
            body = (self.d / p).read_bytes()
            with np.load(self.d / p) as z:
                a = {k: z[k] for k in z.files}
            a["xsec_flat"] = a["xsec_flat"] * 2
            np.savez(self.d / p, **a)
            self.assertRaisesRegex(SystemExit, f"{p}: not at the sha256", self.evaluate)
            (self.d / p).write_bytes(body)

    def test_the_final_status_must_be_this_ones(self):
        self.assertEqual(self.evaluate()["tests"]["G"]["stop"], {"B": 200, "reason": "budget", "forced": "budget"})
        for other in ({"null": "A"}, {"design_sha256": "0"}, {"v_sha256": "0"}):
            self.assertRaisesRegex(SystemExit, "another generator, design or V", self.evaluate, **other)
        self.assertRaisesRegex(SystemExit, "no reason for the stop", self.evaluate, reason=None)

    def test_there_is_one_rule_for_a_rejection(self):
        self.assertNotIn("holm_point", self.evaluate())


class Counts(Base):
    B = 800

    def test_one_tie_is_counted_and_reaches_every_rule(self):
        """One of 800 simulated statistics equals the observed one: k = 1, p = 2/801. With k = 0 the upper end would be 0.0046 and reject at 0.005."""
        self.design["looks"] = self.rules["looks"] = [800]
        real = sj.statistics

        first = {}

        def fixed(F, *a, draw=True, **kw):
            t = np.linspace(1, 2, len(F)) if draw else np.full(len(F), 5.0)
            if not draw or not np.array_equal(F, first.setdefault(int(kw["seeds"][0]), F)):
                t[0] = 5.0                                          # not in the unshifted version, which has k = 0
            return t, t
        asked = []
        holm = si.holm_determined
        with mock.patch.object(sj, "statistics", fixed), mock.patch.object(si, "holm_determined", lambda e, *a, **kw: asked.append(copy.deepcopy(e)) or holm(e, *a, **kw)):
            res = self.evaluate()
            (self.d / "st/G-final.json").unlink()
            quiet(ss.main, ["--design", str(self.d / "design.json"), "--v", str(self.d / "V.npz"), "--null", "G", "--status-dir", str(self.d / "st")])
        self.assertIsNot(real, fixed)
        for s in ("total", "shape"):
            self.assertEqual({k: asked[0][f"G:{s}"][k] for k in ("p", "k", "B")}, {"p": 2 / 801, "k": 1, "B": 800})
            self.assertEqual((res["decisions"][f"G:{s}"]["k"], res["decisions"][f"G:{s}"]["interval"][1]), (1, si.cp_interval(1, 800, 0.95)[1]))
            st = json.loads((self.d / "st/G-B800.json").read_text())["decisions"][s]
            self.assertEqual((st["k"], st["B"]), (1, 800))
        self.assertGreater(si.cp_interval(1, 800, 0.95)[1], 0.005)
        self.assertLess(si.cp_interval(0, 800, 0.95)[1], 0.005)


class Stopping(Base):
    def test_it_prints_only_the_generator_the_number_and_the_step(self):
        (self.d / "design.json").write_text(json.dumps(self.design))
        run = lambda *x: quiet(ss.main, ["--design", str(self.d / "design.json"), "--v", str(self.d / "V.npz"), "--null", "G", "--status-dir", str(self.d / "st"), *x])  # noqa: E731
        rc, text = run()
        self.assertEqual(text, "G: 200 experiments, " + {0: "go on\n", 3: "stopped\n"}[rc])
        self.assertEqual(run("--force-stop", "budget")[0], 3)
        self.assertEqual(json.loads((self.d / "st/G-final.json").read_text())["forced"], "budget")
        for p in (self.d / "G").glob("*.npz"):
            p.unlink()
        (self.d / "st/G-final.json").unlink()
        self.assertEqual(run("--force-stop", "closed"), (3, "G: 0 experiments, stopped\n"))         # closed before its first batch
        self.assertEqual(json.loads((self.d / "st/G-final.json").read_text())["reason"], "closed")
        self.assertEqual(run(), (3, "G: stopped\n"))
        self.assertEqual({p.stat().st_mode & 0o777 for p in (self.d / "st").iterdir()} | {(self.d / "st").stat().st_mode & 0o777}, {0o600, 0o700})
        self.assertEqual([p.name for p in (self.d / "st").iterdir() if p.name.startswith(".")], [])
        (self.d / "st").chmod(0o755)
        self.assertRaisesRegex(SystemExit, "open to others", run)
        (self.d / "st").chmod(0o700)
        (self.d / "design.json").write_text(json.dumps(self.design | {"looks": [200, 201]}))
        self.assertRaisesRegex(SystemExit, "differs from the declaration", run)

    def test_a_number_that_is_not_finite_in_a_batch_or_elsewhere(self):
        """Only one in the batch itself gives exit code 4 and the line that rounds139.py waits for."""
        self.assertEqual(rounds139.REFUSES, (4, ss.NOT_FINITE))
        (self.d / "design.json").write_text(json.dumps(self.design))
        args = ["--design", str(self.d / "design.json"), "--v", str(self.d / "V.npz"), "--null", "G", "--status-dir", str(self.d / "st"), "--force-stop", "closed"]
        good = (self.d / "G/t_s3005.npz").read_bytes()
        self.product("G", 3005, self.x0 * 1e200)                                  # every number in the file is finite, T_total isn't
        err = io.StringIO()
        with np.errstate(all="ignore"), contextlib.redirect_stderr(err):
            rc, text = quiet(ss.main, args)
        self.assertEqual((rc, text, list((self.d / "st").iterdir())), (4, "", []))
        with mock.patch.object(rounds139.subprocess, "run", return_value=mock.Mock(returncode=rc, stdout=text, stderr=err.getvalue())):
            self.assertRaises(rounds139.Refused, rounds139.seqstop, mock.Mock(c={"design": "", "v": ""}, status=self.d), "G")
        (self.d / "G/t_s3005.npz").write_bytes(good)
        for name in ("data", "j1"):
            p = self.d / f"o/{name}.npz"
            body, x = p.read_bytes(), np.load(p)["xsec_flat"]
            np.savez(p, xsec_flat=x * 1e200)
            self.pin_inputs()
            (self.d / "design.json").write_text(json.dumps(self.design))
            with self.subTest(name), np.errstate(all="ignore"), self.assertRaises(si.NotFinite) as e:
                quiet(ss.main, args)
            self.assertIs(type(e.exception), si.NotFinite)
            p.write_bytes(body)
        self.pin_inputs()
        (self.d / "design.json").write_text(json.dumps(self.design))
        self.assertEqual(quiet(ss.main, args)[0], 3)

    def test_a_job_that_dies_while_it_writes(self):
        (self.d / "design.json").write_text(json.dumps(self.design))
        with mock.patch.object(ss.os, "replace", side_effect=KeyboardInterrupt), self.assertRaises(KeyboardInterrupt):
            quiet(ss.main, ["--design", str(self.d / "design.json"), "--v", str(self.d / "V.npz"), "--null", "G", "--status-dir", str(self.d / "st"), "--force-stop", "budget"])
        self.assertEqual([p.name for p in (self.d / "st").glob("*.json")], [])


class Old(unittest.TestCase):
    def test_a_design_of_135_gives_the_old_programs_output(self):
        """Control 4. The old program comes from git; both run on the same made-up files with the old versions and factor 2."""
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        d = Path(td.name)
        (d / "old").mkdir()
        for f in ("s5p_joint", "s5p_inference", "s5p_stage1_inspect"):
            r = subprocess.run(["git", "-C", str(REPO), "show", f"{OLD}:nd-unfolding/{f}.py"], capture_output=True)
            if r.returncode:
                self.skipTest("the old commit is not in this clone")
            (d / "old" / f"{f}.py").write_bytes(r.stdout)
        r = np.random.default_rng(2)
        x0 = r.uniform(0.5, 1.5, N) * 1e-39
        cells = json.loads((REPO / "docs/orchestration/state/s5c/contract.json").read_text())["measurement"]["partition_J"]["supported_cells"]
        V, _, _ = sj.j_matrix({}, cells)
        f0 = V @ x0
        for g, base, n in (("v", 100, 40), ("A", 1000, 60), ("G", 3000, 60), ("P", 5000, 30)):
            (d / g).mkdir()
            for i in range(n):
                np.savez(d / g / f"t_s{base + i}.npz", xsec_flat=x0 * (1 + 0.2 * r.normal(size=N)) * (1.1 if g == "P" else 1),
                         meta=json.dumps({"pseudo_seed": base + i, "nuisance_draw": {"lateral_z": {"B": r.normal()}, "normalization_z": r.normal()}}))
        for name, x in (("b0", 0.998), ("b1", 1.002), ("data", 1.01 + 0.2 * r.normal(size=N)), *((f"j{i}", 1 + 1e-3 * r.normal(size=N)) for i in range(3))):
            np.savez(d / f"{name}.npz", xsec_flat=x0 * x)
        np.savez(d / "pred.npz", xsec_flat=x0, sumw2_flat=(0.02 * x0) ** 2)
        np.savez(d / "D.npz", D_J=0.01 * f0, d_pairs=0.01 * f0 * (1 + r.normal(size=(6, len(cells)))))
        np.savez(d / "M.npz", D_J=0.01 * f0 * r.normal(size=len(cells)))
        pin = lambda n: {"path": str(d / n), "sha256": sj.sha256(d / n)}  # noqa: E731
        design = {"stage1": str(REPO / "docs/orchestration/state/s5p/stage1/stage1_inspect.json"), "s5c_contract": str(REPO / "docs/orchestration/state/s5c/contract.json"), "alpha_family": 0.05,
                  "lateral_endpoints": {"B": [str(d / "b0.npz"), str(d / "b1.npz")]}, "data_jitters": [str(d / f"j{i}.npz") for i in range(3)], "data_central": str(d / "data.npz"),
                  "v_ensemble_glob": str(d / "v/*.npz"), "v_ensemble_n": 40, "shift_coefficients": [0.0, 0.5, 1.0],
                  "process_shift": {g: pin("D.npz") | {"mode": "bias_aligned_upper"} for g in "AG"},
                  "m1_shift": {"A": {"none": "-"}, "G": pin("M.npz") | {"kappa": 2, "kappa_robust": 3}},
                  "nulls": {g: {"prediction": str(d / "pred.npz"), "calibration_glob": str(d / g / "*.npz"), "calibration_n": 60, "surrogate_seed0": s,
                                "domain": "pz_lt_6" if g == "G" else None} for g, s in (("A", 10), ("G", 20))},
                  "power": {"P": {"glob": str(d / "P/*.npz"), "surrogate_seed0": 30, "n": 30, "null": "A"}}}
        got, zero = {}, {}
        for where in (d / "old", ND):
            (d / "design.json").write_text(json.dumps(design))
            for cmd in (["build-v", "--out", f"{where.name}V.npz"], ["evaluate", "--v", f"{where.name}V.npz", "--out", f"{where.name}.json"]):
                p = subprocess.run([sys.executable, "-B", str(where / "s5p_joint.py"), *cmd, "--design", "design.json"], cwd=d, capture_output=True, text=True)
                self.assertEqual(p.returncode, 0, p.stderr)
            res = json.loads((d / f"{where.name}.json").read_text())
            res.pop("v_sha256")                                      # the archive's date; the matrices are compared below
            got[where.name] = res
            (d / "design.json").write_text(json.dumps(design | {"shift_coefficients": [-0.0, 0.5, 1.0]}))      # the old program treats this name otherwise
            p = subprocess.run([sys.executable, "-B", str(where / "s5p_joint.py"), "evaluate", "--v", f"{where.name}V.npz", "--out", f"{where.name}-zero.json", "--design", "design.json"],
                               cwd=d, capture_output=True, text=True)
            self.assertEqual(p.returncode, 0, p.stderr)
            zero[where.name] = json.loads((d / f"{where.name}-zero.json").read_text())
            zero[where.name].pop("v_sha256")
        self.assertEqual(got["old"], got[ND.name])
        self.assertEqual(zero["old"], zero[ND.name])
        self.assertIn("implied_size_of_unshifted_test", zero["old"]["tests"]["G"]["variants"]["-0.0"])
        self.assertEqual(set(got[ND.name]["tests"]["G"]["variants"]), {"0.0", "0.5", "1.0", "m1+2", "m1-2"})
        np.testing.assert_array_equal(np.load(d / "oldV.npz")["V"], np.load(d / f"{ND.name}V.npz")["V"])


if __name__ == "__main__":
    unittest.main()
