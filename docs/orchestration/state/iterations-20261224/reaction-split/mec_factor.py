#!/usr/bin/env python3
"""By which factor k would 2p2h (MEC) in GENIE have to grow to close the summed gap above pT 0.7 GeV/c?   python -I mec_factor.py INDIR
f = our sum over R08 to R15, m = GENIE + MEC, c = GENIE. The gap is closed if D(k) = f - m - (k - 1)(m - c) = f - k m + (k - 1) c is 0.
Range: all k with |D(k)| <= z s(k), s^2 = 1'C1 + k^2 V_m + (k - 1)^2 V_c (Fieller; the correlations between the regions are in 1'C1).
Second, independent way: 2 million random draws of f, m and c (quantiles of k)."""
import csv, json, sys
import numpy as np
I = sys.argv[1].rstrip("/") + "/"
f = np.array([float(r["f_cm2_per_nucleon"]) for r in csv.DictReader(open(I + "vf-cells.csv"))])[8:].sum()
P = {p["name"]: p for p in json.load(open(I + "vf-pred.json"))["predictions"]}
g, v = ({k: float(np.array(P[k][w])[8:].sum()) for k in ("genie_mec", "genie_cv")} for w in ("g_cm2_per_nucleon", "V_g_cm4_per_nucleon2"))
m, c, vm, vc = g["genie_mec"], g["genie_cv"], v["genie_mec"], v["genie_cv"]
f, m, c = f / 1e-39, m / 1e-39, c / 1e-39; vm, vc = vm / 1e-78, vc / 1e-78
for name in ("vf", "cpl"):
    C = np.array([[float(x) for x in r[1:]] for r in list(csv.reader(open(I + name + "-cov.csv")))[1:]])[8:, 8:] / 1e-78
    vf = C.sum(); k0 = 1 + (f - m) / (m - c); d = np.random.default_rng(5).standard_normal((3, 2_000_000))
    F, M, G = f + d[0] * vf ** .5, m + d[1] * vm ** .5, c + d[2] * vc ** .5
    line = [f"{'with' if name == 'vf' else 'without'} the scaling: our sum known to {100 * vf ** .5 / f:.1f}% (uncorrelated it would be {100 * np.trace(C) ** .5 / f:.1f}%), gap {100 * (f - m) / m:.1f} +- {100 * (vf + vm) ** .5 / m:.1f}% of the prediction; factor {k0:.1f}"]
    kk = 1 + (F - M) / (M - G)
    for z, lab, q in ((1, "68%", .158655), (1.959964, "95%", .025)):
        # (f - c - k (m - c))^2 = z^2 (vf + vc + k^2 (vm + vc) - 2 k vc)
        A = (m - c) ** 2 - z * z * (vm + vc); B = -2 * (f - c) * (m - c) + 2 * z * z * vc; E = (f - c) ** 2 - z * z * (vf + vc)
        lo, hi = sorted(np.roots([A, B, E]).real); assert A > 0 and B * B > 4 * A * E
        line.append(f"{lab}: {lo:.1f} to {hi:.1f} (draws {np.quantile(kk, q):.1f} to {np.quantile(kk, 1 - q):.1f})")
    print("; ".join(line))
    print("   draws with a factor of at most 2:", f"{np.mean((kk <= 2) & (M > G)):.4f}", " at most 3:", f"{np.mean((kk <= 3) & (M > G)):.4f}")
