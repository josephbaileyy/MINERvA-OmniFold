"""V2-COVCMP, the projection half: the arithmetic of DECLARATION V2-COVCMP (sha256 18dce403..., bound at 234dada4).

Is the projected 2D result less accurate than the separate 2D result? From 300 pseudo-experiments per held-out tune: the projection's bias, spread
and coverage per muon bin, its covariance rebuilt at the tune (V2-F2D section 4.4), and the declared decision rules.

Every function takes arrays that are already read. The same functions run on LL5D's sixteen cells (control 2) and on the muon bins, because each
one works on projected values and never sees a grid. The bias, its standard error and the spread come from the 2D half's covcmp_stats.py.

The hadronic range is whole: the four unreported boxes are included, unlike V2-F2D's own maps.

MEASURES: arithmetic on the arrays handed in. CANNOT AUTHORIZE: opening a file, a run, a change to an error bar, or a sentence in the paper.
"""
from __future__ import annotations

import hashlib
import importlib.util
import math
import sys
from pathlib import Path

import numpy as np

_ND = Path(__file__).resolve().parent
REPO = _ND.parent
for _p in (_ND, _ND / "ensemble"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))
import ensemble_common as common  # noqa: E402
import fd_1b_null as null  # noqa: E402
import s1_assemble as s1  # noqa: E402
import s5p_stage1_inspect as grid  # noqa: E402

DECLARATION = "docs/orchestration/state/v2-20261130/v2-covcmp-20261222/DECLARATION.md"
DECLARATION_SHA256 = "18dce403153c277ae6c4a68be0b5dd8fd7c22cef8d8e75e817fcf950fd15acef"
STATS = "docs/orchestration/state/v2-20261130/v2-covcmp-20261222/half2d/covcmp_stats.py"
STATS_SHA256 = "481aea0ebefa6e17894eb6d9423146ab10a897f8bc814090d5417696cf36a71d"

TUNES = ("g18", "ar23")
EDGE_SETS = ("own", "published")
SEEDS = {("g18", "own"): 4_850_110, ("g18", "published"): 4_850_120, ("ar23", "own"): 4_850_210, ("ar23", "published"): 4_850_220}      # section 4a
N_PSEUDO, N_REPORTED, N_JUDGED, N_SHARED = 300, 205, 198, 109
FINE = [np.asarray(grid.FINE[a], float) for a in grid.AXES]
UNION = common.union_edges(FINE)
SHAPE = tuple(e.size - 1 for e in UNION)
VOLUME = common.volume(UNION).ravel()
PUBLISHED_PT = np.array([0, 0.075, 0.15, 0.25, 0.325, 0.4, 0.475, 0.55, 0.7, 0.85, 1, 1.25, 1.5, 2.5, 4.5])
PT = {"own": FINE[0], "published": PUBLISHED_PT}
MUON = (FINE[0].size - 1, FINE[1].size - 1)
#: section 2: bins with more than 1% of events without a defined q3 or W, as (pT row, p-parallel column). Rules (a) and (b) don't judge them
NOT_JUDGED = tuple([(0, c) for c in (12, 13, 14, 15)] + [(1, c) for c in (13, 14, 15)])
SIGMA_SHARE, COMBINED_ERRORS = 0.25, 3.0                                     # rule (a)
ALPHA_BINS, ALPHA_JOINT = 0.025 / N_JUDGED, 0.025                            # rules (b) and (c)
ONE_FIFTH = 39                                                               # section 5: "more than 39 of the 198"
SPARE_REPLICAS, FULL_RANK, EIG_RATIO = 30, 1e-12, 1e-10                      # V2-F2D section 4.3's conditioning rule
CONTROL5_SEED = 20261222


class Stop(Exception):
    """A declared STOP: nothing after it is computed."""


def need(ok, why: str) -> None:
    if not ok:
        raise Stop(why)


def shared_stats():
    """The 2D half's covcmp_stats.py, run from the bytes that match its pin."""
    raw = (REPO / STATS).read_bytes()
    need(hashlib.sha256(raw).hexdigest() == STATS_SHA256, "covcmp_stats.py is not the file the 2D half ran with")
    module = importlib.util.module_from_spec(importlib.util.spec_from_loader("covcmp_stats", loader=None))
    exec(compile(raw, STATS, "exec"), module.__dict__)  # noqa: S102
    return module


# -------------------------------------------------------------------------------------------------------- the bins

def reported_cells(mask) -> np.ndarray:
    """The 205 reported positions, as flat (pT row, p-parallel column) indices. They are the same on both edge sets."""
    mask = np.asarray(mask, bool)
    need(mask.shape == MUON and mask.sum() == N_REPORTED, "the reported bins are not 205 of 14 x 16")
    need(all(mask[r, c] for r, c in NOT_JUDGED), "a bin that section 2 names is not reported")
    return np.flatnonzero(mask.ravel())


def judged(cells) -> np.ndarray:
    out = ~np.isin(np.asarray(cells), [r * MUON[1] + c for r, c in NOT_JUDGED])
    need(out.sum() == N_JUDGED, "the judged bins are not 198")
    return out


def same_edges(cells) -> np.ndarray:
    """The reported bins whose two pT edges are the same in both edge sets."""
    row = np.asarray(cells) // MUON[1]
    same = (PT["own"][:-1] == PT["published"][:-1]) & (PT["own"][1:] == PT["published"][1:])
    out = same[row]
    need(out.sum() == N_SHARED, "the bins with the same edges are not 109")
    return out


def _rows(edges: str) -> np.ndarray:
    """The pT row of each union pT bin."""
    lo, hi, e = UNION[0][:-1], UNION[0][1:], PT[edges]
    row = np.searchsorted(e, lo, side="right") - 1
    need(np.all(lo >= e[row]) and np.all(hi <= e[row + 1]), "a union pT bin crosses an edge")
    return row


def project(union, edges: str, cells) -> np.ndarray:
    """A union density summed over E_avail, q3 and W in each reported bin."""
    u = np.asarray(union, float)
    need(u.size == VOLUME.size and np.isfinite(u).all(), "not a finite union histogram")
    by_pt = (u.ravel() * VOLUME).reshape(SHAPE).sum(axis=(2, 3, 4))
    out = np.zeros(MUON)
    np.add.at(out, _rows(edges), by_pt)
    return out.ravel()[np.asarray(cells)]


def resum(union, fine, tol: float = 1e-12) -> float:
    """Control 3: the union histogram summed back to the fine grid against the product's own fine histogram, relative to the fine bin. A fine bin
    that is empty must be empty in both."""
    f = np.asarray(fine, float).ravel() * common.volume(FINE).ravel()
    parent = common.union_to_fine_pt(UNION, FINE)
    back = np.zeros((MUON[0], *SHAPE[1:]))
    np.add.at(back, parent, (np.asarray(union, float).ravel() * VOLUME).reshape(SHAPE))
    diff = np.abs(back.ravel() - f)
    need(np.isfinite(diff).all() and not diff[f == 0].any(), "control 3: a histogram is not finite, or holds content where the other has none")
    worst = float(np.max(diff[f != 0] / np.abs(f[f != 0]), initial=0.0))
    need(worst <= tol, f"control 3: a union histogram misses its fine histogram by {worst:.2g}")
    return worst


# --------------------------------------------------------------------------------------- the covariance at a tune

def model_fraction(tune_v1, varied: dict) -> np.ndarray:
    """C_model as a fraction: the sum over the three generators of (ratio to Tune v1 - 1) times itself."""
    ref = np.asarray(tune_v1, float)
    need((ref > 0).all() and len(varied) == 3, "C_model needs a positive Tune v1 and three other generators")
    return sum(np.outer(d, d) for d in (np.asarray(v, float) / ref - 1 for v in varied.values()))


def lateral_signs(v16: dict, delta16: dict, tol: float = 1e-10) -> dict:
    """The sign that takes endpoint 1 minus endpoint 0 to LL5D's own lateral vector on the sixteen cells. None if LL5D's vector is zero."""
    out = {}
    for b in s1.LATERAL_BANDS:
        v, d = np.asarray(v16[b], float), np.asarray(delta16[b], float) / 2
        if not v.any():
            need(not d.any(), f"{b}: LL5D's lateral vector is zero, but the endpoints differ")
            out[b] = None
            continue
        fits = [e for e in (1, -1) if np.abs(e * d - v).max() <= tol * np.abs(v).max()]
        need(len(fits) == 1, f"{b}: no sign takes the endpoints to LL5D's lateral vector")
        out[b] = fits[0]
    return out


def s1_lateral_vectors(blocks16: dict) -> dict:
    """LL5D's v (ll5d_b.remade): the column of S1's rank-one block at its largest diagonal entry, over that entry's root."""
    out = {}
    for b in s1.LATERAL_BANDS:
        B = np.asarray(blocks16[b], float)
        k = int(np.argmax(np.diag(B)))
        out[b] = B[:, k] / math.sqrt(B[k, k]) if B[k, k] > 0 else np.zeros(len(B))
    return out


def rebuild(X_T, seed45, bands: dict, w_flux, replicas, data_central, lateral: dict, fraction, n_stat: int) -> dict:
    """The covariance at one tune, in the reading that keeps every detector term ("all").

    ``bands`` holds each band's universes (universes x bins), ``lateral`` each lateral band's signed half-difference on data, ``fraction`` C_model as
    a fraction. The blocks come back in LL5D's order, with the draw laws and the Gaussian part that the coverage targets use."""
    X_T, F = np.asarray(X_T, float), np.asarray(data_central, float)
    need(np.array_equal(X_T, np.asarray(seed45, float)), "estimator seeds 42 and 45 differ at this tune")
    need((X_T > 0).all() and (F > 0).all(), "a bin's central value is not positive")
    need(set(bands) == set(s1.EXPECT) and set(lateral) == set(s1.LATERAL_BANDS), "the bands are not the declared ones")
    blocks, laws = {}, []
    for b, n in s1.EXPECT.items():
        X = np.asarray(bands[b], float)
        need(X.shape == (n, X_T.size) and np.isfinite(X).all(), f"{b}: not {n} finite universes")
        w = np.asarray(w_flux, float) if b == s1.FLUX else np.ones(n)
        need(w.shape == (n,) and (w >= 0).all() and w.sum() > 0, f"{b}: wrong universe weights")
        law = null.Discrete.centred(X, w / w.sum())
        blocks[f"band:{b}"] = law.cov()
        laws.append(law)
    R = np.asarray(replicas, float)
    need(R.shape == (n_stat, X_T.size) and np.isfinite(R).all(), f"not {n_stat} finite statistical replicas")
    blocks["stat"] = np.cov(R, rowvar=False, ddof=1)
    shifts = {}
    for b in s1.LATERAL_BANDS:
        shifts[b] = np.asarray(lateral[b], float) * X_T / F
        blocks[f"lat:{b}"] = np.outer(shifts[b], shifts[b])
        laws.append(null.Discrete.two_point(2 * shifts[b]))
    blocks["normalization"] = s1.NORM_FRACTION ** 2 * np.outer(X_T, X_T)
    blocks["model"] = np.asarray(fraction, float) * np.outer(X_T, X_T)
    C = sum(blocks.values())
    need(np.isfinite(C).all() and (np.diag(C) > 0).all(), "the rebuilt covariance has a bad diagonal")
    gauss = blocks["stat"] + blocks["normalization"] + blocks["model"]
    return {"X_T": X_T, "blocks": blocks, "C": C, "laws": laws, "gauss": gauss, "shifts": shifts, "n_stat": n_stat}


def after_the_steps(X_raw, draws: list[dict], shifts: dict) -> np.ndarray:
    """The unfolded values after the two scoring steps: the lateral shifts, then the 1.4% normalization, from each one's recorded draws."""
    X = np.array(X_raw, float)
    need(len(draws) == len(X), "not one draw per pseudo-experiment")
    for i, d in enumerate(draws):
        s, z = d["lateral_s"], float(d["normalization_z"])
        need(set(s) == set(s1.LATERAL_BANDS) and all(abs(v) == 1 for v in s.values()) and math.isfinite(z), "a recorded draw is not one sign per lateral band and a number")
        X[i] = (X[i] + sum(s[b] * shifts[b] for b in s1.LATERAL_BANDS)) * (1 + s1.NORM_FRACTION * z)
    return X


# ------------------------------------------------------------------------------------------------------- coverage

def conditioning(C, n_stat: int) -> dict:
    """V2-F2D section 4.3: whether a joint coverage may be computed. All three conditions must hold."""
    k, lam = len(C), np.linalg.eigvalsh(C)
    s = np.sqrt(np.diag(C))
    cor = np.linalg.eigvalsh(C / np.outer(s, s))
    out = {"spare_replicas": n_stat - k - 2, "rank": int((lam > FULL_RANK * lam[-1]).sum()), "bins": k, "correlation_eigenvalue_ratio": float(cor[0] / cor[-1])}
    out["holds"] = bool(out["spare_replicas"] >= SPARE_REPLICAS and out["rank"] == k and out["correlation_eigenvalue_ratio"] >= EIG_RATIO)
    return out


def targets(at: dict, seed: int, joint: bool, n_mc: int = null.N_MC) -> dict:
    """The additive model's probability that a bin's error is within one sigma, and that chi2 is inside the 68.27% region, less three Monte Carlo
    standard errors. One generator per tune and edge set; the same vectors serve both."""
    C, laws, gauss = at["C"], at["laws"], at["gauss"]
    null.check_matched(laws, gauss, C)
    sigma, k = np.sqrt(np.diag(C)), len(C)
    if joint:
        lam, V = np.linalg.eigh(C)
        W, cut = V / np.sqrt(lam), null.chi2_ppf(null.P0, k)
    rng, inside, both, done = np.random.default_rng(seed), np.zeros(k), 0, 0
    while done < n_mc:
        m = min(null.CHUNK, n_mc - done)
        E = null.simulate(laws, gauss, m, rng)
        inside += (np.abs(E) <= sigma).sum(axis=0)
        if joint:
            both += int((((E @ W) ** 2).sum(axis=1) <= cut).sum())
        done += m
    lower = lambda p: np.clip(p - null.SE_MARGIN * np.sqrt(p * (1 - p) / n_mc), 0, 1)  # noqa: E731
    p = inside / n_mc
    return {"seed": seed, "vectors": n_mc, "bins": p, "bins_used": lower(p), "joint": both / n_mc if joint else None,
            "joint_used": float(lower(both / n_mc)) if joint else None}


def counts(E, C, joint: bool) -> dict:
    """The covered pseudo-experiments per bin, |X - T| <= sigma, and those inside the joint 68.27% region."""
    E, sigma = np.asarray(E, float), np.sqrt(np.diag(C))
    out = {"bins": (np.abs(E) <= sigma).sum(axis=0), "joint": None}
    if joint:
        out["joint"] = int(((E * np.linalg.solve(C, E.T).T).sum(axis=1) <= null.chi2_ppf(null.P0, len(C))).sum())
    return out


# ----------------------------------------------------------------------------------------------------- the rules

def rule_a(b5: dict, se5: dict, b2: dict, se2: dict, sigma: dict, may_judge) -> np.ndarray:
    """+1 where the projection is less accurate, -1 where it is more accurate, 0 where no difference is seen; never decided outside ``may_judge``.

    Every argument but the last is per tune. ``sigma`` is the projection's uncertainty relative to the truth. Both tunes must agree."""
    votes = []
    for t in TUNES:
        d = np.abs(b5[t]) - np.abs(b2[t])
        bar = np.maximum(SIGMA_SHARE * sigma[t], COMBINED_ERRORS * np.hypot(se5[t], se2[t]))
        need(np.isfinite(d).all() and np.isfinite(bar).all(), f"{t}: a number that rule (a) needs is not finite")
        votes.append(np.where(d > bar, 1, np.where(-d > bar, -1, 0)))
    return np.where((votes[0] == votes[1]) & np.asarray(may_judge, bool), votes[0], 0)


def low_probability(count, target) -> float:
    return null.binom_cdf(int(count), N_PSEUDO, float(target))


def rule_b(count: dict, target: dict, may_judge) -> np.ndarray:
    """The judged bins whose coverage is low at either tune."""
    low = np.zeros(len(may_judge), bool)
    for t in TUNES:
        low |= np.array([low_probability(c, p) < ALPHA_BINS for c, p in zip(count[t], target[t])])
    return low & np.asarray(may_judge, bool)


def rule_c(count: dict, target: dict) -> str:
    if any(count[t] is None for t in TUNES):
        return "not evaluated"
    return "low" if any(low_probability(count[t], target[t]) < ALPHA_JOINT for t in TUNES) else "not low"


def control4(own: dict, published: dict, cells) -> dict:
    """Control 4: in the bins with the same edges the two binnings give the same X and T (1e-12) and the same sigma (1e-9)."""
    same, out = same_edges(cells), {}
    for k, tol in (("X", 1e-12), ("T", 1e-12), ("sigma", 1e-9)):
        a, b = np.asarray(own[k], float)[..., same], np.asarray(published[k], float)[..., same]
        out[k] = float(np.max(np.abs(a - b) / np.abs(a)))
        need(out[k] <= tol, f"control 4: {k} differs between the two binnings by {out[k]:.2g}")
    return out


def control5(may_judge) -> list[int]:
    """Control 5: a made-up set whose projection is biased by one sigma in ten judged bins, and the separate result by nothing. Rule (a) must name
    those ten as less accurate, and no other bin."""
    st, rng, may_judge = shared_stats(), np.random.default_rng(CONTROL5_SEED), np.asarray(may_judge, bool)
    ten = np.sort(rng.choice(np.flatnonzero(may_judge), 10, replace=False))
    k, sigma = may_judge.size, 0.05
    shift = np.zeros(k)
    shift[ten] = sigma
    got = {"b5": {}, "se5": {}, "b2": {}, "se2": {}}
    for t in TUNES:
        for name, s in (("5", shift), ("2", np.zeros(k))):
            T = 1 + 0.05 * rng.normal(size=(N_PSEUDO, k))
            got["b" + name][t], got["se" + name][t] = st.bias(T * (1 + s) + sigma * rng.normal(size=T.shape), T)
    found = rule_a(got["b5"], got["se5"], got["b2"], got["se2"], {t: np.full(k, sigma) for t in TUNES}, may_judge)
    need(np.array_equal(np.flatnonzero(found), ten) and (found[ten] == 1).all(), "control 5: rule (a) does not find exactly the ten biased bins")
    return ten.tolist()


def reading(a, low, joint: str, difference: dict, fraction: dict) -> dict:
    """Section 5's outcomes as facts. The sentences are written by hand from the committed output."""
    less, more, low = np.flatnonzero(a == 1), np.flatnonzero(a == -1), np.flatnonzero(low)
    largest = lambda at: max((float(np.abs(difference[t][at]).max()) for t in TUNES), default=None) if at.size else None  # noqa: E731
    return {"less_accurate": less.tolist(), "largest_difference_less": largest(less), "more_accurate": more.tolist(), "largest_difference_more": largest(more),
            "more_than_one_fifth": bool(less.size > ONE_FIFTH), "low_coverage": low.tolist(),
            "lowest_fraction": min(float(fraction[t][low].min()) for t in TUNES) if low.size else None, "joint_coverage": joint}
