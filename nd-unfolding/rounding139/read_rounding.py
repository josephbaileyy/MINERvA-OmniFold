#!/usr/bin/env python3
"""How far rounding of the stored data inputs moves the sixteen cells at 139.57 MeV (App. D.1; the director's ruling D1-ROUNDING-139-1222).

    python3 -B read_rounding.py --results DIR --out FILE.json

DIR is small139's unpacked run folder. Exactly three of its files are opened: the control and the rounding repeats with seeds 1 and 2. Per cell, as at
135 MeV (a3r16_analyze.py): the shift of each repeat from the control, over the cell's statistical error, over its reported standard deviation, and in
percent of its cross section; the larger of the two repeats counts. The two tolerances are those set at 135 MeV: a median of 0.3 and a maximum of 1.0
statistical errors.

Before that, the formulas must give the committed 135 MeV summaries from the committed 135 MeV shifts, and the control must be version 2's result.

MEASURES: the rounding shifts of version 2's sixteen cells. PRELIMINARY. CANNOT AUTHORIZE: a sentence of the note, or reading the other 18 repeats.
"""
import argparse
import hashlib
import io
import json
import sys
from pathlib import Path

import numpy as np

REPO = next(p for p in Path(__file__).resolve().parents if (p / "nd-unfolding").is_dir())
sys.path.insert(0, str(REPO / "nd-unfolding"))
import s1_assemble  # noqa: E402

CELLS = [f"R{c:02d}" for c in range(16)]
STATE = "docs/orchestration/state/"
PINNED = {  # name: (path in the repository, sha256)
    "errors": (STATE + "v2-5d-20261222/s1/readout/s1_assembly.json", "5f0667c7004e3279865d50c272cfb333c93d9c61764c54787308ada4701a0445"),
    "block": (STATE + "v2-5d-20261222/fd/with-vf/block/vf_block.npz", "c3261d16e17b067cc40218abf3b9d5c89d28da599f457c16f7c9bba5a7ff2e8b"),
    "old": (STATE + "s5e/cand/a3-r16-rounding-20261128/receipts/run2/record.json", "a210fc8bb6593fb984a4cb91a6644ba5fc7d731eba960a6c9393e6079b669f1d"),
    "cells": ("nd-unfolding/pv-ladder/readouts/h2_definition.json", "b67907615fe2e903e60ae6caa1c141fa007676c0a1b3ae9f42490d331bfdda89"),
}
TOTAL = "C_total_plus_C_resp_plus_C_PL5D_plus_DeltaC_e"
LIST_SHA = "996f7a4aafaa9ba11d6beacb25cadba94fc106597a217a3d7fd466211fbc1f0f"
FILES = {None: "out/control/data_b-_j-.npz", 1: "out/num/data_b-_j1.npz", 2: "out/num/data_b-_j2.npz"}
TOLERANCES = {"median": 0.3, "max": 1.0}
META = {"input_npz_sha256": "3fcf34c28da5c79ed174a87b2e4342a37d448c64721712c09333402e7685aa0f", "bootstrap_seed": None}


def digest(b):
    return hashlib.sha256(b).hexdigest()


def pinned(name):
    path, want = PINNED[name]
    b = (REPO / path).read_bytes()
    if digest(b) != want:
        raise SystemExit(f"STOP {path}: another sha256")
    return b


def summary(x):
    return {"median": float(np.median(x)), "max": float(x.max()), "cell": CELLS[int(x.argmax())]}


def readings(delta, f, stat, total):
    """``delta`` (repeats, 16); the rest (16,)."""
    if not all(np.all(np.isfinite(x)) for x in (delta, f, stat, total)) or not all(np.all(x > 0) for x in (f, stat, total)):
        raise SystemExit("STOP a number that is not finite, or an error or cross section that is not positive")
    per = {k: np.abs(delta / s).max(0) for k, s in (("over_statistical_error", stat), ("over_reported_sd", total), ("percent_of_cross_section", f / 100))}
    return {k: {**summary(v), "per_cell": v.tolist()} for k, v in per.items()}


def old_control():
    """The same formulas on the committed shifts of 135 MeV give the committed summaries."""
    r = json.loads(pinned("old"))["readings"]
    got = readings(*(np.array(r[k], float) for k in ("delta_cm2", "f", "sigma_data", "sigma_tot")))
    for k, old in (("over_statistical_error", "R4_over_sigma_data"), ("over_reported_sd", "R2_z_over_sigma_tot"), ("percent_of_cross_section", "R3_pct_of_f")):
        if not all(np.isclose(got[k][s], r[old][s], rtol=1e-12, atol=0) for s in ("median", "max")) or got[k]["cell"] != r[old]["argmax"]:
            raise SystemExit(f"STOP the 135 MeV control: {k}")
    return {k: {s: v[s] for s in ("median", "max", "cell")} for k, v in got.items()}


def products(folder, U):
    """The sixteen cells of the control and the two repeats."""
    raw = (folder / "products.sha256").read_bytes()
    if digest(raw) != LIST_SHA:
        raise SystemExit("STOP products.sha256 is another list")
    listed = dict(reversed(ln.split("  ")) for ln in raw.decode().splitlines())
    out = {}
    for j, name in FILES.items():
        b = (folder / name).read_bytes()
        if digest(b) != listed[name]:
            raise SystemExit(f"STOP {name}: another sha256 than in the list")
        with np.load(io.BytesIO(b), allow_pickle=False) as z:
            m, x = json.loads(str(z["meta"])), np.asarray(z["xsec_flat"], float)
        bad = [k for k, v in (META | {"jitter_seed": j}).items() if k not in m or m[k] != v]
        if bad:
            raise SystemExit(f"STOP {name}: {', '.join(bad)}")
        out[j] = U @ x
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0], allow_abbrev=False)
    ap.add_argument("--results", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    old = old_control()
    pinned("cells")
    errors = json.loads(pinned("errors"))
    with np.load(io.BytesIO(pinned("block")), allow_pickle=False) as z:
        f, C = np.asarray(z["f"], float), np.asarray(z[TOTAL], float)
    if [c["cell"] if isinstance(c, dict) else c for c in errors["cells"]] != CELLS or f.shape != (16,) or C.shape != (16, 16):
        raise SystemExit("STOP the sixteen cells are not R00 to R15 in order")
    got = products(a.results, s1_assemble.functional_matrix(s1_assemble.fine_map(REPO / PINNED["cells"][0])))
    off = float(np.max(np.abs(got[None] / f - 1)))
    if off > 1e-12:
        raise SystemExit("STOP the control is not version 2's result in the sixteen cells")
    res = {"schema": "rounding139/1", "status": "PRELIMINARY", "definition": "139", "jitter_seeds": [1, 2], "cells": CELLS,
           "readings": readings(np.array([got[1] - got[None], got[2] - got[None]]), f, np.array(errors["relative_sigma"]["stat"], float) * f, np.sqrt(np.diag(C))),
           "tolerances_statistical_errors": TOLERANCES, "control_135": old, "control_over_version_2_minus_1": off,
           "inputs_sha256": {"products.sha256": LIST_SHA} | {PINNED[k][0]: digest(pinned(k)) for k in PINNED}, "program_sha256": digest(Path(__file__).read_bytes())}
    r = res["readings"]["over_statistical_error"]
    res["exceeds"] = {k: r[k] > t for k, t in TOLERANCES.items()}
    with open(a.out, "x") as fh:
        fh.write(json.dumps(res, indent=1) + "\n")
    print(json.dumps({"exceeds": res["exceeds"], **{k: {s: v[s] for s in ("median", "max", "cell")} for k, v in res["readings"].items()}, "135": old}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
