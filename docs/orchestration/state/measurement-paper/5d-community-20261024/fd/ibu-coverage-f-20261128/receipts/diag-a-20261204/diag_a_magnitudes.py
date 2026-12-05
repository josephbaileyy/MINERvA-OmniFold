"""IBUCOV-F diagnostic (a): how far apart are the CPU pilot's and the GPU repro's central_G18 products?

The director's ruling of 2026-12-04 approved this as a local diagnostic with magnitudes only. It reports:
- the max |delta| and max relative delta of xsec;
- how many elements are over 1e-12, 1e-9 and 1e-6 relative;
- which meta `controls` keys differ, each with its max relative delta.
It reports no grade, no pass count and no label: boolean leaves (the pass flags) are not compared, and non-numeric
leaves are reported only as "differs". deploy_head (two commit shas) is recorded, because the bound comparator
compares it.

Run with no arguments:
  python3 -I -B diag_a_magnitudes.py
It checks both inputs' sha256 before opening them. It writes diag-a-output.json next to itself with O_EXCL, so it
never overwrites, and prints only that path and the output's sha256.
"""
import hashlib
import io
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
RECEIPTS = HERE.parent
CPU_NPZ = RECEIPTS / "connects-20261202/fetch-pilot-20261203T041251Z/pilot/central_G18.npz"
GPU_NPZ = RECEIPTS / "connects-20261204/fetch-repro-20261204T002721Z/gpu/central_G18.npz"
CPU_SHA = "7f79580cb7e500cd6fe2a28ffb4d0bf6ab52cb405ef10532a13181b8d14dfedc"   # pilot/SHA256SUMS, job 62468058
GPU_SHA = "c2cb47206f4987487187b167c732072e5d030ca4b4934273209509a6d3832f01"   # gpu/SHA256SUMS-62555107
OUT = HERE / "diag-a-output.json"
THRESHOLDS = (1e-12, 1e-9, 1e-6)


def sha256(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def load(raw: bytes) -> dict:
    with np.load(io.BytesIO(raw), allow_pickle=False) as z:
        if set(z.files) != {"ks", "xsec", "meta"}:
            raise SystemExit("REFUSED: npz keys %s" % sorted(z.files))
        return {k: z[k] for k in z.files}


def rel(a, b):
    """|a-b| / max(|a|, |b|), elementwise, 0 where both are 0."""
    a, b = np.asarray(a, dtype=np.float64), np.asarray(b, dtype=np.float64)
    d = np.abs(a - b)
    m = np.maximum(np.abs(a), np.abs(b))
    out = np.zeros_like(d)
    nz = m > 0
    out[nz] = d[nz] / m[nz]
    return out


def xsec_magnitudes(x, y) -> dict:
    if x.dtype != y.dtype or x.shape != y.shape:
        raise SystemExit("REFUSED: xsec dtype/shape %s %s / %s %s" % (x.dtype, x.shape, y.dtype, y.shape))
    fin = np.isfinite(x) & np.isfinite(y)
    a, b = x[fin].astype(np.float64), y[fin].astype(np.float64)
    r = rel(a, b)
    return {
        "dtype": str(x.dtype), "shape": list(x.shape), "n_elements": int(x.size),
        "n_nonfinite_cpu": int(np.sum(~np.isfinite(x))), "n_nonfinite_gpu": int(np.sum(~np.isfinite(y))),
        "n_unequal": int(np.sum(x != y)),
        "max_abs_delta": float(np.max(np.abs(a - b))) if a.size else 0.0,
        "max_rel_delta": float(np.max(r)) if r.size else 0.0,
        "n_rel_over": {"%g" % t: int(np.sum(r > t)) for t in THRESHOLDS},
    }


def leaves(obj, path=""):
    """Yield (path, value) for every leaf; lists are indexed, dicts keyed."""
    if isinstance(obj, dict):
        for k in sorted(obj):
            yield from leaves(obj[k], "%s/%s" % (path, k))
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            yield from leaves(v, "%s[%d]" % (path, i))
    else:
        yield path, obj


def controls_magnitudes(ca: dict, cb: dict) -> dict:
    """Per top-level control key: whether any compared leaf differs, its max relative delta over numeric leaves,
    and the differing leaf paths. Booleans are skipped; other non-numeric leaves only say "differs"."""
    out = {}
    for key in sorted(set(ca) | set(cb)):
        if key not in ca or key not in cb:
            out[key] = {"differs": True, "missing_on": "cpu" if key not in ca else "gpu"}
            continue
        la, lb = dict(leaves(ca[key])), dict(leaves(cb[key]))
        diff, mx = {}, 0.0
        for p in sorted(set(la) | set(lb)):
            if p not in la or p not in lb:
                diff[p] = "missing on %s" % ("cpu" if p not in la else "gpu")
                continue
            u, v = la[p], lb[p]
            if isinstance(u, bool) or isinstance(v, bool):
                continue
            if isinstance(u, (int, float)) and isinstance(v, (int, float)):
                if u != v:
                    r = float(rel(u, v)) if np.isfinite(u) and np.isfinite(v) else float("nan")
                    diff[p] = r
                    mx = max(mx, r) if r == r else mx
            elif json.dumps(u, sort_keys=True) != json.dumps(v, sort_keys=True):
                diff[p] = "differs"
        out[key] = {"differs": bool(diff), "max_rel_delta": mx, "differing_leaves": diff}
    return out


def diagnose(cpu_raw: bytes, gpu_raw: bytes) -> dict:
    a, b = load(cpu_raw), load(gpu_raw)
    ks_equal = a["ks"].dtype == b["ks"].dtype and a["ks"].shape == b["ks"].shape and \
        a["ks"].tobytes() == b["ks"].tobytes()
    res = {"ks_equal": bool(ks_equal)}
    if not ks_equal:
        return res
    res["xsec"] = xsec_magnitudes(a["xsec"], b["xsec"])
    ma, mb = json.loads(str(a["meta"])), json.loads(str(b["meta"]))
    res["controls"] = controls_magnitudes(ma.get("controls", {}), mb.get("controls", {}))
    res["deploy_head"] = {"cpu": ma.get("deploy_head"), "gpu": mb.get("deploy_head")}
    return res


def main() -> int:
    if len(sys.argv) != 1:
        raise SystemExit("REFUSED: diag_a_magnitudes.py takes no arguments")
    cpu_raw, gpu_raw = CPU_NPZ.read_bytes(), GPU_NPZ.read_bytes()
    for name, raw, want in (("cpu", cpu_raw, CPU_SHA), ("gpu", gpu_raw, GPU_SHA)):
        if sha256(raw) != want:
            raise SystemExit("REFUSED: %s npz sha256 %s != %s" % (name, sha256(raw), want))
    res = diagnose(cpu_raw, gpu_raw)
    rec = {"diagnostic": "IBUCOV-F (a) magnitudes, director ruling 2026-12-04",
           "script_sha256": sha256(Path(__file__).read_bytes()),
           "inputs": {"cpu": {"path": str(CPU_NPZ.relative_to(RECEIPTS)), "sha256": CPU_SHA, "job": "62468058"},
                      "gpu": {"path": str(GPU_NPZ.relative_to(RECEIPTS)), "sha256": GPU_SHA, "job": "62555107"}},
           "numpy": np.__version__, "utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
           "result": res}
    body = (json.dumps(rec, indent=1, sort_keys=True) + "\n").encode()
    fd = os.open(OUT, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644)
    with os.fdopen(fd, "wb") as f:
        f.write(body)
    print("wrote %s sha256 %s" % (OUT.name, sha256(body)))
    return 0 if res["ks_equal"] else 3


if __name__ == "__main__":
    sys.exit(main())
