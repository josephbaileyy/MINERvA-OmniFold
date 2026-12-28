#!/usr/bin/env python3
"""Upper bound on the power check of SPLIT-RULES.md for class 4 (everything but quasi-elastic and 2p2h at W above 1.8), from committed numbers only.
Needs no event file. Our result enters only through its covariance and the size of the missing part above pT 0.7 GeV/c, as in the rules.
In regions with one W range the share of W > 1.8 is known (0 or 1). In R12 and R15 it isn't, so every pair of shares on a grid is tried and the best one counts.
Two favourable simplifications:
 1  the only competitor is the common factor (the rules also demand 4 against classes 1 to 3)
 2  the shares of R12 and R15 are chosen to give the highest rate, separately for each case
All of W > 1.8 is taken as class 4 (quasi-elastic and 2p2h above 1.8 move the rate by a few points either way; review's scan: at most 0.37 in the case that decides).
   python -I power_bound.py INDIR vf|cpl     (vf: with the scaling, the one that decides; needed: 0.60 in every case)"""
import csv, json, sys
import numpy as np
I = sys.argv[1].rstrip("/") + "/"
rows = list(csv.DictReader(open(I + "vf-cells.csv")))
f = np.array([float(x["f_cm2_per_nucleon"]) for x in rows])[8:]
lo, up = (np.array([float(x[k]) for x in rows])[8:] for k in ("W_lo", "W_hi"))
cov = {n: np.array([[float(v) for v in r[1:]] for r in list(csv.reader(open(I + n + "-cov.csv")))[1:]])[8:, 8:] for n in ("vf", "cpl")}
pred = {p["name"]: (np.array(p["g_cm2_per_nucleon"])[8:], np.array(p["V_g_cm4_per_nucleon2"])[8:]) for p in json.load(open(I + "vf-pred.json"))["predictions"] if len(p["cells"]) == 16}
n = json.load(open(I + "native.json"))["generator_definitions"]["native_chi2"]["reported"]
pred["nuwro_CH"] = (np.array(n["g"])[8:], (np.array(n["sigma_Vg_over_f"]) * np.array(n["f"]))[8:] ** 2)
assert np.allclose(np.array(n["f"])[8:], f, rtol=1e-12) and all(np.allclose(c, c.T, rtol=1e-12) for c in cov.values())
LIM = 14.067140449340169          # chi2, 7 degrees of freedom, p = 5%
known = np.where(lo >= 1.8, 1., np.where(up <= 1.8, 0., np.nan))
mixed = np.where(np.isnan(known))[0]
assert [rows[8 + i]["cell"] for i in mixed] == ["R12", "R15"]
N = 4000
Z = np.random.default_rng(20261228).standard_normal((N, 8))


def made_up(truth, a_t, C):
    g = pred[truth][0]
    c4 = g * a_t
    k = 1 + (f - g).sum() / c4.sum()                    # the missing part is as large as in reality
    return g + (k - 1) * c4 + Z @ np.linalg.cholesky((C + C.T) / 2).T, float(k)


def prepare(y, fit, C):
    """everything that doesn't depend on the fitted shares"""
    h, vh = pred[fit]
    Mi = np.linalg.inv((C + C.T) / 2 + np.diag(vh))
    yM = y @ Mi
    yy, yh = np.einsum("ij,ij->i", yM, y), yM @ h
    return h, Mi, yM, yy, yy - yh ** 2 / (h @ Mi @ h)    # the last one: chi2 of the common factor


def rate(p, a_f):
    """share of the scatters in which class 4 is named, against the common factor alone"""
    h, Mi, yM, yy, xc = p
    part, rest = h * a_f, h * (1 - a_f)
    pp, dp = part @ Mi @ part, yM @ part - rest @ Mi @ part
    k4 = dp / pp
    x4 = yy - 2 * (yM @ rest) + rest @ Mi @ rest - dp ** 2 / pp
    return float(np.mean((x4 <= LIM) & (k4 >= .5) & (k4 <= 2) & (xc - x4 >= 4)))


grid = np.linspace(0, 1, 11)
def shares():
    for a in grid:
        for b in grid:
            s = known.copy(); s[mixed] = a, b
            yield (a, b), s
out = {}
C = cov[sys.argv[2]]
flat = known.copy(); flat[mixed] = .3
for t, u in (("genie_mec", "genie_mec"), ("nuwro_CH", "nuwro_CH"), ("nuwro_CH", "genie_mec"), ("genie_mec", "nuwro_CH")):
    best = (-1.,)
    for at, st in shares():
        y, k = made_up(t, st, C)
        p = prepare(y, u, C)
        for af, sf in (((at, st),) if t == u else shares()):
            r = rate(p, sf)
            if r > best[0]:
                best = (r, at, af, round(k, 2))
    out[f"{sys.argv[2]}: made-up {t}, fitted {u}"] = {"highest rate": best[0], "shares R12, R15 made-up": [round(float(x), 1) for x in best[1]], "fitted": [round(float(x), 1) for x in best[2]], "k": best[3], "rate with both shares 0.3": rate(prepare(made_up(t, flat, C)[0], u, C), flat)}
print(json.dumps(out, indent=1))
