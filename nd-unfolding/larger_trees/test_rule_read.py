"""Tests of rule_read.py on made-up numbers. What is expected is worked out here with plain Python sums.

Run: python3 -B nd-unfolding/larger_trees/test_rule_read.py
"""
import contextlib
import io
import json
import math
import os
import re
import statistics
import tempfile
import unittest
from pathlib import Path

import numpy as np

import lt_read as LR
import rule_probe as Q
import rule_read as R

DEV = {"D1": "tilt_W", "D2": "prod_pt_eavail", "D3": "bump_low_q3", "D4": "tilt_eavail"}
SIGMA = {"C_total": np.linspace(0.02, 0.05, 16)}
SPECTRA = LR.read_spectra_sigma()
N = 14 * 16 * 7 * 7 * 6


def by_hand(today, other):
    """s from nested lists, split by split."""
    d = []
    for a, b in zip(today.tolist(), other.tolist()):
        e = [max(0.2, math.sqrt(sum(x * x for t in v for x in t) / sum(len(t) for t in v))) for v in (a, b)]
        d.append(math.log(e[1] / e[0]))
    m = sum(d) / 10
    return math.sqrt(sum((x - m) ** 2 for x in d) / 9)


def made_up(rng, spread=0.02):
    z = {"today": {k: rng.normal(0, 0.8, (10, 4, n)) for k, n in (("A", 16), ("B", 42), ("C", 34))}}
    z["copy"] = {k: v * (1 + rng.normal(0, spread, v.shape)) for k, v in z["today"].items()}
    return z


FEW = np.isin(np.arange(34), (5, 11, 33))


class Rule(unittest.TestCase):
    def setUp(self):
        self.z = made_up(np.random.default_rng(3))

    def test_s(self):
        res = R.judge(self.z, FEW, None)
        for k in "ABC":
            self.assertAlmostEqual(res["s"][k], by_hand(self.z["today"][k], self.z["copy"][k]), places=13)
        self.assertAlmostEqual(res["no_say"]["s_of_C_without_its_bins_of_few_events"],
                               by_hand(self.z["today"]["C"][..., ~FEW], self.z["copy"]["C"][..., ~FEW]), places=13)
        self.assertEqual((res["stopped"], res["all_pass"], res["pass"]), (False, True, dict.fromkeys("ABC", True)))

    def test_the_limit(self):
        self.assertEqual(R.MAX_S, 0.0266)
        self.assertLessEqual(math.exp(1.833 * 0.0266), 1.05)
        for f, ok in ((0.026599, True), (0.026601, False)):  # copy = today times exp(+-x), so that s is exactly f
            sign = np.array([1, -1] * 5) * f * math.sqrt(0.9)
            z = {"today": self.z["today"], "copy": {**self.z["today"], "B": self.z["today"]["B"] * np.exp(sign)[:, None, None]}}
            res = R.judge(z, FEW, None)
            self.assertAlmostEqual(res["s"]["B"], f, places=12)
            self.assertEqual((res["pass"], res["all_pass"]), ({"A": True, "B": ok, "C": True}, ok))

    def test_small_errors_count_as_a_fifth(self):
        t = np.full((10, 4, 16), 0.1)
        o = t * np.linspace(0.5, 1.9, 10)[:, None, None]
        self.assertEqual(R.s_of(t, o), 0.0)
        o[0] = 0.4
        self.assertAlmostEqual(R.s_of(t, o), statistics.stdev([math.log(2)] + [0] * 9))

    def test_a_shift_common_to_all_splits_does_not_count(self):
        t = self.z["today"]["A"]
        self.assertAlmostEqual(R.s_of(t, 1.3 * t), 0.0)

    def test_bins_without_a_value_stop_the_read(self):
        self.z["today"]["C"][2, 1, 5] = self.z["copy"]["C"][2, 1, 5] = self.z["copy"]["B"][0, 0, 0] = np.nan
        res = R.judge(self.z, FEW, None)
        self.assertEqual(res, {"stopped": True, "bins_without_a_value": {"today": {"A": 0, "B": 0, "C": 1}, "copy": {"A": 0, "B": 1, "C": 1}}})
        self.assertEqual(R.line(res), "Stopped: bins without a value. today: A 0, B 0, C 1; copy: A 0, B 1, C 1. "
                                      "A blind reader decides before anything else is read.")

    def test_after_the_decision_the_other_error_is_used(self):
        t, o = self.z["today"], self.z["copy"]
        t["A"][3, 2, 7] = np.nan
        o["B"][4, 0, 9] = np.nan
        t["C"][5, 1, 5] = o["C"][5, 1, 5] = np.nan
        want = {m: {k: v.copy() for k, v in x.items()} for m, x in self.z.items()}
        want["today"]["A"][3, 2, 7] = o["A"][3, 2, 7]
        want["copy"]["B"][4, 0, 9] = t["B"][4, 0, 9]
        want["today"]["C"][5, 1, 5] = want["copy"]["C"][5, 1, 5] = 0.0
        res = R.judge(self.z, FEW, "a" * 64)
        self.assertFalse(res["stopped"])
        for k in "ABC":
            self.assertAlmostEqual(res["s"][k], by_hand(want["today"][k], want["copy"][k]), places=13)
        self.assertEqual(res["bins_without_a_value"], {"today": {"A": 1, "B": 0, "C": 1}, "copy": {"A": 0, "B": 1, "C": 1}})

    def test_the_error_of_a_bin(self):
        z = R.z_values([2.0, 1.0, 0.0, -1.0, np.nan, np.inf], [1.0] * 6, [0.5] * 6)
        self.assertAlmostEqual(z[0], math.log(2) / 0.5)
        self.assertEqual(z[1], 0.0)
        self.assertTrue(np.all(np.isnan(z[2:])))
        for t, s in (([0.0], [1.0]), ([np.nan], [1.0]), ([1.0], [0.0])):
            with self.assertRaisesRegex(R.Refused, "ask the director"):
                R.z_values([1.0], t, s)


class Files(unittest.TestCase):
    """The whole read, from 80 made-up products on the real fine grid."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.run_dir = Path(cls.tmp.name) / "run"
        cls.keep = {k: getattr(Q, k) for k in ("controls", "manifest")}, Q.L.design, LR.read_uncertainty
        Q.controls, Q.manifest = (lambda run: {"pass": cls.good}), (lambda: {"the": "manifest"})
        Q.L.design, LR.read_uncertainty = (lambda: {"dev": DEV}), (lambda path: SIGMA)
        cls.good = True
        rng = np.random.default_rng(8)
        cls.true = {t: rng.uniform(1, 2, N) for t in DEV.values()}
        bias = {t: rng.normal(0, 0.3, N) for t in DEV.values()}
        cls.flat = {}
        for r in Q.all_runs(DEV):
            cls.flat[r.tid] = cls.true[r.truth] * np.exp(bias[r.truth] + rng.normal(0, 0.02, N))
            cls.write(r)
        (cls.run_dir / "log-check").mkdir()
        cls.finish()
        (cls.run_dir / "manifest.json").write_text('{"the": "manifest"}')

    @classmethod
    def tearDownClass(cls):
        (kept, Q.L.design, LR.read_uncertainty) = cls.keep
        Q.controls, Q.manifest = kept["controls"], kept["manifest"]
        cls.tmp.cleanup()

    @classmethod
    def write(cls, r, u=None):
        f = Q.product_path(cls.run_dir / "runs", r)
        f.parent.mkdir(parents=True, exist_ok=True)
        np.savez(f, xsec_flat=cls.flat[r.tid] if u is None else u, xtrue_flat=cls.true[r.truth], meta="{}")

    @classmethod
    def finish(cls):
        log = cls.run_dir / "log-check"
        (log / "SHA256SUMS").write_text(Q.product_sums(cls.run_dir))
        (log / "DONE").write_text(json.dumps({"job": "check", "tasks": 80, "ended": 80, "controls_pass": True}))

    def call(self, *more, name="check.json"):
        out, err = io.StringIO(), io.StringIO()
        argv = ["--run-dir", str(self.run_dir), "--uncertainty", "x", "--out", str(self.run_dir / name), *more]
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            rc = LR.main(argv, run=R._main)
        self.addCleanup(lambda: (self.run_dir / name).unlink(missing_ok=True))
        return rc, out.getvalue(), err.getvalue()

    def by_hand(self):
        """z of the three sets from the fine arrays, with the grid's volumes and the cell matrix used directly."""
        M16 = Q.T._cell_matrix()
        vol = LR.s1.fine_volume()
        z = {m: {k: np.zeros((10, 4, n)) for k, n in (("A", 16), ("B", 42), ("C", 34))} for m in ("today", "copy")}
        for r in Q.all_runs(DEV):
            at = (sorted({x.seed for x in Q.all_runs(DEV)}).index(r.seed), list(DEV.values()).index(r.truth))
            u, t = self.flat[r.tid], self.true[r.truth]
            z[r.method]["A"][at] = np.log((M16 @ u) / (M16 @ t)) / SIGMA["C_total"]
            h = [(x * vol).reshape(14, 16, 7, 7, 6) for x in (u, t)]
            for k, name, axes in (("B", "E_avail,W", (0, 1, 3)), ("C", "E_avail,q3", (0, 1, 4))):
                v = SPECTRA[name]
                a, b = (x.sum(axis=axes).ravel()[v["cells"]] for x in h)
                z[r.method][k][at] = np.log(a / b) / np.array(v["rel_sigma"])
        return z

    def test_the_whole_read(self):
        rc, said, err = self.call()
        self.assertEqual((rc, err), (0, ""))
        res = json.loads((self.run_dir / "check.json").read_text())
        z = self.by_hand()
        for k in "ABC":
            self.assertAlmostEqual(res["s"][k], by_hand(z["today"][k], z["copy"][k]), places=12)
        few = np.isin(SPECTRA["E_avail,q3"]["cells"], SPECTRA["E_avail,q3"]["hatched_cells"])
        self.assertEqual(int(few.sum()), 3)
        self.assertAlmostEqual(res["no_say"]["s_of_C_without_its_bins_of_few_events"], by_hand(z["today"]["C"][..., ~few], z["copy"]["C"][..., ~few]), places=12)
        self.assertEqual(set(res), {"schema", "rule_sha256", "starts_sha256", "decided", "code_sha256", "product_list_sha256",
                                    "bins_without_a_value", "stopped", "s", "limit", "pass", "all_pass", "no_say"})
        self.assertRegex(said.splitlines()[-1], r"^s: A \d\.\d\d% \((pass|fail)\), B .*, C .*\. Limit 2\.66%\. Bins without a value: "
                                                r"today: A 0, B 0, C 0; copy: A 0, B 0, C 0\.$")
        self.assertEqual(self.call()[0], 2)  # one read

    def test_a_negative_result_stops_with_the_counts_only(self):
        r = next(x for x in Q.all_runs(DEV) if x.method == "copy")
        cell = SPECTRA["E_avail,q3"]["cells"][0]
        idx = np.arange(N).reshape(14, 16, 7, 7, 6)
        u = self.flat[r.tid].copy()
        u[idx[:, :, cell // 7, cell % 7, :].ravel()] *= -1
        self.write(r, u)
        self.finish()
        try:
            rc, said, _ = self.call()
            res = json.loads((self.run_dir / "check.json").read_text())
            self.assertEqual(rc, 0)
            self.assertTrue(res["stopped"])
            self.assertEqual((res["bins_without_a_value"]["copy"]["C"], res["bins_without_a_value"]["today"]["C"]), (1, 0))
            self.assertFalse({"s", "pass", "all_pass", "no_say"} & set(res))
            self.assertRegex(said.splitlines()[-1], "^Stopped: ")
            rc, said, _ = self.call("--decided", "b" * 64, name="after.json")
            self.assertEqual((rc, json.loads((self.run_dir / "after.json").read_text())["decided"]), (0, "b" * 64))
            self.assertRegex(said.splitlines()[-1], "^s: ")
        finally:
            self.write(r)
            self.finish()

    def test_one_fine_cell_that_is_not_finite_counts_once(self):
        r = next(x for x in Q.all_runs(DEV) if x.method == "today")
        M16 = Q.T._cell_matrix()
        i = int(np.flatnonzero(M16[5])[0])  # a fine cell of the sixth cell, and of no other
        self.assertEqual(list(np.flatnonzero(M16[:, i])), [5])
        e, q, w = (int(x) for x in np.unravel_index(i, (14, 16, 7, 7, 6))[2:])
        want = {"A": 1, "B": int(e * 6 + w in SPECTRA["E_avail,W"]["cells"]), "C": int(e * 7 + q in SPECTRA["E_avail,q3"]["cells"])}
        for v in (np.nan, np.inf):
            u = self.flat[r.tid].copy()
            u[i] = v
            self.write(r, u)
            self.finish()
            try:
                self.assertEqual(self.call()[0], 0)
                res = json.loads((self.run_dir / "check.json").read_text())
                self.assertEqual(res["bins_without_a_value"], {"today": want, "copy": {"A": 0, "B": 0, "C": 0}})
                (self.run_dir / "check.json").unlink()
            finally:
                self.write(r)
                self.finish()

    def refused(self, why, *more):
        rc, said, err = self.call(*more)
        self.assertEqual((rc, said), (2, ""))
        self.assertIn(why, err)
        self.assertFalse((self.run_dir / "check.json").exists())

    def test_refusals(self):
        self.refused("is the sha256 of the blind reader's decision", "--decided", "yes")
        type(self).good = False
        try:
            self.refused("a control fails")
        finally:
            type(self).good = True
        log = self.run_dir / "log-check"
        for f, new, why in ((log / "DONE", '{"job": "check", "tasks": 80, "ended": 79, "controls_pass": true}', "not a finished job's"),
                            (log / "DONE", '{"job": "check", "tasks": 80, "ended": 80, "controls_pass": false}', "not a finished job's"),
                            (self.run_dir / "manifest.json", '{"the": "other"}', "not the ones in the manifest"),
                            (log / "SHA256SUMS", "\n".join((log / "SHA256SUMS").read_text().splitlines()[1:]), "a control fails"),
                            (log / "SHA256SUMS", re.sub("^[0-9a-f]{64}", "0" * 64, (log / "SHA256SUMS").read_text()), "not the one its job listed")):
            keep = f.read_text()
            f.write_text(new)
            try:
                self.refused(why)
            finally:
                f.write_text(keep)


if __name__ == "__main__":
    unittest.main(verbosity=1)
