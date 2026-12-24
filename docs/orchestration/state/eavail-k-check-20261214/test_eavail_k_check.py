#!/usr/bin/env python3
"""Tests for eavail_k_check.py: planted-k recovery (the S18 self-test), non-circularity, the slope, every exclusion
rule, and the real read path on a ROOT file written in the omnifile's tree layout (uproot)."""
import hashlib
import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import eavail_k_check as K  # noqa: E402

N = 200_000


def synth(k_of_t, n=N, seed=7, res=0.15):
    """Signal-reco rows inside the truth box: t ~ Exp(0.35 GeV); raw r = t / k(t) x (1 + res N(0,1)), so that
    E[r | t] = t / k(t); stored sim_eavail = 1.17 r, as the event loop stores it."""
    g = np.random.default_rng(seed)
    t = g.exponential(0.35, n)
    r = t / k_of_t(t) * (1.0 + res * g.standard_normal(n))
    pz = g.uniform(3.0, 20.0, n)
    pt = g.uniform(0.0, 0.9, n)
    return {"MC": pt, "MC_pz": pz, "MC_eavail": t, "sim_eavail": K.K0 * r, "sim_pass": np.ones(n),
            "w_truth": g.uniform(0.5, 1.5, n), "w_reco": np.ones(n)}


def const(k):
    return lambda t: np.full_like(t, k)


class Planted(unittest.TestCase):
    def test_recovers_planted_k_1p30(self):
        res = K.analyze(synth(const(1.30)), "w_truth")
        self.assertAlmostEqual(res["global"]["k_sum"], 1.30, delta=0.005)
        self.assertAlmostEqual(res["k_sum_over_k0_minus_1"], 1.30 / 1.17 - 1, delta=0.005)

    def test_non_circular_planted_not_stored_factor(self):
        """The stored factor is 1.17 in every case; the recovered k follows the PLANTED k, never 1.17."""
        for k in (0.95, 1.17, 1.30, 1.60):
            with self.subTest(k=k):
                g = K.analyze(synth(const(k)), "w_truth")["global"]
                self.assertAlmostEqual(g["k_sum"], k, delta=0.006 * k)

    def test_true_bin_profiles_flat_for_constant_k(self):
        res = K.analyze(synth(const(1.30)), "w_truth")
        for b in res["true_bins"][:5]:                     # the populated bins below 1.5 GeV
            self.assertAlmostEqual(b["k_sum"], 1.30, delta=0.01, msg=b["bin"])
        s = res["slope_true_bins"]
        self.assertEqual(s["bins_used"], 5)
        self.assertLess(abs(s["per_gev"]), 0.01)

    def test_slope_detects_energy_dependence(self):
        s = K.analyze(synth(lambda t: 1.10 + 0.10 * t), "w_truth")["slope_true_bins"]
        self.assertAlmostEqual(s["per_gev"], 0.10, delta=0.02)
        self.assertAlmostEqual(s["intercept"], 1.10, delta=0.02)

    def test_weights_enter(self):
        a = synth(const(1.0), seed=3)
        half = np.arange(N) % 2 == 0
        a["sim_eavail"][half] = a["sim_eavail"][half] / 2.0            # those rows imply k = 2
        a["w_truth"] = np.where(half, 3.0, 1.0)
        k = K.analyze(a, "w_truth")["global"]["k_sum"]
        # sum(w t) / sum(w r): r halves on the weight-3 rows -> (3+1) / (3/2+1) = 1.6
        self.assertAlmostEqual(k, 1.6, delta=0.01)
        self.assertNotAlmostEqual(K.analyze(a, "w_reco")["global"]["k_sum"], 1.6, delta=0.05)

    def test_wquantile(self):
        self.assertEqual(K.wquantile(np.array([3.0, 1.0, 2.0]), np.array([1.0, 1.0, 1.0]), 0.5), 2.0)
        self.assertEqual(K.wquantile(np.array([1.0, 2.0]), np.array([1.0, 9.0]), 0.5), 2.0)
        self.assertIsNone(K.wquantile(np.array([]), np.array([]), 0.5))


class Exclusions(unittest.TestCase):
    def test_each_rule_counts_and_excluded_rows_never_enter(self):
        a = synth(const(1.30), n=1000, seed=11)
        poison = {  # rule -> how to break rows; every broken row also implies k = 50 if it leaked in
            "sim_pass_false": lambda i: a["sim_pass"].__setitem__(i, 0.0),
            "sim_eavail_sentinel": lambda i: a["sim_eavail"].__setitem__(i, -9999.0),
            "weight_out_of_range": lambda i: a["w_truth"].__setitem__(i, 2e4),
            "outside_truth_box": lambda i: a["MC"].__setitem__(i, 5.0),
            "truth_negative": lambda i: a["MC_eavail"].__setitem__(i, -0.1),
            "raw_not_positive": lambda i: a["sim_eavail"].__setitem__(i, -0.05),
            "non_finite": lambda i: a["MC_pz"].__setitem__(i, np.nan),
        }
        base = K.analyze({k: v.copy() for k, v in a.items()}, "w_truth")["global"]["k_sum"]
        idx = {}
        for j, (rule, brk) in enumerate(poison.items()):
            i = np.arange(10 * j, 10 * j + 10)
            idx[rule] = i
            if rule not in ("sim_eavail_sentinel", "raw_not_positive"):
                a["sim_eavail"][i] = K.K0 * a["MC_eavail"][i] / 50.0
            brk(i)
        theta = np.arange(200, 210)                         # theta_mu >= 20 deg inside the (pT, p||) box
        a["MC"][theta], a["MC_pz"][theta] = 0.9, 1.6
        a["sim_eavail"][theta] = K.K0 * a["MC_eavail"][theta] / 50.0
        res = K.analyze(a, "w_truth")
        for rule in poison:
            with self.subTest(rule=rule):                   # the box and theta share one rule: 10 + 10
                self.assertEqual(res["excluded"][rule], 20 if rule == "outside_truth_box" else 10)
        self.assertEqual(res["rows_used"], 1000 - 80)
        self.assertLess(res["global"]["k_sum"], 2.0)        # no k = 50 row leaked
        self.assertAlmostEqual(res["global"]["k_sum"], base, delta=0.05)

    def test_theta_rule(self):
        a = synth(const(1.30), n=100, seed=5)
        a["MC"][:], a["MC_pz"][:] = 0.9, 1.6                # atan2(0.9, 1.6) = 29 deg
        res = K.analyze(a, "w_truth")
        self.assertEqual(res["excluded"]["outside_truth_box"], 100)
        self.assertEqual(res["rows_used"], 0)
        self.assertIsNone(res["global"]["k_sum"])
        self.assertIsNone(res["k_sum_over_k0_minus_1"])


class RealReadPath(unittest.TestCase):
    """main('run') on a ROOT file in the omnifile's layout: tree mc_signal_reco with the needed branches."""

    def setUp(self):
        import uproot
        self.uproot = uproot
        self.tmp = tempfile.TemporaryDirectory()
        self.d = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, name, a, drop=()):
        p = self.d / name
        with self.uproot.recreate(p) as f:
            f[K.TREE] = {k: (v.astype(np.int32) if k == "sim_pass" else v) for k, v in a.items() if k not in drop}
        return p, hashlib.sha256(p.read_bytes()).hexdigest()

    def run_main(self, *argv):
        err, out = io.StringIO(), io.StringIO()
        with redirect_stderr(err), redirect_stdout(out):
            rc = K.main(["run", *map(str, argv)])
        return rc, out.getvalue() + err.getvalue()

    def test_end_to_end_recovers_planted_k(self):
        p, sha = self.write("omni.root", synth(const(1.30), n=50_000))
        rc, text = self.run_main("--omni", p, "--omni-sha256", sha, "--out", self.d / "out")
        self.assertEqual(rc, 0, text)
        res = json.loads((self.d / "out" / "k-check.json").read_text())
        self.assertEqual(res["schema"], K.SCHEMA)
        self.assertEqual(res["input"]["sha256"], sha)
        self.assertAlmostEqual(res["global"]["k_sum"], 1.30, delta=0.01)
        self.assertEqual(res["other_weight"]["weight"], "w_reco")
        self.assertAlmostEqual(res["other_weight"]["global"]["k_sum"], 1.30, delta=0.01)
        self.assertEqual(oct(os.stat(self.d / "out").st_mode & 0o777), "0o700")

    def test_wrong_sha_refuses_and_writes_nothing(self):
        p, sha = self.write("omni.root", synth(const(1.30), n=1000))
        rc, text = self.run_main("--omni", p, "--omni-sha256", "0" * 64, "--out", self.d / "out")
        self.assertEqual(rc, 3)
        self.assertIn("sha256", text)
        self.assertFalse((self.d / "out").exists())

    def test_missing_branch_refuses(self):
        p, sha = self.write("omni.root", synth(const(1.30), n=1000), drop=("sim_pass",))
        rc, text = self.run_main("--omni", p, "--omni-sha256", sha, "--out", self.d / "out")
        self.assertEqual(rc, 3)
        self.assertIn("lacks ['sim_pass']", text)
        self.assertFalse((self.d / "out").exists())

    def test_existing_out_refuses(self):
        p, sha = self.write("omni.root", synth(const(1.30), n=1000))
        (self.d / "out").mkdir()
        rc, text = self.run_main("--omni", p, "--omni-sha256", sha, "--out", self.d / "out")
        self.assertEqual(rc, 2)
        self.assertEqual(list((self.d / "out").iterdir()), [])


if __name__ == "__main__":
    unittest.main()
