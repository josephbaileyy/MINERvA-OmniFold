"""Stage (a) candidate table: the integrated ME FHC flux (0-100 GeV) under each choice.

usage: candidates.py <decoded-dir> <fluxcheck.json> <valencia.csv> <combined-weights.txt>

<decoded-dir> holds dump.C text dumps of the phase-2 files (shas in
connects/phase2-*/ and README). The combined weights are main's committed copy
(fetch-b5d, sha256 e38ad7d2...). Every row is data-POT-weighted over the 12 ME FHC
playlists through MAT's three flux groups, as combine_flux_MEFHC.py does.
Row A is the positive control and must equal stageA/REPORT.md:158.
"""

import csv
import json
import sys

import compute as C

X, FLUXCHECK, VALENCIA, WEIGHTS = sys.argv[1:5]
REF7, OURS = 6.32e-8, 6.2433433768512e-8

fc = json.load(open(FLUXCHECK))
pot = {p: fc[p]["data_POTUsed"] for p in C.GROUP}
w = C.read_weights(WEIGHTS)
nu = {g: C.read_dump(f"{X}/flux-gen2thin-pdg14-minervame{g}_rearrangedUniverses.txt") for g in ("1D", "1M", "1N")}
nb = {g: C.read_dump(f"{X}/flux-gen2thin-pdg-14-minervame{g}_rearrangedUniverses.txt") for g in ("1D", "1M", "1N")}


def comb(per):
    return sum(per[C.GROUP[p]] * pot[p] for p in C.GROUP) / sum(pot.values()) * 1e-4  # m^-2 -> cm^-2


def integ(d, wt, n, emax=100.0, mode="cv"):
    e, cv, b = d
    if wt is None:
        y = cv if mode == "cv" else b["Flux"][:n].mean(0)
    else:
        cvc, wm = C.constrained_cv(cv, b["Flux"], wt, n)
        y = cvc if mode == "cv" else wm
    return C.integral(e, y, emax, True)  # contents are per-GeV densities (control A)


rows = [
    ("A", "combined FHC+RHC+IMD constraint, 1000 universes (MAT; CONTROL)", comb({g: integ(nu[g], w, 1000) for g in nu})),
    ("B", "combined constraint applied over the first 100 universes only", comb({g: integ(nu[g], w, 100) for g in nu})),
    ("C", "no constraint (raw CV)", comb({g: integ(nu[g], None, 1000) for g in nu})),
    ("D", "no constraint, unweighted universe mean (1000)", comb({g: integ(nu[g], None, 1000, mode="mean") for g in nu})),
    ("E", "combined-constraint weighted universe mean, not CV-corrected", comb({g: integ(nu[g], w, 1000, mode="mean") for g in nu})),
    ("F", "A plus wrong-sign anti-nu-mu (pdg -14, same treatment)", comb({g: integ(nu[g], w, 1000) + integ(nb[g], w, 1000) for g in nu})),
    ("G", "A integrated to 120 GeV (the files end at 100 GeV)", comb({g: integ(nu[g], w, 1000, emax=120) for g in nu})),
]
r = list(csv.DictReader(open(VALENCIA)))
val = sum(float(x["Flux(neutrinos/m^2/POT/GeV)"]) * (float(x["BinHigh(GeV)"]) - float(x["BinLow(GeV)"])) for x in r) * 1e-4
rows.append(("V", "Valencia 2019 published FHC-only nu-e constrained flux, 0-100 GeV", val))

out = {"ref7": REF7, "ours": OURS,
       "control_rel_diff": float(rows[0][2] / OURS - 1),
       "ref7_rounding_interval": [6.315e-8, 6.325e-8],
       "rows": [{"id": i, "candidate": n, "phi_cm2_per_pot": float(v),
                 "vs_ours_pct": float(100 * (v / OURS - 1)), "vs_ref7_pct": float(100 * (v / REF7 - 1)),
                 "within_ref7_rounding": bool(6.315e-8 <= v < 6.325e-8)} for i, n, v in rows]}
json.dump(out, sys.stdout, indent=1)
print()
