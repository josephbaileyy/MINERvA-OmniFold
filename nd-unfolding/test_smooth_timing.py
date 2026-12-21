"""Tests for smooth_timing.py (fix-study B4) at tiny row counts: the real srff_refine runs in child interpreters."""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[_v] = "1"

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import smooth_timing as st  # noqa: E402


class TimingTest(unittest.TestCase):
    def test_run_two_configs(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "t.json"
            doc = st.run(1, out, 400, 60, ((64, 1e-3), (128, 1e-2)), 5)
            self.assertEqual(json.loads(out.read_text()), doc)
            self.assertTrue(doc["synthetic_rows"])
            self.assertEqual((doc["n_obs"], doc["n_tmpl"], doc["threads"], doc["seed"]), (400, 60, 1, 1042))
            self.assertEqual([(r["D"], r["c"]) for r in doc["rows"]], [(64, 1e-3), (128, 1e-2)])
            for r in doc["rows"]:
                self.assertEqual(r["status"], "ok", r)
                self.assertGreater(r["nit"], 0)
                self.assertGreaterEqual(r["total_s"], r["lbfgs_s"])
                self.assertGreaterEqual(r["total_s"], r["overlap_s"])
                self.assertAlmostEqual(r["lam"], r["c"] * 460)
                self.assertGreater(r["peak_rss_mib"], 0)
            with self.assertRaises(SystemExit):
                st.run(1, out, 400, 60, ((64, 1e-3),), 5)

    def test_stub_overlap_is_recorded(self):
        with tempfile.TemporaryDirectory() as tmp:
            doc = st.run(1, Path(tmp) / "s.json", 400, 60, ((64, 1e-3),), 5, stub_overlap=True)
        row = doc["rows"][0]
        self.assertTrue(doc["overlap_stubbed"])
        self.assertIn("stubbed", doc["caveats"][-1])
        self.assertEqual((row["status"], row["overlap"]), ("ok", "stubbed (not solved)"))
        self.assertNotIn("overlap_s", row)

    def test_spl_arm(self):
        with tempfile.TemporaryDirectory() as tmp:
            doc = st.run(1, Path(tmp) / "p.json", 400, 60, st.parse_grid("spl:0.01"), 5)
        row = doc["rows"][0]
        self.assertEqual((row["module"], row["D"], row["status"]), ("spl_refine", 0, "ok"))
        self.assertGreater(row["nit"], 0)
        self.assertGreater(row["overlap_s"], 0)

    def test_one_refuses_unpinned_threads(self):
        with self.assertRaises(SystemExit):
            st.one(2, 64, 1e-3, 100, 20, 5)

    def test_synthetic_counts_and_signs(self):
        feat, signed, tmpl = st.synthetic(50, 7, 3)
        self.assertEqual((feat.shape, signed.shape, tmpl.shape), ((57, 5), (57,), (7, 5)))
        self.assertTrue((signed[:50] == 1).all() and (signed[50:] < 0).all())
        self.assertEqual(st.parse_grid("64:0.001,spl:0.01"), ((64, 0.001), (0, 0.01)))


if __name__ == "__main__":
    unittest.main()
