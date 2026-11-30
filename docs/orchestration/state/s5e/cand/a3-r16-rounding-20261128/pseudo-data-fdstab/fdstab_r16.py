#!/usr/bin/env python3
"""A3R16's pseudo-data reading (records only; NOT data): FD-STAB's per-R-cell rounding SD for configuration (e),
on a GiBUU-like pseudo-experiment with 51 jitters, over the reported total sigma sqrt(diag C_rep) / f.

usage: python3 -I fdstab_r16.py <repo checkout>   (stdout: the JSON record; exit 9 with a REFUSED line on any failure)

Refuses unless both inputs are on the sha256 that A3R16-DECLARATION.md and its README name, the data product's cells
are R00-R15 in order, cell_sd has 16 finite positive entries, and sqrt(diag C_rep) / f reproduces the record's own
relative_sigma to 1e-12. The record carries "pseudo_data": true.
"""
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

FD = "docs/orchestration/state/measurement-paper/5d-community-20261024/fd"
PRODUCT = (f"{FD}/with-vf/data-product/fd_data_product_vf.json",
           "1a37b0820017f9e515f6e46dbf4009d0a76ef8f542975654d0c61e0a015d84e8")
FDSTAB = (f"{FD}/receipts-stab-a1r/readout/readout-2/fd_stab.json",
          "653356ae56087ea74621e61a60c829d63be9a9f15b0b35941e641b22f0be8ea3")
K = "C_total_plus_C_resp_plus_C_PL5D_plus_DeltaC_e"   # = C_rep (the record's labels.covariance)
CELLS = [f"R{c:02d}" for c in range(16)]


def refuse(msg):
    print(f"REFUSED: {msg}")
    sys.exit(9)


def load(repo, rel_sha):
    b = (repo / rel_sha[0]).read_bytes()
    if hashlib.sha256(b).hexdigest() != rel_sha[1]:
        refuse(f"{rel_sha[0]} is not on {rel_sha[1]}")
    return json.loads(b)


def main(argv):
    if len(argv) != 2:
        refuse("usage: fdstab_r16.py <repo checkout>")
    repo = Path(argv[1])
    d, s = load(repo, PRODUCT), load(repo, FDSTAB)
    cells = [c["cell"] for c in d["cells"]]
    if cells != CELLS:
        refuse("the data product's cells are not R00-R15 in order")
    f, C = np.array(d["f"], float), np.array(d["matrices"][K], float)
    rel = np.sqrt(np.diag(C)) / f
    if not np.all(np.abs(rel - np.array(d["relative_sigma"][K])) <= 1e-12 * np.abs(rel)):
        refuse("sqrt(diag C_rep) / f does not reproduce the record's relative_sigma")
    sd = np.array(s["cell_sd"]["control"], float)       # relative: SD of X/X_base over base + 51 jitters (ddof 1)
    if sd.shape != (16,) or not (np.all(np.isfinite(sd)) and np.all(sd > 0)):
        refuse("cell_sd['control'] is not 16 finite positive values")
    r = sd / rel
    out = {"pseudo_data": True,
           "what": "FD-STAB control (e) per-cell rounding SD (GiBUU-like pseudo-experiment, base + 51 jitters) over the "
                   "reported total sigma; an SD over 52 rounding realizations, not A3's max-of-two shift; not data",
           "inputs_sha256": {"data_product": PRODUCT[1], "fd_stab": FDSTAB[1]},
           "cells": cells, "rounding_sd_rel": sd.tolist(), "total_sigma_rel": rel.tolist(), "ratio": r.tolist(),
           "summary": {"ratio_median": float(np.median(r)), "ratio_max": float(r.max()),
                       "ratio_argmax": cells[int(r.argmax())], "sd_rel_pct_median": float(100 * np.median(sd)),
                       "sd_rel_pct_max": float(100 * sd.max()), "sd_argmax": cells[int(sd.argmax())]}}
    json.dump(out, sys.stdout, indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
