"""Where does the shape-only chi2 of 1135 for 204 come from? A description, made AFTER version 2's values were opened (2026-12-23). It changes no rule.

    shape_study.py            from anywhere in the repository; prints everything, writes nothing

The statistic is the committed program's own (v2_projection_compare.shape and chi2): both results divided by their sums, MINERvA's covariance propagated
through that division, and the bin with version 2's largest content dropped. chi2 doesn't depend on which bin is dropped.
Two controls stop the study if they fail: version 2 must give comparison.json's number, and the separate 2D result the note's 426.2085."""
import json
import sys
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[5]
sys.path.insert(0, str(REPO / "nd-unfolding"))
import v2_projection_compare as vq  # noqa: E402

pj = vq.pj
P = REPO / "docs/orchestration/state/v2-5d-20261222/projection"
V1 = REPO / "docs/orchestration/state/proj5d-published-r2-20261210/proj5d-out.json"
NOTE_2D = 426.2085                                  # 2d-closeout/diag-qr-alone-vs-ref7-20261208/README.md, "V_pub Jacobian, published edges"

view = json.loads((P / "projection/projection.json").read_text())["views"]["M205"]
said = json.loads((P / "comparison/comparison.json").read_text())["shape_only"]
cell = np.array(view["cells"])
pub = vq.read_minerva()
m, Vm = pub["x"][cell], pub["V"][np.ix_(cell, cell)]
f, added = np.array(view["f_B"]), np.array(view["added_share"])
two, ibu = (x[cell] for x in vq.read_2d())
old = json.loads(V1.read_text())["bins"]
assert [16 * (b["ip"] - 1) + b["iz"] - 1 for b in old] == cell.tolist()
v1 = m * (1 + np.array([b["rel"] for b in old]))
row, col, drop = cell // 16, cell % 16, said["dropped_bin"]
_, C = vq.shape(m, Vm, drop)


def d_of(x):
    keep = np.arange(x.size) != drop
    return (x / x.sum() - m / m.sum())[keep]


def test(x) -> float:
    return vq.chi2(d_of(x), C)


def put_back(x, bins):
    """x with these bins at MINERvA's values, scaled to x's total."""
    x = x.copy()
    x[bins] = m[bins] * x.sum() / m.sum()
    return x


def line(what, x, extra=""):
    print(f"  {what:<66}{test(x):8.1f}{extra}")


print("1. Controls")
a, b = test(f), test(two)
print(f"  version 2: {a:.4f}, comparison.json {said['primary']['chi2']:.4f}; separate 2D result: {b:.4f}, the note's {NOTE_2D}")
if abs(a / said["primary"]["chi2"] - 1) > 1e-9 or abs(b - NOTE_2D) > 1e-3:
    raise SystemExit("STOP: a control failed")

print("2. The same statistic, 204 degrees of freedom")
line("version 2, projected", f)
line("version 1, projected (its published ratios)", v1)
line("version 2 without the 2,801 added events", f * (1 - added))
line("separate 2D result", two)
line("2D IBU, ten iterations", ibu)
corner = (row == 0) & (col >= 12)
line("version 2, the 4 bins pT < 0.075, p|| > 10 at MINERvA's values", put_back(f, corner))
line("version 1, the same 4 bins at MINERvA's values", put_back(v1, corner))
line("separate 2D result, the same 4 bins at MINERvA's values", put_back(two, corner))
big = added > 0.005
line(f"version 2, the {big.sum()} bins with more than 0.5 % added events at MINERvA's", put_back(f, big))
few = cell == 216
line("version 2, the hatched bin (fewer than 100 events) at MINERvA's", put_back(f, few))
hi = col >= 12
line(f"version 2, all {hi.sum()} bins with p|| > 10 at MINERvA's", put_back(f, hi))
line(f"separate 2D result, all {hi.sum()} bins with p|| > 10 at MINERvA's", put_back(two, hi))

print("3. By pT row. share: the row's part of d'C^-1 d (the parts add up to chi2 and can be negative; they depend on the dropped bin).")
print("   without: chi2 with the row at MINERvA's values.   alone: chi2 with all other rows at MINERvA's values")
print("   pT row            bins | version 2: share without  alone | separate 2D: share without  alone")
keep = np.arange(f.size) != drop
parts = {k: d_of(x) * np.linalg.solve(C, d_of(x)) for k, x in (("f", f), ("two", two))}
for r in range(14):
    at = row == r
    s = {k: v[at[keep]].sum() for k, v in parts.items()}
    print(f"   {pj.PT[r]:5.3f} - {pj.PT[r + 1]:5.3f}  {at.sum():8d} | {s['f']:16.1f} {test(put_back(f, at)):7.1f} {test(put_back(f, ~at)):6.1f} |"
          f" {s['two']:18.1f} {test(put_back(two, at)):7.1f} {test(put_back(two, ~at)):6.1f}")
print("   by p|| column (GeV/c)")
for c in range(16):
    at = col == c
    s = {k: v[at[keep]].sum() for k, v in parts.items()}
    print(f"   {pj.PZ[c]:5.1f} - {pj.PZ[c + 1]:5.1f}  {at.sum():8d} | {s['f']:16.1f} {test(put_back(f, at)):7.1f} {test(put_back(f, ~at)):6.1f} |"
          f" {s['two']:18.1f} {test(put_back(two, at)):7.1f} {test(put_back(two, ~at)):6.1f}")

print("4. By eigenvalue of MINERvA's shape covariance in correlation form, smallest first. Each of the 204 directions would give about 1")
u = np.sqrt(np.diag(C))
e, U = np.linalg.eigh(C / np.outer(u, u))
z2 = {k: (U.T @ (d_of(x) / u)) ** 2 / e for k, x in (("version 2", f), ("version 1", v1), ("separate 2D", two))}
dd = (f / f.sum() - two / two.sum())[keep]
z2["v2 - separate 2D"] = (U.T @ (dd / u)) ** 2 / e
print("   directions   eigenvalues            " + "".join(f"{k:>18}" for k in z2))
for i, j in ((0, 5), (5, 10), (10, 20), (20, 50), (50, 100), (100, 150), (150, 204)):
    print(f"   {i + 1:3d} - {j:3d}    {e[i]:.1e} - {e[j - 1]:.1e}  " + "".join(f"{v[i:j].sum():18.1f}" for v in z2.values()))
print("   sum                                 " + "".join(f"{v.sum():18.1f}" for v in z2.values()))
for k, v in z2.items():
    top = np.argsort(-v)[:6]
    print(f"   {k}: largest single directions " + ", ".join(f"no. {t + 1} ({v[t]:.0f})" for t in top) + f"; the 10 largest hold {np.sort(v)[-10:].sum() / v.sum():.0%}, {int((v > 4).sum())} of 204 exceed 4")
n = max(z2["version 2"].argmax(), 0)
w = U[:, n]
print(f"   version 2's largest direction, no. {n + 1}: the bins that weigh most in it: " + "; ".join(
    f"pT {pj.PT[row[keep][i]]:g}-{pj.PT[row[keep][i] + 1]:g}, p|| {pj.PZ[col[keep][i]]:g}-{pj.PZ[col[keep][i] + 1]:g} ({w[i]:+.2f})" for i in np.argsort(-abs(w))[:6]))

print("5. Without the least certain directions: chi2 from the directions whose eigenvalue is above a cut")
for cut in (0, 1e-4, 1e-3, 1e-2, 1e-1):
    k = e > cut
    print(f"   above {cut:7.0e}: {k.sum():3d} directions: " + ", ".join(f"{q} {v[k].sum():.1f}" for q, v in z2.items()))

z = np.load(P / "projection/projection.npz")
print("6. What our own uncertainty would add on average if both results had the same true shape and were independent: trace(C^-1 S),")
print("   S = our covariance propagated to the shape. MINERvA's own uncertainty adds 204 on top. The results are not independent, so this is a scale, not a test")
for k, what in (("M205/V_stat", "statistical block only"), ("M205/V", "whole covariance")):
    print(f"   {what:<26}{np.trace(np.linalg.solve(C, vq.shape(f, z[k], drop)[1])):8.1f}")
