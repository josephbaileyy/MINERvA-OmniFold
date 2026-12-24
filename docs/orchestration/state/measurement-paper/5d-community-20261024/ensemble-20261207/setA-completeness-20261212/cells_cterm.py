"""Sixteen-cell size of the set-A completeness term (director 2026-12-12, items iii and v).

KI-84's identity (KNOWN_ISSUES.md:74, "the rebuilt hXSec2D equals VL162's x its own c"): xs = unf / (c * ...), so a
replica unfolded with its own c_b differs from one using the central c by the per-fine-cell factor c_b / c.
This script measures, per H2 reporting cell k, the relative term
    delta_{k,b} = (U @ (x * c_b / c))_k / (U @ x)_k - 1
over set-A seeds b = 1..50 (s5n_pseudo.bootstrap_replica's MC stream, default_rng(b + 10_000_000)), with
x = a central 5D product's xsec_flat and U = S1's own cell matrix (s1_assemble.functional_matrix(fine_map(...))).
It gives the spread of the term the set-A replicas divide out; it is NOT the corrected band (that needs each
replica's product and its covariance with the term).
"""
import json
import sys

import numpy as np

repo, npz, central, s1json, out = sys.argv[1:6]
sys.path.insert(0, f"{repo}/nd-unfolding")
import s1_assemble  # noqa: E402

d = np.load(npz, allow_pickle=True)
edges = [np.asarray(d[f"edges_{i}"], float) for i in range(int(d["nedges"]))]
MCgen = d["MCgen"]
pt = np.asarray(d["pass_truth"]).astype(bool)
wt = np.asarray(d["w_truth"], float)
dn = np.asarray(d["denom_nd"], float).ravel()
shape = tuple(len(e) - 1 for e in edges)
N = wt.shape[0]
samp = np.column_stack([MCgen[pt, i] for i in range(MCgen.shape[1])])
ok = np.ones(samp.shape[0], bool)
parts = []
for k, e in enumerate(edges):
    j = np.searchsorted(e, samp[:, k], side="right") - 1
    j[samp[:, k] == e[-1]] = len(e) - 2
    ok &= (j >= 0) & (j < len(e) - 1)
    parts.append(j)
cell = np.ravel_multi_index([p[ok] for p in parts], shape)
ncell = int(np.prod(shape))
wv = wt[pt][ok]
ofin = np.bincount(cell, weights=wv, minlength=ncell)
nz = dn > 0
c = np.ones(ncell)
c[nz] = ofin[nz] / dn[nz]

x = np.asarray(np.load(central, allow_pickle=True)["xsec_flat"], float)
U = s1_assemble.functional_matrix(s1_assemble.fine_map(
    __import__("pathlib").Path(f"{repo}/nd-unfolding/pv-ladder/readouts/h2_definition.json")))
base = U @ x
D = []
for b in range(1, 51):
    pm = np.random.default_rng(b + 10_000_000).poisson(1.0, N).astype(float)
    num = np.bincount(cell, weights=wv * pm[pt][ok], minlength=ncell)
    cb = np.ones(ncell)
    cb[nz] = num[nz] / dn[nz]
    ratio = np.where(nz & (c > 0), cb / c, 1.0)
    D.append((U @ (x * ratio)) / base - 1)
D = np.array(D)
s1 = json.load(open(s1json))
stat = s1["relative_sigma"]["stat"]
stat = [stat[k] for k in s1["cells"]] if isinstance(stat, dict) else list(stat)
ce = s1["relative_sigma"]["C_e"]
ce = [ce[k] for k in s1["cells"]] if isinstance(ce, dict) else list(ce)
rows = []
for k, name in enumerate(s1["cells"]):
    rows.append({"cell": name, "cterm_sd": float(D[:, k].std(ddof=1)), "cterm_mean": float(D[:, k].mean()),
                 "cterm_maxabs": float(np.abs(D[:, k]).max()), "s1_stat_rel": float(stat[k]),
                 "s1_Ce_rel": float(ce[k]), "ratio_cterm_to_stat": float(D[:, k].std(ddof=1) / stat[k])})
json.dump({"rows": rows, "n_seeds": 50, "input": npz, "central": central}, open(out, "w"), indent=1)
print(f"{'cell':4} {'cterm sd':>9} {'S1 stat':>9} {'ratio':>6} {'S1 C_e':>8}")
for r in rows:
    print(f"{r['cell']:4} {r['cterm_sd']:9.5f} {r['s1_stat_rel']:9.5f} {r['ratio_cterm_to_stat']:6.2f} {r['s1_Ce_rel']:8.4f}")
