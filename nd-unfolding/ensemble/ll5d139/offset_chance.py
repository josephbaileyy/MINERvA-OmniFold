"""How often a right uncertainty gives a low or a high count when one of its terms doesn't vary from experiment to experiment.

The coverage tests draw the starting-shape term (C_model) anew for every made-up error. In the 300 pseudo-experiments at one tune the truth is the same, so what
this term stands for is one fixed offset. Here the offset is drawn once per set of 300. The mean expected count stays the same; the spread of the count grows.

MEASURES: arithmetic on the arrays handed in. No limit, count or verdict changes. CANNOT AUTHORIZE: opening a file, a run, or a sentence in the note.
"""
from __future__ import annotations

import math

import numpy as np

N_PSEUDO, P0 = 300, math.erf(1 / math.sqrt(2))
N_ERRORS, N_OFFSETS, N_SETS = 200_000, 12_000, 4_000
#: a single bin's offset is one normal number: this grid is integrated over, out to 12 standard deviations
GRID = np.linspace(-12, 12, 2401)
WEIGHT = np.exp(-GRID ** 2 / 2) / np.exp(-GRID ** 2 / 2).sum()
#: the joint offset is drawn from three normal laws of different widths and weighted back, so that rare large offsets are seen
WIDTHS = (1.0, 2.0, 4.0)
CONTROL_WIDTH = 5.0


def need(ok, why: str) -> None:
    if not ok:
        raise SystemExit(f"STOP: {why}")


def below(k, p) -> np.ndarray:
    """P(Bin(300, p) <= k) for an array of p."""
    p, k = np.asarray(p, float), int(k)
    if k < 0:
        return np.zeros(p.shape)
    if k >= N_PSEUDO:
        return np.ones(p.shape)
    i = np.arange(k + 1)
    c = np.array([math.lgamma(N_PSEUDO + 1) - math.lgamma(j + 1) - math.lgamma(N_PSEUDO - j + 1) for j in i])
    q = np.clip(p, 1e-300, 1 - 1e-16)[..., None]
    return np.minimum(np.exp(c + i * np.log(q) + (N_PSEUDO - i) * np.log1p(-q)).sum(axis=-1), 1.0)


def offset_chance(laws, gauss, vectors, C, simulate, seed: int, low, high=None, counts=None, joint_cut=None, low_joint=None, joint_count=None,
                  n_errors: int = N_ERRORS, n_offsets: int = N_OFFSETS, n_sets: int = N_SETS, n_joint: int = 40_000) -> dict:
    """``laws`` and ``gauss``: what the made-up errors are drawn from (gauss holds the fixed term too); ``vectors``: one row per part of the fixed term, whose
    outer products add up to it (for C_model: (ratio to Tune v1 - 1) times X_T, one row for each of the three generators); ``C``: the covariance that is tested;
    ``simulate``: fd_1b_null.simulate. ``low`` / ``high``: per bin, the largest count called low / the smallest called high. ``counts``: the real counts.
    ``joint_cut``: the chi2 boundary of the joint region (without it, no joint numbers).

    Single bins: an integral over the offset. Joint region: weighted draws, with a standard error beside each chance ("se"); a chance is given as "below" where
    the value is less than three standard errors. One generator: errors, the sets' offsets and rows, then the joint offsets."""
    C, gauss, d = np.asarray(C, float), np.asarray(gauss, float), np.atleast_2d(np.asarray(vectors, float))
    k = len(C)
    need(d.shape[1] == k and len(low) == k and np.isfinite(d).all(), "the fixed term has another number of bins")
    s = np.sqrt(np.diag(C))
    rest = gauss - d.T @ d
    unit = rest / np.outer(s, s)
    need(np.linalg.eigvalsh(unit)[0] >= -1e-10 * np.abs(np.linalg.eigvalsh(gauss / np.outer(s, s))).max(), "the fixed term isn't part of the Gaussian block")
    rng = np.random.default_rng(seed)
    E = simulate(laws, rest, n_errors, rng) / s
    order, width = np.sort(E, axis=0), np.sqrt((d ** 2).sum(axis=0)) / s
    inside = lambda b, i: (np.searchsorted(order[:, i], 1 - b, side="right") - np.searchsorted(order[:, i], -1 - b, side="left")) / n_errors  # noqa: E731
    p = np.stack([inside(GRID * width[i], i) for i in range(k)], axis=1)              # offset x bin: the share covered
    mean = WEIGHT @ p
    up = (lambda m, x: 1 - below(int(m) - 1, x))
    out = {"seed": seed, "errors": n_errors, "offsets": n_offsets, "share_of_variance": ((d ** 2).sum(axis=0) / s ** 2).tolist(), "covered_on_average": mean.tolist(),
           "low_fixed": [float(WEIGHT @ below(low[i], p[:, i])) for i in range(k)], "low_anew": [float(below(low[i], mean[i])) for i in range(k)]}
    if high is not None:
        out["high_fixed"] = [float(WEIGHT @ up(high[i], p[:, i])) for i in range(k)]
        out["high_anew"] = [float(up(high[i], mean[i])) for i in range(k)]
    if counts is not None:
        out["this_low_fixed"] = [float(WEIGHT @ below(counts[i], p[:, i])) for i in range(k)]
        out["this_high_fixed"] = [float(WEIGHT @ up(counts[i], p[:, i])) for i in range(k)]
    # how many bins of a set are low or high: here the bins of one experiment stay together
    nl, nh, B = np.zeros(n_sets, int), np.zeros(n_sets, int), rng.standard_normal((n_sets, len(d))) @ d / s
    for j in range(n_sets):
        c = (np.abs(E[rng.integers(n_errors, size=N_PSEUDO)] + B[j]) <= 1).sum(axis=0)
        nl[j] = (c <= np.asarray(low)).sum()
        nh[j] = (c >= np.asarray(high)).sum() if high is not None else 0
    spread = lambda n: {"mean": float(n.mean()), "p5": float(np.quantile(n, .05)), "median": float(np.median(n)), "p95": float(np.quantile(n, .95))}  # noqa: E731
    out["bins_low_in_a_set"] = spread(nl)
    if high is not None:
        out["bins_high_in_a_set"] = spread(nh)
    if joint_cut is not None:
        m, z = len(d), rng.standard_normal((n_offsets, len(d))) * np.resize(WIDTHS, n_offsets)[:, None]
        z2 = (z ** 2).sum(axis=1)
        w = np.exp(-z2 / 2) / np.mean([np.exp(-z2 / 2 / v ** 2) / v ** m for v in WIDTHS], axis=0)
        L = np.linalg.cholesky(C / np.outer(s, s))
        Y, S = np.linalg.solve(L, E[:n_joint].T).T, np.linalg.solve(L, (z @ d / s).T).T
        y2, q = (Y ** 2).sum(axis=1), np.empty(n_offsets)
        for a in range(0, n_offsets, 200):
            x = S[a:a + 200]
            q[a:a + 200] = (y2[:, None] + 2 * Y @ x.T + (x ** 2).sum(axis=1) <= joint_cut).mean(axis=0)

        def average(y):
            """The weighted mean, its standard error, and whether the draws resolve it."""
            v, se = float((w * y).sum() / w.sum()), float(np.std(w * (y - (w * y).sum() / w.sum()), ddof=1) / math.sqrt(n_offsets) / w.mean())
            return {"value": v, "se": se} if 3 * se < v else {"below": v + 3 * se}

        mid = average(q)["value"]
        out["joint"] = {"covered_on_average": mid, "offset_chi2_on_average": average((S ** 2).sum(axis=1))["value"]}
        if low_joint is not None:
            out["joint"] |= {"low_fixed": average(below(low_joint, q)), "low_anew": float(below(low_joint, mid))}
        if joint_count is not None:
            out["joint"] |= {"this_low_fixed": average(below(joint_count, q)), "this_low_anew": float(below(joint_count, mid)), "this_high_fixed": average(up(joint_count, q))}
    return out


def control_anew(shares, committed, n_errors: int, n_committed: int) -> float:
    """With the term drawn anew, the committed shares come back within the scatter of both sets of draws. Returns the largest difference in standard errors;
    more than five stops. ``committed``: the committed expected share of the same bins and the same covariance (before three standard errors are taken off)."""
    a, b = np.atleast_1d(np.asarray(shares, float)), np.atleast_1d(np.asarray(committed, float))
    need(a.shape == b.shape and np.isfinite(b).all(), "the committed shares are of other bins")
    se = np.sqrt(np.clip(b * (1 - b), 1e-12, None) * (1 / n_errors + 1 / n_committed))
    worst = float(np.max(np.abs(a - b) / se))
    need(worst <= CONTROL_WIDTH, f"control: with the term drawn anew, a committed share is missed by {worst:.1f} standard errors")
    return worst
