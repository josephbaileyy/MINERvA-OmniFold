"""usage: python3 -I -B sum205.py CLONE : statistical uncertainty of sums over the 205 bins, ours over Ref. [7]'s."""
import sys, json
import numpy as np
R = sys.argv[1] + '/'; z = np.load(R + 'docs/orchestration/state/v2-5d-20261222/projection/projection/projection.npz')
PT = np.array([0.0, 0.075, 0.15, 0.25, 0.325, 0.4, 0.475, 0.55, 0.7, 0.85, 1.0, 1.25, 1.5, 2.5, 4.5]); PZ = np.array([1.5, 2, 2.5, 3, 3.5, 4, 4.5, 5, 6, 7, 8, 9, 10, 15, 20, 40, 60])
c = z['M205/cells'].astype(int); ar = np.outer(np.diff(PT), np.diff(PZ)).ravel()[c]
a = np.loadtxt(R + '2d-unfolding/minerva_paper_anc/cov_ptpl_minerva_inclusive_6GeV_stat.txt', delimiter=',', skiprows=1); S = np.zeros((224, 224)); S[a[:, 0].astype(int), a[:, 1].astype(int)] = a[:, 2]
S = S[np.ix_(c, c)] * np.outer(ar, ar); V = z['M205/V_stat']; f = z['M205/f'].sum()
s = lambda C, m: np.sqrt(C[np.ix_(m, m)].sum())
al = np.ones(205, bool); ip, iz = c // 16, c % 16
o = {'sum': s(V, al) / s(S, al), 'sum_percent_ours_theirs': [100 * s(V, al) / f, 100 * s(S, al) / f],
     'median_pT_rows': np.median([s(V, ip == k) / s(S, ip == k) for k in range(14)]), 'median_pz_rows': np.median([s(V, iz == k) / s(S, iz == k) for k in range(16)])}
r = np.sort(np.sqrt(np.diag(V) / np.diag(S))); o['quartiles'] = [float(x) for x in np.percentile(r, [25, 75])]
print(json.dumps(o, default=float, indent=1))
