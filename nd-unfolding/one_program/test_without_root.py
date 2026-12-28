"""Run with python3 -B /path/to/test_without_root.py from any directory."""
import hashlib
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

ND = Path(__file__).resolve().parents[1]
REPO = ND.parent
DRIVER = REPO / "2d-unfolding/unfold_2d_omnifold_unbinned.py"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class TreeStandIn:
    """Weighted class fractions in two regions, with the LightGBM interface."""

    def __init__(self, **params):
        self.params = params

    def set_params(self, **params):
        self.params.update(params)
        return self

    def get_params(self):
        return {**self.params, "stand_in": True}

    def fit(self, feat, labels, sample_weight=None):
        if sample_weight is None:  # regressor fit
            return self
        self.fractions = []
        for region in (feat[:, 0] < 0.5, feat[:, 0] >= 0.5):
            w = sample_weight[region]
            self.fractions.append(w[labels[region] == 1].sum() / w.sum() if w.sum() else 0.5)
        return self

    def predict_proba(self, feat):
        p = np.where(feat[:, 0] < 0.5, *self.fractions)
        return np.column_stack((1 - p, p))

    def predict(self, feat):
        return np.ones(len(feat))


def tables(folder):
    events, background = folder / "central.npz", folder / "background.npz"
    edges = [np.array([0., 0.5, 1.]), np.array([1.5, 2., 3.])]
    gen = np.array([[0.125, 1.75], [0.375, 1.75], [0.25, 2.5],
                    [0.625, 1.75], [0.75, 2.5], [0.875, 2.5]], dtype=np.float32)
    reco = gen[[0, 2, 1, 4, 3, 5]]
    w = np.arange(1., 7.) / 4
    np.savez(events, MCgen=gen, MCreco=reco, measured=reco[[0, 1, 2, 3, 5, 1, 5]],
             w_truth=w, w_reco=w, pass_truth=np.ones(len(w), bool),
             pass_reco=np.array([True, True, True, True, True, False]),
             measured_weights=np.ones(7), denom_nd=np.histogramdd(gen, bins=edges, weights=w)[0],
             flux=np.array([0.5, 0.25]), data_pot=8., n_nucleons=16., nedges=2,
             edges_0=edges[0], edges_1=edges[1])
    bkg_reco, bkg_w = reco[[1, 4, 5]], np.array([0.125, 0.25, 0.5])
    np.savez(background, bkg_reco=bkg_reco, bkg_w=bkg_w,
             bkg_nd=np.histogramdd(bkg_reco, bins=edges, weights=bkg_w)[0],
             meta=json.dumps({"npz_sha256": sha(events)}))
    return events, background


def run_numerics(folder, *, nd=ND, root_module='raise ImportError("ROOT is unavailable in this test")\n'):
    events, background = tables(folder)
    (folder / "ROOT.py").write_text(root_module)
    (folder / "lightgbm.py").write_text(
        "from test_without_root import TreeStandIn as LGBMClassifier, TreeStandIn as LGBMRegressor\n"
    )
    env = dict(os.environ, PYTHONPATH=os.pathsep.join((str(folder), str(Path(__file__).resolve().parent))),
               OPENBLAS_NUM_THREADS="2", OMP_NUM_THREADS="2", OMP_THREAD_LIMIT="2")
    result = subprocess.run(
        [sys.executable, "-B", str(nd / "s5p_numerics.py"),
         "--npz", str(events), "--bkg", str(background),
         "--expect-npz-sha256", sha(events), "--expect-bkg-sha256", sha(background),
         "--iters", "5", "--threads", "2", "--config", "R", "--construction", "data",
         "--pairs=-:-", "--tag", "data", "--out", str(folder / "out")],
        cwd=folder, env=env, capture_output=True, text=True, timeout=30,
    )
    return result, folder / "out/data_b-_j-.npz"


class WithoutRoot(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.work = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.work.cleanup)
        path_patch = patch.object(sys, "path", [str(ND), *sys.path])
        path_patch.start()
        cls.addClassCleanup(path_patch.stop)

    def product(self):
        with tempfile.TemporaryDirectory(dir=self.work.name) as folder:
            result, product = run_numerics(Path(folder))
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertEqual(list(product.parent.iterdir()), [product])
            with np.load(product, allow_pickle=False) as z:
                return dict(z)

    def test_full_cli_without_root(self):
        z = self.product()
        self.assertEqual(set(z), {"xsec_flat", "shape", "meta"})
        self.assertEqual(z["shape"].tolist(), [2, 2])
        self.assertTrue(np.all(np.isfinite(z["xsec_flat"]) & (z["xsec_flat"] > 0)))
        meta = json.loads(str(z["meta"]))
        self.assertEqual(meta["schema"], "s5p-numerics/1")
        self.assertEqual((meta["config"], meta["construction"], meta["iters"], meta["threads"]), ("R", "data", 5, 2))
        self.assertEqual(meta["refinement"]["n_template_rows"], 3)

    def test_legacy_product_bits(self):
        # Captured from the pre-extraction CLI on tables() with the same tree stand-in.
        old = np.array([float.fromhex(x) for x in (
            "0x1.2ebc000000001p+10", "0x1.2ebc000000001p+9",
            "0x1.387fffffffffep+10", "0x1.adafffffffffep+10",
        )])
        xs = self.product()["xsec_flat"]
        self.assertEqual((xs.shape, xs.dtype, xs.tobytes()), (old.shape, old.dtype, old.tobytes()))

    def test_root_driver_keeps_bins_and_refinement(self):
        from one_program import without_root

        batch = []
        root_stub = types.SimpleNamespace(gROOT=types.SimpleNamespace(SetBatch=batch.append))
        spec = importlib.util.spec_from_file_location("root_driver", DRIVER)
        driver = importlib.util.module_from_spec(spec)
        with patch.dict(sys.modules, {"ROOT": root_stub}):
            spec.loader.exec_module(driver)
        self.assertEqual(batch, [True])
        for actual, shared, old in (
            (driver.PT_EDGES, without_root.PT_EDGES,
             [0, 0.07, 0.15, 0.25, 0.33, 0.40, 0.47, 0.55, 0.70, 0.85, 1.00, 1.25, 1.50, 2.50, 4.50]),
            (driver.PZ_EDGES, without_root.PZ_EDGES,
             [1.5, 2.0, 2.5, 3.0, 3.5, 4.0, 4.5, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 15.0, 20.0, 40.0, 60.0]),
        ):
            self.assertIs(actual, shared)
            self.assertEqual(np.asarray(actual).tobytes(), np.asarray(old).tobytes())
        with patch.object(driver, "_make_bkg_classifier", return_value=TreeStandIn()) as factory:
            weights, g, clipped = driver.refine_stay_positive([0.25, 0.75], [-1., 2.])
        factory.assert_called_once_with("exact", None, "cpu")
        self.assertEqual(g.tobytes(), np.array([1e-6, 1.0 - 1e-6]).tobytes())
        self.assertEqual(weights.tobytes(), np.array([0., 1.9999959999999999]).tobytes())
        self.assertEqual(clipped, 0.5)

    def test_actual_refinement_classifier_is_checked(self):
        import s5n_pseudo
        from one_program import without_root

        class WrongThreads(TreeStandIn):
            def __init__(self, **params):
                super().__init__(**{**params, "num_threads": 3})

        feat, signed = np.array([[0.25], [0.75]]), np.array([-1., 2.])
        original = without_root._make_bkg_classifier
        with patch.dict(sys.modules, {"lightgbm": types.SimpleNamespace(LGBMClassifier=TreeStandIn)}):
            _, record = s5n_pseudo.refine(feat, signed, 42, 2)
        params = record["classifier_params"]
        self.assertEqual((params["stand_in"], params["num_threads"], params["random_state"]), (True, 2, 45))
        with patch.dict(sys.modules, {"lightgbm": types.SimpleNamespace(LGBMClassifier=WrongThreads)}):
            with self.assertRaisesRegex(RuntimeError, "num_threads=3, wanted 2"):
                s5n_pseudo.refine(feat, signed, 42, 2)
        self.assertIs(without_root._make_bkg_classifier, original)

    def test_product_code_checksums(self):
        recorded = json.loads(str(self.product()["meta"]))["code_sha256"]
        paths = [ND / name for name in (
            "s5p_numerics.py", "s5n_pseudo.py", "s5c_pseudo.py", "s5c_unfold.py",
            "omnifold_nn_core.py", "xsec_nd.py", "s5e_candidate.py", "s5e_deform.py",
            "s5e_trace.py", "one_program/without_root.py",
        )]
        self.assertEqual({k: v for k, v in recorded.items() if k.endswith(".py")},
                         {path.name: sha(path) for path in paths})

    def test_reader_accepts_new_code_record(self):
        with patch.object(sys, "path", [str(ND / "ensemble"), *sys.path]):
            import ensemble_data

        meta = json.loads(str(self.product()["meta"]))
        pins = ensemble_data.code_pins(meta, REPO, "s5p_numerics")
        self.assertIn(ND / "one_program/without_root.py", pins)
        ensemble_data.verify_pins({path: pin for path, pin in pins.items() if path.name != "s5p_stage1_inspect.py"})
        with self.assertRaisesRegex(ensemble_data.Stop, "all required producer modules"):
            ensemble_data.code_pins({"code_sha256": {k: v for k, v in meta["code_sha256"].items() if k != "without_root.py"}},
                                    REPO, "s5p_numerics")

    def test_reader_accepts_legacy_code_record(self):
        with patch.object(sys, "path", [str(ND / "ensemble"), *sys.path]):
            import ensemble_data

        with tempfile.TemporaryDirectory(dir=self.work.name) as folder:
            old = Path(folder)
            paths = [old / "nd-unfolding" / name for name in (
                "s5p_numerics.py", "s5e_trace.py", "s5c_unfold.py", "omnifold_nn_core.py", "xsec_nd.py",
            )] + [old / "2d-unfolding" / DRIVER.name]
            for path in paths:
                path.parent.mkdir(exist_ok=True)
                path.write_text(f"# old bytes of {path.name}\n")
            inspect = old / "nd-unfolding/s5p_stage1_inspect.py"
            inspect.write_bytes((ND / inspect.name).read_bytes())
            meta = {"code_sha256": {path.name: sha(path) for path in paths}}
            pins = ensemble_data.code_pins(meta, old, "s5p_numerics")
            self.assertEqual(pins, {path: sha(path) for path in [*paths, inspect]})
            ensemble_data.verify_pins(pins)
            paths[-1].write_text("# a different 2D driver\n")
            with self.assertRaisesRegex(ensemble_data.Stop, "differs from its SHA-256 pin"):
                ensemble_data.verify_pins(pins)


if __name__ == "__main__":
    unittest.main()
