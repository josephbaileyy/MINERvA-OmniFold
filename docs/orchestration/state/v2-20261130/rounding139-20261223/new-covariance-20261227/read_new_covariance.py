#!/usr/bin/env python3
"""The rounding shifts of the sixteen cells relative to the reported uncertainty, with a new covariance (App. A.3; the director, 27 December 2026).

    python3 -B read_new_covariance.py --covariance FILE.npz --sha256 HEX --out FILE.json [--key NAME]

Only the uncertainty changes. The shifts come from the committed record rounding-139.json (the larger of two repeats, in percent of each cell's cross
section), so no result file is opened again. FILE.npz holds the cross sections `f` and the total covariance of the sixteen cells, as in vf_block.npz.

Before the new file is read, the same formula must give the committed values from the committed covariance. The new `f` must be the old one.

MEASURES: |shift| / reported standard deviation per cell, old and new. PRELIMINARY. CANNOT AUTHORIZE: a sentence of the note.
"""
import argparse
import hashlib
import io
import json
import sys
from pathlib import Path

import numpy as np

CELLS = [f"R{c:02d}" for c in range(16)]
STATE = "docs/orchestration/state/"
RECORD = (STATE + "v2-20261130/rounding139-20261223/rounding-139.json", "c7fcd77cf556898976ab23f2e7558c68631b95003f822c9d59c3165a17c352a4")
BLOCK = (STATE + "v2-5d-20261222/fd/with-vf/block/vf_block.npz", "c3261d16e17b067cc40218abf3b9d5c89d28da599f457c16f7c9bba5a7ff2e8b")
TOTAL = "C_total_plus_C_resp_plus_C_PL5D_plus_DeltaC_e"


def digest(b):
    return hashlib.sha256(b).hexdigest()


def read(path, want):
    b = Path(path).read_bytes()
    if digest(b) != want:
        raise SystemExit(f"STOP {path}: another sha256")
    return b


def block(b, key):
    with np.load(io.BytesIO(b), allow_pickle=False) as z:
        if key not in z.files or "f" not in z.files:
            raise SystemExit(f"STOP the covariance file has no {key} or no f; it has {', '.join(z.files)}")
        f, C = np.asarray(z["f"], float), np.asarray(z[key], float)
    if f.shape != (16,) or C.shape != (16, 16) or not (np.isfinite(f).all() and np.isfinite(C).all()):
        raise SystemExit("STOP f or the covariance has another shape, or a number that is not finite")
    if not (f > 0).all() or not (np.diag(C) > 0).all() or np.abs(C - C.T).max() > 1e-12 * np.abs(C).max():
        raise SystemExit("STOP a cross section or a variance that is not positive, or a covariance that is not symmetric")
    return f, C


def over_sd(percent, f, C):
    x = percent / 100 * f / np.sqrt(np.diag(C))
    return {"median": float(np.median(x)), "max": float(x.max()), "cell": CELLS[int(x.argmax())], "per_cell": x.tolist()}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0], allow_abbrev=False)
    ap.add_argument("--covariance", type=Path, required=True)
    ap.add_argument("--sha256", required=True)
    ap.add_argument("--key", default=TOTAL)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--repo", type=Path, default=Path.cwd())
    a = ap.parse_args(argv)
    record = json.loads(read(a.repo / RECORD[0], RECORD[1]))
    if record["cells"] != CELLS or record["definition"] != "139" or record["jitter_seeds"] != [1, 2]:
        raise SystemExit("STOP the record is not the test at 139.57 MeV with two repeats")
    percent = np.array(record["readings"]["percent_of_cross_section"]["per_cell"], float)
    f, C = block(read(a.repo / BLOCK[0], BLOCK[1]), TOTAL)
    old, was = over_sd(percent, f, C), record["readings"]["over_reported_sd"]
    if not np.allclose(old["per_cell"], was["per_cell"], rtol=1e-12, atol=0) or old["cell"] != was["cell"]:
        raise SystemExit("STOP the formula does not give the committed values from the committed covariance")
    f2, C2 = block(read(a.covariance, a.sha256), a.key)
    if np.abs(f2 / f - 1).max() > 1e-12:
        raise SystemExit("STOP the new file has other cross sections: only the uncertainty may change")
    res = {"schema": "rounding139-new-covariance/1", "status": "PRELIMINARY", "definition": "139", "cells": CELLS,
           "over_reported_sd": {"version_2_before": old, "new_covariance": over_sd(percent, f2, C2)}, "key": a.key,
           "inputs_sha256": {RECORD[0]: RECORD[1], BLOCK[0]: BLOCK[1], a.covariance.name: a.sha256}, "program_sha256": digest(Path(__file__).read_bytes())}
    with open(a.out, "x") as fh:
        fh.write(json.dumps(res, indent=1) + "\n")
    print(json.dumps({k: {s: v[s] for s in ("median", "max", "cell")} for k, v in res["over_reported_sd"].items()}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
