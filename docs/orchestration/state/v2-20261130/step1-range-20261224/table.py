#!/usr/bin/env python3
"""Table of version 2's printed bins: edges and relative total uncertainty. From projection.json and cells.csv (main, bbac61f2); field and edge
definitions from ens-build, 24 December. Of the central values and uncertainties only sigma / f is kept."""
import csv, json, os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import window as t
SHA = {"projection.json": "e673fd9452ec5f0829c31b62066d28be48eae9e5628266ca810ebaf0617344f2", "cells.csv": "6a4a4430f4f96014e6fa5163a81943a6481f87a05046666d9db27547d0443017"}
PT = [0, .075, .15, .25, .325, .4, .475, .55, .7, .85, 1, 1.25, 1.5, 2.5, 4.5]                       # published edges, as in the muon spectra
PZ = [1.5, 2, 2.5, 3, 3.5, 4, 4.5, 5, 6, 7, 8, 9, 10, 15, 20, 40, 60]
E = [PT, PZ, [0, .1, .2, .4, .8, 1.5, 3, 100], [0, .2, .4, .6, .8, 1.2, 2, 100], [0, 1.1, 1.4, 1.8, 2.2, 3, 100]]
VIEWS = {"M205": ((0, 1), 205), "P-pT": ((0,), 14), "P-pz": ((1,), 16), "TOT": ((), 1), "P-Eav": ((2,), 7), "P-q3": ((3,), 7), "P-W": ((4,), 6),
         "J-Eav-q3": ((2, 3), 34), "J-Eav-W": ((2, 4), 42)}


def box(axes, cell):
    """Edges of a printed bin; the muon range is always cut to the printed one."""
    n = [len(E[a]) - 1 for a in axes]
    idx = dict(zip(axes, np.unravel_index(cell, n))) if axes else {}
    out = []
    for a in range(5):
        out += [E[a][idx[a]], E[a][idx[a] + 1]] if a in idx else [E[a][0], E[a][-1]] if a < 2 else ["", ""]
    return out, "/".join(f"{idx[a]}" for a in axes) or "all"


def main():
    for k, s in SHA.items():
        t.need(t.sha(os.path.join(HERE, "in", k)) == s, f"{k}: another sha256")
    with open(os.path.join(HERE, "in", "projection.json")) as f:
        views = json.load(f)["views"]
    t.need(set(views) == set(VIEWS) | {"LR"}, "another list of spectra")
    rows = []
    for v, (axes, want) in VIEWS.items():
        cells, f, s = (views[v][k] for k in ("cells", "f_B", "sigma"))
        t.need(len(cells) == len(f) == len(s) == want == len(set(cells)), f"{v}: {len(cells)} bins")
        for c, a, b in zip(cells, f, s):
            edges, name = box(axes, int(c) if axes else 0)
            rows.append([v, name, *edges, b / a])
    lr = views["LR"]                                                            # low recoil: v2_union_cells.py, v2_proj_binnings()
    t.need(lr["cells"] == [0, 1] and len(lr["f_B"]) == len(lr["sigma"]) == 2, "LR: bins")
    for i, (lo, hi) in enumerate(((.4, .6), (.6, 1.2))):
        rows.append(["LR", str(i), 0, 4.5, 1.5, 20, 0, .4, lo, hi, "", "", lr["sigma"][i] / lr["f_B"][i]])
    with open(os.path.join(HERE, "in", "cells.csv"), newline="") as f:
        cells = list(csv.DictReader(f))
    t.need([c["cell"] for c in cells] == [f"R{i:02d}" for i in range(16)], "sixteen cells")
    for c in cells:
        rows.append(["cells16", c["cell"], *[float(c[f"{a}_{q}"]) for a in ("pt", "pz", "eavail", "q3", "W") for q in ("lo", "hi")], float(c["sigma_cm2_per_nucleon"]) / float(c["f_cm2_per_nucleon"])])
    out = os.path.join(HERE, "bins.tsv")
    t.need(not os.path.exists(out), "bins.tsv exists")
    with open(out, "w") as f:
        f.write("\n".join("\t".join(map(str, r)) for r in [t.HEAD] + rows) + "\n")
    t.need(len(t.read_table(out)) == len(rows) == 350, f"{len(rows)} rows")
    print(len(rows), "bins", t.sha(out))


if __name__ == "__main__":
    main()
