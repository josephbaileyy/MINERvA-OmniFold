"""C-REPEAT-DET deterministic verification harness for C4 (S-MLP).

Spec grounding: c4-spec-excerpt.md:L19-L41 (C-REPEAT cross-node bitwise identity
and C-REPEAT-DET deterministic GPU mode pinned to GPU model, driver, and library
versions).

Scope notice:
    the receipt covers the three fit outputs only; the full artifact gate is the C-REPEAT witness, outside this harness.
"""

from __future__ import annotations

from collections.abc import Mapping
import ctypes
import ctypes.util
import hashlib
import io
import json
import math
import os
from pathlib import Path
import platform
import re
import subprocess
import sys

import numpy as np
import torch

SPEC_KEYS = (
    "n_hidden",
    "width",
    "lr",
    "betas",
    "eps",
    "weight_decay",
    "epochs",
    "batch_size",
    "seed",
    "device",
)
ARRAY_NAMES = ("w_refined", "g", "frac_clipped")
PINNED_KEYS = ("gpu_model", "driver_version", "torch_cuda_build", "cudnn_version", "torch_version")
GPU_KEYS = ("gpu_model", "driver_version", "torch_cuda_build", "cudnn_version")
PLACEHOLDERS = frozenset({"", "unknown", "n/a", "[not supported]"})
CUDA_PLACEHOLDERS = PLACEHOLDERS | frozenset({"none"})
_VALID_CUBLAS_CONFIGS = frozenset({":4096:8", ":16:8"})
_DRIVER_RE = re.compile(r"^\d+(\.\d+)+$")
_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
_WORKER_SCRIPT = Path(__file__).resolve()


def _is_placeholder(value: object, *, on_cuda: bool) -> bool:
    if not isinstance(value, str):
        return True
    pool = CUDA_PLACEHOLDERS if on_cuda else PLACEHOLDERS
    return value.strip().lower() in pool


def _driver_from_nvml() -> str | None:
    candidates = ["libnvidia-ml.so.1", "libnvidia-ml.so"]
    for idx, lib_name in enumerate(candidates):
        try:
            lib = ctypes.CDLL(lib_name)
        except OSError:
            if idx == len(candidates) - 1:
                found = ctypes.util.find_library("nvidia-ml")
                if found and found not in candidates:
                    candidates.append(found)
            continue
        init_fn = getattr(lib, "nvmlInit_v2", None) or getattr(lib, "nvmlInit", None)
        get_ver = getattr(lib, "nvmlSystemGetDriverVersion", None)
        shutdown_fn = getattr(lib, "nvmlShutdown", None)
        if init_fn is None or get_ver is None or init_fn() != 0:
            continue
        try:
            buf = ctypes.create_string_buffer(80)
            if get_ver(buf, ctypes.c_uint(80)) != 0:
                continue
            return buf.value.decode("utf-8", errors="replace").strip()
        finally:
            if shutdown_fn is not None:
                shutdown_fn()
    return None


def _driver_version_cuda() -> str:
    proc = None
    try:
        proc = subprocess.run(
            ["nvidia-smi", "--query-gpu=driver_version", "--format=csv,noheader"],
            capture_output=True,
            text=True,
            check=False,
            timeout=5,
        )
    except (OSError, subprocess.SubprocessError):
        proc = None

    if proc is not None and proc.returncode == 0:
        lines = [ln.strip() for ln in proc.stdout.splitlines() if ln.strip()]
        if lines:
            cand = lines[0]
            if not _is_placeholder(cand, on_cuda=True):
                if not _DRIVER_RE.match(cand):
                    raise RuntimeError(f"CUDA driver version from nvidia-smi failed pattern check: {cand!r}")
                return cand

    nvml_val = _driver_from_nvml()
    if nvml_val is None or _is_placeholder(nvml_val, on_cuda=True):
        raise RuntimeError(f"Unable to obtain valid CUDA driver version (NVML returned {nvml_val!r}).")
    if not _DRIVER_RE.match(nvml_val):
        raise RuntimeError(f"CUDA driver version from NVML failed pattern check: {nvml_val!r}")
    return nvml_val


def fingerprint(device: str) -> dict[str, object]:
    """Capture environment, determinism, and hardware/library fingerprint for CPU or CUDA."""
    if not isinstance(device, str) or device not in ("cpu", "cuda"):
        raise ValueError(f"device must be 'cpu' or 'cuda'; got {device!r}.")

    if device == "cpu":
        gpu_model = "none"
        driver_version = "none"
        torch_cuda_build = "none"
        cudnn_version = "none"
    else:
        if not torch.cuda.is_available():
            raise RuntimeError("CUDA fingerprint requested, but torch.cuda.is_available() is False.")
        raw_model = torch.cuda.get_device_name(torch.cuda.current_device())
        if _is_placeholder(raw_model, on_cuda=True):
            raise RuntimeError(f"Invalid CUDA GPU model: {raw_model!r}.")
        gpu_model = raw_model.strip()

        raw_cuda = torch.version.cuda
        if _is_placeholder(raw_cuda, on_cuda=True):
            raise RuntimeError(f"Invalid torch.version.cuda: {raw_cuda!r}.")
        torch_cuda_build = raw_cuda.strip()

        raw_cudnn = torch.backends.cudnn.version()
        if raw_cudnn is None or _is_placeholder(str(raw_cudnn), on_cuda=True):
            raise RuntimeError(f"Invalid cuDNN version: {raw_cudnn!r}.")
        cudnn_version = str(raw_cudnn).strip()

        driver_version = _driver_version_cuda()

    return {
        "gpu_model": gpu_model,
        "driver_version": driver_version,
        "torch_cuda_build": torch_cuda_build,
        "cudnn_version": cudnn_version,
        "torch_version": str(torch.__version__),
        "python_version": platform.python_version(),
        "deterministic_algorithms": bool(torch.are_deterministic_algorithms_enabled()),
        "warn_only": bool(torch.is_deterministic_algorithms_warn_only_enabled()),
        "cudnn_deterministic": bool(torch.backends.cudnn.deterministic),
        "cudnn_benchmark": bool(torch.backends.cudnn.benchmark),
        "tf32_matmul": bool(torch.backends.cuda.matmul.allow_tf32),
        "tf32_cudnn": bool(torch.backends.cudnn.allow_tf32),
        "cublas_workspace_config": os.environ.get("CUBLAS_WORKSPACE_CONFIG", "unset"),
        "OMP_NUM_THREADS": os.environ.get("OMP_NUM_THREADS", "unset"),
        "OPENBLAS_NUM_THREADS": os.environ.get("OPENBLAS_NUM_THREADS", "unset"),
        "MKL_NUM_THREADS": os.environ.get("MKL_NUM_THREADS", "unset"),
    }


def _normalize_spec(spec: Mapping[str, object]) -> dict[str, object]:
    if not isinstance(spec, Mapping):
        raise ValueError("spec must be a mapping.")
    missing = [k for k in SPEC_KEYS if k not in spec]
    if missing:
        raise ValueError(f"spec is missing required keys: {missing}.")
    betas_raw = spec["betas"]
    if isinstance(betas_raw, np.ndarray):
        betas_norm: object = [float(x) for x in betas_raw.tolist()]
    elif isinstance(betas_raw, (tuple, list)):
        betas_norm = [float(x) for x in betas_raw]
    else:
        betas_norm = betas_raw
    out = {k: spec[k] for k in SPEC_KEYS}
    out["betas"] = betas_norm
    for int_k in ("n_hidden", "width", "epochs", "batch_size", "seed"):
        if isinstance(out[int_k], np.integer):
            out[int_k] = int(out[int_k])
    for flt_k in ("lr", "eps", "weight_decay"):
        if isinstance(out[flt_k], np.floating):
            out[flt_k] = float(out[flt_k])
    return out


def receipt(
    arrays: Mapping[str, object] | tuple[object, object, object] | list[object],
    fingerprint_info: Mapping[str, object],
    inputs_sha256: str,
    spec: Mapping[str, object],
) -> dict[str, object]:
    """Build a C-REPEAT-DET receipt for the three fit outputs, fingerprint, and spec."""
    if isinstance(arrays, Mapping):
        missing_arr = [name for name in ARRAY_NAMES if name not in arrays]
        if missing_arr:
            raise ValueError(f"arrays missing required outputs: {missing_arr}.")
        arr_map = {name: arrays[name] for name in ARRAY_NAMES}
    elif isinstance(arrays, (tuple, list)) and len(arrays) == 3:
        arr_map = dict(zip(ARRAY_NAMES, arrays))
    else:
        raise ValueError("arrays must map w_refined, g, frac_clipped or be a 3-element sequence.")

    if not isinstance(inputs_sha256, str) or not inputs_sha256:
        raise ValueError("inputs_sha256 must be a non-empty string.")
    norm_spec = _normalize_spec(spec)

    arr_entries: dict[str, dict[str, object]] = {}
    for name in ARRAY_NAMES:
        val = arr_map[name]
        if not isinstance(val, (np.ndarray, np.generic, float, int)) or isinstance(val, bool):
            raise TypeError(f"Output {name!r} must be a numpy array or scalar; got {type(val).__name__}.")
        arr_np = np.asarray(val)
        arr_entries[name] = {
            "sha256": hashlib.sha256(arr_np.tobytes(order="C")).hexdigest(),
            "dtype": str(arr_np.dtype),
            "shape": [int(dim) for dim in arr_np.shape],
        }

    return {
        "arrays": arr_entries,
        "fingerprint": dict(fingerprint_info),
        "inputs_sha256": inputs_sha256,
        "spec": norm_spec,
    }


def write_receipt(path: str | os.PathLike[str], receipt_obj: Mapping[str, object]) -> Path:
    """Write receipt as deterministic sorted-key JSON."""
    out_path = Path(path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(receipt_obj, sort_keys=True, indent=2) + "\n", encoding="utf-8")
    return out_path


def _add_diff(diffs: list[str], key: str) -> None:
    if key not in diffs:
        diffs.append(key)


def _spec_values_equal(a: object, b: object) -> bool:
    if isinstance(a, (list, tuple)) and isinstance(b, (list, tuple)):
        return len(a) == len(b) and all(_spec_values_equal(x, y) for x, y in zip(a, b))
    if isinstance(a, bool) or isinstance(b, bool):
        return type(a) is type(b) and a is b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        if (isinstance(a, float) and math.isnan(a)) or (isinstance(b, float) and math.isnan(b)):
            return False
        return a == b
    return type(a) is type(b) and a == b


def _is_valid_shape(shape: object) -> bool:
    return isinstance(shape, list) and all(isinstance(x, int) and not isinstance(x, bool) and x >= 0 for x in shape)


def compare(
    receipt_a: object,
    receipt_b: object,
    pinned_fingerprint: object,
) -> dict[str, object]:
    """Compare two receipts and a pinned fingerprint without tolerances."""
    diffs: list[str] = []
    if not isinstance(receipt_a, Mapping):
        _add_diff(diffs, "receipt_a")
    if not isinstance(receipt_b, Mapping):
        _add_diff(diffs, "receipt_b")
    if not isinstance(pinned_fingerprint, Mapping):
        _add_diff(diffs, "pinned_fingerprint")
    if diffs:
        return {"status": "FAIL", "differing_keys": diffs}

    spec_a, spec_b = receipt_a.get("spec"), receipt_b.get("spec")
    spec_device: str | None = None
    if not isinstance(spec_a, Mapping) or not isinstance(spec_b, Mapping):
        _add_diff(diffs, "spec")
    else:
        for k in SPEC_KEYS:
            if k not in spec_a or k not in spec_b or not _spec_values_equal(spec_a[k], spec_b[k]):
                _add_diff(diffs, f"spec.{k}")
        dev_a, dev_b = spec_a.get("device"), spec_b.get("device")
        if isinstance(dev_a, str) and isinstance(dev_b, str) and dev_a == dev_b and dev_a in ("cpu", "cuda"):
            spec_device = dev_a
        else:
            _add_diff(diffs, "spec.device")

    in_a, in_b = receipt_a.get("inputs_sha256"), receipt_b.get("inputs_sha256")
    if not isinstance(in_a, str) or not isinstance(in_b, str) or not in_a or in_a != in_b:
        _add_diff(diffs, "inputs_sha256")

    arrs_a, arrs_b = receipt_a.get("arrays"), receipt_b.get("arrays")
    if not isinstance(arrs_a, Mapping) or not isinstance(arrs_b, Mapping):
        _add_diff(diffs, "arrays")
    else:
        for name in ARRAY_NAMES:
            ea, eb = arrs_a.get(name), arrs_b.get(name)
            if not isinstance(ea, Mapping) or not isinstance(eb, Mapping):
                _add_diff(diffs, f"arrays.{name}")
                continue
            sa, sb = ea.get("sha256"), eb.get("sha256")
            if (
                not isinstance(sa, str)
                or not isinstance(sb, str)
                or not _SHA256_RE.match(sa)
                or not _SHA256_RE.match(sb)
                or sa != sb
            ):
                _add_diff(diffs, f"{name}.sha256")
            da, db = ea.get("dtype"), eb.get("dtype")
            if not isinstance(da, str) or not isinstance(db, str) or not da or da != db:
                _add_diff(diffs, f"{name}.dtype")
            sha_a, sha_b = ea.get("shape"), eb.get("shape")
            if not _is_valid_shape(sha_a) or not _is_valid_shape(sha_b) or sha_a != sha_b:
                _add_diff(diffs, f"{name}.shape")

    fp_a, fp_b = receipt_a.get("fingerprint"), receipt_b.get("fingerprint")
    if not isinstance(fp_a, Mapping) or not isinstance(fp_b, Mapping):
        _add_diff(diffs, "fingerprint")
        return {"status": "FAIL", "differing_keys": diffs}

    for gm in (fp_a.get("gpu_model"), fp_b.get("gpu_model"), pinned_fingerprint.get("gpu_model")):
        if not isinstance(gm, str):
            _add_diff(diffs, "fingerprint.gpu_model")
        elif spec_device == "cpu" and gm.strip().lower() != "none":
            _add_diff(diffs, "fingerprint.gpu_model")
        elif spec_device == "cuda" and gm.strip().lower() == "none":
            _add_diff(diffs, "fingerprint.gpu_model")

    for k in PINNED_KEYS:
        va, vb, vp = fp_a.get(k), fp_b.get(k), pinned_fingerprint.get(k)
        if not (isinstance(va, str) and isinstance(vb, str) and isinstance(vp, str)) or va != vb or va != vp:
            _add_diff(diffs, f"fingerprint.{k}")

    for tv in (fp_a.get("torch_version"), fp_b.get("torch_version"), pinned_fingerprint.get("torch_version")):
        if _is_placeholder(tv, on_cuda=False):
            _add_diff(diffs, "fingerprint.torch_version")

    on_cuda = spec_device == "cuda" or any(
        isinstance(fp.get("gpu_model"), str) and fp.get("gpu_model").strip().lower() != "none"
        for fp in (fp_a, fp_b, pinned_fingerprint)
    )
    if on_cuda:
        for k in GPU_KEYS:
            for val in (fp_a.get(k), fp_b.get(k), pinned_fingerprint.get(k)):
                if _is_placeholder(val, on_cuda=True):
                    _add_diff(diffs, f"fingerprint.{k}")
        for drv in (
            fp_a.get("driver_version"),
            fp_b.get("driver_version"),
            pinned_fingerprint.get("driver_version"),
        ):
            if not isinstance(drv, str) or not _DRIVER_RE.match(drv):
                _add_diff(diffs, "fingerprint.driver_version")

    flag_rules = (
        ("deterministic_algorithms", True),
        ("warn_only", False),
        ("cudnn_deterministic", True),
        ("cudnn_benchmark", False),
        ("tf32_matmul", False),
        ("tf32_cudnn", False),
    )
    for k, expected in flag_rules:
        if fp_a.get(k) is not expected or fp_b.get(k) is not expected:
            _add_diff(diffs, f"fingerprint.{k}")

    if on_cuda:
        for ws in (fp_a.get("cublas_workspace_config"), fp_b.get("cublas_workspace_config")):
            if not isinstance(ws, str) or ws not in _VALID_CUBLAS_CONFIGS:
                _add_diff(diffs, "fingerprint.cublas_workspace_config")

    return {"status": "PASS" if not diffs else "FAIL", "differing_keys": diffs}


def repeat_in_fresh_process(
    npz_path: str | os.PathLike[str],
    spec_path: str | os.PathLike[str],
    workdir: str | os.PathLike[str],
) -> dict[str, object]:
    """Run two fresh subprocesses on identical pinned inputs and require byte-identical receipts."""
    work_dir = Path(workdir)
    work_dir.mkdir(parents=True, exist_ok=True)
    receipt_paths = [work_dir / f"receipt_{idx}.json" for idx in range(2)]

    for idx, rpath in enumerate(receipt_paths):
        cmd = [sys.executable, "-B", str(_WORKER_SCRIPT), "--worker", str(npz_path), str(spec_path), str(rpath)]
        proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
        if proc.returncode != 0:
            raise RuntimeError(
                f"Fresh-process worker {idx} exited with code {proc.returncode}: {proc.stderr.strip()}"
            )

    raw_bytes: list[bytes] = []
    parsed: list[object] = []
    for rpath in receipt_paths:
        if not rpath.is_file():
            return {"status": "FAIL", "differing_keys": ["receipt_json"]}
        data = rpath.read_bytes()
        raw_bytes.append(data)
        try:
            parsed.append(json.loads(data.decode("utf-8")))
        except (UnicodeDecodeError, json.JSONDecodeError):
            return {"status": "FAIL", "differing_keys": ["receipt_json"]}

    pinned = parsed[0].get("fingerprint") if isinstance(parsed[0], Mapping) else None
    cmp_res = compare(parsed[0], parsed[1], pinned)
    if cmp_res["status"] != "PASS":
        return cmp_res
    if raw_bytes[0] != raw_bytes[1]:
        return {"status": "FAIL", "differing_keys": ["receipt_bytes"]}
    return {"status": "PASS", "differing_keys": []}


def _run_worker(npz_path: str, spec_path: str, receipt_path: str) -> None:
    here = str(Path(__file__).resolve().parent)
    if here not in sys.path:
        sys.path.insert(0, here)
    import mlp_refine

    npz_bytes = Path(npz_path).read_bytes()
    inputs_sha256 = hashlib.sha256(npz_bytes).hexdigest()
    with np.load(io.BytesIO(npz_bytes), allow_pickle=False) as archive:
        feat = archive["feat"]
        signed_w = archive["signed_w"]
        mean = archive["mean"]
        sd = archive["sd"]

    raw_spec = json.loads(Path(spec_path).read_text(encoding="utf-8"))
    fit_spec = {k: raw_spec[k] for k in SPEC_KEYS}
    outputs = mlp_refine.refine_stay_positive_mlp(feat, signed_w, mean=mean, sd=sd, **fit_spec)
    fp = fingerprint(str(fit_spec["device"]))
    write_receipt(receipt_path, receipt(outputs, fp, inputs_sha256, fit_spec))


def _main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 4 or args[0] != "--worker":
        print("Usage: crepeat_det.py --worker <npz_path> <spec_path> <receipt_path>", file=sys.stderr)
        return 2
    _run_worker(args[1], args[2], args[3])
    return 0


if __name__ == "__main__":
    sys.exit(_main())
