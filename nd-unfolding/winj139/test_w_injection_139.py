"""Tests of w_injection_139.py on made-up events. No event file is opened, and no fit of the real test is made.

LightGBM is replaced by a small model whose result depends on its seed and on the order of the rows, so a wrong seed or a row dropped too late shows."""
import contextlib
import importlib
import io
import json
import os
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import w_injection_139 as M  # noqa: E402

FITS = []


class Small:
    """Weighted means in bins of W; the bin edges come from a sample of row numbers that the seed picks, as LightGBM's do."""

    def __init__(self, **kw):
        self.kw = kw

    def set_params(self, **kw):
        self.kw |= kw

    def get_params(self, deep=True):
        return dict(self.kw)

    def fit(self, X, y, sample_weight=None):
        FITS.append((type(self).__name__, dict(self.kw), len(y)))
        w = np.ones(len(y)) if sample_weight is None else np.asarray(sample_weight, float)
        pick = np.random.default_rng(self.kw["random_state"]).choice(len(y), 300)
        self.e = np.unique(np.quantile(X[pick, 4], np.linspace(0, 1, 13)[1:-1]))
        b, n = np.searchsorted(self.e, X[:, 4]), len(self.e) + 1
        self.m = np.bincount(b, w * y, n) / np.maximum(np.bincount(b, w, n), 1e-300)

    def predict(self, X):
        return self.m[np.searchsorted(self.e, X[:, 4])]

    def predict_proba(self, X):
        return np.stack([1 - self.predict(X), self.predict(X)], 1)


class C(Small):
    pass


class R(Small):
    pass


LGBM = {"lightgbm": types.SimpleNamespace(LGBMClassifier=C, LGBMRegressor=R, __version__="made up")}


def events(seed, n=6000):
    r = np.random.default_rng(seed)
    gen = np.stack([r.uniform(0, 4.8, n), r.uniform(1.2, 62, n), r.exponential(0.6, n), r.exponential(1.0, n), 0.94 + r.exponential(0.5, n)], 1).astype("f4")
    gen[:40, 4] = np.repeat(np.array(M.EDGES[4][1:-1] + [100.0, 100.5, 0.0], "f4"), 5)   # on the edges, and above the last
    reco = (gen * r.normal(1, 0.08, gen.shape)).astype("f4")
    gen[50:60, 3], gen[60:65, 4] = M.NO_VALUE, M.NO_VALUE
    pr = r.random(n) < 0.7
    reco[~pr] = -9999
    w = r.uniform(0.5, 1.5, n)
    return {"MCgen": gen, "MCreco": reco, "pass_reco": pr, "pass_truth": np.ones(n, bool), "w_reco": w * r.uniform(0.9, 1.1, n), "w_truth": w,
            "measured": np.array([{"data": 1}], dtype=object)}                  # can't be read without pickle: opening it would stop the program


class Case(unittest.TestCase):
    def setUp(self):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.d, FITS[:] = Path(td.name), []
        self.a, self.b, self.out = self.d / "a.npz", self.d / "b.npz", self.d / "out"
        self.ev = events(1)
        np.savez(self.a, **self.ev)
        np.savez(self.b, **(self.ev | {"MCgen": np.where([0, 0, 1, 0, 0], self.ev["MCgen"] * 0.97, self.ev["MCgen"]).astype("f4")}))   # another true E_avail
        for p in (mock.patch.dict(sys.modules, LGBM), mock.patch.object(M, "THREADS", 1), mock.patch.object(M, "SHA", {"135": M.file_sha(self.a), "139.57": M.file_sha(self.b)})):
            p.start()
            self.addCleanup(p.stop)
        keep, W = np.all(self.ev["MCgen"][:, 3:5] != -9999, axis=1), self.ev["MCgen"][:, 4].astype(float)
        self.keep, self.f = keep, 1 + 0.3 * np.exp(-((W - 1.23) / 0.15) ** 2)
        nom, ref = (self.by_numpy(self.ev["MCgen"][keep], w[keep]).sum(axis=0) for w in (self.ev["w_truth"], self.ev["w_truth"] * self.f))
        dev = ref / nom - 1
        big = np.abs(dev) > np.sqrt(np.mean(dev ** 2))
        with mock.patch.object(M, "SEEDS", (42,)):
            ratio = M.Sample(self.a).unfold(42)["ratio"]
        FITS[:] = []
        self.control = {"rows": int(keep.sum()), "pseudo_data_rows": int(self.ev["pass_reco"][keep].sum()), "mean_factor": round(float(self.f[keep].mean()), 4),
                        "feature": round(float(np.sqrt(np.mean(dev[big] ** 2))), 6), "feature_bins": np.flatnonzero(big).tolist(), "ratio": round(ratio, 4), "within": 0.010}
        p = mock.patch.object(M, "CONTROL", self.control)
        p.start()
        self.addCleanup(p.stop)

    @staticmethod
    def by_numpy(gen, w):
        """The 7 x 6 sums by another routine."""
        return np.histogramdd(gen.astype(float), bins=[np.array(e, float) for e in M.EDGES], weights=w)[0].sum(axis=(0, 1, 3))

    def go(self, *more):
        with contextlib.redirect_stdout(io.StringIO()) as said:
            rc = M.main(["--npz135", str(self.a), "--npz139", str(self.b), "--out", str(self.out), *more])
        return rc, said.getvalue()

    def read(self, name):
        return json.loads((self.out / name).read_text())


class Pieces(Case):
    def test_the_old_job_gives_the_same_weights(self):
        """The old driver's own function, called as the driver called it, against the program."""
        sys.path.insert(0, str(M.REPO / "unbinned_unfolding/python"))
        root = {} if importlib.util.find_spec("ROOT") else {"ROOT": mock.MagicMock()}
        with mock.patch.dict(sys.modules, root), contextlib.redirect_stdout(io.StringIO()):
            old = importlib.import_module("omnifold").OmniFold_helper_functions
            k = self.keep
            gen, reco, pr, wr, wt, f = (x[k] for x in (self.ev["MCgen"], self.ev["MCreco"], self.ev["pass_reco"], self.ev["w_reco"], self.ev["w_truth"], self.f))
            _, push = old.omnifold(gen, reco, reco[pr], pr, np.ones(k.sum(), bool), np.ones(pr.sum(), bool), 5, MCgen_weights=wt, MCreco_weights=wr, measured_weights=wr[pr] * f[pr],
                                   classifier1_params={"random_state": 52}, classifier2_params={"random_state": 53}, regressor_params={"random_state": 54}, parameter_format="dict", estimator="lgbm", device="cpu")
        theirs, FITS[:] = [(n, kw["random_state"], rows) for n, kw, rows in FITS], []
        got = M.Sample(self.a).unfold(52)
        self.assertEqual([(n, kw["random_state"], rows) for n, kw, rows in FITS], theirs)
        self.assertEqual(theirs[:3], [("C", 52, theirs[0][2]), ("R", 54, theirs[1][2]), ("C", 53, theirs[2][2])])
        u, r, n = (self.by_numpy(gen, w) for w in (push * wt, wt * f, wt))
        np.testing.assert_allclose(got["unfolded_over_reference_W"], u.sum(0) / r.sum(0), rtol=1e-12)
        for mine, want in zip(np.ravel(np.array(got["unfolded_over_reference_eavail_W"], float)), np.ravel(np.where(r > 0, u / np.where(r > 0, r, 1), np.nan))):
            np.testing.assert_allclose(mine, want, rtol=1e-12)
        dev, big = r.sum(0) / n.sum(0) - 1, self.control["feature_bins"]
        self.assertAlmostEqual(got["ratio"], np.sqrt(np.mean((u.sum(0) / r.sum(0) - 1)[big] ** 2)) / np.sqrt(np.mean(dev[big] ** 2)), places=12)
        self.assertGreater(got["ratio"], 0)

    def test_the_seed_matters_here(self):
        self.assertNotEqual(M.Sample(self.a).unfold(42)["ratio"], M.Sample(self.a).unfold(52)["ratio"])

    def test_the_fits_are_the_declared_ones(self):
        M.Sample(self.a).unfold(42)
        self.assertEqual(len(FITS), 15)
        self.assertEqual({(n, json.dumps(kw, sort_keys=True)) for n, kw, _ in FITS},
                         {(n, json.dumps({"n_estimators": 100, "num_leaves": 8, "learning_rate": 0.1, "verbose": -1, "random_state": s, "n_jobs": 1}, sort_keys=True)) for n, s in (("C", 42), ("C", 43), ("R", 44))})
        real = M.core.make_estimators
        with mock.patch.object(M, "SETTINGS", M.SETTINGS | {"num_leaves": 31}), self.assertRaisesRegex(M.Stop, "declared settings"):
            M.Sample(self.a).unfold(42)
        self.assertIs(M.core.make_estimators, real)

    def test_the_bins_are_numpys(self):
        s = M.Sample(self.a)
        np.testing.assert_allclose(s.spectrum(s.w_truth), self.by_numpy(self.ev["MCgen"][self.keep], self.ev["w_truth"][self.keep]), rtol=1e-12)

    def test_the_edges_are_the_drivers(self):
        """Against the numbers that the old job's log printed."""
        log = (M.REPO / "docs/orchestration/state/wclosure-5d-20261012/closure_5d_Wbump_c1p23.log.txt").read_text()
        rows = [line.split("bins ")[1] for line in log.splitlines() if line.startswith("[INFO]   ") and " bins [" in line]
        self.assertEqual([json.loads(r) for r in rows], [list(e) for e in M.EDGES])

    def test_the_declared_numbers(self):
        """The control's numbers are the old job's own."""
        old = json.loads((M.REPO / "docs/orchestration/state/wclosure-5d-20261012/closure_5d_w_bottom_line.json").read_text())
        real = importlib.util.module_from_spec(spec := importlib.util.spec_from_file_location("fresh", M.__file__))
        spec.loader.exec_module(real)
        c = real.CONTROL
        self.assertEqual((c["mean_factor"], c["feature"], c["feature_bins"], c["ratio"], c["within"]),
                         (old["positive_control"]["injected_mean_factor"], round(old["primary_bottom_line"]["injected"], 6), old["primary_feature_bins"], round(old["primary_bottom_line"]["ratio"], 4), 0.01))
        self.assertEqual((real.SEEDS, real.THREADS, real.ITERATIONS, real.LIMIT, real.MEAN_FACTOR_MIN), ((42, 52, 62, 72, 82), 52, 5, 0.2, 1.01))


class Whole(Case):
    def test_a_whole_run(self):
        rc, said = self.go()
        self.assertEqual(rc, 0, said)
        c, r = self.read("control_135.json"), self.read("result_139.json")
        self.assertTrue(c["pass"])
        self.assertLess(abs(c["difference"]), 1e-4)
        self.assertEqual([f["seed"] for f in r["fits"]], [42, 52, 62, 72, 82])
        ratios = [f["ratio"] for f in r["fits"]]
        self.assertEqual((r["smallest_ratio"], r["largest_ratio"]), (min(ratios), max(ratios)))
        for x in (c["fit"]["ratio"], *ratios):
            self.assertIn(f"{x:.4f}", said)
        self.assertIn(f"difference {c['difference']:+.4f}", said)
        self.assertEqual(sorted(p.name for p in self.out.iterdir()), ["control_135.json"] + [f"fit_139_s{s}.json" for s in (42, 52, 62, 72, 82)] + ["result_139.json"])
        self.assertEqual(r["untrained"]["mean_factor"], c["untrained"]["mean_factor"])    # W and the weights are the same in both files
        FITS[:] = []
        self.assertEqual((self.go()[0], FITS), (3, []))                          # never into the same folder, and no fit is made again

    def test_no_access_time_moves(self):
        for quiet in (True, False):                                              # without it they do move, so the check can fail
            for p in (self.a, self.b):
                os.utime(p, ns=(10 ** 18, p.stat().st_mtime_ns))
            self.out = self.d / f"quiet-{quiet}"
            undo = M.noatime139.install() if quiet else lambda: None
            try:
                self.assertEqual(self.go()[0], 0)
            finally:
                undo()
            self.assertEqual([p.stat().st_atime_ns == 10 ** 18 for p in (self.a, self.b)], [quiet] * 2)
        self.assertRegex(Path(M.__file__).read_text(), r'\nif __name__ == "__main__":\n    noatime139\.install\(\) .*\n    raise SystemExit\(main\(\)\)\n\Z')

    def test_a_failed_control_stops_before_139(self):
        for n, (key, value) in enumerate({"rows": 1, "pseudo_data_rows": 1, "mean_factor": 1.0, "feature": self.control["feature"] + 1e-6, "feature_bins": [3], "ratio": self.control["ratio"] + 0.0111}.items()):
            FITS[:], self.out = [], self.d / f"o{n}"
            opened, real = [], M.Sample
            with self.subTest(key), mock.patch.object(M, "CONTROL", self.control | {key: value}), mock.patch.object(M, "Sample", side_effect=lambda p: (opened.append(p), real(p))[1]):
                rc, said = self.go()
                self.assertEqual((rc, opened, len(FITS)), (3, [self.a], 15 if key == "ratio" else 0), said)
                self.assertRegex(said, "the control failed, so nothing runs at 139.57 MeV; to the director: " + ("the ratio" if key == "ratio" else key))
                self.assertEqual([p.name for p in self.out.iterdir()], ["control_135.json"])
                self.assertFalse(self.read("control_135.json")["pass"])
                self.assertEqual("difference" in said, key == "ratio")

    def test_a_row_without_a_true_event_stops_the_control(self):
        i = np.flatnonzero(self.keep & ~self.ev["pass_reco"])[0]
        self.ev["pass_truth"][i] = False
        np.savez(self.a, **self.ev)
        with mock.patch.object(M, "SHA", M.SHA | {"135": M.file_sha(self.a)}):
            u = M.Sample(self.a).untrained()
        self.assertEqual((u["rows"], u["rows_with_truth"]), (self.control["rows"], self.control["rows"] - 1))
        same = {k: self.control[k] for k in ("rows", "pseudo_data_rows", "feature_bins", "mean_factor", "feature")}
        self.assertEqual(M.untrained_wrong(u | same), ["rows without a true event"])
        self.assertEqual(M.untrained_wrong(u | same | {"rows_with_truth": u["rows"]}), [])

    def test_the_controls_limit(self):
        for n, (ratio, ok) in enumerate(((0.1700, True), (0.1898, True), (0.1698, False), (0.1900, False))):
            self.out = self.d / f"l{n}"
            with self.subTest(ratio), mock.patch.object(M, "CONTROL", self.control | {"ratio": 0.1799}), mock.patch.object(M.Sample, "unfold", lambda s, seed: {"ratio": ratio}):
                self.assertEqual(self.go()[0], 0 if ok else 3)

    def test_only_seed_42_decides(self):
        for n, (first, rest, word) in enumerate(((0.19, 0.5, "meets"), (0.2, 0.1, "misses"), (0.21, 0.1, "misses"))):
            self.out, calls = self.d / f"r{n}", []

            def unfold(s, seed):
                calls.append(seed)
                return {"ratio": self.control["ratio"] if len(calls) == 1 else first if seed == 42 else rest}
            with self.subTest(first), mock.patch.object(M.Sample, "unfold", unfold):
                rc, said = self.go()
                self.assertEqual((rc, self.read("result_139.json")["outcome"], calls), (0, f"{word} its criterion", [42, 42, 52, 62, 72, 82]))
                self.assertIn(f"W {word} its criterion: residual {first:.4f}", said)

    def test_no_injection_is_invalid(self):
        with mock.patch.object(M, "MEAN_FACTOR_MIN", 1.5):
            rc, said = self.go()
        self.assertEqual((rc, len(FITS)), (3, 15))
        self.assertIn("the test is invalid", said)
        self.assertTrue(self.read("result_139.json")["outcome"].startswith("invalid"))

    def test_wrong_files_or_too_few_cpus(self):
        for change in ({"135": "0" * 64}, {"139.57": "0" * 64}):
            with mock.patch.object(M, "SHA", M.SHA | change):
                rc, said = self.go()
            self.assertEqual((rc, self.out.exists(), FITS), (3, False, []))
            self.assertIn("sha256", said)
        with mock.patch.object(M, "THREADS", 10 ** 6):
            self.assertIn("fewer than", self.go()[1])
        self.assertFalse(self.out.exists())


if __name__ == "__main__":
    unittest.main()
