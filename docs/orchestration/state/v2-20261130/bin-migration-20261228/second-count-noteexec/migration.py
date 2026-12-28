"""Share of the signal reconstructed in the bin it comes from, for the sixteen regions and for the fine bins. Simulation only.

  python3 -I -B migration.py EVENTS.npz EDGES.npz h2.json control.json OUT.json

Both shares have the same denominator: weight w_reco of the signal events that pass the truth and the reconstruction selections and whose true values
lie in one of the sixteen regions. The numerator holds those whose reconstructed values lie in the same region (1), or in the same fine bin (2).
Lower edges belong to a bin; at the grid's end the upper edge does too. Regions come from the boxes written in h2.json, by comparing the values with
the box; no fine-bin map is used for them. Control: each region's own share equals stability_139 of the record of 23 December, to 1e-9.
Only the five simulated arrays in NAMES are read.
"""
import hashlib
import json
import sys

import numpy as np

NAMES = ("MCgen", "MCreco", "pass_reco", "pass_truth", "w_reco")
EVENTS = "3fcf34c28da5c79ed174a87b2e4342a37d448c64721712c09333402e7685aa0f"
H2 = "b67907615fe2e903e60ae6caa1c141fa007676c0a1b3ae9f42490d331bfdda89"
AXES = ("pt", "pz", "eavail", "q3", "W")


def sha(p):
    with open(p, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def region(x, boxes, top):
    """Number of the region (row of boxes) each event lies in, -1 for none; two regions for one event stop the program."""
    out, n = np.full(len(x), -1, np.int8), np.zeros(len(x), np.int8)
    for r, b in enumerate(boxes):
        inside = np.ones(len(x), bool)
        for k, (lo, hi) in enumerate(b):
            v = x[:, k]
            inside &= (v >= lo) & ((v <= hi) if hi == top[k] else (v < hi))
        out[inside] = r
        n += inside
    if n.max(initial=0) > 1:
        raise SystemExit("STOP: regions overlap")
    return out


def fine(x, edges):
    """Five bin numbers per event, -1 outside."""
    out = np.empty(x.shape, np.int8)
    for k, e in enumerate(edges):
        i = np.digitize(x[:, k], e) - 1
        i[x[:, k] == e[-1]] = len(e) - 2
        i[(i < 0) | (i > len(e) - 2) | ~np.isfinite(x[:, k])] = -1
        out[:, k] = i
    return out


def shares(d, edges, boxes, step=2_000_000):
    top = [e[-1] for e in edges]
    whole, same, cell = np.zeros(len(boxes)), np.zeros(len(boxes)), np.zeros(len(boxes))
    events = np.zeros(3, np.int64)
    for a in range(0, len(d["w_reco"]), step):
        s = slice(a, a + step)
        ok = np.flatnonzero(d["pass_truth"][s].astype(bool) & d["pass_reco"][s].astype(bool))
        t, r = (d[k][s][ok].astype(np.float64) for k in ("MCgen", "MCreco"))
        w = d["w_reco"][s][ok].astype(np.float64)
        rt, rr = region(t, boxes, top), region(r, boxes, top)
        ft, fr = fine(t, edges), fine(r, edges)
        if not np.isfinite(w).all() or ((ft < 0).any(axis=1) & (rt >= 0)).any():
            raise SystemExit("STOP: a weight isn't finite, or a region reaches outside the fine grid")
        den, own = rt >= 0, (rt >= 0) & (rr == rt)
        bin_ = den & (ft == fr).all(axis=1)
        if (bin_ & ~own).any():
            raise SystemExit("STOP: same fine bin but another region")
        for tot, m in ((whole, den), (same, own), (cell, bin_)):
            tot += np.bincount(rt[m], weights=w[m], minlength=len(boxes))
        events += [int(m.sum()) for m in (den, own, bin_)]
    return {"share_regions": same.sum() / whole.sum(), "share_fine_bins": cell.sum() / whole.sum(), "weight_all": whole.sum(),
            "events": dict(zip(("all", "same_region", "same_fine_bin"), map(int, events))),
            "per_region": (same / whole).tolist(), "per_region_fine_bins": (cell / whole).tolist()}


def main(events, edgefile, h2, control, out):
    if sha(events) != EVENTS or sha(h2) != H2:
        raise SystemExit("STOP: wrong input file")
    e = np.load(edgefile, allow_pickle=False)
    edges = [np.asarray(e[f"edges_{k}"], float) for k in range(5)]
    if [len(x) - 1 for x in edges] != [14, 16, 7, 7, 6]:
        raise SystemExit("STOP: not the fine grid")
    with open(h2) as f:
        boxes = [[tuple(c["box"][a]) for a in AXES] for c in json.load(f)["reporting_cells"]]
    z = np.load(events, allow_pickle=False)
    res = shares({k: z[k] for k in NAMES}, edges, boxes)
    with open(control) as f:
        want = np.array([c["stability_139"] for c in json.load(f)["cells"]])
    far = float(np.max(np.abs(np.array(res["per_region"]) / want - 1)))
    res |= {"control_largest_difference": far, "control": "PASS" if len(want) == 16 and far <= 1e-9 else "FAIL", "arrays": NAMES, "events_sha256": EVENTS}
    with open(out, "x") as f:
        json.dump(res, f, indent=1)
    print("control", res["control"], far)


if __name__ == "__main__":
    main(*sys.argv[1:])
