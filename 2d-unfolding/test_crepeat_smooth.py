"""CPU repeat harness tests. Run this file with python -I."""

import hashlib
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.dont_write_bytecode = True
THREADS = {"OMP_NUM_THREADS": "1", "MKL_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1"}
os.environ.update(THREADS)

import numpy as np

import crepeat_smooth as smooth


FROZEN_SHA256 = {
    "crepeat_det.py": "e1dd92662add4a40792dfdc33c12988ed31bb55e6220c38ec6ab08762be22f6b",
    "srff_refine.py": "d9694c01e26ac2442f07a99aa8fbde41f30c5a9fbc50ba8e643b6dfa3e8cbed4",
    "spl_refine.py": "f570fd4c4562fa728416f640ae3a383c1c887bf8549e0126ce4077fd81496dc6",
    "mlp_refine.py": "12b0a529adf87232ad26d226b84c205ddc28dcd8c229bb7ea5ae14ae9ba32e3a",
}
SOLVER_SPEC = {"lam": 0.5, "threads": 1, "tol": 1e-10, "max_iter": 500}
MLP_SPEC = {
    "n_hidden": 2, "width": 32, "lr": 0.01, "betas": [0.9, 0.999], "eps": 1e-8,
    "weight_decay": 0.0, "epochs": 2, "batch_size": 8, "seed": 11, "device": "cpu",
}
SCRIPT = HERE / "crepeat_smooth.py"
BROKEN_TORCH_WORKER = """
import builtins
import runpy
import sys

original_import = builtins.__import__

def broken_import(name, *args, **kwargs):
    if name == "torch" or name.startswith("torch."):
        raise AttributeError("fixture torch import failure")
    return original_import(name, *args, **kwargs)

builtins.__import__ = broken_import
sys.argv = sys.argv[1:]
runpy.run_path(sys.argv[0], run_name="__main__")
"""


def _cli(*args, env=None, bootstrap=()):
    return subprocess.run(
        [sys.executable, "-I", "-B", *bootstrap, str(SCRIPT), *map(str, args)],
        env=env, capture_output=True, text=True, timeout=120,
    )


class TestSmoothRepeat(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temporary = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temporary.cleanup)
        cls.work = Path(temporary.name)
        x = np.linspace(0.0, 1.0, 20)
        grid = np.column_stack((x, np.sin(3 * x)))
        # Coincident class coordinates certify overlap. Their total weight
        # ratio varies with x, so a fit can respond to the Fourier frequencies.
        feat = np.repeat(grid, 2, axis=0)
        signed_w = np.column_stack((2 + x, -np.ones_like(x))).ravel()
        rng = np.random.default_rng(82)
        cls.inputs = {
            "feat": feat,
            "signed_w": signed_w,
            "mean": feat.mean(axis=0),
            "sd": feat.std(axis=0),
            "freq": rng.standard_normal((12, feat.shape[1])),
            "phase": rng.uniform(0, 2 * np.pi, 12),
            "axis_knots": np.quantile(feat, np.linspace(0, 1, 8), axis=0),
            "pair_knots": np.quantile(feat, np.linspace(0, 1, 4), axis=0),
        }
        cls.npz = cls.work / "fit.npz"
        np.savez(cls.npz, **cls.inputs)
        cls.spec_path = cls.write_json("solver.json", SOLVER_SPEC)
        cls.first, cls.second = (cls.work / f"c2-{i}.json" for i in range(2))
        for receipt in (cls.first, cls.second):
            proc = cls.run_fit("C2", receipt)
            if proc.returncode != 0:
                raise AssertionError(f"C2 fixture failed: {proc.stdout}{proc.stderr}")

    @classmethod
    def write_json(cls, name, value):
        path = cls.work / name
        path.write_text(json.dumps(value), encoding="utf-8")
        return path

    @classmethod
    def run_fit(cls, candidate, receipt, *, spec=None, npz=None, env=None, broken_torch=False):
        command = "--worker" if broken_torch else "run"
        bootstrap = ("-c", BROKEN_TORCH_WORKER) if broken_torch else ()
        return _cli(
            command, "--candidate", candidate, "--npz", npz or cls.npz,
            "--spec", spec or cls.spec_path, "--out", receipt, env=env, bootstrap=bootstrap,
        )

    @staticmethod
    def read(path):
        return json.loads(path.read_bytes())

    def assert_run_ok(self, proc):
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)

    def assert_comparison(self, first, second, code, expected, mode=None):
        options = ("--mode", mode) if mode is not None else ()
        proc = _cli("compare", first, second, *options)
        self.assertEqual(proc.returncode, code, proc.stdout + proc.stderr)
        self.assertIn(expected, proc.stdout + proc.stderr)
        return proc

    def test_c2_fresh_workers_equal_and_pin_sources(self):
        self.assert_comparison(self.first, self.second, 0, "EQUAL")
        a, b = self.read(self.first), self.read(self.second)
        self.assertEqual(a["origin"]["hostname"], socket.gethostname())
        self.assertNotEqual(a["origin"]["pid"], b["origin"]["pid"])
        self.assertEqual(a["module_sha256"], FROZEN_SHA256["srff_refine.py"])
        self.assertEqual(a["spec_sha256"], hashlib.sha256(self.spec_path.read_bytes()).hexdigest())
        self.assertEqual(a["npz_sha256"], hashlib.sha256(self.npz.read_bytes()).hexdigest())
        self.assertEqual(a["overlap_info"]["n_rows"], 40)

    def test_c3p_fresh_workers_equal(self):
        first, second = (self.work / f"spl-{i}.json" for i in range(2))
        for receipt in (first, second):
            self.assert_run_ok(self.run_fit("C3P", receipt))
        self.assert_comparison(first, second, 0, "EQUAL", "fresh-process")
        self.assertEqual(self.read(first)["module_sha256"], FROZEN_SHA256["spl_refine.py"])
        self.assertEqual(self.read(first)["overlap_info"]["n_rows"], 40)

    def test_c4_cpu_fresh_workers_equal(self):
        try:
            import torch
        except BaseException as exc:
            self.skipTest(f"torch import failed ({type(exc).__name__}: {exc})")
        spec = self.write_json("mlp.json", MLP_SPEC)
        first, second = (self.work / f"mlp-{i}.json" for i in range(2))
        for receipt in (first, second):
            self.assert_run_ok(self.run_fit("C4", receipt, spec=spec))
        self.assert_comparison(first, second, 0, "EQUAL", "fresh-process")
        a = self.read(first)
        self.assertEqual(a["module_sha256"], FROZEN_SHA256["mlp_refine.py"])
        self.assertEqual(a["fingerprint"]["torch_version"], str(torch.__version__))
        self.assertTrue(a["fingerprint"]["deterministic_algorithms"])

    def test_flipped_output_byte_names_array(self):
        from srff_refine import refine_stay_positive_srff

        _, g, _ = refine_stay_positive_srff(**self.inputs_for_c2(), **SOLVER_SPEC)
        raw = bytearray(g.tobytes())
        changed = self.read(self.second)
        self.assertEqual(changed["arrays"]["g"]["sha256"], hashlib.sha256(raw).hexdigest())
        raw[0] ^= 1
        changed["arrays"]["g"]["sha256"] = hashlib.sha256(raw).hexdigest()
        self.assert_comparison(self.first, self.write_json("flipped.json", changed), 1, "g.sha256")

    def inputs_for_c2(self):
        keys = ("feat", "signed_w", "mean", "sd", "freq", "phase")
        return {name: self.inputs[name] for name in keys}

    def test_changed_thread_env_names_key(self):
        spec = self.write_json("two-threads.json", dict(SOLVER_SPEC, threads=2))
        env = dict(os.environ, **{name: "2" for name in THREADS})
        receipt = self.work / "thread-change.json"
        self.assert_run_ok(self.run_fit("C2", receipt, spec=spec, env=env))
        proc = self.assert_comparison(self.first, receipt, 1, "DIFFERENT")
        for thread_key in THREADS:
            self.assertIn(f"fingerprint.{thread_key}", proc.stdout)

    def test_unset_or_empty_thread_env_refuses(self):
        for value in (None, ""):
            with self.subTest(value=value):
                env = os.environ.copy()
                if value is None:
                    del env["MKL_NUM_THREADS"]
                else:
                    env["MKL_NUM_THREADS"] = value
                out = self.work / "bad-env.json"
                proc = self.run_fit("C2", out, env=env)
                self.assertEqual(proc.returncode, 3, proc.stdout + proc.stderr)
                self.assertIn("MKL_NUM_THREADS", proc.stderr)
                self.assertFalse(out.exists())

    def test_spec_key_and_integer_refusals(self):
        missing = {key: value for key, value in SOLVER_SPEC.items() if key != "tol"}
        for spec, key in ((missing, "tol"), (dict(SOLVER_SPEC, extra=1), "extra"),
                          (dict(SOLVER_SPEC, max_iter=True), "max_iter")):
            with self.subTest(key=key):
                out = self.work / "bad-spec-receipt.json"
                proc = self.run_fit("C2", out, spec=self.write_json("bad-spec.json", spec))
                self.assertEqual(proc.returncode, 3, proc.stdout + proc.stderr)
                self.assertIn(key, proc.stderr)
                self.assertFalse(out.exists())

    def test_c4_cuda_refuses(self):
        spec = self.write_json("cuda.json", dict(MLP_SPEC, device="cuda"))
        proc = self.run_fit("C4", self.work / "cuda-receipt.json", spec=spec)
        self.assertEqual(proc.returncode, 3, proc.stdout + proc.stderr)
        self.assertIn("spec.device", proc.stderr)

    def test_zeroed_freq_changes_both_c2_output_arrays(self):
        npz = self.work / "zero-freq.npz"
        np.savez(npz, **dict(self.inputs, freq=np.zeros_like(self.inputs["freq"])))
        receipt = self.work / "zero-freq.json"
        self.assert_run_ok(self.run_fit("C2", receipt, npz=npz))
        proc = self.assert_comparison(self.first, receipt, 1, "w_refined.sha256")
        self.assertIn("g.sha256", proc.stdout)
        self.assertIn("npz_sha256", proc.stdout)

    def test_cross_node_comparison(self):
        remote = self.read(self.second)
        remote["origin"]["hostname"] += "-other"
        path = self.write_json("remote.json", remote)
        self.assert_comparison(self.first, path, 0, "EQUAL", "cross-node")
        self.assert_comparison(self.first, path, 3, "hostname", "fresh-process")
        remote["fingerprint"]["cpu_model"] += " different model"
        self.assert_comparison(
            self.first, self.write_json("other-cpu.json", remote), 2, "NOT COMPARABLE", "cross-node",
        )

    def test_origin_requirements(self):
        for mode in smooth.MODES:
            with self.subTest(mode=mode):
                self.assert_comparison(self.first, self.first, 3, "REFUSED", mode)
        self.assert_comparison(self.first, self.second, 3, "hostname", "cross-node")
        missing = self.read(self.second)
        del missing["origin"]
        path = self.write_json("missing-origin.json", missing)
        for mode in smooth.MODES:
            with self.subTest(mode=mode):
                self.assert_comparison(self.first, path, 3, "origin", mode)

    def test_null_thread_values_refuse_before_origin_checks(self):
        paths = []
        for index, path in enumerate((self.first, self.second)):
            receipt = self.read(path)
            receipt["fingerprint"]["OMP_NUM_THREADS"] = None
            paths.append(self.write_json(f"null-thread-{index}.json", receipt))
        self.assert_comparison(*paths, 3, "OMP_NUM_THREADS", "cross-node")

    def test_torch_attribute_error_still_runs_c2(self):
        receipt = self.work / "broken-torch.json"
        self.assert_run_ok(self.run_fit("C2", receipt, broken_torch=True))
        self.assert_comparison(self.first, receipt, 0, "EQUAL")

    def test_frozen_files_byte_identical(self):
        for name, expected in FROZEN_SHA256.items():
            with self.subTest(name=name):
                self.assertEqual(hashlib.sha256((HERE / name).read_bytes()).hexdigest(), expected)

    def test_legacy_blas_name_is_first_library_from_blas(self):
        def legacy_show_config():
            print("lapack_opt_info:\n    libraries = ['lapack']")
            print("blas_opt_info:\n    libraries = ['first_blas', 'second_blas']")

        with patch.object(np, "show_config", legacy_show_config):
            self.assertEqual(smooth._blas_name(), "first_blas")


if __name__ == "__main__":
    unittest.main()
