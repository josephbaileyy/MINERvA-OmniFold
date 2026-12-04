#!/usr/bin/env python3
"""Tests for eavail139_cexact.py: the multiset digest, canonicalisation, refusals and main's fail-closed paths."""
import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import eavail139_cexact as cx  # noqa: E402


def cols(n=1000, seed=1):
    r = np.random.default_rng(seed)
    return [r.random(n), r.random(n) * 20, r.random(n), r.random(n) * 2, r.random(n) * 3,
            r.integers(0, 4, n).astype(np.int32), r.random(n)]


class FakeTree:
    def __init__(self, data):
        self.data = data

    @property
    def num_entries(self):
        return len(next(iter(self.data.values())))

    def keys(self):
        return list(self.data)

    def arrays(self, names, library="np"):
        return {k: self.data[k] for k in names}


class FakeFile(dict):
    pass


class TestDigest(unittest.TestCase):
    def test_permutation_invariant(self):
        c = cols()
        p = np.random.default_rng(7).permutation(len(c[0]))
        a = cx.multiset_digest(cx.canonical_rows(c))
        b = cx.multiset_digest(cx.canonical_rows([x[p] for x in c]))
        self.assertEqual(a, b)

    def test_one_value_changes_digest(self):
        c = cols(); d = [x.copy() for x in c]; d[2][5] += 1e-7
        self.assertNotEqual(cx.multiset_digest(cx.canonical_rows(c)), cx.multiset_digest(cx.canonical_rows(d)))

    def test_multiplicity_matters(self):
        c = cols(10)
        d = [np.concatenate([x[:9], x[:1]]) for x in c]        # row 9 replaced by a duplicate of row 0
        self.assertNotEqual(cx.multiset_digest(cx.canonical_rows(c)), cx.multiset_digest(cx.canonical_rows(d)))

    def test_column_order_matters(self):
        c = cols(); d = [c[1], c[0]] + c[2:]
        self.assertNotEqual(cx.multiset_digest(cx.canonical_rows(c)), cx.multiset_digest(cx.canonical_rows(d)))

    def test_nan_payloads_and_negative_zero_canonical(self):
        c = cols(5); d = [x.astype(np.float64).copy() for x in c]
        c2 = [x.astype(np.float64).copy() for x in c]
        c2[0][1] = np.float64("nan"); d[0][1] = np.frombuffer(np.uint64(0x7ff8000000000123).tobytes(), np.float64)[0]
        c2[3][2] = 0.0; d[3][2] = -0.0
        d[0][3] = c2[0][3]
        self.assertEqual(cx.multiset_digest(cx.canonical_rows(c2)), cx.multiset_digest(cx.canonical_rows(d)))

    def test_g10_nan_payloads_at_different_rows(self):
        a = [np.array([1.0, np.nan, 3.0]), np.zeros(3), np.zeros(3), np.zeros(3), np.zeros(3), np.zeros(3), np.zeros(3)]
        b = [np.array([np.frombuffer(np.uint64(0x7ff8000000000123).tobytes(), np.float64)[0], 3.0, 1.0]),
             np.zeros(3), np.zeros(3), np.zeros(3), np.zeros(3), np.zeros(3), np.zeros(3)]
        self.assertEqual(cx.multiset_digest(cx.canonical_rows(a)), cx.multiset_digest(cx.canonical_rows(b)))

    def test_empty_refused(self):
        with self.assertRaises(cx.Refused):
            cx.multiset_digest(np.zeros((0, 7)))

    def test_wrong_width_refused(self):
        with self.assertRaises(cx.Refused):
            cx.multiset_digest(np.zeros((3, 6)))


class TestTreeReader(unittest.TestCase):
    def tree(self, extra=(), drop=()):
        c = cols(20)
        data = {k: v for k, v in zip(cx.TUPLE, c) if k not in drop}
        for k in extra:
            data[k] = np.arange(20)
        return FakeFile({"mc_truth_denom": FakeTree(data)})

    def test_reads_the_tuple(self):
        out = cx.read_tree_tuples(self.tree(extra=("MC_nproton", "MC_hadangle")), "mc_truth_denom")
        self.assertEqual(len(out), 7)

    def test_event_key_branch_refuses(self):
        for k in cx.EVENT_KEY:
            with self.assertRaises(cx.Refused):
                cx.read_tree_tuples(self.tree(extra=(k,)), "mc_truth_denom")

    def test_missing_branch_refuses(self):
        """a missing branch is a Refused (a receipt-less exit 2), never an exception escaping the reader"""
        try:
            cx.read_tree_tuples(self.tree(drop=("MC_npip",)), "mc_truth_denom")
        except cx.Refused:
            return
        except Exception as e:
            raise self.failureException(f"{type(e).__name__} escaped instead of a refusal") from None
        self.fail("a missing branch was read")

    def test_missing_tree_refuses(self):
        with self.assertRaises(cx.Refused):
            cx.read_tree_tuples(self.tree(), "mc_signal_reco")

    def test_m9_huge_integer_refused(self):
        f = self.tree()
        f["mc_truth_denom"].data["MC_npip"] = np.array([2**53] + [0] * 19, dtype=np.int64)
        with self.assertRaises(cx.Refused):
            cx.read_tree_tuples(f, "mc_truth_denom")

    def test_m9_uint64_near_2_64_refused(self):
        """read b2-r2: 2**64-2 and 2**64-1 wrapped to -2/-1 through an int64 cast and passed; both round to 2**64"""
        for v in (2**64 - 2, 2**64 - 1, 2**53):
            f = self.tree()
            f["mc_truth_denom"].data["MC_npip"] = np.array([v] + [0] * 19, dtype=np.uint64)
            with self.assertRaises(cx.Refused):
                cx.read_tree_tuples(f, "mc_truth_denom")

    def test_m9_int64_minimum_refused(self):
        f = self.tree()
        f["mc_truth_denom"].data["MC_npip"] = np.array([-(2**63)] + [0] * 19, dtype=np.int64)
        with self.assertRaises(cx.Refused):
            cx.read_tree_tuples(f, "mc_truth_denom")

    def test_m9_the_largest_exact_integer_passes(self):
        f = self.tree()
        f["mc_truth_denom"].data["MC_npip"] = np.array([2**53 - 1, -(2**53 - 1)] + [0] * 18, dtype=np.int64)
        cx.read_tree_tuples(f, "mc_truth_denom")

    def test_m9_non_scalar_branch_refused(self):
        f = self.tree()
        f["mc_truth_denom"].data["MC"] = np.zeros((20, 2))
        with self.assertRaises(cx.Refused):
            cx.read_tree_tuples(f, "mc_truth_denom")



class TestMain(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp())

    def run_main(self, argv):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = cx.main(argv)
        return rc, buf.getvalue()

    def test_existing_receipt_refused(self):
        out = self.d / "r.json"; out.write_text("x")
        rc, so = self.run_main(["--lateral", "a", "--cv", "b", "--cv-sha256", "0" * 64, "--out", str(out)])
        self.assertEqual(rc, 2)
        self.assertIn("exists", json.loads(so)["refused"])
        self.assertEqual(out.read_text(), "x")

    def test_bad_pin_refused(self):
        rc, so = self.run_main(["--lateral", "a", "--cv", "b", "--cv-sha256", "XYZ", "--out", str(self.d / "r")])
        self.assertEqual(rc, 2)
        self.assertIn("not 64 lowercase hex", json.loads(so)["refused"])
        self.assertFalse((self.d / "r").exists())

    def test_no_noatime_refuses_without_fallback(self):
        f = self.d / "f.root"; f.write_bytes(b"x")
        orig = getattr(cx.os, "O_NOATIME", None)
        try:
            if orig is not None:
                delattr(cx.os, "O_NOATIME")
            with self.assertRaises(cx.Refused):
                cx.open_noatime(str(f))
        finally:
            if orig is not None:
                cx.os.O_NOATIME = orig


if __name__ == "__main__":
    unittest.main(verbosity=2)
