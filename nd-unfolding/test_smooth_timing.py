"""Tests for smooth_timing.py (fix-study B4) at tiny row counts: the real srff_refine runs in child interpreters."""
import json
import os
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[_v] = "1"

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import smooth_timing as st  # noqa: E402

sys.path.insert(0, str(st._TWO_D))
import srff_refine  # noqa: E402


def fake_mlp_refine(draws_per_epoch=1):
    """A stand-in mlp_refine whose torch counts randperm calls: no torch needed."""
    class Refusal(Exception):
        pass

    torch = types.SimpleNamespace(randperm=lambda n, **kw: list(range(n)), set_num_threads=lambda t: None,
                                  get_num_threads=lambda: 1, __version__="fake")
    mod = types.SimpleNamespace(torch=torch, MLPRefusal=Refusal)

    def refine(feat, signed, *, epochs, **kw):
        for _ in range(epochs * draws_per_epoch):
            mod.torch.randperm(4)
        return None, None, 0.0
    mod.refine_stay_positive_mlp = refine
    return mod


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
                self.assertEqual((r["lbfgs_calls"], r["overlap_calls"], len(r["messages"])), (1, 1, 1))
                self.assertNotIn("message", r)
                self.assertTrue(r["blas_threads"]["checked"] and r["blas_threads"]["all_match"], r["blas_threads"])
                self.assertGreaterEqual(r["total_s"], r["lbfgs_s"])
                self.assertGreaterEqual(r["total_s"], r["overlap_s"])
                info = r["overlap_info"]  # SRFF-OVERLAP-1221: the decision path is recorded per row
                self.assertEqual(sorted(info), ["k", "n_rows", "overlap_path", "seed"])
                self.assertIn(info["overlap_path"], ("subsample", "full"))
                self.assertEqual((info["k"], info["seed"], info["n_rows"]),
                                 (srff_refine.OVERLAP_K, srff_refine.OVERLAP_SEED, 460))
                self.assertAlmostEqual(r["lam"], r["c"] * 460)
                self.assertGreater(r["peak_rss_mib"], 0)
            self.assertEqual(doc["overlap_paths"], [[r["D"], r["c"], r["overlap_info"]["overlap_path"]] for r in doc["rows"]])
            self.assertFalse(doc["production_counts"])
            self.assertIn("REDUCED counts (400 + 60)", doc["caveats"][0])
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
        self.assertNotIn("overlap_info", row)
        self.assertEqual(doc["overlap_paths"], [[64, 1e-3, None]])

    def test_spl_arm(self):
        with tempfile.TemporaryDirectory() as tmp:
            doc = st.run(1, Path(tmp) / "p.json", 400, 60, st.parse_grid("spl:0.01"), 5)
        row = doc["rows"][0]
        self.assertEqual((row["module"], row["D"], row["status"]), ("spl_refine", 0, "ok"))
        self.assertGreater(row["nit"], 0)
        self.assertGreater(row["overlap_s"], 0)
        self.assertEqual(row["overlap_calls"], 1)
        self.assertIn(row["overlap_info"]["overlap_path"], ("subsample", "full"))
        self.assertEqual(row["overlap_info"]["n_rows"], 460)

    def test_one_refuses_unpinned_threads(self):
        with self.assertRaises(SystemExit):
            st.one(2, 64, 1e-3, 100, 20, 5)

    def test_counts_caveat(self):
        self.assertIn("at production counts (2978984 + 310254)", st.counts_caveat(st.N_OBS, st.N_TMPL))
        for n_obs, n_tmpl in ((st.N_OBS, 60), (400, st.N_TMPL)):
            self.assertIn("REDUCED", st.counts_caveat(n_obs, n_tmpl))

    def test_blas_threads_mismatch_and_missing(self):
        self.assertFalse(st.blas_threads(7)["all_match"])
        with mock.patch.dict(sys.modules, {"threadpoolctl": None}):
            self.assertEqual(st.blas_threads(1), {"checked": False, "why": "threadpoolctl not importable"})

    def test_refused_status(self):
        def refuse(*a, **kw):
            raise srff_refine.SRFFRefusal("planted")
        for name in ("minimize", "_check_overlap"):  # one() wraps these in-process; put them back afterwards
            self.addCleanup(setattr, srff_refine, name, getattr(srff_refine, name))
        with mock.patch.object(srff_refine, "refine_stay_positive_srff", refuse):
            row = st.one(1, 64, 1e-3, 100, 20, 5)
        self.assertEqual(row["status"], "refused: planted")
        self.assertEqual(row["overlap_info"], {})  # refused before any overlap decision
        self.assertNotIn("frac_clipped", row)
        self.assertEqual(row["lbfgs_calls"], 0)

    def test_unstubbed_run_needs_overlap_info(self):
        def old_fit(feat, signed, *, mean, sd, freq, phase, lam, threads, tol, max_iter):
            raise AssertionError("must refuse before fitting")
        with mock.patch.object(srff_refine, "refine_stay_positive_srff", old_fit):
            with self.assertRaisesRegex(SystemExit, "predates SRFF-OVERLAP-1221"):
                st.one(1, 64, 1e-3, 100, 20, 5)

    def test_child_timeout_row(self):
        with tempfile.TemporaryDirectory() as tmp:  # a child that cannot finish in time is a row, not a hang
            doc = st.run(1, Path(tmp) / "t.json", 100, 20, ((64, 1e-3),), 5, child_timeout=0.001)
        self.assertEqual(doc["rows"][0]["status"], "child timeout after 0.001 s")
        self.assertEqual((doc["child_timeout_s"], doc["overlap_paths"]), (0.001, [[64, 1e-3, None]]))

    def test_child_rc_row(self):
        with tempfile.TemporaryDirectory() as tmp:  # D = -1 cannot draw frequencies: the child dies, the run goes on
            doc = st.run(1, Path(tmp) / "c.json", 100, 20, ((-1, 1e-3), (64, 1e-3)), 5)
        bad, good = doc["rows"]
        self.assertTrue(bad["status"].startswith("child rc ") and bad["status"] != "child rc 0", bad)
        self.assertIn("stderr_tail", bad)
        self.assertEqual(good["status"], "ok")

    def test_mlp_refusals(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "m.json"
            out.write_text("{}")
            with self.assertRaisesRegex(SystemExit, "refusing to overwrite"):
                st.mlp(1, 2, 8, 1, 4, 40, 8, 5, out)
            with self.assertRaisesRegex(SystemExit, "must be 2"):
                st.mlp(2, 2, 8, 1, 4, 40, 8, 5, Path(tmp) / "n.json")
            self.assertFalse((Path(tmp) / "n.json").exists())

    def test_mlp_epoch_marks(self):
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.dict(sys.modules, {"mlp_refine": fake_mlp_refine()}):
                doc = st.mlp(1, 3, 8, 1, 4, 40, 8, 5, Path(tmp) / "ok.json")
            self.assertEqual((doc["status"], doc["epoch_marks"], doc["epoch_marks_ok"]), ("ok", 3, True))
            self.assertEqual(len(doc["epoch_s"]), 2)
            self.assertIsNotNone(doc["median_epoch_s"])
            self.assertIn("REDUCED", doc["caveats"][0])
            with mock.patch.dict(sys.modules, {"mlp_refine": fake_mlp_refine(draws_per_epoch=2)}):
                doc = st.mlp(1, 3, 8, 1, 4, 40, 8, 5, Path(tmp) / "two.json")
            self.assertEqual((doc["epoch_marks"], doc["epoch_marks_ok"]), (6, False))
            self.assertEqual((doc["epoch_s"], doc["median_epoch_s"], doc["tail_s"], doc["eval_s_est"]),
                             ([], None, None, None))

    def test_synthetic_counts_and_signs(self):
        feat, signed, tmpl = st.synthetic(50, 7, 3)
        self.assertEqual((feat.shape, signed.shape, tmpl.shape), ((57, 5), (57,), (7, 5)))
        self.assertTrue((signed[:50] == 1).all() and (signed[50:] < 0).all())
        self.assertEqual(st.parse_grid("64:0.001,spl:0.01"), ((64, 0.001), (0, 0.01)))


if __name__ == "__main__":
    unittest.main()
