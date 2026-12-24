"""Stay-positive refinement with pinned random Fourier features."""

import os
from numbers import Integral

import numpy as np
from scipy.optimize import linprog, minimize
from scipy.special import expit


class SRFFRefusal(ValueError):
    """The inputs or solver outcome do not permit an S-RFF fit."""


_THREAD_VARIABLES = ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS")
OVERLAP_K = 2048
OVERLAP_SEED = 20261221


def draw_frequencies(n_axes, D, seed):
    """Draw bandwidth-one frequencies and phases in pinned generator order."""
    rng = np.random.default_rng(seed)
    freq = rng.standard_normal((D, n_axes))
    phase = rng.uniform(0.0, 2.0 * np.pi, D)
    return freq, phase


def _finite_float64(name, value):
    try:
        array = np.asarray(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise SRFFRefusal(f"{name} must contain float64 values") from exc
    if array.dtype.type is not np.float64 or not np.isfinite(array).all():
        raise SRFFRefusal(f"{name} must contain finite float64 values")
    return array


def _positive_integer(value):
    return isinstance(value, Integral) and not isinstance(value, bool) and value > 0


def _check_threads(threads):
    if not _positive_integer(threads):
        raise SRFFRefusal("threads must be a positive integer")
    for variable in _THREAD_VARIABLES:
        try:
            configured = os.environ[variable]
        except KeyError as exc:
            raise SRFFRefusal(f"{variable} must be set to {threads}") from exc
        if configured != str(threads):
            raise SRFFRefusal(f"{variable} must be set to {threads}")


def _check_overlap(z, positive, *, overlap_info: dict | None = None):
    """Refuse unless the class convex hulls in z intersect; contact counts.

    Documented limit: the check is relative to the per-axis span, with a
    HiGHS primal feasibility tolerance of 1e-10. In the LP, a gap below about
    1e-10 * span or one lost in float64 when the min-shift is >= 2**53 * gap
    can count as contact. Production |z| stays small via the pinned template
    standardization.

    SRFF-OVERLAP-1221 allows a strict axis gap to refuse first and a verified
    subsample certificate to accept. Otherwise the original full LP decides.
    If the full LP hangs at large N, the job reaches its wall limit as
    INCOMPLETE without an overlap decision.
    """
    n_rows = z.shape[0]
    if isinstance(overlap_info, dict):
        overlap_info.update(k=OVERLAP_K, seed=OVERLAP_SEED, n_rows=n_rows)

    # A strict gap along any axis certifies disjointness even below the LP tolerance.
    pos_z, neg_z = z[positive], z[~positive]
    if np.any(pos_z.max(axis=0) < neg_z.min(axis=0)) or np.any(neg_z.max(axis=0) < pos_z.min(axis=0)):
        if isinstance(overlap_info, dict):
            overlap_info["overlap_path"] = "axis_gap"
        raise SRFFRefusal("the class convex hulls do not intersect")
    del pos_z, neg_z

    # Documented limit: a gap below ~1e-10 * span (HiGHS tolerance, span-relative)
    # or lost to float64 at a min-shift >= 2**53 * gap counts as contact (accepted).
    # An invertible affine rescaling of each axis preserves hull intersection.
    # Halve extreme coordinates before taking a range to keep it finite.
    with np.errstate(under="ignore"):
        largest = np.max(np.abs(z), axis=0)
        coordinates = z * np.where(largest > np.finfo(np.float64).max / 2, 0.5, 1.0)
        coordinates -= coordinates.min(axis=0)
        span = coordinates.max(axis=0)
        coordinates /= np.where(span > 0.0, span, 1.0)

    # Find nonnegative convex coefficients for each class with equal barycenters.
    a_eq = np.vstack((positive, ~positive, coordinates.T))
    a_eq[2:, ~positive] *= -1.0
    b_eq = np.zeros(a_eq.shape[0], dtype=np.float64)
    b_eq[:2] = 1.0
    del coordinates

    rng = np.random.default_rng(OVERLAP_SEED)
    class_rows = [np.flatnonzero(positive), np.flatnonzero(~positive)]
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
    except (TypeError, ValueError, RuntimeError, ArithmeticError, np.linalg.LinAlgError):
        pass  # Let the full LP decide when the sample can't supply a certificate.

    if isinstance(overlap_info, dict):
        overlap_info["overlap_path"] = "full"
    try:
        result = linprog(
            np.zeros(z.shape[0], dtype=np.float64),
            A_eq=a_eq,
            b_eq=b_eq,
            bounds=(0.0, None),
            method="highs",
            options={"primal_feasibility_tolerance": 1e-10},
        )
    except (ArithmeticError, RuntimeError, ValueError) as exc:
        raise SRFFRefusal("convex hull overlap solver failed") from exc
    if result.status == 2:
        raise SRFFRefusal("the class convex hulls do not intersect")
    if not result.success:
        raise SRFFRefusal(f"convex hull overlap solver failed: {result.message}")


def _objective(params, phi, label_sign, v, lam):
    beta = params[:-1]
    margins = label_sign * (phi @ beta + params[-1])
    logloss = np.logaddexp(0.0, -margins)
    loss = v @ logloss + (lam / 2.0) * (beta @ beta)

    residual = -(v * label_sign) * expit(-margins)
    gradient = np.empty_like(params)
    gradient[:-1] = phi.T @ residual + lam * beta
    gradient[-1] = residual.sum()
    return loss, gradient


def refine_stay_positive_srff(
    feat, signed_w, *, mean, sd, freq, phase, lam, threads, tol, max_iter,
    overlap_info: dict | None = None,
):
    """Fit S-RFF and return the refined weights, probabilities, and clipped share.

    SUM_i v_i * logloss_i + (lam / 2) * ||beta||^2, intercept excluded.

    Use pinned standardization and Fourier features. Normalize the absolute
    signed weights to mean one for the fit. The iteration cap and thread count
    are positive integers. Raise SRFFRefusal if validation or either solve fails.

    Each of OMP_NUM_THREADS, OPENBLAS_NUM_THREADS and MKL_NUM_THREADS must equal
    str(threads) exactly. See _check_overlap for the overlap ruling and its
    span-relative tolerance. If supplied, overlap_info records the decision
    path, sample size limit, seed, and row count. A hanging full LP ends at the
    job's wall limit as INCOMPLETE without an overlap decision.

    HiGHS uses SciPy's default threading independently of the environment
    settings above. The LP only decides overlap and does not enter the fit.
    """
    feat = _finite_float64("feat", feat)
    signed_w = _finite_float64("signed_w", signed_w)
    mean = _finite_float64("mean", mean)
    sd = _finite_float64("sd", sd)
    freq = _finite_float64("freq", freq)
    phase = _finite_float64("phase", phase)
    lam = _finite_float64("lam", lam)
    tol = _finite_float64("tol", tol)
    if lam.ndim != 0 or lam <= 0.0:
        raise SRFFRefusal("lam must be a positive scalar")
    if tol.ndim != 0 or tol < 0.0:
        raise SRFFRefusal("tol must be a nonnegative scalar")
    if not _positive_integer(max_iter):
        raise SRFFRefusal("max_iter must be a positive integer")
    _check_threads(threads)

    if feat.ndim != 2 or freq.ndim != 2:
        raise SRFFRefusal("feat and freq must be matrices")
    n_rows, n_axes = feat.shape
    D = freq.shape[0]
    if (
        n_axes == 0 or D == 0 or freq.shape[1] != n_axes
        or signed_w.shape != (n_rows,) or phase.shape != (D,)
        or mean.shape != (n_axes,) or sd.shape != (n_axes,)
    ):
        raise SRFFRefusal("incompatible S-RFF input shapes")
    if np.any(sd <= 0.0):
        raise SRFFRefusal("sd must be positive on every axis")

    absolute_w = np.abs(signed_w)
    if np.any(absolute_w == 0.0):
        raise SRFFRefusal("signed weights must be nonzero")
    positive = signed_w > 0.0
    if not positive.any() or positive.all():
        raise SRFFRefusal("each class must have positive total weight")

    with np.errstate(over="ignore", under="ignore"):
        weight_mean = absolute_w.mean()
        if np.finfo(np.float64).tiny <= weight_mean < np.inf:
            v = absolute_w / weight_mean
        else:
            scaled = absolute_w / absolute_w.max()
            v = scaled / scaled.mean()
    if np.any(v == 0.0):
        raise SRFFRefusal("normalized weights must be representable as positive float64")

    with np.errstate(over="ignore", invalid="ignore"):
        z = (feat - mean) / sd
    if not np.isfinite(z).all():
        raise SRFFRefusal("standardized features must be finite")
    _check_overlap(z, positive, overlap_info=overlap_info)

    with np.errstate(over="ignore", invalid="ignore"):
        angles = z @ freq.T + phase
    if not np.isfinite(angles).all():
        raise SRFFRefusal("Fourier feature angles must be finite")
    phi = np.sqrt(2.0 / D) * np.cos(angles)
    label_sign = np.where(positive, 1.0, -1.0)

    try:
        result = minimize(
            _objective,
            np.zeros(D + 1, dtype=np.float64),
            args=(phi, label_sign, v, lam.item()),
            method="L-BFGS-B",
            jac=True,
            options={"ftol": tol.item(), "gtol": tol.item(), "maxiter": int(max_iter)},
        )
    except (ArithmeticError, RuntimeError, ValueError) as exc:
        raise SRFFRefusal("L-BFGS-B failed") from exc
    if result.nit >= max_iter:
        raise SRFFRefusal("L-BFGS-B reached max_iter")
    if not result.success or not np.isfinite(result.x).all():
        raise SRFFRefusal(f"L-BFGS-B failed: {result.message}")

    with np.errstate(over="ignore", invalid="ignore"):
        logits = phi @ result.x[:-1] + result.x[-1]
    if not np.isfinite(logits).all():
        raise SRFFRefusal("L-BFGS-B produced non-finite logits")
    g = np.clip(expit(logits), 1e-6, 1.0 - 1e-6)
    signed_ratio = 2.0 * g - 1.0
    w_refined = absolute_w * np.maximum(0.0, signed_ratio)
    frac_clipped = np.mean(signed_ratio < 0.0)
    return w_refined, g, frac_clipped
