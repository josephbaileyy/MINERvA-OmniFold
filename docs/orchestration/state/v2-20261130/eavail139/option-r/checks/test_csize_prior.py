#!/usr/bin/env python3
"""Tests for csize_prior.py: the per-cell rule, fail-closed operands, and main's pins (synthetic files only)."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import csize_prior as cp  # noqa: E402


def base():
    p135 = np.linspace(1.0e4, 2.5e4, 16)
    r0 = np.linspace(-0.004, 0.01, 16)
    r0[[1, 5, 9, 13, 14]] = [1.7e-16, -3e-16, 1.3e-15, 0.0, 5e-16]   # the stored tiny residual cells
    p139 = p135 * (1.0 + r0)
    return p139, p135, r0


class TestPriorCheck(unittest.TestCase):
    def test_exact_shift_passes(self):
        p139, p135, r0 = base()
        res = cp.prior_check(p139, p135, r0)
        self.assertEqual(res["verdict"], "PASS")
        self.assertEqual(len(res["cells"]), 16)
        self.assertEqual(res["cells"][15]["cell"], "R15")

    def test_deviation_above_tol_breaches(self):
        p139, p135, r0 = base()
        p139[7] = p135[7] * (1.0 + r0[7] + 5e-12)
        res = cp.prior_check(p139, p135, r0)
        self.assertEqual(res["verdict"], "BREACH")
        self.assertFalse(res["cells"][7]["pass"])
        self.assertTrue(res["cells"][6]["pass"])

    def test_tiny_residual_cell_is_tested_not_skipped(self):
        p139, p135, r0 = base()
        p139[5] = p135[5] * (1.0 + 3e-12)        # r0[5] is -3e-16; a 3e-12 shift must breach
        self.assertEqual(cp.prior_check(p139, p135, r0)["verdict"], "BREACH")

    def test_one_event_moving_breaches(self):
        p139, p135, r0 = base()
        p139[3] += 0.2                            # one weighted event (w ~ 0.2) in a 1e4 cell: ~1e-5 relative
        self.assertEqual(cp.prior_check(p139, p135, r0)["verdict"], "BREACH")

    def test_missing_cell_is_an_operand_failure(self):
        p139, p135, r0 = base()
        with self.assertRaises(cp.OperandError):
            cp.prior_check(p139[:15], p135, r0)

    def test_nonfinite_and_nonpositive_fail(self):
        p139, p135, r0 = base()
        bad = p139.copy(); bad[2] = np.nan
        with self.assertRaises(cp.OperandError):
            cp.prior_check(bad, p135, r0)
        bad = p135.copy(); bad[0] = 0.0
        with self.assertRaises(cp.OperandError):
            cp.prior_check(p139, bad, r0)

    def test_cell_integrals_by_map(self):
        fine = np.arange(10, dtype=float)
        fm = np.array([0, 0, 1, -1, 15, 2, -1, 3, 3, 4], "<i4")
        out = cp.cell_integrals(fine, fm)
        self.assertEqual(out.shape, (16,))
        self.assertEqual(out[0], 1.0); self.assertEqual(out[1], 2.0); self.assertEqual(out[3], 15.0)
        self.assertEqual(out[15], 4.0); self.assertEqual(out.sum(), fine.sum() - 3 - 6)

    def test_cell_integrals_size_mismatch_fails(self):
        with self.assertRaises(cp.OperandError):
            cp.cell_integrals(np.ones(5), np.zeros(6, "<i4"))


class TestMainFailsClosed(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp(dir=Path.home() / "eav139-plan"))

    def run_main(self, a1, step0, out):
        return cp.main(["--a1", str(a1), "--step0", str(step0), "--definition", str(self.d / "def.json"),
                        "--nd-dir", str(self.d), "--out", str(out)])

    def test_unpinned_step0_is_operand(self):
        s = self.d / "step0.json"; s.write_text(json.dumps({"truth_denom": {}}))
        a1 = self.d / "a1.npz"; np.savez(a1, denom_nd=np.zeros(cp.FINE_SHAPE))
        out = self.d / "r.json"
        self.assertEqual(self.run_main(a1, s, out), 2)
        self.assertEqual(json.loads(out.read_text())["verdict"], "OPERAND")

    def test_refuses_protected_basename(self):
        s = self.d / "step0.json"; s.write_text("{}")
        self.assertEqual(self.run_main(self.d / "of_inputs_5d.npz", s, self.d / "r2.json"), 2)
        self.assertFalse((self.d / "r2.json").exists())

    def test_existing_out_refused(self):
        out = self.d / "r3.json"; out.write_text("x")
        self.assertEqual(self.run_main(self.d / "a.npz", self.d / "s.json", out), 2)
        self.assertEqual(out.read_text(), "x")


if __name__ == "__main__":
    unittest.main(verbosity=2)
