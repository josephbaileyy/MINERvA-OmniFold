#!/usr/bin/env python3
"""B2C5's matched-covariance check in the chi-square's metric (DECLARATION.md section 3, rev 4).

The covariance actually sampled for a (binning, prediction) pair is S = R R^T + sum over laws of each law's draw
covariance, with R the Gaussian's clipped factor and each law a ``fd_1b_null.Discrete``. The graded matrix is
C_eff, as a float64 array. The check whitens the discrepancy S - C_eff on C_eff's correlation scale, over the modes
``fd_1b_null.chi2_nonnull`` keeps, and requires its spectral norm to be at most ``TOL``.

S is never formed as a float sum. A law whose covariance is far below an entry's ulp is lost from that sum while its
shifts stay in the draw, and along a low-variance direction such losses can add up to more than ``TOL`` (the rev 3
narrow read's K = 16 case: 1.46e-6). Instead, the difference S - C_eff is accumulated term by term, one factor
column or one law support point at a time: each product is error-free (Dekker's split) and the running sum is
double-double (Knuth's two-sum). Only the finished difference is rounded to float64 and whitened.

MEASURES: arithmetic on supplied factors, laws and the graded matrix. CANNOT AUTHORIZE: a grade, or any change to a
block.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

_ND = Path(__file__).resolve().parent
if str(_ND) not in sys.path:
    sys.path.insert(0, str(_ND))
import fd_1b_null as fn  # noqa: E402

TOL = 1e-6
RANK_REL = fn.RANK_REL
_SPLIT = 134217729.0                      # 2**27 + 1


class Refusal(RuntimeError):
    pass


def _two_sum(a, b):
    s = a + b
    bb = s - a
    return s, (a - (s - bb)) + (b - bb)


def _split(a):
    c = _SPLIT * a
    hi = c - (c - a)
    return hi, a - hi


def _two_prod(a, b):
    p = a * b
    ah, al = _split(a)
    bh, bl = _split(b)
    return p, ((ah * bh - p) + ah * bl + al * bh) + al * bl


def _terms(R, laws):
    """(weight, vector) pairs whose weighted outer products sum to S: each factor column at weight 1, each law's
    support points at their probabilities, and minus the outer product of each law's residual mean."""
    for k in range(R.shape[1]):
        yield 1.0, R[:, k]
    for law in laws:
        for p, v in zip(law.probs, law.values):
            yield float(p), v
        yield -1.0, law.probs @ law.values


def discrepancy(R: np.ndarray, laws: list, C_eff: np.ndarray) -> np.ndarray:
    """S - C_eff, accumulated term by term in double-double and rounded once to float64."""
    s = -np.array(C_eff, dtype=np.float64)
    c = np.zeros_like(s)
    for w, x in _terms(np.asarray(R, np.float64), laws):
        x = np.asarray(x, np.float64)
        hi, lo = _two_prod(x[:, None], x[None, :])
        ph, pl = _two_prod(w, hi)
        s, e = _two_sum(s, ph)
        c += e + pl + w * lo
    return s + c


def whitened_miss(R: np.ndarray, laws: list, C_eff: np.ndarray, rank_rel: float = RANK_REL) -> float | None:
    """Spectral norm of Lambda_e^-1/2 W^T D^-1/2 (S - C_eff) D^-1/2 W Lambda_e^-1/2, with C_eff's correlation
    matrix = W Lambda_e W^T over the modes above rank_rel times its largest. None if a diagonal entry of C_eff is not
    positive (the check is not formed; the module then withholds the pair as not conditioned). Refusal if C_eff or the
    whitened discrepancy has a non-finite entry."""
    C = np.asarray(C_eff, np.float64)
    if not np.all(np.isfinite(C)):
        raise Refusal("C_eff has a non-finite entry")
    diag = np.diag(C)
    if not np.all(diag > 0):
        return None
    d = np.sqrt(diag)
    lam, W = np.linalg.eigh(C / d[:, None] / d[None, :])
    keep = lam > rank_rel * lam.max()
    A = (W[:, keep] / np.sqrt(lam[keep])) / d[:, None]
    M = A.T @ discrepancy(R, laws, C) @ A
    if not np.all(np.isfinite(M)):
        raise Refusal("the whitened discrepancy has a non-finite entry")
    return float(np.linalg.norm(M, 2))


def check_whitened(R: np.ndarray, laws: list, C_eff: np.ndarray, tol: float = TOL) -> float | None:
    """The check's outcome: the norm if it is at most tol; None if not formed; Refusal (a STOP) otherwise,
    a non-finite norm included."""
    m = whitened_miss(R, laws, C_eff)
    if m is None:
        return None
    if not np.isfinite(m) or m > tol:
        raise Refusal(f"the sampled covariance misses C_eff by {m:.3e} in the chi-square's metric (tolerance {tol:g})")
    return m
