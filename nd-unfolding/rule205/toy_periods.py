"""Made-up events only: what the run-period term does to a test of ln(A/B) when the periods do NOT differ.

205 bins, 20,000 events each on average. B counts every event once. A gives an event a weight that depends on a hidden class (10 classes), so A and B
share their events but scatter differently. Both are smeared over neighbouring bins. Three periods with shares e share out the same events.
Replicas give each event a Poisson(1) number, the same for A and B. The period term is version 2's: k sum e g g^T, k = V2/(1-V2), here with g_A - g_B.
"""
import json, sys
import numpy as np
from scipy import stats
rng = np.random.default_rng(20261229)
P, H, NREP, SETS, PER = 205, 10, 2000, 24, 250
N = 20000 * np.exp(rng.normal(0, 0.6, P)); hid = rng.dirichlet(np.full(H, 5.0), P); mu = N[:, None] * hid
w = np.exp(np.linspace(-0.35, 0.35, H)); w = w / (hid @ w)[:, None]                 # A = B on average, in every bin
S = np.eye(P) * 0.7; i = np.arange(P - 1); S[i, i + 1] = S[i + 1, i] = 0.15; S /= S.sum(0)
a0, b0 = S @ (mu * w[:, :] if w.ndim == 2 else mu * w).sum(1), S @ mu.sum(1)
def ab(n): return (n * w).sum(-1) @ S.T, n.sum(-1) @ S.T
def two(n):                                                                         # bins, then total
    a, b = ab(n); return np.log(a / b) - np.log(a0 / b0), np.log(a.sum(-1) / b.sum(-1)) - np.log(a0.sum() / b0.sum())
def hot(T2, p, n): return stats.f.sf(T2 * (n - p) / (p * (n - 1)), p, n - p)         # Hotelling
Q = np.linalg.qr(rng.normal(size=(P, 6)))[0]
out = {}
for shares in ([1/3, 1/3, 1/3], [.5, .3, .2], [.1, .3, .6]):
    e = np.array(shares); V2 = e @ e; k = V2 / (1 - V2)
    r = {x: [] for x in ("ratio", "ratio_tot", "p_joint", "p_joint_per", "p_joint_sys", "p_tot", "p_tot_per", "big", "big_per", "pw", "pw_per", "pj", "pj_per")}
    for s in range(SETS):
        base = rng.poisson(mu); R, Rt = two(rng.poisson(np.broadcast_to(base, (NREP, P, H))).astype(float))
        C, vt = np.cov(R, rowvar=False), Rt.var(ddof=1); Ci = np.linalg.inv(C); sd = np.sqrt(np.diag(C))
        B = Q * sd[:, None] * 8                                                      # six made-up shared variations, known exactly
        Csi = np.linalg.inv(C + B @ B.T)
        for _ in range(PER):
            n = np.stack([rng.poisson(mu * x) for x in e]); d, dt = two(n.sum(0).astype(float))
            aX, bX = zip(*(ab(m.astype(float)) for m in n)); g = []; gt = []
            for Y, Y0, sg in ((np.array(aX), a0, 1), (np.array(bX), b0, -1)):
                q = Y / (e[:, None] * Y0); g.append(sg * (q / (e @ q) - 1)); q = Y.sum(1) / (e * Y0.sum()); gt.append(sg * (q / (e @ q) - 1))
            g, gt = g[0] + g[1], gt[0] + gt[1]
            U = (np.sqrt(k * e)[:, None] * g).T; vp = k * (e @ gt ** 2)              # C_per = U U^T, rank 2
            r["ratio"].append(np.mean((U ** 2).sum(1) / sd ** 2)); r["ratio_tot"].append(vp / vt)
            def chi(x):
                t = Ci @ x; y = U.T @ t; return x @ t, x @ t - y @ np.linalg.solve(np.eye(3) + U.T @ Ci @ U, y)
            c0, c1 = chi(d); r["p_joint"].append(hot(c0, P, NREP)); r["p_joint_per"].append(hot(c1, P, NREP))
            ds = d + B @ rng.normal(size=6); r["p_joint_sys"].append(hot(ds @ Csi @ ds, P, NREP))
            r["p_tot"].append(2 * stats.norm.sf(abs(dt) / vt ** .5)); r["p_tot_per"].append(2 * stats.norm.sf(abs(dt) / (vt + vp) ** .5))
            r["big"].append(np.sum(abs(d) > 2 * sd)); r["big_per"].append(np.sum(abs(d) > 2 * np.sqrt(sd ** 2 + (U ** 2).sum(1))))
            x = dt + 3 * vt ** .5; r["pw"].append(2 * stats.norm.sf(abs(x) / vt ** .5)); r["pw_per"].append(2 * stats.norm.sf(abs(x) / (vt + vp) ** .5))
            c0, c1 = chi(d + 0.55 * sd * np.sign(np.sin(np.arange(P) / 9))); r["pj"].append(hot(c0, P, NREP)); r["pj_per"].append(hot(c1, P, NREP))
    o = {"2k": 2 * k, "experiments": SETS * PER}
    for x, v in r.items(): o[x] = float(np.mean(v)) if not x.startswith("p") else float(np.mean(np.array(v) < 0.025))
    o["big_5_95"] = np.percentile(r["big"], [5, 95]).tolist()
    out[str([round(x, 2) for x in shares])] = o
print(json.dumps(out, indent=1))
