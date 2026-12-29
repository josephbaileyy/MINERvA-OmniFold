#!/usr/bin/env python3
"""Tests of diff205.py on made-up numbers: every term by hand, every limit of the rule from both sides, all outcomes, and files that must be refused.
    python3 -B test_diff205.py"""
import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")                              # many threads on a busy machine make these small matrices very slow
import numpy as np  # noqa: E402
from scipy import stats  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
import diff205 as d  # noqa: E402

N, P = 1200, 205
RNG = np.random.default_rng(5)
F = np.exp(RNG.normal(0, .5, P)) * 1e-40
E = np.array([.5, .3, .2])
NAMES = list(d.expected())
CELLS = np.sort(RNG.choice(224, P, replace=False))
BOTH = RNG.standard_normal((N, P))                                      # what the two results' replicas share


def world(who: int, n=N) -> dict:
    """One made-up result: 0 the five-variable one, 1 the muon-only one. Variations share a part; each has a part of its own."""
    shared, own = np.random.default_rng(11), np.random.default_rng(20 + who)
    X = np.array([F * np.exp((.002 if x.startswith("mp1s1_") else .03) * shared.standard_normal() + .001 * own.standard_normal(P)) for x in NAMES])
    if who:
        X[[i for i, x in enumerate(NAMES) if x.startswith("mp1s1_")]] = 1.02 * F          # equal to each other, not to the central value
        X[NAMES.index("ms139_tune_v1")] = F
    T = F * np.array([[1.], [1.01], [.98]])
    out = {"cells": CELLS, "central": F.copy(), "runs": np.array([x + ("_b-_j-" if x.startswith(("lat", "mp1")) else "") for x in NAMES] + ["mp1s1_zero_b-_j-", "mp1s1_xtalk_m1_b-_j-"]),
           "variations": np.concatenate([X, [F * 5, F * 7]]), "replicas": F * np.exp(.01 * BOTH[:n] + .004 * own.standard_normal((n, P))), "seeds": np.array([[b, 100 + b] for b in range(1, n + 1)]),
           "periods": T * np.exp(.01 * own.standard_normal((3, P))), "period_truths": T, "exposure": E, "flux_weights": np.linspace(.5, 1.5, 100), "added_share": np.linspace(0, .01, P),
           "V_without": np.diag((.05 * F) ** 2) + np.outer(.03 * F, .03 * F), "meta": {"result": ("five variables", "muon only")[who], "status": "MADE UP"}}
    out["V_with"] = 1.44 * out["V_without"]
    if who:
        for k in ("V_without", "V_with", "added_share"):
            del out[k]
    return out


A, B = world(0), world(1)


class Case(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.at, self.n = Path(t.name), 0

    def file(self, w: dict, **change) -> Path:
        self.n += 1
        w = {k: v for k, v in {**w, **change}.items() if v is not None}
        with open(self.at / f"{self.n}.npz", "xb") as f:
            np.savez(f, **{**w, "meta": np.array(json.dumps(w["meta"]))})
        return self.at / f"{self.n}.npz"

    def two(self, a=None, b=None):
        return d.load(self.file(A, **(a or {})), "a"), d.load(self.file(B, **(b or {})), "b")

    def command(self, *args) -> tuple:
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = d.main([str(x) for x in args])
        return rc, out.getvalue()

    def stops(self, words, f, *args):
        with self.assertRaises(SystemExit) as e:
            f(*args)
        self.assertRegex(str(e.exception), words)

    def close(self, a, b, rtol=1e-9):
        self.assertLess(np.abs(np.asarray(a) - b).max(), rtol * np.abs(b).max())


def ln(w, name):
    x = w["variations"][NAMES.index(name)]
    return np.append(np.log(x), np.log(x.sum()))


def delta_of(name):
    return ln(A, name) - ln(B, name)


class Terms(Case):
    """V by hand: the logarithm of the ratio for each variation, then version 2's formulas written out."""

    def setUp(self):
        super().setUp()
        self.t = d.terms_of(*self.two())

    def test_the_statistics(self):
        r = np.log(A["replicas"] / B["replicas"])
        r = np.c_[r, np.log(A["replicas"].sum(1) / B["replicas"].sum(1))]
        r = r - r.mean(0)
        self.close(self.t["statistics"], r.T @ r / (N - 1))

    def test_the_flux_with_its_weights(self):
        r, w = np.array([delta_of(f"S1_Flux_{i}") for i in range(100)]), A["flux_weights"]
        m = (w[:, None] * r).sum(0) / w.sum()
        self.close(self.t["flux"], sum(k * np.outer(x - m, x - m) for k, x in zip(w, r)) / w.sum())

    def test_pairs_of_variations(self):
        for term, bands in (("detector weights", [f"S1_{b}" for b in ("GEANT_Neutron", "GEANT_Pion", "GEANT_Proton", "MinosEfficiency")]),
                            ("shifted muon variables", [f"lat_{b}" for b in ("BeamAngleX", "BeamAngleY", "MuonResolution", "Muon_Energy_MINERvA", "Muon_Energy_MINOS")])):
            h = [(delta_of(f"{b}_0") - delta_of(f"{b}_1")) / 2 for b in bands]
            self.close(self.t[term], sum(np.outer(x, x) for x in h))

    def test_the_interaction_model(self):
        bands = {n.rpartition("_")[0] for n in NAMES if n.startswith("S1_")} - {"S1_Flux", "S1_MinosEfficiency"} - {f"S1_GEANT_{x}" for x in ("Neutron", "Pion", "Proton")}
        want = 0
        for b in bands:
            r = np.array([delta_of(f"{b}_{i}") for i in range(3 if b == "S1_2p2h" else 2)])
            want = want + sum(np.outer(x, x) for x in r - r.mean(0)) / len(r)
        self.assertEqual(len(bands), 33)
        self.close(self.t["interaction"], want)

    def test_the_response_comes_from_the_first_result_alone(self):
        h = [(ln(A, f"mp1s1_{s}_p1") - ln(A, f"mp1s1_{s}_m1")) / 2 for s in ("proton", "meson", "em", "other")]
        self.close(self.t["energy response"], sum(np.outer(x, x) for x in h))

    def test_the_starting_shape_is_taken_around_tune_v1(self):
        s = [delta_of(f"ms139_{g}") - delta_of("ms139_tune_v1") for g in ("genie_mec", "nuwro", "gibuu")]
        self.close(self.t["starting shape"], sum(np.outer(x, x) for x in s))

    def test_v_is_their_sum_and_holds_no_period_term(self):
        doc, z = d.prepare(*self.two(), "main", ())
        self.assertEqual(set(self.t), set(d.TERMS))
        self.close(z["V"], sum(self.t.values()))
        r = [np.log((w["periods"] / w["period_truths"])) for w in (A, B)]
        r = np.exp(r[0] - r[1])
        g = r / (E @ r) - 1
        V2 = (E ** 2).sum()
        self.close(z["V_periods"][:-1, :-1], V2 / (1 - V2) * sum(e * np.outer(x, x) for e, x in zip(E, g)))
        tot = [w["periods"].sum(1) / w["period_truths"].sum(1) for w in (A, B)]
        g = (tot[0] / tot[1]) / (E @ (tot[0] / tot[1])) - 1
        self.close(z["V_periods"][-1, -1], V2 / (1 - V2) * (E * g ** 2).sum())
        self.assertAlmostEqual(doc["run_periods"]["expected_if_the_periods_dont_differ"], 2 * V2 / (1 - V2), 12)
        self.assertAlmostEqual(doc["run_periods"]["term_over_statistics_mean_over_bins"], np.mean(np.diag(z["V_periods"])[:-1] / np.diag(self.t["statistics"])[:-1]), 12)

    def test_what_both_share_cancels(self):
        """The common 3% of every variation isn't in V; the first result alone has it."""
        a, b = self.two()
        self.assertLess(np.sqrt(self.t["flux"][-1, -1]), .002)
        self.assertGreater(np.sqrt(d.terms_of(a, None)["flux"][-1, -1]), .02)

    def test_uncertainties(self):
        doc, z = d.prepare(*self.two(), "main", ())
        self.close(z["u"][:-1], np.sqrt(np.diag(A["V_without"])) / F)
        self.close(z["u"][-1], np.sqrt(A["V_without"].sum()) / F.sum())
        self.close(z["u_with"], 1.2 * z["u"])


class Limits(Case):
    V = np.diag(np.r_[np.full(P, .01 ** 2), .002 ** 2])

    def delta(self, total=0., bins=0.):
        return np.r_[np.full(P, .01 * bins), .002 * total]

    def test_the_total(self):
        z = stats.norm.isf(.0125)
        for f, found in ((.999, False), (1.001, True), (-.999, False), (-1.001, True)):
            self.assertIs(d.tests(self.delta(total=f * z), self.V, 2000)["total"]["found"], found)

    def test_the_joint_one(self):
        n = 2000
        T2 = stats.f.isf(.025, P, n - P) * P * (n - 1) / (n - P)
        for f, found in ((.999, False), (1.001, True)):
            t = d.tests(self.delta(bins=f * np.sqrt(T2 / P)), self.V, n)["joint"]
            self.assertIs(t["found"], found)
            self.assertAlmostEqual(t["T2"] / T2, f ** 2, 9)

    def test_correlations_count(self):
        C = np.eye(P) * .5 + .5
        x = np.sin(np.arange(P))
        self.assertAlmostEqual(d.chi2(x, C) / (x @ np.linalg.inv(C) @ x), 1, 9)

    def test_fewer_than_1000_replicas(self):
        self.assertIsNone(d.tests(self.delta(), self.V, 999)["joint"])
        self.assertIsNotNone(d.tests(self.delta(), self.V, 1000)["joint"])

    def test_the_sizes(self):
        u = np.r_[np.full(P, .1), .05]
        s = d.sizes(np.r_[np.full(P, .032), -.016], u)
        self.assertAlmostEqual(s["bins"], .32, 12)
        self.assertAlmostEqual(s["total"], .32, 12)

    def test_small(self):
        t = {"total": {"found": False}, "joint": {"found": False}}
        for size, small in ((.32, True), (.3201, False)):
            self.assertIs(d.outcome(t, {"total": size, "bins": 0})["small"]["total"], small)
            self.assertIs(d.outcome(t, {"total": 0, "bins": size})["small"]["joint"], small)

    def test_the_whole_table_of_outcomes(self):
        s, b = .1, .5
        table = {  # found: total, joint; size: total, bins -> outcome, too weak for
            (0, 0, s, s): (1, []), (0, 0, b, s): (2, []), (0, 0, s, b): (2, []), (0, 0, b, b): (2, []),
            (1, 0, s, s): (3, []), (1, 0, s, b): (3, ["joint"]), (1, 0, b, s): (4, []), (1, 0, b, b): (4, []),
            (0, 1, s, s): (3, []), (0, 1, b, s): (3, ["total"]), (0, 1, s, b): (4, []), (0, 1, b, b): (4, []),
            (1, 1, s, s): (3, []), (1, 1, s, b): (4, []), (1, 1, b, s): (4, []), (1, 1, b, b): (4, [])}
        for (ft, fj, st, sb), want in table.items():
            o = d.outcome({"total": {"found": bool(ft)}, "joint": {"found": bool(fj)}}, {"total": st, "bins": sb})
            self.assertEqual((o["outcome"], o["too_weak_for"]), want, (ft, fj, st, sb))

    def test_without_a_joint_test_the_total_alone_decides(self):
        for found, size, want in ((False, .1, 1), (False, .5, 2), (True, .1, 3), (True, .5, 4)):
            self.assertEqual(d.outcome({"total": {"found": found}, "joint": None}, {"total": size, "bins": 9})["outcome"], want)


class Words(unittest.TestCase):
    def o(self, n, found=(), small=(True, True), weak=()):
        return {"outcome": n, "found": list(found), "small": dict(zip(("total", "joint"), small)), "too_weak_for": list(weak)}

    def say(self, main, interval=(-.1, .1), shape=None, period=None):
        return " | ".join(d.words(main, interval, shape or main, period or main))

    def test_the_interval_belongs_to_outcome_1(self):
        self.assertNotIn("isn't excluded", self.say(self.o(1), (-.32, .32)))
        self.assertIn("isn't excluded", self.say(self.o(1), (-.33, .1)))
        self.assertIn("-0.10 to +0.10", self.say(self.o(1)))
        self.assertNotIn("interval", self.say(self.o(2), (-1, 1)))

    def test_outcomes_3_and_4_name_the_quantity(self):
        self.assertIn("Found in: the total cross section.", self.say(self.o(3, ["total"], (True, False), ["joint"])))
        self.assertIn("For the 205 bins together the test finds nothing, but is too weak", self.say(self.o(3, ["total"], (True, False), ["joint"])))
        self.assertIn("Not small in: the 205 bins together. The note says so", self.say(self.o(4, ["total", "joint"], (True, False))))

    def test_the_starting_shape_sentence(self):
        self.assertIn("They agree only because", self.say(self.o(1), shape=self.o(3, ["joint"])))
        self.assertNotIn("only because", self.say(self.o(1)))
        self.assertIn("In the 205 bins together they agree only because", self.say(self.o(3, ["total"]), shape=self.o(3, ["total", "joint"])))
        self.assertNotIn("only because", self.say(self.o(3, ["total"]), shape=self.o(3, ["total"])))

    def test_the_run_period_sentence_stands_directly_behind_the_outcome(self):
        got = d.words(self.o(4, ["total"], (False, True)), (0, 0), self.o(4, ["total"]), self.o(2))
        self.assertRegex(got[1], "^With the run-period term, which counts part of the statistics twice, the outcome would be 2")
        self.assertNotIn("run-period", self.say(self.o(4, ["total"], (False, True))))


class WholeRun(Case):
    """Both commands, with a planted difference for each outcome."""

    def run_it(self, a=None, b=None, *more):
        fa, fb = self.file(A, **(a or {})), self.file(B, **(b or {}))
        self.n += 1
        prep, out = self.at / f"p{self.n}", self.at / f"r{self.n}"
        rc, said = self.command("prepare", "--first", fa, "--second", fb, "--out", prep, *more)
        self.assertEqual(rc, 0)
        s = d.sha((prep / "prepared.json").read_bytes())
        rc, said2 = self.command("read", "--prepared", prep, "--expect-sha256", s, "--first", fa, "--second", fb, "--out", out)
        self.assertEqual(rc, 0)
        self.said = said + said2
        return json.loads((out / "readout.json").read_text()), (out / "SUMMARY.md").read_text(), (fa, fb, prep, s)

    @staticmethod
    def moved(x):
        """The first result times exp(x), with its uncertainty at the same relative size."""
        g = np.exp(x) * np.ones(P)
        return {"central": F * g, "V_without": A["V_without"] * np.outer(g, g), "V_with": A["V_with"] * np.outer(g, g)}

    def test_no_difference(self):
        r, text, _ = self.run_it()
        self.assertEqual(r["outcome"]["outcome"], 1)
        self.assertIn("Outcome 1", text)
        self.assertEqual(r["total"]["delta_percent"], 0)
        self.assertEqual(r["single_bins_beyond_3.67_sigma"], [])
        self.assertEqual(r["prepared"]["starting_shape_too_small"]["bins"], sum(c % 16 in (12, 13, 14, 15) for c in CELLS))
        lo, hi = r["total"]["interval_95_of_our_uncertainty"]
        self.assertAlmostEqual(-lo / hi, 1, 9)
        self.assertAlmostEqual(hi, r["prepared"]["size_expected_by_chance"]["without"]["total_95"], 9)

    def test_a_small_and_a_large_shift(self):
        """u is about 3% for the total and 5.8% per bin."""
        self.assertEqual(self.run_it(self.moved(.008))[0]["outcome"]["outcome"], 3)
        r, text, _ = self.run_it(self.moved(.05))
        self.assertEqual(r["outcome"]["outcome"], 4)
        self.assertIn("The results disagree", text)
        self.assertAlmostEqual(r["total"]["delta_percent"], 100 * np.expm1(.05), 9)
        for k in ("total", "bins"):                                    # the scale factors make every uncertainty 1.2 times larger here
            self.assertAlmostEqual(r["size"][k] / r["size_with_the_scale_factors"][k], 1.2, 9)

    def test_too_weak(self):
        """A wide starting-shape term: nothing is found, and the size isn't small. Without that term the same difference is found."""
        X = A["variations"].copy()
        X[NAMES.index("ms139_nuwro")] = X[NAMES.index("ms139_tune_v1")] * np.exp(.05)
        r = self.run_it({**self.moved(.03), "variations": X})[0]
        self.assertEqual((r["outcome"]["outcome"], r["without_the_starting_shape"]["outcome"]["outcome"]), (2, 4))
        self.assertIn("only because the choice of starting simulation", " ".join(r["what_we_say"]))

    def test_one_bin(self):
        r, text, _ = self.run_it({"central": F * np.where(np.arange(P) == 7, 1.3, 1)})
        x, = r["single_bins_beyond_3.67_sigma"]
        self.assertEqual((x["bin"], x["starting_shape_too_small"]), (int(CELLS[7]), bool(CELLS[7] % 16 >= 12)))
        self.assertGreater(x["sigma"], 3.67)

    def test_the_run_periods_can_change_the_outcome_and_dont_decide(self):
        T = B["period_truths"]
        r = self.run_it({**self.moved(.008), "periods": T * np.exp(np.array([[.05], [-.05], [0]]))}, {"periods": T})[0]
        self.assertEqual((r["outcome"]["outcome"], r["with_the_run_period_term"]["outcome"]["outcome"]), (3, 1))
        self.assertIn("With the run-period term", r["what_we_say"][1])

    def test_300_replicas(self):
        w = {k: A[k][:300] for k in ("replicas", "seeds")}, {k: B[k][:300] for k in ("replicas", "seeds")}
        r, text, _ = self.run_it(*w)
        self.assertIsNone(r["tests"]["joint"])
        self.assertIn("no joint test", text)

    def test_the_commands_print_no_result(self):
        self.run_it(self.moved(.05))
        self.assertNotRegex(self.said, r"outcome \d|disagree|sigma|p =|%")

    def test_read_refuses_what_wasnt_prepared(self):
        _, _, (fa, fb, prep, s) = self.run_it()
        go = lambda a, b, p, x: self.command("read", "--prepared", p, "--expect-sha256", x, "--first", a, "--second", b, "--out", self.at / "new")  # noqa: E731
        self.stops("isn't the one that was prepared", go, self.file(A, central=F * 1.01), fb, prep, s)
        self.stops("isn't the one that was prepared", go, fa, self.file(B, central=F * 1.01), prep, s)
        self.stops("checksum was given", go, fa, fb, prep, "0" * 64)
        (prep / "V.npz").chmod(0o600)
        with np.load(prep / "V.npz") as z:
            z = {k: z[k] for k in z.files}
        np.savez(prep / "V.npz", **{**z, "V": 2 * z["V"]})
        self.stops("isn't the one that was prepared", go, fa, fb, prep, s)
        self.assertFalse((self.at / "new").exists())
        self.stops("exists", self.command, "prepare", "--first", fa, "--second", fb, "--out", prep)

    def test_prepare_never_compares_the_central_values(self):
        """V and its document are the same for any central value of the second result."""
        p1, p2 = (d.prepare(*self.two(b={"central": F * x}), "main", ()) for x in (1, 1.3))
        for x in p1, p2:
            x[0].pop("second")
        self.assertEqual(*(json.dumps({**x[0], "controls": 0}) for x in (p1, p2)))
        np.testing.assert_array_equal(p1[1]["V"], p2[1]["V"])


class Chance(Case):
    def test_sizes_and_bins_by_chance(self):
        doc, z = d.prepare(*self.two(), "main", ())
        sd, u = np.sqrt(np.diag(z["V"])), z["u"]
        c = doc["size_expected_by_chance"]["without"]
        rms = np.sqrt(np.mean((sd / u)[:-1] ** 2))
        self.assertTrue(.85 * rms < c["bins"] < rms)                    # the mean of a root is a little below the root of the mean
        self.assertAlmostEqual(c["total"], np.sqrt(2 / np.pi) * sd[-1] / u[-1], 12)
        self.assertAlmostEqual(doc["beyond_2_sigma_by_chance"]["mean"] / (P * 2 * stats.norm.sf(2)), 1, 1)
        x = doc["shift_of_the_total_found_in_80_percent"]["of_our_uncertainty"] * u[-1] / sd[-1]
        self.assertAlmostEqual(stats.norm.sf(stats.norm.isf(.0125) - x), .8, 9)
        self.assertEqual(doc["small_can_hardly_be_reached"], [])
        thin = {k: A[k] / 400 for k in ("V_without", "V_with")}
        self.assertEqual(d.prepare(*self.two(thin), "main", ())[0]["small_can_hardly_be_reached"], ["total", "bins"])

    def test_false_alarms(self):
        """3,000 made-up differences drawn from the true V, tested with a V from 1,000 replicas: 2.5% of false alarms in each test."""
        rng, p, n = np.random.default_rng(1), 205, 1000
        found = np.zeros(2)
        for _ in range(30):
            X = rng.standard_normal((n, p))
            C = np.cov(np.c_[X, X.sum(1)], rowvar=False)
            for x in rng.standard_normal((100, p)):
                t = d.tests(np.append(x, x.sum()), C, n)
                found += t["total"]["found"], t["joint"]["found"]
        self.assertTrue((abs(found / 3000 - .025) < .012).all(), found / 3000)


class Refusals(Case):
    def no(self, words, a=None, b=None, use="main", without=()):
        self.stops(words, lambda: d.prepare(*self.two(a, b), use, without))

    def test_files(self):
        x = A["variations"].copy()
        x[3, 3] = 0
        nan = A["replicas"].copy()
        nan[5, 5] = np.nan
        low = A["V_without"] - np.outer(F, F)
        for words, change in (("isn't above zero", {"variations": x}), ("isn't finite", {"replicas": nan}), ("negative eigenvalue", {"V_without": low}), ("missing or unknown", {"exposure": None}),
                              ("missing or unknown", {"V_with": None}), ("missing or unknown", {"more": np.ones(3)}), ("neither REAL", {"meta": {"result": "five variables"}}),
                              ("add up to 1", {"exposure": E * 1.1}), ("shape", {"central": F[:-1]}), ("in their order", {"cells": CELLS[::-1]}), ("isn't version 2's", {"runs": np.append(A["runs"][:-1], "S1_Rvp1pi_0")}),
                              ("is there twice", {"runs": np.append(A["runs"][:-1], A["runs"][0])}), ("isn't above zero", {"central": F * np.where(np.arange(P) == 3, -1, 1)}),
                              ("not finite and symmetric", {"V_without": A["V_without"] + np.triu(A["V_without"], 1)})):
            with self.subTest(words):
                self.stops(words, self.two, change)

    def test_pairs(self):
        s = A["seeds"].copy()
        s[[0, 1]] = s[[1, 0]]
        keep = np.array([not x.startswith("S1_MaRES_1") for x in B["runs"]])
        lacks = {"runs": B["runs"][keep], "variations": B["variations"][keep]}
        self.no("seeds or their order", b={"seeds": s})
        self.no("the second result lacks 1 variations, e.g. S1_MaRES_1", b=lacks)
        self.no("the first result lacks", a=lacks)
        self.no("a replica is there twice", {"seeds": A["seeds"] * 0}, {"seeds": A["seeds"] * 0})
        self.no("different bins", b={"cells": np.arange(P)})
        self.no("shares or the flux weights", b={"exposure": np.array([.3, .5, .2])})
        self.no("shares or the flux weights", b={"flux_weights": np.ones(100)})
        self.no("made-up numbers", b={"meta": {**B["meta"], "status": "REAL"}})
        self.no("lacks its full covariance", a={"V_without": None, "V_with": None})
        self.no("share of events without", a={"added_share": None})
        self.no("make an uncertainty smaller", a={"V_with": .9 * A["V_without"]})

    def test_the_order_of_the_runs_doesnt_matter(self):
        o = np.random.default_rng(3).permutation(len(B["runs"]))
        V = [d.prepare(*self.two(b=c), "main", ())[1]["V"] for c in ({}, {"runs": B["runs"][o], "variations": B["variations"][o]})]
        np.testing.assert_array_equal(*V)

    def test_which_result_is_which(self):
        self.no("not \\('five variables', 'muon only'\\)", {"meta": B["meta"]}, {"meta": A["meta"]})
        self.no("not \\('muon only', 'binned IBU'\\)", use="second")

    def test_the_second_use_may_lack_a_term(self):
        m = {"meta": {"result": "muon only", "status": "MADE UP"}}, {"meta": {"result": "binned IBU", "status": "MADE UP"}}
        self.no("needs every term", without=("energy response",))
        self.no("can't be left out", *m, use="second", without=("starting shape",))
        keep = np.array([not x.startswith("mp1s1_") for x in B["runs"]])
        b = {**m[1], "runs": B["runs"][keep], "variations": B["variations"][keep]}
        self.no("lacks 8 variations", m[0], b, use="second")
        self.no("needs every|lacks its full covariance", {**m[0], "V_without": None, "V_with": None}, b, use="second", without=("energy response",))
        self.assertIsNone(d.prepare(*self.two({**m[0], "added_share": None}, b), "second", ("energy response",))[0]["events_without_a_true_q3_or_W"])
        doc, z = d.prepare(*self.two(m[0], b), "second", ("energy response",))
        self.assertIn("easier to find", doc["left_out"]["energy response"])
        self.assertNotIn("term/energy response", z)

    def test_a_normalization_that_doesnt_cancel(self):
        with mock.patch.object(d, "normalization_cancels", return_value=1e-3):
            self.no("the normalization doesn't cancel")
        self.assertLess(d.normalization_cancels(*self.two()), 1e-12)


if __name__ == "__main__":
    unittest.main()
