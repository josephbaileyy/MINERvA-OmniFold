"""Errors of an unfolding of simulated data in the note's hadronic spectra. No result is stored in this folder.

    from spectra_errors import load, sums, errors
    sets = load("bins-and-sigma.json")                    # pinned by its sha256 in the caller
    u, t = sums(d["union_xsec"], edges), sums(d["union_xtrue"], edges)   # edges = [d[f"union_edges_{i}"] for i in range(5)]
    r = errors(sets, [(u, t), ...])                       # one pair per split of ONE truth

Input: the cross section per unit volume on the full grid (pT, p_par, E_avail, q3, W), NaN outside the measured region, and the bin edges.
Not weights per event. The muon axes are summed whole; the last three axes must have the edges below."""
import json
from pathlib import Path
import numpy as np
EDGES = {"E_avail": [0, .1, .2, .4, .8, 1.5, 3, 100], "q3": [0, .2, .4, .6, .8, 1.2, 2, 100], "W": [0, 1.1, 1.4, 1.8, 2.2, 3, 100]}
def need(ok, what):
    if not ok: raise SystemExit("STOP: " + what)
def load(path):
    d = json.loads(Path(path).read_text()); need(d["edges"] == EDGES, "edges of the uncertainty file"); return d["spectra"]
def sums(x, e):
    """Cell-integrated cross sections in the five spectra; the two-dimensional ones flat, E_avail first."""
    x = np.asarray(x, float); need(x.ndim == 5 and x.shape == tuple(len(k)-1 for k in e), "shape of the grid")
    need(all(len(a) == len(b) and np.allclose(a, b) for a, b in zip(e[2:], EDGES.values())), "edges of E_avail, q3, W")
    vol = np.ones(())
    for k in e: vol = np.multiply.outer(vol, np.diff(k))
    h = (np.nan_to_num(x, nan=0.)*vol).sum((0, 1)); need(np.isfinite(h).all(), "infinite cross section")
    return {"E_avail": h.sum((1, 2)), "q3": h.sum((0, 2)), "W": h.sum((0, 1)), "E_avail,W": h.sum(1).ravel(), "E_avail,q3": h.sum(2).ravel()}
def errors(sets, pairs):
    """For each spectrum: rms, largest miss in sigma with its bin, bins beyond 1 and 2 sigma; divided by the truth and by the unfolded value."""
    out = {}
    for S, v in sets.items():
        c, s = np.array(v["cells"]), np.array(v["rel_sigma"]); u = np.array([a[S][c] for a, _ in pairs]); t = np.array([b[S][c] for _, b in pairs])
        need((u > 0).all() and (t > 0).all(), f"a bin of {S} with an unfolded or true cross section of zero or less"); out[S] = {}
        for name, e in (("by_truth", (u/t-1).mean(0)), ("by_unfolded", (1-t/u).mean(0))):
            q = np.abs(e)/s; i = int(q.argmax())
            out[S][name] = dict(bins=len(s), rms=float(np.sqrt(np.mean(e**2))), largest_in_sigma=float(q[i]), largest_bin=v["labels"][i], beyond_1=int((q > 1).sum()), beyond_2=int((q > 2).sum()), error=e.tolist())
    return out
