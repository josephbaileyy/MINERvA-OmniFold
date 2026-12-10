#!/usr/bin/env python3
"""Fix study step (iii)'s rerun: the read of the rerun root, and the witness that the rerun repeats job 62947303.

The compute-director ruled on 2026-12-10: one rerun, a pure repeat, not a second draw. The bound analyzer,
fb_pilot_s_analyze.py at the deploy's pin, is imported unchanged from --deploy. Only its declared root differs; the
bound main() has no argument for it, so this file passes root_declared explicitly.

    fb_pilot_s_rerun_read.py read --runs ROOT --stage STAGE --job-status JSON --job ID --deploy D --pin SHA --out JSON
    fb_pilot_s_rerun_read.py witness --old ROOT_62947303 --new ROOT_RERUN

The witness: 62947303's root holds only round 1's products (A0R, the E1/E2/E3 bases and E1 jitters 1-4) and the edges.
Every file under its edges/ must be byte-equal in the rerun. Every product and sidecar under its runs/ must exist in
the rerun and be equal:
- a .npz product: every array equal in dtype, shape and bytes, and its meta JSON equal except the VOLATILE keys. The
  bytes of a compressed npz carry zip timestamps, so they differ by construction;
- a .pfb.json sidecar or a .trace.json.gz trace: equal JSON except the VOLATILE keys and product_sha256 (that names
  the product's bytes);
- any other file: byte-equal.
Any difference is a STOP (exit 3), with every difference listed. VOLATILE is a closed list: the job's identity and
timings. A field outside it that differs is a STOP for the compute-director, never a pass.
"""
import argparse
import gzip
import hashlib
import json
import os
import sys
from pathlib import Path

import numpy as np

ROOT_RERUN = "/pscratch/sd/j/josephrb/pfbs-20261210"
VOLATILE = frozenset({"slurm_job", "slurm_step", "seconds_load", "seconds_unfold", "gate_seconds"})
SIDECAR_EXTRA = frozenset({"product_sha256"})


def bound_analyzer(deploy: Path):
    sys.path.insert(0, str(Path(deploy) / "nd-unfolding"))
    import fb_pilot_s_analyze as fb  # noqa: E402  the bound file, at the deploy's pin
    return fb


def read_main(argv) -> int:
    ap = argparse.ArgumentParser(prog="fb_pilot_s_rerun_read.py read")
    for k in ("--runs", "--stage", "--job-status", "--deploy", "--out"):
        ap.add_argument(k, type=Path, required=True)
    ap.add_argument("--job", required=True)
    ap.add_argument("--pin", required=True)
    a = ap.parse_args(argv)
    fb = bound_analyzer(a.deploy)
    why = fb.out_problem(a.out, a.stage, a.runs)
    if why:
        raise SystemExit(f"[FAIL] {why}")
    try:
        status = json.loads(a.job_status.read_text())
    except fb.UNREADABLE as exc:
        raise SystemExit(f"[FAIL] the job status {a.job_status} is unreadable ({exc!r})")
    out = fb.analyze(a.runs, a.stage, status, a.job, a.deploy, a.pin, status_path=a.job_status,
                     root_declared=ROOT_RERUN)
    fb.write_new(a.out, json.dumps(out, indent=1, ensure_ascii=False, allow_nan=False) + "\n")
    print(json.dumps({"outcome": out["outcome"]}, ensure_ascii=False))
    return 0


def strip(obj, drop: frozenset):
    if isinstance(obj, dict):
        return {k: strip(v, drop) for k, v in obj.items() if k not in drop}
    if isinstance(obj, list):
        return [strip(v, drop) for v in obj]
    return obj


def json_diff(a, b, where: str, out: list) -> None:
    if isinstance(a, dict) and isinstance(b, dict):
        for k in sorted(set(a) | set(b)):
            if k not in a or k not in b:
                out.append(f"{where}.{k}: present on one side only")
            else:
                json_diff(a[k], b[k], f"{where}.{k}", out)
    elif isinstance(a, list) and isinstance(b, list) and len(a) == len(b):
        for i, (x, y) in enumerate(zip(a, b)):
            json_diff(x, y, f"{where}[{i}]", out)
    elif a != b or type(a) is not type(b):
        out.append(f"{where}: {json.dumps(a, default=str)[:80]} != {json.dumps(b, default=str)[:80]}")


def npz_diff(old: Path, new: Path, rel: str) -> list:
    out = []
    with np.load(old, allow_pickle=False) as a, np.load(new, allow_pickle=False) as b:
        keys_a, keys_b = set(a.files), set(b.files)
        for k in sorted(keys_a ^ keys_b):
            out.append(f"{rel}:{k}: array present on one side only")
        for k in sorted(keys_a & keys_b):
            x, y = a[k], b[k]
            if k == "meta":
                json_diff(strip(json.loads(str(x)), VOLATILE), strip(json.loads(str(y)), VOLATILE), f"{rel}:meta", out)
            elif x.dtype != y.dtype or x.shape != y.shape or x.tobytes() != y.tobytes():
                out.append(f"{rel}:{k}: array differs (dtype {x.dtype}/{y.dtype}, shape {x.shape}/{y.shape})")
    return out


def load_json(p: Path):
    if p.name.endswith(".gz"):
        with gzip.open(p, "rt") as fh:
            return json.load(fh)
    return json.loads(p.read_text())


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def files_under(root: Path, sub: str) -> list:
    base = root / sub
    return sorted(str(p.relative_to(root)) for p in base.rglob("*") if p.is_file() and ".partial" not in p.name)


def witness(old: Path, new: Path) -> dict:
    diffs, compared = [], 0
    edges = files_under(old, "edges")
    runs = files_under(old, "runs")
    if not edges or not runs:
        diffs.append(f"the old root {old} has no edges/ or no runs/ files: nothing to witness")
    for rel in edges + runs:
        a, b = old / rel, new / rel
        if not b.is_file():
            diffs.append(f"{rel}: missing in the rerun")
            continue
        compared += 1
        try:
            if rel.startswith("runs/") and rel.endswith(".npz"):
                diffs.extend(npz_diff(a, b, rel))
            elif rel.startswith("runs/") and (rel.endswith(".pfb.json") or rel.endswith(".trace.json.gz")):
                json_diff(strip(load_json(a), VOLATILE | SIDECAR_EXTRA), strip(load_json(b), VOLATILE | SIDECAR_EXTRA),
                          rel, diffs)
            elif sha(a) != sha(b):
                diffs.append(f"{rel}: bytes differ")
        except (OSError, ValueError, KeyError) as exc:
            diffs.append(f"{rel}: unreadable ({exc!r})")
    return {"witness": "STOP" if diffs else "EQUAL", "compared": compared, "edges": len(edges), "runs": len(runs),
            "volatile": sorted(VOLATILE), "diffs": diffs}


def witness_main(argv) -> int:
    ap = argparse.ArgumentParser(prog="fb_pilot_s_rerun_read.py witness")
    ap.add_argument("--old", type=Path, required=True)
    ap.add_argument("--new", type=Path, required=True)
    a = ap.parse_args(argv)
    rec = witness(a.old, a.new)
    print(json.dumps(rec, indent=1))
    return 0 if rec["witness"] == "EQUAL" else 3


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] == ["read"]:
        return read_main(argv[1:])
    if argv[:1] == ["witness"]:
        return witness_main(argv[1:])
    raise SystemExit("usage: fb_pilot_s_rerun_read.py read|witness ...")


if __name__ == "__main__":
    raise SystemExit(main())
