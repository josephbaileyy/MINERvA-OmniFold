"""Median over the 205 muon bins of (our statistical standard deviation / MINERvA's), note-exec, 2026-12-27.

usage: stat205_noteexec.py projection.npz stat_cov.txt bin_mapping.txt data_result.txt

Ours: M205/V_stat, cm^2 per nucleon, integrated over each bin. Theirs: per bin area, so times the area.
The release's text prints the pT edges with two decimals (0.07, 0.33, 0.47); the edges in use are 0.075, 0.325, 0.475.
Both sets are calculated, and the published central values and uncertainties are used as controls.
"""
import csv
import sys

import numpy as np

ours_file, stat_file, map_file, data_file = sys.argv[1:5]
z = np.load(ours_file, allow_pickle=False)
cells, vs, x, f, g = (z["M205/" + k] for k in ("cells", "V_stat", "X_stat", "f", "g"))

table = np.loadtxt(stat_file, delimiter=",", skiprows=1)
assert table.shape == (224 * 224, 3)
theirs = np.full((224, 224), np.nan)
theirs[table[:, 0].astype(int), table[:, 1].astype(int)] = table[:, 2]
assert np.isfinite(theirs).all() and np.array_equal(theirs, theirs.T)
assert np.array_equal(np.flatnonzero(np.diag(theirs) > 0), cells) and len(cells) == 205

low_high = {}
place = {}
with open(map_file) as fh:
    for r in csv.DictReader(fh):
        i = int(r["GlobalID"])
        low_high[i] = [float(r[k]) for k in ("P||bin_lowedge", "P||bin_highedge", "Ptbin_lowedge", "Ptbin_highedge")]
        place[int(r["P||bin"]), int(r["Ptbin"])] = i
exact = {0.07: 0.075, 0.33: 0.325, 0.47: 0.475}


def area(i, fix):
    a, b, c, d = low_high[i]
    if fix:
        c, d = exact.get(c, c), exact.get(d, d)
    return (b - a) * (d - c)


data = np.zeros((224, 3))
with open(data_file) as fh:
    for r in csv.DictReader(fh):
        data[place[int(r["P||bin"]), int(r["Ptbin"])]] = [float(r[k]) for k in ("cross_section", "statistical_uncertainty", "total_uncertainty")]

sd = np.sqrt(np.diag(theirs))[cells]
ours = np.sqrt(np.diag(vs))
own = np.std(x, axis=0, ddof=1)
print("control: sqrt(diag of their matrix) / printed statistical uncertainty: min, max", (sd / data[cells, 1]).min(), (sd / data[cells, 1]).max())
print("control: V_stat's sigma / std of the 2,000 rows (ddof 1): min, max", (ours / own).min(), (ours / own).max())
print("        and against that times f/g: largest difference", np.abs(ours / (own * f / g) - 1).max())
for fix in (True, False):
    a = np.array([area(i, fix) for i in cells])
    r = ours / (sd * a)
    rel = (ours / f) / (sd / data[cells, 0])
    c = f / (data[cells, 0] * a)
    print(f"\npT edges {'exact (0.075, 0.325, 0.475)' if fix else 'as printed in the text file'}")
    print(f"  MEDIAN {np.median(r):.6f}   ours smaller in {(r < 1).sum()} of {len(r)}   quartiles {np.percentile(r, 25):.4f} {np.percentile(r, 75):.4f}   min {r.min():.4f} max {r.max():.4f}")
    print(f"  largest five {np.sort(r)[-5:].round(3)} in bins {cells[np.argsort(r)[-5:]]}")
    print(f"  with the 2,000 rows' own std: median {np.median(own / (sd * a)):.6f}")
    print(f"  ratio of relative uncertainties: median {np.median(rel):.6f}")
    print(f"  sqrt(trace) ratio, per area {np.sqrt(((ours / a) ** 2).sum() / (sd ** 2).sum()):.4f}, integrated {np.sqrt((ours ** 2).sum() / ((sd * a) ** 2).sum()):.4f}")
    print(f"  central values: total ours/theirs {f.sum() / (data[cells, 0] * a).sum():.4f}; median ratio by pT row {[round(float(np.median(c[cells // 16 == k])), 3) for k in range(14)]}")
print("\nrelative statistical uncertainty, median: ours %.4f, theirs %.4f" % (np.median(ours / f), np.median(sd / data[cells, 0])))
S = theirs[np.ix_(cells, cells)]
for name, m in (("ours", vs), ("theirs", S)):
    s = np.sqrt(np.diag(m)); k = m / np.outer(s, s)
    print(f"correlations of neighbours in p||, {name}: median {np.median([k[i, i + 1] for i in range(204) if cells[i + 1] == cells[i] + 1 and cells[i] % 16 != 15]):.3f}")
a = np.array([area(i, True) for i in cells])
print("statistical uncertainty of the sum of the 205 bins: ours / theirs %.4f" % np.sqrt(vs.sum() / (a @ S @ a)))
