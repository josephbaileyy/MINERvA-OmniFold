#!/usr/bin/env python3
"""Tests of A1's a1_toys.py, part 1: the ledger, the truth dispatch, the toy item, the U·T STOP and C-NODRAW (local,
synthetic; 0 node-h). The module under test is A1_TOYS_PATH (default beside this file), so mutants can run against a
copy.
- The toy item runs on LL5D's own test world (nd-unfolding/tests/test_ll5d_b.World) with its fake_unfold. For a replay
  truth it must equal ll5d_b.run_item's toy product bit for bit, arrays and meta: the local analogue of C-REPLAY.
- The dispatch runs the real bound ratios (fdbias_core.open_bound at HEAD) on a synthetic of_inputs with the real fine
  grid, so the tree must be clean and this file tracked.
Run: python3 -I -B test_a1_toys.py
"""
import importlib.util
import os
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

HERE = Path(__file__).resolve().parent
MOD = Path(os.environ.get("A1_TOYS_PATH", HERE / "a1_toys.py"))
REPO = Path(subprocess.run(["git", "-C", str(HERE), "rev-parse", "--show-toplevel"], capture_output=True, text=True,
                           check=True).stdout.strip())
sys.path.insert(1, str(REPO / "nd-unfolding"))
sys.path.insert(1, str(REPO / "nd-unfolding" / "tests"))
spec = importlib.util.spec_from_file_location("a1_toys_under_test", MOD)
A = importlib.util.module_from_spec(spec)
spec.loader.exec_module(A)

import fd_1b_mc as mc  # noqa: E402
import ll5d  # noqa: E402
import ll5d_b as b  # noqa: E402
from test_ll5d_b import World, fake_unfold, same, G  # noqa: E402

ORDER = ("nominal", "A7_mnvtune", "W2", "A7_genie_mec", "A7_genie_cv", "W1", "W3", "A7_nuwro", "closure_nuwro",
         "stage0c_gibuu", "A7_gibuu")


class Ledger(unittest.TestCase):
    def test_order_is_s2s_listing(self):
        self.assertEqual(A.TRUTHS, ORDER)
        self.assertEqual([A.k_of(t) for t in ORDER], list(range(1, 12)))

    def test_formula(self):
        self.assertEqual(A.seed("nominal", 0, 300), 4_801_000)
        self.assertEqual(A.seed("W1", 7, 300), 4_806_007)
        self.assertEqual(A.seed("A7_gibuu", 999, 1000), 4_811_999)

    def test_bounds(self):
        for t, n in ((300, 300), (-1, 300), (0, 0), (0, 1001), (1.0, 300)):
            with self.assertRaises(A.Refusal, msg=(t, n)):
                A.seed("W1", t, n)
        with self.assertRaises(A.Refusal):
            A.k_of("g18")

    def test_check_passes_at_300_and_1000(self):
        self.assertEqual(A.ledger_check(A.ledger(300))["rows"], 3300)
        self.assertEqual(A.ledger_check(A.ledger(1000))["max"], 4_811_999)

    def test_check_refuses_a_row_off_formula_and_a_duplicate(self):
        rows = A.ledger(3)
        with self.assertRaisesRegex(A.Refusal, "formula"):
            A.ledger_check(rows + [("W1", 6, 0, 4_806_001)])
        with self.assertRaisesRegex(A.Refusal, "used twice"):
            A.ledger_check(rows + [rows[0]])

    def test_check_refuses_another_range_and_extra_seeds(self):
        with mock.patch.object(A, "OTHER_RANGES", A.OTHER_RANGES + (("test", 4_806_001, 4_806_001),)):
            with self.assertRaisesRegex(A.Refusal, "lies in test"):
                A.ledger_check(A.ledger(3))
        with self.assertRaisesRegex(A.Refusal, "occupied"):
            A.ledger_check(A.ledger(3), extra_occupied=[4_808_002])

    def test_other_ranges_are_s9s(self):
        self.assertEqual({n: (lo, hi) for n, lo, hi in A.OTHER_RANGES}["pilot"], (4_812_000, 4_812_099))
        self.assertEqual({n: (lo, hi) for n, lo, hi in A.OTHER_RANGES}["A0-N paired draw"], (4_814_000, 4_814_099))


def synthetic_inputs(rows=40_000):
    import s5p_stage1_inspect as s5p
    rng = np.random.default_rng(1206)
    edges = [np.asarray(s5p.FINE[ax], float) for ax in s5p.AXES]
    gen = np.empty((rows, 5), np.float32)
    for k, e in enumerate(edges):
        gen[:, k] = rng.uniform(e[0], min(e[-1], e[-2] + (e[-2] - e[-3])), rows).astype(np.float32)
    shape = tuple(len(e) - 1 for e in edges)
    return {"MCgen": gen, "MCreco": gen + rng.normal(0, 0.05, gen.shape).astype(np.float32),
            "pass_reco": rng.random(rows) > 0.2, "pass_truth": rng.random(rows) > 0.05,
            "w_truth": rng.uniform(0.5, 1.5, rows).astype(np.float32), "w_reco": rng.uniform(0.5, 1.5, rows).astype(np.float32),
            "edges": edges, "denom_nd": np.full(shape, 7.0), "flux": np.full(shape[0], 1e-8),
            "data_pot": np.float64(1e20), "n_nucleons": np.float64(3e30), "nedges": np.int64(len(edges)),
            "axes": list(s5p.AXES[2:])}


class Dispatch(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.inputs = synthetic_inputs()

    def test_adapter_routes(self):
        self.assertEqual(A.adapters_for("nominal"), ())
        self.assertEqual([m.NAME for m in A.adapters_for("W1")], ["I"])
        self.assertEqual([m.NAME for m in A.adapters_for("A7_gibuu")], ["II"])
        self.assertEqual([m.NAME for m in A.adapters_for("closure_nuwro")], ["III"])

    def test_local_truths_give_a_finite_r(self):
        for t in ("nominal", "W1", "W2", "W3", "stage0c_gibuu", "A7_mnvtune"):
            with A.truth_session(t) as (sess, bound):
                r = A.r_for(sess, t, self.inputs)
            self.assertEqual(r.shape, (self.inputs["MCgen"].shape[0],), t)
            if t == "nominal":
                np.testing.assert_array_equal(r, np.ones_like(r))
            else:
                self.assertFalse(np.allclose(r, 1.0), t)

    def test_a_fine_ratio_is_refused_without_a0n(self):
        for t in A.FINE:
            with self.assertRaisesRegex(A.Refusal, "fine ratio"):
                with A.truth_session(t):
                    pass

    def test_r_for_refuses_a_bad_shape(self):
        class S:
            def truth_weight(self, t, inputs):
                return np.ones(3)
        with self.assertRaisesRegex(A.Refusal, "shape"):
            A.r_for(S(), "W1", self.inputs)


class ToyItem(World):
    def run_a1(self, truth, reading, s, r=None, U=None):
        return A.toy_item(self.ns(), self.world(), truth, reading, s, self.r["g18"] if r is None else r,
                          self.U if U is None else U, fake_unfold)

    def test_replay_equals_ll5d_b_run_item_bitwise(self):
        """The local analogue of C-REPLAY: A1's item at a replay truth is LL5D's product, arrays and meta."""
        for reading in ll5d.READINGS:
            for s in G[:2]:
                arrays, meta = self.run_a1("g18", reading, s)
                ref_a, ref_m = b.run_item(self.ns(truth="g18"), self.world(), "toy", f"{reading}_{s}", fake_unfold)
                same(self, arrays, ref_a, f"arrays {reading} {s}")
                same(self, meta, ref_m, f"meta {reading} {s}")

    def test_seed_blocks(self):
        self.run_a1("W1", "minus2", 4_806_000)
        for truth, s in (("W1", 4_805_999), ("W1", 4_807_000), ("W1", G[0]), ("g18", 4_806_000)):
            with self.assertRaisesRegex(A.Refusal, "seed|declared", msg=(truth, s)):
                self.run_a1(truth, "minus2", s)

    def test_reading_refused(self):
        with self.assertRaisesRegex(A.Refusal, "reading"):
            self.run_a1("W1", "both", 4_806_000)

    def test_paired_band_removal(self):
        """Both readings share the seed's draw; minus2's universes are all's less exactly the two GEANT bands."""
        _, m_all = self.run_a1("W1", "all", 4_806_003)
        _, m_m2 = self.run_a1("W1", "minus2", 4_806_003)
        same(self, m_all["draw"], m_m2["draw"], "draw")
        self.assertEqual(m_m2["universes"], [t for t in m_all["universes"] if t.rpartition("_")[0] not in ll5d.REMOVED])
        self.assertNotEqual(m_m2["universes"], m_all["universes"])

    def test_r_enters_the_truth_only(self):
        r1 = self.r["g18"]
        a1, m1 = self.run_a1("W1", "all", 4_806_004, r=r1)
        a2, m2 = self.run_a1("W1", "all", 4_806_004, r=r1 * 1.1)
        same(self, m1["draw"], m2["draw"], "draw")
        self.assertEqual(m1["universes"], m2["universes"])
        self.assertFalse(np.array_equal(a1["xtrue_flat"], a2["xtrue_flat"]))

    def test_ut_stop(self):
        U = np.array(self.U, float).copy()
        U[3] = -np.abs(U[3])
        with self.assertRaisesRegex(A.Refusal, "STOP U·T <= 0: W1 all seed 4806005, cells \\[3\\]"):
            self.run_a1("W1", "all", 4_806_005, U=U)

    def test_no_draw_check(self):
        res = A.no_draw_check(self.inputs, self.bkg, self.r["g18"], 4_801_000)
        self.assertTrue(res["pass"], res)
        orig = mc.toy_experiment
        with mock.patch.object(mc, "toy_experiment",
                               lambda *a, **k: (orig(*a, **k)[0], np.asarray(orig(*a, **k)[1], float) * (1 + 1e-6))):
            res = A.no_draw_check(self.inputs, self.bkg, self.r["g18"], 4_801_000)
        self.assertFalse(res["pass"], res)
        self.assertGreater(res["bins_out"], 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
