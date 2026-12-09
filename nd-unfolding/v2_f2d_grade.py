#!/usr/bin/env python3
"""V2-F2D grading core: binning maps, the declared statistics and the controls (DECLARATION.md rev 16, sections 2, 4
and 6).

The declaration is docs/orchestration/state/measurement-paper/5d-community-20261024/v2-fine2d-closure-20261207/.
This module holds pure functions, except that read_accepted_attempt and member_attempts read a staged attempt
directory: the 17 binnings' maps on the fine and union grids, per-cell and joint
closure, the fixed-C_T coverage reference and the estimation-noise diagnostic, per-cell and joint coverage, the family
list, the verdict rule, and the controls of section 6 as checks on what they are given. The support step is
v2_f2d_support.py; the run driver comes in a later commit.

MEASURES: arithmetic on arrays it is given. CANNOT AUTHORIZE: a run, a verdict on real files before the declaration
is bound, or any wording.
"""
from __future__ import annotations

import hashlib
import json
import math
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from scipy import stats

import fd_1b_null as fn
import s5p_stage1_inspect as s1

AXES = s1.AXES
FINE = s1.FINE
OUR_PT = list(FINE["pt"])
PUB_PT = [0.0, 0.075, 0.15, 0.25, 0.325, 0.4, 0.475, 0.55, 0.7, 0.85, 1.0, 1.25, 1.5, 2.5, 4.5]
UNION_PT = sorted(set(OUR_PT) | set(PUB_PT))
UNION = {**FINE, "pt": UNION_PT}

ALPHA_TOTAL = 0.01
P0 = math.erf(1 / math.sqrt(2))
JOINT_MARGIN = 30          # n - K >= 30 (closure); N - K - 2 >= 30 (coverage)
EIG_RATIO = 1e-10          # smallest / largest eigenvalue of a correlation matrix
RANK_REL = 1e-12           # LL5D's numerical-rank cut
REF_N = 2_000_000          # error vectors of the fixed-C_T reference (fd_1b_null.N_MC)
SE_MARGIN = 3              # Monte Carlo standard errors subtracted from each content, as LL5D
DIAG_MATRICES = 1000       # simulated stat blocks of the estimation-noise diagnostic
DIAG_VECTORS = 20_000      # error vectors per simulated block
N_TOYS = 300               # toys per tune and reading
SUPPORT_MIN = s1.SUPPORT_MIN

# the unreported boxes: pT < 0.7, q3 >= 2.0, W < 1.8 (h2_definition.json, unreported_boxes 2, 6, 10, 14)
OMEGA_CUT = {"pt": 0.7, "q3": 2.0, "W": 1.8}

# the hadronic two-dimensional projections (director's rule for row A6, 2026-12-08), in section 2.4's order
PAIRS_2D = (("J-Eav-W", "eavail", "W"), ("J-Eav-q3", "eavail", "q3"), ("J-q3-W", "q3", "W"),
            ("J-pT-Eav", "pt", "eavail"), ("J-pT-q3", "pt", "q3"), ("J-pT-W", "pt", "W"),
            ("J-pz-Eav", "pz", "eavail"), ("J-pz-q3", "pz", "q3"), ("J-pz-W", "pz", "W"))
BINNINGS = ("C16", "M224", "M224-pub", "P-pT", "P-pz", "P-Eav", "P-q3", "P-W") + tuple(n for n, _, _ in PAIRS_2D)


class Refusal(RuntimeError):
    """A STOP: the tool writes nothing past the failed step."""


# ----------------------------------------------------------------------------------------------------------- grids
def shape_of(edges: dict) -> tuple[int, ...]:
    return tuple(len(edges[a]) - 1 for a in AXES)


def volume(edges: dict) -> np.ndarray:
    """Per-bin volume of a grid, C order."""
    shp = shape_of(edges)
    idx = np.unravel_index(np.arange(int(np.prod(shp))), shp)
    v = np.ones(idx[0].size)
    for k, a in enumerate(AXES):
        v *= np.diff(np.asarray(edges[a], float))[idx[k]]
    return v


def grid_index(coords: np.ndarray, edges: dict) -> np.ndarray:
    """Flat index of each row on a grid given by its edge arrays: s5p_stage1_inspect.fine_index's rules
    (s5p_stage1_inspect.py:64-74) with the edges as a parameter. C order over AXES, -1 when a value is outside an
    axis's range, the last edge of each axis closed. Section 2.3 uses it on the union grid for MCreco and MCgen."""
    coords = np.asarray(coords)
    shape = shape_of(edges)
    idx, inside = [], np.ones(coords.shape[0], bool)
    for k, a in enumerate(AXES):
        e = np.asarray(edges[a], float)
        i = np.searchsorted(e, coords[:, k], side="right") - 1
        i = np.where(coords[:, k] == e[-1], len(e) - 2, i)
        inside &= (i >= 0) & (i < len(e) - 1)
        idx.append(np.clip(i, 0, len(e) - 2))
    return np.where(inside, np.ravel_multi_index(idx, shape), -1)


def axis_indices(edges: dict) -> list[np.ndarray]:
    shp = shape_of(edges)
    return list(np.unravel_index(np.arange(int(np.prod(shp))), shp))


def omega_mask(edges: dict) -> np.ndarray:
    """True for bins inside Omega: not (pT < 0.7 and q3 >= 2.0 and W < 1.8). Every cut must be an edge of the grid."""
    idx = axis_indices(edges)
    out = np.zeros(idx[0].size, bool)
    for a, cut in OMEGA_CUT.items():
        e = np.asarray(edges[a], float)
        if not np.any(np.isclose(e, cut)):
            raise Refusal(f"Omega's cut {cut} is not an edge of {a}")
    k = {a: AXES.index(a) for a in OMEGA_CUT}
    lo = lambda a: 0.5 * (np.asarray(edges[a])[:-1] + np.asarray(edges[a])[1:])[idx[k[a]]]  # noqa: E731
    out = (lo("pt") < OMEGA_CUT["pt"]) & (lo("q3") >= OMEGA_CUT["q3"]) & (lo("W") < OMEGA_CUT["W"])
    return ~out


def regroup(fine_edges: list[float], coarse_edges: list[float]) -> np.ndarray:
    """Index of the coarse bin holding each fine bin; refuses unless every coarse edge is a fine edge."""
    f, c = np.asarray(fine_edges, float), np.asarray(coarse_edges, float)
    for x in c:
        if not np.any(np.isclose(f, x, rtol=0, atol=1e-12)):
            raise Refusal(f"edge {x} is not an edge of the finer axis")
    centres = 0.5 * (f[:-1] + f[1:])
    return np.searchsorted(c, centres, side="right") - 1


@dataclass(frozen=True)
class Binning:
    """A partition of Omega: bin index per grid bin (-1 outside Omega), the grid it lives on, and its size."""
    name: str
    grid: str                  # "fine" or "union"
    index: np.ndarray
    n_bins: int

    def matrix(self, vol: np.ndarray, keep: np.ndarray | None = None) -> np.ndarray:
        """U: rows are the kept bins, entries vol_f where the grid bin lies in that bin and inside Omega."""
        rows = np.arange(self.n_bins) if keep is None else np.asarray(keep, int)
        U = np.zeros((rows.size, self.index.size))
        for r, b in enumerate(rows):
            sel = self.index == b
            U[r, sel] = vol[sel]
        return U


def binnings(c16_fine_map: np.ndarray) -> dict[str, Binning]:
    """The binnings of section 2.4, in its order. ``c16_fine_map`` is s1_assemble.fine_map's checked output."""
    fidx = axis_indices(FINE)
    om = omega_mask(FINE)
    fm = np.asarray(c16_fine_map, int)
    if fm.shape != om.shape or not np.array_equal(fm >= 0, om):
        raise Refusal("the 16-cell map's domain is not Omega")
    out = {"C16": Binning("C16", "fine", fm, 16)}
    npz = len(FINE["pz"]) - 1
    out["M224"] = Binning("M224", "fine", np.where(om, fidx[0] * npz + fidx[1], -1), (len(OUR_PT) - 1) * npz)
    for name, a in (("P-pT", "pt"), ("P-pz", "pz"), ("P-Eav", "eavail"), ("P-q3", "q3"), ("P-W", "W")):
        out[name] = Binning(name, "fine", np.where(om, fidx[AXES.index(a)], -1), len(FINE[a]) - 1)
    for name, a, b in PAIRS_2D:
        nb = len(FINE[b]) - 1
        out[name] = Binning(name, "fine", np.where(om, fidx[AXES.index(a)] * nb + fidx[AXES.index(b)], -1),
                            (len(FINE[a]) - 1) * nb)
    uidx = axis_indices(UNION)
    uom = omega_mask(UNION)
    pub_of_union = regroup(UNION_PT, PUB_PT)
    out["M224-pub"] = Binning("M224-pub", "union", np.where(uom, pub_of_union[uidx[0]] * npz + uidx[1], -1),
                              (len(PUB_PT) - 1) * npz)
    return {k: out[k] for k in BINNINGS}


def union_to_fine() -> np.ndarray:
    """For each union bin, the fine bin it lies in (this analysis's pT edges): control 10's map."""
    uidx = axis_indices(UNION)
    our_of_union = regroup(UNION_PT, OUR_PT)
    return np.ravel_multi_index([our_of_union[uidx[0]], *uidx[1:]], shape_of(FINE))


def project(x: np.ndarray, b: Binning, vol: np.ndarray) -> np.ndarray:
    """X_m = sum over the bin's grid bins inside Omega of x_f vol_f, for every bin of the binning."""
    x = np.asarray(x, float)
    if x.shape[-1] != b.index.size:
        raise Refusal(f"{b.name}: an array of {x.shape[-1]} bins on a grid of {b.index.size}")
    ok = b.index >= 0
    xv = x[..., ok] * vol[ok]
    if xv.ndim == 1:
        return np.bincount(b.index[ok], weights=xv, minlength=b.n_bins)
    return np.stack([np.bincount(b.index[ok], weights=row, minlength=b.n_bins) for row in xv])


def support(reco: np.ndarray, truth: np.ndarray) -> np.ndarray:
    """Section 2.3: a bin is kept only if both sums are at least 1000."""
    return (np.asarray(reco) >= SUPPORT_MIN) & (np.asarray(truth) >= SUPPORT_MIN)


def support_sums(rows: dict, b: Binning) -> tuple[np.ndarray, np.ndarray]:
    """Section 2.3: the two sums per bin of binning b, by s5p_stage1_inspect.sums on b's own grid.

    rows holds MCreco, MCgen (n x 5), w_reco, w_truth, pass_reco, pass_truth, as in of_inputs_5d.npz. Coordinates are
    converted to float64 as s5p_stage1_inspect does (:256); the indices are on the binning's grid (fine or union)."""
    edges = FINE if b.grid == "fine" else UNION
    fr = grid_index(np.asarray(rows["MCreco"]).astype(float), edges)
    ft = grid_index(np.asarray(rows["MCgen"]).astype(float), edges)
    reco = s1.sums(b.index, b.n_bins, fr, np.asarray(rows["w_reco"], float), np.asarray(rows["pass_reco"], bool))
    truth = s1.sums(b.index, b.n_bins, ft, np.asarray(rows["w_truth"], float), np.asarray(rows["pass_truth"], bool))
    return reco, truth


def support_reproduction(rows: dict, reference: dict, rtol: float = 1e-12) -> float:
    """Section 2.3's first control: the unmasked 32-box map must reproduce stage1_inspect.json's H2 sums."""
    cmap, n = s1.coarse_map(s1.H2_EDGES)
    box = Binning("H2", "fine", np.asarray(cmap, int), n)
    reco, truth = support_sums(rows, box)
    worst = 0.0
    for got, key in ((reco, "expected_reco_signal"), (truth, "truth_selected")):
        ref = np.asarray(reference[key], float)
        if ref.shape != got.shape:
            raise Refusal(f"support reproduction: {key} has {ref.size} boxes, not {got.size}")
        if not (np.all(np.isfinite(ref)) and np.all(np.isfinite(got))):
            raise Refusal(f"support reproduction: a non-finite {key} box")       # one NaN would hide every miss
        worst = max(worst, float(np.max(np.abs(got - ref) / np.maximum(np.abs(ref), np.finfo(float).tiny))))
    if worst > rtol:
        raise Refusal(f"support reproduction misses by {worst:.3e} relative (tolerance {rtol:g})")
    return worst


# ------------------------------------------------------------------------------------------------------ statistics
def holm(p: np.ndarray, alpha: float) -> np.ndarray:
    """Holm's step-down rejections at family-wise level alpha; the divisor is len(p); rejection needs p < threshold."""
    p = np.asarray(p, float)
    K = p.size
    order = np.argsort(p, kind="stable")
    rej = np.zeros(K, bool)
    for j, i in enumerate(order):
        if p[i] < alpha / (K - j):
            rej[i] = True
        else:
            break
    return rej


def t_star(alpha: float, K: int, n: int) -> float:
    return float(stats.t.isf(alpha / (2 * K), n - 1))


def closure_cells(r: np.ndarray, alpha: float, rho: np.ndarray) -> dict:
    """Section 4.1 on residuals r (n x K): bias, spread, Holm rejections, resolution, ungradable bins."""
    r = np.asarray(r, float)
    n, K = r.shape
    b = r.mean(axis=0)
    s = r.std(axis=0, ddof=1)
    gradable = np.isfinite(s) & (s > 0)
    with np.errstate(divide="ignore", invalid="ignore"):
        z = np.where(gradable, math.sqrt(n) * b / s, 0.0)
        d = np.where(gradable, b / s, np.nan)
    p = np.where(gradable, 2 * stats.t.sf(np.abs(z), n - 1), 1.0)
    rej = holm(p, alpha)
    delta = t_star(alpha, K, n) * s / math.sqrt(n)
    rho = np.asarray(rho, float)
    band_ok = np.isfinite(rho) & (rho > 0)          # section 4.6: no resolution without a positive, finite band
    resolved = gradable & band_ok & (delta <= np.where(band_ok, rho, -np.inf))
    return {"b": b, "s": s, "d": d, "z": z, "p": p, "reject": rej, "delta": delta, "resolved": resolved,
            "ungradable": ~gradable}


def corr_eig_ratio(C: np.ndarray) -> float:
    sd = np.sqrt(np.diag(C))
    if np.any(~np.isfinite(sd)) or np.any(sd <= 0):
        return 0.0
    lam = np.linalg.eigvalsh(C / np.outer(sd, sd))
    return float(lam.min() / lam.max()) if lam.max() > 0 else 0.0


def closure_joint_exists(n: int, K: int) -> bool:
    return n - K >= JOINT_MARGIN


def closure_joint(r: np.ndarray, alpha: float) -> dict | None:
    """Section 4.2: Hotelling's T^2 with its exact F reference; None when the family does not exist (n - K < 30)."""
    r = np.asarray(r, float)
    n, K = r.shape
    if not closure_joint_exists(n, K):
        return None
    S = np.cov(r, rowvar=False, ddof=1).reshape(K, K)
    ratio = corr_eig_ratio(S)
    if ratio < EIG_RATIO:
        return {"conditioned": False, "eig_ratio": ratio, "reject": False}
    bbar = r.mean(axis=0)
    T2 = float(n * bbar @ np.linalg.solve(S, bbar))
    F = (n - K) / (K * (n - 1)) * T2
    p = float(stats.f.sf(F, K, n - K))
    return {"conditioned": True, "eig_ratio": ratio, "T2": T2, "F": F, "p": p, "reject": p < alpha}


def coverage_joint_exists(N: int, K: int) -> bool:
    return N - K - 2 >= JOINT_MARGIN


def full_rank(C: np.ndarray) -> bool:
    lam = np.linalg.eigvalsh(C)
    return bool(lam.max() > 0 and np.sum(lam > RANK_REL * lam.max()) == C.shape[0])


def matrix_report(C: np.ndarray) -> dict:
    """Section 4.7: the numerical rank (eigenvalues above RANK_REL of the largest) and the 2-norm condition number
    lambda_max / lambda_min of a symmetric matrix, inf when lambda_min <= 0, NaN when lambda_max <= 0 or an entry is
    not finite; with the correlation eigenvalue ratio of the conditioning rule. Printed only."""
    C = np.asarray(C, float)
    if C.size == 0 or not np.all(np.isfinite(C)):
        return {"K": int(C.shape[0]) if C.ndim == 2 else 0, "rank": None, "cond": math.nan, "corr_eig_ratio": None}
    lam = np.linalg.eigvalsh(C)
    lmax, lmin = float(lam.max()), float(lam.min())
    rank = int(np.sum(lam > RANK_REL * lmax)) if lmax > 0 else 0
    cond = math.nan if lmax <= 0 else (lmax / lmin if lmin > 0 else math.inf)
    return {"K": int(C.shape[0]), "rank": rank, "cond": cond, "corr_eig_ratio": corr_eig_ratio(C)}


def joint_conditioned(C: np.ndarray) -> bool:
    """The joint family's matrix rules: full numerical rank (RANK_REL) and correlation eigenvalue ratio >= EIG_RATIO."""
    return full_rank(C) and corr_eig_ratio(C) >= EIG_RATIO


def stat_factor(C_stat: np.ndarray) -> np.ndarray:
    """A K x r factor L with L L^T = C_stat (C_stat may be rank deficient)."""
    lam, V = np.linalg.eigh(C_stat)
    lam = np.clip(lam, 0.0, None)
    keep = lam > 0
    return V[:, keep] * np.sqrt(lam[keep])


def stream_root(null_seed: int, binning_index: int, branch_index: int) -> np.random.SeedSequence:
    """Section 4.3: the root for tune/reading k (its ll5d.NULL_SEED entry), binning i (0-16, BINNINGS order) and branch
    j (0, 1)."""
    if not 0 <= binning_index < len(BINNINGS) or branch_index not in (0, 1):
        raise Refusal(f"no stream root for binning {binning_index}, branch {branch_index}")
    return np.random.SeedSequence(entropy=[int(null_seed), int(binning_index), int(branch_index)])


def streams(root: np.random.SeedSequence) -> tuple[int, np.random.Generator, np.random.Generator]:
    """Child 0: the fixed reference's integer seed; child 1: the matrices; child 2: the error-vector blocks."""
    c0, c1, c2 = root.spawn(3)
    return int(c0.generate_state(1, np.uint32)[0]), np.random.default_rng(c1), np.random.default_rng(c2)


def _joint_inside(E: np.ndarray, C_T: np.ndarray, cut: float) -> np.ndarray:
    chi2, ndf = fn.chi2_nonnull(E, C_T)
    if ndf != C_T.shape[0]:
        raise Refusal(f"joint content on a matrix of numerical rank {ndf} < {C_T.shape[0]}")
    return chi2 <= cut


def _reference_draws(laws, gauss: np.ndarray, seed: int, n_mc: int):
    """The reference's vectors: fd_1b_null.simulate's, in its chunks from default_rng(seed). Every call with the same
    seed yields the same draws, so the marginal and joint contents can be formed in two passes over one sample."""
    rng = np.random.default_rng(seed)
    done = 0
    while done < n_mc:
        m = min(fn.CHUNK, n_mc - done)
        yield fn.simulate(laws, gauss, m, rng)
        done += m


def fixed_reference(laws, gauss: np.ndarray, C_T: np.ndarray, seed: int, joint: bool, n_mc: int = REF_N,
                    gradable: np.ndarray | None = None) -> dict:
    """Sections 4.3-4.4: pi_m(T) and q(T) with C_T held fixed, each minus SE_MARGIN Monte Carlo errors, clipped.

    The per-bin contents equal null_contents' p_cell at the same seed. They are formed for the ``gradable`` bins only
    (all bins when None); an ungradable bin's entries are NaN, nothing of it formed. The per-bin path forms no inverse
    and runs at any K, K = 1 included. The joint content is formed here only when ``joint``; section 4.6's sequence
    forms it after its gates instead, with ``joint_reference`` on the same draws.
    """
    fn.check_matched(laws, gauss, C_T)
    K = C_T.shape[0]
    use = np.ones(K, bool) if gradable is None else np.asarray(gradable, bool)
    if use.shape != (K,):
        raise Refusal(f"the gradable mask has shape {use.shape}, not ({K},)")
    sigma = np.sqrt(np.clip(np.diag(C_T)[use], 0.0, None))
    inside = np.zeros(int(use.sum()))
    for E in _reference_draws(laws, gauss, seed, n_mc):
        inside += np.sum(np.abs(np.asarray(E[:, use], float)) <= sigma, axis=0)
    p = np.full(K, np.nan)
    p[use] = inside / n_mc
    se = np.sqrt(p * (1 - p) / n_mc)
    out = {"p_cell": p, "se_cell": se, "p_used": np.clip(p - SE_MARGIN * se, 0.0, 1.0), "seed": seed, "n_mc": n_mc,
           "q_joint": None, "se_joint": None, "q_used": None}
    if joint:
        out.update(joint_reference(laws, gauss, C_T, seed, n_mc))
    return out


def joint_reference(laws, gauss: np.ndarray, C_T: np.ndarray, seed: int, n_mc: int = REF_N) -> dict:
    """q(T), the joint content of the reference's draws (the same seed and chunks as ``fixed_reference``'s) against
    C_T, minus SE_MARGIN Monte Carlo errors, clipped. Called only once C_T has passed the joint gates."""
    K = C_T.shape[0]
    cut = fn.chi2_ppf(P0, K)
    jin = 0
    for E in _reference_draws(laws, gauss, seed, n_mc):
        jin += int(np.sum(_joint_inside(np.asarray(E, float), C_T, cut)))
    q = jin / n_mc
    sq = math.sqrt(q * (1 - q) / n_mc)
    return {"q_joint": q, "se_joint": sq, "q_used": min(max(q - SE_MARGIN * sq, 0.0), 1.0), "chi2_cut": cut}


def noise_diagnostic(laws, gauss_rest: np.ndarray, C_stat: np.ndarray, N: int, rng_mat: np.random.Generator,
                     rng_vec: np.random.Generator, joint: bool, n_mat: int = DIAG_MATRICES,
                     n_vec: int = DIAG_VECTORS, gradable: np.ndarray | None = None) -> dict:
    """Section 4.3's estimation-noise contents, frozen before any toy error is formed.

    Matrix l: N vectors from a Gaussian with covariance C_stat; their sample covariance (ddof 1) replaces C_stat in
    C_T, giving C_T*(l). Block l of the vector stream: n_vec error vectors from the additive model with the delivered
    C_stat. pi[l, m] is their content in bin m against C_T*(l)'s diagonal, NaN where that diagonal entry is zero
    (the matrix leaves that bin's average); a non-finite entry anywhere in C_T*(l) is a Refusal (section 4.6).
    q[l] their joint content
    against C_T*(l), NaN for a matrix that fails the full-rank or correlation-eigenvalue rule, or when not ``joint``.
    Per-bin contents are formed for the ``gradable`` bins only (all bins when None); the others are NaN, unformed.
    """
    C_rest = gauss_rest + sum((law.cov() for law in laws), np.zeros_like(gauss_rest))
    gauss = gauss_rest + C_stat
    K = C_rest.shape[0]
    use = np.ones(K, bool) if gradable is None else np.asarray(gradable, bool)
    if use.shape != (K,):
        raise Refusal(f"the gradable mask has shape {use.shape}, not ({K},)")
    L = stat_factor(C_stat)
    cut = fn.chi2_ppf(P0, K) if joint else None
    pi, q = np.empty((n_mat, K)), np.full(n_mat, np.nan)
    for ell in range(n_mat):
        Y = rng_mat.standard_normal((N, L.shape[1])) @ L.T
        Ct = C_rest + np.cov(Y, rowvar=False, ddof=1).reshape(K, K)
        if not np.all(np.isfinite(Ct)):
            raise Refusal(f"section 4.6: simulated matrix {ell} has a non-finite entry")
        E = fn.simulate(laws, gauss, n_vec, rng_vec)
        d = np.diag(Ct)
        ok = use & np.isfinite(d) & (d > 0)
        pi[ell] = np.nan
        pi[ell, ok] = np.mean(np.abs(np.asarray(E[:, ok], float)) <= np.sqrt(d[ok]), axis=0)
        if joint and joint_conditioned(Ct):
            q[ell] = float(np.mean(_joint_inside(np.asarray(E, float), Ct, cut)))
    return {"pi": pi, "q": q, "n_mat": n_mat, "n_vec": n_vec, "N": N}


def freeze_digest(diag: dict) -> str:
    """sha256 of the frozen contents (C-order float64 bytes of pi, then q), written before grading."""
    h = hashlib.sha256()
    for k in ("pi", "q"):
        h.update(np.ascontiguousarray(diag[k], dtype=np.float64).tobytes())
    return h.hexdigest()


def noise_tails(diag: dict, c_cells: np.ndarray, c_joint: int | None, n: int = N_TOYS) -> dict:
    """After grading: the mean binomial tail over matrices, per bin (the matrices with a valid diagonal entry there,
    ``cell_divisor``; NaN, omitted, where none is valid) and joint (passing matrices only)."""
    pi = np.asarray(diag["pi"], float)
    T = stats.binom.cdf(np.asarray(c_cells)[None, :], n, np.where(np.isfinite(pi), pi, 0.0))
    valid = np.isfinite(pi)
    div = valid.sum(axis=0)
    Tv = np.where(valid, T, 0.0)
    mean = np.where(div > 0, Tv.sum(axis=0) / np.maximum(div, 1), np.nan)
    var = np.where(valid, (T - mean[None, :]) ** 2, 0.0).sum(axis=0) / np.maximum(div - 1, 1)
    se = np.where(div > 1, np.sqrt(var / np.maximum(div, 1)), np.nan)
    out = {"cell_tail": mean, "cell_se": se, "cell_divisor": div,
           "joint_tail": None, "joint_se": None, "joint_divisor": int(np.sum(np.isfinite(diag["q"])))}
    if c_joint is not None and out["joint_divisor"] > 0:
        tj = stats.binom.cdf(c_joint, n, diag["q"][np.isfinite(diag["q"])])
        out["joint_tail"] = float(tj.mean())
        out["joint_se"] = float(tj.std(ddof=1) / math.sqrt(tj.size)) if tj.size > 1 else None
    return out


def lateral_signs(v: dict, delta_ref: dict, rtol: float = 1e-12) -> dict:
    """Control 5 (b): the frozen sign eps_b with eps_b * Delta_ref_b / 2 == v_b to ``rtol`` of max |v_b|.

    ``v`` holds remade's v_b = rm["deltas"][b] / 2 (``ll5d_b.py:445-449``); ``delta_ref`` the reference script's
    endpoint 1 minus endpoint 0 at the 16 cells. A vanished block (v_b all zero) has no sign (None), and section
    4.4's zero rule requires its Delta_ref to be exactly zero, as ``lateral_deltas``' comparator (rtol 1e-10, atol 0
    against the zero block, ``fd_1b_score.py:176-178``) does; any non-zero entry is a Refusal. Neither sign matching
    is a Refusal.
    """
    eps = {}
    for b, vb in v.items():
        vb, d = np.asarray(vb, float), np.asarray(delta_ref[b], float)
        if not np.any(vb):
            if np.any(d):
                raise Refusal(f"control 5 (b): vanished band {b} has a non-zero 16-cell Delta_ref")
            eps[b] = None
            continue
        tol = rtol * float(np.max(np.abs(vb)))
        hits = [s for s in (1, -1) if float(np.max(np.abs(s * d / 2.0 - vb))) <= tol]
        if len(hits) != 1:
            raise Refusal(f"control 5 (b): no frozen sign reproduces S1's lateral vector for {b}")
        eps[b] = hits[0]
    return eps


def surrogate(X_raw: np.ndarray, s: dict, z: np.ndarray, eps: dict, delta: dict, F: np.ndarray, X_T: np.ndarray,
              norm: float) -> np.ndarray:
    """Section 4.4's surrogate at one binning, transfer after projection: per toy t,
    (X_raw[t] + sum_b s[b][t] eps_b Delta_b g / 2) (1 + norm z[t]), g = X_T / F (all at that binning).
    A band whose eps_b is None contributes nothing."""
    X_raw = np.asarray(X_raw, float)
    g = np.asarray(X_T, float) / np.asarray(F, float)
    lat = np.zeros_like(X_raw)
    for b, e in eps.items():
        if e is not None:
            lat += np.asarray(s[b], float)[:, None] * (e * np.asarray(delta[b], float) * g / 2.0)[None, :]
    return (X_raw + lat) * (1.0 + norm * np.asarray(z, float))[:, None]


def c16_union(c16_fine_map: np.ndarray) -> Binning:
    """Control 5 (d)'s U-union-16: each union bin takes the cell of the fine bin it lies in."""
    idx = np.asarray(c16_fine_map, int)[union_to_fine()]
    if not np.array_equal(idx >= 0, omega_mask(UNION)):
        raise Refusal("control 5 (d): the 16-cell map on the union grid does not cover Omega_u exactly")
    return Binning("C16-union", "union", idx, 16)


def surrogate_union(b: Binning, x_raw: np.ndarray, s: dict, z: np.ndarray, eps: dict, delta: dict, x_T: np.ndarray,
                    f: np.ndarray, norm: float) -> np.ndarray:
    """Section 4.4's surrogate from union ingredients at binning ``b``: every density is projected first, then the
    lateral shift is transferred by g = (U x_T) / (U f) (ENSEMBLE section 3.3's C-SURR formula)."""
    vol = volume(UNION if b.grid == "union" else FINE)
    P = lambda a: project(a, b, vol)
    return surrogate(P(x_raw), s, z, eps, {k: P(v) for k, v in delta.items()}, P(f), P(x_T), norm)


def surrogate_c16_check(ours: np.ndarray, reference: np.ndarray, rtol: float = 1e-12) -> float:
    """Control 5 (c), ENSEMBLE's C-SURR: per toy, max |ours - reference| <= rtol * max |reference|. Returns the
    largest per-toy relative miss; a miss above ``rtol`` is a Refusal."""
    ours, reference = np.asarray(ours, float), np.asarray(reference, float)
    if ours.shape != reference.shape:
        raise Refusal(f"control 5 (c): shapes {ours.shape} and {reference.shape}")
    scale = np.max(np.abs(reference), axis=1)
    miss = np.max(np.abs(ours - reference), axis=1) / np.where(scale > 0, scale, 1.0)
    worst = float(np.max(miss)) if miss.size else 0.0
    if not worst <= rtol:
        raise Refusal(f"control 5 (c): the surrogate misses LL5D's by {worst:.3e} relative (bound {rtol:g})")
    return worst


def coverage_cells(E: np.ndarray, sigma: np.ndarray, p_used: np.ndarray, alpha: float) -> dict:
    """Section 4.4: covered counts c_m (|e| <= sigma), P(Binomial(n, pi_m) <= c_m), Holm. A nominal plug-in test."""
    E = np.asarray(E, float)
    n, K = E.shape
    sigma = np.asarray(sigma, float)
    gradable = np.isfinite(sigma) & (sigma > 0)
    c = np.sum(np.abs(E) <= np.where(gradable, sigma, np.inf), axis=0)
    p = np.where(gradable, stats.binom.cdf(c, n, np.asarray(p_used, float)), 1.0)
    return {"c": c, "p": p, "reject": holm(p, alpha), "ungradable": ~gradable}


HARTLAP_NOTE = "a guide only: C_T is a block sum, not a pure sample covariance (section 4.3)"


def coverage_joint(E: np.ndarray, C_T: np.ndarray, q_used: float | None, alpha: float, N: int) -> dict | None:
    """Section 4.3: joint coverage against the fixed-C_T reference; None when the family does not exist."""
    E = np.asarray(E, float)
    n, K = E.shape
    if not coverage_joint_exists(N, K):
        return None
    ratio = corr_eig_ratio(C_T)
    if not joint_conditioned(C_T):
        return {"conditioned": False, "eig_ratio": ratio, "reject": False}
    if q_used is None:
        raise Refusal("joint coverage graded without its fixed-C_T reference")
    cJ = int(np.sum(_joint_inside(E, C_T, fn.chi2_ppf(P0, K))))
    p = float(stats.binom.cdf(cJ, n, q_used))
    chi2, _ = fn.chi2_nonnull(E, C_T)
    return {"conditioned": True, "eig_ratio": ratio, "c": cJ, "p": p, "reject": p < alpha,
            "chi2_hartlap": chi2 * (N - K - 2) / (N - 1), "hartlap_note": HARTLAP_NOTE}


# ------------------------------------------------------------------------------------------------- controls 9-11
PER_RUN_KEYS = ("slurm_job", "slurm_step", "seconds_load", "seconds_unfold", "peak_rss_kib", ("refinement", "seconds"))


def _drop(meta: dict, keys) -> dict:
    out = {k: (dict(v) if isinstance(v, dict) else v) for k, v in meta.items()}
    for k in keys:
        if isinstance(k, tuple):
            sub = out.get(k[0])
            if isinstance(sub, dict):
                sub.pop(k[1], None)
        else:
            out.pop(k, None)
    return out


def _has(meta: dict, key) -> bool:
    if isinstance(key, tuple):
        sub = meta.get(key[0])
        return isinstance(sub, dict) and key[1] in sub
    return key in meta


def _hex64(x) -> bool:
    return isinstance(x, str) and len(x) == 64 and all(c in "0123456789abcdef" for c in x)


def compare_rerun(saved: dict, rerun: dict, saved_meta: dict, rerun_meta: dict, per_run=PER_RUN_KEYS,
                  pins_pair: tuple[str, str] | None = None, relocation_verdict: str | None = None) -> list[str]:
    """Control 9 (a): equal array names; each array equal in shape, dtype and bytes; every meta key equal apart from
    the per-run fields, each of which must be present on both sides or on neither (A3 §6). For an ``ll5d_b`` rerun
    under A3, ``pins_pair`` is the bound (old, new) ``pins_sha256`` pair: the saved meta must hold exactly the old and
    the rerun exactly the new, and only with the receipt's relocation verdict PASS. Returns the mismatches (empty when
    the rerun reproduces its saved file)."""
    bad = []
    if set(saved) != set(rerun):
        bad.append(f"array names differ: {sorted(set(saved) ^ set(rerun))}")
    for k in sorted(set(saved) & set(rerun)):
        a, b = np.asarray(saved[k]), np.asarray(rerun[k])
        if a.shape != b.shape or a.dtype != b.dtype or a.tobytes() != b.tobytes():
            bad.append(f"array {k} differs")
    for k in per_run:
        if _has(saved_meta, k) != _has(rerun_meta, k):
            bad.append(f"per-run key {k} present on one side only")
    m0, m1 = _drop(saved_meta, per_run), _drop(rerun_meta, per_run)
    if pins_pair is not None:
        old, new = pins_pair
        if not (_hex64(old) and _hex64(new) and old != new):
            raise Refusal(f"the bound pins pair is not two distinct full sha256s: {pins_pair!r}")
        if m0.get("pins_sha256") != old or m1.get("pins_sha256") != new:
            bad.append("meta pins_sha256 is not the bound old-to-new pair")
        if relocation_verdict != "PASS":
            bad.append(f"pins_sha256 substituted without a PASS relocation verdict ({relocation_verdict!r})")
        m0.pop("pins_sha256", None)
        m1.pop("pins_sha256", None)
    for k in sorted(set(m0) | set(m1)):
        if k not in m0 or k not in m1 or m0[k] != m1[k]:
            bad.append(f"meta {k} differs")
    return bad


def cf_check(union_x: np.ndarray, fine_x: np.ndarray, rtol: float) -> dict:
    """Control 10: union daughters times their volumes, summed onto this analysis's pT edges, against the fine value
    times its volume. Under a zero fine bin every daughter is exactly zero (not only their sum); elsewhere a relative
    bound rtol."""
    u = np.asarray(union_x, float).ravel(order="C")
    f = np.asarray(fine_x, float).ravel(order="C")
    if u.size != int(np.prod(shape_of(UNION))) or f.size != int(np.prod(shape_of(FINE))):
        raise Refusal("control 10: an array of the wrong size")
    summed = np.bincount(union_to_fine(), weights=u * volume(UNION), minlength=f.size)
    parent = f * volume(FINE)
    zero = parent == 0
    zero_ok = bool(np.all(u[zero[union_to_fine()]] == 0))
    with np.errstate(divide="ignore", invalid="ignore"):
        rel = np.where(zero, 0.0, np.abs(summed - parent) / np.abs(parent))
    worst = float(rel.max()) if rel.size else 0.0
    return {"pass": zero_ok and np.all(np.isfinite(rel)) and worst <= rtol, "zero_ok": zero_ok, "max_rel": worst}


def c16_side_check(union_x: np.ndarray, fine_x: np.ndarray, c16_fine_map: np.ndarray, rtol: float = 1e-12) -> dict:
    """Control 10's 16-cell check: the side array summed inside Omega_u on the full 16-cell map (U-union-16) equals
    the product summed inside Omega on U16, cell by cell, to rtol of the largest absolute cell. It has its own bound:
    parent conservation does not imply it when signed contributions cancel inside a cell."""
    fm = np.asarray(c16_fine_map, int)
    ours = project(np.asarray(union_x, float).ravel(order="C"), c16_union(fm), volume(UNION))
    ref = project(np.asarray(fine_x, float).ravel(order="C"), Binning("C16", "fine", fm, 16), volume(FINE))
    scale = float(np.max(np.abs(ref)))
    worst = float(np.max(np.abs(ours - ref)))
    ok = math.isfinite(scale) and worst <= rtol * scale             # a NaN, or an overflow to inf, fails
    return {"pass": bool(ok), "max_abs": worst, "scale": scale}


def lateral_resum_check(union_endpoints: dict, delta: dict, c16_fine_map: np.ndarray, minos: str,
                        scale: np.ndarray, rtol: float = 1e-12) -> dict:
    """Control 10's lateral re-sum (ENSEMBLE section 5's C-LAT): for each band b, Delta_b^U = endpoint 1 minus
    endpoint 0 of the endpoints' ``union_xsec``, the ``minos`` pair each rescaled by ``scale[i]``
    (s1_assemble.x01_scale's (2, n_pT) factors) at its union bin's parent fine pT bin, re-sums on U-union-16 to
    control 5's Delta_b, to rtol
    of Delta_b's largest absolute entry. ``union_endpoints`` maps each band to exactly its (endpoint 0, endpoint 1)
    arrays; its bands must be ``delta``'s. Returns the largest miss relative to that scale per band; a miss is a Refusal."""
    if set(union_endpoints) != set(delta):
        raise Refusal(f"C-LAT: endpoint bands {sorted(union_endpoints)} are not Delta's {sorted(delta)}")
    b16, vol = c16_union(np.asarray(c16_fine_map, int)), volume(UNION)
    pt_parent = axis_indices(FINE)[0][union_to_fine()]
    scale = np.asarray(scale, float)
    out = {}
    for b in sorted(delta):
        if len(union_endpoints[b]) != 2:
            raise Refusal(f"C-LAT {b}: {len(union_endpoints[b])} endpoints, not the pair (endpoint 0, endpoint 1)")
        xs = []
        for i, x in enumerate(union_endpoints[b]):
            x = np.asarray(x, float).ravel(order="C")
            xs.append(x * scale[i][pt_parent] if b == minos else x)
        got = project(xs[1] - xs[0], b16, vol)
        want = np.asarray(delta[b], float)
        if got.shape != want.shape or not (np.all(np.isfinite(got)) and np.all(np.isfinite(want))):
            raise Refusal(f"C-LAT {b}: a non-finite or misshapen Delta")
        miss = float(np.max(np.abs(got - want)))
        top = float(np.max(np.abs(want)))
        if not miss <= rtol * top:
            raise Refusal(f"C-LAT {b}: the union endpoints miss Delta_b by {miss:.3e} (bound {rtol:g} x {top:.3e})")
        out[b] = miss / top if top > 0 else 0.0
    return out


def seed_control(central_fine, seed_fine, central_union, seed_union) -> bool:
    """Control 11: the central and seed-45 unfolds bitwise equal inside Omega and inside Omega_u."""
    om, uom = omega_mask(FINE), omega_mask(UNION)
    a, b = np.asarray(central_fine), np.asarray(seed_fine)
    c, d = np.asarray(central_union).ravel(order="C"), np.asarray(seed_union).ravel(order="C")
    return bool(a[om].tobytes() == b[om].tobytes() and c[uom].tobytes() == d[uom].tobytes())


# ------------------------------------------------------------------------------------- receipts and class evidence
# §3.4. An attempt is one wrapper output directory (ensemble_data.py: run.json, SHA256SUMS and the done marker, or
# exactly STOP.json). The receipt and class-verifier field names below are the grader's; the pre-pilot pin manifest
# pins the receipt schema, and these names are mapped to it there.
RECEIPT_KEYS = ("writer", "role", "item", "attempt", "rejected_attempts", "run_record_sha256", "outcome",
                "product_sha256", "product_identity_sha256", "node", "verdicts")
CLASS_KEYS = ("roster_sha256", "c_complete", "members", "repeats")


def member_key(receipt: dict) -> str:
    return f"{receipt['writer']}/{receipt['role']}/{receipt['item']}"


def receipt_check(receipt: dict, attempts: dict[str, dict], product_sha256: str,
                  product_identity_sha256: str) -> tuple[list[str], list[str]]:
    """§3.4 per member: the receipt against the staged attempt directories of that member.

    ``attempts`` maps each staged attempt id to ``{"run": <run.json bytes or None>, "stop": <STOP.json present>}``.
    ``product_sha256`` is the staged product's file sha256 and ``product_identity_sha256`` the identity the grader
    recomputed from it (C-LINK). Returns (mismatches, set-aside attempt ids). Rejected attempts the receipt names are
    set aside unread, so their STOP.json vetoes nothing; a STOP.json in the accepted attempt's directory is a
    mismatch, and so is a staged attempt the receipt neither accepts nor rejects.
    """
    missing = [k for k in RECEIPT_KEYS if k not in receipt]
    if missing:
        return [f"receipt lacks {missing}"], []
    bad = []
    acc, rejected = receipt["attempt"], list(receipt["rejected_attempts"])
    if acc in rejected:
        bad.append(f"attempt {acc} is both accepted and rejected")
    unlisted = sorted(set(attempts) - {acc} - set(rejected))
    if unlisted:
        bad.append(f"staged attempts the receipt does not name: {unlisted}")
    if receipt["outcome"] != "PASS":
        bad.append(f"receipt outcome {receipt['outcome']!r}")
    verdicts = receipt["verdicts"]
    if not isinstance(verdicts, dict) or not verdicts:
        bad.append("receipt binds no producer verdicts")
    else:
        bad += [f"verdict {k} is {v!r}" for k, v in sorted(verdicts.items()) if v != "PASS"]
    for name, got in (("product_sha256", product_sha256), ("product_identity_sha256", product_identity_sha256)):
        if not _hex64(receipt[name]) or receipt[name] != got:
            bad.append(f"receipt {name} differs from the staged product")
    staged = attempts.get(acc)
    if staged is None:
        bad.append(f"accepted attempt {acc} is not staged")
        return bad, sorted(set(rejected) & set(attempts))
    if staged.get("stop"):
        bad.append(f"STOP.json in the accepted attempt {acc}")
    raw = staged.get("run")
    if raw is None:
        bad.append(f"accepted attempt {acc} has no run record")
    elif hashlib.sha256(raw).hexdigest() != receipt["run_record_sha256"]:
        bad.append(f"run record of {acc} is not the one the receipt binds")
    else:
        try:
            run = json.loads(raw)
        except ValueError:
            run = None
        if not isinstance(run, dict):
            bad.append(f"run record of {acc} is not a JSON object")
            return bad, sorted(set(rejected) & set(attempts))
        if run.get("verdict") != "PASS":
            bad.append(f"run record verdict {run.get('verdict')!r}")
        if run.get("writer") != receipt["writer"]:
            bad.append("run record writer differs from the receipt's")
        for name in ("product_sha256", "product_identity_sha256"):
            if run.get(name) != receipt[name]:
                bad.append(f"run record {name} differs from the receipt's")
    return bad, sorted(set(rejected) & set(attempts))


ATTEMPT_DONE = "ensemble_data.done"      # ensemble_data.DONE
ATTEMPT_SUMS = "SHA256SUMS"
ATTEMPT_STOP = "STOP.json"


def parse_sums(text: str) -> dict | None:
    """SHA256SUMS exactly as evw5d.sums_text writes it: LF-terminated '<sha256>  <path>' lines, no CR, no duplicate."""
    if not text.endswith("\n") or "\r" in text:
        return None
    out = {}
    for line in text[:-1].split("\n"):
        h, sep, p = line.partition("  ")
        if not sep or not _hex64(h) or p in out:
            return None
        out[p] = h
    return out


def _strict_json(raw: bytes):
    def pairs(kv):
        keys = [k for k, _ in kv]
        if len(set(keys)) != len(keys):
            raise ValueError("duplicate JSON keys")
        return dict(kv)
    return json.loads(raw, object_pairs_hook=pairs)


def read_accepted_attempt(path: Path) -> tuple[dict, dict[str, str], list[str]]:
    """Read one accepted attempt directory as ensemble_data.publish_verdict leaves it.

    Returns (staged, digests, problems). ``staged`` is receipt_check's entry for the attempt: ``{"run": run.json
    bytes or None, "stop": STOP.json present}``. ``digests`` maps each product path (relative to the attempt) to the
    sha256 the attempt's SHA256SUMS lists and its bytes re-hash to. A problem is a missing or malformed done marker or
    SHA256SUMS, a done marker that is not PASS or does not bind SHA256SUMS, a listed file that is missing or re-hashes
    differently, an unlisted file, or a link.
    """
    problems: list[str] = []
    files = sorted(str(p.relative_to(path)) for p in path.rglob("*") if p.is_file() or p.is_symlink())
    links = [f for f in files if (path / f).is_symlink()]
    if links:
        problems.append(f"links in the attempt: {links}")
    stop = ATTEMPT_STOP in files
    staged = {"run": None, "stop": stop}
    if stop:
        return staged, {}, problems
    try:
        done = _strict_json((path / ATTEMPT_DONE).read_bytes())
        sums_raw = (path / ATTEMPT_SUMS).read_bytes()
    except (OSError, ValueError) as exc:
        return staged, {}, problems + [f"done marker or SHA256SUMS unreadable: {exc}"]
    sums = parse_sums(sums_raw.decode("ascii", "replace"))
    if not isinstance(done, dict) or sums is None:
        return staged, {}, problems + ["done marker or SHA256SUMS malformed"]
    if done.get("verdict") != "PASS":
        problems.append(f"done marker verdict {done.get('verdict')!r}")
    if done.get("sha256sums_sha256") != hashlib.sha256(sums_raw).hexdigest():
        problems.append("done marker does not bind this SHA256SUMS")
    if done.get("products") != sums:
        problems.append("done marker products differ from SHA256SUMS")
    unlisted = sorted(set(files) - set(sums) - {ATTEMPT_DONE, ATTEMPT_SUMS})
    if unlisted:
        problems.append(f"files not in SHA256SUMS: {unlisted}")
    digests = {}
    for rel, want in sorted(sums.items()):
        f = path / rel
        if not f.is_file():
            problems.append(f"listed file missing: {rel}")
            continue
        raw = f.read_bytes()
        if hashlib.sha256(raw).hexdigest() != want:
            problems.append(f"listed file re-hashes differently: {rel}")
            continue
        digests[rel] = want
        if rel == "run.json":
            staged["run"] = raw
    return staged, digests, problems


def member_attempts(receipt: dict, dirs: dict[str, Path]) -> tuple[dict[str, dict], dict[str, str], list[str]]:
    """receipt_check's ``attempts`` for one member, from its staged attempt directories (attempt id -> path).

    Only the attempt the receipt accepts is read (read_accepted_attempt). Every other directory, rejected or
    unnamed, is set aside unread: it appears by id only, so receipt_check sets the rejected ones aside and flags the
    unnamed ones. Returns (attempts, the accepted attempt's digests, its problems).
    """
    acc = receipt.get("attempt")
    attempts = {k: {"run": None, "stop": None} for k in dirs if k != acc}
    if acc not in dirs:
        return attempts, {}, []
    staged, digests, problems = read_accepted_attempt(dirs[acc])
    attempts[acc] = staged
    return attempts, digests, problems


def class_check(output: dict, roster_sha256: str, receipts: list[dict]) -> list[str]:
    """§3.4 per class: the class verifier's output (already authenticated by its pinned sha256) against the pinned
    roster digest and the staged members' receipts. Every staged receipt must name the attempt, run record and node
    the output binds for that member. Repeat coverage (ENSEMBLE §0.1): every node that produced an accepted
    reference-free output has a witness on another node, and every writer has at least one repeat.

    ``output["members"]`` maps member keys to ``{"attempt", "run_record_sha256", "node", "reference_free"}``;
    ``output["repeats"]`` lists ``{"member", "node", "witness_node"}``. Returns the mismatches.
    """
    missing = [k for k in CLASS_KEYS if k not in output]
    if missing:
        return [f"class output lacks {missing}"]
    bad = []
    if output["c_complete"] != "PASS":
        bad.append(f"C-COMPLETE is {output['c_complete']!r}")
    if not _hex64(roster_sha256) or output["roster_sha256"] != roster_sha256:
        bad.append("class output roster digest differs from the pinned roster")
    members = output["members"]
    bad += [f"{k}: class output names no node" for k, e in sorted(members.items())
            if not (isinstance(e.get("node"), str) and e["node"])]
    for r in receipts:
        key = member_key(r)
        entry = members.get(key)
        if entry is None:
            bad.append(f"{key} is not in the class output")
            continue
        for name, rname in (("attempt", "attempt"), ("run_record_sha256", "run_record_sha256"), ("node", "node")):
            if entry.get(name) != r.get(rname):
                bad.append(f"{key}: class output {name} differs from the receipt's")
    repeats = output["repeats"]
    covered, writers = set(), set()
    for w in repeats:
        entry = members.get(w.get("member"))
        if entry is None or w.get("node") != entry.get("node") or w.get("witness_node") in (None, w.get("node")):
            bad.append(f"repeat {w!r} is not a witness on another node of a class member")
            continue
        covered.add(w["node"])
        writers.add(w["member"].split("/", 1)[0])
    need = {e.get("node") for e in members.values() if e.get("reference_free")}
    if need - covered:
        bad.append(f"nodes with no repeat witness: {sorted(map(str, need - covered))}")
    all_writers = {k.split("/", 1)[0] for k in members}
    if all_writers - writers:
        bad.append(f"writers with no repeat: {sorted(all_writers - writers)}")
    return bad


# ------------------------------------------------------------------------------------------------ families, verdict
@dataclass
class Family:
    binning: str
    kind: str          # closure-cells, closure-joint, coverage-cells, coverage-joint
    set: str           # calibration set name, or "<tune>/<reading>"
    branch: str        # "-" for closure, "50" or "N"
    primary: bool
    result: dict = field(default_factory=dict)


CAL_SETS = {"s5e-nominal": 40, "s5e-W1": 20, "s5e-W2": 20, "s5e-W3": 20, "s5e-q3": 20, "stage0c-gibuu": 20,
            "a7f4-tune": 16, "a7f4-genie": 16, "a7f4-mec": 16, "a7f4-nuwro": 16, "a7f4-gibuu": 16}
TUNES = ("G18", "AR23")
READINGS = {"minus2": True, "all": False}


def family_list(K: dict[str, int], N_by_branch: dict[str, int]) -> list[Family]:
    """Every family of section 4.6, from K per binning and N per branch alone (before any file is opened)."""
    fams: list[Family] = []
    for bname in BINNINGS:
        k = K[bname]
        if k == 0:
            continue
        for sname, n in CAL_SETS.items():
            fams.append(Family(bname, "closure-cells", sname, "-", True))
            if closure_joint_exists(n, k):
                fams.append(Family(bname, "closure-joint", sname, "-", True))
        for t in TUNES:
            for rd, prim in READINGS.items():
                fams.append(Family(bname, "closure-cells", f"{t}/{rd}", "-", prim))
                if closure_joint_exists(N_TOYS, k):
                    fams.append(Family(bname, "closure-joint", f"{t}/{rd}", "-", prim))
                for br, N in N_by_branch.items():
                    fams.append(Family(bname, "coverage-cells", f"{t}/{rd}", br, prim))
                    if coverage_joint_exists(N, k):
                        fams.append(Family(bname, "coverage-joint", f"{t}/{rd}", br, prim))
    return fams


def level(n_binnings: int) -> float:
    return ALPHA_TOTAL / n_binnings


def verdict(res: dict | None, kind: str) -> str:
    """Section 4.6: FAIL > INCONCLUSIVE > PASS."""
    if res is None:
        raise Refusal(f"a {kind} family with no result")
    if kind.endswith("joint"):
        if res["reject"]:
            return "FAIL"
        return "PASS" if res["conditioned"] else "INCONCLUSIVE"
    if np.any(res["reject"]):
        return "FAIL"
    if np.any(res["ungradable"]) or ("resolved" in res and not np.all(res["resolved"])):
        return "INCONCLUSIVE"
    return "PASS"


# ------------------------------------------------------------------------------- section 6, controls 1 and 6

USED_ROLES = {"BAND": 254, "CAL-CLOSURE": 220, "CAL-DESCRIPTIVE": 2, "HELDOUT-NULL": 454, "HELDOUT-TOY": 1200}


def read_inputs(text: str) -> list[dict]:
    """INPUTS.tsv as rows (tab-separated, one header line)."""
    lines = [ln for ln in text.splitlines() if ln.strip()]
    head = lines[0].split("\t")
    rows = [dict(zip(head, ln.split("\t"))) for ln in lines[1:]]
    if any(len(r) != len(head) for r in rows):
        raise Refusal("INPUTS.tsv has a row of the wrong width")
    return rows


def inputs_check(rows: list[dict], found: dict[str, tuple[str, int]], expected=USED_ROLES) -> dict:
    """Control 1: every used row's file is found once with its sha256 and bytes; the counts per role are §3.2's; no
    file is missing, repeated or unlisted. ``found`` maps a file name to the (sha256, bytes) measured on it."""
    used = [r for r in rows if r["role"] in expected]
    names = [r["file_name"] for r in used]
    counts = {k: sum(r["role"] == k for r in used) for k in expected}
    bad = []
    if counts != dict(expected):
        bad.append(f"counts per role {counts} != {dict(expected)}")
    if len(set(names)) != len(names):
        bad.append("a file name is listed twice")
    missing = sorted(set(names) - set(found))
    unlisted = sorted(set(found) - set(names))
    if missing:
        bad.append(f"{len(missing)} listed files not found, e.g. {missing[:3]}")
    if unlisted:
        bad.append(f"{len(unlisted)} found files not listed, e.g. {unlisted[:3]}")
    for r in used:
        got = found.get(r["file_name"])
        if got is not None and (got[0] != r["sha256"] or int(got[1]) != int(r["bytes"])):
            bad.append(f"{r['file_name']}: sha256 or bytes differ")
    if bad:
        raise Refusal("control 1: " + "; ".join(bad[:10]))
    return {"pass": True, "counts": counts}


def signs_check(tested: np.ndarray, F: np.ndarray, Xhat: np.ndarray, T: np.ndarray, Ux0: np.ndarray,
                UTP: np.ndarray, period_mean: float) -> dict:
    """Control 6, before any residual: in every tested bin F_m > 0, X-hat_T,m > 0, T_i,m > 0 (each row of T a truth),
    all finite; C_model's U x_0 > 0 and C_PL,5D's U T_P > 0 with a positive weighted period mean (section 4.5)."""
    m = np.asarray(tested, bool)
    checks = {"F": np.asarray(F, float)[..., m], "Xhat": np.asarray(Xhat, float)[..., m],
              "T": np.asarray(T, float)[..., m], "Ux0": np.asarray(Ux0, float)[..., m],
              "UTP": np.asarray(UTP, float)[..., m]}
    bad = [k for k, v in checks.items() if not (np.all(np.isfinite(v)) and np.all(v > 0))]
    if not (math.isfinite(period_mean) and period_mean > 0):
        bad.append("period_mean")
    if bad:
        raise Refusal(f"control 6: not finite and positive in a tested bin: {bad}")
    return {"pass": True, "tested": int(m.sum())}


# ------------------------------------------------------------------------------------- section 6, control 2

H2_DEFINITION = Path(__file__).resolve().parent / "pv-ladder" / "readouts" / "h2_definition.json"


def fine_map_digest(c16_fine_map: np.ndarray) -> str:
    """The 16-cell fine map's digest as pinned: sha256 of its int32 little-endian bytes."""
    return hashlib.sha256(np.ascontiguousarray(c16_fine_map, dtype="<i4").tobytes()).hexdigest()


def maps_check(c16_fine_map: np.ndarray, bs: dict[str, Binning], pinned: str | None = None) -> dict:
    """Control 2: the fine map's pinned digest; every binning a partition of its grid's Omega; on the fine grid each
    binning's rows summed equal the 16-cell map's row sum (vol_f inside Omega, 0 outside), and on the union grid the
    same with Omega_u; each union bin inside Omega_u has its parent fine bin inside Omega, and each parent's daughters'
    volumes sum to its volume."""
    if pinned is None:
        pinned = json.loads(H2_DEFINITION.read_text())["fine_map_sha256_int32le"]
    bad = []
    if fine_map_digest(c16_fine_map) != pinned:
        bad.append("the 16-cell fine map's digest is not the pinned one")
    grids = {"fine": (FINE, omega_mask(FINE)), "union": (UNION, omega_mask(UNION))}
    for name, b in bs.items():
        edges, om = grids[b.grid]
        vol = volume(edges)
        if b.index.shape != om.shape or not np.array_equal(b.index >= 0, om) or np.any(b.index >= b.n_bins):
            bad.append(f"{name}: not a partition of its grid's Omega")
            continue
        cols = b.matrix(vol).sum(axis=0)
        if not np.array_equal(cols, np.where(om, vol, 0.0)):
            bad.append(f"{name}: its rows do not sum to vol inside Omega and 0 outside")
    fom, uom = grids["fine"][1], grids["union"][1]
    parent = union_to_fine()
    if np.any(~fom[parent[uom]]):
        bad.append("a union bin inside Omega_u has its parent outside Omega")
    vf = volume(FINE)
    summed = np.bincount(parent, weights=volume(UNION), minlength=vf.size)
    if not np.allclose(summed, vf, rtol=1e-12, atol=0.0):
        bad.append("the union daughters' volumes do not sum to their parent's")
    if bad:
        raise Refusal("control 2: " + "; ".join(bad))
    return {"pass": True, "fine_map_sha256": pinned, "binnings": sorted(bs)}
