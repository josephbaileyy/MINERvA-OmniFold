#!/usr/bin/env python3
"""topdev_fig12.py: Fig. 12's largest departures and the grey cells' purity, read-only (2026-11-29).

usage: python3 -I topdev_fig12.py <finalA capture stem (cap/negweight_ratio_2d.pdf)> <inputs dir> <cov root file>
       (figenv/rootmpl3108: numpy and ROOT)

1. From the plotted ratio mesh in the finalA capture (i0.array, masked; [p_T bin, p_par bin]): the count of drawn cells
   and the five largest |r - 1| with their cells.
2. The same five recomputed from the inputs with the producer's rule (purity > 1e-3 x max; r = negweight / purity);
   they must agree exactly with the capture.
3. purity/max for the cells the floor blanks: the 19 outside the reported set (TotalCovariance diag > 0,
   gid = (ptbin-1)*16 + (pzbin-1)) and the 27 inside it; the largest of each, and whether it is strictly below 1e-3.
Exit 0 only if 2 agrees and every blanked cell is strictly below 1e-3.
"""
import sys
import numpy as np
import ROOT

cap, inp, covf = sys.argv[1:4]
z = np.load(cap + ".npz")
r_cap = np.ma.MaskedArray(z["i0.array"], mask=z["i0.array.mask"])
PT = [0, 0.07, 0.15, 0.25, 0.33, 0.4, 0.47, 0.55, 0.7, 0.85, 1.0, 1.25, 1.5, 2.5, 4.5]
PZ = [1.5, 2.0, 2.5, 3.0, 3.5, 4.0, 4.5, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 15.0, 20.0, 40.0, 60.0]


def load(path):
    f = ROOT.TFile.Open(path, "READ")
    h = f.Get("hXSec2D")
    a = np.array([[h.GetBinContent(ix + 1, iy + 1) for iy in range(h.GetNbinsY())] for ix in range(h.GetNbinsX())])
    ex = [h.GetXaxis().GetBinLowEdge(i + 1) for i in range(h.GetNbinsX())] + [h.GetXaxis().GetBinUpEdge(h.GetNbinsX())]
    ey = [h.GetYaxis().GetBinLowEdge(i + 1) for i in range(h.GetNbinsY())] + [h.GetYaxis().GetBinUpEdge(h.GetNbinsY())]
    f.Close()
    return a, np.array(ex), np.array(ey)


pur, ex, ey = load(f"{inp}/2d_xsec_purity_seed1_hist5.root")
neg, _, _ = load(f"{inp}/2d_xsec_negweight_seed1_hist5.root")
assert np.allclose(ex, PT) and np.allclose(ey, PZ), (ex, ey)
floor = 1e-3 * pur.max()
kept = pur > floor
r_in = np.where(kept, neg / np.where(kept, pur, 1.0), np.nan)
assert r_cap.shape == pur.shape == (14, 16), r_cap.shape
r_cap = r_cap.reshape(14, 16)


def cell(i, j):
    return f"p_T bin {i + 1} ({PT[i]:g}-{PT[i + 1]:g} GeV/c), p_par bin {j + 1} ({PZ[j]:g}-{PZ[j + 1]:g} GeV/c)"


ok = True
drawn = ~np.ma.getmaskarray(r_cap)
print(f"# topdev_fig12.py\n== 1. the plotted ratio mesh (finalA capture i0.array): {int(drawn.sum())} drawn cells")
dev = np.where(drawn, np.abs(np.ma.filled(r_cap, 1.0) - 1.0), -1.0)
order = np.argsort(dev, axis=None)[::-1][:5]
for k, f in enumerate(order, 1):
    i, j = divmod(int(f), 16)
    print(f"  {k}. {cell(i, j)}: r = {float(r_cap[i, j]):.6f}, r - 1 = {100 * (float(r_cap[i, j]) - 1):+.2f}%")
print("== 2. the same, recomputed from the inputs (purity > 1e-3 x max; r = negweight / purity)")
same_mask = np.array_equal(drawn, kept)
same_vals = np.array_equal(np.ma.filled(r_cap, np.nan)[drawn], r_in[kept])
order_in = np.argsort(np.where(kept, np.abs(r_in - 1.0), -1.0), axis=None)[::-1][:5]
ok &= same_mask and same_vals and list(order_in) == list(order)
print(f"  {'OK  ' if same_mask else 'FAIL'} drawn cells == kept cells ({int(kept.sum())})")
print(f"  {'OK  ' if same_vals else 'FAIL'} plotted values == recomputed ratios, exactly")
print(f"  {'OK  ' if list(order_in) == list(order) else 'FAIL'} the same five cells, in the same order")
print("== 3. purity/max in the blanked (grey) cells")
fc = ROOT.TFile.Open(covf, "READ")
m = fc.Get("TotalCovariance")
diag = np.array([m(g, g) for g in range(m.GetNrows())])
fc.Close()
assert diag.size == 224, diag.size
rep = (diag > 0).reshape(14, 16)
pm = pur / pur.max()
print(f"  reported (TotalCovariance diag > 0): {int(rep.sum())}; blanked: {int((~kept).sum())}; "
      f"kept but not reported: {int((kept & ~rep).sum())}")
for name, sel in (("not reported", ~kept & ~rep), ("reported", ~kept & rep)):
    v = pm[sel]
    strict = bool(np.all(v < 1e-3))
    ok &= strict
    if v.max() == 0:
        where = f"all {v.size} are exactly 0"
    else:
        i, j = np.argwhere(sel & (pm == v.max()))[0]
        where = f"largest purity/max = {v.max():.6e} at {cell(i, j)}"
    print(f"  {'OK  ' if strict else 'FAIL'} {int(sel.sum())} blanked cells {name}: {where}; all strictly < 1e-3: {strict}")
v = pm[~kept & ~rep]
print(f"  the 19 not reported, purity/max sorted: {', '.join(f'{x:.3e}' for x in np.sort(v)[::-1])}")
print(f"  smallest purity/max among the drawn cells: {pm[kept].min():.6e}")
print(f"TOPDEV :: {'PASS' if ok else 'FAIL'}")
sys.exit(0 if ok else 1)
