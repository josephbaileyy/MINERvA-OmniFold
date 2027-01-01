#!/usr/bin/env python3
"""Both readings of the split runs, by chance, in both cases that can lie behind them.

    limits4.py OUT.npz COVARIANCE.npz KEY SHARES.json CASE J D        CASE: adds | once

Every part has the statistical correlations of version 2 (KEY); J is the share of the shift or scatter ("old": as at 135 MeV), D the data's share of the rest.
    adds   version 2's replica = d + s + j;  data-only d;       simulation-only s;       shift-only j     (j: the shift's own effect)       R  = (V_d + V_s + V_j) / V is 1
    once   version 2's replica = d + s + t0; data-only d + t1;  simulation-only s + t2;  shift-only t3    (t: the trees' scatter, set off once by any change, new in every run)
                                                                                                                                            R2 = (V_d + V_s - V_j) / V is 1
200 replicas, 100 shift-only runs. Saves for each trial and both readings: largest |R - 1|, |median R - 1|, number of values beyond 0.15; and the median share of the simulation minus the true one
(for 'adds' V_s / V, for 'once' (V_s - V_j) / V), and the smallest of all data and simulation shares in the second reading."""
import json
import sys

import numpy as np

out, path, key, shares, case, J, D = sys.argv[1:]
N, NJ, T, D = 200, 100, 1500, float(D)
C = np.load(path, allow_pickle=False)[key]
sd = np.sqrt(np.diag(C))
w, v = np.linalg.eigh(C / np.outer(sd, sd))
L, p = (v * np.sqrt(np.clip(w, 0, None))).T, len(C)
old = np.array(json.load(open(shares))["jitter_share_of_A20_variance"])
fj = np.full(p, float(J)) if J != "old" else old if p == len(old) else np.random.default_rng(1).choice(old, p)
a, b, c = np.sqrt((1 - fj) * D), np.sqrt((1 - fj) * (1 - D)), np.sqrt(fj)
rng, got = np.random.default_rng(20261230), []
part = lambda k, n=N: k * (rng.standard_normal((n, p)) @ L)
var = lambda x: x.var(0, ddof=1)
for _ in range(T):
    d, s, t = part(a), part(b), part(c)
    V = var(d + s + t)
    Vd, Vs, Vj = (var(d), var(s), var(t[:NJ])) if case == "adds" else (var(d + part(c)), var(s + part(c)), var(part(c, NJ)))
    row = []
    for R in ((Vd + Vs + Vj) / V - 1, (Vd + Vs - Vj) / V - 1):
        row += [abs(R).max(), abs(np.median(R)), (abs(R) > 0.15).sum()]
    s_share = (Vs if case == "adds" else Vs - Vj) / V
    got.append(row + [np.median(s_share) - np.median((1 - fj) * (1 - D)), min(((Vd - Vj) / V).min(), ((Vs - Vj) / V).min())])
np.savez(out, got=np.array(got), p=p, case=case, J=J, D=D)
