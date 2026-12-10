"""Feasibility probe for option (b) RECOMPUTE, read from the committed s.out.txt only (no NERSC).

q3_rec = |p_nu - p_mu| (3-vectors from mc_incomingPartVec, mc_primFSLepton; MeV -> GeV).
W_had  = invariant mass of the final state minus the primary lepton, neutrinos (|pdg| 12/14/16) and
         nuclear codes (|pdg| >= 1e9).  Edges are EXTRA_AXES in nd-unfolding/unfold_nd_omnifold_unbinned.py:98-121.
This is a probe of definitions, not a production value.
"""
import json
from collections import Counter
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
Q3_EDGES = [0.0, 0.2, 0.4, 0.6, 0.8, 1.2, 2.0, 100.0]
W_EDGES = [0.0, 1.1, 1.4, 1.8, 2.2, 3.0, 100.0]
r = json.loads((HERE / "s.out.txt").read_bytes())


def q3_rec(d):
    nu = np.asarray(d["mc_incomingPartVec"], float)[:, :3]
    mu = np.asarray(d["mc_primFSLepton"], float)[:, :3]
    return np.linalg.norm(nu - mu, axis=1) / 1000.0


def w_had(d):
    off, out, nh = d["fs_offsets"], [], []
    for k in range(d["n"]):
        sl = slice(off[k], off[k + 1])
        pdg = np.asarray(d["fs_pdg"][sl])
        keep = (np.abs(pdg) < 10**9) & ~np.isin(np.abs(pdg), [11, 12, 13, 14, 15, 16])
        p4 = np.array([np.sum(np.asarray(d[c][sl])[keep]) for c in ("fs_E", "fs_px", "fs_py", "fs_pz")])
        m2 = p4[0] ** 2 - p4[1] ** 2 - p4[2] ** 2 - p4[3] ** 2
        nh.append(int(keep.sum()))
        out.append(np.sqrt(m2) / 1000.0 if keep.any() and m2 >= 0 else np.nan)
    return np.asarray(out), np.asarray(nh)


def bins(x, edges):
    ok = np.isfinite(x)
    h = np.histogram(x[ok], bins=edges)[0].tolist()
    return f"finite {ok.sum()}/{x.size}; per bin {h}; below first edge {(x[ok] < edges[0]).sum()}"


for name in ("q3_undefined", "W_undefined"):
    d = r["populations"][name]
    q, (w, nh) = q3_rec(d), w_had(d)
    pc = lambda a: np.round(np.nanpercentile(a, [5, 50, 95]), 4).tolist() if np.isfinite(a).any() else "none"
    print(f"== {name} (n={d['n']}) ==")
    print(f"q3_rec GeV 5/50/95%: {pc(q)}; {bins(q, Q3_EDGES)}")
    print(f"W_had  GeV 5/50/95%: {pc(w)}; {bins(w, W_EDGES)}; rows with no hadron: {(nh == 0).sum()}")
    for g in ("g2_MC_q3", "g2_MC_W"):
        if g in d:
            a = np.asarray(d[g], float)
            print(f"stored {g} 5/50/95%: {pc(a)}; {bins(a, Q3_EDGES if 'q3' in g else W_EDGES)}")
    if "g2_MC_q3" in d:
        dq = q - np.asarray(d["g2_MC_q3"], float)
        print(f"q3_rec - stored g2_MC_q3 GeV: max |diff| {np.nanmax(np.abs(dq)):.3g}, median {np.nanmedian(np.abs(dq)):.3g}")
    if name == "W_undefined":
        it = np.asarray(d["mc_intType"])
        for t in sorted(set(it.tolist())):
            m = it == t
            print(f"  intType {t} n={m.sum()} W_had 5/50/95%: {pc(w[m])}")
