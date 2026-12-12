"""5D set-A completeness measurement (director 2026-12-12, items ii and iii).

Rebuilds, from the real U-A input npz, exactly what the s5p set-A path divides by:
  s5c_unfold.load_inputs (s5c_unfold@abdc88c5:95-101)
  s5n_pseudo.bootstrap_replica MC multiplier (s5n_pseudo@abdc88c5:215-217):
      pm = default_rng(b + 10_000_000).poisson(1.0, w_truth.shape[0]); w_truth_b = w_truth * pm
  completeness (s5c_unfold@abdc88c5:135-143, s5e_trace@abdc88c5:108-116):
      ofin = histogramdd(MCgen[pass_truth], edges, weights=w_truth[pass_truth]); comp = ofin / denom_nd (denom_nd > 0)
Jitter is not applied: s5p_numerics refuses any jitter that changes grid membership (s5p_numerics@abdc88c5:186-189),
so the cell of every row is the unjittered one.
"""
import hashlib
import json
import sys

import numpy as np

npz, expect, out = sys.argv[1], sys.argv[2], sys.argv[3]
seeds = [int(s) for s in sys.argv[4].split(",")]

h = hashlib.sha256()
with open(npz, "rb") as fh:
    for blk in iter(lambda: fh.read(1 << 24), b""):
        h.update(blk)
assert h.hexdigest() == expect, f"input sha {h.hexdigest()} is not {expect}"

d = np.load(npz, allow_pickle=True)
edges = [np.asarray(d[f"edges_{i}"], float) for i in range(int(d["nedges"]))]
MCgen = d["MCgen"]
pt = np.asarray(d["pass_truth"]).astype(bool)
wt = np.asarray(d["w_truth"], float)
dn = np.asarray(d["denom_nd"], float)
shape = tuple(len(e) - 1 for e in edges)
N = wt.shape[0]

samp = np.column_stack([MCgen[pt, i] for i in range(MCgen.shape[1])])
ofin, _ = np.histogramdd(samp, bins=edges, weights=wt[pt])
nz = dn > 0
c = np.zeros_like(ofin)
c[nz] = ofin[nz] / dn[nz]

# flat cell index per pass_truth row, validated against histogramdd on the central weights
idx = np.full(samp.shape[0], -1, np.int64)
ok = np.ones(samp.shape[0], bool)
parts = []
for k, e in enumerate(edges):
    j = np.searchsorted(e, samp[:, k], side="right") - 1
    j[samp[:, k] == e[-1]] = len(e) - 2          # histogramdd: last bin closed on the right
    ok &= (j >= 0) & (j < len(e) - 1)
    parts.append(j)
idx[ok] = np.ravel_multi_index([p[ok] for p in parts], shape)
ncell = int(np.prod(shape))
chk = np.bincount(idx[ok], weights=wt[pt][ok], minlength=ncell).reshape(shape)
assert np.allclose(chk, ofin, rtol=1e-12, atol=0), "bincount index disagrees with histogramdd"
nrow = np.bincount(idx[ok], minlength=ncell).reshape(shape)

rep = {"input": npz, "input_sha256": expect, "N_mc_rows": int(N), "N_pass_truth": int(pt.sum()),
       "shape": shape, "cells": ncell, "cells_denom_pos": int(nz.sum()),
       "central": {"c_min": float(c[nz].min()), "c_max": float(c[nz].max()),
                   "max_abs_c_minus_1": float(np.abs(c[nz] - 1).max()),
                   "cells_abs_c_minus_1_gt_1e-5": int((np.abs(c[nz] - 1) > 1e-5).sum())},
       "replicas": {}}
wpt = wt[pt][ok]
cell_ok = idx[ok]
for b in seeds:
    pm = np.random.default_rng(b + 10_000_000).poisson(1.0, N).astype(float)
    num = np.bincount(cell_ok, weights=(wpt * pm[pt][ok]), minlength=ncell).reshape(shape)
    cb = np.zeros_like(num)
    cb[nz] = num[nz] / dn[nz]
    sel = nz & (c > 0)
    r = cb[sel] / c[sel] - 1
    a = np.abs(r)
    rep["replicas"][b] = {
        "cb_min": float(cb[sel].min()), "cb_max": float(cb[sel].max()),
        "max_abs_cb_over_c_minus_1": float(a.max()),
        "median_abs": float(np.median(a)), "p90_abs": float(np.percentile(a, 90)),
        "cells_abs_gt_0.05": int((a > 0.05).sum()), "cells_abs_gt_0.10": int((a > 0.10).sum()),
        "denom_weighted_rms": float(np.sqrt(np.average(r ** 2, weights=dn[sel]))),
        "cells_ge_100_rows": {"n": int((nrow[sel] >= 100).sum()),
                              "max_abs": float(a[nrow[sel] >= 100].max()) if (nrow[sel] >= 100).any() else None},
    }
json.dump(rep, open(out, "w"), indent=1)
print(json.dumps(rep, indent=1))
