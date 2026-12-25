#!/usr/bin/env python3
"""review's own recalculation of science's T1g-RESULT.md (director, 24 Dec 2026). Imports nothing of science's. Opens only the 22 products named in LIST, each after its sha256,
science's two files of sums (after their sha256), cells.csv and read-c-1.json. Prints sums over a whole set and shares only, never a box, a bin or a cell.
    python -I recalc_t1g.py --list LIST.sha256"""
import argparse, csv, hashlib, itertools, json, math, os, sys
import numpy as np
from scipy.optimize import lsq_linear, minimize
from scipy.stats import chi2
LISTSHA = "8779b78119adf47857d8583b8bb9312ba28308e28f134359445fc516f59950ec"; T = "/home/agent/director-tools/hub/science/"
OWN = {T + "t1h/hist-h-1.npz": "605a10a9dcd45235a0e74f2811749e224e085e6bfe98dd954d60c1082920d1bf", T + "t1/hist-1.npz": "c61fd6b81c3edaddecddeb0c954d6cd9ce4e4dc31b64f6b063f5e87410ff1901",
       T + "t1h/in/cells.csv": "6a4a4430f4f96014e6fa5163a81943a6481f87a05046666d9db27547d0443017", T + "t1g/read-c-1.json": "bd1660b67334f1b98642efdf90587f9d70d1898edcb535a4ad8342beabf277e1"}
def sha(p): return hashlib.sha256(open(p, "rb").read()).hexdigest()
a = argparse.ArgumentParser(); a.add_argument("--list", required=True); LIST = a.parse_args().list
if sha(LIST) != LISTSHA: sys.exit("STOP list")
for p, s in OWN.items():
    if sha(p) != s: sys.exit("STOP " + p)
S = ("proton", "meson", "em", "other"); V = [f"{s}_{d}" for s in S for d in ("m1", "p1")]
NAMES = ["A_zero"] + ["A_" + v for v in V + ["xtalk_m1", "xtalk_p1"]] + ["C0"] + ["B4_" + v for v in V + ["recoil_m4", "recoil_p4"]]
sums = dict(reversed(l.split()) for l in open(LIST) if l.strip()); P = {}
if sorted(sums) != sorted([f"runs/{n}.npz" for n in NAMES] + ["log/check.json"]): sys.exit("STOP other names in the list")
for n in NAMES:
    p = os.path.join(os.path.dirname(LIST), "runs", n + ".npz")
    if sha(p) != sums[f"runs/{n}.npz"]: sys.exit("STOP sha of " + n)
    with np.load(p, allow_pickle=False) as z:
        if json.loads(str(z["meta"]))["product"] != n: sys.exit("STOP record of " + n)
        P[n] = {k: z[k] for k in z.files if k != "meta"}
h, t = (dict(np.load(p, allow_pickle=False)) for p in list(OWN)[:2]); ref = json.load(open(T + "t1g/read-c-1.json"))

# ---- the sets: a 0/1 matrix from boxes (or muon bins) to bins
E = [[0, .7, 4.5], [1.5, 4.5, 60], [0, .1, .2, .4, .8, 1.5, 3, 100], [0, .2, .4, .6, .8, 1.2, 2, 100], [0, 1.1, 1.4, 1.8, 2.2, 3, 100]]
cells = list(csv.DictReader(open(T + "t1h/in/cells.csv")))
M16, M42 = np.zeros((16, 1176)), np.zeros((42, 1176))
for b, i in enumerate(itertools.product(*(range(len(e) - 1) for e in E))):
    M42[i[2] * 6 + i[4], b] = 1
    for c, r in enumerate(cells):
        if all(float(r[v + "_lo"]) <= E[k][i[k]] and E[k][i[k] + 1] <= float(r[v + "_hi"]) for k, v in enumerate(("pt", "pz", "eavail", "q3", "W"))): M16[c, b] = 1
if M16.sum(0).max() > 1: sys.exit("STOP cells overlap")
SETS = {"sixteen cells": (M16, "box"), "E_avail x W": (M42, "box"), "muon bins": (np.eye(224), "muon")}
Z = P["A_zero"]; last = lambda v: v[-1] if v.ndim == 2 else v
for k, (M, w) in list(SETS.items()):
    n = M @ Z["data_" + w]; SETS[k] = (M[(n > 0) if w == "muon" else (n >= 1000)], w)
def s(p, name, k): M, w = SETS[k]; return M @ np.asarray(last(p[f"{name}_{w}"]), float)
def mis(y, f): return y / f * f.sum() / y.sum() - 1
R = lambda x, d=1: round(float(x), d)
bad = 0
for k in SETS:
    e = np.sqrt(s(Z, "data", k) + s(Z, "bkg2", k) + s(Z, "reco_push2", k)) / s(Z, "reco_push", k)
    m = {n: (mis(s(p, "data", k) - s(p, "bkg", k), s(p, "reco_push", k)) if n[0] == "A" else mis(s(p, "reco_fake", k), s(p, "reco_push", k))) / e for n, p in P.items()}  # in units of e
    L = chi2.isf(.0027, len(e)); off = [n for n in NAMES if abs(m[n] @ m[n] - ref["every response alone, no reading"][n]["X"][k]) > .051]
    old = {f"{a}_{w}": v for a, b, c in (("data", "N", "N"), ("bkg", "B", "B"), ("reco_push", "F", "FW")) for w, v in (("box", h[b]), ("muon", t["minerva_" + c]))}
    kn = mis(s(old, "data", k) - s(old, "bkg", k), s(old, "reco_push", k)) / e; m0 = m["A_zero"]; X0 = m0 @ m0
    c2 = 100 * np.linalg.norm(m0 - kn) / np.linalg.norm(kn); same = abs(c2 - ref["control 2: difference from T1h and T1, % (at most 10)"][k]) < .006 and abs(L - ref["limits L"][k]) < .06
    bad += bool(off) + (not same)
    print(f"\n===== {k}: {len(e)} bins, X of our misfit {X0:.1f}, L {L:.1f}; the 22 values of X that differ from read-c-1.json: {off or 'none'}; control 2 {c2:.2f}%, L and control 2 the same: {same}")
    com = np.mean([(m[f"A_{q}_p1"] + m[f"A_{q}_m1"]) / 2 for q in S + ("xtalk",)], 0) - m0; res = []
    for nm, pre, base, sg in (("T1j", "A_", m0, 1), ("B4", "B4_", m["C0"], -1)):
        D = np.array([(m[f"{pre}{q}_p1"] - m[f"{pre}{q}_m1"]) / 2 for q in S]); K = np.array([(m[f"{pre}{q}_p1"] + m[f"{pre}{q}_m1"]) / 2 - base for q in S])
        print(f" {nm}: X(D) {[R(d @ d) for d in D]} all below L: {all(d @ d < L for d in D)}; X(K) {[R(x @ x) for x in K]}; likeness of D with m0 {[R(sg * d @ m0 / math.sqrt(d @ d * X0), 2) for d in D]}")
        z = lsq_linear(sg * D.T, -m0, bounds=(-2, 2), method="bvls").x; r = m0 + sg * z @ D; one = lsq_linear(sg * D.T, -m0, bounds=(-1, 1), method="bvls").x; r1 = m0 + sg * one @ D
        res.append(f"{nm} proportional {100*(1-r@r/X0):.1f}% (one s.d. {100*(1-r1@r1/X0):.1f}%), z {[R(x) for x in z]}; first-order bound {100*sum(abs(4*d@m0) for d in D)/X0:.1f}%; extra change needed to reach half: X {max(0, np.linalg.norm(r)-math.sqrt(X0/2))**2:.0f}, all four now move X {(z@D)@(z@D):.0f}")
        def curved(KK, start):
            f = lambda z: float(np.sum((start + sg * (z @ D + z ** 2 @ KK)) ** 2))
            g = sorted((np.array(c, float) for c in itertools.product(np.linspace(-2, 2, 5), repeat=4)), key=f)[:15]
            o = min((minimize(f, x, bounds=[(-2, 2)] * 4, method="L-BFGS-B") for x in g), key=lambda o: o.fun); return f"{100*(1-o.fun/X0):.1f}%, z {[R(x) for x in o.x]}"
        res.append(f"{nm} with z^2 K for every particle: {curved(K, m0)}")
        if nm == "T1j":
            res.append(f"T1j, the shift common to all five changes taken out of K and counted once: {curved(K - com, m0 + com)}; the common shift alone {100*(1-(m0+com)@(m0+com)/X0):.1f}%")
            Ks = np.array([(m[f'A_{q}_p1'] + m[f'A_{q}_m1']) / 2 - m0 for q in S + ("xtalk",)]); u = Ks / np.linalg.norm(Ks, axis=1)[:, None]
            print(f"   K of the five changes: X of the common part {com@com:.1f}, mean X of what differs {np.mean(np.sum((Ks-com)**2,1)):.1f}, mean likeness between two K {(np.sum(u@u.T)-5)/20:.2f}")
            DA = D
        else: print(f"   likeness of D in T1j and B4 {[R(x@y/math.sqrt(x@x*(y@y)),2) for x, y in zip(DA, D)]}")
    print(" MOST THE FOUR CAN EXPLAIN:"); [print("   " + x) for x in res]
    # control 2
    M, w = SETS[k]; prior_old = M @ (h["S"] if w == "box" else t["minerva_S"]); allsel = s(Z, "reco_prior", k) + (s(Z, "nontrue_prior", k) if w == "box" else 0)
    pd = mis(allsel, prior_old) / e; ten = m0 + com
    d = m0 - kn; same_y = np.array_equal(s(Z, "data", k), s(old, "data", k)); cc = np.sort(d ** 2)[::-1]
    print(f" CONTROL 2: X of the difference {d@d:.1f}; measured counts the same: {same_y}; simulation BEFORE unfolding, this file against the old one: X of the shape difference {pd@pd:.3f}, total {100*(allsel.sum()/prior_old.sum()-1):+.4f}%")
    print(f"   old misfit against the mean of the ten changed responses: X {(kn-ten)@(kn-ten):.1f}; ours against that mean {com@com:.1f}; likeness of (ours-mean) and (ours-old) {(-com)@d/math.sqrt(com@com*(d@d)):.2f}; share of the difference in its five largest bins {100*cc[:5].sum()/cc.sum():.0f}%; X of the old misfit {kn@kn:.1f}")
    want = -pd  # first order: a fold that is higher by pd makes the misfit lower by pd
    print(f"   likeness of the misfit's difference with what the simulation's difference before unfolding would give {want@d/math.sqrt(want@want*(d@d)):.2f}; X left when that is taken away {(d-want)@(d-want):.1f}; its share in the five largest bins {100*np.sort(pd**2)[::-1][:5].sum()/(pd@pd):.0f}%")
    if k == "muon bins":
        n = s(Z, "data", k); rel = allsel / prior_old - 1; big = np.argsort(pd ** 2)[::-1][:5]
        print(f"   those five bins: {100*n[big].sum()/n.sum():.2f}% of the counts, {n[big].sum():.0f} counts; bins where the simulation differs by more than 1e-6 / 0.1% / 1%: {[int((abs(rel)>q).sum()) for q in (1e-6,1e-3,1e-2)]}; sum of |difference| / total {100*abs(allsel-prior_old).sum()/prior_old.sum():.4f}%")
        print(f"   selected events without a true muon bin, left out of T1's fold: {100*t['minerva_X'].sum()/t['minerva_S'].sum():.5f}% of the weight; T1h's selected simulation in all boxes and outside against T1's: {100*((h['S'].sum()+h['S_out'][0])/(t['minerva_S'].sum()+t['minerva_X'].sum())-1):+.5f}%; fake truth-selection events left out of ours: {100*float(np.sum(Z['nontrue_prior_muon']))/float(np.sum(Z['reco_prior_muon'])):.5f}%")
        x = np.array([d[big] @ d[big], want[big] @ want[big]]); rest = np.setdiff1d(np.arange(len(d)), big); print(f"   X of the misfit's difference in those five bins {x[0]:.1f}, in the other {len(rest)} bins {d[rest]@d[rest]:.1f}")
        # fold after unfolding, per simulated event: is the mean weight per bin the same in both unfoldings?
        a = s(Z, "reco_push", k) / s(Z, "reco_prior", k); b = s(old, "reco_push", k) / prior_old; g = mis(a * allsel, b * allsel) / e
        print(f"   difference of the mean weights per bin, ours against the old unfolding: X {g@g:.1f}")
print("\nvalues that differ from science's:", bad)
