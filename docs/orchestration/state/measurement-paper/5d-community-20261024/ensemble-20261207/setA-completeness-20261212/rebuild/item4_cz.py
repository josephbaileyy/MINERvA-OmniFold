"""Item (4), the release's (E_avail, W) covariance: C_Z's stat block rebuilt with KI-113-fixed replicas
(ibu-chi, 2026-12-12).

C_stat = uq_cov_stat_5d.root:hCov_stat5d_reported (6580016f), written by combine_cov_nd.py (run_budget_5d.sh:15-16):
the mean-centred covariance, divisor N-1, of the 100 bootstrap_nd.py replicas boot_nd_5d/res_boot_{1..100}.npz over the
cells with CV > 0. Each replica: w_truth x Poisson(1) from default_rng(seed + 10,000,000) (bootstrap_nd.py:46-52;
--fixed-data-seed did not exist when they were made, per the director); comp = ofin(resampled)/denom_nd with denom_nd
fixed (:58-59); xs = unf/comp. Fix: y * c_b/c per fine cell (rebuild_lib), b = the replica's own `seed` key.

A Poisson(1) resample only removes MC events, so a replica is nonzero only where the CV is: the trace over all cells is
the trace over CV > 0, and no CV file is needed. C_Z = D(sum V)D + sum R + sum A + C_stat + C_ML (z_assembly.py:4): C_stat
enters additively, so the release's V_EW = M C_Z M^T moves by exactly M dC_stat M^T, computed here as the change in the
covariance of the projected replicas M x_b.

Controls before any fixed number:
  C-PIN    res_boot_1.npz's sha256 starts 5e1c42d2 (cov2d's hash, 2026-11-30); every replica's sha256 is recorded;
           the input is of_inputs_5d.npz with the given sha256 (07fccc1a, the director);
  C-REPRO  sqrt-trace of the UNFIXED replicas' covariance prints 1.8063e-39 (REVIEW.md:159; the release record);
  C-GRID   the input's edges are project_cov_nd.AXIS_EDGES in (pt, pz, eavail, q3, W) order;
  C-UNITS  M times the replica mean is within 10% of the release's cv_marginal in every one of its 42 cells (a units
           and ordering check, not a precision one).
If any replica is missing the driver refuses: the director's rule is that (4) then stays a proxy for the missing share.

usage: item4_cz.py <repo> <boot_dir> <input_npz> <input_sha256> <out_json>
"""
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import rebuild_lib as L  # noqa: E402

repo, bdir, inp_path, inp_sha, out = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3], sys.argv[4], sys.argv[5]
sys.path.insert(0, str(repo / "nd-unfolding"))
import project_cov_nd as P  # noqa: E402

REL = repo / "docs/analysis-note/release-package-20260922/covariance_eavailW.npz"
AXES = ("pt", "pz", "eavail", "q3", "W")

found = L.index_unique(bdir, "res_boot_*.npz")   # a duplicate basename is refused
want = [f"res_boot_{k}.npz" for k in range(1, 101)]
missing = [n for n in want if n not in found]
if missing:
    raise L.Refused(f"C-PIN: {len(missing)} replicas missing ({missing[:5]}...): (4) stays a proxy for their share")
shas = {n: L.sha256(found[n]) for n in want}
if not shas["res_boot_1.npz"].startswith("5e1c42d2"):
    raise L.Refused(f"C-PIN: res_boot_1.npz sha256 {shas['res_boot_1.npz']} does not start 5e1c42d2")

inp = L.Input(inp_path, inp_sha)
for a, e in zip(AXES, inp.edges):
    if not np.array_equal(np.asarray(e, float), P.AXIS_EDGES[a]):
        raise L.Refused(f"C-GRID: input axis {a} edges differ from AXIS_EDGES")

X0, X1, seeds, info = [], [], [], []
for n in want:
    with np.load(found[n], allow_pickle=True) as z:
        y = np.asarray(z["xsec_flat"], float)
        b = int(z["seed"])
    if y.size != inp.ncell:
        raise L.Refused(f"{n}: {y.size} cells, not {inp.ncell}")
    r = inp.ratio(b)
    zero_cb = inp.valid & (r == 0)
    if np.any(y[zero_cb] != 0):
        raise L.Refused(f"{n}: cells with c_b = 0 hold a nonzero product")
    X0.append(y)
    X1.append(y * r)
    seeds.append(b)
    info.append({"seed": b, "cells_cb_zero": int(zero_cb.sum())})
if sorted(seeds) != list(range(1, 101)):
    raise L.Refused(f"seed keys are not 1..100: {sorted(seeds)[:5]}...{sorted(seeds)[-5:]}")
X0, X1 = np.array(X0), np.array(X1)


def var_trace(X):
    Z = X - X.mean(0)
    return float((Z * Z).sum() / (X.shape[0] - 1))


st0, st1 = np.sqrt(var_trace(X0)), np.sqrt(var_trace(X1))
if f"{st0:.4e}" != "1.8063e-39":
    raise L.Refused(f"C-REPRO: unfixed sqrt-trace {st0:.6e}, not 1.8063e-39")
rec = {"controls": {"C-PIN": {"replicas": 100, "res_boot_1": shas["res_boot_1.npz"]},
                    "C-REPRO": {"sqrt_trace_unfixed": st0}, "C-GRID": "pass"}, "replica_sha256": shas}

rel = np.load(REL, allow_pickle=False)
V = np.asarray(rel["C_eavailW"], float)
row_index = np.asarray(rel["row_index"], np.int64)
dst_shape = (len(P.AXIS_EDGES["eavail"]) - 1, len(P.AXIS_EDGES["W"]) - 1)
dst_index_of = -np.ones(int(np.prod(dst_shape)), np.int64)
dst_index_of[row_index] = np.arange(row_index.size)
M, dropped = P.build_projection(list(AXES), ["eavail", "W"], np.arange(inp.ncell), inp.shape, dst_shape, dst_index_of)
if dropped:
    raise L.Refused(f"C-GRID: projection dropped {dropped} source cells")
cvm = np.asarray(rel["cv_marginal"], float)
mm = M @ X0.mean(0)
dev = np.abs(mm / cvm - 1)
if not np.all(dev < 0.10):
    raise L.Refused(f"C-UNITS: projected replica mean vs cv_marginal off by up to {float(dev.max()):.3g}")
rec["controls"]["C-UNITS"] = {"max_rel_dev_of_replica_mean": float(dev.max())}

P0, P1 = X0 @ M.T, X1 @ M.T
S0, S1 = np.cov(P0, rowvar=False, ddof=1), np.cov(P1, rowvar=False, ddof=1)
dV = S1 - S0
sig = np.sqrt(np.diag(V))
sig_fixed = np.sqrt(np.diag(V + dV))
chg = 100 * (sig_fixed / sig - 1)
rec["readings"] = {
    "sqrt_trace_C_stat": {"produced": st0, "fixed": st1, "ratio": st1 / st0},
    "eavailW_rows_dense_index": row_index.tolist(),
    "sigma_EW_released": sig.tolist(),
    "sigma_stat_EW_produced": np.sqrt(np.diag(S0)).tolist(), "sigma_stat_EW_fixed": np.sqrt(np.diag(S1)).tolist(),
    "stat_share_of_variance_produced": (np.diag(S0) / np.diag(V)).tolist(),
    "sigma_EW_fixed": sig_fixed.tolist(),
    "sigma_EW_change_pct": chg.tolist(),
    "sigma_EW_change_pct_summary": {"min": float(chg.min()), "median": float(np.median(chg)), "max": float(chg.max()),
                                    "argmax_abs_row": int(np.argmax(np.abs(chg)))},
    "fixed_V_EW_min_eigenvalue_over_max": float(np.linalg.eigvalsh(V + dV)[0] / np.linalg.eigvalsh(V + dV)[-1]),
    "per_replica": info,
}
json.dump(rec, open(out, "w"), indent=1)
print(json.dumps({"controls": rec["controls"]["C-REPRO"], "units": rec["controls"]["C-UNITS"],
                  "sqrt_trace": rec["readings"]["sqrt_trace_C_stat"],
                  "sigma_EW_change_pct": rec["readings"]["sigma_EW_change_pct_summary"]}, indent=1))
