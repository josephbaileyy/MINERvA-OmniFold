#!/usr/bin/env python3
"""The tests of the declaration "How often do the 2D result's uncertainties cover the truth?" (tier3-design), on numbers in memory. No file is read here.

For one tune, ``Tune`` holds what the test needs, all in the 205 bins (integrals), with the rows in the order of the declaration's lists:

    centre    the tune's central value                    bands     {band: its variations' results}     flux_p   the flux variations' probabilities
    stat      the 50 replicas                             lateral   half the difference of the two ends of each of the five muon shifts, relative (from version 2's 2D result)
    models    each generator's shift, relative (from version 2's 2D result)

``experiments`` for the real test: the unfolded values, the truths, the signs of the muon shifts and the normalization's normal number of the 300 simulated experiments.
The 30 bins of the spectra are sums of the 205. All 235 are always in this order: 14 of pT, 16 of p-parallel, 205.

WHAT ONE SET OF EXPERIMENTS GIVES (``summary``; the same function for the simulated sets and for the real one):
    r       in each bin: V / P. V: variance of the error e = unfolded - true over the experiments, before the two drawn steps. P: replicas' variance + bands' variance.
    count   in each bin: how many experiments have |e| <= sigma after the two drawn steps, (unfolded + sum of sign x half shift) x (1 + 0.014 z) - true. sigma^2 = C_e + C_model.
    g, h    in each bin: the replicas' share of P; C_model's share of sigma^2.
    With an enlargement k, C_e is k^2 C_e everywhere: in P and in sigma^2.
THE SIMULATED SETS (``simulate``): the truth is the central value. All 300 experiments of a set share one offset, the sum over the generators of a normal number times the shift. Each has its own
    variation of every band, drawn as the experiments' are, and centred; statistics, normal, with the covariance of the 50 replicas; signs of the shifts; normalization. Each set has 50
    new replicas. With an enlargement k, everything that C_e holds is larger by k.
THE FIVE TESTS (``tests``): k over the 205 bins; the smallest chance of a ratio r among the 30, and among the 205; the mean count over the 205; the smallest chance of a count among the 235.
    Each limit is the value that at most 0.005 of the sets go beyond.
A bin that the clipping check leaves out is out of the means and of all smallest chances of the REAL set. The limits of tests 2, 3 and 5 are made with all bins: with fewer bins in
the real set, such a limit is slightly easier to pass. With at most 10 of 205 left out, that's negligible (the declaration). For k and the mean count, it's left out of the simulated sets, too.

CANNOT AUTHORIZE: a run, a reading, or a sentence about coverage. The bound text is draft 10; pseudo_readout.py holds its sha256."""
from __future__ import annotations

import concurrent.futures
import dataclasses

import numpy as np
from scipy import special, stats

N_TOY, N_STAT, NORM = 300, 50, 0.014
N_PT, N_PZ, N_BIN = 14, 16, 205
ALL = N_PT + N_PZ + N_BIN
SPECTRA, SINGLE = slice(0, N_PT + N_PZ), slice(N_PT + N_PZ, ALL)
SETS, BEYOND, MORE = 20000, 0.005, 0.025
SMALL = 0.05                                                       # the clipping check: a mean effect on the variance up to this never stops the test
REPEATS = 2000                                                     # for the standard error of k
SEEDS = {"g18": 20_270_116_01, "ar23": 20_270_116_02, "error of k": 20_270_116_03, "tests": 20_270_116_99}
NAMES = ("scatter, mean", "scatter, spectra", "scatter, single bins", "coverage, mean", "coverage, single bins")
LARGE = (True, False, False, False, False)                         # which end is bad: k above its limit, everything else below


class Refused(Exception):
    pass


def need(ok, why):
    if not ok:
        raise Refused(why)


@dataclasses.dataclass
class Tune:
    centre: np.ndarray
    bands: dict
    flux_p: np.ndarray
    stat: np.ndarray
    lateral: np.ndarray
    models: np.ndarray
    sums: np.ndarray                                               # 30 x 205: which bins each spectrum's bin sums
    flux: str = "Flux"

    def __post_init__(self):
        n = self.centre.size
        need(self.sums.shape[1] == n and np.isin(self.sums, (0, 1)).all() and np.all(self.sums.sum(1) > 0), "the spectra aren't sums of the bins")
        for name, x, rows in (("stat", self.stat, None), ("lateral", self.lateral, None), ("models", self.models, None), *((b, x, None) for b, x in self.bands.items())):
            need(x.ndim == 2 and x.shape[1] == n and np.isfinite(x).all(), f"{name} isn't a table of the {n} bins")
        need(np.all(self.centre > 0) and self.flux_p.shape == (len(self.bands[self.flux]),) and abs(self.flux_p.sum() - 1) < 1e-12 and self.flux_p.min() >= 0, "the central value or the flux probabilities")
        self.M = np.vstack([self.sums, np.eye(n)])                 # everything below is a sum or a single bin
        self.p = {b: self.flux_p if b == self.flux else np.full(len(x), 1 / len(x)) for b, x in self.bands.items()}
        self.Z = {b: x - self.p[b] @ x for b, x in self.bands.items()}                       # centred with their probabilities, as the covariance is
        self.R = self.stat - self.stat.mean(0)
        self.lat, self.mod, self.nrm = self.lateral * self.centre, self.models * self.centre, NORM * self.centre
        self.v_band = sum((self.p[b][:, None] * (z @ self.M.T) ** 2).sum(0) for b, z in self.Z.items())
        self.v_rest = ((self.lat @ self.M.T) ** 2).sum(0) + (self.M @ self.nrm) ** 2
        self.v_mod = ((self.mod @ self.M.T) ** 2).sum(0)

    def variances(self, stat, k=1.0):
        """For one set of replicas: P, the replicas' share of it, C_e and C_model's share of C_e + C_model, each for all bins."""
        s = np.var(stat @ self.M.T, axis=0, ddof=1)
        ce = k * k * (s + self.v_band + self.v_rest)
        return k * k * (s + self.v_band), s / (s + self.v_band), ce, self.v_mod / (ce + self.v_mod)


def summary(t: Tune, unfolded, true, signs, z, stat, k=1.0, scale=1.0, more=0.0):
    """r, count, g and h of one set. ``k``: the enlargement in the uncertainty. ``scale``: how much larger the drawn shifts and normalization are (k in a simulated set, 1 in the real one).
    ``more``: further variance in sigma^2, for the counts that are only printed."""
    P, g, ce, h = t.variances(stat, k)
    e = (unfolded - true) @ t.M.T
    r = np.var(e, axis=0, ddof=1) / P
    hat = (unfolded + scale * signs @ t.lat) * (1 + scale * NORM * z[:, None])
    count = (np.abs((hat - true) @ t.M.T) <= np.sqrt(ce + t.v_mod + more)).sum(0)
    return r, count, g, h


def one_set(t: Tune, rng, k=1.0, wrong=None):
    """Made-up experiments with correct uncertainties. ``wrong``, for tests of the tests: {"scatter": all of e's scatter is larger by this, "offset": this many times C_model's shifts}."""
    wrong = {"scatter": 1.0, "offset": 1.0} | (wrong or {})
    offset = wrong["offset"] * rng.normal(size=len(t.mod)) @ t.mod
    e = rng.normal(size=(N_TOY, len(t.R))) @ t.R / np.sqrt(len(t.R) - 1)
    for b, x in t.Z.items():
        e += x[rng.choice(len(x), size=N_TOY, p=t.p[b])]
    signs, z = 2.0 * rng.integers(0, 2, size=(N_TOY, len(t.lat))) - 1, rng.normal(size=N_TOY)
    stat = rng.normal(size=(N_STAT, len(t.R))) @ t.R / np.sqrt(len(t.R) - 1)
    true = np.broadcast_to(t.centre, e.shape)
    return summary(t, true + offset + wrong["scatter"] * k * e, true, signs, z, stat, k, k * wrong["scatter"])


def block_of_sets(job):
    t, seeds, k, wrong = job
    return [np.array(x) for x in zip(*(one_set(t, np.random.default_rng(s), k, wrong) for s in seeds))]


def simulate(t: Tune, seed, sets=SETS, k=1.0, wrong=None, workers=1):
    """r, count, g, h of all sets: four arrays, sets x 235. Each set has its own stream, so the number of processes changes nothing."""
    seeds = np.random.SeedSequence(seed).spawn(sets)
    jobs = [(t, seeds[i:i + 250], k, wrong) for i in range(0, sets, 250)]
    if workers == 1:
        got = list(map(block_of_sets, jobs))
    else:
        with concurrent.futures.ProcessPoolExecutor(workers) as pool:
            got = list(pool.map(block_of_sets, jobs))
    return [np.concatenate(x) for x in zip(*got)]


# --------------------------------------------------------------------------------------------------------------------- the chances

def chance_of_ratio(r, g, n=N_TOY, m=N_STAT, nodes=40):
    """The chance that A / (1 - g + g B) >= r. A: chi-squared with n - 1 degrees of freedom over n - 1, B: with m - 1 over m - 1. Integrated over B with Gauss's nodes for its distribution."""
    a = (m - 1) / 2
    x, w = special.roots_genlaguerre(nodes, a - 1)
    b, w = x / a, w / w.sum()
    r, g = np.broadcast_arrays(np.asarray(r, float), np.asarray(g, float))
    out = np.zeros(r.shape)
    for bi, wi in zip(b, w):
        out += wi * special.gammaincc((n - 1) / 2, (n - 1) / 2 * r * (1 - g + g * bi))
    return out


class ChanceOfCount:
    """The chance of a count this low or lower: for one fixed offset in all n experiments, drawn from C_model, whose share of sigma^2 is h, and everything else drawn anew.
    From a table in the root of h, linear in the logarithm between its lines."""

    def __init__(self, n=N_TOY, lines=241, points=401):
        self.n, self.root = n, np.linspace(0, .98, lines)
        z = np.linspace(-8, 8, points)
        w = stats.norm.pdf(z)
        w /= w.sum()
        c = np.arange(n + 1)
        self.log = np.empty((lines, n + 1))
        for i, x in enumerate(self.root):
            s, b = np.sqrt(1 - x * x), x * z
            p = special.ndtr((1 - b) / s) - special.ndtr((-1 - b) / s)
            self.log[i] = np.log(np.maximum(special.bdtr(c[:, None], n, p[None]) @ w, 1e-300))

    def __call__(self, count, h):
        count, h = np.broadcast_arrays(np.asarray(count, int), np.asarray(h, float))
        need(h.min() >= 0 and h.max() <= self.root[-1] ** 2, "C_model's share is outside the table")
        x = np.sqrt(h) / self.root[1]
        i = np.minimum(x.astype(int), len(self.root) - 2)
        return np.exp((1 - (x - i)) * self.log[i, count] + (x - i) * self.log[i + 1, count])


# --------------------------------------------------------------------------------------------------------------------- the five tests

def values(r, count, pr, pc, mean_r, used=None):
    """The five test values of each set (rows). ``pr``, ``pc``: the chances of the ratios and of the counts. ``used``: which of the 235 bins count. ``mean_r``: the mean of r over the used
    single bins in the simulated sets."""
    r, count, pr, pc = (np.atleast_2d(x) for x in (r, count, pr, pc))
    used = np.ones(r.shape[1], bool) if used is None else used
    need(used[SPECTRA].all(), "a bin of a spectrum can't be left out")
    single = np.flatnonzero(used[SINGLE]) + SINGLE.start
    return np.column_stack([np.sqrt(r[:, single].mean(1) / mean_r), pr[:, SPECTRA].min(1), pr[:, single].min(1), count[:, single].mean(1), pc[:, used].min(1)])


def beyond(value, limit, large):
    return value > limit if large else value < limit


def limit_of(x, share, large):
    """The value that at most this share of the sets go beyond."""
    x = np.sort(x)[::-1] if large else np.sort(x)
    return float(x[int(np.floor(share * len(x)))])


def limits(sim, chance, used=None):
    """From the simulated sets: the five limits, the mean of r that k is divided by, the mean count above which a result is named, and each bin's expected count."""
    r, count, g, h = sim
    single = np.arange(ALL)[SINGLE] if used is None else np.flatnonzero(used[SINGLE]) + SINGLE.start
    mean_r, pr, pc = float(r[:, single].mean()), chance_of_ratio(r, g), chance(count, h)
    part, full = values(r, count, pr, pc, mean_r, used), values(r, count, pr, pc, mean_r)
    v = np.column_stack([part[:, 0], full[:, 1], full[:, 2], part[:, 3], full[:, 4]])
    lim = [limit_of(v[:, i], BEYOND, LARGE[i]) for i in range(5)]
    return {"limits": dict(zip(NAMES, lim)), "mean_r": mean_r, "more_inside_than": limit_of(v[:, 3], MORE, True), "expected_count": count.mean(0).tolist(), "sets": len(v),
            "beyond_any": float(np.mean(np.any([beyond(v[:, i], lim[i], LARGE[i]) for i in range(5)], axis=0)))}


def tests(one, lim, chance, used=None):
    """The real set, or a made-up one, against the limits. ``one``: r, count, g, h of the 235 bins."""
    r, count, g, h = one
    used = np.ones(ALL, bool) if used is None else used
    pr, pc = chance_of_ratio(r, g), chance(count, h)
    v = values(r, count, pr, pc, lim["mean_r"], used)[0]
    return {"values": dict(zip(NAMES, v.tolist())), "limits": lim["limits"], "beyond": {n: bool(beyond(x, lim["limits"][n], big)) for n, x, big in zip(NAMES, v, LARGE)}, "k": float(v[0]),
            "more_inside_than_expected": bool(v[3] > lim["more_inside_than"]), "chance_of_ratio": pr, "chance_of_count": pc,
            "chance_of_count_new_offset": stats.binom.cdf(count, N_TOY, np.asarray(lim["expected_count"]) / N_TOY),
            "worst_ratio_bin": int(np.argmin(np.where(used, pr, 2))), "lowest_count_bin": int(np.argmin(np.where(used, pc, 2)))}


def error_of_k(t: Tune, unfolded, true, mean_r, used=None, repeats=REPEATS, seed=SEEDS["error of k"]):
    """The standard deviation of k over repeats with experiments and replicas drawn with replacement, all bins of one together."""
    rng = np.random.default_rng(seed)
    single = np.arange(N_BIN) if used is None else np.flatnonzero(used[SINGLE])
    e, s, v = (unfolded - true)[:, single], t.stat[:, single], t.v_band[SINGLE][single]
    k = [np.sqrt(np.mean(np.var(e[rng.integers(0, len(e), len(e))], axis=0, ddof=1) / (np.var(s[rng.integers(0, len(s), len(s))], axis=0, ddof=1) + v)) / mean_r) for _ in range(repeats)]
    return float(np.std(k, ddof=1))


# --------------------------------------------------------------------------------------------------------------------- what follows

def clipping(ratio, mean_log_limit, shift, sigma_e, sigma):
    """The clipping check of one tune, before anything is counted. ``ratio``: the variance with clipping over the one without, from the draws; ``shift``: the unfolding's shift minus the truth's.
    A bin over a limit is left out. Nothing is counted if a mean stops the test, or if more than ten single bins or a bin of a spectrum are left out. The mean of the logarithm, m, stops it only
    if it's beyond its noise limit AND e^m differs from 1 by more than SMALL. m is taken over all bins, before any is left out. Both means, and each bin's ratio and shift, are in the result
    in any case."""
    log = np.log(ratio)
    out = (np.abs(ratio - 1) > 0.20) | (np.abs(shift) / sigma_e > 0.25)
    means = {"spectra": float(log[SPECTRA].mean()), "single bins": float(log[SINGLE].mean())}
    effect = {n: {"e^m": float(np.exp(x)), "beyond_noise": abs(x) > mean_log_limit[n], "stops": abs(x) > mean_log_limit[n] and bool(abs(np.exp(x) - 1) > SMALL)} for n, x in means.items()}
    why = ([f"the mean over the {n} is over its limit" for n, e in effect.items() if e["stops"]] + (["more than ten of the 205 bins are left out"] if out[SINGLE].sum() > 10 else [])
           + (["a bin of a spectrum is over a limit"] if out[SPECTRA].any() else []))
    return {"used": ~out, "left_out": np.flatnonzero(out).tolist(), "stop": why, "mean": effect, "ratio": ratio, "shift_over_C_e": shift / sigma_e, "shift_over_all": shift / sigma}


def outcome(results):
    """The declaration's row, from the five tests at the two tunes: A, B or C."""
    scatter = [f"{t}: {n}" for t, r in results.items() for n in NAMES[:3] if r["beyond"][n]]
    low = [f"{t}: {n}" for t, r in results.items() for n in NAMES[3:] if r["beyond"][n]]
    return {"row": "B" if scatter else "C" if low else "A", "too much scatter": scatter, "too low": low, "more inside than expected": [t for t, r in results.items() if r["more_inside_than_expected"]]}


def enlargements(k):
    """{tune: k} -> the factor that each tune's uncertainty is checked with: the other one's, at least 1; and the one that C_A gets."""
    k = {t: max(1.0, x) for t, x in k.items()}
    a, b = k
    return {"checked_with": {a: k[b], b: k[a]}, "for_C_A": max(k.values()), "nothing_enlarged": max(k.values()) == 1.0}
