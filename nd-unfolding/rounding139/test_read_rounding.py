#!/usr/bin/env python3
"""Tests of read_rounding.py: the 135 MeV control, planted shifts, and files that it must refuse. No version 2 result is opened."""
import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import read_rounding as R  # noqa: E402


class Rounding(unittest.TestCase):
    def test_the_135_control(self):
        got = R.old_control()
        self.assertEqual((round(got["over_statistical_error"]["max"], 2), got["over_statistical_error"]["cell"]), (1.43, "R08"))
        self.assertEqual((round(got["over_reported_sd"]["max"], 3), round(got["percent_of_cross_section"]["max"], 2)), (0.054, 0.35))
        with mock.patch.object(R, "summary", lambda x: {"median": 0.0, "max": 0.0, "cell": "R08"}), self.assertRaisesRegex(SystemExit, "135 MeV control"):
            R.old_control()

    def test_planted_shifts(self):
        f, stat, total = np.full(16, 2.0), np.full(16, 0.01), np.full(16, 0.1)
        d = np.zeros((2, 16))
        d[0, 3], d[1, 3], d[1, 7] = 0.005, -0.02, 0.01
        got = R.readings(d, f, stat, total)
        self.assertEqual((got["over_statistical_error"]["max"], got["over_statistical_error"]["cell"], got["over_statistical_error"]["median"]), (2.0, "R03", 0.0))
        self.assertAlmostEqual(got["over_reported_sd"]["max"], 0.2)
        self.assertAlmostEqual(got["percent_of_cross_section"]["max"], 1.0)
        self.assertEqual(got["over_statistical_error"]["per_cell"][7], 1.0)
        for bad in ((d, f * np.nan, stat, total), (d, f, stat * 0, total), (d, f, stat, -total)):
            self.assertRaises(SystemExit, R.readings, *bad)

    def test_the_files(self):
        with tempfile.TemporaryDirectory() as td:
            d, U = Path(td), np.eye(16)

            def write(**change):
                rows = []
                for j, name in R.FILES.items():
                    p = d / name
                    p.parent.mkdir(parents=True, exist_ok=True)
                    m = R.META | {"jitter_seed": j} | (change if j == 2 else {})
                    np.savez(p, xsec_flat=np.arange(16.0) + (j or 0), meta=json.dumps(m))
                    rows.append(f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {name}\n")
                (d / "products.sha256").write_text("".join(rows))
                return hashlib.sha256("".join(rows).encode()).hexdigest()
            with mock.patch.object(R, "LIST_SHA", write()):
                got = R.products(d, U)
                np.testing.assert_array_equal(got[2] - got[None], 2.0)
                (d / R.FILES[1]).write_bytes((d / R.FILES[2]).read_bytes())
                self.assertRaisesRegex(SystemExit, "another sha256", R.products, d, U)
            self.assertRaisesRegex(SystemExit, "another list", R.products, d, U)
            for change in ({"jitter_seed": 3}, {"input_npz_sha256": "0" * 64}, {"bootstrap_seed": 1}):
                with mock.patch.object(R, "LIST_SHA", write(**change)):
                    self.assertRaisesRegex(SystemExit, next(iter(change)), R.products, d, U)


if __name__ == "__main__":
    unittest.main()
