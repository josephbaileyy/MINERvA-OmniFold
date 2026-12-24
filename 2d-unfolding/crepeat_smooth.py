"""Bitwise repeat receipts for C2, C3P, and CPU C4 fits.

Specs contain the scalar fit options listed in REGISTRY (including C4's beta
pair). The NPZ contains feat, signed_w, and the candidate's named FIT_ARRAYS.
Set all three thread variables before running. C2 and C3P require them to
match the spec's threads option exactly.
"""

from __future__ import annotations

import argparse
import ast
from contextlib import redirect_stdout
from functools import cache
import hashlib
import io
import json
import os
from pathlib import Path
import platform
import socket
import subprocess
import sys
import time
from types import ModuleType


REGISTRY = {
    "C2": ("srff_refine", "refine_stay_positive_srff", ("lam", "threads", "tol", "max_iter")),
    "C3P": ("spl_refine", "refine_stay_positive_spl", ("lam", "threads", "tol", "max_iter")),
    "C4": (
        "mlp_refine", "refine_stay_positive_mlp",
        ("n_hidden", "width", "lr", "betas", "eps", "weight_decay", "epochs", "batch_size", "seed", "device"),
    ),
}
FIT_ARRAYS = {
    "C2": ("mean", "sd", "freq", "phase"),
    "C3P": ("axis_knots", "pair_knots"),
    "C4": ("mean", "sd"),
}
INTEGER_SPEC_KEYS = frozenset({"threads", "max_iter", "n_hidden", "width", "epochs", "batch_size", "seed"})
OUTPUT_NAMES = ("w_refined", "g", "frac_clipped")
INPUT_HASH_KEYS = ("module_sha256", "spec_sha256", "npz_sha256")
THREAD_KEYS = ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS")
CPU_STRING_KEYS = ("cpu_model", "numpy_version", "blas_name", "python_version")
TORCH_STRING_KEYS = ("torch_version", "torch_config_sha256")
TORCH_COUNT_KEYS = ("torch_num_threads", "torch_num_interop_threads")
TORCH_FLAG_KEYS = ("mkldnn_enabled", "deterministic_algorithms")
PINNED_KEYS = CPU_STRING_KEYS + THREAD_KEYS
TORCH_KEYS = TORCH_STRING_KEYS + TORCH_COUNT_KEYS + TORCH_FLAG_KEYS
MODES = ("fresh-process", "cross-node")
SCRIPT = Path(__file__).resolve()
MISSING = object()


class Refusal(ValueError):
    """Inputs or provenance do not support this operation."""


@cache
def _placeholder_rule():
    try:
        from crepeat_det import _is_placeholder
    except BaseException:
        # The frozen harness imports torch at module scope. Preserve its
        # CPU placeholder semantics when even importing torch fails.
        def _is_placeholder(value, *, on_cuda):
            return not isinstance(value, str) or value.strip().lower() in {
                "", "unknown", "n/a", "[not supported]",
            }
    return _is_placeholder


def _placeholder(value):
    return _placeholder_rule()(value, on_cuda=False)


def _thread_env(environment):
    for key in THREAD_KEYS:
        value = environment.get(key)
        if not isinstance(value, str) or not value:
            raise Refusal(f"{key} must be a non-empty string")
    return {key: environment[key] for key in THREAD_KEYS}


def _validate_spec(candidate, spec):
    keys = set(REGISTRY[candidate][2])
    if not isinstance(spec, dict):
        raise Refusal("spec must be a JSON object")
    if set(spec) != keys:
        raise Refusal(f"spec keys: missing {sorted(keys - spec.keys())}, extra {sorted(spec.keys() - keys)}")
    for key in sorted(keys & INTEGER_SPEC_KEYS):
        if type(spec[key]) is not int:
            raise Refusal(f"spec.{key} must be an integer")
    if candidate == "C4" and spec["device"] != "cpu":
        raise Refusal("spec.device must be cpu for C4")


def _cpu_model():
    with Path("/proc/cpuinfo").open(encoding="utf-8") as cpuinfo:
        for line in cpuinfo:
            key, separator, value = line.partition(":")
            if separator and key.strip() == "model name":
                return value.strip()
    return None


def _blas_name():
    import numpy as np

    output = io.StringIO()
    with redirect_stdout(output):
        try:
            config = np.show_config(mode="dicts")
        except TypeError:
            config = np.show_config()
    if isinstance(config, dict):
        return config.get("Build Dependencies", {}).get("blas", {}).get("name")

    # Older NumPy prints *_info sections with a Python list of libraries.
    in_blas = False
    for line in output.getvalue().splitlines():
        if not line.strip():
            continue
        if not line[0].isspace():
            in_blas = "blas" in line.lower() and "lapack" not in line.lower()
        if in_blas:
            key, separator, value = line.partition("=")
            if separator and key.strip() == "libraries":
                libraries = ast.literal_eval(value.strip())
                if libraries:
                    return libraries[0]
    return None


def _validate_fingerprint(fp, *, torch_required=False):
    if not isinstance(fp, dict):
        raise Refusal("fingerprint must be a JSON object")
    _thread_env(fp)
    string_keys = CPU_STRING_KEYS + (TORCH_STRING_KEYS if torch_required else ())
    for key in string_keys:
        if _placeholder(fp.get(key)):
            raise Refusal(f"fingerprint.{key} is missing or a placeholder")
    if torch_required:
        for key in TORCH_COUNT_KEYS:
            if type(fp.get(key)) is not int or fp[key] < 1:
                raise Refusal(f"fingerprint.{key} must be a positive integer")
        for key in TORCH_FLAG_KEYS:
            if type(fp.get(key)) is not bool:
                raise Refusal(f"fingerprint.{key} must be a boolean")


def _sha256(data):
    return hashlib.sha256(data).hexdigest()


def _fingerprint(candidate, cpu_fp):
    if candidate == "C4":
        import torch

        cpu_fp.update(
            torch_version=str(torch.__version__),
            torch_config_sha256=_sha256(torch.__config__.show().encode("utf-8")),
            mkldnn_enabled=torch.backends.mkldnn.enabled,
            torch_num_threads=torch.get_num_threads(),
            torch_num_interop_threads=torch.get_num_interop_threads(),
            deterministic_algorithms=torch.are_deterministic_algorithms_enabled(),
        )
        _validate_fingerprint(cpu_fp, torch_required=True)
    return cpu_fp


def _worker(candidate, npz_path, spec_path, out_path):
    start_ns = time.time_ns()
    threads = _thread_env(os.environ)
    spec_bytes = spec_path.read_bytes()
    spec = json.loads(spec_bytes)
    _validate_spec(candidate, spec)

    import numpy as np

    cpu_fp = {
        "cpu_model": _cpu_model(),
        "numpy_version": np.__version__,
        "blas_name": _blas_name(),
        "python_version": platform.python_version(),
        **threads,
    }
    _validate_fingerprint(cpu_fp)

    module_name, fit_name, _ = REGISTRY[candidate]
    module_path = SCRIPT.with_name(f"{module_name}.py")
    module_bytes = module_path.read_bytes()
    module = ModuleType(module_name)
    module.__file__ = str(module_path)
    exec(compile(module_bytes, module.__file__, "exec", dont_inherit=True), vars(module))

    npz_bytes = npz_path.read_bytes()
    with np.load(io.BytesIO(npz_bytes), allow_pickle=False) as archive:
        feat, signed_w = archive["feat"], archive["signed_w"]
        fit_arrays = {name: archive[name] for name in FIT_ARRAYS[candidate]}

    overlap_info = {}
    overlap_arg = {} if candidate == "C4" else {"overlap_info": overlap_info}
    outputs = getattr(module, fit_name)(feat, signed_w, **fit_arrays, **spec, **overlap_arg)
    arrays = {}
    for name, output in zip(OUTPUT_NAMES, outputs, strict=True):
        array = np.asarray(output)
        arrays[name] = {
            "dtype": str(array.dtype),
            "shape": list(array.shape),
            "sha256": _sha256(array.tobytes(order="C")),
        }
    receipt = {
        "candidate": candidate,
        "spec": spec,
        "arrays": arrays,
        "frac_clipped": float(outputs[2]),
        "fingerprint": _fingerprint(candidate, cpu_fp),
        "module_sha256": _sha256(module_bytes),
        "spec_sha256": _sha256(spec_bytes),
        "npz_sha256": _sha256(npz_bytes),
        "origin": {"hostname": socket.gethostname(), "pid": os.getpid(), "start_ns": start_ns},
    }
    if overlap_info:
        receipt["overlap_info"] = overlap_info
    out_path.write_text(json.dumps(receipt, sort_keys=True, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def _origin(receipt):
    origin = receipt.get("origin")
    if not isinstance(origin, dict):
        raise Refusal("origin must contain hostname, pid, and start_ns")
    hostname = origin.get("hostname")
    if not isinstance(hostname, str) or not hostname.strip():
        raise Refusal("origin.hostname must be a non-empty string")
    for key in ("pid", "start_ns"):
        if type(origin.get(key)) is not int or origin[key] <= 0:
            raise Refusal(f"origin.{key} must be a positive integer")
    return hostname, (origin["pid"], origin["start_ns"])


def _comparison_fields(receipt):
    candidate = receipt["candidate"]
    _validate_spec(candidate, receipt.get("spec"))
    fields = {key: receipt.get(key, MISSING) for key in (*INPUT_HASH_KEYS, "frac_clipped")}
    fields["candidate"] = candidate
    if "overlap_info" in receipt:
        fields["overlap_info"] = receipt["overlap_info"]
    fields.update({f"spec.{key}": value for key, value in receipt["spec"].items()})
    pins = PINNED_KEYS + (TORCH_KEYS if candidate == "C4" else ())
    fields.update({f"fingerprint.{key}": receipt["fingerprint"][key] for key in pins})

    arrays = receipt.get("arrays")
    if not isinstance(arrays, dict):
        raise Refusal("arrays must be a JSON object")
    for name in sorted(set(OUTPUT_NAMES) | arrays.keys()):
        entry = arrays.get(name)
        if not isinstance(entry, dict):
            raise Refusal(f"arrays.{name} must contain sha256, dtype, and shape")
        for key in ("sha256", "dtype", "shape"):
            fields[f"{name}.{key}"] = entry.get(key, MISSING)
    return fields


def compare(a, b, mode="fresh-process"):
    """Return a status and the named differences, or raise Refusal."""
    for label, receipt in (("first", a), ("second", b)):
        if not isinstance(receipt, dict):
            raise Refusal(f"{label} receipt must be a JSON object")
        candidate = receipt.get("candidate")
        if not isinstance(candidate, str) or candidate not in REGISTRY:
            raise Refusal(f"{label} receipt has an unknown candidate")
        try:
            _validate_fingerprint(receipt.get("fingerprint"), torch_required=candidate == "C4")
        except Refusal as exc:
            raise Refusal(f"{label} receipt {exc}") from exc

    host_a, process_a = _origin(a)
    host_b, process_b = _origin(b)
    if mode == "fresh-process":
        if host_a != host_b or process_a == process_b:
            raise Refusal("fresh-process requires one hostname and distinct (pid, start_ns) pairs")
    elif mode == "cross-node":
        if host_a == host_b:
            raise Refusal("cross-node requires distinct hostnames")
        if a["fingerprint"]["cpu_model"] != b["fingerprint"]["cpu_model"]:
            return {"status": "NOT COMPARABLE", "differing_keys": ["fingerprint.cpu_model"]}
    else:
        raise Refusal(f"unknown comparison mode {mode!r}")

    fields_a, fields_b = _comparison_fields(a), _comparison_fields(b)
    differences = []
    for key in sorted(fields_a.keys() | fields_b.keys()):
        left, right = fields_a.get(key, MISSING), fields_b.get(key, MISSING)
        if left is MISSING or right is MISSING or left is None or right is None or left != right:
            differences.append(key)
    return {"status": "DIFFERENT" if differences else "EQUAL", "differing_keys": differences}


class _Parser(argparse.ArgumentParser):
    def error(self, message):
        raise Refusal(message)


def _main(argv=None):
    parser = _Parser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    run = commands.add_parser("run", help="write a receipt using a fresh worker")
    run.add_argument("--candidate", required=True, choices=REGISTRY)
    for option in ("npz", "spec", "out"):
        run.add_argument(f"--{option}", required=True, type=Path)
    comparison = commands.add_parser("compare", help="compare two receipts")
    comparison.add_argument("first", type=Path)
    comparison.add_argument("second", type=Path)
    comparison.add_argument("--mode", choices=MODES, default="fresh-process")

    argv = list(sys.argv[1:] if argv is None else argv)
    worker = argv[:1] == ["--worker"]
    try:
        args = parser.parse_args(["run", *argv[1:]] if worker else argv)
        if worker:
            _worker(args.candidate, args.npz, args.spec, args.out)
            return 0
        if args.command == "run":
            env = os.environ.copy()
            env.update(_thread_env(env))
            proc = subprocess.run([sys.executable, "-I", "-B", str(SCRIPT), "--worker", *argv[1:]], env=env)
            return 0 if proc.returncode == 0 else 3
        a, b = (json.loads(path.read_bytes()) for path in (args.first, args.second))
        result = compare(a, b, args.mode)
        status, differences = result["status"], result["differing_keys"]
        print(status + (" " + ", ".join(differences) if differences else ""))
        return {"EQUAL": 0, "DIFFERENT": 1, "NOT COMPARABLE": 2}[status]
    except Exception as exc:
        print(f"REFUSED {exc}", file=sys.stderr)
        return 3


if __name__ == "__main__":
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(SCRIPT.parent))
    sys.exit(_main())
