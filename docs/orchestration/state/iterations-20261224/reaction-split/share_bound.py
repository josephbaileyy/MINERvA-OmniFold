#!/usr/bin/env python3
"""Second argument, for classes 1 to 3: a class c with share s_c of a prediction above pT 0.7 needs the factor k = 1 + gap / s_c, so k <= 2 needs s_c >= gap (both as shares of the prediction).
In the same-program case the fitted k is centred on that value, so a class that needs k > 2 is named in fewer than half of the scatters.   python -I share_bound.py INDIR"""
import csv, json, sys
import numpy as np
I = sys.argv[1].rstrip("/") + "/"
rows = list(csv.DictReader(open(I + "vf-cells.csv")))[8:]
f = np.array([float(r["f_cm2_per_nucleon"]) for r in rows])
P = {p["name"]: p for p in json.load(open(I + "vf-pred.json"))["predictions"]}
n = json.load(open(I + "native.json"))["generator_definitions"]["native_chi2"]["reported"]
g = {k: np.array(P[k]["g_cm2_per_nucleon"])[8:] for k in ("genie_cv", "genie_mec")} | {"nuwro_CH": np.array(n["g"])[8:]}
e = {k: np.sqrt(np.array(P[k]["V_g_cm4_per_nucleon2"])[8:]) for k in ("genie_cv", "genie_mec")}
above = np.array([float(r["W_lo"]) >= 1.8 for r in rows])          # R12 and R15 counted fully below 1.8: favourable
for k in ("genie_mec", "nuwro_CH"):
    t = g[k].sum(); print(f"{k}: gap {(f.sum() - t) / t:.3f} of the prediction; W < 1.8 at most {g[k][~above].sum() / t:.3f}; two classes with factors up to 2 need at least {2 * (f.sum() - t) / t:.3f}")
d = (g["genie_mec"] - g["genie_cv"]).sum(); s = np.sqrt((e["genie_mec"] ** 2 + e["genie_cv"] ** 2).sum()); gap = f.sum() - g["genie_mec"].sum()
print(f"2p2h in GENIE: share {d / g['genie_mec'].sum():.4f} +- {s / g['genie_mec'].sum():.4f}, factor needed {1 + gap / d:.1f} (from {1 + gap / (d + 2 * s):.1f} to {1 + gap / (d - 2 * s):.1f} at 2 statistical errors)")
