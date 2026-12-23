#!/usr/bin/env python3
"""The background share at high W, from simulation only: background_share.py <PW>. Run by job.sh after the fits and their check.

f = (sum of bkg_w over background events) / (sum of w_reco over signal events), both for simulated events that pass the reconstructed
selection, with reconstructed W in [3, 100) GeV and the other four reconstructed variables inside the grid. The formula is tier3-design's (the README names the file).
It loads only the arrays named in EVENTS and BKG, and no data column. It writes out/background_share.json and prints nothing.
"""
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

EVENTS = ("nedges", "edges_0", "edges_1", "edges_2", "edges_3", "edges_4", "MCreco", "pass_reco", "w_reco")     # signal simulation and the grid
BKG = ("bkg_reco", "bkg_w")                                                                                     # every row passes the selection
W_LO, W_HI = 3.0, 100.0


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 22), b""):
            h.update(b)
    return h.hexdigest()


def read(path, pin, names):
    if sha(path) != pin:
        raise SystemExit(f"{Path(path).name} is not the pinned file")
    with np.load(path, allow_pickle=False) as z:       # an npz member is read only when it is asked for
        return {k: z[k] for k in names}


def total(coords, weights, edges):
    """(summed weight, events) with W, the last variable, in [W_LO, W_HI) and the others inside the grid."""
    if coords.ndim != 2 or coords.shape[1] != 5 or weights.shape != (len(coords),):
        raise SystemExit("the arrays do not have one row per event and five variables")
    keep = np.ones(len(coords), bool)
    for k, e in enumerate(edges):
        lo, hi = (W_LO, W_HI) if k == 4 else (e[0], e[-1])
        x = coords[:, k].astype(float)
        keep &= (x >= lo) & (x < hi)
    w = weights[keep].astype(float)
    if not w.size or not np.isfinite(w).all():
        raise SystemExit("no event is selected, or a selected weight is not finite")
    return float(w.sum()), int(w.size)


def main(argv):
    pw = Path(argv[0])
    pins = {Path(p).name: (p, h) for h, p in (ln.split("  ", 1) for ln in (pw / "INPUTS-P139.sha256").read_text().splitlines())}
    ev = read(*pins["of_inputs_5d_v2.npz"], EVENTS)
    bk = read(*pins["bkg_dump.npz"], BKG)
    edges = [ev[f"edges_{i}"].astype(float) for i in range(5)]
    if int(ev["nedges"]) != 5 or tuple(len(e) - 1 for e in edges) != (14, 16, 7, 7, 6) or tuple(edges[4][-2:]) != (W_LO, W_HI):
        raise SystemExit("the grid is not the analysis grid, or its last W bin is not 3 to 100 GeV")
    ok = ev["pass_reco"].astype(bool)
    s, ns = total(ev["MCreco"][ok], ev["w_reco"][ok], edges)
    b, nb = total(bk["bkg_reco"], bk["bkg_w"], edges)
    if s <= 0:
        raise SystemExit("the signal sum is not positive")
    out = {"schema": "purity139-background-share/1", "what": "sum of bkg_w / sum of w_reco, simulation, reconstructed W in [3, 100) GeV, other four variables inside the grid",
           "background_over_signal": b / s, "background_weight": b, "signal_weight": s, "background_events": nb, "signal_events": ns,
           "inputs_sha256": {n: h for n, (_, h) in pins.items()}}
    with open(pw / "out/background_share.json", "x") as f:
        f.write(json.dumps(out, indent=1) + "\n")


if __name__ == "__main__":
    main(sys.argv[1:])
