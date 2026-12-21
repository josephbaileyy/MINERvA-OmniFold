"""CPU-only unit tests for 2d-unfolding/crepeat_det.py."""

import os
import sys

os.environ["OMP_NUM_THREADS"] = "1"
os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["MKL_NUM_THREADS"] = "1"

import ctypes
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import numpy as np

try:
    import torch
except ImportError as exc:
    print(f"Skipping test_crepeat_det.py: torch unavailable ({exc})", file=sys.stderr)
    if __name__ == "__main__":
        sys.exit(0)
    raise unittest.SkipTest(f"torch unavailable: {exc}") from exc

_HERE = str(Path(__file__).resolve().parent)
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

import crepeat_det


def _cpu_spec(**overrides):
    spec = {
        "n_hidden": 2,  # fixture value, not a selection
        "width": 32,  # fixture value, not a selection
        "lr": 1e-2,  # fixture value, not a selection
        "betas": [0.9, 0.999],  # fixture value, not a selection
        "eps": 1e-8,  # fixture value, not a selection
        "weight_decay": 0.0,  # fixture value, not a selection
        "epochs": 2,  # fixture value, not a selection
        "batch_size": 4,  # fixture value, not a selection
        "seed": 11,  # fixture value, not a selection
        "device": "cpu",  # fixture value, not a selection
    }
    spec.update(overrides)
    return spec


def _cuda_fp(**overrides):
    fp = {
        "gpu_model": "NVIDIA A100-SXM4-80GB",  # fixture value, not a selection
        "driver_version": "535.104.05",  # fixture value, not a selection
        "torch_cuda_build": "12.1",  # fixture value, not a selection
        "cudnn_version": "8907",  # fixture value, not a selection
        "torch_version": "2.4.0",  # fixture value, not a selection
        "python_version": "3.12.0",  # fixture value, not a selection
        "deterministic_algorithms": True,
        "warn_only": False,
        "cudnn_deterministic": True,
        "cudnn_benchmark": False,
        "tf32_matmul": False,
        "tf32_cudnn": False,
        "cublas_workspace_config": ":4096:8",  # fixture value, not a selection
        "OMP_NUM_THREADS": "1",
        "OPENBLAS_NUM_THREADS": "1",
        "MKL_NUM_THREADS": "1",
    }
    fp.update(overrides)
    return fp


def _cuda_receipt(fp_overrides=None, spec_overrides=None):
    fp = _cuda_fp(**(fp_overrides or {}))
    spec = _cpu_spec(device="cuda", **(spec_overrides or {}))  # fixture value, not a selection
    arrays = {
        "w_refined": np.array([1.0, 2.0], dtype=np.float64),
        "g": np.array([0.7, 0.8], dtype=np.float64),
        "frac_clipped": np.float64(0.0),
    }
    return crepeat_det.receipt(arrays, fp, "c" * 64, spec), {k: fp[k] for k in crepeat_det.PINNED_KEYS}


class TestCompareAndReceipt(unittest.TestCase):
    def test_exact_differing_keys_on_single_field_changes(self):
        base, pinned = _cuda_receipt()

        b_g = json.loads(json.dumps(base))
        b_g["arrays"]["g"]["sha256"] = ("1" if base["arrays"]["g"]["sha256"][0] != "1" else "0") + base["arrays"]["g"]["sha256"][1:]
        self.assertEqual(crepeat_det.compare(base, b_g, pinned), {"status": "FAIL", "differing_keys": ["g.sha256"]})

        b_in = json.loads(json.dumps(base))
        b_in["inputs_sha256"] = "d" * 64
        self.assertEqual(crepeat_det.compare(base, b_in, pinned), {"status": "FAIL", "differing_keys": ["inputs_sha256"]})

        b_dt = json.loads(json.dumps(base))
        b_dt["arrays"]["g"]["dtype"] = "float32"
        self.assertEqual(crepeat_det.compare(base, b_dt, pinned), {"status": "FAIL", "differing_keys": ["g.dtype"]})

        b_sh = json.loads(json.dumps(base))
        b_sh["arrays"]["g"]["shape"] = [2, 1]
        self.assertEqual(crepeat_det.compare(base, b_sh, pinned), {"status": "FAIL", "differing_keys": ["g.shape"]})

    def test_pass_refused_when_both_specs_or_dtype_or_shape_missing(self):
        base, pinned = _cuda_receipt()

        ra, rb = json.loads(json.dumps(base)), json.loads(json.dumps(base))
        del ra["spec"]
        del rb["spec"]
        self.assertEqual(crepeat_det.compare(ra, rb, pinned)["status"], "FAIL")

        ra, rb = json.loads(json.dumps(base)), json.loads(json.dumps(base))
        del ra["arrays"]["g"]["dtype"]
        del rb["arrays"]["g"]["dtype"]
        self.assertEqual(crepeat_det.compare(ra, rb, pinned)["status"], "FAIL")

        ra, rb = json.loads(json.dumps(base)), json.loads(json.dumps(base))
        del ra["arrays"]["g"]["shape"]
        del rb["arrays"]["g"]["shape"]
        self.assertEqual(crepeat_det.compare(ra, rb, pinned)["status"], "FAIL")

    def test_cuda_workspace_unset_list_and_non_str_fields_fail_without_typeerror(self):
        ra, pinned = _cuda_receipt({"cublas_workspace_config": "unset"})
        rb, _ = _cuda_receipt({"cublas_workspace_config": "unset"})
        self.assertEqual(crepeat_det.compare(ra, rb, pinned)["status"], "FAIL")

        ra2, pinned2 = _cuda_receipt()
        rb2 = json.loads(json.dumps(ra2))
        rb2["fingerprint"]["cublas_workspace_config"] = []
        self.assertEqual(crepeat_det.compare(ra2, rb2, pinned2)["status"], "FAIL")

        rb_int = json.loads(json.dumps(ra2))
        rb_int["fingerprint"]["driver_version"] = 535  # fixture value, not a selection
        self.assertEqual(crepeat_det.compare(ra2, rb_int, pinned2)["status"], "FAIL")

        rb_none = json.loads(json.dumps(ra2))
        rb_none["fingerprint"]["gpu_model"] = None
        self.assertEqual(crepeat_det.compare(ra2, rb_none, pinned2)["status"], "FAIL")

    def test_na_pin_and_bad_driver_pattern_fail(self):
        ra, pinned = _cuda_receipt()
        rb = json.loads(json.dumps(ra))
        self.assertEqual(crepeat_det.compare(ra, rb, pinned)["status"], "PASS")

        bad_pin = dict(pinned, gpu_model="N/A")
        self.assertEqual(crepeat_det.compare(ra, rb, bad_pin)["status"], "FAIL")

        bad_drv_a, bad_drv_pin = _cuda_receipt({"driver_version": "535"})  # fixture value, not a selection
        bad_drv_b = json.loads(json.dumps(bad_drv_a))
        self.assertEqual(crepeat_det.compare(bad_drv_a, bad_drv_b, bad_drv_pin)["status"], "FAIL")

    def test_receipt_requires_all_spec_keys_and_sorted_json(self):
        fp = crepeat_det.fingerprint("cpu")
        arrs = {
            "w_refined": np.array([1.0], dtype=np.float64),
            "g": np.array([0.6], dtype=np.float64),
            "frac_clipped": np.float64(0.0),
        }
        for missing_key in crepeat_det.SPEC_KEYS:
            incomplete = _cpu_spec()
            del incomplete[missing_key]
            with self.assertRaises(ValueError):
                crepeat_det.receipt(arrs, fp, "e" * 64, incomplete)

        rec = crepeat_det.receipt(arrs, fp, "e" * 64, _cpu_spec())
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "r.json"
            crepeat_det.write_receipt(p, rec)
            txt = p.read_text(encoding="utf-8")
            self.assertEqual(txt, json.dumps(rec, sort_keys=True, indent=2) + "\n")


class TestFingerprintAndSubprocess(unittest.TestCase):
    def test_nvidia_smi_failing_and_nvml_na_raises(self):
        class _FakeNVML:
            def __init__(self, driver_bytes: bytes):
                self._driver = driver_bytes

            def nvmlInit_v2(self):
                return 0

            def nvmlSystemGetDriverVersion(self, buf, _length):
                buf.value = self._driver
                return 0

            def nvmlShutdown(self):
                return 0

        with patch.object(torch.cuda, "is_available", return_value=True), patch.object(
            torch.cuda, "current_device", return_value=0
        ), patch.object(torch.cuda, "get_device_name", return_value="NVIDIA A100"), patch.object(
            torch.version, "cuda", "12.1"
        ), patch.object(
            torch.backends.cudnn, "version", return_value=8907
        ):
            with patch.object(
                subprocess, "run", side_effect=FileNotFoundError("no nvidia-smi")
            ), patch.object(ctypes, "CDLL", return_value=_FakeNVML(b"N/A")):
                with self.assertRaises(RuntimeError):
                    crepeat_det.fingerprint("cuda")

            with patch.object(
                subprocess, "run", side_effect=FileNotFoundError("no nvidia-smi")
            ), patch.object(ctypes, "CDLL", return_value=_FakeNVML(b"535.104.05")):
                fp = crepeat_det.fingerprint("cuda")
                self.assertEqual(fp["driver_version"], "535.104.05")

            bad_proc = subprocess.CompletedProcess(["nvidia-smi"], returncode=0, stdout="535\n", stderr="")
            with patch.object(subprocess, "run", return_value=bad_proc):
                with self.assertRaises(RuntimeError):
                    crepeat_det.fingerprint("cuda")

    def test_non_json_receipt_and_nonzero_exit_worker_stubs(self):
        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)
            npz_p, spec_p = tdir / "inputs.npz", tdir / "spec.json"
            np.savez(
                npz_p,
                feat=np.array([[0.0], [1.0]], dtype=np.float64),
                signed_w=np.array([1.0, -1.0], dtype=np.float64),
                mean=np.array([0.0], dtype=np.float64),
                sd=np.array([1.0], dtype=np.float64),
            )
            spec_p.write_text(json.dumps(_cpu_spec()), encoding="utf-8")

            bad_json_stub = tdir / "bad_json.py"
            bad_json_stub.write_text(
                "import sys\nfrom pathlib import Path\nPath(sys.argv[-1]).write_text('not json {{{', encoding='utf-8')\n",
                encoding="utf-8",
            )
            with patch.object(crepeat_det, "_WORKER_SCRIPT", bad_json_stub):
                res = crepeat_det.repeat_in_fresh_process(npz_p, spec_p, tdir / "w_bad")
            self.assertEqual(res, {"status": "FAIL", "differing_keys": ["receipt_json"]})

            fail_stub = tdir / "fail_exit7.py"
            fail_stub.write_text(
                "import sys\nprint('fixture failure', file=sys.stderr)\nsys.exit(7)\n",
                encoding="utf-8",
            )
            with patch.object(crepeat_det, "_WORKER_SCRIPT", fail_stub):
                with self.assertRaises(RuntimeError) as ctx:
                    crepeat_det.repeat_in_fresh_process(npz_p, spec_p, tdir / "w_exit")
            self.assertIn("fixture failure", str(ctx.exception))

            w_ok = tdir / "w_ok"
            res_ok = crepeat_det.repeat_in_fresh_process(npz_p, spec_p, w_ok)
            self.assertEqual(res_ok, {"status": "PASS", "differing_keys": []})
            expected_sha = hashlib.sha256(npz_p.read_bytes()).hexdigest()
            r0 = json.loads((w_ok / "receipt_0.json").read_text(encoding="utf-8"))
            self.assertEqual(r0["inputs_sha256"], expected_sha)


if __name__ == "__main__":
    unittest.main()
