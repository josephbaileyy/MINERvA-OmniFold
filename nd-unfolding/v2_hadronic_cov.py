"""HADRONIC-COV-135 and reading D of LL5D-139: the arithmetic for the five hadronic spectra.

E_avail, q3, W, E_avail with q3 and E_avail with W, summed over all 224 muon bins from the union histograms (the four unreported boxes included).
The covariance, the scoring steps, the targets and the counts are v2_covcmp's own functions. This file adds the sums, the bins that are tested, the
limits of the three families. The noise of the replicas is in replica_noise.py.

Every function takes arrays that are already read.

MEASURES: arithmetic on the arrays handed in. CANNOT AUTHORIZE: opening a file, a run, a change to an error bar, or a sentence in the paper.
"""
from __future__ import annotations

import math

import numpy as np

import v2_covcmp as v
from v2_covcmp import need, null

#: name -> the hadronic axes that stay (0 E_avail, 1 q3, 2 W), in the order of the seeds
SPECTRA = {"eavail": (0,), "q3": (1,), "w": (2,), "eavail_q3": (0, 1), "eavail_w": (0, 2)}
SINGLE, PAIRS = ("eavail", "q3", "w"), ("eavail_q3", "eavail_w")
N_BINS = {"eavail": 7, "q3": 7, "w": 6, "eavail_q3": 49, "eavail_w": 42}
HADRONIC = tuple(e.size - 1 for e in v.UNION[2:])
ALPHA = 0.025                                   # per family and tune
N_PSEUDO = v.N_PSEUDO


def family_limits(joint_tests: int) -> dict:
    """The limit of each bin and joint test. The divisors never follow the number of bins that are tested."""
    bins = {s: ALPHA / sum(N_BINS[x] for x in (SINGLE if s in SINGLE else PAIRS)) for s in SPECTRA}
    return {"bins": bins, "joint": ALPHA / joint_tests}


def project(union) -> dict[str, np.ndarray]:
    """A union density summed to the five spectra (bin integrals)."""
    u = np.asarray(union, float)
    need(u.size == v.VOLUME.size and np.isfinite(u).all(), "not a finite union histogram")
    had = (u.ravel() * v.VOLUME).reshape(v.SHAPE).sum(axis=(0, 1))
    return {s: had.sum(axis=tuple(a for a in range(3) if a not in keep)).ravel() for s, keep in SPECTRA.items()}


def check_sums(p: dict, tol: float = 1e-12) -> float:
    """Each pair summed over one observable is the other's single spectrum, and all five have one total. Returns the worst relative difference."""
    ne, nq, nw = HADRONIC
    eq, ew, worst = p["eavail_q3"].reshape(ne, nq), p["eavail_w"].reshape(ne, nw), 0.0
    total = float(p["eavail"].sum())
    pairs = [(eq.sum(1), p["eavail"]), (eq.sum(0), p["q3"]), (ew.sum(1), p["eavail"]), (ew.sum(0), p["w"])]
    pairs += [(np.array([p[s].sum()]), np.array([total])) for s in SPECTRA]
    for a, b in pairs:
        need(not a[b == 0].any(), "a sum of the spectra has content where the other has none")
        worst = max(worst, float(np.max(np.abs(a[b != 0] / b[b != 0] - 1), initial=0.0)))
    need(worst <= tol, f"the spectra's sums differ by {worst:.2g}")
    return worst


def empty_bins(fine_index) -> dict[str, list[int]]:
    """The bins of each spectrum in which no event has its true fine cell (-1: outside the grid)."""
    fi = np.asarray(fine_index)
    need(fi.ndim == 1 and np.issubdtype(fi.dtype, np.integer), "fine_index is not a column of whole numbers")
    size = v.MUON[0] * v.MUON[1] * math.prod(HADRONIC)
    need(fi.size > 0 and fi.min() >= -1 and fi.max() < size, "a fine index is outside the grid")
    had = np.bincount(fi[fi >= 0] % math.prod(HADRONIC), minlength=math.prod(HADRONIC)).reshape(HADRONIC)
    return {s: np.flatnonzero(had.sum(axis=tuple(a for a in range(3) if a not in keep)).ravel() == 0).tolist() for s, keep in SPECTRA.items()}


def tested(name: str, listed, centrals) -> dict:
    """Which bins of a spectrum are tested. ``centrals``: every central value that counts, at both tunes and on data (rows x bins)."""
    c, k = np.atleast_2d(np.asarray(centrals, float)), N_BINS[name]
    need(c.shape[1] == k and np.isfinite(c).all(), f"{name}: not finite central values in {k} bins")
    on = np.zeros(k, bool)
    on[list(listed)] = True
    not_evaluated = ~on & (c <= 0).any(axis=0)
    return {"use": ~on & ~not_evaluated, "empty": np.flatnonzero(on).tolist(), "not_evaluated": np.flatnonzero(not_evaluated).tolist(),
            "listed_but_filled": np.flatnonzero(on & (c != 0).any(axis=0)).tolist(), "joint_allowed": not not_evaluated.any()}


# ------------------------------------------------------------------------------------------------------- the limits

def low_count(target: float, limit: float) -> int:
    """The largest covered count of 300 that is low; -1 if none is."""
    return null.flag_count(float(target), N_PSEUDO, limit)


def verdicts(covered: dict, used: dict, use: dict, limits: dict) -> dict:
    """Section 4's rule. ``covered`` and ``used`` are [tune][spectrum] -> {"bins", "joint"} on the tested bins; joint is None where there is no test.

    Per spectrum: each tune's largest low counts, the low bins (numbered in the whole spectrum) and the joint result. One low tune makes it low."""
    out = {}
    for s in SPECTRA:
        where, tunes = np.flatnonzero(use[s]), {}
        for t in v.TUNES:
            c, p = covered[t][s], used[t][s]
            need(len(c["bins"]) == len(p["bins"]) == where.size and (c["joint"] is None) == (p["joint"] is None), f"{s}: counts and targets don't match")
            low = [low_count(x, limits["bins"][s]) for x in p["bins"]]
            kj = None if p["joint"] is None else low_count(p["joint"], limits["joint"])
            tunes[t] = {"low_counts": low, "low_joint": kj, "low_bins": [int(b) for b, n, k in zip(where, c["bins"], low) if n <= k],
                        "joint_low": None if kj is None else bool(c["joint"] <= kj)}
        joint = [tunes[t]["joint_low"] for t in v.TUNES]
        need(joint.count(None) in (0, 2), f"{s}: a joint test at one tune only")
        out[s] = {"tunes": tunes, "low_bins": sorted(set().union(*(tunes[t]["low_bins"] for t in v.TUNES))), "joint": "not evaluated" if None in joint else "low" if any(joint) else "not low"}
    return out


#: control 6's planted shortfalls: spectrum -> (tune, bins with errors three times too large) or (tune, None) for one that only the joint test sees
PLANTED = {"eavail": ("g18", (2,)), "q3": ("ar23", None), "w": None, "eavail_q3": ("ar23", (5, 30)), "eavail_w": ("g18", None)}


def control6(limits: dict, seed: int = 20261224) -> dict:
    """On made-up errors with known shortfalls, the rules name the planted bins and joint tests and no others."""
    rng, covered, used = np.random.default_rng(seed), {t: {} for t in v.TUNES}, {t: {} for t in v.TUNES}
    for s, k in N_BINS.items():
        C = np.full((k, k), 0.99) + 0.01 * np.eye(k)
        for t in v.TUNES:
            shared, own = math.sqrt(0.99) * rng.normal(size=(N_PSEUDO, 1)), 0.1 * rng.normal(size=(N_PSEUDO, k))
            hit = PLANTED[s] is not None and PLANTED[s][0] == t
            E = shared + own * (3 if hit and PLANTED[s][1] is None else 1)
            if hit and PLANTED[s][1] is not None:
                E[:, list(PLANTED[s][1])] *= 3
            covered[t][s] = v.counts(E, C, joint=True)
            used[t][s] = {"bins": np.full(k, null.P0), "joint": null.P0}
    got = verdicts(covered, used, {s: np.ones(k, bool) for s, k in N_BINS.items()}, limits)
    for s, plant in PLANTED.items():
        need(got[s]["low_bins"] == list((plant or (0, None))[1] or ()) and got[s]["joint"] == ("low" if plant else "not low"),
             f"control 6: the rules don't name exactly what was planted in {s}")
        need(plant is None or not got[s]["tunes"][next(t for t in v.TUNES if t != plant[0])]["joint_low"], f"control 6: {s} is low at the wrong tune")
    return {"pass": True, "planted": {s: None if p is None else {"tune": p[0], "bins": p[1]} for s, p in PLANTED.items()}}
