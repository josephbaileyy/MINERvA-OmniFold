#!/usr/bin/env python3
"""Ascencio flux: CV integral against ours, and the largest coherent normalization their covariance can hold.

Inputs:
- 3d-unfolding/genie/ascencio_2110.13372_supplemental.txt, Tables I-III. Table I's units are
  nu_mu / m^2 / 1e5 POT / GeV.
- Our flux integral Phi_t from docs/orchestration/state/s5p/gen5d/README-gen5d-fluxfix.md (check 3, "Phi_t =
  6.243343e-4 m^-2/POT = hFluxCV"). It is parsed from that line, not typed here.

MEASURES:
1. Their 0-100 GeV flux integral from Table I, the bound its 2-decimal rounding puts on it, and ours/theirs.
2. f_max = 1 / sqrt(x^T C^-1 x): the largest fully correlated normalization fraction that their published total
   covariance C can contain (C - (f x)(f x)^T stays PSD iff f <= f_max), with its spread under +-1/2-last-digit
   perturbation of Table III (500 seeded draws).

CANNOT AUTHORIZE: a K, a chi2 or a reading. It supplies the cap a rank-1 flux-normalization K needs.

usage: python3 -I asc_flux_k.py <supplemental.txt> <README-gen5d-fluxfix.md>
"""
import hashlib
import re
import sys

import numpy as np

SEED = 1
DRAWS = 500


def sha(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


def half_last_digit(s):
    mant, _, exp = s.lower().partition("e")
    mant = mant.lstrip("+-")
    dec = len(mant.split(".")[1]) if "." in mant else 0
    return 0.5 * 10.0 ** (-dec) * 10.0 ** int(exp or 0)


def main(supp, readme):
    print(f"input {supp} sha256 {sha(supp)}")
    print(f"input {readme} sha256 {sha(readme)}")
    txt = open(supp).read()
    t1 = txt.split("Table II")[0]
    if "Table I" not in t1 or "10^{5} P.O.T." not in t1:
        raise SystemExit("REFUSED: Table I header or its POT unit not found")
    rows = [(float(a), float(b), float(f)) for a, b, f in
            re.findall(r"^\[([\d.]+)\s*-\s*([\d.]+)\)\s+([\d.]+)\s*$", t1, re.M)]
    if not rows or rows[0][0] != 0.0 or rows[-1][1] != 100.0:
        raise SystemExit("REFUSED: Table I does not span 0-100 GeV")
    for (a0, b0, _), (a1, _, _) in zip(rows, rows[1:]):
        if b0 != a1:
            raise SystemExit(f"REFUSED: Table I gap at {b0} / {a1}")
    integral = sum((b - a) * f for a, b, f in rows)
    bound = sum((b - a) * 0.005 for a, b, f in rows)
    phi_asc = integral * 1e-5 * 1e-4  # per 1e5 POT -> per POT; m^-2 -> cm^-2
    lines = [ln for ln in open(readme) if "phi_t identity" in ln]
    if len(lines) != 1:
        raise SystemExit("REFUSED: expected exactly one 'phi_t identity' row in the README")
    m = re.search(r"`Phi_t` = ([\d.]+e-4) m⁻²/POT", lines[0])
    if not m:
        raise SystemExit("REFUSED: Phi_t value not found on the 'phi_t identity' row")
    phi_ours = float(m.group(1)) * 1e-4  # m^-2 -> cm^-2
    print(f"Table I: {len(rows)} bins, 0-100 GeV; integral {integral:.4f} (table units x GeV); "
          f"worst-case rounding bound +-{bound:.3f} ({bound / integral:.2%})")
    print(f"Phi_Asc = {phi_asc:.5e} /cm^2/POT; Phi_ours = {phi_ours:.5e} /cm^2/POT; "
          f"ours/theirs = {phi_ours / phi_asc:.5f}")
    t2 = txt.split("Table II")[1].split("Table III")[0]
    xs = np.array([float(v) for v in re.findall(r"cross section:\s*([\d.eE+-]+)", t2)])
    tok = [ln.split() for ln in txt.split("Table III")[1].splitlines()
           if re.match(r"^\s*[\d-]", ln) and len(ln.split()) == xs.size]
    if xs.size != 44 or len(tok) != 44:
        raise SystemExit("REFUSED: expected 44 cells and a 44x44 table")
    C = np.array([[float(v) for v in r] for r in tok])
    H = np.array([[half_last_digit(v) for v in r] for r in tok])
    fmax = 1.0 / np.sqrt(xs @ np.linalg.solve(C, xs))
    print(f"f_max (largest coherent normalization C_Asc can contain) = {fmax:.5f}")
    for f in (0.040, fmax, 0.047):
        w = np.linalg.eigvalsh(C - np.outer(f * xs, f * xs))
        print(f"  f = {f:.5f}: min eig(C_Asc - (f x)(f x)^T) = {w[0]:.3e} ({'PSD' if w[0] >= 0 else 'NOT PSD'})")
    rng = np.random.default_rng(SEED)
    fs = []
    for _ in range(DRAWS):
        D = np.triu(rng.uniform(-1.0, 1.0, C.shape) * H)
        D = D + np.triu(D, 1).T
        fs.append(1.0 / np.sqrt(xs @ np.linalg.solve(C + D, xs)))
    fs = np.asarray(fs)
    print(f"f_max under rounding ({DRAWS} draws, seed {SEED}): p2.5 {np.percentile(fs, 2.5):.5f} "
          f"p50 {np.median(fs):.5f} p97.5 {np.percentile(fs, 97.5):.5f}")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit("usage: asc_flux_k.py <supplemental.txt> <README-gen5d-fluxfix.md>")
    main(sys.argv[1], sys.argv[2])
