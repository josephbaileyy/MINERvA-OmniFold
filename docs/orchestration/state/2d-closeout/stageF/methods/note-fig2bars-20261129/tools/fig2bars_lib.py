"""note-fig2bars-20261129: the arithmetic of Fig. 2's covariance bars (Joseph's option (A), 2026-11-29, via the director).

No plotting here; compose_fig2_r4.py draws with these numbers, and test_fig2bars.py tests them.

Our bars: sqrt(diag(J V Jᵀ)), V = V(2D) = cov2d_Q_205.npz's Q (= S5 total + C_PL, the deposit's Q_R; V_prior is not in
it and is not read), on its 205 cells, with J the width-weighted projection on OUR grid (tier1/units/old/er.root's
axes, the grid V is on). Fig. 2's markers are E, the unfolding on the published pT edges (tier1/units/e/er.root):
  - p∥: every bin exact (the p∥ projection is the same functional of the same cells on both grids);
  - pT: a bin whose two edges are the same on both grids is exact; a bin with a moved edge takes V(2D)'s fractional σ
    from the our-edge bin of the same index, applied to E's value.
The published bars: sqrt(diag(J_pub T J_pubᵀ)), T = TotalCovariance of cov_ptpl_minerva_inclusive_6GeV.root on the
published reported mask (StatOnlyCovariance diagonal > 0, as compare_to_models.py), J_pub on the published grid.
"""
import hashlib

import numpy as np

N_PT, N_PZ = 14, 16


def sha256(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def projection(cells, pt_edges, pz_edges, axis):
    """J (n_bins x n_cells): dσ/dpT = Σ d²σ Δp∥ (axis 'pt'), dσ/dp∥ = Σ d²σ ΔpT (axis 'pz'). cells are global ids
    pt·16 + p∥ (C order)."""
    cells = np.asarray(cells)
    if cells.ndim != 1 or len(set(cells.tolist())) != len(cells) or cells.min() < 0 or cells.max() >= N_PT * N_PZ:
        raise ValueError("cells must be distinct global ids in [0, 224)")
    ipt, ipz = cells // N_PZ, cells % N_PZ
    dpt, dpz = np.diff(np.asarray(pt_edges, float)), np.diff(np.asarray(pz_edges, float))
    if len(dpt) != N_PT or len(dpz) != N_PZ or np.any(dpt <= 0) or np.any(dpz <= 0):
        raise ValueError("edges are not the 14 x 16 grid")
    if axis == "pt":
        J = np.zeros((N_PT, len(cells)))
        J[ipt, np.arange(len(cells))] = dpz[ipz]
    elif axis == "pz":
        J = np.zeros((N_PZ, len(cells)))
        J[ipz, np.arange(len(cells))] = dpt[ipt]
    else:
        raise ValueError(f"axis {axis!r}")
    return J


def proj_sigma(J, C):
    """(full σ, diagonal-only σ) of J x for cov(x) = C."""
    full = np.sqrt(np.diag(J @ C @ J.T))
    diag = np.sqrt((J ** 2) @ np.diag(C))
    return full, diag


def moved_bins(ours_edges, e_edges, tol=1e-12):
    """Bins (index) with an edge that differs between the two grids."""
    a, b = np.asarray(ours_edges, float), np.asarray(e_edges, float)
    if a.shape != b.shape:
        raise ValueError("grids have different bin counts")
    d = np.abs(a - b) > tol
    return np.where(d[:-1] | d[1:])[0]


def our_bars(axis, cells, x_ours, V, ours_pt, ours_pz, e_cells, x_e, e_pt, e_pz, exact_tol=1e-9):
    """Our bars for E's projected markers on `axis`. Returns a dict: y_e (E's projection), sigma, rule per bin
    ('exact' / 'moved-edge fractional'), frac (V(2D)'s fractional σ on our grid), full_over_diag."""
    J_o = projection(cells, ours_pt, ours_pz, axis)
    J_e = projection(e_cells, e_pt, e_pz, axis)
    y_o, y_e = J_o @ x_ours, J_e @ x_e
    full, diag = proj_sigma(J_o, V)
    frac = full / y_o
    moved = set(moved_bins(ours_pt, e_pt).tolist()) if axis == "pt" else set()
    if axis == "pz" and moved_bins(ours_pz, e_pz).size:
        raise ValueError("the p∥ edges differ between the grids")
    sigma, rule = np.empty_like(y_e), []
    for k in range(len(y_e)):
        if k in moved:
            sigma[k] = frac[k] * y_e[k]
            rule.append("moved-edge fractional")
        else:
            if abs(y_e[k] / y_o[k] - 1) > exact_tol:
                raise ValueError(f"{axis} bin {k}: unmoved, but E's value differs from ours by {y_e[k] / y_o[k] - 1:.3g}")
            sigma[k] = full[k]
            rule.append("exact")
    return {"y_ours": y_o, "y_e": y_e, "sigma": sigma, "rule": rule, "frac": frac, "full_over_diag": full / diag,
            "moved": sorted(moved)}


def published_bars(axis, data_v, mask, T, pub_pt, pub_pz):
    """The published points' bars: data_v (224, the paper's gid order), mask (224 bool), T (224 x 224)."""
    mask = np.asarray(mask, bool)
    g = np.arange(N_PT * N_PZ)[mask]
    J = projection(g, pub_pt, pub_pz, axis)
    Tm = np.asarray(T, float)[np.ix_(mask, mask)]
    y = J @ np.asarray(data_v, float)[mask]
    full, diag = proj_sigma(J, Tm)
    return {"y": y, "sigma": full, "full_over_diag": full / diag}


def integral_frac(cells, x, C, pt_edges, pz_edges):
    """The width-weighted total's fractional σ (values.tex's \\uqIntegral and \\uqPaperIntegral definition)."""
    cells = np.asarray(cells)
    w = np.diff(np.asarray(pt_edges, float))[cells // N_PZ] * np.diff(np.asarray(pz_edges, float))[cells % N_PZ]
    return float(np.sqrt(w @ C @ w) / (w @ x))


def ratio_half_range(r):
    """compose_fig2_pubratio.py's y-range rule with the points only: the smallest symmetric range about 1, in steps of
    0.05, that holds every point with a 0.02 margin."""
    r = np.asarray(r, float)
    return float(0.05 * np.ceil((max(1 - r.min(), r.max() - 1) + 0.02) / 0.05 - 1e-9))
