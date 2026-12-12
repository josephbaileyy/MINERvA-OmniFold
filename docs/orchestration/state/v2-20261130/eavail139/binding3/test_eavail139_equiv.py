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
    """The director's guards (2026-12-04; the mask revised in P rev 2): by-value mask over every truth coordinate, zero
    sentinels in the re-dump, exact count, exact index digest, order kept; a moved sentinel and a dropped non-sentinel
    row must both end in a refusal or an E2 failure. The sentinels sit in q3 (column 3) and W (column 4), as the cv
    read found them in A1."""

    def pair(self, n=8, sent=((2, 3), (5, 4))):
        mc = (np.arange(n * 5, dtype=np.float32).reshape(n, 5) + 1).copy()
        for r, c in sent:
            mc[r, c] = -9999
        rows = sorted({r for r, _ in sent})
        keep = [i for i in range(n) if i not in rows]
        zp = {k: np.arange(n, dtype=np.float64) for k in eq.ROW_KEYS}; zp["MCgen"] = mc
        zd = {k: np.arange(n, dtype=np.float64)[keep] for k in eq.ROW_KEYS}; zd["MCgen"] = mc[keep]
        return zp, zd

    @staticmethod
    def idx(rows):
        m = np.zeros(8, bool); m[list(rows)] = True
        return eq.idx_sha256(m)

    def full(self, zp, zd, expect=2, rows=(2, 5)):
        out, n = eq.align_sentinels(zp, zd, expect=expect, expect_idx=self.idx(rows))
        ok, differ = eq.compare_others({**out, "eavail_pion_mass_mev": 139.57}, {**zd, "eavail_pion_mass_mev": 139.57}, 2)
        return ok, n

    def full_ok(self, zp, zd, **kw):
        """a case that must PASS: a refusal is this test's FAILURE (not an error), so a mutant that refuses it is killed"""
        try:
            return self.full(zp, zd, **kw)
        except eq.Refused as e:
            self.fail(f"refused: {e}")

    def test_aligned_pair_passes_in_order(self):
        zp, zd = self.pair()
        self.assertEqual(self.full_ok(zp, zd), (True, 2))

    def test_p_rev2_sentinels_in_q3_and_w_are_found(self):
        """job 62727334's cv STOP: the rev-1 mask read only the E_avail column and counted 0 of A1's 2,801."""
        zp, zd = self.pair()
        self.assertEqual(int(eq.sentinel_mask(zp["MCgen"]).sum()), 2)
        self.assertEqual(int(np.sum(np.asarray(zp["MCgen"])[:, 2] == -9999)), 0)   # none in E_avail, as in A1

    def test_a_sentinel_in_the_eavail_column_is_also_masked(self):
        zp, zd = self.pair(sent=((2, 2), (5, 4)))
        self.assertEqual(self.full_ok(zp, zd), (True, 2))

    def test_a_row_with_two_sentinels_counts_once(self):
        zp, zd = self.pair(sent=((2, 3), (2, 4), (5, 4)))
        self.assertEqual(self.full_ok(zp, zd), (True, 2))

    def test_the_threshold_is_below_minus_9000(self):
        self.assertEqual(eq.sentinel_mask(np.array([[-9000.0, 0, 0, 0, 0], [-9000.5, 0, 0, 0, 0]], np.float32)).tolist(),
                         [False, True])

    def test_count_must_be_exact(self):
        zp, zd = self.pair()
        with self.assertRaises(eq.Refused):
            eq.align_sentinels(zp, zd, expect=3, expect_idx=self.idx((2, 5)))

    def test_the_index_digest_must_match(self):
        zp, zd = self.pair()
        with self.assertRaisesRegex(eq.Refused, "indices hash"):
            eq.align_sentinels(zp, zd, expect=2, expect_idx=self.idx((2, 6)))

    def test_the_default_pins_are_the_cv_reads(self):
        zp, zd = self.pair()
        with self.assertRaisesRegex(eq.Refused, "not the expected 2801"):
            eq.align_sentinels(zp, zd)

    def test_the_default_digest_refuses_2801_rows_at_other_indices(self):
        """read p-rev2-r1: the count guard passes here, so only the default digest can refuse"""
        n = 3000
        mc = np.ones((n, 5), np.float32); mc[:2801, 3] = -9999
        zp = {k: np.arange(n, dtype=np.float64) for k in eq.ROW_KEYS}; zp["MCgen"] = mc
        zd = {k: np.arange(n, dtype=np.float64)[2801:] for k in eq.ROW_KEYS}; zd["MCgen"] = mc[2801:]
        with self.assertRaisesRegex(eq.Refused, "indices hash"):
            eq.align_sentinels(zp, zd)

    def test_the_digest_is_of_little_endian_int64_indices(self):
        """read p-rev2-r1: a known answer computed without the code under test (struct, not numpy)"""
        import hashlib
        import struct
        m = np.array([False, True, False, True, True])
        self.assertEqual(eq.idx_sha256(m), hashlib.sha256(struct.pack("<3q", 1, 3, 4)).hexdigest())

    def test_a_sentinel_in_the_redump_refuses(self):
        zp, zd = self.pair()
        zd["MCgen"] = zd["MCgen"].copy(); zd["MCgen"][0, 4] = -9999
        with self.assertRaisesRegex(eq.Refused, "the re-dump has 1"):
            eq.align_sentinels(zp, zd, expect=2, expect_idx=self.idx((2, 5)))

    def test_a_moved_sentinel_row_fails(self):
        zp, zd = self.pair()
        zp["MCgen"] = zp["MCgen"].copy(); zp["MCgen"][5, 4] = zp["MCgen"][6, 4]; zp["MCgen"][6, 4] = -9999
        for rows in ((2, 5), (2, 6)):                       # refused by the digest, or failed by E2 if it matched
            try:
                ok, _ = self.full(zp, zd, rows=rows)
            except eq.Refused:
                ok = False
            self.assertFalse(ok)

    def test_a_dropped_non_sentinel_row_fails(self):
        zp, zd = self.pair()
        zd = {k: np.delete(np.asarray(v), 0, axis=0) for k, v in zd.items()}     # one more row missing in the re-dump
        zp2 = {k: np.asarray(v) for k, v in zp.items()}
        zp2["MCgen"] = zp2["MCgen"].copy(); zp2["MCgen"][3, 3] = -9999           # and the patch has 3 sentinels
        with self.assertRaises(eq.Refused):
            eq.align_sentinels(zp2, zd, expect=2, expect_idx=self.idx((2, 5)))   # count guard
        try:
            ok, _ = self.full(zp2, zd, expect=3, rows=(2, 3, 5))                 # even with count and digest matched
        except eq.Refused:
            ok = False
        self.assertFalse(ok)

    def test_the_row_count_must_balance(self):
        zp, zd = self.pair()
        zd = {k: np.delete(np.asarray(v), 0, axis=0) for k, v in zd.items()}
        with self.assertRaisesRegex(eq.Refused, "row counts"):
            eq.align_sentinels(zp, zd, expect=2, expect_idx=self.idx((2, 5)))


CVREAD = Path(__file__).resolve().parent / "receipts/cvread-20261206/cvread.json"


class TestCvReadFixture(unittest.TestCase):
    """P rev 2: the mask's pins are the cv read's real output on A1 and the re-dump (2026-12-06), not typed numbers."""

    @classmethod
    def setUpClass(cls):
        import json
        cls.r = json.loads(CVREAD.read_text())["result"]

    def test_the_index_digest_is_the_reads(self):
        self.assertEqual(eq.KI76_IDX_SHA256, self.r["redump_overlap"]["any_lt_minus9000"]["idx_sha256"])
        self.assertEqual(eq.KI76_IDX_SHA256, self.r["alignment_v2_bank"]["sentinel_idx_sha256"])

    def test_the_count_is_the_reads_and_lives_in_q3_and_w(self):
        any_lt = self.r["redump_overlap"]["any_lt_minus9000"]
        self.assertEqual(eq.KI76_SENTINELS, any_lt["count"])
        cols = self.r["v2_cols"]
        self.assertEqual([c["lt_minus9000"] for c in cols][:3], [0, 0, 0])       # none in pT, pz or E_avail
        self.assertEqual(sum(c["lt_minus9000"] for c in cols), eq.KI76_SENTINELS)  # disjoint, so the any-mask is the sum
        self.assertEqual([c["eq_minus9999"] for c in cols], [c["lt_minus9000"] for c in cols])
        self.assertTrue(all(c["lt_minus9000"] == 0 and c["nonfinite"] == 0 for c in self.r["redump_cols"]))
        sh = self.r["shapes"]
        self.assertEqual(sh["v2_MCgen"][0] - eq.KI76_SENTINELS, sh["redump_MCgen"][0])
        self.assertEqual(any_lt["rows_left"], sh["redump_MCgen"][0])

    def test_the_rows_line_up_after_the_mask(self):
        any_lt = self.r["redump_overlap"]["any_lt_minus9000"]
        self.assertTrue(any_lt["MCreco_equal_in_order"] and any_lt["pass_reco_equal_in_order"]
                        and any_lt["pass_truth_equal_in_order"])
        self.assertEqual(any_lt["mcgen_differ_per_col"], [0, 0, 0, 0, 0])
        for c in range(5):                                   # the rev-1 single-column mask finds none in E_avail
            self.assertEqual(self.r["redump_overlap"][f"col{c}_eq_minus9999"]["count"], self.r["v2_cols"][c]["eq_minus9999"])


GUARD_CHILD = r"""
import ctypes, io, os, sys
sys.path.insert(0, sys.argv[1])
import eavail139_equiv as eq
if sys.argv[3] == "wrapped":         # a caller that replaced sys.stdout (over a dup of fd 1) before main
    sys.stdout = io.TextIOWrapper(os.fdopen(os.dup(1), "wb"))
def noisy(*a, **k):
    print("[INFO] truth_denom lateral universe: swapped")
    sys.__stdout__.write("DUNDER\n")                       # a buffered write a helper makes through sys.__stdout__
    os.write(1, b"C-LEVEL-FD1\n")
    ctypes.CDLL(None).printf(b"C-LEVEL-PRINTF\n")
    raise eq.Refused("a stand-in refusal")
if sys.argv[3] == "atime":
    import types
    fake = types.ModuleType("eavail139_patch")
    fake.READS = [{"path": "/a/read/omnifile.root", "atime_changed": True}, {"path": "/b", "atime_changed": False}]
    sys.modules["eavail139_patch"] = fake
eq.load_fence = noisy
rc = eq.main(["--patched", "p", "--patched-sha256", "0", "--redump", "r", "--redump-sha256", "0", "--omnifile", "o",
              "--out", sys.argv[2], "--protected-list", "pl"])
print("[AFTER]", file=sys.stderr)
sys.exit(rc)
"""


class TestStdoutGuard(unittest.TestCase):
    """P rev 2 (job 62727334): the unit's stdout is exactly one JSON object; helper output at the Python level, at fd 1
    or in buffered C stdio goes to stderr."""

    def test_a_refusal_prints_one_json_and_the_noise_goes_to_stderr(self):
        import json
        import subprocess
        import tempfile
        with tempfile.TemporaryDirectory() as t:
            env = dict(__import__("os").environ); env.pop("PYTHONUNBUFFERED", None)       # read p-rev2-r1
            r = subprocess.run([sys.executable, "-c", GUARD_CHILD, str(Path(__file__).resolve().parent),
                                str(Path(t) / "receipt.json"), "plain"], capture_output=True, text=True, env=env)
        self.assertEqual(r.returncode, 2, r.stderr)
        self.assertEqual(len(r.stdout.splitlines()), 1, r.stdout)
        self.assertEqual(json.loads(r.stdout), {"refused": "Refused: a stand-in refusal", "atime_changed": []})
        for x in ("[INFO] truth_denom", "DUNDER", "C-LEVEL-FD1", "C-LEVEL-PRINTF"):
            self.assertIn(x, r.stderr)
        self.assertLess(r.stderr.index("C-LEVEL-PRINTF"), r.stderr.index("[AFTER]"))
        self.assertIn("[REFUSED] Refused: a stand-in refusal", r.stderr)
        self.assertNotIn("[ATIME]", r.stderr)

    def test_a_replaced_sys_stdout_still_gets_only_the_json(self):
        """read p-rev2-r1: sys.stdout is not sys.__stdout__ here, so the Python redirect and the sys.__stdout__ flush
        each matter"""
        import json
        import os
        import subprocess
        import tempfile
        with tempfile.TemporaryDirectory() as t:
            env = dict(os.environ); env.pop("PYTHONUNBUFFERED", None)
            r = subprocess.run([sys.executable, "-c", GUARD_CHILD, str(Path(__file__).resolve().parent),
                                str(Path(t) / "receipt.json"), "wrapped"], capture_output=True, text=True, env=env)
        self.assertEqual(r.returncode, 2, r.stderr)
        self.assertEqual(r.stdout.splitlines(), [json.dumps({"refused": "Refused: a stand-in refusal", "atime_changed": []})])
        for x in ("[INFO] truth_denom", "DUNDER"):
            self.assertIn(x, r.stderr)

    def test_a_refusal_after_a_read_keeps_its_atime_evidence(self):
        """read p-rev2-r1: the driver STOPs on the [ATIME] line, and the refusal JSON names the read"""
        import json
        import os
        import subprocess
        import tempfile
        with tempfile.TemporaryDirectory() as t:
            env = dict(os.environ); env.pop("PYTHONUNBUFFERED", None)
            r = subprocess.run([sys.executable, "-c", GUARD_CHILD, str(Path(__file__).resolve().parent),
                                str(Path(t) / "receipt.json"), "atime"], capture_output=True, text=True, env=env)
        self.assertEqual(r.returncode, 2, r.stderr)
        self.assertEqual(len(r.stdout.splitlines()), 1, r.stdout)       # a FAIL, not a JSON error, on a noisy stdout
        self.assertEqual(json.loads(r.stdout)["atime_changed"], ["/a/read/omnifile.root"])
        self.assertIn("[ATIME] atime changed during these reads (report to cov2d): ['/a/read/omnifile.root']", r.stderr)
        self.assertIn("DUNDER", r.stderr)
        self.assertNotIn("DUNDER", r.stdout)


FAIL_CHILD = r"""
import sys
sys.path.insert(0, sys.argv[1])
import numpy as np
import eavail139_equiv as eq
base = {"MCgen": np.arange(15, dtype=np.float32).reshape(3, 5), "flux": np.ones(4),
        "axes": np.array(["eavail", "q3", "W"], dtype=object), "eavail_pion_mass_mev": np.float64(139.57),
        "nedges": np.int64(5), **{f"edges_{i}": np.arange(3.0) for i in range(5)}}
zp, zd = dict(base), dict(base, flux=np.full(4, 2.0))
def fence(*a, **k):
    print("[INFO] a helper's stderr line", file=sys.stderr)
eq.load_fence = fence
eq.load_pinned = lambda pt, path, sha: zp if path == "p" else zd
eq.denominators_both_paths = lambda *a: (None, None, None, None, [], [])
eq.bin_moves = lambda *a: None
eq.e3_result = lambda *a: {"ok": True, "moved_events": 0, "unexplained_moves": 0}
sys.exit(eq.main(["--patched", "p", "--patched-sha256", "0", "--redump", "r", "--redump-sha256", "0", "--omnifile", "o",
                  "--out", sys.argv[2], "--protected-list", "pl"]))
"""


class TestSummaryLine(unittest.TestCase):
    """P rev 3 (job 63033192): equiv-b5_PA FAILed on E2 (`flux` differed), but its one stdout line, the STOP line,
    named only E1, E3 and an atime path, which pointed everyone at the atime. The line now names E2's arrays."""

    def test_the_stop_line_names_the_e2_arrays_that_differ(self):
        import json
        import tempfile
        from unittest import mock
        base = {"MCgen": np.arange(15, dtype=np.float32).reshape(3, 5), "flux": np.ones(4),
                "axes": np.array(["eavail", "q3", "W"], dtype=object), "eavail_pion_mass_mev": np.float64(139.57),
                "nedges": np.int64(5), **{f"edges_{i}": np.arange(3.0) for i in range(5)}}
        zp, zd = dict(base), dict(base, flux=np.full(4, 2.0))
        with tempfile.TemporaryDirectory() as t, \
                mock.patch.object(eq, "load_fence", lambda *a, **k: None), \
                mock.patch.object(eq, "load_pinned", lambda pt, path, sha: zp if path == "p" else zd), \
                mock.patch.object(eq, "denominators_both_paths", lambda *a: (None, None, None, None, [], [])), \
                mock.patch.object(eq, "bin_moves", lambda *a: None), \
                mock.patch.object(eq, "e3_result", lambda *a: {"ok": True, "moved_events": 0, "unexplained_moves": 0}):
            rc, line = eq._main(["--patched", "p", "--patched-sha256", "0", "--redump", "r", "--redump-sha256", "0",
                                 "--omnifile", "o", "--out", str(Path(t) / "equiv.json"), "--protected-list", "pl"])
            body = json.loads((Path(t) / "equiv.json").read_text())
        self.assertEqual(rc, 3)
        summary = json.loads(line)
        self.assertEqual(summary["verdict"], "FAIL")
        self.assertEqual(summary["E1_rows_differing"], 0)
        self.assertEqual(summary.get("E2_arrays_differing"), ["flux"])          # .get: a dropped key FAILs, not ERRORs
        self.assertEqual(summary.get("E2_arrays_differing"), body["E2"]["arrays_differing"])

    def test_read_p3_r1_the_drivers_stop_line_names_e2_with_a_noisy_stderr(self):
        """read p3-r1: the driver quotes `(err or sout).splitlines()[-3:]` on a non-zero exit, so with ANY stderr line
        the stdout summary never reached the STOP line. A child FAILs on E2 after a helper writes to stderr; the STOP
        line is built from its streams exactly as the driver builds it (its source line is checked below)."""
        import json
        import os
        import subprocess
        import tempfile
        drv = (Path(__file__).resolve().parent / "eavail139_b3_job.py").read_text()
        self.assertEqual(drv.count('raise Refused(STOP, f"{s[\'name\']}: the tool exited {rc}: " + " | ".join((err or '
                                   'sout).splitlines()[-3:]))'), 1)
        with tempfile.TemporaryDirectory() as t:
            env = dict(os.environ); env.pop("PYTHONUNBUFFERED", None)
            r = subprocess.run([sys.executable, "-c", FAIL_CHILD, str(Path(__file__).resolve().parent),
                                str(Path(t) / "equiv.json")], capture_output=True, text=True, env=env)
        self.assertEqual(r.returncode, 3, r.stderr)
        self.assertIn("[INFO] a helper's stderr line", r.stderr)
        stop = " | ".join((r.stderr or r.stdout).splitlines()[-3:])
        self.assertIn('"E2_arrays_differing": ["flux"]', stop)
        lines = r.stdout.splitlines()                  # stdout: still exactly one JSON line (asserted before parsing,
        self.assertEqual(len(lines), 1, r.stdout)      # so a mutant that loses it FAILs here rather than ERRORs)
        self.assertEqual(json.loads(lines[0]).get("E2_arrays_differing"), ["flux"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
