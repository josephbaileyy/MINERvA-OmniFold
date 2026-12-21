"""Additive and pairwise cubic B-spline refinement of signed weights."""

import os
from itertools import combinations
from operator import index

import numpy as np
from scipy.interpolate import BSpline
from scipy.optimize import linprog, minimize
from scipy.special import expit


class SPLRefusal(ValueError):
    """The inputs or solver results do not permit an S-SPL fit."""


_THREAD_VARS = ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS")
_SOLVER_ERRORS = (TypeError, ValueError, RuntimeError, ArithmeticError, np.linalg.LinAlgError)
OVERLAP_K = 2048
OVERLAP_SEED = 20261221


def _float64_array(value, name):
    try:
        array = np.asarray(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise SPLRefusal(f"{name} must be a finite float64 array") from exc
    if array.dtype != np.float64 or not np.isfinite(array).all():
        raise SPLRefusal(f"{name} must be a finite float64 array")
    return array


def _finite_scalar(value, name):
    if type(value) not in (int, float, np.float64):
        raise SPLRefusal(f"{name} must be a finite float64 scalar")
    try:
        value = float(value)
    except OverflowError as exc:
        raise SPLRefusal(f"{name} must be a finite float64 scalar") from exc
    if not np.isfinite(value):
        raise SPLRefusal(f"{name} must be a finite float64 scalar")
    return value


def _integer(value, name, minimum):
    try:
        if isinstance(value, (bool, np.bool_)):
            raise TypeError
        value = index(value)
    except TypeError as exc:
        raise SPLRefusal(f"{name} must be an integer") from exc
    if value < minimum:
        raise SPLRefusal(f"{name} must be at least {minimum}")
    return value


def _require_increasing(knots, name):
    if np.any(knots[1:] <= knots[:-1]):
        raise SPLRefusal(f"{name} must be strictly increasing on every axis")


def template_knots(template_feat, n_knots):
    """Return per-axis linear quantiles at evenly spaced probabilities from 0 to 1."""
    n_knots = _integer(n_knots, "n_knots", 2)
    feat = _float64_array(template_feat, "template_feat")
    if feat.ndim != 2 or not all(feat.shape):
        raise SPLRefusal("template_feat must have shape (n, n_axes) with nonzero dimensions")

    probabilities = np.linspace(0.0, 1.0, n_knots)
    with np.errstate(over="ignore", invalid="ignore"):
        knots = np.quantile(feat, probabilities, axis=0, method="linear")
    # Halving before interpolation avoids overflow across the float64 range.
    for axis in np.flatnonzero(~np.isfinite(knots).all(axis=0)):
        knots[:, axis] = 2.0 * np.quantile(
            0.5 * feat[:, axis], probabilities, method="linear"
        )
    _require_increasing(knots, "template knots")
    return knots


def _require_overlap(feat, labels, *, overlap_info: dict | None = None):
    """Require class hull overlap within the 1e-10 span-relative tolerance.

    SRFF-OVERLAP-1221 allows a verified subsample certificate to accept.
    Otherwise the original full LP and its post-checks decide. If the full LP
    hangs at large N, the job reaches its wall limit as INCOMPLETE without
    an overlap decision.
    """
    n_rows = feat.shape[0]
    if isinstance(overlap_info, dict):
        overlap_info.update(k=OVERLAP_K, seed=OVERLAP_SEED, n_rows=n_rows)

    lower = feat.min(axis=0)
    upper = feat.max(axis=0)
    with np.errstate(over="ignore"):
        scale = np.where(np.isinf(upper - lower), 0.5, 1.0)
    lower = lower * scale
    span = upper * scale - lower
    # Constant axes contribute only zero coordinates to the equalities.
    scaled = (feat * scale - lower) / np.where(span > 0.0, span, 1.0)

    # Each class supplies a convex combination with the same coordinates.
    a_eq = np.vstack((scaled.T * np.where(labels, 1.0, -1.0), labels, ~labels))
    b_eq = np.zeros(a_eq.shape[0], dtype=np.float64)
    b_eq[-2:] = 1.0
    del scaled

    rng = np.random.default_rng(OVERLAP_SEED)
    class_rows = [np.flatnonzero(labels), np.flatnonzero(~labels)]
    columns = np.sort(np.concatenate([
        rng.choice(rows, OVERLAP_K, replace=False) if rows.size > OVERLAP_K else rows
        for rows in class_rows
    ]))
    del class_rows
    try:
        sample_result = linprog(
            np.zeros(columns.size, dtype=np.float64),
            A_eq=a_eq[:, columns],
            b_eq=b_eq,
            bounds=(0.0, None),
            method="highs",
            options={"primal_feasibility_tolerance": 1e-10},
        )
        # The primal vector must certify overlap independently of solver status.
        x = getattr(sample_result, "x", None)
        if np.shape(x) == columns.shape and np.isfinite(x).all():
            x_pad = np.zeros(n_rows, dtype=np.float64)
            x_pad[columns] = np.maximum(x, 0.0)
            with np.errstate(over="ignore", invalid="ignore"):
                residual = np.max(np.abs(a_eq @ x_pad - b_eq))
            del x_pad
            if residual <= 1e-10:
                if isinstance(overlap_info, dict):
                    overlap_info["overlap_path"] = "subsample"
                return
    except _SOLVER_ERRORS:
        pass  # Let the full LP decide when the sample can't supply a certificate.

    if isinstance(overlap_info, dict):
        overlap_info["overlap_path"] = "full"
    try:
        result = linprog(
            np.zeros(feat.shape[0], dtype=np.float64),
            A_eq=a_eq,
            b_eq=b_eq,
            bounds=(0.0, None),
            method="highs",
            options={"primal_feasibility_tolerance": 1e-10},
        )
    except _SOLVER_ERRORS as exc:
        raise SPLRefusal("convex hull feasibility solver failed") from exc
    if getattr(result, "status", None) == 2:
        raise SPLRefusal("class convex hulls do not intersect")
    if not result.success:
        raise SPLRefusal("convex hull feasibility solver failed")
    x, fun = getattr(result, "x", None), getattr(result, "fun", None)
    if x is None or fun is None or not np.isfinite(x).all() or not np.isfinite(fun):
        raise SPLRefusal("convex hull feasibility solver returned a non-finite result")
    # HiGHS can drop small matrix entries. Check the original equalities.
    if not np.allclose(a_eq @ x, b_eq, rtol=0.0, atol=1e-10):
        raise SPLRefusal("convex hull feasibility solver returned an infeasible solution")


def _cubic_basis(x, knots):
    x = np.clip(x, knots[0], knots[-1])
    with np.errstate(over="ignore"):
        if np.isinf(knots[-1] - knots[0]):
            x, knots = 0.5 * x, 0.5 * knots
        elif knots[-1] - knots[0] < np.finfo(np.float64).tiny:
            # Scale a subnormal knot range so spline arithmetic can use its gaps.
            _, exponent = np.frexp(np.max(np.abs(knots)))
            x, knots = np.ldexp(x, -exponent), np.ldexp(knots, -exponent)
    clamped_knots = np.pad(knots, (3, 3), mode="edge")
    return BSpline.design_matrix(x, clamped_knots, 3).toarray()


def _design_matrix(feat, axis_knots, pair_knots):
    n_rows, n_axes = feat.shape
    pairs = list(combinations(range(n_axes), 2))
    design = np.empty((n_rows, 1 + 10 * n_axes + 36 * len(pairs)), dtype=np.float64)
    design[:, 0] = 1.0
    column = 1
    for axis in range(n_axes):
        design[:, column:column + 10] = _cubic_basis(feat[:, axis], axis_knots[:, axis])
        column += 10

    if pairs:
        bases = [_cubic_basis(feat[:, axis], pair_knots[:, axis]) for axis in range(n_axes)]
        for first, second in pairs:
            block = design[:, column:column + 36].reshape(n_rows, 6, 6)
            np.multiply(bases[first][:, :, None], bases[second][:, None, :], out=block)
            column += 36
    return design


def _loss_gradient(beta, design, signs, fit_weights, lam):
    negative_margin = -signs * (design @ beta)
    slopes = beta[1:]
    loss = fit_weights @ np.logaddexp(0.0, negative_margin)
    loss += (lam / 2.0) * (slopes @ slopes)
    gradient = design.T @ (-signs * fit_weights * expit(negative_margin))
    gradient[1:] += lam * slopes
    return loss, gradient


def _fit(design, signs, fit_weights, lam, tol, max_iter):
    try:
        result = minimize(
            _loss_gradient,
            np.zeros(design.shape[1], dtype=np.float64),
            args=(design, signs, fit_weights, lam),
            method="L-BFGS-B",
            jac=True,
            options={"ftol": tol, "gtol": tol, "maxiter": max_iter},
        )
    except _SOLVER_ERRORS as exc:
        raise SPLRefusal("L-BFGS-B failed") from exc
    iterations = getattr(result, "nit", None)
    if iterations is not None and iterations >= max_iter:
        raise SPLRefusal("L-BFGS-B stopped at max_iter")
    if not result.success:
        raise SPLRefusal("L-BFGS-B failed")
    values = (iterations, *(getattr(result, name, None) for name in ("x", "fun", "jac")))
    if any(value is None or not np.isfinite(value).all() for value in values):
        raise SPLRefusal("L-BFGS-B returned a non-finite result")
    return result.x


def refine_stay_positive_spl(
    feat, signed_w, *, axis_knots, pair_knots, lam, threads, tol, max_iter,
    overlap_info: dict | None = None,
):
    """Fit a stay-positive reweighting with pinned cubic B-splines.

    The design has an intercept, all 10 cubic B-splines per axis from the
    eight axis knots, and all 36 tensor products of the six cubic B-splines
    per axis pair i < j from the four pair knots per axis. The first and last
    knots are boundaries of multiplicity four, the others are interior knots,
    and coordinates outside each knot range clamp to the nearest boundary.
    The design width is 1 + 10*d + 36*C(d, 2) for d axes.

    With labels given by signed_w > 0 and v = abs(signed_w)/mean(abs(signed_w)),
    the objective is sum_i v_i * logloss_i + (lam / 2) * ||beta||^2, where
    logloss_i is the logistic loss and beta excludes the intercept.

    Return (w_refined, g, frac_clipped). The fitted probability g is clipped
    to [1e-6, 1 - 1e-6] before computing w_refined = abs(signed_w) *
    max(0, 2*g - 1). frac_clipped is the fraction of rows with 2*g - 1 < 0.

    See _require_overlap for the overlap ruling and its span-relative tolerance.
    If supplied, overlap_info records the decision path, sample size limit,
    seed, and row count. A hanging full LP ends at the job's wall limit as
    INCOMPLETE without an overlap decision.
    """
    threads = _integer(threads, "threads", 1)
    for name in _THREAD_VARS:
        if os.environ.get(name) != str(threads):
            raise SPLRefusal(f"{name} must equal {str(threads)!r}")
    lam = _finite_scalar(lam, "lam")
    if lam <= 0.0:
        raise SPLRefusal("lam must be positive")
    tol = _finite_scalar(tol, "tol")
    if tol <= 0.0:
        raise SPLRefusal("tol must be positive")
    max_iter = _integer(max_iter, "max_iter", 1)

    feat = _float64_array(feat, "feat")
    signed_w = _float64_array(signed_w, "signed_w")
    if feat.ndim != 2 or not all(feat.shape):
        raise SPLRefusal("feat must have shape (n, n_axes) with nonzero dimensions")
    n_rows, n_axes = feat.shape
    if signed_w.shape != (n_rows,):
        raise SPLRefusal("signed_w must have shape (n,)")
    axis_knots = _float64_array(axis_knots, "axis_knots")
    pair_knots = _float64_array(pair_knots, "pair_knots")
    if axis_knots.shape != (8, n_axes) or pair_knots.shape != (4, n_axes):
        raise SPLRefusal("axis_knots and pair_knots must have shapes (8, n_axes) and (4, n_axes)")
    _require_increasing(axis_knots, "axis_knots")
    _require_increasing(pair_knots, "pair_knots")

    abs_w = np.abs(signed_w)
    if np.any(abs_w == 0.0):
        raise SPLRefusal("signed_w must contain no zero weights")
    labels = signed_w > 0.0
    with np.errstate(over="ignore"):
        mean_weight = abs_w.mean()
    if np.isinf(mean_weight):
        mean_weight = (abs_w / abs_w.max()).mean() * abs_w.max()
    fit_weights = abs_w / mean_weight
    if fit_weights[labels].sum() <= 0.0 or fit_weights[~labels].sum() <= 0.0:
        raise SPLRefusal("both classes must have positive total weight")

    _require_overlap(feat, labels, overlap_info=overlap_info)
    try:
        design = _design_matrix(feat, axis_knots, pair_knots)
    except _SOLVER_ERRORS as exc:
        raise SPLRefusal("B-spline basis evaluation failed") from exc
    if not np.isfinite(design).all():
        raise SPLRefusal("B-spline basis contains non-finite values")

    signs = np.where(labels, 1.0, -1.0)
    beta = _fit(design, signs, fit_weights, lam, tol, max_iter)
    logits = design @ beta
    if not np.isfinite(logits).all():
        raise SPLRefusal("fitted logits are non-finite")
    g = np.clip(expit(logits), 1e-6, 1.0 - 1e-6)
    factor = 2.0 * g - 1.0
    return abs_w * np.maximum(0.0, factor), g, np.mean(factor < 0.0)
