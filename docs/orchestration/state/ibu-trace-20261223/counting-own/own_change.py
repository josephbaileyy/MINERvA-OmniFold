#!/usr/bin/env python3
"""How much the counting of out-of-phase-space events changes our own 2D results (PLAN.md). Saved results only.

  python3 -I -B own_change.py --controls    the known totals, nothing per bin
  python3 -I -B own_change.py               everything in the plan, as JSON

Inputs and their pins are those of ../trace/trace2d.py. A failed control exits 8 and prints nothing per bin; a wrong input file exits 7.
"""
import argparse
import importlib.util
import io
import json
import sys
import tarfile
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("trace2d", HERE.parent / "trace/trace2d.py")
T = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(T)

KNOWN = {"er_off": (2.1214359185060605, 0.9345305844717132), "er_R": (2.2124051854128237, 0.9212041783411575),
         "ibu_off": (0.5380500348740507, 1.1303282687868623), "ibu_R": (0.19545146855139567, 1.0954325086343704),
         "ibu_RN": (0.20530466618808263, 1.0175974657026932)}   # score.json.txt: chi2 per bin, and the true 40-60 column over the published one
PAIRS = {"separate 2D unfolding, R": ("er_off", "er_R"), "binned IBU, R": ("ibu_off", "ibu_R"), "binned IBU, R and N": ("ibu_off", "ibu_RN")}
SIGMA, TOTAL = 0.5, 0.01


def load():
    import uproot
    d = T.load()                                                                 # pins, edges and the published result
    a = T.arms(d)
    x = {"ibu_off": a["off"], "ibu_R": a["R"], "ibu_RN": a["RN"]}
    with tarfile.open(T.PINS["archive"][0]) as t:
        for c in ("off", "R"):
            with uproot.open(io.BytesIO(t.extractfile(f"units/{c}/er.root").read())) as f:
                h = f["hXSec2D"]
                if not (np.allclose(h.axes[0].edges(), d["pt"]) and np.allclose(h.axes[1].edges(), d["pz"])):
                    raise SystemExit("STOP: the 2D unfolding's bin edges are not the paper's")
                x[f"er_{c}"] = h.values().ravel()
    area = np.outer(np.diff(d["pt"]), np.diff(d["pz"])).ravel()
    return x, d["pub"], T.Metric(d["cov"]), area


def controls(x, pub, m, area):
    out = {"cells": {"value": m.n, "pass": m.n == 205}}
    last = m.mask & (np.arange(len(pub)) % T.NPZ == T.NPZ - 1)
    for k, (chi2, column) in KNOWN.items():
        a, b = m.chi2(x[k] - pub) / m.n, float((area * x[k])[last].sum() / (area * pub)[last].sum())
        out[k] = {"chi2_per_cell": a, "column_40_60": b, "pass": abs(a / chi2 - 1) <= 1e-9 and abs(b / column - 1) <= 1e-9}
    return out


def change(old, new, m, area):
    """The cells where the published result is reported, 205 in the real files."""
    k = m.cells
    if not (old[k] > 0).all():
        raise SystemExit("STOP: a reported cell is empty in one of our results")
    rel, sig = new[k] / old[k] - 1, (new[k] - old[k]) / np.sqrt(np.diag(m.V))
    top, far = int(np.argmax(np.abs(rel))), int(np.argmax(np.abs(sig)))
    cols = {}
    for j in range(T.NPZ):
        c = k[k % T.NPZ == j]
        if len(c):
            cols[str(j)] = float((area * new)[c].sum() / (area * old)[c].sum() - 1)
    d = new - old
    total = float((area * new)[k].sum() / (area * old)[k].sum() - 1)
    return {"total": total, "median_size": float(np.median(np.abs(rel))), "cells_above": {str(p): int((np.abs(rel) > p).sum()) for p in (0.01, 0.02, 0.05)},
            "largest": {"cell": [int(k[top] // T.NPZ), int(k[top] % T.NPZ)], "change": float(rel[top])},
            "largest_in_published_uncertainties": {"cell": [int(k[far] // T.NPZ), int(k[far] % T.NPZ)], "value": float(sig[far])},
            "cells_above_half_uncertainty": int((np.abs(sig) > SIGMA).sum()), "cells_above_one_uncertainty": int((np.abs(sig) > 1).sum()),
            "chi2_of_the_change_per_cell": m.chi2(d) / m.n, "columns": cols, "cells": {f"{int(c // T.NPZ)},{int(c % T.NPZ)}": [float(r), float(s)] for c, r, s in zip(k, rel, sig)},
            "reading": "MATTERS" if (np.abs(sig) > SIGMA).any() or abs(total) > TOTAL else "SMALL"}


def main(argv=None):
    ap = argparse.ArgumentParser(allow_abbrev=False)
    ap.add_argument("--controls", action="store_true")
    a = ap.parse_args(argv)
    x, pub, m, area = load()
    out = {"schema": "ibu-counting-own/1", "controls": controls(x, pub, m, area)}
    ok = all(c["pass"] for c in out["controls"].values())
    if ok and not a.controls:
        out["changes"] = {name: change(x[o], x[n], m, area) for name, (o, n) in PAIRS.items()}
    print(json.dumps(out, indent=1))
    return 0 if ok else 8


if __name__ == "__main__":
    sys.exit(main())
