"""Tests of rp_readout.py (docs/orchestration/state/rp-readout-20261128/DECLARATION.md), on synthetic inputs only:
each class boundary, and each control shown to fire on the defect it guards and to stay silent on the good case.

usage: python3 nd-unfolding/tests/test_rp_readout.py
"""
from __future__ import annotations

import copy
import json
import math
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

ND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ND))
import rp_readout as R  # noqa: E402

FIELDS = ("tune_weight", "fold", "fold_w2")


def split(total: int, n: int) -> list[int]:
    """total split into n positive integers (for the README data counts)."""
    base = [total // n] * n
    base[0] += total - sum(base)
    return base


def fixture(seed: int = 1):
    """12 playlists x bands 0-3 x signs -/+ x Data/MC, POT, and score.py-style merged and validation tables."""
    rng = np.random.default_rng(seed)
    pot = {f"{pl}_pot": np.array([rng.uniform(1, 3), rng.uniform(4, 9)]) for pl in R.PLAYLISTS}
    rows = []
    readme = {k: split(int(v), 12) for k, v in R.README_HIGH_DATA.items()}
    for i, pl in enumerate(R.PLAYLISTS):
        for b in range(4):
            for s in ("-", "+", "zero"):
                d = float(readme[(b, s)][i]) if (b, s) in readme else float(rng.integers(50, 500))
                rows.append({"band": str(b), "sign": s, "precision": "good", "origin": "data", "tune_weight": repr(d),
                             "fold": repr(d), "fold_w2": repr(d), "sample": "Data", "playlist": pl})
                for origin in ("nu_mu_CC", "other"):
                    fo = float(rng.uniform(100, 2000))
                    rows.append({"band": str(b), "sign": s, "precision": "good", "origin": origin,
                                 "tune_weight": repr(fo * 0.9), "fold": repr(fo), "fold_w2": repr(fo * 0.2),
                                 "sample": "MC", "playlist": pl})
    return rows, pot


def table(rows, pot, playlists, individual: bool):
    """An independent rebuild of score.py:173-221's 'all' table (band, sign, sample), all signs kept."""
    md = sum(pot[p + "_pot"][0] for p in R.PLAYLISTS) / sum(pot[p + "_pot"][1] for p in R.PLAYLISTS)
    acc = {}
    for r in rows:
        if r["playlist"] not in playlists:
            continue
        s = 1.0 if r["sample"] == "Data" else (pot[r["playlist"] + "_pot"][0] / pot[r["playlist"] + "_pot"][1] if individual else md)
        k = (r["band"], r["sign"], r["sample"])
        a = acc.setdefault(k, dict.fromkeys(FIELDS, 0.0))
        for f in FIELDS:
            a[f] += float(r[f]) * (s * s if f.endswith("w2") else s)
    return [{"band": k[0], "sign": k[1], "sample": k[2], **{f: repr(v[f]) for f in FIELDS}} for k, v in acc.items()]


VALID = ["1B", "1D", "1F", "1L", "1N", "1P"]


class Item2(unittest.TestCase):
    def setUp(self):
        self.rows, self.pot = fixture()
        self.merged = table(self.rows, self.pot, R.PLAYLISTS, False)
        self.valid = table(self.rows, self.pot, VALID, True)

    def run2(self, **kw):
        a = dict(rows=self.rows, pot=self.pot, merged=self.merged, validation=self.valid, validation_pls=VALID)
        a.update(kw)
        return R.item2(a["rows"], a["pot"], a["merged"], a["validation"], a["validation_pls"])

    def test_good_case_and_ratio_by_hand(self):
        out = self.run2()
        self.assertEqual(out["controls_passed"], ["C2-POT", "C2-PL", "C2-MERGED", "C2-INDIV", "C2-README"])
        pls = R.GROUPS["B"]
        D = sum(float(r["tune_weight"]) for r in self.rows if r["playlist"] in pls and r["sample"] == "Data"
                and r["sign"] in "-+" and r["band"] in ("2", "3"))
        P = sum(float(r["fold"]) * self.pot[r["playlist"] + "_pot"][0] / self.pot[r["playlist"] + "_pot"][1] for r in self.rows
                if r["playlist"] in pls and r["sample"] == "MC" and r["sign"] in "-+" and r["band"] in ("2", "3"))
        V = sum(float(r["fold_w2"]) * (self.pot[r["playlist"] + "_pot"][0] / self.pot[r["playlist"] + "_pot"][1]) ** 2 for r in self.rows
                if r["playlist"] in pls and r["sample"] == "MC" and r["sign"] in "-+" and r["band"] in ("2", "3"))
        g = out["groups"]["B"]
        self.assertAlmostEqual(g["R"], D / P, places=12)
        self.assertAlmostEqual(g["sigma"], D / P * math.sqrt(1 / D + V / P**2), places=12)
        self.assertAlmostEqual(g["DR"], g["R"] / out["ALL"]["R"], places=12)

    def test_zero_and_invalid_signs_excluded(self):
        rows = self.rows + [{"band": "2", "sign": "invalid", "precision": "good", "origin": "data",
                             "tune_weight": "1e9", "fold": "1e9", "fold_w2": "1e9", "sample": "Data", "playlist": "1A"}]
        self.assertEqual(self.run2(rows=rows)["groups"]["A"]["R"], self.run2()["groups"]["A"]["R"])

    def test_pot_missing_stops_without_fallback(self):
        pot = dict(self.pot)
        del pot["1M_pot"]
        with self.assertRaisesRegex(R.Stop, "C2-POT: POT NOT COMMITTED: 1M_pot missing"):
            self.run2(pot=pot)

    def test_pot_bad_shape_or_nonpositive_stops(self):
        for bad in (np.array([1.0]), np.array([1.0, 0.0]), np.array([np.nan, 1.0])):
            pot = dict(self.pot)
            pot["1A_pot"] = bad
            with self.assertRaisesRegex(R.Stop, "C2-POT"):
                self.run2(pot=pot)

    def test_playlist_set_checked(self):
        rows = [r for r in self.rows if r["playlist"] != "1O"]
        with self.assertRaisesRegex(R.Stop, "C2-PL"):
            self.run2(rows=rows)

    def test_merged_perturbation_fails(self):
        m = copy.deepcopy(self.merged)
        row = next(r for r in m if r["sample"] == "MC" and r["sign"] == "+")
        row["fold"] = repr(float(row["fold"]) * (1 + 1e-6))
        with self.assertRaisesRegex(R.Stop, "C2-MERGED"):
            self.run2(merged=m)

    def test_merged_w2_must_be_squared(self):
        m = copy.deepcopy(self.merged)
        md = sum(self.pot[p + "_pot"][0] for p in R.PLAYLISTS) / sum(self.pot[p + "_pot"][1] for p in R.PLAYLISTS)
        row = next(r for r in m if r["sample"] == "MC" and r["sign"] == "-")
        row["fold_w2"] = repr(float(row["fold_w2"]) / md)   # linear instead of squared scaling
        with self.assertRaisesRegex(R.Stop, "C2-MERGED"):
            self.run2(merged=m)

    def test_validation_needs_individual_scaling(self):
        with self.assertRaisesRegex(R.Stop, "C2-INDIV"):
            self.run2(validation=table(self.rows, self.pot, VALID, False))

    def test_validation_missing_row_fails(self):
        v = [r for r in self.valid if not (r["band"] == "3" and r["sign"] == "+" and r["sample"] == "MC")]
        with self.assertRaisesRegex(R.Stop, "C2-INDIV"):
            self.run2(validation=v)

    def test_readme_counts_checked(self):
        rows = copy.deepcopy(self.rows)
        r = next(x for x in rows if x["band"] == "3" and x["sign"] == "+" and x["sample"] == "Data")
        r["tune_weight"] = repr(float(r["tune_weight"]) + 1)
        merged = table(rows, self.pot, R.PLAYLISTS, False)
        valid = table(rows, self.pot, VALID, True)
        with self.assertRaisesRegex(R.Stop, "C2-README"):
            self.run2(rows=rows, merged=merged, validation=valid)

    def test_relative_tolerance_is_pure_relative(self):
        # Grok MAJOR: an absolute 1e-7 floor let a 3.5e-9 relative error pass on a small fold_w2
        v = copy.deepcopy(self.valid)
        row = min((r for r in v if r["sign"] in "-+" and r["sample"] == "MC"), key=lambda r: float(r["fold_w2"]))
        row["fold_w2"] = repr(float(row["fold_w2"]) * (1 + 3.5e-9))
        with self.assertRaisesRegex(R.Stop, "C2-INDIV"):
            self.run2(validation=v)
        v = copy.deepcopy(self.valid)
        row = min((r for r in v if r["sign"] in "-+" and r["sample"] == "MC"), key=lambda r: float(r["fold_w2"]))
        row["fold_w2"] = repr(float(row["fold_w2"]) * (1 + 5e-10))
        self.run2(validation=v)

    def test_close_rejects_non_finite_and_needs_exact_zero(self):
        self.assertFalse(R.close(float("nan"), 1.0))
        self.assertFalse(R.close(1.0, float("nan")))
        self.assertFalse(R.close(float("inf"), float("inf")))
        self.assertTrue(R.close(0.0, 0.0))
        self.assertFalse(R.close(1e-12, 0.0))

    def test_non_finite_count_stops(self):
        rows = copy.deepcopy(self.rows)
        next(r for r in rows if r["sample"] == "MC" and r["sign"] == "-")["fold"] = "nan"
        with self.assertRaisesRegex(R.Stop, "C2-PL: non-finite"):
            self.run2(rows=rows)

    def test_pot_checked_before_playlist_table(self):
        pot = dict(self.pot)
        del pot["1O_pot"]
        rows = [r for r in self.rows if r["playlist"] != "1O"]
        with self.assertRaisesRegex(R.Stop, "POT NOT COMMITTED"):
            self.run2(rows=rows, pot=pot)

    def test_all_has_no_class_and_sigma_dr_by_hand(self):
        out = self.run2()
        self.assertNotIn("class", out["ALL"])
        g, a = out["groups"]["C"], out["ALL"]
        self.assertAlmostEqual(g["sigma_DR"], g["DR"] * math.sqrt((g["sigma"] / g["R"]) ** 2 + (a["sigma"] / a["R"]) ** 2),
                               places=12)
        self.assertIn("overstates", out["sigma_DR_note"])

    def test_pairs_by_hand(self):
        out = self.run2()
        for k, v in out["pairs"].items():
            ga, gb = out["groups"][k[0]], out["groups"][k[2]]
            self.assertAlmostEqual(v["z"], (ga["R"] - gb["R"]) / math.sqrt(ga["sigma"] ** 2 + gb["sigma"] ** 2), places=12)

    def test_pair_class_exact_boundary(self):
        self.assertEqual(R.pair_class(15.0, 3.0, 0.0, 4.0), (3.0, "DIFFER"))          # hypot(3, 4) = 5 exactly
        self.assertEqual(R.pair_class(0.0, 3.0, 15.0, 4.0), (-3.0, "DIFFER"))
        self.assertEqual(R.pair_class(14.999, 3.0, 0.0, 4.0)[1], "NOT SEPARATED")

    def test_excess_class_boundaries(self):
        self.assertEqual((1.75 - 1.0) / 0.25, 3.0)                         # exactly representable
        self.assertEqual(R.excess_class(1.75, 0.25), "EXCESS PRESENT")     # z = 3 exactly
        self.assertEqual(R.excess_class(1.7499, 0.25), "NOT RESOLVED")
        self.assertEqual(R.excess_class(0.25, 0.25), "DEFICIT")            # z = -3 exactly
        self.assertEqual(R.excess_class(0.2501, 0.25), "NOT RESOLVED")


def j3(seed: int = 2):
    """Synthetic periods, g, dp and fig records consistent with every C3 control, pooled margins all negative."""
    rng = np.random.default_rng(seed)
    f = list(rng.uniform(1e-40, 5e-39, 16))
    e = {"PA": 0.5, "PB": 0.3, "PC": 0.2}
    gA = rng.normal(0, 0.01, 16)
    gB = rng.normal(0, 0.03, 16)
    gC = -(e["PA"] * gA + e["PB"] * gB) / e["PC"]
    per = {"cells": list(R.CELLS), "constants": {"exposure_share": e}, "g_vs_5A": {"periods": {
        "PA": {"g_5b": list(gA), "g_5b_noise_sigma": [0.003] * 16},
        "PB": {"g_5b": list(gB), "g_5b_noise_sigma": [0.005] * 16},
        "PC": {"g_5b": list(gC), "g_5b_noise_sigma": [0.004] * 16}}}}
    C = np.diag((0.07 * np.asarray(f)) ** 2)
    srep = np.sqrt(np.diag(C)) / np.asarray(f)
    preds, series = [], []
    for k, n in enumerate(("genie_cv", "genie_mec", "nuwro", "mnvtune_v1")):
        gf = -0.15 + 0.02 * k + rng.normal(0, 0.01, 16)
        gf[2], gf[6] = 0.12 + 0.01 * (n == "genie_mec"), 0.15 + 0.02 * (n == "genie_mec")   # MEC cells
        g = list(np.asarray(f) * (1 + gf))
        own = list(np.asarray(g) / np.asarray(f) - 1)
        preds.append({"name": n, "cells": list(R.CELLS), "f": f, "g": g, "g_over_f_minus_1": own,
                      "sigma_total_over_f": list(srep * 1.01)})
        series.append({"name": n, "residual_pct": {c: 100 * v for c, v in zip(R.CELLS, own)}})
    dp = {"cells": [{"cell": c} for c in R.CELLS], "f": f, "matrices": {R.C_REP: C.tolist()},
          "relative_sigma": {R.C_REP: list(srep)}}
    fig = {"series": series, "relative_sigma_reported_pct": {c: 100 * v for c, v in zip(R.CELLS, srep)}}
    return per, {"predictions": preds}, dp, fig


def set_gf(g, fig, dp, name, cell, value):
    """Set prediction name's g/f - 1 in one cell, consistently in g and in the figure."""
    p = next(x for x in g["predictions"] if x["name"] == name)
    i = R.CELLS.index(cell)
    p["g"][i] = dp["f"][i] * (1 + value)
    p["g_over_f_minus_1"][i] = p["g"][i] / dp["f"][i] - 1
    next(s for s in fig["series"] if s["name"] == name)["residual_pct"][cell] = 100 * p["g_over_f_minus_1"][i]


class Items34(unittest.TestCase):
    def setUp(self):
        self.per, self.g, self.dp, self.fig = j3()

    def a(self):
        return R.controls_3(self.per, self.g, self.dp, self.fig)

    def test_good_case(self):
        out = R.item3(self.a())
        self.assertEqual(out["controls_passed"][-1], "C3-POOLED")
        self.assertEqual(set(out["groups"]), {"A", "B", "C"})
        self.assertEqual(R.item4(self.a())["pooled"], {"R02": "HOLDS", "R06": "HOLDS"})

    def test_margin_definition(self):
        a = self.a()
        i = R.CELLS.index("R11")
        gf = self.g["predictions"][1]["g_over_f_minus_1"][i]
        out = R.item3(a)
        self.assertAlmostEqual(out["groups"]["B"]["predictions"]["genie_mec"]["cells"]["R11"]["mu"],
                               gf - self.per["g_vs_5A"]["periods"]["PB"]["g_5b"][i], places=15)

    def test_cell_order_fails(self):
        self.per["cells"] = self.per["cells"][::-1]
        with self.assertRaisesRegex(R.Stop, "C3-CELLS"):
            self.a()

    def test_f_must_be_bitwise(self):
        p = self.g["predictions"][0]
        p["f"] = list(p["f"])
        p["f"][3] *= 1 + 1e-15
        with self.assertRaisesRegex(R.Stop, "C3-F"):
            self.a()

    def test_residual_vs_figure_fails(self):
        self.fig["series"][1]["residual_pct"]["R09"] += 1e-8
        with self.assertRaisesRegex(R.Stop, "C3-RESID"):
            self.a()

    def test_residual_vs_recomputed_fails(self):
        p = self.g["predictions"][0]
        p["g_over_f_minus_1"][5] += 1e-10
        self.fig["series"][0]["residual_pct"]["R05"] += 1e-8
        with self.assertRaisesRegex(R.Stop, "C3-RESID"):
            self.a()

    def test_sigma_vs_figure_fails(self):
        self.fig["relative_sigma_reported_pct"]["R12"] += 1e-5
        with self.assertRaisesRegex(R.Stop, "C3-SIGMA"):
            self.a()

    def test_sum_e_g_fails(self):
        self.per["g_vs_5A"]["periods"]["PC"]["g_5b"][4] += 1e-6
        with self.assertRaisesRegex(R.Stop, "C3-SUM"):
            self.a()

    def test_pooled_positive_stops_items_3_and_4(self):
        # Grok BLOCKER: a failed C3-POOLED must stop item 4 as well as item 3
        set_gf(self.g, self.fig, self.dp, "mnvtune_v1", "R13", 0.001)
        with self.assertRaisesRegex(R.Stop, "C3-POOLED"):
            self.a()
        i3, i4, ok = R.items34(self.per, self.g, self.dp, self.fig)
        self.assertFalse(ok)
        self.assertEqual(set(i3), {"STOP"})
        self.assertEqual(set(i4), {"STOP"})
        self.assertIn("C3-POOLED", i4["STOP"])

    def test_items34_good_case_and_c4_stops_item4_only(self):
        i3, i4, ok = R.items34(self.per, self.g, self.dp, self.fig)
        self.assertTrue(ok)
        self.assertNotIn("STOP", i3)
        self.assertNotIn("STOP", i4)
        set_gf(self.g, self.fig, self.dp, "genie_mec", "R06", 0.10)
        i3, i4, ok = R.items34(self.per, self.g, self.dp, self.fig)
        self.assertFalse(ok)
        self.assertNotIn("STOP", i3)
        self.assertIn("C4-POOLED", i4["STOP"])

    def test_negative_diagonal_stops(self):
        C = np.asarray(self.dp["matrices"][R.C_REP])
        C[9, 9] = -C[9, 9]
        self.dp["matrices"][R.C_REP] = C.tolist()
        with self.assertRaisesRegex(R.Stop, "C3-SIGMA"):
            self.a()

    def test_nan_prediction_stops(self):
        p = self.g["predictions"][2 if self.g["predictions"][2]["name"] == "mnvtune_v1" else 3]
        p["g"][10] = float("nan")
        p["g_over_f_minus_1"][10] = float("nan")
        with self.assertRaisesRegex(R.Stop, "C3-RESID"):
            self.a()

    def test_nan_offset_or_bad_noise_stops(self):
        for key, val in (("g_5b", float("nan")), ("g_5b_noise_sigma", 0.0), ("g_5b_noise_sigma", float("nan"))):
            per = copy.deepcopy(self.per)
            per["g_vs_5A"]["periods"]["PA"][key][12] = val
            with self.assertRaisesRegex(R.Stop, "C3-SUM"):
                R.controls_3(per, self.g, self.dp, self.fig)

    def test_nan_sigma_tot_stops(self):
        self.g["predictions"][0]["sigma_total_over_f"][8] = float("nan")
        with self.assertRaisesRegex(R.Stop, "C3-SIGMA"):
            self.a()

    def test_cell_flags_strict_boundaries(self):
        self.assertEqual(R.cell_flags(0.5, 0.25, 0.6), {"below": False, "within_2s": False, "within_sigma_rep": True})
        self.assertEqual(R.cell_flags(-0.5, 0.25, 0.5), {"below": True, "within_2s": False, "within_sigma_rep": False})
        self.assertEqual(R.cell_flags(0.0, 0.25, 0.5), {"below": False, "within_2s": True, "within_sigma_rep": True})
        self.assertTrue(R.cell_flags(0.4999, 0.25, 0.5)["within_2s"])

    def set_gB(self, cell, value):
        """Set group B's offset in one cell and re-close the sum over groups through C."""
        per = self.per["g_vs_5A"]["periods"]
        per["PB"]["g_5b"][R.CELLS.index(cell)] = value
        e = self.per["constants"]["exposure_share"]
        per["PC"]["g_5b"] = [-(e["PA"] * a + e["PB"] * b) / e["PC"] for a, b in zip(per["PA"]["g_5b"], per["PB"]["g_5b"])]

    def test_zero_margin_is_not_below_and_sentence_fails(self):
        gf = self.g["predictions"][0]["g_over_f_minus_1"][R.CELLS.index("R15")]   # genie_cv
        self.set_gB("R15", gf)
        out = R.item3(self.a())["groups"]["B"]
        c = out["predictions"]["genie_cv"]["cells"]["R15"]
        self.assertEqual(c["mu"], 0.0)
        self.assertFalse(c["below"])
        self.assertEqual(out["predictions"]["genie_cv"]["class"], "NOT ALL BELOW")
        self.assertEqual(out["sentence"], "FAILS")

    def test_sentence_fails_with_note_only_within_sigma_rep(self):
        gf = self.g["predictions"][1]["g_over_f_minus_1"][R.CELLS.index("R11")]   # genie_mec
        self.set_gB("R11", gf - 0.002)
        out = R.item3(self.a())["groups"]["B"]
        self.assertEqual(out["sentence"], "FAILS")
        self.assertIn("R11", out["predictions"]["genie_mec"]["not_below"])
        self.assertEqual(out.get("sentence_note"), "no failing margin exceeds the reported per-cell sigma")
        c = out["predictions"]["genie_mec"]["cells"]["R11"]
        self.assertAlmostEqual(c["mu"], 0.002, places=12)
        self.assertAlmostEqual(c["mu_over_s"], c["mu"] / 0.005, places=9)
        self.assertTrue(c["within_2s"])
        self.assertTrue(c["within_sigma_rep"])

    def test_groups_a_and_c_unchanged_hold(self):
        out = R.item3(self.a())
        for X in "AC":
            if all(p["class"] == "ALL BELOW" for p in out["groups"][X]["predictions"].values()):
                self.assertEqual(out["groups"][X]["sentence"], "HOLDS")

    def test_sentence_fails_without_note_beyond_sigma_rep(self):
        self.set_gB("R10", -0.5)
        out = R.item3(self.a())["groups"]["B"]
        self.assertEqual(out["sentence"], "FAILS")
        self.assertNotIn("sentence_note", out)

    def test_mec_reading_boundaries(self):
        self.assertEqual(R.mec_reading(0.10, 0.12), "HOLDS")
        self.assertEqual(R.mec_reading(0.12, 0.12), "FAILS")     # equal: MEC does not increase the excess
        self.assertEqual(R.mec_reading(-0.05, 0.0), "FAILS")     # zero: not above x_X
        self.assertEqual(R.mec_reading(0.12, 0.10), "FAILS")

    def test_mec_pooled_stops(self):
        set_gf(self.g, self.fig, self.dp, "genie_mec", "R06", 0.10)            # below genie_cv's 0.15
        with self.assertRaisesRegex(R.Stop, "C4-POOLED"):
            R.item4(self.a())

    def test_mec_group_enters_only_through_sign(self):
        a = self.a()
        out = R.item4(a)
        for X in "ABC":
            for c in R.MEC_CELLS:
                w = out["groups"][X][c]
                self.assertAlmostEqual(w["mu_mec"] - w["mu_cv"], out["groups"]["A"][c]["mu_mec"] - out["groups"]["A"][c]["mu_cv"],
                                       places=14)


class Summary(unittest.TestCase):
    def test_summary_prints_stop_only_for_stopped_items(self):
        per, g, dp, fig = j3()
        set_gf(g, fig, dp, "mnvtune_v1", "R13", 0.001)
        i3, i4, _ = R.items34(per, g, dp, fig)
        txt = R.summary({"item2": {"STOP": "C2-POT: POT NOT COMMITTED: x"}, "item3": i3, "item4": i4})
        self.assertEqual(txt.count("STOP:"), 3)
        for word in ("R02 HOLDS", "R02 FAILS", "pooled mu", "pooled: ", "sentence", "ALL BELOW", " R = "):
            self.assertNotIn(word, txt)

    def test_summary_good_path_has_pooled_and_flags(self):
        per, g, dp, fig = j3()
        i3, i4, ok = R.items34(per, g, dp, fig)
        self.assertTrue(ok)
        txt = R.summary({"item2": {"STOP": "x"}, "item3": i3, "item4": i4})
        self.assertIn("pooled mu", txt)
        self.assertIn("sigma_tot", txt)
        self.assertIn("pooled: R02 HOLDS, R06 HOLDS", txt)
        self.assertIn("does not depend on the group", txt)


class Main(unittest.TestCase):
    def test_operand_sha_mismatch_exits_3_and_writes_nothing(self):
        with tempfile.TemporaryDirectory() as d:
            st = Path(d) / "state"
            (st / "x").mkdir(parents=True)
            (st / "x" / "a.csv").write_text("band\n")
            ops = {"counts": ("x/a.csv", "0" * 64)}
            with mock.patch.object(R, "STATE", st), mock.patch.object(R, "OPERANDS", ops):
                rc = R.main(["--out", str(Path(d) / "out")])
            self.assertEqual(rc, 3)
            self.assertFalse((Path(d) / "out").exists())

    def test_operands_are_the_declarations(self):
        decl = (R.RECORD / "DECLARATION.md").read_text()
        for k, (rel, sha) in R.OPERANDS.items():
            self.assertIn(f"`{rel}`", decl, k)
            self.assertIn(sha, decl, k)


if __name__ == "__main__":
    unittest.main(verbosity=1)
