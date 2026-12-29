"""Why does the joint muon test fail, and is the scaling shared rightly in finer bins? The arithmetic of the bound plan (PLAN_SHA256 below).

Part A splits the average chi2 of the 300 pseudo-experiments into shift and scatter. Part B repeats the joint test with the terms that V2-COVCMP
left out. Part C compares the scatter in our own finer bins with the uncertainty, with and without the shared scaling.
Everything is the 135 MeV version, except part B's response and run-period terms, which are fractions from the 139.57 MeV version.

``E`` is always (pseudo-experiments x bins): the unfolded value minus the same pseudo-experiment's own truth.
Every function takes arrays that are already read.

MEASURES: arithmetic on the arrays handed in. CANNOT AUTHORIZE: opening a file, a run, a change to an error bar, or a sentence in the paper.
"""
from __future__ import annotations

import math

import numpy as np
from scipy import stats

import v2_covcmp as v
from v2_covcmp import need, null

PLAN_SHA256 = "cea8f5ebdb85a5886ad15f7b448fd1a4df18d7b4aa20dfc59cd64c43abb1be56"
PHI = ((4, 1.0912132646494956), (4, 1.29239214321498), (8, 2.977418559678081))      # the factors in use: eigenmodes 1-4, 5-8, 9-16
GROUPS = ((1, 16), (17, 64), (65, 128), (129, 205))             # part A, item 3: directions by falling eigenvalue
TWO_THIRDS, HALVES = 2 / 3, 0.25
STILL_LOW = 188                                                 # part B: at most this many of 300 is "still too rarely"
ALPHA = 0.025                                                   # part C: the chance per family and tune of any false "larger"
FAMILIES = {"muon": 198, "single": 20, "pairs": 91}             # the divisors never follow the number of bins that are tested
CONTROL_SEED = 20261226


def symmetric(C) -> np.ndarray:
    C = np.asarray(C, float)
    return (C + C.T) / 2


# --------------------------------------------------------------------------------------------- part A: shift or scatter

def chi2(E, C) -> np.ndarray:
    """One chi2 per pseudo-experiment, solved in units of each bin's uncertainty."""
    s = np.sqrt(np.diag(C))
    x = np.asarray(E, float) / s
    return (x * np.linalg.solve(C / np.outer(s, s), x.T).T).sum(axis=1)


def passes(E, C) -> int:
    return int((chi2(E, C) <= null.chi2_ppf(null.P0, len(C))).sum())


def directions(C) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """(uncertainties, falling eigenvalues, eigenvectors in columns) of the correlation matrix."""
    s = np.sqrt(np.diag(C))
    lam, U = np.linalg.eigh(symmetric(C / np.outer(s, s)))
    need(lam[0] > 0, "the correlation matrix has an eigenvalue that is not positive")
    return s, lam[::-1], U[:, ::-1]


def word(S: float, B: float, k: int, n: int) -> str:
    """The plan's table. "no excess" is for the made-up control: with fewer than 188 of 300 inside the region it can't occur."""
    excess = B + S - k
    if excess < 3 * math.sqrt(2 * k / n):
        return "no excess"
    if B >= TWO_THIRDS * excess:
        return "mostly a shift"
    return "mostly scatter" if S - k >= TWO_THIRDS * excess else "both"


def split(E, C) -> dict:
    """S (scatter), B (shift) and what the plan prints beside them, at one tune."""
    E = np.asarray(E, float)
    n, k = E.shape
    need(n % 2 == 0 and np.isfinite(E).all(), "not an even number of finite pseudo-experiments")
    s, lam, U = directions(C)
    z = (E / s) @ U / np.sqrt(lam)
    m, var = z.mean(axis=0), z.var(axis=0, ddof=1)
    b = m ** 2 - var / n
    S, B, average = float(var.sum()), float(b.sum()), float(chi2(E, C).mean())
    need(abs(S + B - average) <= 1e-10 * average, "control 3: shift and scatter don't add up to the average chi2")
    cut, halves = null.chi2_ppf(null.P0, k), float(z[:n // 2].mean(axis=0) @ z[n // 2:].mean(axis=0))
    falling = np.cumsum(np.sort(b)[::-1])
    groups = [(lo, min(hi, k)) for lo, hi in GROUPS if lo <= k]
    return {"S": S, "B": B, "bins": k, "average_chi2": average, "word": word(S, B, k, n), "covered": int(((z ** 2).sum(axis=1) <= cut).sum()),
            "covered_without_the_others_average": passes((n * E - E.sum(axis=0)) / (n - 1), C),
            "expected_with_the_shift_alone": float(n * (stats.ncx2.cdf(cut, k, B) if B > 0 else stats.chi2.cdf(cut, k))),
            "groups": [{"from": lo, "to": hi, "S": float(var[lo - 1:hi].sum()), "B": float(b[lo - 1:hi].sum())} for lo, hi in groups],
            "directions_with_half_of_B": int(np.argmax(falling >= B / 2)) + 1 if B > 0 else None,
            "B_from_halves": halves, "split_is": "uncertain" if abs(halves - B) > HALVES * abs(B) else "certain",
            "eigenvalue": lam, "m": m, "v": var, "vectors": U, "sigma": s, "mean_in_sigma": (E / s).mean(axis=0)}


def largest(a: dict, cells, count: int = 5) -> list[dict]:
    """The directions with the largest m^2: their weight by pT row and by p-parallel column. A direction's weights sum to 1."""
    out = []
    for k in np.argsort(-a["m"] ** 2, kind="stable")[:count]:
        w = a["vectors"][:, k] ** 2
        out.append({"direction": int(k) + 1, "eigenvalue": float(a["eigenvalue"][k]), "m": float(a["m"][k]), "v": float(a["v"][k]),
                    "by_pt_row": np.bincount(np.asarray(cells) // v.MUON[1], weights=w, minlength=v.MUON[0]),
                    "by_pz_column": np.bincount(np.asarray(cells) % v.MUON[1], weights=w, minlength=v.MUON[1])})
    return out


def shift_of(d, a: dict) -> float:
    """B of one given difference without noise, by the directions of ``a``."""
    return float((((np.asarray(d, float) / a["sigma"]) @ a["vectors"]) ** 2 / a["eigenvalue"]).sum())


def angle(x, y) -> float:
    """Degrees between two shifts, each in units of its own tune's uncertainties."""
    c = float(np.dot(x, y) / math.sqrt(np.dot(x, x) * np.dot(y, y)))
    return math.degrees(math.acos(min(1.0, max(-1.0, c))))


def verdict_a(by_tune: dict) -> str:
    """One word for both tunes, or each tune by itself."""
    words = [by_tune[t]["word"] for t in v.TUNES]
    return words[0] if len(set(words)) == 1 else "; ".join(f"{t}: {w}" for t, w in zip(v.TUNES, words))


# ------------------------------------------------------------------------------------------------- the shared scaling

def added(C16) -> np.ndarray:
    """D = L C L^T - C in the sixteen cells. L = 1 + sum over the three bands of (sqrt(phi) - 1) x the projector on C's own eigenvectors."""
    C = symmetric(C16)
    need(C.shape == (16, 16) and np.isfinite(C).all(), "not a finite 16 x 16 matrix")
    unit = np.abs(C).max()
    lam, U = np.linalg.eigh(C / unit)
    lam, U = lam[::-1], U[:, ::-1]
    need(lam[-1] > 0, "the sixteen cells' covariance has an eigenvalue that is not positive")
    root = np.concatenate([np.full(n, math.sqrt(phi)) for n, phi in PHI])
    L = np.eye(16) + (U * (root - 1)) @ U.T
    return symmetric(L @ (C / unit) @ L.T - C / unit) * unit


def shares(inside, whole) -> np.ndarray:
    """W: the part of each cell's content that lies in each bin. ``inside`` is (bins x 16), ``whole`` the sixteen cells' contents."""
    g = np.asarray(whole, float)
    need((g > 0).all(), "a cell has no content at the tune")
    return np.asarray(inside, float) / g


def control4(D, W_cells, W_whole: dict) -> float:
    """The sixteen cells as bins must give D itself, and a binning that covers everything must share out each cell completely."""
    worst = float(np.abs(W_cells @ D @ W_cells.T - D).max() / np.abs(D).max())
    for W in W_whole.values():
        worst = max(worst, float(np.abs(W.sum(axis=0) - 1).max()))
    need(worst <= 1e-12, f"control 4: the shares miss by {worst:.2g}")
    return worst


# ------------------------------------------------------------------------------------- part B: the covariance we report

def with_terms(E, C, X_T, scaling, response, periods) -> dict:
    """The 300 with each missing term alone and with all three. ``response`` and ``periods`` are fractions."""
    x = np.outer(X_T, X_T)
    terms = {"scaling": symmetric(scaling), "response": symmetric(response) * x, "periods": symmetric(periods) * x}
    out = {"none": passes(E, C)}
    for k, T in terms.items():
        need(T.shape == C.shape and np.isfinite(T).all() and (np.diag(T) >= 0).all(), f"the {k} term is not a finite covariance")
        out[k] = passes(E, C + T)
    all_three = C + sum(terms.values())
    out |= {"all": passes(E, all_three), "average_chi2_all": float(chi2(E, all_three).mean())}
    return out


def verdict_b(count: dict) -> str:
    return "still too rarely" if any(count[t] <= STILL_LOW for t in v.TUNES) else "often enough (generous test)"


# ------------------------------------------------------------------------------------------------ part C: the sharing

def limit(family: str, n: int = v.N_PSEUDO) -> float:
    """The largest scatter / uncertainty that chance gives, at ALPHA for the whole family."""
    return math.sqrt(stats.chi2.ppf(1 - ALPHA / FAMILIES[family], n - 1) / (n - 1))


def drawn_variance(bands: dict, w_flux, replicas) -> np.ndarray:
    """Per bin, the variance of what the pseudo-experiments draw: the universes and the statistics."""
    out = np.var(np.asarray(replicas, float), axis=0, ddof=1)
    for b, X in bands.items():
        X = np.asarray(X, float)
        w = np.asarray(w_flux, float) if b == v.s1.FLUX else np.ones(len(X))
        w = w / w.sum()
        out = out + w @ (X - w @ X) ** 2
    return out


def scatter(raw, T) -> np.ndarray:
    """The variance of the unfolded value minus its own truth, around its average, before the two scoring steps."""
    return np.var(np.asarray(raw, float) - np.asarray(T, float), axis=0, ddof=1)


def sharing(seen, drawn, W, D0, family: str) -> dict:
    """Part C in one family of bins. ``seen`` and ``drawn`` are variances per bin."""
    more = np.einsum("bi,ij,bj->b", W, D0, W)
    need((more >= 0).all() and (np.asarray(drawn) > 0).all(), "a bin's variance is not positive")
    with_, without = np.sqrt(seen / (drawn + more)), np.sqrt(seen / drawn)
    return {"with_scaling": with_, "without_scaling": without, "limit": limit(family), "larger": with_ > limit(family)}


def in_the_cells(seen, drawn, seen16, drawn16, W, D0) -> list[dict]:
    """For each of the sixteen cells: the variance that the scaling adds and the one that the scatter shows beyond the drawn terms, for the cell
    as a whole and summed over its muon bins (the part of each bin inside the cell). ``seen`` and ``drawn`` are (muon bins x 16)."""
    out = []
    for i in range(16):
        whole, parts = float(drawn16[i]), float(drawn[:, i].sum())
        out.append({"cell": i, "whole": {"added": float(D0[i, i]) / whole, "seen": float(seen16[i]) / whole - 1},
                    "sum_of_its_muon_bins": {"added": float(D0[i, i] * (W[:, i] ** 2).sum()) / parts, "seen": float(seen[:, i].sum()) / parts - 1}})
    return out


def verdict_c(by_tune: dict, names: dict) -> dict:
    """The README sentence's facts. ``by_tune`` is [tune][family part] -> sharing() on the tested bins, ``names`` their names."""
    found, worst = {}, 0.0
    for t in v.TUNES:
        for part, r in by_tune[t].items():
            for i in np.flatnonzero(r["larger"]):
                found.setdefault(f"{part} {names[part][i]}", []).append(t)
                worst = max(worst, float(r["with_scaling"][i]) - 1)
    N = sum(len(x) for x in names.values())
    return {"n": len(found), "of": N, "which": found, "largest_excess": worst if found else None,
            "result": "some bins larger" if found else "no bin larger"}


# ------------------------------------------------------------------------------------- control 5, on made-up numbers

def control5() -> dict:
    """Planted shift, scatter, both and neither: part A says so. Variance moved between two bins inside one cell: part C names those bins only."""
    rng, k, n = np.random.default_rng(CONTROL_SEED), 205, v.N_PSEUDO
    A = rng.normal(size=(k, 12)) * np.linspace(1, 0.2, 12)
    C = symmetric((A @ A.T + 0.05 * np.eye(k)) * np.outer(*[np.geomspace(1e-3, 1, k)] * 2))
    s, lam, U = directions(C)
    said = {}
    for want, m, width in (("no excess", 0.0, 1.0), ("mostly a shift", 1.0, 1.0), ("mostly scatter", 0.0, 1.5), ("both", 1.0, math.sqrt(2.0))):
        z = m * np.where(np.arange(k) % 2, 1.0, -1.0) + width * rng.normal(size=(n, k))
        a = split((z * np.sqrt(lam)) @ U.T * s, C)
        need(a["word"] == want, f"control 5: part A doesn't say what was planted ({want})")
        said[want] = a["word"]
    # sixteen cells of twenty bins each. The cells' extra scatter follows the factors; in one cell, two bins also exchange content
    W = np.zeros((320, 16))
    W[np.arange(320), np.arange(320) // 20] = 0.05
    B16 = rng.normal(size=(16, 40)) * 0.03
    C16 = symmetric(B16 @ B16.T)
    D0 = added(C16)
    X16 = rng.multivariate_normal(np.zeros(16), C16 + D0, size=n, method="cholesky")
    E = X16 @ W.T
    base = np.einsum("bi,ij,bj->b", W, C16, W)
    may = np.arange(320) < 198
    for move, want in ((0.0, []), (2.0, [44, 45])):
        F = E.copy()
        x = move * math.sqrt(base[44]) * rng.normal(size=n)
        F[:, 44], F[:, 45] = F[:, 44] + x, F[:, 45] - x
        r = sharing(np.var(F, axis=0, ddof=1)[may], base[may], W[may], D0, "muon")
        need(np.flatnonzero(r["larger"]).tolist() == want, "control 5: part C doesn't name exactly the bins that were planted")
        need(np.allclose(F @ (W > 0), E @ (W > 0), rtol=1e-9), "control 5: the planted exchange changes a cell")
    return {"pass": True, "part_a": sorted(said), "part_c": [44, 45]}
