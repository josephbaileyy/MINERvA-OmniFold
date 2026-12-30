#!/usr/bin/env python3
"""How far R = (V_d + V_s + V_j) / V differs from 1 by chance, if the data (d), the simulation (s) and the shift of the coordinates (j) are independent and add.

    limits3.py COVARIANCE.npz KEY SHARES.json CASE

V is the variance of 200 replicas with all three parts. V_d and V_s use the same 200 random draws, V_j only the first NJ of them. Every part has the statistical
correlations of version 2 (KEY). Prints the 50, 95, 99 and 99.9 % points for the page's four limits. No result is read except that covariance."""
import json
import sys

import numpy as np

path, key, shares, case = sys.argv[1:]
N, T = 200, 1500
C = np.load(path, allow_pickle=False)[key]
sd = np.sqrt(np.diag(C))
w, v = np.linalg.eigh(C / np.outer(sd, sd))
L, p = (v * np.sqrt(np.clip(w, 0, None))).T, len(C)
old = np.array(json.load(open(shares))["jitter_share_of_A20_variance"])
J, D, NJ = (json.loads(case) if case[0] == "[" else None)
fj = np.broadcast_to(old if J == "old" else float(J), p) if not (J == "old" and p != 16) else np.random.default_rng(1).choice(old, p)
a, b, c = np.sqrt((1 - fj) * D), np.sqrt((1 - fj) * (1 - D)), np.sqrt(fj)
rng = np.random.default_rng(20261229)
big, med, off, share = [], [], [], []
for _ in range(T):
    d, s, j = (k * (rng.standard_normal((N, p)) @ L) for k in (a, b, c))
    V, Vs = (d + s + j).var(0, ddof=1), s.var(0, ddof=1)
    R = (d.var(0, ddof=1) + Vs + j[:NJ].var(0, ddof=1)) / V - 1
    big.append(abs(R).max()), med.append(abs(np.median(R))), off.append((abs(R) > 0.15).sum()), share.append(np.median(Vs / V) - np.median((1 - fj) * (1 - D)))
q = lambda x: " ".join(f"{y:.3f}" for y in np.quantile(x, (.5, .95, .99, .999)))
print(f"p={p} shift={J} data={D} NJ={NJ} | largest {q(big)} | median {q(med)} | beyond 0.15 {q(off)} | share of s off by sd {np.std(share):.3f}")
