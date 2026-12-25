#!/usr/bin/env python3
"""How much changes in the runs' reading and in r against s when pT, p_parallel and the total are summed over the 205 reported muon bins only, as printed?
read_runs.py summed them over all 224. Opens the two outputs of the runs through read_runs.load, no event file.   python -I check_corner.py"""
import json, os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import read_runs as rr
t = rr.t
FIRST = [0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 2, 3, 5, 8]          # first reported p_parallel bin per pT bin (nd-unfolding/v2_union_cells.py, FIRST_REPORTED_PZ)
FILES = (("window-2.npz", "2513ce8964b405de80cc6bc8c5cc65034b227f95ef1cf2ea52efcf67b1a2eb6e", "window", rr.FOUR),
         ("more-1.npz", "76e20086b840eb535ae7a1792c3e7441804ce798f7273811610cd788d551755d", "more", rr.MORE))
SHAPE = [len(g) - 1 for g in rr.GRID]


def main():
    t.need(t.sha(rr.BINS) == rr.BINS_SHA, "bins.tsv")
    table = t.read_table(rr.BINS); names = [f"{s} {b}" for s, b, _, _ in table]
    keep = np.arange(16)[None, :] >= np.array(FIRST)[:, None]
    t.need(keep.sum() == 205, "reported bins")
    cut = [i for i, q in enumerate(table) if q[0] in ("P-pT", "P-pz", "TOT")]
    push = {}
    for f, s, part, runs in FILES:
        push.update(rr.load(os.path.join(HERE, "..", "step1", f), s, part, runs)[0])
    with open(os.path.join(HERE, "read-runs-3.json")) as f:
        old = json.load(f)
    with open(os.path.join(HERE, "compare-stat-350.json")) as f:
        s = {n: q for n, _, q in json.load(f)["bins"]}
    for i in range(5):
        full = {k: v[i].reshape(SHAPE) for k, v in push.items()}
        a = rr.shifts({k: v.ravel() for k, v in full.items()}, table)
        b = rr.shifts({k: (v * keep[:, :, None, None, None]).ravel() for k, v in full.items()}, [table[j] for j in cut])
        new = {k: v.copy() for k, v in a.items()}
        for k in new:
            new[k][cut] = b[k]
        x, y = rr.read(a, table), rr.read(new, table)
        print(f"iteration {i + 1}: reading {'the same' if x['reading'] == y['reading'] else 'ANOTHER'} | bins above the limit {'the same' if x['bins above the limit'] == y['bins above the limit'] else (x['bins above the limit'], y['bins above the limit'])} | largest per run {'the same' if x['largest per run'] == y['largest per run'] else 'CHANGED'}")
    t.need(all(np.array_equal(a[k], np.array(old["x"][k])) for k in a), "the old reading isn't reproduced")
    S = full["S"]; o = lambda m: np.array([m[rr.block(table[j][2])].sum() for j in cut])
    share = 1 - o(S * keep[:, :, None, None, None]) / o(S)
    print("largest change of a shift:", max((round(float(np.abs(new[k][j] - a[k][j])), 4), k, names[j]) for k in a for j in cut))
    print("share of the unreported bins:", {names[j]: round(float(q), 4) for j, q in zip(cut, share) if q > 0})
    K = [f"K{i}" for i in range(1, 11)]
    ra, rb = (np.sqrt(np.mean([z[k] ** 2 for k in K], 0)) for z in (a, new))
    q = np.array([s[n] for n in names])
    print("r > s before", int((ra > q).sum()), "after", int((rb > q).sum()), "| only before", [names[j] for j in np.flatnonzero((ra > q) & (rb <= q))], "| only after", [names[j] for j in np.flatnonzero((ra <= q) & (rb > q))])
    print("above 1.4 s", int((ra > 2 ** .5 * q).sum()), int((rb > 2 ** .5 * q).sum()), "| above 2 s", int((ra > 2 * q).sum()), int((rb > 2 * q).sum()), "| median", round(float(np.median(ra / q)), 3), round(float(np.median(rb / q)), 3))
    for sp in ("P-pT", "P-pz", "TOT"):
        j = [c for c in cut if table[c][0] == sp]
        print(sp, "largest shift, S' and range of the controls | before", *[f"{np.abs(z['Sprime'][j]).max():.3f}, {min(np.abs(z[k][j]).max() for k in K):.3f} to {max(np.abs(z[k][j]).max() for k in K):.3f} |" for z in (a, new)])


if __name__ == "__main__":
    main()
