#!/usr/bin/env python3
"""Tests for r08_rounding_comparator.py on SYNTHETIC operands only (the real comparison runs once, on the director's GO):
the covered / not-covered rule at its boundary, the sqrt(2) pair SD, R08's index, the ENS1 second estimate, and the
fail-closed refusals (pins, cell order, non-positive SD, existing out)."""
import hashlib
import json
import math
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import r08_rounding_comparator as rc  # noqa: E402


def operands(dev8=0.001, sd8=0.0003, s=0.06):
    cells = [{"cell": f"R{c:02d}", "delta_first": 0.004, "delta_exact": 0.004 + 1e-5, "s": s, "pass": True}
             for c in range(16)]
    cells[8]["delta_exact"] = 0.004 + dev8
    sd = [0.0002] * 16
    sd[8] = sd8
    return ({"cells": cells}, {"cell_sd": {"control": sd}},
            {"numerical_uncertainty": {"cells_relative": [v / math.sqrt(96) for v in sd]}})


class TestRule(unittest.TestCase):
    def test_covered_just_inside(self):
        sd8 = 0.0003
        r = rc.compare(*operands(dev8=2 * math.sqrt(2) * sd8 * (1 - 1e-9), sd8=sd8))
        self.assertTrue(r["r08"]["covered"])
        self.assertEqual(r["reading"], "consistent with classifier-fit noise between the two inputs")

    def test_not_covered_just_outside(self):
        sd8 = 0.0003
        r = rc.compare(*operands(dev8=2 * math.sqrt(2) * sd8 * (1 + 1e-6), sd8=sd8))
        self.assertFalse(r["r08"]["covered"])
        self.assertEqual(r["reading"], "not covered by rounding-scale fit noise; an open item for v2")

    def test_pair_sd_ratio_and_s_units(self):
        r = rc.compare(*operands(dev8=0.003, sd8=0.0003, s=0.06))
        row = r["cells"][8]
        self.assertEqual(row["cell"], "R08")
        self.assertAlmostEqual(row["sd_pair"], math.sqrt(2) * 0.0003)
        self.assertAlmostEqual(row["ratio"], 0.003 / (math.sqrt(2) * 0.0003))
        self.assertAlmostEqual(row["dev_over_s"], 0.05)
        self.assertAlmostEqual(row["sd_single_ens1"], 0.0003)            # cells_relative * sqrt(96)
        self.assertAlmostEqual(r["r08"]["ratio"], row["ratio"])
        self.assertIn("indicative", r["caveat"])

    def test_r08_is_index_8_not_its_neighbours(self):
        ops = operands(dev8=0.0001, sd8=0.0003)
        ops[0]["cells"][7]["delta_exact"] = 0.5          # a huge neighbour must not change R08's reading
        ops[0]["cells"][9]["delta_exact"] = 0.5
        self.assertTrue(rc.compare(*ops)["r08"]["covered"])


class TestRefusals(unittest.TestCase):
    def test_cell_order_and_sd(self):
        ops = operands()
        ops[0]["cells"][3]["cell"] = "R99"
        with self.assertRaises(rc.OperandError):
            rc.compare(*ops)
        ops = operands()
        ops[1]["cell_sd"]["control"][8] = 0.0
        with self.assertRaises(rc.OperandError):
            rc.compare(*ops)
        ops = operands()
        ops[1]["cell_sd"]["control"] = ops[1]["cell_sd"]["control"][:15]
        with self.assertRaises(rc.OperandError):
            rc.compare(*ops)

    def test_main_pins_and_out(self):
        with tempfile.TemporaryDirectory() as t:
            t = Path(t)
            ops = operands(dev8=0.0005, sd8=0.0003)       # 0.0005 <= 2*sqrt(2)*0.0003 = 0.00085: covered
            paths = []
            for n, d in zip(("c.json", "f.json", "e.json"), ops):
                (t / n).write_text(json.dumps(d))
                paths.append(t / n)
            sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
            out = t / "out.json"
            self.assertEqual(rc.main([str(p) for p in paths] + [str(out)]), 2)       # real pins: refused
            self.assertFalse(out.exists())
            with mock.patch.multiple(rc, CSIZE_SHA256=sha(paths[0]), FDSTAB_SHA256=sha(paths[1]),
                                     ENS1_SHA256=sha(paths[2])):
                self.assertEqual(rc.main([str(p) for p in paths] + [str(out)]), 0)
                self.assertTrue(json.loads(out.read_text())["r08"]["covered"])
                self.assertEqual(rc.main([str(p) for p in paths] + [str(out)]), 2)   # out exists


if __name__ == "__main__":
    unittest.main()
