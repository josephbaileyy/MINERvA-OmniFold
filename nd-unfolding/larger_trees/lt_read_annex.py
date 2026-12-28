#!/usr/bin/env python3
"""The annex's reading (section 2 of ANNEX-step1.md): what larger trees do to the regressor for missed events.

    lt_read_annex.py --run-dir RUN --grade grade.json --grade-sha256 SHA --spectra spectra.json --spectra-sha256 SHA \
        --out annex.json

It runs after all three parts of ``lt_read.py`` and changes nothing there. COVFIX and tune-generator lanes: do NOT open this file.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import lt_probe as L  # noqa: E402
import lt_read as R  # noqa: E402

ANNEX_SHA256 = "70c06fd3770194aaf9076c83411a2228c68b29ff82bd53ebfe27007a52b4cbdb"
LIMIT = 1.0  # percent of the cell's true cross section
READINGS = {  # truth -> (cell, small trees' mean over eight splits, margin for two splits), percent; the annex's table
    "gibuu": (2, 1.78, 0.20), "q3": (11, -2.06, 0.24), "nuwro": (10, -1.57, 0.30)}
SEEDS = (L.PRIMARY, L.SPLITS[0])


def missed_error(p: dict) -> np.ndarray:
    """E_OD at the last iteration: the missed events' weight minus their true weight, percent of the cell's truth."""
    true = L.MA.to_cells(p, p["wtr_det"] + p["wtr_miss"])
    if not np.all(true > 0):
        raise R.Refused("a cell's true cross section is not positive")
    return 100 * L.MA.to_cells(p, p["wtpull_miss"][-1] - p["wtr_miss"]) / true


def word(a: float, b: float, margin: float) -> str:
    """The annex's fixed wording from the two larger-tree splits."""
    mean = abs(a + b) / 2
    if abs(a - b) > 2 * margin:
        return "larger trees scatter more than small ones"
    if mean + margin < LIMIT:
        return "back inside 1%"
    return "still outside" if mean - margin > LIMIT else "can't tell"


def annex(run: Path, graded: dict) -> dict:
    P = R.Products(run, graded["lost"])
    if P.sums != graded["product_sha256"]:
        raise R.Refused("the products are not the graded ones")
    bad = P.voided("annex")
    if bad:
        raise R.Refused(f"the annex is void, controls {bad}: ask the director")
    cells, readings = {}, {}
    for t, (c, before, margin) in READINGS.items():
        cells[t] = {}
        for x in L.TREES:
            got = {s: P.load(L.Task("OD", x, t, s)) for s in SEEDS}
            cells[t][x] = {s: None if p is None else missed_error(p) for s, p in got.items()}
        s, big = ([v[c] for v in cells[t][x].values() if v is not None] for x in L.TREES)
        r = {"cell": R.CELLS[c], "small": s, "large": big, "margin": margin, "small_eight_splits": before,
             "reading": word(*big, margin) if len(big) == 2 else "a run is missing"}
        if len(s) == 2:
            r["small_mean"] = sum(s) / 2
            r["small_differs_from_before"] = bool(abs(sum(s) / 2 - before) > margin)
        readings[t] = r
    return {"schema": R.SCHEMA, "annex_sha256": ANNEX_SHA256, "readings": readings, "cells": cells}


def _main(argv) -> int:
    ap = argparse.ArgumentParser(description="The annex's reading.", allow_abbrev=False)
    for opt in ("--run-dir", "--grade", "--spectra", "--out"):
        ap.add_argument(opt, type=Path, required=True)
    ap.add_argument("--grade-sha256", required=True)
    ap.add_argument("--spectra-sha256", required=True)
    a = ap.parse_args(argv)
    if a.out.exists():
        raise R.Refused(f"{a.out} exists: there is one read")
    R.check_order(a.spectra, a.spectra_sha256, a.grade_sha256, "the part on the spectra")
    res = annex(a.run_dir, R.read_graded(a.grade, a.grade_sha256))
    R.put(a.out, res, "; ".join(f"{t} {r['cell']}: {r['reading']}" for t, r in res["readings"].items()))
    return 0


if __name__ == "__main__":
    sys.exit(R.main(run=_main))
