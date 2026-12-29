"""Candidate 10 smooth OmniFold fits on in-memory arrays."""

from contextlib import contextmanager
from ctypes import CDLL, c_int
from dataclasses import dataclass
from operator import index
from threading import RLock
from time import perf_counter

import numpy as np
from scipy.interpolate import BSpline
from scipy.linalg import _fblas, blas
from scipy.linalg.lapack import dposv
from scipy.special import expit


_ITERATIONS = 5
_PAIRS = tuple((i, j) for i in range(5) for j in range(i + 1, 5))
N_COEFFICIENTS = 681
_BLOCK_ROWS = 4096
_PENALTY = 1e-6
_GRADIENT_TOLERANCE = 1e-12
_LOSS_TOLERANCE = 1e-12
_MAX_STEPS = 50
_MAX_HALVINGS = 30
_PERCENTILES = np.array([0.001, 0.2, 0.4, 0.6, 0.8, 0.999])
_BLAS_LOCK = RLock()


class RunStoppedError(RuntimeError):
    """A fit or knot calculation could not proceed."""


@dataclass(frozen=True)
class Knots:
    """Six increasing points per quantity, with shape (5, 6) in each space."""

    reco: np.ndarray
    truth: np.ndarray


@dataclass(frozen=True)
class FitRecord:
    """Coefficients and full penalized gradient in SplineBasis column order.

    Factor extrema refer to the returned factors. Halvings count all accepted
    steps' backtracks.
    """

    coefficients: np.ndarray
    steps: int
    halvings: int
    last_gradient: np.ndarray
    min_factor: float
    max_factor: float
    seconds: float


def _events(values, name):
    values = np.asarray(values)
    if values.ndim != 2 or values.shape[1] != 5:
        raise ValueError(f"{name} must have five columns")
    return values


def _weights(values, size, name):
    values = np.ones(size) if values is None else np.asarray(values, dtype=np.float64)
    if values.shape != (size,):
        raise ValueError(f"{name} must have one entry per event")
    if np.any(values < 0):
        raise RunStoppedError(f"{name}: negative weight")
    if not np.all(np.isfinite(values)):
        raise ValueError(f"{name}: nonfinite weight")
    return values


def _mask(values, size, name):
    values = np.asarray(values)
    if values.shape != (size,) or values.dtype.kind != "b":
        raise ValueError(f"{name} must be a Boolean mask with one entry per event")
    return values


def _columns(q3_w_columns):
    if q3_w_columns is None:
        return ()
    columns = tuple(index(column) for column in q3_w_columns)
    if len(columns) != 2 or len(set(columns)) != 2 or not all(0 <= c < 5 for c in columns):
        raise ValueError("q3_w_columns must identify the two distinct columns q3 and W")
    return columns


def _missing(column, columns, location):
    if column not in columns:
        raise NotImplementedError(
            f"{location}: NaN needs an identified q3 or W column. "
            "Section 1 assigns a lower end only to undefined q3 and W"
        )


def _six_points(values, weights, column, columns, name):
    """The six points of one quantity, by the rules and blind-answer-7.md, points 1 to 3."""
    location = f"{name} knots, column {column}"
    undefined = np.isnan(values)
    if undefined.any():
        _missing(column, columns, location)
        # Left out here. In a fit they get the functions' values at the lower end.
        values, weights = values[~undefined], weights[~undefined]
    if not np.all(np.isfinite(values)):
        raise ValueError(f"{location}: knot inputs must be finite")

    distinct, group = np.unique(values, return_inverse=True)
    mass = np.bincount(group.ravel(), weights, minlength=len(distinct))
    # Every value with more than 5% of the defined events' weight, found once and before rounding.
    kept = mass <= 0.05 * mass.sum()
    distinct, mass = distinct[kept], mass[kept]
    if not len(distinct):
        raise RunStoppedError(f"{location}: no value is left after the 5% rule")
    # The smallest value at which the summed weight reaches each share.
    cumulative = np.cumsum(mass)
    points = distinct[np.searchsorted(cumulative, _PERCENTILES * cumulative[-1], side="left")]
    rounded = np.array([float(f"{point:.4g}") for point in points])
    if np.any(np.diff(rounded) == 0):
        raise RunStoppedError(f"{location}: equal points after rounding. The director decides before use")
    return rounded


@np.errstate(over="ignore", invalid="ignore")
def compute_knots(MCgen, MCreco, pass_reco, pass_truth, w_reco, w_truth, *, q3_w_columns=None):
    """Return reconstructed knots for detected rows and truth knots for truth-selected rows."""
    truth = _events(MCgen, "MCgen")
    reco = _events(MCreco, "MCreco")
    if len(truth) != len(reco):
        raise ValueError("MCgen and MCreco must have the same number of rows")
    detected = _mask(pass_reco, len(reco), "pass_reco")
    selected = _mask(pass_truth, len(truth), "pass_truth")
    reco_weights = _weights(w_reco, len(reco), "w_reco")
    truth_weights = _weights(w_truth, len(truth), "w_truth")
    columns = _columns(q3_w_columns)

    def points(events, mask, weights, name):
        rows = mask & (weights > 0)
        weights = weights[rows]
        if not len(weights) or not np.isfinite(weights.sum()):
            raise ValueError(f"{name} knots require finite positive total weight")
        return np.stack([
            _six_points(events[rows, col], weights, col, columns, name) for col in range(5)
        ])

    return Knots(points(reco, detected, reco_weights, "reco"),
                 points(truth, selected, truth_weights, "truth"))


class SplineBasis:
    """Cubic basis with lexicographic pairs, then singles, then the constant.

    Each pair uses the first quantity's spline index as its outer index.
    Singles are in quantity order. Supply the column indices of q3 and W
    when using NaN to mark those quantities as undefined.
    """

    def __init__(self, knots, *, q3_w_columns=None):
        knots = np.asarray(knots, dtype=np.float64)
        if knots.shape != (5, 6) or not np.all(np.isfinite(knots)):
            raise ValueError("finished knots must be finite with shape (5, 6)")
        if np.any(knots[:, 1:] == knots[:, :-1]):
            raise RunStoppedError("finished knots contain equal points")
        if np.any(knots[:, 1:] < knots[:, :-1]):
            raise ValueError("finished knots must increase within each quantity")
        self._columns = _columns(q3_w_columns)
        self._knots = np.concatenate(
            (np.repeat(knots[:, :1], 3, axis=1), knots, np.repeat(knots[:, -1:], 3, axis=1)),
            axis=1,
        )

    def design_matrix(self, events):
        """Evaluate the 681 functions for one block of rows in float64."""
        events = _events(events, "events").astype(np.float64, copy=False)  # a 32-bit end point lies outside its knots
        rows = len(events)
        result = np.empty((rows, N_COEFFICIENTS), dtype=np.float64)
        if not rows:
            return result
        singles = result[:, 640:680].reshape(rows, 5, 8)
        for column, knots in enumerate(self._knots):
            values = np.clip(events[:, column], knots[0], knots[-1])
            undefined = np.isnan(values)
            if undefined.any():
                _missing(column, self._columns, "spline evaluation")
                values[undefined] = knots[0]
            singles[:, column] = BSpline.design_matrix(values, knots, 3).toarray()

        for pair, (first, second) in enumerate(_PAIRS):
            products = result[:, 64 * pair:64 * (pair + 1)].reshape(rows, 8, 8)
            np.multiply(singles[:, first, :, None], singles[:, second, None, :], out=products)
        result[:, -1] = 1.0
        return result


@contextmanager
def _blas_threads(threads):
    # The numerical kernels all use SciPy's BLAS/LAPACK. Restore its
    # process-wide setting on exit, including when a fit stops with an error.
    with _BLAS_LOCK:
        if threads is None:
            yield
            return
        threads = index(threads)
        if threads < 1:
            raise ValueError("threads must be positive")
        library = CDLL(_fblas.__file__)
        for prefix, suffix in (("scipy_openblas_", ""), ("openblas_", ""), ("openblas_", "64_")):
            get = getattr(library, f"{prefix}get_num_threads{suffix}", None)
            set_count = getattr(library, f"{prefix}set_num_threads{suffix}", None)
            if get is not None and set_count is not None:
                break
        else:
            raise RuntimeError("threads requires SciPy BLAS with OpenBLAS thread control")
        get.argtypes = []
        get.restype = c_int
        set_count.argtypes = [c_int]
        set_count.restype = None
        previous = get()
        set_count(threads)
        try:
            if get() != threads:
                raise ValueError(f"SciPy BLAS cannot use {threads} threads")
            yield
        finally:
            set_count(previous)


def _blocks(events):
    for start in range(0, len(events), _BLOCK_ROWS):
        yield slice(start, start + _BLOCK_ROWS)


@np.errstate(over="ignore", invalid="ignore", under="ignore")
def _objective(blocks, basis, coefficients, normalizer, derivatives):
    gradient = np.zeros(N_COEFFICIENTS) if derivatives else None
    hessian = np.zeros((N_COEFFICIENTS, N_COEFFICIENTS), order="F") if derivatives else None
    loss = 0.0
    for events, negative, positive in blocks:
        for span in _blocks(events):
            design = basis.design_matrix(events[span])
            linear = blas.dgemv(1.0, design.T, coefficients, trans=1)
            target = positive[span]
            if negative is None:
                curvature = np.exp(linear)
                loss += np.sum(curvature - target * linear)
                if derivatives:
                    residual = curvature - target
            else:
                base = negative[span]
                loss += np.sum(base * np.logaddexp(0.0, linear)
                               + target * np.logaddexp(0.0, -linear))
                if derivatives:
                    p, q = expit(linear), expit(-linear)
                    residual = base * p - target * q
                    curvature = (base + target) * p * q
            if derivatives:
                gradient = blas.dgemv(1.0, design.T, residual, beta=1.0,
                                     y=gradient, overwrite_y=1)
                design *= np.sqrt(curvature)[:, None]
                hessian = blas.dsyrk(1.0, design.T, beta=1.0, c=hessian,
                                     lower=1, overwrite_c=1)

    penalized = coefficients[:-1]
    loss = loss / normalizer + (0.5 * _PENALTY) * blas.ddot(penalized, penalized)
    if derivatives:
        gradient /= normalizer
        hessian /= normalizer
        gradient[:-1] += _PENALTY * penalized
        hessian.ravel(order="F")[::N_COEFFICIENTS + 1][:-1] += _PENALTY
    return loss, gradient, hessian


def _need_weight(fit, **sides):
    """Without weight on one side the loss has no minimum at finite coefficients, yet its gradient gets small."""
    for side, total in sides.items():
        if not total > 0:
            raise RunStoppedError(f"{fit}: the {side} have no positive total, so no finite solution exists")


def _acceptable(previous, trial):
    if not np.isfinite(trial):
        return False
    increase = trial - previous
    return increase <= _LOSS_TOLERANCE * abs(previous)      # blind-answer-7.md, point 5


@np.errstate(over="ignore", invalid="ignore", under="ignore")
def _solve(name, blocks, basis, predict, normalizer, start, threads):
    started = perf_counter()
    if not np.isfinite(normalizer) or normalizer <= 0:
        raise ValueError(f"{name}: the loss requires a finite positive normalizer")
    numbers = np.zeros(N_COEFFICIENTS) if start is None else np.array(start, dtype=np.float64)
    if numbers.shape != (N_COEFFICIENTS,) or not np.all(np.isfinite(numbers)):
        raise ValueError(f"{name}: start must contain {N_COEFFICIENTS} finite coefficients")
    halvings = 0

    with _blas_threads(threads):
        for steps in range(_MAX_STEPS + 1):
            loss, gradient, hessian = _objective(blocks, basis, numbers, normalizer, True)
            if not (np.isfinite(loss) and np.all(np.isfinite(gradient))):
                raise RunStoppedError(f"{name}: nonfinite loss or gradient at the current coefficients")
            if np.max(np.abs(gradient)) < _GRADIENT_TOLERANCE:
                break
            if steps == _MAX_STEPS:
                raise RunStoppedError(f"{name}: gradient tolerance not reached in 50 Newton steps")

            _, direction, info = dposv(hessian, -gradient, lower=1, overwrite_a=1, overwrite_b=1)
            if info != 0 or not np.all(np.isfinite(direction)):
                raise RunStoppedError(f"{name}: full Newton system could not be solved")
            for cut in range(_MAX_HALVINGS + 1):
                trial = numbers + direction
                trial_loss, _, _ = _objective(blocks, basis, trial, normalizer, False)
                if _acceptable(loss, trial_loss):
                    numbers = trial
                    halvings += cut
                    break
                direction *= 0.5
            else:
                raise RunStoppedError(f"{name}: loss still nonfinite or growing after 30 halvings")

        factors = np.empty(len(predict))
        for span in _blocks(predict):
            design = basis.design_matrix(predict[span])
            factors[span] = np.exp(blas.dgemv(1.0, design.T, numbers, trans=1))

    if not np.all(np.isfinite(factors) & (factors > 0)):
        raise RunStoppedError(f"{name}: a zero or infinite factor")
    low, high = (float(factors.min()), float(factors.max())) if len(factors) else (np.nan, np.nan)
    record = FitRecord(numbers, steps, halvings, gradient, low, high, perf_counter() - started)
    return factors, record


@np.errstate(over="ignore")
def fit_first(basis, simulated, simulated_weights, measured, measured_weights,
              background, background_weights, *, start=None, threads=None):
    """Fit data versus simulated signal plus background in reconstructed space.

    Return the factors for simulated signal and its fit record.
    """
    simulated = _events(simulated, "simulated")
    measured = _events(measured, "measured")
    background = _events(background, "background")
    simulated_weights = _weights(simulated_weights, len(simulated), "simulated weights")
    measured_weights = _weights(measured_weights, len(measured), "measured weights")
    background_weights = _weights(background_weights, len(background), "background weights")
    blocks = ((simulated, simulated_weights, np.zeros(len(simulated))),
              (background, background_weights, np.zeros(len(background))),
              (measured, np.zeros(len(measured)), measured_weights))
    normalizer = simulated_weights.sum() + background_weights.sum() + measured_weights.sum()
    if not len(simulated):
        raise ValueError("first fit requires detected signal events")
    _need_weight("first fit", simulated=simulated_weights.sum() + background_weights.sum(),
                 measured=measured_weights.sum())
    return _solve("first fit", blocks, basis, simulated, normalizer, start, threads)


def fit_missed(basis, detected, targets, missed, *, start=None, threads=None):
    """Fit detected truth rows once each and return factors for missed truth rows.

    Without missed rows the fit runs all the same (blind-answer-7.md, point 4),
    returns no factor, and its record's extrema are NaN.
    """
    detected = _events(detected, "detected truth")
    missed = _events(missed, "missed truth")
    targets = _weights(targets, len(detected), "missed-event targets")
    _need_weight("missed-event fit", targets=targets.sum())
    return _solve("missed-event fit", ((detected, None, targets),), basis, missed,
                  len(detected), start, threads)


@np.errstate(over="ignore")
def fit_last(basis, truth, original_weights, new_weights, *, start=None, threads=None):
    """Fit reweighted versus original truth and return a factor per truth row."""
    truth = _events(truth, "truth")
    original_weights = _weights(original_weights, len(truth), "original truth weights")
    new_weights = _weights(new_weights, len(truth), "new truth weights")
    normalizer = original_weights.sum() + new_weights.sum()
    _need_weight("last fit", original=original_weights.sum(), new=new_weights.sum())
    blocks = ((truth, original_weights, new_weights),)
    return _solve("last fit", blocks, basis, truth, normalizer, start, threads)


def _order(size, order, name):
    if order is None:
        return np.arange(size)
    order = np.asarray(order)
    if size == 0 and order.shape == (0,):
        return order.astype(np.intp)
    if order.shape != (size,) or order.dtype.kind not in "iu":
        raise ValueError(f"{name} must be a permutation of the input row indices")
    if (order.min() < 0 or order.max() >= size
            or not np.all(np.bincount(order.astype(np.intp)) == 1)):
        raise ValueError(f"{name} must be a permutation of the input row indices")
    return order


@np.errstate(over="ignore", invalid="ignore", under="ignore")
def omnifold_loop(MCgen, MCreco, measured, pass_reco, pass_truth, meas_pass_reco, *,
                  knots, background, background_weights, MCgen_weights=None,
                  MCreco_weights=None, measured_weights=None, q3_w_columns=None,
                  simulation_order=None, measured_order=None, background_order=None,
                  starts=None, records=None, threads=None):
    """Run five iterations and return (pull, push) in original truth-selection order.

    Background consists of the selected reconstructed rows, with shape (0, 5)
    when there are none. The three optional permutations use the indices of
    their respective input arrays.
    Supply starts as a mapping keyed by (zero-based iteration, fit name), with
    names 'first', 'missed' and 'last'. Omitted starts use zero in iteration 0
    and that fit's previous solution thereafter. Pass a list as records to collect
    the three FitRecords for each completed iteration, in fit order.
    """
    MCgen = _events(MCgen, "MCgen")
    MCreco = _events(MCreco, "MCreco")
    measured = _events(measured, "measured")
    background = _events(background, "background")
    if len(MCgen) != len(MCreco):
        raise ValueError("MCgen and MCreco must have the same number of rows")
    selected = _mask(pass_truth, len(MCgen), "pass_truth")
    detected = _mask(pass_reco, len(MCreco), "pass_reco")
    measured_selected = _mask(meas_pass_reco, len(measured), "meas_pass_reco")
    truth_weights = _weights(MCgen_weights, len(MCgen), "MCgen weights")
    reco_weights = _weights(MCreco_weights, len(MCreco), "MCreco weights")
    measured_weights = _weights(measured_weights, len(measured), "measured weights")
    background_weights = _weights(background_weights, len(background), "background weights")
    sim_rows = _order(len(MCgen), simulation_order, "simulation_order")
    data_rows = _order(len(measured), measured_order, "measured_order")
    bg_rows = _order(len(background), background_order, "background_order")

    sim_rows = sim_rows[selected[sim_rows]]
    data_rows = data_rows[measured_selected[data_rows]]
    detected = detected[sim_rows]
    signal_rows = sim_rows[detected]
    reco = MCreco[signal_rows]
    truth = MCgen[sim_rows]
    detected_truth, missed_truth = truth[detected], truth[~detected]
    reco_weights = reco_weights[signal_rows]
    truth_weights = truth_weights[sim_rows]
    measured, measured_weights = measured[data_rows], measured_weights[data_rows]
    background, background_weights = background[bg_rows], background_weights[bg_rows]
    reco_basis = SplineBasis(knots.reco, q3_w_columns=q3_w_columns)
    truth_basis = SplineBasis(knots.truth, q3_w_columns=q3_w_columns)
    starts = {} if starts is None else starts
    previous = dict.fromkeys(("first", "missed", "last"))
    push = np.ones(len(truth))
    factors = np.empty(len(truth))

    for iteration in range(_ITERATIONS):
        factors[detected], first = fit_first(
            reco_basis, reco, push[detected] * reco_weights, measured, measured_weights,
            background, background_weights, start=starts.get((iteration, "first"), previous["first"]),
            threads=threads,
        )
        factors[~detected], missed = fit_missed(
            truth_basis, detected_truth, factors[detected], missed_truth,
            start=starts.get((iteration, "missed"), previous["missed"]), threads=threads,
        )
        pull = push * factors
        push, last = fit_last(
            truth_basis, truth, truth_weights, pull * truth_weights,
            start=starts.get((iteration, "last"), previous["last"]), threads=threads,
        )
        previous.update(first=first.coefficients, missed=missed.coefficients, last=last.coefficients)
        if records is not None:
            records.append((first, missed, last))

    if simulation_order is not None:
        file_order = np.argsort(sim_rows)
        return pull[file_order], push[file_order]
    return pull, push
