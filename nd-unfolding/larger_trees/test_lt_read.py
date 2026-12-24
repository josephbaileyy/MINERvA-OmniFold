"""Tests of lt_read.py and lt_read_annex.py on made-up numbers and files (no cluster, no real product).

Run: python3 -B nd-unfolding/larger_trees/test_lt_read.py
The files are the made-up dry job's products of test_lt_probe.py, one per kind, whose settings and results are
replaced so that all 50 declared runs exist with results chosen here. Expected values are worked out in this file.
"""
import contextlib
import hashlib
import io
import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path

import numpy as np

import test_lt_probe as TL  # its stand-ins must be on the path first
import lt_probe as L
import lt_read as R
import lt_read_annex as A

DEV = TL.DEV
D = list(DEV.values())
ALL = [*D, "gibuu", "nuwro", "q3", "nominal"]
TRUE = 1.0 + 0.01 * np.arange(16)
START = TRUE / 1.25
SIG = {"C_total": np.full(16, 0.08), "minus_gibuu": np.full(16, 0.16), "minus_nuwro": np.full(16, 0.32)}
CHOICE = {"C1": "c" * 40, "C3P": "d" * 64, "C4": "e" * 64}
GRADE = R.grade


def biases(**change) -> dict:
    """truth -> result -> sixteen biases. Small trees 6% (nominal 0.1%); larger ones 40% lower, or as in ``change``:
    ``dev5``/``dev10`` a gain at all four, ``<truth>_<result>`` an array or number."""
    out = {}
    for t in ALL:
        s = 0.001 if t == "nominal" else 0.06
        out[t] = {"S5": s, "S10": s, "L5": 0.6 * s, "L10": 0.6 * s}
        if t in D:
            out[t]["L5"], out[t]["L10"] = s * (1 - change.get("dev5", 0.4)), s * (1 - change.get("dev10", 0.4))
    for k, x in change.items():
        if k not in ("dev5", "dev10"):
            t, res = k.rsplit("_", 1)
            out[t][res] = x
    return {t: {k: np.broadcast_to(np.asarray(x, float), (16,)) for k, x in v.items()} for t, v in out.items()}


def valued(b: dict) -> dict:
    row = {"gibuu": "minus_gibuu", "nuwro": "minus_nuwro"}
    return {t: R.values(TRUE, START, {k: TRUE + x * START for k, x in v.items()}, SIG[row.get(t, "C_total")]) for t, v in b.items()}


def judged(**change):
    return R.judge(valued(biases(**change)), D)


class Rules(unittest.TestCase):
    """Section 4, each limit on both sides."""

    def test_the_gain(self):
        for gain, ok in ((0.249, False), (0.251, True)):
            r = judged(dev5=gain, dev10=0.0)
            self.assertEqual((r["candidates"]["L5"]["passes"], r["goes_on"]), (ok, "L5" if ok else None))
            self.assertAlmostEqual(r["candidates"]["L5"]["gain"], gain)
            self.assertEqual(R.STOP in r["outcome"], not ok)
            r = judged(dev5=0.0, dev10=gain)
            self.assertEqual(r["goes_on"], "L10" if ok else None)

    def test_the_pooled_bias_is_the_root_mean_square_of_the_four(self):
        # 1, 2, 3 and 4% with small trees, half of the 4% with larger ones: 1 - sqrt((1 + 4 + 9 + 4) / 30)
        ch = {f"{t}_{r}": 0.01 * (i + 1) * (0.5 if i == 3 and r == "L5" else 1) for i, t in enumerate(D) for r in R.RESULTS}
        r = judged(**ch)
        self.assertAlmostEqual(r["candidates"]["L5"]["gain"], 1 - np.sqrt(18 / 30))
        self.assertAlmostEqual(r["candidates"]["L10"]["gain"], 0)
        x = R.extras(valued(biases(**ch)), D)
        self.assertAlmostEqual(x["gain_without"][D[3]]["L5"], 0)
        self.assertAlmostEqual(x["gain_without"][D[0]]["L5"], 1 - np.sqrt(17 / 29))
        self.assertAlmostEqual(x["gain_at_each"][D[3]]["L5"], 0.5)

    def test_signs_count_in_the_rms_only(self):
        sign = np.where(np.arange(16) % 2, 1, -1)
        self.assertAlmostEqual(judged(**{f"{t}_L5": 0.036 * sign for t in D})["candidates"]["L5"]["gain"], 0.4)

    def test_the_rms_may_grow_by_half_a_point(self):
        for t in ("gibuu", "nuwro", "q3", D[1]):
            for rise, ok in ((0.0049, True), (0.0051, False)):
                r = judged(**{f"{t}_L5": 0.06 + rise, "dev5": 0.4, "dev10": 0.0, **({f"{x}_L5": 0.01 for x in D if x != t} if t in D else {})})
                self.assertIs(r["candidates"]["L5"]["passes"], ok, (t, rise))
                self.assertEqual(len(r["candidates"]["L5"]["harm"]), int(not ok))
                self.assertNotIn(R.STOP, r["outcome"])

    def test_the_starting_simulation(self):
        for rms, ok in ((0.0049, True), (0.0051, False)):
            r = judged(nominal_L5=rms, dev10=0.0)["candidates"]["L5"]
            self.assertIs(r["passes"], ok)
            self.assertEqual(r["harm"], [] if ok else ["the rms bias at the starting simulation is above 0.5%"])

    def test_a_planted_rise_in_one_cell(self):
        # z = |b| / 1.25 / sigma: a rise of 0.31 in z needs a rise of 0.31 * 1.25 * sigma in |b|
        for t, sigma in (("gibuu", 0.16), ("nuwro", 0.32), ("q3", 0.08), (D[2], 0.08)):
            for rise, ok in ((0.29, True), (0.31, False)):
                for cell in (0, 15):
                    b = np.full(16, 0.03)
                    b[cell] = -(0.06 + rise * 1.25 * sigma)
                    r = judged(**{f"{t}_L5": b, "dev10": 0.0})["candidates"]["L5"]
                    self.assertAlmostEqual(r["largest_z_rise"][t], rise)
                    self.assertEqual(r["harm"], [] if ok else [f"{t}: bias over uncertainty rises by more than 0.3 in a cell"])

    def test_two_passes(self):
        for five, ten, pick in ((0.30, 0.34, "L5"), (0.30, 0.36, "L10"), (0.36, 0.30, "L5"), (0.34, 0.30, "L5")):
            self.assertEqual(judged(dev5=five, dev10=ten)["goes_on"], pick)

    def test_a_better_candidate_with_harm_does_not_go_on(self):
        r = judged(dev5=0.30, dev10=0.60, gibuu_L10=0.07)
        self.assertEqual(r["goes_on"], "L5")
        r = judged(dev5=0.30, dev10=0.60, gibuu_L10=0.07, gibuu_L5=0.07)
        self.assertEqual(r["goes_on"], None)
        self.assertNotIn(R.STOP, r["outcome"])
        self.assertIn("did harm", r["outcome"])

    def test_the_fixed_sentences(self):
        self.assertEqual(R.STOP, "On four new shape changes, larger trees did not lower the bias by the 25% we asked for.")
        decl = Path.home() / "director-tools/hub/bias-plan-20261222/DECLARATION-step1.md"
        if decl.exists() and hashlib.sha256(decl.read_bytes()).hexdigest() == L.DECLARATION_SHA256:
            self.assertIn(R.STOP, decl.read_text())

    def test_values_refuse_an_empty_cell(self):
        for a, b in ((np.r_[0, TRUE[1:]], START), (TRUE, np.r_[START[1:], 0])):
            with self.assertRaises(R.Refused):
                R.values(a, b, {"S5": TRUE}, SIG["C_total"])
        with self.assertRaises(R.Refused):
            R.values(TRUE, START, {"S5": np.r_[np.nan, TRUE[1:]]}, SIG["C_total"])

    def test_spreads(self):
        rows = {i: {"rms": {k: x * (0.5 if k[0] == "L" else 1) for k in R.RESULTS}, "z": {k: np.full(16, 10 * x) for k in R.RESULTS}}
                for i, x in enumerate((0.01, 0.03))}
        s = R.spreads(rows)
        np.testing.assert_allclose(s["rms_mean_sd"]["S5"], [0.02, np.sqrt(2) * 0.01])
        np.testing.assert_allclose(s["gain_mean_sd"]["L5"], [0.5, 0], atol=1e-12)
        self.assertAlmostEqual(s["largest_cell_sd_of_z"]["S5"], np.sqrt(2) * 0.1)

    def test_the_tilts_rule(self):
        self.assertTrue(R.tilt_rule(0.024, 0.024 * 0.751)["route_c_dies"])
        self.assertFalse(R.tilt_rule(0.024, 0.024 * 0.749)["route_c_dies"])

    def test_the_uncertainty_file(self):
        d = {"cells": R.CELLS, R.SIGMA_KEY: {k: x.tolist() for k, x in SIG.items()}}
        np.testing.assert_array_equal(R.sigma_rows(d)["minus_nuwro"], SIG["minus_nuwro"])
        with self.assertRaises(R.Refused):
            R.sigma_rows({**d, "cells": R.CELLS[::-1]})
        with self.assertRaises(R.Refused):
            R.sigma_rows({**d, R.SIGMA_KEY: {**d[R.SIGMA_KEY], "C_total": [0.0] * 16}})
        f = TL.ROOT / "u.json"
        f.write_text(json.dumps(d))
        with self.assertRaisesRegex(R.Refused, "not the pinned one"):
            R.read_uncertainty(f)

    def test_the_annexs_wording(self):
        for a, b, m, want in ((0.7, 0.8, 0.2, "back inside 1%"), (0.9, 0.8, 0.2, "can't tell"), (-1.3, -1.2, 0.2, "still outside"),
                              (1.1, 1.2, 0.2, "can't tell"), (0.1, 0.6, 0.2, "larger trees scatter more than small ones"),
                              (0.0, 0.39, 0.2, "back inside 1%")):
            self.assertEqual(A.word(a, b, m), want)


class Spectra(unittest.TestCase):
    """The hadronic spectra, printed without a rule."""

    def grid(self, had):
        """A fine array, the same in every muon bin, whose sum in each (E_avail, q3, W) bin is ``had``."""
        return (np.broadcast_to(had / (14 * 16), (14, 16, 7, 7, 6)).ravel()) / R.s1.fine_volume()

    def test_project(self):
        had = np.random.default_rng(3).random((7, 7, 6))
        got = R.project(self.grid(had))
        for name, want in (("E_avail", had.sum((1, 2))), ("q3", had.sum((0, 2))), ("W", had.sum((0, 1))),
                           ("E_avail,W", [had[i, :, j].sum() for i in range(7) for j in range(6)]),
                           ("E_avail,q3", [had[i, j].sum() for i in range(7) for j in range(7)])):
            np.testing.assert_allclose(got[name], want, rtol=1e-12)
        self.assertGreater(got["E_avail"][1], 0)

    def test_the_file_and_its_bins(self):
        sets = R.read_spectra_sigma()
        self.assertEqual({k: len(v["rel_sigma"]) for k, v in sets.items()}, {"E_avail": 7, "q3": 7, "W": 6, "E_avail,W": 42, "E_avail,q3": 34})
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "x.json"
            f.write_text(R.SPECTRA.read_text() + " ")
            with self.assertRaisesRegex(R.Refused, "not the pinned one"):
                R.read_spectra_sigma(f)

    def test_the_errors(self):
        sets = {"a": {"cells": [0, 1, 3], "rel_sigma": [0.1, 0.1, 0.05], "labels": ["x0", "x1", "x3"], "hatched_cells": [3]},
                "b": {"cells": [0, 1], "rel_sigma": [0.1, 0.1], "labels": ["y0", "y1"], "hatched_cells": []}}
        t = {"a": np.array([1.0, 2, 0, 4]), "b": np.array([1.0, 0])}
        r = R.spectra_errors(sets, [({"a": np.array([1.15, 2, 0, 3.0]), "b": t["b"]}, t)])
        a = r["a"]["all_bins"]["by_truth"]
        np.testing.assert_allclose(a["error"], [0.15, 0, -0.25])
        self.assertEqual((a["bins"], a["largest_bin"], a["beyond_1"], a["beyond_2"]), (3, "x3", 2, 1))
        self.assertAlmostEqual(a["largest_in_sigma"], 5)
        self.assertAlmostEqual(a["rms"], ((0.15**2 + 0.25**2) / 3) ** 0.5)
        few = r["a"]["without_bins_of_few_events"]["by_truth"]
        self.assertEqual((few["bins"], few["largest_bin"], few["beyond_1"], few["beyond_2"]), (2, "x0", 1, 0))
        np.testing.assert_allclose(r["a"]["all_bins"]["by_unfolded"]["error"], [1 - 1 / 1.15, 0, 1 - 4 / 3])
        self.assertNotIn("not_positive", r["a"])
        no = "a bin is not positive: no numbers"
        self.assertEqual(r["b"], {"not_positive": [{"bin": "y1", "few_events": False}], "all_bins": no})
        for bad, few_too in ((3, True), (0, False)):  # only a thinly filled bin leaves the others their numbers
            for x in (0.0, float("nan")):
                u = np.array([1.1, 2.2, 0, 4.4])
                u[bad] = x
                q = R.spectra_errors(sets, [({"a": u, "b": t["b"]}, t)])["a"]
                self.assertEqual((q["not_positive"], q["all_bins"]), ([{"bin": f"x{bad}", "few_events": few_too}], no))
                if few_too:
                    np.testing.assert_allclose(q["without_bins_of_few_events"]["by_truth"]["error"], [0.1, 0.1])
                else:
                    self.assertEqual(q["without_bins_of_few_events"], no)
        up, down = ({"a": t["a"] * x, "b": t["b"]} for x in (1.2, 0.9))
        np.testing.assert_allclose(R.spectra_errors(sets, [(up, t), (down, t)])["a"]["all_bins"]["by_truth"]["error"], [0.05] * 3)


# ============================================================================================ from files
class Files(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d, cls.out, _ = TL.dry_run()
        cls.L = cls.d.M
        cls.keep = R.L, A.L, R.Refused
        R.L, A.L = cls.L, cls.L  # the made-up deploy's copy
        R.Refused = cls.L.Refused
        cls.des, cls.M16, cls.fm = cls.L.design(), cls.L.T._cell_matrix(), np.asarray(cls.L.T._fine_map())
        cls.at = [int(np.flatnonzero(cls.fm == c)[0]) for c in range(16)]
        cls.first = {}
        for t in L.all_tasks(DEV):
            if t.truth == "gibuu" and t.seed == 991000 and not t.shift:
                cls.first[t.kind] = cls.L.M.load_product(cls.L.product_path(cls.out / "runs", t))
        cls.root = Path(tempfile.mkdtemp(dir=TL.ROOT))
        cls.full = cls.make(cls.root / "full", biases())

    @classmethod
    def tearDownClass(cls):
        R.L, A.L, R.Refused = cls.keep

    @classmethod
    def fine(cls, cells):
        """A fine array whose sixteen cross sections are ``cells``."""
        x = np.zeros(cls.M16.shape[1])
        x[cls.at] = np.asarray(cells) / cls.M16[range(16), cls.at]
        return x

    @classmethod
    def product(cls, t, b, op=0.02, od=None):
        p, meta = cls.first[t.kind]
        p, meta = {k: v.copy() for k, v in p.items()}, json.loads(json.dumps(meta))
        p["xtrue_flat"] = cls.fine(TRUE)
        if t.arm != "B0u":
            p["completeness"] = np.where(p["completeness"] > 0, p["completeness"], 1.0)
            unit = np.zeros(cls.M16.shape[1])
            unit[cls.at] = 1.0
            p["wt_det"], p["wt_miss"] = np.zeros_like(unit), np.zeros_like(unit)
            p["wt_det"][cls.at] = START / cls.L.MA.to_cells(p, unit)
            # three quarters of the true weight detected; in arm OD the missed quarter is 8% too high, or 2% with larger trees
            extra = {"ODS": 1.08, "ODL": 1.02}.get(t.kind, 1.0)
            for k, x in (("wtr_det", 3), ("wtr_miss", 1), ("wtpull_det", 3), ("wtpull_miss", extra)):
                p[k] = np.zeros_like(p[k])
                p[k][..., cls.at] = x
            for i in range(len(p["X16_pull"])):
                p["X16_pull"][i] = cls.L.MA.to_cells(p, p["wtpull_det"][i] + p["wtpull_miss"][i])
                p["miss_share16"][i] = cls.L.MA.to_cells(p, p["wtpull_miss"][i]) / p["X16_pull"][i]
        b = b[t.truth]
        size = "S" if t.trees == "S" else "L"
        if t.arm in ("B0", "B0u"):
            five = cls.fine(TRUE + b[size + "5"] * START)
            if t.arm == "B0":
                p["xs_k5"], p["xs_k10"] = five, cls.fine(TRUE + b[size + "10"] * START)
                p["xsec_flat"] = p["xs_k10"]
            else:
                p["xsec_flat"] = five
        elif t.arm == "OP":
            p["xsec_flat"] = cls.fine(TRUE * (1 + op * (0.5 if t.trees == "L" else 1)))
        meta["lt"] = cls.L.block(t, cls.des, meta["lt"]["evidence"], meta["lt"]["input_columns"])
        import s5c_pseudo
        alt = cls.L.alternative(t.truth, cls.des)
        meta.update(pseudo_seed=t.seed, split_key=s5c_pseudo.split_key_for(t.seed),
                    alternative=alt and {**(meta["alternative"] or {}), "sha256": alt["sha256"], "truth": alt["kind"], "amplitude": alt["amp"]})
        return p, meta

    @classmethod
    def make(cls, run, b, lost=(), jobs=L.FIRST, **kw):
        for t in L.all_tasks(DEV, jobs):
            f = cls.L.product_path(run / "runs", t)
            f.parent.mkdir(parents=True, exist_ok=True)
            if t.tid not in lost:
                p, meta = cls.product(t, b, **kw)
                np.savez_compressed(f, **p, meta=json.dumps(meta))
        cls.receipts(run, lost, jobs)
        (run / "manifest.json").write_text(json.dumps(cls.L.manifest()))
        return run

    @classmethod
    def receipts(cls, run, lost=(), jobs=L.FIRST):
        for job in jobs:
            log, tasks = run / f"log-{job}", L.tasks_of(job, DEV)
            log.mkdir(exist_ok=True)
            for x in ("DONE", "FAILED", "SHA256SUMS"):
                (log / x).unlink(missing_ok=True)
            (log / "SHA256SUMS").write_text(cls.L.product_sums(run, job))
            if set(lost) & {t.tid for t in tasks}:
                (log / "FAILED").write_text("x")
            else:
                (log / "DONE").write_text(json.dumps({"job": job, "tasks": len(tasks), "ended": len(tasks), "controls_pass": True,
                                                      "declaration_sha256": L.DECLARATION_SHA256}))

    def copy(self, name, change=None, tid=None, lost=()):
        """The full made-up run with one product changed (and listed again), or with lost ones."""
        run = self.root / name
        shutil.copytree(self.full, run, copy_function=os.link)  # receipts and changed files are new files, never edited
        tasks = {t.tid: t for t in L.all_tasks(DEV)}
        for x in lost:
            self.L.product_path(run / "runs", tasks[x]).unlink()
        if change:
            f = self.L.product_path(run / "runs", tasks[tid])
            p, meta = self.L.M.load_product(f)
            f.unlink()
            change(p)
            np.savez_compressed(f, **p, meta=json.dumps(meta))
        self.receipts(run, lost)
        return run

    @classmethod
    def graded(cls, *_a):
        """The whole run's grade, worked out once."""
        if not hasattr(cls, "_graded"):
            cls._graded = GRADE(cls.full, SIG, CHOICE)
        return cls._graded

    def test_the_whole_grade(self):
        r = self.graded()
        self.assertTrue(r["graded"], r["outcome"])
        self.assertEqual(r["goes_on"], "L5")
        self.assertAlmostEqual(r["candidates"]["L10"]["gain"], 0.4)
        for t in ALL:
            np.testing.assert_allclose(r["values"][t]["bias"]["S5"], 0.001 if t == "nominal" else 0.06, rtol=1e-9)
            self.assertAlmostEqual(r["values"][t]["size"], 0.25)
        for t, s in (("gibuu", 0.16), ("nuwro", 0.32), ("q3", 0.08), (D[0], 0.08)):
            np.testing.assert_allclose(r["values"][t]["z"]["L5"], 0.036 / 1.25 / s, rtol=1e-9)
        for t in (D[0], "gibuu"):
            self.assertEqual(r["splits"][t]["n"], 5)
        self.assertNotIn("rounding", r)
        self.assertEqual(len(r["product_sha256"]), 50)
        self.assertIn("development truths: 1.", r["notes"][0])  # prod_pt_eavail; the other product is held back
        self.assertEqual(r["voids"], {"grade": [], "section 5": [], "annex": []})
        json.dumps(R.plain(r), allow_nan=False)

    def test_a_planted_rise_is_found_from_the_files(self):
        def plant(p):
            c = 7
            p["xs_k5"][self.at[c]] = (TRUE[c] * (1 + 0.06 / 1.25 + 0.31 * 0.32)) / self.M16[c, self.at[c]]
        r = R.grade(self.copy("planted", plant, "lt_B0L_nuwro_s991000"), SIG, CHOICE)
        self.assertEqual(r["candidates"]["L5"]["harm"], ["nuwro: bias over uncertainty rises by more than 0.3 in a cell"])
        self.assertAlmostEqual(r["candidates"]["L5"]["largest_z_rise"]["nuwro"], 0.31)
        self.assertEqual(r["goes_on"], "L10")

    def test_lost_runs(self):
        a, b, o = gone = f"lt_B0L_{D[0]}_s994002", "lt_ODL_q3_s994001", "lt_OPL_q3_s991000"
        run = self.copy("lost1", lost=gone)
        for named in ((), (a,), (*gone, "lt_B0L_nuwro_s991000")):
            with self.assertRaisesRegex(R.Refused, "no product"):
                R.grade(run, SIG, CHOICE, named)
        r = R.grade(run, SIG, CHOICE, gone)
        self.assertTrue(r["graded"])
        self.assertEqual((r["splits"][D[0]]["n"], r["splits"]["gibuu"]["n"], r["lost"]), (4, 5, sorted(gone)))
        s5 = R.section5(run, r)
        self.assertEqual(s5["void"], ["product"])
        self.assertNotIn("remaining_rms", s5)
        x = A.annex(run, r)["readings"]
        self.assertEqual(x["q3"]["reading"], "a run is missing")
        self.assertNotEqual(x["gibuu"]["reading"], "a run is missing")
        j = f"lt_B0S_{D[1]}_s991000"
        r = R.grade(self.copy("lost2", lost=(j,)), SIG, CHOICE, (j,))
        self.assertFalse(r["graded"])
        self.assertIn(j, r["outcome"])
        self.assertNotIn("candidates", r)
        self.assertNotIn("values", r)

    def test_an_unfinished_job_and_changed_files(self):
        run = self.copy("unfinished")
        (run / "log-mainA" / "DONE").unlink()
        with self.assertRaisesRegex(R.Refused, "mainA job has no DONE"):
            R.grade(run, SIG, CHOICE)
        run = self.copy("early")
        (run / "log-mainB").mkdir()
        with self.assertRaisesRegex(R.Refused, "started before the grade"):
            R.grade(run, SIG, CHOICE)
        run = self.copy("readers")
        (run / "manifest.json").unlink()
        (run / "manifest.json").write_text(json.dumps({**self.L.manifest(), "readers": {}}))
        with self.assertRaisesRegex(R.Refused, "not the ones in the manifest"):
            R.grade(run, SIG, CHOICE)
        run = self.copy("changed")
        f = self.L.product_path(run / "runs", L.Task("B0", "L", "nuwro", 991000))
        p, meta = self.L.M.load_product(f)
        f.unlink()
        p["xs_k5"] = p["xs_k5"] * 1.001
        np.savez_compressed(f, **p, meta=json.dumps(meta))
        with self.assertRaisesRegex(R.Refused, "not the one its job listed"):
            R.grade(run, SIG, CHOICE)

    def test_the_rounding_repeats_after_a_pass(self):
        g = json.loads(json.dumps(R.plain(self.graded())))
        run = self.root / "part2"
        shutil.copytree(self.full, run, copy_function=os.link)
        (run / "grade.json").write_text(json.dumps(g))
        sha = hashlib.sha256((run / "grade.json").read_bytes()).hexdigest()
        with self.assertRaisesRegex(R.Refused, "no product"):
            R.rounding(run, g, SIG, sha)
        b = {**biases(), "gibuu": {**biases()["gibuu"], "L5": 0.03}}  # another L5 than the graded one, only in main B
        for t in L.tasks_of("mainB", DEV):
            f = self.L.product_path(run / "runs", t)
            p, meta = self.product(t, b)
            np.savez_compressed(f, **p, meta=json.dumps(meta))
        self.receipts(run, jobs=("mainB",))
        r = R.rounding(run, g, SIG, sha)
        self.assertEqual((r["void"], r["goes_on"], r["grade_sha256"], r["lost"], len(r["product_sha256"])), ([], "L5", sha, [], 82))
        self.assertEqual({t: v["n"] for t, v in r["rounding"].items()}, {D[0]: 8, "gibuu": 8})
        self.assertEqual(r["rounding"]["gibuu"]["labels"], list(range(1, 9)))
        np.testing.assert_allclose(r["rounding"]["gibuu"]["gain"]["L5"], 0.5)  # 0.03 against 0.06, from main B's own runs
        np.testing.assert_allclose(r["rounding"][D[0]]["gain"]["L5"], 0.4)
        json.dumps(R.plain(r), allow_nan=False)
        self.assertEqual(R.section5(run, g)["void"], [])  # the first part still reads the same with main B's files there
        for change, why in (({"goes_on": None}, "no candidate goes on"), ({"product_sha256": {}}, "not the graded ones")):
            with self.assertRaisesRegex(R.Refused, why):
                R.rounding(run, {**g, **change}, SIG, sha)
        with self.assertRaisesRegex(R.Refused, "did not start from the logged grade"):
            R.rounding(run, g, SIG, "0" * 64)
        (run / "log-mainB" / "DONE").unlink()
        with self.assertRaisesRegex(R.Refused, "mainB job has no DONE"):
            R.rounding(run, g, SIG, sha)
        x = "lt_B0L_gibuu_s991000_j3"
        self.L.product_path(run / "runs", {t.tid: t for t in L.tasks_of("mainB", DEV)}[x]).unlink()
        self.receipts(run, (x,), ("mainB",))
        with self.assertRaisesRegex(R.Refused, "no product"):
            R.rounding(run, g, SIG, sha)
        r = R.rounding(run, g, SIG, sha, (x,))
        self.assertEqual((r["void"], r["lost"], r["rounding"]["gibuu"]["n"], r["rounding"][D[0]]["n"]), ([], [x], 7, 8))
        y = self.L.product_path(run / "runs", {t.tid: t for t in L.tasks_of("mainB", DEV)}["lt_B0S_gibuu_s991000_j1"])
        p, meta = self.L.M.load_product(y)
        y.unlink()
        p["xtrue_flat"] = p["xtrue_flat"] * 1.001
        np.savez_compressed(y, **p, meta=json.dumps(meta))
        self.receipts(run, (x,), ("mainB",))
        r = R.rounding(run, g, SIG, sha, (x,))
        self.assertEqual(r["void"], ["truth"])
        c = self.L.controls(run, L.JOBS)["controls"]["truth"]
        self.assertEqual((c["voids"], c["failed"]), (["main B"], ["lt_B0S_gibuu_s991000_j1"]))  # the grade is not void
        self.assertNotIn("rounding", r)

    def test_main_b_starts_only_after_a_pass(self):
        g, run = json.loads(json.dumps(R.plain(self.graded()))), self.root / "start"
        shutil.copytree(self.full, run, copy_function=os.link)

        def refused(why):
            with self.assertRaisesRegex(self.L.Refused, why):
                self.L.check_passed(run, DEV)
        refused("there is no grade.json")
        for change, why in (({"goes_on": None}, "no candidate goes on"), ({"graded": False}, "no candidate goes on"), ({"goes_on": "S10"}, "no candidate goes on"),
                            ({"declaration_sha256": "0" * 64}, "not the grade of these"), ({"schema": "x"}, "not the grade of these"),
                            ({"product_sha256": {**g["product_sha256"], next(iter(g["product_sha256"])): "0" * 64}}, "not the grade of these")):
            (run / "grade.json").write_text(json.dumps({**g, **change}))
            refused(why)
        (run / "grade.json").write_text(json.dumps(g))
        self.assertIsNone(self.L.check_passed(run, DEV))

    def test_a_failed_control_gives_no_grade(self):
        run = self.copy("control", lambda p: p.update(wtr_det=p["wtr_det"] * (1 + 1e-9)), "lt_B0L_nuwro_s991000")
        r = R.grade(run, SIG, CHOICE)
        self.assertEqual((r["graded"], r["goes_on"]), (False, None))
        self.assertNotIn("candidates", r)

    def test_the_spectra_from_the_files(self):
        run = self.root / "spectra"
        shutil.copytree(self.full, run, copy_function=os.link)
        true = np.random.default_rng(5).random(self.M16.shape[1]) + 0.5
        for x, five, ten in (("S", 1.1, 7.0), ("L", 1.04, 0.98)):
            f = self.L.product_path(run / "runs", L.Task("B0", x, "nuwro", 991000))
            p, meta = self.L.M.load_product(f)
            f.unlink()
            p.update(xtrue_flat=true, xs_k5=five * true, xs_k10=ten * true, xsec_flat=ten * true)
            np.savez_compressed(f, **p, meta=json.dumps(meta))
        self.receipts(run)
        graded = {"lost": [], "product_sha256": L.listed(run, DEV)}
        r = R.spectra(run, graded, "g", "s")
        self.assertEqual((r["void"], r["grade_sha256"], r["section5_sha256"]), ([], "g", "s"))
        self.assertEqual(set(r["judged_split"]), set(ALL))
        for name in R.read_spectra_sigma():
            for res, e in (("S5", 0.1), ("L5", 0.04), ("L10", -0.02)):
                got = r["judged_split"]["nuwro"][res][name]["all_bins"]
                np.testing.assert_allclose(got["by_truth"]["error"], e, rtol=1e-9)
                np.testing.assert_allclose(got["by_unfolded"]["error"], 1 - 1 / (1 + e), rtol=1e-9)
        self.assertEqual({t: v["splits"] for t, v in r["mean_of_splits"].items()}, {D[0]: 5, "gibuu": 5})
        self.assertEqual(r["judged_split"]["q3"]["L5"]["E_avail,W"]["all_bins"], "a bin is not positive: no numbers")  # made-up: sixteen fine cells only
        json.dumps(R.plain(r), allow_nan=False)
        with self.assertRaisesRegex(R.Refused, "not the graded ones"):
            R.spectra(run, {**graded, "product_sha256": {}})
        void = R.Products.voided
        R.Products.voided = lambda self, part: ["sums"] if part == "grade" else []
        try:
            r = R.spectra(run, graded)
        finally:
            R.Products.voided = void
        self.assertEqual(r["void"], ["sums"])
        self.assertNotIn("judged_split", r)

    def test_the_commands_in_their_order(self):
        d = self.root / "cmd"
        d.mkdir()
        keep, R.read_uncertainty = R.read_uncertainty, lambda p: SIG
        R.grade = self.graded

        def call(main, *argv):
            with contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(out):
                rc = main([str(x) for x in argv])
            return rc, out.getvalue().splitlines()
        base = ("--run-dir", self.full)
        try:
            g = ("grade", *base, "--uncertainty", "u", "--out", d / "grade.json", "--stability")
            good = [f"{k}={v}" for k, v in CHOICE.items()]
            for bad in ([*good[:2], "C4=later"], [*good[:2], "C4=" + "e" * 39], [good[1], good[0], good[2]], [*good[:2], good[1]]):
                self.assertEqual(call(R.main, *g, *bad)[0], 2)
            rc, said = call(R.main, *g, *good)
            sha = hashlib.sha256((d / "grade.json").read_bytes()).hexdigest()
            self.assertEqual((rc, said), (0, [str(d / "grade.json"), sha, "L5 goes to step 2, under its own declaration."]))
            self.assertEqual(call(R.main, *g, *good)[0], 2)  # one read
            late = ("--grade", d / "grade.json", "--grade-sha256")
            self.assertEqual(call(R.main, "section5", *base, *late, "0" * 64, "--out", d / "s5.json")[0], 2)
            self.assertFalse((d / "s5.json").exists())
            rc, said = call(R.main, "section5", *base, *late, sha, "--out", d / "s5.json")
            self.assertEqual((rc, said[2]), (0, "Route (c) stays."))
            s5 = json.loads((d / "s5.json").read_text())
            self.assertAlmostEqual(s5["remaining_rms"]["q3"]["S"], 0.02)
            self.assertAlmostEqual(s5["lowered_by"], 0.5)
            self.assertEqual(s5["grade_sha256"], sha)
            five = ("--section5", d / "s5.json", "--section5-sha256")
            self.assertEqual(call(R.main, "spectra", *base, *late, sha, *five, "0" * 64, "--out", d / "sp.json")[0], 2)
            self.assertFalse((d / "sp.json").exists())
            five = (*five, hashlib.sha256((d / "s5.json").read_bytes()).hexdigest())
            rc, said = call(R.main, "spectra", *base, *late, sha, *five, "--out", d / "sp.json")
            self.assertEqual((rc, said[2]), (0, "The spectra are written."))
            sp = ("--spectra", d / "sp.json", "--spectra-sha256")
            self.assertEqual(call(lambda a: R.main(a, A._main), *base, *late, sha, *sp, "0" * 64, "--out", d / "annex.json")[0], 2)
            sp = (*sp, hashlib.sha256((d / "sp.json").read_bytes()).hexdigest())
            rc, said = call(lambda a: R.main(a, A._main), *base, *late, sha, *sp, "--out", d / "annex.json")
            self.assertEqual(rc, 0, said)
            x = json.loads((d / "annex.json").read_text())["readings"]
            self.assertEqual(set(x), {"gibuu", "q3", "nuwro"})
            np.testing.assert_allclose([*x["gibuu"]["small"], *x["gibuu"]["large"]], [2, 2, 0.5, 0.5], rtol=1e-9)
            self.assertEqual((x["gibuu"]["cell"], x["gibuu"]["reading"], x["gibuu"]["small_differs_from_before"]), ("R02", "back inside 1%", True))
            ro = ("rounding", *base, *late, sha, "--uncertainty", "u", "--out", d / "ro.json")
            self.assertEqual(call(R.main, *ro)[0], 2)  # main B hasn't run
            self.assertFalse((d / "ro.json").exists())
            keep_r, R.rounding = R.rounding, lambda *a: {"void": [], "got": [a[1]["goes_on"], a[2] is SIG, a[3] == sha, a[4]]}
            try:
                rc, said = call(R.main, *ro)
            finally:
                R.rounding = keep_r
            self.assertEqual((rc, said[2]), (0, "The rounding repeats are written. The grade doesn't change."))
            self.assertEqual(json.loads((d / "ro.json").read_text())["got"], ["L5", True, True, []])
        finally:
            R.read_uncertainty, R.grade = keep, GRADE


if __name__ == "__main__":
    unittest.main(verbosity=1)
