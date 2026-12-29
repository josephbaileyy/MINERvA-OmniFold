#!/usr/bin/env python3
"""power_bound.py with the real shares of W above 1.8 in R12 and R15, summed from the committed fine predictions.   python -I power_shares.py INDIR
NuWro on CH: the committed combination. GENIE + 2p2h: GENIE's own shares, with the added 2p2h (GENIE + 2p2h minus GENIE) put fully below or fully above 1.8, so the truth lies between."""
import os, sys, json
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); D = sys.argv[1]
G = {}; sys.argv = ["power_bound.py", D, "vf"]
exec(open(os.path.join(HERE, "power_bound.py")).read().split("out = {}")[0], G)
E = {"pt": [0, .07, .15, .25, .33, .4, .47, .55, .7, .85, 1, 1.25, 1.5, 2.5, 4.5], "pz": [1.5, 2, 2.5, 3, 3.5, 4, 4.5, 5, 6, 7, 8, 9, 10, 15, 20, 40, 60],
     "eavail": [0, .1, .2, .4, .8, 1.5, 3, 100], "q3": [0, .2, .4, .6, .8, 1.2, 2, 100], "W": [0, 1.1, 1.4, 1.8, 2.2, 3, 100]}
shape = [len(e) - 1 for e in E.values()]
vol = np.diff(E["pt"])
for e in list(E.values())[1:]:
    vol = np.multiply.outer(vol, np.diff(e))
def sums(x, row, wcut=None):
    c = []
    for k, e in E.items():
        a, b = float(row[k + "_lo"]), float(row[k + "_hi"])
        c.append(slice(e.index(max(a, wcut)) if k == "W" and wcut else e.index(a), e.index(b)))
    return float((x.reshape(shape) * vol)[tuple(c)].sum())
fine = {}
for name, file in (("nuwro_CH", "mp3b_fine_nuwro.npz"), ("genie_cv", "mp3a_fine_genie_cv.npz")):
    z = np.load(os.path.join(D, file), allow_pickle=False); fine[name] = z["xsec_CH" if name == "nuwro_CH" else "xsec_CH_frozen"]
rows = G["rows"][8:]; mix = G["mixed"]
for name, x in fine.items():
    d = [sums(x, r) / g - 1 for r, g in zip(rows, G["pred"][name][0])]
    print(name, "regions from the fine bins / committed, minus 1:", " ".join(f"{v:+.4f}" for v in d))
w = {n: [sums(x, rows[i], 1.8) / sums(x, rows[i]) for i in mix] for n, x in fine.items()}
print("share of W > 1.8 in R12, R15:", {n: [round(v, 4) for v in s] for n, s in w.items()})
cv, mec = (G["pred"][n][0][mix] for n in ("genie_cv", "genie_mec"))
S = {"nuwro_CH": [w["nuwro_CH"]], "genie_mec": [list(np.array(w["genie_cv"]) * cv / mec), list((np.array(w["genie_cv"]) * cv + mec - cv) / mec)]}
print("GENIE + 2p2h between", S["genie_mec"])
def full(s):
    a = G["known"].copy(); a[mix] = s
    return a
for cn, C in G["cov"].items():
    for t, u in (("genie_mec", "genie_mec"), ("nuwro_CH", "nuwro_CH"), ("nuwro_CH", "genie_mec"), ("genie_mec", "nuwro_CH")):
        r = [(G["rate"](G["prepare"](G["made_up"](t, full(st), C)[0], u, C), full(sf)), G["made_up"](t, full(st), C)[1]) for st in S[t] for sf in S[u] if t != u or st == sf]
        print(f"{cn}: made-up {t}, fitted {u}: class 4 named in {min(x[0] for x in r):.3f} to {max(x[0] for x in r):.3f}, factor {r[0][1]:.2f}")
