#!/usr/bin/env python3
"""AFTERWARDS, not a reading: what the numbers printed in read-c-1.json allow at most.   ~/venv-parity/bin/python -I after_c.py

T1j. With m(z) = m0 + sum z D:  X(m0) - X(z) = -2 sum z <m0, D> - |sum z D|^2  <=  sum |z| |2 <m0, D>|, and 2 <m0, D> = (X_up - X_down) / 2 if the changes are linear.
     So at |z| <= 2 the share explained is at most  sum |X_up - X_down| / X0.
B4.  Only sizes are printed, so the bound is weaker: |sum z D| <= 2 sum |D|, |D| <= (sqrt X_up + sqrt X_down) / 2.
Cells: |change| <= 2 sum |D| in that cell, beside our data's misfit there.
"""
import hashlib, json, math, os
f = os.path.join(os.path.dirname(os.path.abspath(__file__)), "read-c-1.json")
assert hashlib.sha256(open(f, "rb").read()).hexdigest() == "bd1660b67334f1b98642efdf90587f9d70d1898edcb535a4ad8342beabf277e1"
r = json.load(open(f))["every response alone, no reading"]
S = ("proton", "meson", "em", "other")
C = [k for k in r["A_zero"] if k.startswith("misfit")][0]
for k in ("sixteen cells", "E_avail x W", "muon bins"):
    X0 = r["A_zero"]["X"][k]
    a = sum(abs(r[f"A_{s}_p1"]["X"][k] - r[f"A_{s}_m1"]["X"][k]) for s in S) / X0
    d = sum(math.sqrt(r[f"B4_{s}_p1"]["X"][k]) + math.sqrt(r[f"B4_{s}_m1"]["X"][k]) for s in S)
    print(f"{k}: T1j at most {100 * a:.0f}%, B4 at most {100 * (1 - max(0, 1 - d / math.sqrt(X0)) ** 2):.0f}% of X")
for i, c in enumerate(("R02", "R03", "R07", "R10", "R11")):
    t = {n: sum(abs(r[f"{n}_{s}_p1"][C][i] - r[f"{n}_{s}_m1"][C][i]) for s in S) for n in ("A", "B4")}
    print(f"{c}: our misfit {r['A_zero'][C][i]:.1f}%, all four at two standard deviations and with the best signs: T1j {t['A']:.1f}, B4 {t['B4']:.1f} points; whole recoil -4/+4%: {r['B4_recoil_m4'][C][i]:.1f}/{r['B4_recoil_p4'][C][i]:.1f}")
print("\nWithout the assumption that a change grows in proportion to z: a parabola per particle through X at -1, 0 and +1, taken at its best z in [-2, 2]; how the particles add up among themselves isn't known")
for k in ("sixteen cells", "E_avail x W", "muon bins"):
    X0, gain, zs = r["A_zero"]["X"][k], 0, []
    for s in S:
        u, d = r[f"A_{s}_p1"]["X"][k], r[f"A_{s}_m1"]["X"][k]
        a, b = (u - d) / 2, (u + d) / 2 - X0
        z = min([-2, 2] + ([-a / 2 / b] if b > 0 and abs(a / 2 / b) < 2 else []), key=lambda z: a * z + b * z * z)
        gain -= a * z + b * z * z
        zs.append(round(z, 1))
    print(f"{k}: about {100 * gain / X0:.0f}% of X, z = {dict(zip(S, zs))}")
