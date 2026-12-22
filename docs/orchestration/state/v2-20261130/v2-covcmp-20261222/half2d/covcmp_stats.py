"""V2-COVCMP section 3, items 1 and 2: the per-bin bias, its standard error and the spread of one set of
pseudo-experiments at one tune. Both halves (the projection's and the separate 2D result's) call these functions.

X and T are (pseudo-experiments x bins): the unfolded value and the truth of the SAME pseudo-experiment. Bias takes X
before the two scoring steps (lateral shifts, 1.4% normalization); spread takes X after them. The caller passes the
right one.

MEASURES: arithmetic on arrays handed in. CANNOT AUTHORIZE: opening a file or stating a result.
"""
from __future__ import annotations

import numpy as np


class Refusal(RuntimeError):
    pass


def _pair(X, T) -> tuple[np.ndarray, np.ndarray]:
    X, T = np.asarray(X, np.float64), np.asarray(T, np.float64)
    if X.ndim != 2 or X.shape != T.shape or X.shape[0] < 2:
        raise Refusal(f"X {X.shape} and T {T.shape} must be one same (pseudo-experiments x bins) shape")
    if not (np.isfinite(X).all() and np.isfinite(T).all()):
        raise Refusal("a value is not finite")
    if not (T.mean(axis=0) > 0).all():
        raise Refusal("a bin's mean truth is not positive")
    return X, T


def bias(X, T) -> tuple[np.ndarray, np.ndarray]:
    """(b, its standard error) per bin: b = mean(X - T) / mean(T).

    The truth differs between pseudo-experiments, so b is a ratio of two means. Its standard error is the usual one for
    a ratio: the standard deviation (n - 1) of (X - T) - b T, over sqrt(n) mean(T)."""
    X, T = _pair(X, T)
    D, m = X - T, T.mean(axis=0)
    b = D.mean(axis=0) / m
    return b, (D - b * T).std(axis=0, ddof=1) / np.sqrt(X.shape[0]) / m


def spread(X, T) -> np.ndarray:
    """The standard deviation (n - 1) of X - T over mean(T), per bin."""
    X, T = _pair(X, T)
    return (X - T).std(axis=0, ddof=1) / T.mean(axis=0)
