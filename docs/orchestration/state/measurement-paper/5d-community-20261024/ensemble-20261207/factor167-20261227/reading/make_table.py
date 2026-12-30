#!/usr/bin/env python3
"""Table of relative total uncertainties for the 350 printed bins, "bin<TAB>value", for read_factor167.py.

    python3 -I -B make_table.py PROJECTION.json SHA CELLS.csv SHA OUT.tsv

Same recipe as science's window/table.py, which made bins.tsv: sigma / f_B for each spectrum of projection.json, in the order of its bins. The sixteen cells come from the data product's
own column of relative total uncertainties. Order and names of the bins are taken from bins.tsv; each spectrum's cells and labels and every f must equal those of version 2's old files.
"""
import csv
import hashlib
import io
import json
import sys

import numpy as np

W = "/home/agent/director-tools/hub/science/window/"
BINS = (W + "bins.tsv", "102fd6ccbeb439557f647e876306aec559957940483d786c4921b8f6100d7fba")
OLD = (W + "in/projection.json", "e673fd9452ec5f0829c31b62066d28be48eae9e5628266ca810ebaf0617344f2")
OLDCELLS = (W + "in/cells.csv", "6a4a4430f4f96014e6fa5163a81943a6481f87a05046666d9db27547d0443017")
COLUMN = "rel_sigma_C_total_plus_C_resp_plus_C_PL5D_plus_DeltaC_e"


def need(ok, why):
    if not ok:
        raise SystemExit("STOP " + why)


def text(path, sha):
    with open(path, "rb") as f:
        b = f.read()
    need(hashlib.sha256(b).hexdigest() == sha, f"{path}: another sha256")
    return b.decode()


def main(proj, proj_sha, cells, cells_sha, out):
    names = [r[:2] for r in csv.reader(io.StringIO(text(*BINS)), delimiter="\t")][1:]
    new, old = (json.loads(text(*a))["views"] for a in ((proj, proj_sha), OLD))
    need(set(new) == set(old), "another list of spectra")
    val = {}
    for v in new:
        for k in ("cells", "labels", "f_B"):
            need(new[v][k] == old[v][k], f"{v}: another {k}")
        mine = [b for s, b in names if s == v]
        need(len(mine) == len(new[v]["sigma"]) == len(new[v]["f_B"]), f"{v}: number of bins")
        val.update({(v, b): s / f for b, s, f in zip(mine, new[v]["sigma"], new[v]["f_B"])})
    c, o = (list(csv.DictReader(io.StringIO(text(*a)))) for a in ((cells, cells_sha), OLDCELLS))
    need([q["cell"] for q in c] == [q["cell"] for q in o] == [f"R{i:02d}" for i in range(16)], "sixteen cells")
    need([float(q["f"]) for q in c] == [float(q["f_cm2_per_nucleon"]) for q in o], "cells: another f")
    val.update({("cells16", q["cell"]): float(q[COLUMN]) for q in c})
    need(set(val) == {tuple(n) for n in names} and len(names) == len(val) == 350, "not the 350 bins")
    u = np.array([val[tuple(n)] for n in names])
    need(np.isfinite(u).all() and (u > 0).all(), "an uncertainty that isn't above zero")
    with open(out, "x") as f:
        f.write("".join(f"{a} {b}\t{val[a, b]!r}\n" for a, b in names))
    with open(out, "rb") as f:
        print(len(names), "bins", out, hashlib.sha256(f.read()).hexdigest())


if __name__ == "__main__":
    need(len(sys.argv) == 6, __doc__)
    main(*sys.argv[1:])
