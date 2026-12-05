#!/usr/bin/env python3
"""Tests for eavail139_equiv.py's criteria (E1, E2, E3) on synthetic arrays; the ROOT reader runs only on NERSC."""
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import eavail139_equiv as eq  # noqa: E402


def one_ulp_up(x):
    x = np.asarray(x, np.float32)
    return np.nextafter(x, np.float32(np.inf))


class TestE1(unittest.TestCase):
    def test_identical_passes_with_zero_count(self):
        a = np.linspace(0, 2, 101, dtype=np.float32)
        self.assertEqual(eq.compare_eavail(a, a.copy()), (True, 0, 0.0))

    def test_one_ulp_passes_and_is_counted(self):
        a = np.linspace(0.1, 2, 50, dtype=np.float32); b = a.copy(); b[[3, 7]] = one_ulp_up(a[[3, 7]])
        ok, n, worst = eq.compare_eavail(a, b)
        self.assertTrue(ok); self.assertEqual(n, 2); self.assertLessEqual(worst, 1.0)

    def test_two_ulp_fails(self):
        a = np.linspace(0.1, 2, 50, dtype=np.float32); b = a.copy(); b[5] = one_ulp_up(one_ulp_up(a[5]))
        self.assertFalse(eq.compare_eavail(a, b)[0])

    def test_nan_pairs_are_equal_but_nan_vs_number_fails(self):
        a = np.array([np.nan, 1.0], np.float32)
        self.assertTrue(eq.compare_eavail(a, a.copy())[0])
        self.assertFalse(eq.compare_eavail(a, np.array([0.5, 1.0], np.float32))[0])

    def test_shape_mismatch_refuses(self):
        with self.assertRaises(eq.Refused):
            eq.compare_eavail(np.zeros(3, np.float32), np.zeros(4, np.float32))

    def test_read_p_r1_counterexamples_fail(self):
        """0 vs float32 max (the spacing test overflowed) and 1 vs 1 - 2**-23 (two steps below 1.0) both FAIL"""
        big = np.array([np.finfo(np.float32).max], np.float32)
        self.assertFalse(eq.compare_eavail(np.zeros(1, np.float32), big)[0])
        self.assertFalse(eq.compare_eavail(np.array([1.0], np.float32), np.array([1.0 - 2.0**-23], np.float32))[0])
        self.assertTrue(eq.compare_eavail(np.array([1.0], np.float32), np.array([1.0 - 2.0**-24], np.float32))[0])

    def test_read_p_r2_max_versus_inf_fails(self):
        big = np.array([np.finfo(np.float32).max], np.float32)
        self.assertFalse(eq.compare_eavail(big, np.array([np.inf], np.float32))[0])
        self.assertTrue(eq.compare_eavail(np.array([np.inf], np.float32), np.array([np.inf], np.float32))[0])

    def test_signed_zero_is_one_point(self):
        self.assertEqual(eq.compare_eavail(np.array([0.0], np.float32), np.array([-0.0], np.float32)), (True, 0, 0))


class TestE2(unittest.TestCase):
    def z(self, **kw):
        base = {"MCgen": np.arange(15, dtype=np.float32).reshape(3, 5), "w_truth": np.ones(3), "denom_nd": np.zeros(4),
                "axes": np.array(["eavail", "q3", "W"], dtype=object), "eavail_pion_mass_mev": np.float64(139.57)}
        base.update(kw); return base

    def test_equal_passes_and_ignores_the_eavail_column_and_provenance(self):
        a = self.z(); b = self.z(eavail139_source_sha256=np.array("x"))
        b["MCgen"] = a["MCgen"].copy(); b["MCgen"][:, 2] += 1
        self.assertEqual(eq.compare_others(a, b, 2), (True, []))

    def test_another_column_differing_fails(self):
        a = self.z(); b = self.z(); b["MCgen"] = a["MCgen"].copy(); b["MCgen"][0, 3] += 1
        self.assertEqual(eq.compare_others(a, b, 2), (False, ["MCgen[other columns]"]))

    def test_dtype_change_fails(self):
        a = self.z(); b = self.z(w_truth=np.ones(3, np.float32))
        self.assertFalse(eq.compare_others(a, b, 2)[0])

    def test_key_set_mismatch_refuses(self):
        with self.assertRaises(eq.Refused):
            eq.compare_others(self.z(), self.z(extra=np.zeros(1)), 2)

    def test_a_signed_zero_in_another_column_differs(self):
        """read b3-p-r1: E2 is BYTE equality; value equality let +0.0 -> -0.0 pass"""
        a = self.z(); b = self.z(); b["MCgen"] = a["MCgen"].copy(); b["MCgen"][0, 0] = -0.0
        a["MCgen"] = a["MCgen"].copy(); a["MCgen"][0, 0] = 0.0
        self.assertEqual(eq.compare_others(a, b, 2), (False, ["MCgen[other columns]"]))

    def test_identical_nan_bytes_agree(self):
        a = self.z(); a["w_truth"] = np.array([np.nan, 1.0, 1.0]); b = self.z(w_truth=a["w_truth"].copy())
        self.assertEqual(eq.compare_others(a, b, 2), (True, []))

    def test_read_p_r3_identical_nan_in_another_mcgen_column_agrees(self):
        """the round-1 case itself: a NaN in a non-E_avail MCgen column, bit-identical in both, is equal"""
        a = self.z(); a["MCgen"] = a["MCgen"].copy(); a["MCgen"][1, 4] = np.nan
        b = self.z(MCgen=a["MCgen"].copy())
        self.assertEqual(eq.compare_others(a, b, 2), (True, []))
        c = self.z(MCgen=a["MCgen"].copy()); c["MCgen"][1, 4] = 0.0
        self.assertEqual(eq.compare_others(a, c, 2)[0], False)

    def test_object_versus_unicode_axes_differ(self):
        a = self.z(); b = self.z(axes=np.array(["eavail", "q3", "W"]))
        self.assertFalse(eq.compare_others(a, b, 2)[0])

    def test_missing_mass_key_refuses(self):
        b = self.z(); del b["eavail_pion_mass_mev"]
        with self.assertRaises(eq.Refused):
            eq.compare_others(self.z(), b, 2)


class TestE3(unittest.TestCase):
    edges = np.array([0.0, 0.1, 0.2, 0.4, 0.8, 1.5, 3.0, 100.0])

    def test_no_moves_passes(self):
        e = np.array([0.05, 0.15, 0.5])
        self.assertEqual(eq.bin_moves(e, e.copy(), self.edges), (True, 0, 0))

    def test_a_move_within_one_ulp_of_the_edge_passes(self):
        edge = np.float32(0.4)
        e_p = np.array([np.float64(edge)]); e_d = np.array([np.float64(np.nextafter(edge, np.float32(0)))])
        ok, moved, bad = eq.bin_moves(e_p, e_d, self.edges)
        self.assertEqual((ok, moved, bad), (True, 1, 0))

    def test_a_move_far_from_any_edge_fails(self):
        e_p = np.array([0.30]); e_d = np.array([0.45])            # crosses 0.4 but is far from it
        ok, moved, bad = eq.bin_moves(e_p, e_d, self.edges)
        self.assertEqual((ok, moved, bad), (False, 1, 1))

    def test_a_two_bin_jump_fails(self):
        """both values within one step of the crossed edge, but two bins apart (read b3-p-r2: edges one step apart, so
        only the one-edge rule refuses it; the old fixture also failed the nearness rule)"""
        e = np.float32(0.4)
        e1 = np.nextafter(e, np.float32(2))
        edges = np.array([0.0, float(e), float(e1), 1.5])
        e_d = np.array([float(np.nextafter(e, np.float32(0)))])        # bin 0, one step below 0.4
        e_p = np.array([float(e1)])                                    # bin 2, one step above 0.4
        self.assertTrue(bool((eq.ulp_distance(e_d, float(e)) <= 1).all() and (eq.ulp_distance(e_p, float(e)) <= 1).all()))
        ok, moved, bad = eq.bin_moves(e_p, e_d, edges)
        self.assertEqual((ok, moved, bad), (False, 1, 1))

    def test_a_move_onto_the_edge_from_far_fails(self):
        """read b3-p-r1: 0.01 -> 0.4 with the second value ON the edge is no rounding move"""
        ok, moved, bad = eq.bin_moves(np.array([0.01]), np.array([np.float64(np.float32(0.4))]), self.edges)
        self.assertEqual((ok, moved, bad), (False, 1, 1))

    def _e3(self, other=(), hp=None, stored=None):
        h = np.ones((2, 2), np.float64)
        z = {"denom_nd": h.copy() if stored is None else stored}
        return eq.e3_result((True, 0, 0), h if hp is None else hp, h, z, {"denom_nd": h.copy()}, list(other))

    def test_read_p_r2_e3_clauses(self):
        """each E3 clause alone fails it: a pT move with E_avail unchanged (another coordinate differs), a float32
        stored histogram against a float64 recomputation, and -0.0 against +0.0"""
        self.assertTrue(self._e3()["ok"])
        self.assertFalse(self._e3(other=["pt"])["ok"])
        self.assertFalse(self._e3(stored=np.ones((2, 2), np.float32))["ok"])
        self.assertFalse(self._e3(hp=np.zeros((2, 2)), stored=np.zeros((2, 2), np.int64))["ok"])   # same bytes, dtype
        z = np.ones((2, 2)); z[0, 0] = 0.0
        hp = z.copy(); hp[0, 0] = -0.0
        self.assertFalse(self._e3(hp=hp, stored=z)["ok"])

    def test_read_p_r3_a_pt_move_alone_is_found_by_the_production_comparison(self):
        """read b3-p-r3: through coords_differing (what denominators_both_paths calls), not a hand-made list"""
        base = {"pt": np.array([0.05, 0.2]), "pz": np.array([2.0, 3.0]), "w": np.array([1.0, 1.0]),
                "extras": [np.array([0.3, 0.6]), np.array([0.1, 0.2])]}
        names = ["eavail", "q3"]
        same = {k: (v.copy() if k != "extras" else [x.copy() for x in v]) for k, v in base.items()}
        self.assertEqual(eq.coords_differing(base, same, names, 0), [])
        moved = dict(same, pt=np.array([0.15, 0.2]))                     # pT 0.05 -> 0.15 across 0.1; E_avail equal
        self.assertEqual(eq.coords_differing(base, moved, names, 0), ["pt"])
        q3 = dict(same, extras=[same["extras"][0], np.array([0.1, 0.25])])
        self.assertEqual(eq.coords_differing(base, q3, names, 0), ["q3"])
        ea = dict(same, extras=[np.array([0.3, 0.61]), same["extras"][1]])   # E_avail itself is E3's own business
        self.assertEqual(eq.coords_differing(base, ea, names, 0), [])

    def test_verdict_needs_all_three(self):
        self.assertEqual(eq.verdict((True, 0, 0), (True, []), {"ok": True}), "PASS")
        self.assertEqual(eq.verdict((True, 0, 0), (True, []), {"ok": False}), "FAIL")
        self.assertEqual(eq.verdict((False, 1, 2), (True, []), {"ok": True}), "FAIL")
        self.assertEqual(eq.verdict((True, 0, 0), (False, ["x"]), {"ok": True}), "FAIL")      # E2 counts too


class TestAlign(unittest.TestCase):
    """The director's guards (2026-12-04): by-value mask, zero sentinels in the re-dump, exact count, order kept; a moved
    sentinel and a dropped non-sentinel row must both end in a refusal or an E2 failure."""

    def pair(self, n=8, sent_rows=(2, 5)):
        mc = (np.arange(n * 5, dtype=np.float32).reshape(n, 5) + 1).copy()
        for r in sent_rows:
            mc[r, 2] = -9999
        keep = [i for i in range(n) if i not in sent_rows]
        zp = {k: np.arange(n, dtype=np.float64) for k in eq.ROW_KEYS}; zp["MCgen"] = mc
        zd = {k: np.arange(n, dtype=np.float64)[keep] for k in eq.ROW_KEYS}; zd["MCgen"] = mc[keep]
        return zp, zd

    def full(self, zp, zd, expect=2):
        out, n = eq.align_sentinels(zp, zd, 2, expect=expect)
        ok, differ = eq.compare_others({**out, "eavail_pion_mass_mev": 139.57}, {**zd, "eavail_pion_mass_mev": 139.57}, 2)
        return ok, n

    def test_aligned_pair_passes_in_order(self):
        zp, zd = self.pair()
        self.assertEqual(self.full(zp, zd), (True, 2))

    def test_count_must_be_exact(self):
        zp, zd = self.pair()
        with self.assertRaises(eq.Refused):
            eq.align_sentinels(zp, zd, 2, expect=3)

    def test_a_sentinel_in_the_redump_refuses(self):
        zp, zd = self.pair()
        zd["MCgen"] = zd["MCgen"].copy(); zd["MCgen"][0, 2] = -9999
        with self.assertRaises(eq.Refused):
            eq.align_sentinels(zp, zd, 2, expect=2)

    def test_a_moved_sentinel_row_fails(self):
        zp, zd = self.pair()
        zp["MCgen"] = zp["MCgen"].copy(); zp["MCgen"][5, 2] = zp["MCgen"][6, 2]; zp["MCgen"][6, 2] = -9999
        try:
            ok, _ = self.full(zp, zd)
        except eq.Refused:
            ok = False
        self.assertFalse(ok)

    def test_a_dropped_non_sentinel_row_fails(self):
        zp, zd = self.pair()
        zd = {k: np.delete(np.asarray(v), 0, axis=0) for k, v in zd.items()}     # one more row missing in the re-dump
        zp2 = {k: np.asarray(v) for k, v in zp.items()}
        zp2["MCgen"] = zp2["MCgen"].copy(); zp2["MCgen"][3, 2] = -9999           # and the patch has 3 sentinels
        with self.assertRaises(eq.Refused):
            eq.align_sentinels(zp2, zd, 2, expect=2)                             # count guard
        try:
            ok, _ = self.full(zp2, zd, expect=3)                                 # even with the count matched
        except eq.Refused:
            ok = False
        self.assertFalse(ok)


if __name__ == "__main__":
    unittest.main(verbosity=2)
