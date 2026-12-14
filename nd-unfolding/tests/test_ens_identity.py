"""ens_identity (ens-build's identity_check.py, moved here byte for byte with these tests) on synthetic cells built
the way the extraction builds them: one numerator unf, divided once by
c_b (the reference, the old producer) and once by c (the fix), so the two sides differ only by rounding.

Run from anywhere: python3 -m unittest <this file>.
"""
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ensemble" / "fixval"))
import ens_identity as ic     # noqa: E402

K = 1e4 / (3.1e-9 * 2.2e30 * 1.1e20)        # 1e4 / (flux * N * POT); vol folded into the cells below


def cells(n=6000, seed=7):
    """unf, c_b, c, vol per cell with every class present: (a) both > 0, (b) c_b == 0 < c, (c) c == 0."""
    g = np.random.default_rng(seed)
    c = g.uniform(0.6, 1.4, n)
    c_b = c * g.uniform(0.2, 5.0, n)             # replica completeness: median |c_b/c - 1| far above rtol
    vol = g.uniform(0.01, 3.0, n)
    unf = g.exponential(50.0, n)
    b = g.random(n) < 0.05                       # no resampled MC truth weight: c_b == 0 and unf == 0
    z = g.random(n) < 0.03                       # no MC truth at all: c == c_b == unf == 0
    c_b[b] = 0.0
    unf[b] = 0.0
    c[z] = c_b[z] = unf[z] = 0.0
    return unf, c_b, c, vol


def extract(unf, comp, vol):
    """xsec_nd's formula with its `good` mask: xs = unf * K / (comp * vol) where comp > 0, else 0."""
    xs = np.zeros_like(unf)
    good = comp > 0
    xs[good] = unf[good] * K / (comp[good] * vol[good])
    return xs


class Identity(unittest.TestCase):
    def setUp(self):
        self.unf, self.c_b, self.c, self.vol = cells()
        self.ref = extract(self.unf, self.c_b, self.vol)       # the old producer: the replica's own c_b
        self.new = extract(self.unf, self.c, self.vol)         # the fix: the central's c

    def test_the_real_arithmetic_passes_with_every_class_present(self):
        r = ic.check(self.new, self.ref, self.c_b, self.c)
        self.assertTrue(r["passes"], r)
        self.assertTrue(r["n_a"] > 0 and r["n_b_cb0"] > 0 and r["n_c0"] > 0, r)
        self.assertEqual(r["n_a"] + r["n_b_cb0"] + r["n_c0"], r["cells"])
        self.assertLess(r["max_rel_a"], 1e-14, r)              # rounding only: far inside 1e-12
        self.assertEqual((r["rtol"], r["dtype"]), (1e-12, "float64"))

    def test_the_unfixed_member_fails(self):                   # the old producer's number is not the fix's
        r = ic.check(self.ref, self.ref, self.c_b, self.c)
        self.assertFalse(r["passes"])
        self.assertGreater(r["fail_a"], 0.9 * r["n_a"])

    def test_a_training_change_of_one_part_in_1e10_fails(self):
        new = self.new.copy()
        i = int(np.flatnonzero((self.c_b > 0) & (self.c > 0))[17])
        new[i] *= 1 + 1e-10
        r = ic.check(new, self.ref, self.c_b, self.c)
        self.assertEqual((r["passes"], r["fail_a"]), (False, 1))

    def test_a_nonzero_where_c_b_is_zero_fails_exactly(self):
        for which in ("new", "ref"):
            new, ref = self.new.copy(), self.ref.copy()
            i = int(np.flatnonzero((self.c_b == 0) & (self.c > 0))[0])
            (new if which == "new" else ref)[i] = 1e-300
            r = ic.check(new, ref, self.c_b, self.c)
            self.assertEqual((r["passes"], r["fail_b"]), (False, 1), which)

    def test_a_nonzero_where_c_is_zero_fails_exactly(self):
        new = self.new.copy()
        new[int(np.flatnonzero(self.c == 0)[0])] = 1e-300
        r = ic.check(new, self.ref, self.c_b, self.c)
        self.assertEqual((r["passes"], r["fail_c0"]), (False, 1))

    def test_refusals(self):
        bad = {
            "float32 has no declared tolerance": (self.new.astype(np.float32), self.ref.astype(np.float32),
                                                  self.c_b, self.c),
            "mixed dtypes": (self.new, self.ref.astype(np.float32), self.c_b, self.c),
            "shapes": (self.new[:-1], self.ref, self.c_b, self.c),
            "2-D": (self.new.reshape(2, -1), self.ref.reshape(2, -1), self.c_b.reshape(2, -1),
                    self.c.reshape(2, -1)),
            "empty": (self.new[:0], self.ref[:0], self.c_b[:0], self.c[:0]),
            "nan": (np.where(np.arange(self.new.size) == 3, np.nan, self.new), self.ref, self.c_b, self.c),
            "inf c": (self.new, self.ref, self.c_b, np.where(np.arange(self.c.size) == 3, np.inf, self.c)),
            "negative c_b": (self.new, self.ref, np.where(np.arange(self.c.size) == 3, -1.0, self.c_b), self.c),
            "c_b > 0 == c": (self.new, self.ref, np.where(self.c == 0, 0.5, self.c_b), self.c),
        }
        for name, args in bad.items():
            with self.assertRaises(ic.IdentityRefused, msg=name):
                ic.check(*args)

    def test_the_tolerance_table_is_the_declared_one(self):
        self.assertEqual(ic.TOLERANCE, {np.dtype("float64"): 1e-12})


if __name__ == "__main__":
    unittest.main()
