"""Median over the 205 muon bins of sigma_stat(five-observable result, summed) / sigma_stat(Ref. [7]), as in c2_eff.py. Read only.
usage: python3 -I -B stat205.py CLONE"""
import sys, json, hashlib
import numpy as np
R = sys.argv[1] + '/'
P = R + 'docs/orchestration/state/v2-5d-20261222/projection/'
A = R + '2d-unfolding/minerva_paper_anc/'
PT = np.array([0.0, 0.075, 0.15, 0.25, 0.325, 0.4, 0.475, 0.55, 0.7, 0.85, 1.0, 1.25, 1.5, 2.5, 4.5])
PZ = np.array([1.5, 2.0, 2.5, 3.0, 3.5, 4.0, 4.5, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 15.0, 20.0, 40.0, 60.0])
z = np.load(P + 'projection/projection.npz'); cells = z['M205/cells'].astype(int)
def cov(n):
    a = np.loadtxt(A + f'cov_ptpl_minerva_inclusive_6GeV_{n}.txt', delimiter=',', skiprows=1)
    assert len(a) == 224 ** 2
    C = np.zeros((224, 224)); C[a[:, 0].astype(int), a[:, 1].astype(int)] = a[:, 2]
    return C
S, T = cov('stat'), cov('total')
assert np.array_equal(np.flatnonzero(np.diag(S) > 0), np.sort(cells)) and len(cells) == 205
s7, t7 = (np.sqrt(np.diag(C)[cells]) for C in (S, T))
assert abs(np.sqrt((s7 ** 2).sum()) / 4.63859769901624e-40 - 1) < 1e-6
area = np.outer(np.diff(PT), np.diff(PZ)).ravel()[cells]
f = z['M205/f'] / area; s = np.sqrt(np.diag(z['M205/V_stat'])) / area
X = z['M205/X_stat'] / area
# the published cross section, through the ratio that the comparison program printed
r = np.array(json.load(open(P + 'comparison/comparison.json'))['with_minerva_M205']['ratio']); f7 = f / r
out = {'median_ratio': float(np.median(s / s7)), 'median_ratio_of_fractional': float(np.median((s / f) / (s7 / f7))),
       'sqrt_trace_ratio': float(np.sqrt((s ** 2).sum() / (s7 ** 2).sum())), 'range': [float((s / s7).min()), float((s / s7).max())], 'bins_below_1': int((s < s7).sum()),
       'median_own_percent': [float(100 * np.median(s / f)), float(100 * np.median(s7 / f7))],
       'check_ref7_total_median_percent': float(100 * np.median(t7 / f7)),
       'halves_of_replicas': [float(np.median(X[i::2].std(0, ddof=1) / s7)) for i in (0, 1)], 'replicas': len(X)}
print(json.dumps(out, indent=1))
