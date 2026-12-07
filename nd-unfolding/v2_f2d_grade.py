#!/usr/bin/env python3
"""V2-F2D grading core: binning maps and the declared statistics (DECLARATION.md rev 3, sections 2 and 4).

The declaration is docs/orchestration/state/measurement-paper/5d-community-20261024/v2-fine2d-closure-20261207/.
This module holds pure functions only: the eight binnings' maps on the fine and union grids, per-cell and joint
closure, the simulated coverage reference with a re-estimated stat block, per-cell and joint coverage, the family
list, and the verdict rule. File reading, the controls of section 6 and the run driver come in later commits.

MEASURES: arithmetic on arrays it is given. CANNOT AUTHORIZE: a run, a verdict on real files before the declaration
is bound, or any wording.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np
from scipy import stats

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
N_OUTER = 1000             # re-estimates of the stat block
N_INNER = 2000             # error vectors per re-estimate
SUPPORT_MIN = s1.SUPPORT_MIN

# the unreported boxes: pT < 0.7, q3 >= 2.0, W < 1.8 (h2_definition.json, unreported_boxes 2, 6, 10, 14)
OMEGA_CUT = {"pt": 0.7, "q3": 2.0, "W": 1.8}

BINNINGS = ("C16", "M224", "M224-pub", "P-pT", "P-pz", "P-Eav", "P-q3", "P-W")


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
    """The eight binnings of section 2.4. ``c16_fine_map`` is s1_assemble.fine_map's checked output."""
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
    uidx = axis_indices(UNION)
    uom = omega_mask(UNION)
    pub_of_union = regroup(UNION_PT, PUB_PT)
    out["M224-pub"] = Binning("M224-pub", "union", np.where(uom, pub_of_union[uidx[0]] * npz + uidx[1], -1),
                              (len(PUB_PT) - 1) * npz)
    return out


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
    resolved = gradable & (delta <= np.asarray(rho, float))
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


def _draw(laws, gauss_rest: np.ndarray, L_stat: np.ndarray, n: int, rng: np.random.Generator) -> np.ndarray:
    dim = gauss_rest.shape[0]
    E = rng.multivariate_normal(np.zeros(dim), gauss_rest, size=n, method="eigh") if np.any(gauss_rest) \
        else np.zeros((n, dim))
    E += rng.standard_normal((n, L_stat.shape[1])) @ L_stat.T
    for law in laws:
        E += law.values[rng.choice(law.probs.size, size=n, p=law.probs)]
    return E


def stat_factor(C_stat: np.ndarray) -> np.ndarray:
    """A K x r factor L with L L^T = C_stat (C_stat may be rank deficient)."""
    lam, V = np.linalg.eigh(C_stat)
    lam = np.clip(lam, 0.0, None)
    keep = lam > 0
    return V[:, keep] * np.sqrt(lam[keep])


def coverage_reference(laws, gauss_rest: np.ndarray, C_stat: np.ndarray, N: int, seed: np.random.SeedSequence,
                       joint: bool, n_outer: int = N_OUTER, n_inner: int = N_INNER) -> dict:
    """Sections 4.3-4.4: per-cell content p_m and joint content q with the stat block re-estimated from N vectors.

    C_T = sum of the laws' covariances + gauss_rest + C_stat. Each outer step draws N stat vectors, forms their
    sample covariance (ddof 1) as C_T*'s stat block, and grades n_inner error vectors drawn from the laws, gauss_rest
    and C_stat against sigma* and C_T*. Returns the contents and whether every C_T* met the conditioning rule.
    """
    from fd_1b_null import chi2_ppf  # noqa: PLC0415  (fd_1b_inv via fd_1b_null; kept lazy for import cost)
    C_rest = gauss_rest + sum((law.cov() for law in laws), np.zeros_like(gauss_rest))
    K = C_rest.shape[0]
    L = stat_factor(C_stat)
    cut = chi2_ppf(P0, K)
    outer, inner = seed.spawn(2)
    rng_o, rng_i = np.random.default_rng(outer), np.random.default_rng(inner)
    inside, jin, cond_ok, total = np.zeros(K), 0, True, 0
    for _ in range(n_outer):
        Y = rng_o.standard_normal((N, L.shape[1])) @ L.T
        Cs = np.cov(Y, rowvar=False, ddof=1).reshape(K, K)
        Ct = C_rest + Cs
        sig = np.sqrt(np.diag(Ct))
        E = _draw(laws, gauss_rest, L, n_inner, rng_i)
        inside += np.sum(np.abs(E) <= sig, axis=0)
        if joint:
            if corr_eig_ratio(Ct) < EIG_RATIO or not full_rank(Ct):
                cond_ok = False
            else:
                chi2 = np.sum(E * np.linalg.solve(Ct, E.T).T, axis=1)
                jin += int(np.sum(chi2 <= cut))
        total += n_inner
    return {"p_cell": inside / total, "q_joint": (jin / total) if joint else None, "all_conditioned": cond_ok,
            "chi2_cut": cut, "n": total}


def coverage_cells(E: np.ndarray, sigma: np.ndarray, p_ref: np.ndarray, alpha: float) -> dict:
    """Section 4.4: covered counts c_m (|e| <= sigma), one-sided binomial p of under-coverage, Holm."""
    E = np.asarray(E, float)
    n, K = E.shape
    sigma = np.asarray(sigma, float)
    gradable = np.isfinite(sigma) & (sigma > 0)
    c = np.sum(np.abs(E) <= np.where(gradable, sigma, np.inf), axis=0)
    p = np.where(gradable, stats.binom.cdf(c, n, np.asarray(p_ref, float)), 1.0)
    return {"c": c, "p": p, "reject": holm(p, alpha), "ungradable": ~gradable}


def coverage_joint(E: np.ndarray, C_T: np.ndarray, q_ref: float, alpha: float, N: int,
                   all_conditioned: bool) -> dict | None:
    """Section 4.3: joint coverage; None when the family does not exist (N - K - 2 < 30)."""
    E = np.asarray(E, float)
    n, K = E.shape
    if not coverage_joint_exists(N, K):
        return None
    ratio = corr_eig_ratio(C_T)
    if ratio < EIG_RATIO or not full_rank(C_T) or not all_conditioned:
        return {"conditioned": False, "eig_ratio": ratio, "reject": False}
    from fd_1b_null import chi2_ppf  # noqa: PLC0415
    chi2 = np.sum(E * np.linalg.solve(C_T, E.T).T, axis=1)
    cJ = int(np.sum(chi2 <= chi2_ppf(P0, K)))
    p = float(stats.binom.cdf(cJ, n, q_ref))
    return {"conditioned": True, "eig_ratio": ratio, "c": cJ, "p": p, "reject": p < alpha,
            "chi2_hartlap": chi2 * (N - K - 2) / (N - 1)}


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
N_TOYS = 300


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
