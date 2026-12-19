"""C_e / 8.20%: S1's C_stat (set A) rebuilt with KI-113-fixed replicas, carried to the reported covariance
(ibu-chi, 2026-12-12).

S1 (nd-unfolding/s1_assemble.py:313, :316-321): f = U @ central; C_stat = cov(U @ y_b, ddof 1), b = 1..50.
C_seed: v1's seed products are bitwise equal across seeds (deterministic training; records_r05_sixteen.tex:37), and a
fixed replica depends only on (y, b), so the fixed seed products stay bitwise equal and C_seed stays 0 exactly.
Fixed:  C_e' = C_e + (C_stat' - C_stat).
Reported covariance (fd_data_product_vf.json labels): C_rep = C_e^infl + C_model_abs + C_resp [+ C_PL5D],
C_e^infl = L C_e L^T rescaling C_e's eigenvalue ranks by phi_j. phi is recovered from the product's own C_e and
C_e_infl, checked to reproduce C_e_infl, and held FIXED (the director: phi's magnitude is deferred to v2; tier3: phi
moves toward 1, so holding it is conservative). 8.20% / 7.66% = the median over the 16 cells of sqrt(diag C_rep)/f,
with / without C_PL5D (make_values_fived16.py:220, :821-828).

Controls before any fixed number: C-PIN (stage0 INVENTORY.sha256), C-REPRO-STAT (S1's relative_sigma.stat),
C-REPRO-CE (the product's C_e equals S1's f and its stat block), C-PHI (phi reproduces C_e_infl), C-REPRO-SIGMED
(8.20 and 7.66 from the product's matrices).

usage: item_ce.py <repo> <stage0_dir> <input_npz> <input_sha256> <out_json>
"""
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import rebuild_lib as L  # noqa: E402

repo, s0, inp_path, inp_sha, out = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3], sys.argv[4], sys.argv[5]
sys.path.insert(0, str(repo / "nd-unfolding"))
import s1_assemble  # noqa: E402

MP = "docs/orchestration/state/measurement-paper"
INV = repo / f"{MP}/5d-design-20261023/stage0/INVENTORY.sha256"
S1J = repo / f"{MP}/5d-community-20261024/s1/readout/s1_assembly.json"
DP = repo / f"{MP}/5d-community-20261024/fd/with-vf/data-product/fd_data_product_vf.json"
H2 = repo / "nd-unfolding/pv-ladder/readouts/h2_definition.json"

inv = {}
for line in INV.read_text().splitlines():
    s, p = line.split(None, 1)
    inv[Path(p.strip()).name if "/s2/num/data/" in p or p.endswith("of_inputs_5d.npz") else p] = s
found = {p.name: p for p in s0.rglob("*.npz")}
names = ["data_b-_j-.npz"] + [f"data_b{b}_j{100 + b}.npz" for b in range(1, 51)]
for n in names:
    if n not in found or L.sha256(found[n]) != inv.get(n):
        raise L.Refused(f"C-PIN: {n} missing or not its Stage 0 inventory sha256")
rec = {"controls": {"C-PIN": {"files": len(names)}}}

U = s1_assemble.functional_matrix(s1_assemble.fine_map(H2))
f = U @ s1_assemble.xs(found["data_b-_j-.npz"])
reps = [found[f"data_b{b}_j{100 + b}.npz"] for b in range(1, 51)]
R0 = np.array([U @ s1_assemble.xs(p) for p in reps])
Cs0 = np.cov(R0, rowvar=False, ddof=1)
s1 = json.loads(S1J.read_text())
want = np.asarray(s1["relative_sigma"]["stat"], float)
mine = np.sqrt(np.diag(Cs0)) / f
if not np.allclose(mine, want, rtol=1e-12, atol=0):
    raise L.Refused(f"C-REPRO-STAT: {float(np.max(np.abs(mine / want - 1)))!r} rel")
rec["controls"]["C-REPRO-STAT"] = {"max_rel_diff": float(np.max(np.abs(mine / want - 1)))}

dp = json.loads(DP.read_text())
M = {k: np.asarray(v, float) for k, v in dp["matrices"].items()}
fdp = np.asarray(dp["f"], float)
if not np.allclose(fdp, f, rtol=1e-12, atol=0):
    raise L.Refused("C-REPRO-CE: the data product's f is not S1's")
want_ce = np.asarray(s1["relative_sigma"]["C_e"], float)
if not np.allclose(np.sqrt(np.diag(M["C_e"])) / f, want_ce, rtol=1e-12, atol=0):
    raise L.Refused("C-REPRO-CE: the data product's C_e is not S1's")
rec["controls"]["C-REPRO-CE"] = {"pass": True}

lam, V = np.linalg.eigh(M["C_e"])
order = np.argsort(lam)[::-1]
lam, V = lam[order], V[:, order]
phi = np.diag(V.T @ M["C_e_infl"] @ V) / lam
groups = [range(0, 4), range(4, 8), range(8, 16)]
phi_g = [float(np.mean(phi[list(g)])) for g in groups]
spread = max(float(np.ptp(phi[list(g)])) for g in groups)


def inflate(Ce):
    lam_, V_ = np.linalg.eigh(Ce)
    o = np.argsort(lam_)[::-1]
    lam_, V_ = lam_[o], V_[:, o]
    ph = np.concatenate([[phi_g[i]] * len(g) for i, g in enumerate(groups)])
    return (V_ * (lam_ * ph)) @ V_.T


back = inflate(M["C_e"])
err = float(np.max(np.abs(back - M["C_e_infl"])) / np.max(np.abs(M["C_e_infl"])))
if spread > 1e-6 * max(phi_g) or err > 1e-9:
    raise L.Refused(f"C-PHI: phi not group-constant (spread {spread}) or does not reproduce C_e_infl ({err})")
rec["controls"]["C-PHI"] = {"phi_groups_1-4_5-8_9-16": phi_g, "reproduce_rel_err": err}


def sigmed(C):
    s = np.sort(np.sqrt(np.diag(C)) / f)
    return 100 * (s[7] + s[8]) / 2


rest_with = M["C_total_plus_C_resp_plus_C_PL5D_plus_DeltaC_e"] - M["C_e_infl"]
rest_wo = M["C_total_plus_C_resp_plus_DeltaC_e"] - M["C_e_infl"]
sm0 = {"with": sigmed(M["C_total_plus_C_resp_plus_C_PL5D_plus_DeltaC_e"]),
       "without": sigmed(M["C_total_plus_C_resp_plus_DeltaC_e"])}
if f"{sm0['with']:.2f}" != "8.20" or f"{sm0['without']:.2f}" != "7.66":
    raise L.Refused(f"C-REPRO-SIGMED: {sm0}")
rec["controls"]["C-REPRO-SIGMED"] = sm0

inp = L.Input(inp_path, inp_sha)
R1 = np.array([U @ L.fixed_product(p, inp)[0] for p in reps])
Cs1 = np.cov(R1, rowvar=False, ddof=1)
Ce1 = M["C_e"] + (Cs1 - Cs0)
sm1 = {"with": sigmed(inflate(Ce1) + rest_with), "without": sigmed(inflate(Ce1) + rest_wo)}
ratio = np.sqrt(np.diag(Cs1) / np.diag(Cs0))
rec["readings"] = {
    "cells": s1["cells"],
    "stat_rel_produced": mine.tolist(), "stat_rel_fixed": (np.sqrt(np.diag(Cs1)) / f).tolist(),
    "stat_sigma_ratio": ratio.tolist(),
    "stat_sigma_ratio_summary": {"min": float(ratio.min()), "median": float(np.median(ratio)), "max": float(ratio.max())},
    "C_e_rel_produced": want_ce.tolist(), "C_e_rel_fixed": (np.sqrt(np.diag(Ce1)) / f).tolist(),
    "C_e_sigma_change_pct": (100 * (np.sqrt(np.diag(Ce1) / np.diag(M["C_e"])) - 1)).tolist(),
    "DeltaC_stat_frac": ((Cs1 - Cs0) / np.outer(f, f)).tolist(),
    "sigmed_reported_pct": {"produced": sm0, "fixed_phi_held": sm1},
}
json.dump(rec, open(out, "w"), indent=1)
print(json.dumps({"controls": rec["controls"], "stat_ratio": rec["readings"]["stat_sigma_ratio_summary"],
                  "C_e_change_pct_max": float(np.max(np.abs(rec["readings"]["C_e_sigma_change_pct"]))),
                  "sigmed": rec["readings"]["sigmed_reported_pct"]}, indent=1))
