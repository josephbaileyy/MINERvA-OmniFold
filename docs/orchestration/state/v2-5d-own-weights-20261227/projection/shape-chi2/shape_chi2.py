"""Why the shape-only chi2 against MINERvA with our own covariance changed from 3,220 to 3,752 (before the correction for the number of replicas). Description only.

    python3 -B shape_chi2.py > shape_chi2.txt          (from the repository's top folder)"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, "nd-unfolding"); import v2_projection_compare as K, v2_projection as pj
H = Path("docs/orchestration/state"); old = H / "v2-5d-20261222/projection/projection"; new = H / "v2-5d-own-weights-20261227/projection/projection"
L = lambda p: {k: v for k, v in np.load(p, allow_pickle=False).items()}
a, b, m = L(old / "projection.npz"), L(new / "projection.npz"), L(new / "muon_blocks.npz")
c = b["M205/cells"]; pub = K.read_minerva(); x, Vm = pub["x"][c], pub["V"][np.ix_(c, c)]; f = b["M205/f"]; drop = int(np.argmax(f))
def go(V):
    y, C = K.shape(f, V, drop); ym, _ = K.shape(x, Vm, drop); return y - ym, C
V0, V1, VA = a["M205/V"], b["M205/V"], m["assumed/M205/V"]
def chi(V): d, C = go(V); return K.chi2(d, C)
print("plain chi2: old", chi(V0), "new", chi(V1), "new weights, old assumption for the 2,801 events", chi(VA))
print("old + (own values - assumption)", chi(V0 + V1 - VA))
for n, V in (("old", V0), ("new", V1)):
    d, C = go(V); s = np.sqrt(np.diag(C)); w, U = np.linalg.eigh(C / np.outer(s, s)); t = (U.T @ (d / s)) ** 2 / w; o = np.argsort(t)[::-1]
    print(n, "sum", t.sum(), "share of the chi2 from the 20 smallest modes", t[:20].sum() / t.sum(), "from the 50 smallest", t[:50].sum() / t.sum(), "variance share of 50", w[:50].sum() / w.sum(), "largest single terms", [(int(i), round(float(t[i]), 1)) for i in o[:6]])
# where: leave out bins of the highest and the lowest pT / each pT row in turn
pt = c // 16; pz = c % 16
for lab, g in (("pT row", pt), ("pz col", pz)):
    r = []
    for k in np.unique(g):
        keep = np.flatnonzero(g != k); ff, xx = f[keep], x[keep]; dr = int(np.argmax(ff)); q = []
        for V in (V0, V1):
            y, C = K.shape(ff, V[np.ix_(keep, keep)], dr); ym, _ = K.shape(xx, Vm[np.ix_(keep, keep)], dr); q.append(K.chi2(y - ym, C))
        r.append((int(k), round(q[0]), round(q[1])))
    print("without", lab, r)
