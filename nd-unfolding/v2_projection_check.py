#!/usr/bin/env python3
"""V2-PROJ, an independent check of the arithmetic: 2D, 3D, 4D and (E_avail, W) views of the version-2 five-observable result.

Written against the bound projection declaration, revision 2 (DECLARATION, DECLARATION_SHA256 below). This is a library: it opens
no data file and has no command line, so it makes no projected number by itself. The projection program is ens-build's
v2_projection.py. This file was written from the declaration without reading that one, and the two are compared on the
same made-up inputs. No version-2 file goes into either before the director's line "V2-PROJ FIRST NUMBER GO".

Every vector here holds bin INTEGRALS in cm^2/nucleon. The existing builders' formulas are repeated for any number of
bins, and the tests compare them with those builders: build_cmodel5d (C_model), build_cresp (C_resp), fd_ct_periods
(C_PL,5D). The other S1 blocks come from the version-2 assembler (v2_s1_assemble.py), run on ``union_map``'s binnings.

MEASURES: arithmetic. CANNOT AUTHORIZE: a projected value, a covariance, a claim or note text.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

_ND = Path(__file__).resolve().parent
for _p in (_ND, _ND / "ensemble"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))
import ensemble_common as common  # noqa: E402
import s5e_trace  # noqa: E402
import s5p_stage1_inspect as s1  # noqa: E402

DECLARATION = "docs/orchestration/state/v2-20261130/v2-projection-20261222/DECLARATION.md"
DECLARATION_SHA256 = "b73eef13fe91a705cc7223468fce8b555b72e6390974afe913ab1738634d89ae"
FINE = [np.asarray(s1.FINE[a], float) for a in s1.AXES]
UNION = common.union_edges(FINE)
SHAPE = tuple(e.size - 1 for e in UNION)
N_UNION = int(np.prod(SHAPE))
VOLUME = common.volume(UNION).ravel()
PARENT_PT = common.union_to_fine_pt(UNION, FINE)
PUB_PT = np.array([0, 0.075, 0.15, 0.25, 0.325, 0.4, 0.475, 0.55, 0.7, 0.85, 1, 1.25, 1.5, 2.5, 4.5])   # MINERvA's edges
PUB_PZ = FINE[1]
MUON = (PUB_PT.size - 1, PUB_PZ.size - 1)
N_REPORTED = 205
MASKED = ("M205", "P-pT", "P-ppar", "TOT")                          # sums over the reported muon bins; f_B is per event
HADRONIC = {"P-Eav": (2,), "P-q3": (3,), "P-W": (4,), "J-Eav-q3": (2, 3), "J-Eav-W": (2, 4)}      # the whole muon range
LR_Q3, LR_EAV, LR_PZ = ((0.4, 0.6), (0.6, 1.2)), (0.0, 0.4), 20.0
BINNINGS = (*MASKED, *HADRONIC, "LR")
PERIODS = ("PA", "PB", "PC")
VERTICES = ("genie_mec", "nuwro", "gibuu")
SPECIES = ("proton", "meson", "em", "other")
SEED, DRAWS = 20261222, 1000
EIG_RATIO, STABLE = 1e-10, 0.10
AGREE = {"integral": 0.005, "bins_over_1_sigma": 10, "bins_over_2_sigma": 0}


class Stop(Exception):
    """A declared STOP: nothing after it is computed."""


def need(ok, why: str) -> None:
    if not ok:
        raise Stop(why)


# ------------------------------------------------------------------------------------------------------- the binnings

def check_mask(reported) -> np.ndarray:
    m = np.asarray(reported)
    need(m.dtype == bool and m.shape == MUON and int(m.sum()) == N_REPORTED, f"the reported mask is not {N_REPORTED} of {MUON}")
    return m


def _muon_map(name: str, reported) -> np.ndarray:
    """The 14 x 16 published muon bins -> the output bins of a masked binning (-1 where MINERvA reports nothing)."""
    m = check_mask(reported)
    ip, iz = np.indices(MUON)
    out = {"M205": np.cumsum(m).reshape(MUON) - 1, "P-pT": ip, "P-ppar": iz, "TOT": np.zeros(MUON, int)}[name]
    return np.where(m, out, -1)


def union_map(name: str, reported) -> np.ndarray:
    """Each union cell's output bin, C order, -1 for none."""
    idx = np.unravel_index(np.arange(N_UNION), SHAPE)
    if name in MASKED:
        pub = np.searchsorted(PUB_PT, UNION[0][:-1], side="right") - 1
        return _muon_map(name, reported)[pub[idx[0]], idx[1]]
    if name in HADRONIC:
        axes = HADRONIC[name]
        return np.ravel_multi_index([idx[a] for a in axes], [SHAPE[a] for a in axes])
    need(name == "LR", f"{name} is not a declared binning")
    lo, hi = [e[:-1][i] for e, i in zip(UNION, idx)], [e[1:][i] for e, i in zip(UNION, idx)]
    out = np.full(N_UNION, -1)
    for k, (a, b) in enumerate(LR_Q3):
        out[(lo[3] >= a) & (hi[3] <= b) & (lo[2] >= LR_EAV[0]) & (hi[2] <= LR_EAV[1]) & (hi[1] <= LR_PZ)] = k
    return out


def total(cell_map, content) -> np.ndarray:
    """Sum of ``content`` (one value per union cell) over each output bin."""
    m, c = np.asarray(cell_map), np.asarray(content, float).ravel()
    need(m.shape == c.shape == (N_UNION,), "not one value per union cell")
    return np.bincount(m[m >= 0], weights=c[m >= 0], minlength=int(m.max()) + 1)


def project(cell_map, union_xsec) -> np.ndarray:
    """g_B: the bin integrals of a union histogram."""
    return total(cell_map, np.asarray(union_xsec, float).ravel() * VOLUME)


def empty_bins(name: str, reported, coords, w_prior) -> np.ndarray:
    """True where no event of the kinematics table falls in the bin. Events with no defined q3 or W count in MASKED only."""
    c = np.asarray(coords)
    need(c.ndim == 2 and c.shape[1] == 5 and len(w_prior) == len(c), "the table is not five coordinates and a weight per event")
    b = event_bins(name, reported, c[:, 0], c[:, 1]) if name in MASKED else _looked_up(union_map(name, reported), c)
    n = int(union_map(name, reported).max()) + 1
    return np.bincount(b[b >= 0], minlength=n) == 0


def _looked_up(cell_map, coords) -> np.ndarray:
    u = s5e_trace.flat_index(np.asarray(coords), UNION)
    return np.where(u >= 0, cell_map[u], -1)


# --------------------------------------------------------------------------------------------------- the central values

def event_bins(name: str, reported, pt, pz) -> np.ndarray:
    """Each event's bin of a MASKED binning, from its true muon alone (last edge inclusive, as everywhere here)."""
    i = s5e_trace.flat_index(np.column_stack([pt, pz]).astype(float), [PUB_PT, PUB_PZ])
    return np.where(i >= 0, _muon_map(name, reported).ravel()[i], -1)


def event_factor(pt, phi_cv, n_nucleons: float, data_pot: float, completeness=1.0) -> np.ndarray:
    """1e4 / (flux of the event's parent FINE pT bin x nucleons x exposure x completeness); 0 outside the pT range.
    Version 2 has completeness 1. The version-1 replay gives one value per event: its fine cell's."""
    c = np.asarray(completeness, float)
    need(np.all(c > 0), "a completeness is not positive")
    phi = np.asarray(phi_cv, float)
    need(phi.shape == (FINE[0].size - 1,) and np.all(phi > 0), "phi_cv is not one positive flux per fine pT bin")
    i = s5e_trace.flat_index(np.asarray(pt, float)[:, None], [FINE[0]])
    return np.where(i >= 0, 1e4 / (phi[i] * n_nucleons * data_pot * c), 0.0)


def f_events(name: str, reported, pt, pz, w, factor, keep=None) -> np.ndarray:
    """f_B of a MASKED binning, in float64. ``keep`` limits the sum to some events (controls 3 and 6)."""
    need(name in MASKED, f"{name} has no per-event central value")
    b = event_bins(name, reported, pt, pz)
    ok = b >= 0 if keep is None else (b >= 0) & np.asarray(keep, bool)
    c = np.asarray(w, np.float64) * np.asarray(factor, np.float64)
    return np.bincount(b[ok], weights=c[ok], minlength=int(_muon_map(name, reported).max()) + 1)


def has_hadronic(coords) -> np.ndarray:
    """Events with a union cell: the ones in g_B."""
    return s5e_trace.flat_index(np.asarray(coords), UNION) >= 0


# ---------------------------------------------------------------------------------------- the blocks the assembler lacks

def model_reference(fine_tune, fine_central, union_tune, union_central) -> float:
    """CMODEL5D-139-1222 on the fine grid: Tune v1's unfold must equal the central bit for bit there. Returns, for information
    only (CMODEL-REF-1222), the largest |a - b| / max(|a|, |b|) between their two union histograms."""
    a, b = np.asarray(fine_tune), np.asarray(fine_central)
    need(a.dtype == b.dtype == np.float64 and a.size == b.size == int(np.prod([e.size - 1 for e in FINE])), "not two float64 fine-grid unfolds")
    need(a.tobytes() == b.tobytes(), "Tune v1's fine-grid unfold is not the central bit for bit")
    u, v = (np.asarray(x, float).ravel() for x in (union_tune, union_central))
    need(u.size == v.size == N_UNION and np.isfinite(u).all() and np.isfinite(v).all(), "not two finite union histograms")
    top = np.maximum(np.abs(u), np.abs(v))
    return float(np.max(np.abs(u - v)[top > 0] / top[top > 0], initial=0.0))


def c_model(central, varied: dict) -> tuple[np.ndarray, np.ndarray]:
    """(fractional, absolute) C_model = sum_k s_k s_k^T, s_k = x_k / x_0 - 1, over the three model unfolds. x_0 is the vector of
    Tune v1's own unfold (CMODEL-REF-1222); ``central``, the central member's vector, only scales the absolute form."""
    g = np.asarray(central, float)
    need(set(varied) == {"tune_v1", *VERTICES}, f"C_model needs tune_v1 and {VERTICES}, not {sorted(varied)}")
    x0 = np.asarray(varied["tune_v1"], float)
    need(x0.shape == g.shape and np.all(x0 > 0) and np.all(g > 0), "C_model: a bin of Tune v1 or of the central is not positive")
    S = np.array([np.asarray(varied[v], float) / x0 - 1.0 for v in VERTICES])
    C = S.T @ S
    C = (C + C.T) / 2
    return C, C * np.outer(g, g)


def c_resp(ends: dict) -> np.ndarray:
    """Sum over the four species of d d^T, d = (x(+1) - x(-1)) / 2. ``ends`` maps a species to its (minus, plus) vectors."""
    need(set(ends) == set(SPECIES), f"C_resp needs {SPECIES}, not {sorted(ends)}")
    d = [(np.asarray(ends[s][1], float) - np.asarray(ends[s][0], float)) / 2 for s in SPECIES]
    return sum(np.outer(v, v) for v in d)


def c_periods(X: dict, T: dict, e: dict, f) -> np.ndarray:
    """C_PL,5D on this binning, absolute: r_X = X_X / T_X, g_X = r_X / sum(e r) - 1, k sum_X e_X g_X g_X^T times f f^T,
    with k = V2 / (1 - V2) and V2 = sum e_X^2."""
    need(set(X) == set(T) == set(e) == set(PERIODS), "C_PL,5D needs PA, PB and PC")
    share = np.array([e[p] for p in PERIODS], float)
    need(np.all(share > 0) and abs(share.sum() - 1) <= 1e-12, "the exposure shares are not positive with sum 1")
    x, t = (np.array([d[p] for p in PERIODS], float) for d in (X, T))
    need(np.all(t > 0), "a period's truth is zero in a filled bin")
    r = x / t
    mean = share @ r
    need(np.all(mean > 0), "the periods' mean ratio is not positive")
    g = r / mean - 1.0
    V2 = float(share @ share)
    f = np.asarray(f, float)
    return V2 / (1 - V2) * (g.T * share) @ g * np.outer(f, f)


def spread_matrix(cell_map, map16, union_xsec) -> np.ndarray:
    """W_{b,R} = g(b and R) / g(R). An unreported box (map16 = -1) has no column."""
    g = np.asarray(union_xsec, float).ravel() * VOLUME
    m, r = np.asarray(cell_map), np.asarray(map16)
    need(m.shape == r.shape == (N_UNION,), "a map does not cover the union grid")
    n, k = int(m.max()) + 1, int(r.max()) + 1
    ok = (m >= 0) & (r >= 0)
    gR = np.bincount(r[r >= 0], weights=g[r >= 0], minlength=k)
    need(np.all(gR > 0), "a reporting cell is empty")
    return np.bincount(m[ok] * k + r[ok], weights=g[ok], minlength=n * k).reshape(n, k) / gR


def inflation(W, delta16) -> np.ndarray:
    return W @ np.asarray(delta16, float) @ W.T


def ratio(f, g) -> np.ndarray:
    """f_B / g_B; the caller leaves out bins with g_B = 0 first."""
    f, g = np.asarray(f, float), np.asarray(g, float)
    need(np.all(g > 0), "a bin with g_B = 0 was not left out")
    return f / g


def rescale(V, r) -> np.ndarray:
    """The same fractional covariance around f_B as around g_B: r = f_B / g_B on both sides."""
    return np.asarray(V, float) * np.outer(r, r)


# ------------------------------------------------------------------------------------------------------- the controls

def control3(f_without_added, g) -> float:
    """Two routes: the worst relative difference over the bins that hold more than 1e-5 of the total."""
    f, g = np.asarray(f_without_added, float), np.asarray(g, float)
    big = g > 1e-5 * g.sum()
    worst = float(np.max(np.abs(f[big] / g[big] - 1)))
    need(worst <= 1e-3, f"control 3: the two routes differ by {worst:.3e}")
    return worst


def control5(union_xsec, reported) -> dict:
    """Consistency of the g_B totals, and the content of the muon bins MINERvA does not report."""
    g = {n: project(union_map(n, reported), union_xsec) for n in (*MASKED, *HADRONIC)}
    whole = float((np.asarray(union_xsec, float).ravel() * VOLUME).sum())
    need(whole > 0, "control 5: the histogram is empty")
    tot, m = g["TOT"][0], check_mask(reported)
    grid = np.zeros(MUON)
    grid[m] = g["M205"]
    def rel(a, b):
        a, b = np.atleast_1d(a), np.atleast_1d(b)
        return float(np.max(np.abs(a - b) / np.where(b > 0, b, whole)))
    out = {"pT": rel(grid.sum(1), g["P-pT"]), "ppar": rel(grid.sum(0), g["P-ppar"]), "TOT": rel(grid.sum(), tot),
           "unreported": 1 - tot / whole, **{n: rel(g[n].sum(), tot) for n in HADRONIC}}
    for k, v in out.items():
        need(abs(v) <= (1e-12 if k in ("pT", "ppar", "TOT") else 1e-9), f"control 5: {k} {v:.3e}")
    return out


def control7(M, name: str) -> float:
    """Symmetric, finite, and no eigenvalue below -1e-12 of the largest. Returns smallest / largest."""
    M = np.asarray(M, float)
    need(M.ndim == 2 and M.shape[0] == M.shape[1] and np.all(np.isfinite(M)), f"{name} is not a finite square matrix")
    need(np.abs(M - M.T).max() <= 1e-12 * np.abs(M).max(), f"{name} is not symmetric")
    lam = np.linalg.eigvalsh((M + M.T) / 2)
    need(lam[-1] > 0 and lam[0] >= -1e-12 * lam[-1], f"{name} has eigenvalue {lam[0]:.3e} against {lam[-1]:.3e}")
    return float(lam[0] / lam[-1])


# ------------------------------------------------------------------------------------------------------ the statistics

def shape_jacobian(f, drop: int) -> np.ndarray:
    """d(f / sum f) / df without the row of the dropped bin."""
    f = np.asarray(f, float)
    s = f.sum()
    return np.delete((np.eye(f.size) - np.outer(f / s, np.ones(f.size))) / s, drop, axis=0)


def shape_difference(f, ref, drop: int) -> np.ndarray:
    f, ref = np.asarray(f, float), np.asarray(ref, float)
    return np.delete(f / f.sum() - ref / ref.sum(), drop)


def chi2(d, V) -> float:
    return float(d @ np.linalg.solve(V, d))


def eig_ratio(V) -> float:
    """Smallest over largest eigenvalue in correlation form."""
    s = np.sqrt(np.diag(V))
    lam = np.linalg.eigvalsh(V / np.outer(s, s))
    return float(lam[0] / lam[-1])


def rho(d, fixed, stat, n: int, draws: int = DRAWS, seed: int = SEED) -> float:
    """Mean chi2 when ``stat`` is re-estimated from n Gaussian rows (standard normals times its transposed lower Cholesky
    factor) and ``fixed`` is held, over chi2 with the assembled matrix. A new generator is started from ``seed`` at every call."""
    rng = np.random.default_rng(seed)
    root = np.linalg.cholesky(stat)
    got = [chi2(d, fixed + np.cov(rng.standard_normal((n, d.size)) @ root.T, rowvar=False, ddof=1)) for _ in range(draws)]
    return float(np.mean(got)) / chi2(d, fixed + stat)


def primary_chi2(f, ref, V_ref) -> dict:
    """Shape-only chi2 in MINERvA's covariance, without the bin of the largest f_B."""
    k = int(np.argmax(f))
    J = shape_jacobian(ref, k)
    V = J @ np.asarray(V_ref, float) @ J.T
    return {"dropped_bin": k, "ndf": len(f) - 1, "chi2": chi2(shape_difference(f, ref, k), V), "eigenvalue_ratio": eig_ratio(V)}


def secondary_chi2(f, ref, fixed, X_stat, draws: int = DRAWS, seed: int = SEED) -> dict:
    """The same in our covariance. ``fixed`` is every block but the statistical one; ``X_stat`` holds the replicas in order
    b = 1..N, already rescaled as V_B is. A chi2 is given only if both declared tests hold."""
    X = np.asarray(X_stat, float)
    N, k = X.shape[0], int(np.argmax(f))
    need(N % 2 == 0, "the replicas do not split into two halves")
    J = shape_jacobian(f, k)
    d, F = shape_difference(f, ref, k), J @ np.asarray(fixed, float) @ J.T
    Y = X @ J.T
    cov = lambda y: np.cov(y, rowvar=False, ddof=1)  # noqa: E731
    out = {"dropped_bin": k, "ndf": len(f) - 1, "eigenvalue_ratio": eig_ratio(F + cov(Y))}
    if out["eigenvalue_ratio"] < EIG_RATIO:
        return {**out, "verdict": "not evaluated: the matrix is too nearly singular"}
    S = cov(Y)
    plain = chi2(d, F + S)
    cal = plain / rho(d, F, S, N, draws, seed)
    r = rho(d, F, S, N // 2, draws, seed)
    halves = [chi2(d, F + cov(y)) / r for y in (Y[:N // 2], Y[N // 2:])]
    out["half_changes"] = [h / cal - 1 for h in halves]
    if max(map(abs, out["half_changes"])) > STABLE:
        return {**out, "verdict": "not evaluated: the matrix is too nearly singular"}
    return {**out, "verdict": "evaluated", "chi2_plain": plain, "chi2_calibrated": cal}


def distance(f, ref, V_ref) -> float:
    """d^T C^-1 d / bins in MINERvA's full covariance. A description only."""
    d = np.asarray(f, float) - np.asarray(ref, float)
    return chi2(d, np.asarray(V_ref, float)) / d.size


def closer_than_prior(f, ref, prior) -> int:
    """The number of bins in which f_B is closer to MINERvA than to the prior."""
    f = np.asarray(f, float)
    return int((np.abs(f - np.asarray(ref, float)) < np.abs(f - np.asarray(prior, float))).sum())


def low_eavail_share(f, V) -> tuple[float, float]:
    """The share of P-Eav below 0.8 GeV (its first four bins) and its uncertainty, through the ratio with the full V."""
    f = np.asarray(f, float)
    need(f.shape == (7,) and FINE[2][4] == 0.8, "not the seven E_avail bins")
    low, s = (np.arange(7) < 4).astype(float), f.sum()
    share = float(low @ f / s)
    J = (low - share) / s
    return share, float(np.sqrt(J @ np.asarray(V, float) @ J))


def agreement(f, other, V) -> dict:
    """Section 6: the projection against the separate 2D result, in units of the projection's total uncertainty."""
    f, other, s = np.asarray(f, float), np.asarray(other, float), np.sqrt(np.diag(V))
    d = np.abs(f - other)
    got = {"integral": float(f.sum() / other.sum() - 1), "bins_over_1_sigma": int((d > s).sum()),
           "bins_over_2_sigma": int((d > 2 * s).sum())}
    return {**got, "limits": AGREE, "agree": all(abs(got[k]) <= v for k, v in AGREE.items())}
