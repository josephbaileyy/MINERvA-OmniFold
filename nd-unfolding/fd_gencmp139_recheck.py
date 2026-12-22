#!/usr/bin/env python3
"""Two of the findings quoted in fd_gencmp.py's labels, made at DEF 135, redone at DEF 139 from arrays already gathered.

    fd_gencmp139_recheck.py --refs DIR/refs.json --out FILE

1. GENIE hydrogen's statistical error against NuWro carbon's (MP3-B gate B4, variant C; "21 cells above 1/3, worst 1.41"), on the
   109 J cells: sqrt(U^2 sumw2_H1) / ((12/13) sqrt(U^2 sumw2_C12)), as mp3b_eval.py has it (its H per nucleon is 13 x xsec_H1).
2. The shift of GiBUU's CH prediction between its two hydrogen weights (MP3-C's bias check, "<= 0.1 sigma_c"), on the 72 J cells:
   (1/13) U (x_H,alt - x_H,frozen) over sigma_c. MIXED: a 139 shift over the 135 sigma_c (reading a, the SD of GiBUU's simulated
   calibration ensemble in the 135 analysis; there is no 139 one here).

Each first reproduces its committed 135 numbers from the committed 135 arrays; if one does not, nothing at 139 is computed (exit 3).
THE CELLS ARE THE 135 ANALYSIS'S REPORTED CELLS (docs/orchestration/state/s5c/contract.json). If version 2 reports a different set,
both must be redone on that set. Reads no measured value. MEASURES: arithmetic. CANNOT AUTHORIZE: a claim or paper text.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

ND = Path(__file__).resolve().parent
if str(ND) not in sys.path:
    sys.path.append(str(ND))
import s5p_joint as sj  # noqa: E402

REPO = ND.parent
P1 = REPO / "docs/orchestration/state/measurement-paper/phase1"
CONTRACT = REPO / "docs/orchestration/state/s5c/contract.json"
IN135 = {"nuwro": P1 / "mp3b/runA/out_r2/build_k1/mp3b_fine_nuwro.npz", "genie_h": P1 / "mp3a/out/build/mp3a_fine_genie_cv.npz",
         "gibuu": P1 / "mp3c/out_b/bcheck/mp3c_fine_gibuu_frozen.npz", "gibuu_alt": P1 / "mp3c/out_b/bcheck/mp3c_fine_gibuu_alt.npz"}
RECORDS = {"b4": P1 / "mp3b/runA/out/eval_mixed/mp3b_results.json", "bias": P1 / "mp3c/out_b/bcheck/mp3c_bcheck.json"}
REFS = {"nuwro": "NUWRO_NPZ", "genie_h": "GENIE_H_NPZ", "gibuu": "GIBUU_NPZ", "gibuu_alt": "GIBUU_ALT_NPZ"}
BOUND, RTOL = 1 / 3, 1e-12
CELLS = "the 135 analysis's reported cells; if version 2 reports a different set, this must be redone on that set"


class Failed(Exception):
    pass


def sha(p) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def b4(U, names, nuwro, genie_h):
    c = 12 / 13 * np.sqrt((U ** 2) @ nuwro["sumw2_C12_frozen"])
    ratio = np.sqrt((U ** 2) @ genie_h["sumw2_H1"]) / c
    if not np.isfinite(ratio).all():
        raise Failed("a cell has no carbon error")
    n = (U > 0).astype(float) @ genie_h["nevt_H1"]
    w = int(np.argmax(ratio))
    return ratio, {"n_cells": len(names), "median_ratio": float(np.median(ratio)), "worst_cell": names[w], "worst_ratio": float(ratio[w]),
                   "cells_above_one_third": [names[i] for i in np.flatnonzero(ratio > BOUND)], "n_cells_above_one_third": int((ratio > BOUND).sum()),
                   "n_cells_without_hydrogen_events": int((n == 0).sum()), "met": bool((ratio <= BOUND).all())}


def shift(U, gibuu, alt):
    f, a = U @ gibuu["xsec_H"] / 13, U @ alt["xsec_H"] / 13
    return a - f, f


def over(delta, sd, names):
    z = np.abs(delta) / sd
    w = int(np.argmax(z))
    return {"max_abs": float(z[w]), "worst_cell": names[w], "median_abs": float(np.median(z)), "bound": 0.1, "within_bound": bool(z[w] <= 0.1)}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--refs", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    if a.out.exists():
        raise SystemExit(f"STOP {a.out} exists")
    refs = json.loads(a.refs.read_text())
    in139 = {k: refs["files"][v] for k, v in REFS.items()}
    supported = json.loads(CONTRACT.read_text())["measurement"]["partition_J"]["supported_cells"]
    U, names, pz = sj.j_matrix({}, supported)
    dom = np.asarray(pz) <= 1
    rec = {k: json.loads(p.read_text()) for k, p in RECORDS.items()}
    try:
        for k, r in in139.items():
            if sha(r["path"]) != r["sha256"]:
                raise Failed(f"{r['path']} is not the file refs.json names")
        z135 = {k: np.load(p, allow_pickle=True) for k, p in IN135.items()}
        z139 = {k: np.load(r["path"], allow_pickle=True) for k, r in in139.items()}
        # controls: the committed 135 numbers, from the committed 135 arrays
        ratio, old = b4(U, names, z135["nuwro"], z135["genie_h"])
        g, want = rec["b4"]["gates"]["B4"], np.asarray(rec["b4"]["b4_cells"]["ratio"], float)
        if not (np.allclose(ratio, want, rtol=RTOL, atol=0) and old["cells_above_one_third"] == g["cells_ratio_gt_bound"]
                and old["worst_cell"] == g["worst_cell"] and len(names) == g["n_cells"]):
            raise Failed("the 135 B4 record is not reproduced")
        c = rec["bias"]["cells"]
        d135, h135 = shift(U, z135["gibuu"], z135["gibuu_alt"])
        dw, za = np.asarray(c["delta"], float), np.asarray(c["z_a_sd_null_result"], float)
        if c["names"] != names or c["in_domain"] != dom.tolist() or not (np.abs(d135 - dw)[dom] <= RTOL * np.abs(h135[dom])).all():
            raise Failed("the 135 bias-check shifts are not reproduced")
        d139, h139 = shift(U, z139["gibuu"], z139["gibuu_alt"])
        use = dom & (dw != 0)                       # sigma_c is the record's own shift over its own pull
        if (d139[dom & ~use] != 0).any():
            raise Failed("a cell with no 135 shift, so no recorded sigma_c, has a 139 shift")
        sd, nm = dw[use] / za[use], [n for n, u in zip(names, use) if u]
        o135 = over(d135[use], sd, nm)
        if abs(o135["max_abs"] / rec["bias"]["delta_over_sigma"]["a_sd_null_result"]["max_abs"] - 1) > 1e-8 or o135["worst_cell"] != rec["bias"]["worst_cell"]:
            raise Failed("the 135 bias check's largest pull is not reproduced")
        _, new = b4(U, names, z139["nuwro"], z139["genie_h"])
    except Failed as e:
        print(f"STOP {e}")
        return 3
    rel = [np.abs(d[use] / h[use]).max() for d, h in ((d135, h135), (d139, h139))]
    out = {"schema": "fd-gencmp139-recheck/1", "label": "PRELIMINARY (not released)", "cells": CELLS,
           "genie_hydrogen_error": {"what": "GENIE hydrogen's statistical error over NuWro carbon's, 109 J cells", "135 (reproduced)": old, "139": new},
           "gibuu_bias": {"what": "MIXED: shift at the named definition over the 135 sigma_c (no 139 sigma_c exists here), 72 J cells",
                          "n_cells": int(dom.sum()), "n_cells_without_a_shift": int((dom & ~use).sum()), "135 (reproduced)": o135,
                          "139 shift over 135 sigma_c": over(d139[use], sd, nm),
                          "largest_shift_relative_to_hydrogen": {"135": float(rel[0]), "139": float(rel[1])}},
           "inputs": {**{f"135 {k}": {"path": str(p.relative_to(REPO)), "sha256": sha(p)} for k, p in {**IN135, **RECORDS, "cells": CONTRACT}.items()},
                      **{f"139 {k}": r for k, r in in139.items()}}, "script_sha256": sha(__file__), "numpy": np.__version__}
    a.out.write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps({k: out[k] for k in ("genie_hydrogen_error", "gibuu_bias")}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
