"""Tests of fig10_by_period.py: the algebra, the pinned real inputs, and its refusals."""
from __future__ import annotations

import hashlib
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import fig10_by_period as f  # noqa: E402

ROOT = HERE.parents[6]


class Algebra(unittest.TestCase):
    def test_zero_offset_keeps_the_full_sample_residual(self):
        self.assertAlmostEqual(f.per_period(-0.1, 0.0), -0.1, places=15)

    def test_a_period_above_the_whole_lowers_the_residual(self):
        # data 5% higher in this period: a prediction 3% low becomes (0.97 / 1.05) - 1
        self.assertAlmostEqual(f.per_period(-0.03, 0.05), 0.97 / 1.05 - 1, places=15)

    def test_a_period_below_the_whole_can_flip_the_sign(self):
        self.assertGreater(f.per_period(-0.03, -0.04), 0.0)


class RealInputs(unittest.TestCase):
    """Against the two committed, sha-pinned files: values checked by hand on 2026-12-11."""

    @classmethod
    def setUpClass(cls):
        cls.rec = f.build(ROOT)

    def test_all_column_is_fig10s_own_residual(self):
        doc = json.loads((ROOT / f.GENRES_JSON).read_text())
        mec = next(s for s in doc["series"] if s["name"] == "genie_mec")["residual_pct"]
        for c in f.HIGH_PT:
            self.assertAlmostEqual(100 * self.rec["residual"]["genie_mec"]["ALL"][c], mec[c], places=12)

    def test_every_hydrocarbon_prediction_is_below_in_the_full_sample(self):
        self.assertTrue(all(self.rec["all_below"][n]["ALL"] for n in f.HYDROCARBON))

    def test_the_four_pb_flips(self):
        got = {(x["series"], x["period"], x["cell"]): round(100 * x["residual"], 2) for x in self.rec["flips"]}
        self.assertEqual({("genie_cv", "PB", "R11"): 0.38, ("genie_mec", "PB", "R11"): 0.43,
                          ("genie_mec", "PB", "R13"): 0.71, ("genie_mec", "PB", "R15"): 0.28}, got)
        self.assertTrue(all(abs(x["over_sigma"]) < 0.07 for x in self.rec["flips"]))

    def test_tune_v1_stays_below_in_every_period(self):
        self.assertTrue(all(self.rec["all_below"]["mnvtune_v1"].values()))


class Refusals(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.d)
        for rel in (f.PERIODS_JSON, f.GENRES_JSON):
            (self.d / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / rel, self.d / rel)

    def test_a_changed_input_refuses(self):
        p = self.d / f.PERIODS_JSON
        p.write_bytes(p.read_bytes().replace(b"PB", b"PX", 1))
        with self.assertRaisesRegex(f.Refused, "is not the pinned"):
            f.build(self.d)

    def test_a_symlinked_input_refuses(self):
        p = self.d / f.GENRES_JSON
        q = self.d / "elsewhere.json"
        p.rename(q)
        p.symlink_to(q)
        with self.assertRaisesRegex(f.Refused, "not a regular file"):
            f.build(self.d)

    def test_a_short_offset_list_refuses(self):
        doc = json.loads((ROOT / f.PERIODS_JSON).read_text())
        doc["g_vs_5A"]["periods"]["PB"]["g_5b"] = doc["g_vs_5A"]["periods"]["PB"]["g_5b"][:15]
        with self.assertRaisesRegex(f.Refused, "15 offsets"):
            f.period_offsets(doc)

    def test_a_missing_series_refuses(self):
        doc = json.loads((ROOT / f.GENRES_JSON).read_text())
        doc["series"] = [s for s in doc["series"] if s["name"] != "mnvtune_v1"]
        with self.assertRaisesRegex(f.Refused, "lacks one of"):
            f.residuals(doc)

    def test_the_pins_are_the_files_on_disk(self):
        for rel, want in ((f.PERIODS_JSON, f.PERIODS_SHA), (f.GENRES_JSON, f.GENRES_SHA)):
            self.assertEqual(want, hashlib.sha256((ROOT / rel).read_bytes()).hexdigest())

    def test_cli_refuses_with_exit_2(self):
        (self.d / f.PERIODS_JSON).write_text("{}")
        self.assertEqual(2, f.main(["--root", str(self.d), "--out", str(self.d / "o")]))


if __name__ == "__main__":
    unittest.main()
