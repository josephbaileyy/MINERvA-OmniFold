"""Independent check: our statistical uncertainty over MINERvA's on the 205 reported muon bins."""
import sys
import numpy as np, uproot
d = sys.argv[1]
PT = np.array([0,.075,.15,.25,.325,.4,.475,.55,.7,.85,1,1.25,1.5,2.5,4.5])
PZ = np.array([1.5,2,2.5,3,3.5,4,4.5,5,6,7,8,9,10,15,20,40,60.])
area = np.outer(np.diff(PT), np.diff(PZ)).ravel()      # number = 16*ipt + ipz
z = np.load(d + "/projection.npz")
X, c, Vs, fv = z["M205/X_stat"], z["M205/cells"].astype(int), z["M205/V_stat"], z["M205/f"]
print("X", X.shape, "cells", c.shape, "unique/increasing", bool((np.diff(c) > 0).all()), c.min(), c.max(), "finite", np.isfinite(X).all())
with uproot.open(d + "/release.root") as f:
    print("keys", f.classnames())
    h = f["pt_pl_cross_section"]
    print("edges ok", np.allclose(h.axis(0).edges(), PZ), np.allclose(h.axis(1).edges(), PT), h.title, h.axis(0).member("fTitle"), h.axis(1).member("fTitle"))
    x = h.values(flow=False).T.ravel(); err = h.errors(flow=False).T.ravel()
    M = {}
    for k in ("StatOnlyCovariance", "TotalCovariance"):
        m = f[k]; e = np.asarray(m.member("fElements"), float)
        print(k, m.classname, m.member("fNrows"), m.member("fNcols"), e.size)
        M[k] = e.reshape(224, 224)
S, T = M["StatOnlyCovariance"], M["TotalCovariance"]
pos = np.flatnonzero(np.diag(S) > 0)
print("S>0 bins == cells:", np.array_equal(pos, c), "| x>0 bins == cells:", np.array_equal(np.flatnonzero(x > 0), c))
alt = np.arange(224).reshape(14, 16).T.ravel()         # what the support would be in the other order
print("other bin order also matches support:", np.array_equal(np.flatnonzero(np.diag(S)[np.argsort(alt)] > 0), c))
print("S symmetric", np.array_equal(S, S.T), " entries of S outside the 205:", np.count_nonzero(S) - np.count_nonzero(S[np.ix_(c, c)]))
q = err[c] / np.sqrt(np.diag(T)[c]); print("hist error / sqrt(diag Total): min max", q.min(), q.max())
q = err[c] / np.sqrt(np.diag(S)[c]); print("hist error / sqrt(diag Stat): min max", q.min(), q.max())
a = area[c]; Sb = S[np.ix_(c, c)] * np.outer(a, a)     # bin integrals
r = X.std(axis=0, ddof=1) / np.sqrt(np.diag(Sb))
print("1. median %.6g  p10 %.6g  p90 %.6g  min %.6g max %.6g" % (np.median(r), *np.percentile(r, [10, 90]), r.min(), r.max()))
rel_o, rel_m = X.std(0, ddof=1) / fv, np.sqrt(np.diag(Sb)) / (x[c] * a)
print("   median relative stat sigma: ours %.6g MINERvA %.6g; median ratio of relatives %.6g" % (np.median(rel_o), np.median(rel_m), np.median(rel_o / rel_m)))
print("   p10/p90 by other percentile rules:", {k: np.percentile(r, [10, 90], method=k).round(5).tolist() for k in ("lower", "higher", "weibull", "hazen")})
so, sm = X.sum(1).std(ddof=1), np.sqrt(Sb.sum())
C = np.cov(X, rowvar=False, ddof=1)
print("2. ours %.6g (from cov %.6g, V_stat %.6g)  MINERvA %.6g  ratio %.6g" % (so, np.sqrt(C.sum()), np.sqrt(Vs.sum()), sm, so / sm))
print("   sums: ours %.6g MINERvA %.6g; relative %.6g %.6g; MINERvA diagonal only %.6g; ours diagonal only %.6g" % (fv.sum(), (x[c]*a).sum(), so/fv.sum(), sm/(x[c]*a).sum(), np.sqrt(np.trace(Sb)), np.sqrt(np.trace(C))))
def offdiag(V, name):
    s = np.sqrt(np.diag(V)); R = V / np.outer(s, s); o = R.copy(); np.fill_diagonal(o, 0)
    i, j = np.unravel_index(np.abs(o).argmax(), o.shape)
    raw = V.copy(); np.fill_diagonal(raw, 0); u = o[np.triu_indices(len(V), 1)]
    print("   %s: nonzero offdiag pairs %d of %d; largest |rho| rho=%.6g bins %d,%d; mean %.4g, median |rho| %.4g, positive %d, negative %d" % (name, np.count_nonzero(np.triu(raw, 1)), u.size, o[i, j], c[i], c[j], u.mean(), np.median(abs(u)), (u > 0).sum(), (u < 0).sum()))
print("3."); offdiag(Sb, "MINERvA stat"); offdiag(C, "ours")
v = X.var(0, ddof=1); g = np.diag(Vs) / v - 1
print("V_stat diagonal / replica variance - 1: max abs %.3g; ddof=0 instead: %.3g; full-matrix max abs diff / max %.3g" % (abs(g).max(), abs(np.diag(Vs)/X.var(0)-1).max(), abs(Vs - C).max() / abs(C).max()))
