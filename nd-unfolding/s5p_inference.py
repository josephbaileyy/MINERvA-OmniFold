#!/usr/bin/env python3
"""s5p Stage 7: the joint-test statistics and their Monte Carlo calibration (library and evaluator).

Statistics on the joint reporting cells of one definition (the assembly's functionals minus the total and
the (E_avail,W) rows), for a fixed prediction mu of those cells and a FIXED weighting matrix V (declared at
Stage 3; calibration by simulation of the complete procedure makes the test valid whatever V is, so V only
sets the power):

* total (rate and shape): ``T = r' V^-1 r``, ``r = f - mu``;
* shape-only: ``f`` and ``mu`` are normalized to their sums over the cells; the normalized residual has the
  propagated covariance ``V_s = J V J'`` with ``J = (I - p 1') / sum f`` whose rank deficiency is exactly one
  (the known constraint), so the last cell is dropped and ``T_s = r_s' V_s^-1 r_s`` over the others (invariant
  to which cell is dropped); no pseudoinverse cutoff is used.

Calibration: ``p = (k + 1) / (B + 1)`` with ``k`` the number of null statistics >= the observed one, with the
exact Clopper-Pearson interval of the tail probability k / B; or the Besag-Clifford sequential rule (stop at
the h-th exceedance: p = h / n; otherwise (k + 1) / (n_max + 1)), which is valid for any stopping. Holm over a
declared family. Power: the fraction of alternative statistics above the null ensemble's (1 - alpha) quantile
defined by the same rank rule, with its exact interval.

MEASURES: test statistics, Monte Carlo p-values and power estimates. CANNOT AUTHORIZE: a rejection claim
outside the frozen family, precision tier and multiplicity rule; any statement about uncalibrated tails.
"""
from __future__ import annotations

import numpy as np
from scipy import stats


class NotFinite(ValueError):
    """A number that is not finite."""


def finite(x, what: str) -> np.ndarray:
    """x as floats, or a stop. A comparison with NaN is false, so an unchecked NaN in a null ensemble would count as "not beyond the data" and
    lower the p-value (outside read of JOINT-139, finding 5). The message names no value."""
    x = np.asarray(x, float)
    if not np.all(np.isfinite(x)):
        raise NotFinite(f"{what}: {int(np.sum(~np.isfinite(x)))} of {x.size} numbers are not finite")
    return x


def positive_definite(W: np.ndarray, what: str = "metric", exact: bool = True) -> None:
    """Stop unless W is finite, symmetric and positive definite. Cholesky alone reads one triangle, so it would pass a W that isn't symmetric.
    ``exact=False`` allows a rounding difference of 1e-9 of the two standard deviations: for the 135 MeV designs, whose V is not in the repository, so
    nobody could check here that it is symmetric to the last bit."""
    finite(W, what)
    d = np.sqrt(np.abs(np.diag(W)))
    if np.any(np.abs(W - W.T) > (0.0 if exact else 1e-9 * np.outer(d, d))):
        raise np.linalg.LinAlgError(f"{what}: not symmetric")
    np.linalg.cholesky(W)


def stat_total(f: np.ndarray, mu: np.ndarray, Vinv: np.ndarray) -> float:
    r = np.asarray(f, float) - np.asarray(mu, float)
    return float(r @ Vinv @ r)


def shape_parts(f: np.ndarray, V: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    f = np.asarray(f, float)
    s = f.sum()
    p = f / s
    J = (np.eye(f.size) - np.outer(p, np.ones(f.size))) / s
    return p, J @ V @ J.T


def stat_shape(f: np.ndarray, mu: np.ndarray, V: np.ndarray, drop: int = -1) -> float:
    finite([np.sum(f), np.sum(mu)], "sums over the cells")  # an infinite sum would turn finite numbers into zeros
    p, Vs = shape_parts(f, V)
    finite(p, "result over its sum"), finite(Vs, "covariance of the result over its sum")  # solve() may call such a matrix singular
    q = np.asarray(mu, float) / np.asarray(mu, float).sum()
    keep = np.ones(p.size, bool)
    keep[drop] = False
    r = (p - q)[keep]
    return float(r @ np.linalg.solve(Vs[np.ix_(keep, keep)], r))


def mc_pvalue(t_obs: float, t_null: np.ndarray, level: float = 0.95) -> dict:
    t_null = finite(t_null, "null statistics")
    finite(t_obs, "observed statistic")
    B = t_null.size
    k = int(np.sum(t_null >= t_obs))
    a = 1 - level
    lo = 0.0 if k == 0 else float(stats.beta.ppf(a / 2, k, B - k + 1))
    hi = 1.0 if k == B else float(stats.beta.ppf(1 - a / 2, k + 1, B - k))
    return {"p": (k + 1) / (B + 1), "k": k, "B": B, "tail_interval": [lo, hi], "level": level}


def besag_clifford(t_obs: float, t_null_stream, h: int, n_max: int) -> dict:
    """Sequential Monte Carlo p-value: draw nulls in the given order; stop at the h-th exceedance."""
    k = 0
    n = 0
    for t in t_null_stream:
        n += 1
        finite([t, t_obs], "statistics")
        if t >= t_obs:
            k += 1
            if k == h:
                return {"p": h / n, "stopped_at": n, "exceedances": k, "rule": "h-th exceedance"}
        if n == n_max:
            break
    return {"p": (k + 1) / (n_max + 1), "stopped_at": n, "exceedances": k, "rule": "n_max reached"}


def cp_interval(k: int, B: int, level: float) -> tuple[float, float]:
    a = 1 - level
    lo = 0.0 if k == 0 else float(stats.beta.ppf(a / 2, k, B - k + 1))
    hi = 1.0 if k == B else float(stats.beta.ppf(1 - a / 2, k + 1, B - k))
    return lo, hi


def holm_thresholds(alpha: float, m: int) -> list[float]:
    """Every level a Holm step can compare a raw p-value with: alpha / j, j = 1..m."""
    return sorted(alpha / j for j in range(1, m + 1))


def sequential_decision(k: int, B: int, thresholds: list[float], look_level: float = 0.995) -> dict:
    """The frozen batch-sequential stopping rule of a calibration ensemble (s5p amendment 7 candidate).

    With k exceedances in B null draws, stop only when the exact Clopper-Pearson interval of the tail
    probability at ``look_level`` (Bonferroni over at most ten looks: 0.995) (a) contains no decision threshold
    (every Holm, 0.05 and 0.01 comparison is determined) and (b) meets the T7 precision at the point estimate
    p = (k + 1) / (B + 1): half-width <= 0.05 for p >= 0.05, <= 0.5 p for 0.01 <= p < 0.05, and below 0.01 an
    upper end below the smallest threshold (a one-sided bound). Continuing is always allowed up to the
    declared maximum."""
    lo, hi = cp_interval(k, B, look_level)
    p = (k + 1) / (B + 1)
    straddle = [th for th in thresholds if lo < th <= hi]
    half = (hi - lo) / 2
    if hi < min(thresholds):
        precise, tier = True, "one-sided bound below every threshold"
    elif p >= 0.05:
        precise, tier = half <= 0.05, "absolute half-width <= 0.05"
    elif p >= 0.01:
        precise, tier = half <= 0.5 * p, "relative half-width <= 0.5 p"
    else:
        precise, tier = False, "p < 0.01 without a bound below every threshold"
    return {"k": k, "B": B, "p": p, "look_interval": [lo, hi], "look_level": look_level,
            "straddled_thresholds": straddle, "precise": precise, "tier": tier, "stop": precise and not straddle}


def holm(pvals: dict[str, float], alpha: float = 0.05) -> dict:
    order = sorted(pvals, key=pvals.get)
    m = len(order)
    out, running, stop = {}, 0.0, False
    for i, key in enumerate(order):
        adj = min(1.0, (m - i) * pvals[key])
        running = max(running, adj)
        reject = (not stop) and pvals[key] <= alpha / (m - i)
        stop = stop or not reject
        out[key] = {"p_raw": pvals[key], "p_holm": running, "reject": reject}
    return out


def holm_determined(entries: dict[str, dict], alpha: float = 0.05, level: float = 0.95, name_unreached: bool = False) -> dict:
    """Holm step-down with the determinacy rule of the s5p admission (review round 2 M3). ``entries`` maps a
    test to its claim {"p", "k", "B"}. A test with a "state" ("no claim" or "not tested") has p = 1: it counts in m, comes last, keeps
    that state as its decision and decides nothing for another test. In increasing p, step i compares with alpha / (m - i): the test is
    REJECTED if the exact Clopper-Pearson interval (``level``) of k / B lies entirely below the threshold; the
    procedure STOPS with 'not rejected' for this and every later test if the interval lies entirely above; it
    STOPS with 'undetermined' for this and every later test if the interval contains the threshold (no claim
    either way at that level; more calibration draws would decide)."""
    for key, e in entries.items():
        finite(e["p"], f"{key}: p-value")
        if "state" in e and e["p"] != 1.0:
            raise ValueError(f"{key}: a test with the state {e['state']!r} must have p = 1")
    # name_unreached: a test after an undetermined one is "not reached" (JOINT-139, section 7) instead of "undetermined"
    order = sorted(entries, key=lambda k: (entries[k]["p"], "state" in entries[k]))
    m = len(order)
    out, state = {}, None
    for i, key in enumerate(order):
        e = entries[key]
        th = alpha / (m - i)
        if "state" in e:
            out[key] = {"p": e["p"], "k": int(e["k"]), "B": int(e["B"]), "threshold": th, "interval": None, "level": level, "decision": e["state"]}
            continue
        lo, hi = cp_interval(int(e["k"]), int(e["B"]), level)
        if state is None:
            if hi < th:
                decision = "rejected"
            elif lo > th:
                state = decision = "not rejected"
            else:
                state = decision = "undetermined"
        else:
            decision = "not reached" if name_unreached and state == "undetermined" else state
        out[key] = {"p": e["p"], "k": int(e["k"]), "B": int(e["B"]), "threshold": th, "interval": [lo, hi],
                    "level": level, "decision": decision}
    return out


def power_determined(t_alt: np.ndarray, t_nulls: list, alpha: float, level: float = 0.95) -> dict:
    """The fraction of alternative experiments the admission's rule would REJECT at ``alpha``: under the claim rule
    k is the largest exceedance count over the null variants, and a rejection needs the Clopper-Pearson interval
    of k / B entirely below alpha (review round 2 M3)."""
    t_alt = finite(t_alt, "alternative statistics")
    ks = []
    for tn in t_nulls:
        s = np.sort(finite(tn, "null statistics"))
        ks.append(s.size - np.searchsorted(s, t_alt, side="left"))
    k = np.max(np.array(ks), axis=0)
    B = np.asarray(t_nulls[0]).size
    rej = np.array([cp_interval(int(x), B, level)[1] < alpha for x in k])
    n, x = rej.size, int(rej.sum())
    lo, hi = cp_interval(x, n, level)
    return {"power": x / n, "n": n, "interval": [lo, hi], "alpha": alpha, "B": B, "rule": "claim rule with determinacy"}


def critical_value(t_null: np.ndarray, alpha: float) -> float:
    """The smallest t with (k(t) + 1) / (B + 1) <= alpha under the rank rule."""
    t = np.sort(finite(t_null, "null statistics"))[::-1]
    B = t.size
    kmax = int(np.floor(alpha * (B + 1) - 1))
    if kmax < 0:
        return float("inf")
    return float(t[kmax]) if kmax < B else float(-np.inf)


def power(t_alt: np.ndarray, t_null: np.ndarray, alpha: float = 0.05, level: float = 0.95) -> dict:
    t_alt, t_null = finite(t_alt, "alternative statistics"), finite(t_null, "null statistics")
    B = t_null.size
    # reject iff (#{null >= t} + 1) / (B + 1) <= alpha
    rej = np.array([(np.sum(t_null >= t) + 1) / (B + 1) <= alpha for t in t_alt])
    n, x = rej.size, int(rej.sum())
    a = 1 - level
    lo = 0.0 if x == 0 else float(stats.beta.ppf(a / 2, x, n - x + 1))
    hi = 1.0 if x == n else float(stats.beta.ppf(1 - a / 2, x + 1, n - x))
    return {"power": x / n, "n": n, "interval": [lo, hi], "alpha": alpha}


def size(t_valid_null: np.ndarray, t_calib_null: np.ndarray, alpha: float, level: float = 0.95) -> dict:
    """Rejection fraction of independent null validation experiments against the calibration ensemble,
    with the one-sided upper confidence bound."""
    p = power(t_valid_null, t_calib_null, alpha, level)
    x, n = int(round(p["power"] * p["n"])), p["n"]
    ucb = 1.0 if x == n else float(stats.beta.ppf(level, x + 1, n - x))
    return {"rejection_fraction": x / n, "n": n, "upper_bound": ucb, "alpha": alpha}
