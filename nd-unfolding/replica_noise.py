"""The chance that a right uncertainty is called "low" in a coverage test, with and without the noise of its statistical replicas.

For HADRONIC-COV-135 (section 4) and reading D of LL5D-139 (Amendment 2, section 4). Both programs call this one function. It says nothing about a
"low" that is missed, or about a family of tests. No rule uses it.

MEASURES: arithmetic on the arrays handed in. CANNOT AUTHORIZE: opening a file, a run, a verdict, or a sentence in the paper.
"""
from __future__ import annotations

import math

import numpy as np

from v2_covcmp import N_PSEUDO, need, null

N_ERRORS, N_REDRAWS = 50_000, 1_000


def binom_below(k: int, p) -> np.ndarray:
    """P(Bin(300, p) <= k) for an array of p."""
    p = np.asarray(p, float)
    if k < 0:
        return np.zeros(p.shape)
    i = np.arange(k + 1)
    log_c = np.array([math.lgamma(N_PSEUDO + 1) - math.lgamma(j + 1) - math.lgamma(N_PSEUDO - j + 1) for j in i])
    q = np.clip(p, 1e-300, 1 - 1e-16)[..., None]
    return np.minimum(np.exp(log_c + i * np.log(q) + (N_PSEUDO - i) * np.log1p(-q)).sum(axis=-1), 1.0)


def replica_noise(at: dict, seed: int, low_counts, low_joint: int | None = None, n_errors: int = N_ERRORS, n_redraws: int = N_REDRAWS) -> dict:
    """The chance that a right uncertainty is called low in one test, without and with the noise of the statistical replicas.

    ``at`` is v2_covcmp.rebuild's result on the tested bins. ``low_counts`` (per bin) and ``low_joint`` are the largest low counts of the real test,
    from its own targets, and stay fixed; without ``low_joint`` there is no joint number. Without the noise: the rebuilt matrix is exact, and one set
    of errors from the additive model gives the covered share. With it: the statistical block is replaced ``n_redraws`` times by the sample covariance
    of ``at["n_stat"]`` Gaussian vectors drawn from it. The errors, the other blocks and the chi2 boundary stay. In a bin only sigma changes, in the
    joint test the whole matrix. The result is the mean binomial probability. One generator: the errors first, then the sets in order."""
    C, stat, n, k = at["C"], at["blocks"]["stat"], int(at["n_stat"]), len(at["C"])
    need(len(low_counts) == k and n > 1, "not one low count per tested bin")
    null.check_matched(at["laws"], at["gauss"], C)
    rng, cut = np.random.default_rng(seed), null.chi2_ppf(null.P0, k)
    E = null.simulate(at["laws"], at["gauss"], n_errors, rng)
    size = np.sort(np.abs(E), axis=0)
    lam, V = np.linalg.eigh(stat)
    root = (V * np.sqrt(np.clip(lam, 0, None))).T

    def shares(M):
        need(np.isfinite(M).all() and (np.diag(M) > 0).all(), "a redrawn covariance has a bad entry")
        sigma = np.sqrt(np.diag(M))
        bins = np.array([np.searchsorted(size[:, b], sigma[b], side="right") for b in range(k)]) / n_errors
        if low_joint is None:
            return bins, np.nan
        half = np.linalg.solve(np.linalg.cholesky(M), E.T)
        return bins, float(((half ** 2).sum(axis=0) <= cut).mean())

    exact = shares(C)
    drawn = [shares(C - stat + np.cov(rng.standard_normal((n, k)) @ root, rowvar=False, ddof=1).reshape(k, k)) for _ in range(n_redraws)]
    with_bins = np.array([d[0] for d in drawn])
    out = {"seed": seed, "errors": n_errors, "redraws": n_redraws,
           "bins_without": np.array([binom_below(int(c), exact[0][b]) for b, c in enumerate(low_counts)]).tolist(),
           "bins_with": np.array([binom_below(int(c), with_bins[:, b]).mean() for b, c in enumerate(low_counts)]).tolist(), "joint_without": None, "joint_with": None}
    if low_joint is not None:
        out["joint_without"] = float(binom_below(low_joint, exact[1]))
        out["joint_with"] = float(binom_below(low_joint, np.array([d[1] for d in drawn])).mean())
    return out
