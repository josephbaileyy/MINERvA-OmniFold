#!/usr/bin/env python3
"""The four changes to the unfolding loop that the loop tests try (hub/loop-tests-20261224/DECLARATION.md).

THE LOOP IS NOT RE-IMPLEMENTED. As in ``t3p_arms`` and ``met_arms``, the loop is ``omnifold_nn_core.omnifold_loop`` and gets
thin wrappers around its three estimators. Tier 3's rebuild of w_pull and w_push at every iteration, bit for bit, is
inherited. Three of the changes act on what the last fit (role "step2") receives or returns:

* ``true_weights``: every event's w_pull is its true weight r (Tier 3's arm OP), so only the last fit's error is left.
* ``continued``: in iteration k the last fit compares the simulation at w_truth x w_push(k-1) with the one at
  w_truth x w_pull(k), and w_push(k) = w_push(k-1) x its answer. Iteration 1 is today's fit, bit for bit.
* ``last``: another model in place of today's 100 trees with 8 leaves (``LAST``).

The others change the inputs, before the loop: ``change_start`` (test A), ``widen`` (test D: more columns for step 1 only,
because the loop hands MCreco and the measured rows to step 1 alone) and ``more_protons`` (test D's fourth truth).

MEASURES: one unfold on simulated truths. CANNOT AUTHORIZE: a change of the method, or any statement about data.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

_ND = Path(__file__).resolve().parents[1]
for _p in (_ND, _ND / "tier3", _ND / "missed_event"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))
import met_arms as MA  # noqa: E402
import s5p_universe  # noqa: E402  (prior_inputs: how a starting simulation is changed)
import t3p_arms as A  # noqa: E402
from s5e_trace import TraceError, flat_index, reweight_like_loop  # noqa: E402

ROLES = ("step1", "step2", "reg")
TREES = {"small": (100, 8), "large": (400, 31)}  # (trees, leaves)
LAST = ("small", "large", "large_regression", "net", "net_regression")
MIN_WEIGHT = 1e-6  # a regression's smallest weight: the loop's own clip on p has the same effect for a classifier
PROTON_BASE = 1.3
FITTED = ("n_epochs", "best_epoch", "train_loss", "validation_loss", "n_parameters", "seconds")  # read back from a network
SUM_RTOL = 1e-9
SHUFFLE_SEED = 20261224


UNDEFINED = -9999.0  # how the event file stores a true value that doesn't exist (2,801 of its rows)


def defined(X: np.ndarray) -> np.ndarray:
    """A network's input: an undefined value becomes its column's smallest defined one. A network rescales its columns, and
    a few values of -9999 would squeeze all others together. Trees don't care and keep the file's values. Such events are in
    no fine cell."""
    X = np.array(X, copy=True)
    for c in range(X.shape[1]):
        bad = X[:, c] == UNDEFINED
        if bad.any():
            if bad.all():
                raise TraceError(f"column {c} has no defined value")
            X[bad, c] = X[~bad, c].min()
    return X


def _as_proba(w: np.ndarray) -> np.ndarray:
    p = w / (1.0 + w)
    return np.column_stack([1.0 - p, p])


class LoopWrapped(A.ArmWrapped):
    """``ArmWrapped`` whose step 2 may be continued, or fitted by another model.

    For step 2 the loop's own LightGBM object stays in place for ``get_params`` and ``set_params``, which
    ``s5c_unfold.unfold`` sets and checks; a model that isn't that object is made at the fit from the same settings."""

    def fit(self, X, y, sample_weight=None):
        t = self._tracer
        t.seen_columns[self._role].append(int(np.shape(X)[1]))
        if self._role != "step2":
            return super().fit(X, y, sample_weight=sample_weight)
        t.on_fit("step2", X, y, sample_weight)  # checks the loop's own weights and rebuilds w_pull
        n, w_pull = t.n, t._pending[0]
        if t.net is not None:
            t.undefined.append(int(np.sum(np.any(np.asarray(X[:n]) == UNDEFINED, axis=1))))
            X = defined(X)
        w = np.asarray(sample_weight)
        base = t.w_push if t.continued and t.k else None
        if base is not None:
            w = np.concatenate([t.w_truth * base, w[n:]])
        self.model = t.last_model(self._inner)
        if t.last.endswith("regression"):
            if not np.array_equal(X[:n], X[n:]):
                raise TraceError("step 2's two halves are not the same events")
            self.model.fit(X[:n], w_pull, sample_weight=t.w_truth)
        else:
            self.model.fit(X, y, sample_weight=w)
        t.note_model(self.model)
        return self

    def predict_proba(self, X):
        t = self._tracer
        if self._role != "step2":
            return super().predict_proba(X)
        if t.net is not None:
            X = defined(X)
        if t.last.endswith("regression"):
            w = np.asarray(self.model.predict(X), float)
            t.low.append(int(np.sum(w < MIN_WEIGHT)))
            out = _as_proba(np.maximum(w, MIN_WEIGHT))
        else:
            out = self.model.predict_proba(X)
        if t.continued and t.k:
            t.count_clip("step2_factor", out)
            out = _as_proba(t.w_push * reweight_like_loop(out))
        t.count_clip("step2", out)
        t.on_proba("step2", out)
        if t.nothing_to_find:
            t.from_one.append(float(np.max(np.abs(t.w_push - 1.0))))
        return out


class LoopTracer(A.ArmTracer):
    """``ArmTracer`` with the changes of the last fit. ``net``: makes a new network, for ``last`` = net or net_regression."""

    def __init__(self, ctx: dict, callback, r: np.ndarray, true_weights: bool = False, continued: bool = False,
                 last: str = "small", net=None):
        if last not in LAST:
            raise ValueError(f"unknown last fit {last!r}")
        if last.startswith("net") != (net is not None):
            raise ValueError("a network needs its maker, and nothing else takes one")
        if continued and last.endswith("regression"):
            raise ValueError("a continued last fit is a classifier")
        super().__init__(ctx, callback, "OP" if true_weights else "B0", r)
        self.true_weights, self.continued, self.last, self.net = bool(true_weights), bool(continued), last, net
        self.seen_columns = {role: [] for role in ROLES}
        self.low, self.models, self.undefined, self.from_one = [], [], [], []
        self.nothing_to_find = self.true_weights and net is None and bool(np.all(self.r == 1.0))  # LightGBM then stops after one empty tree
        self.clip["step2_factor"] = []

    def factory(self, original):
        make_t3 = super().factory(original)

        def make(kind, nvars, seed=None):
            return tuple(LoopWrapped(self, w._role, w._inner) for w in make_t3(kind, nvars, seed=seed))
        return make

    def last_model(self, inner):
        """The model of this iteration's last fit. Trees take the loop's own settings, the thread count included."""
        if self.net is not None:
            return self.net()
        if self.last == "small":
            return inner
        n, leaves = TREES["large"]
        settings = {**inner.get_params(), "n_estimators": n, "num_leaves": leaves}
        if self.last == "large":
            return type(inner)(**settings)
        from lightgbm import LGBMRegressor
        return LGBMRegressor(**{k: v for k, v in settings.items() if k not in ("class_weight", "objective")})

    def note_model(self, model) -> None:
        """What was really fitted, read back from the fitted object."""
        rec = {"class": type(model).__name__}
        if hasattr(model, "booster_"):
            trees = model.booster_.dump_model()["tree_info"]
            rec.update(trees=len(trees), num_leaves=int(model.get_params()["num_leaves"]),
                       most_leaves=max(int(x["num_leaves"]) for x in trees))
        else:
            rec["settings"] = {k: v for k, v in sorted(model.get_params().items())}
            rec.update({k: getattr(model, k + "_") for k in FITTED if hasattr(model, k + "_")})
        self.models.append(rec)

    def record(self) -> dict:
        return {**self.evidence, "true_weights": self.true_weights, "continued": self.continued, "last": self.last,
                "columns": self.seen_columns, "below_min_weight": self.low, "undefined_rows": self.undefined, "models": self.models,
                "last_from_one": self.from_one,
                "factor_clip": self.clip["step2_factor"], "trace_checks": self.checks}


def traced_unfold(unf_in: dict, recorder, seed: int, threads: int, iters: int, r_rows: np.ndarray, **change):
    """``t3p_arms.traced_unfold_arm``, unchanged, building ``LoopTracer`` where it names ``ArmTracer``. The label it gets is
    not one of its arms, so its own rule that OP needs a second iteration doesn't apply; the check w_pull = r does."""
    saved = A.ArmTracer
    A.ArmTracer = lambda ctx, callback, _label, r: LoopTracer(ctx, callback, r, **change)
    try:
        return A.traced_unfold_arm(unf_in, recorder, seed, threads, iters, "loop-tests", r_rows)
    finally:
        A.ArmTracer = saved


# ------------------------------------------------------------------------------------------- changes of the inputs
def change_start(exp: dict, r: np.ndarray) -> dict:
    """The unfolding half at another starting simulation: ``s5p_universe.prior_inputs``, unchanged. Refuses if a weight isn't
    positive, or if a fine cell's efficiency moves by more than ``SUM_RTOL``."""
    r = np.asarray(r, float)
    if r.shape != (len(exp["MCgen"]),) or not np.all(np.isfinite(r)) or np.any(r <= 0):
        raise TraceError("a start needs one finite positive weight per event of the unfolding half")
    out = s5p_universe.prior_inputs(exp, r)
    before, after = completeness(exp), completeness(out)
    on = before > 0
    dev = float(np.max(np.abs(after[on] / before[on] - 1.0), initial=0.0))
    if not dev <= SUM_RTOL or np.any(after[~on] != 0):
        raise TraceError(f"the change of the start moved an efficiency by {dev:.3e}")
    return out


def completeness(d: dict) -> np.ndarray:
    m = np.asarray(d["pass_truth"], bool)
    edges = d["edges"]
    dn = np.asarray(d["denom_nd"], float).ravel(order="C")
    of = MA.cell_sums(flat_index(np.asarray(d["MCgen"])[m], edges), np.asarray(d["w_truth"], float)[m], dn.size)
    return np.divide(of, dn, out=np.zeros(dn.size), where=dn > 0)


def widen(inputs: dict, bkg: dict, extra: np.ndarray) -> tuple[dict, dict]:
    """Two more detector-level columns for every simulated event. A fake-data event takes its own along, because
    ``build_pseudo`` cuts it from MCreco. The background's columns are placeholders: these runs have no background."""
    reco, extra = np.asarray(inputs["MCreco"]), np.asarray(extra)
    det = np.asarray(inputs["pass_reco"], bool)
    if extra.shape != (len(reco), 2):
        raise TraceError(f"the extra columns have the shape {extra.shape}, not two for each of {len(reco)} events")
    if not np.all(np.isfinite(extra[det])):
        raise TraceError("a detected event has an extra column that is not finite")
    extra = np.where(np.isfinite(extra), extra, 0.0).astype(reco.dtype)
    b = np.asarray(bkg["bkg_reco"])
    return (dict(inputs, MCreco=np.column_stack([reco, extra])),
            dict(bkg, bkg_reco=np.column_stack([b, np.zeros((len(b), 2), b.dtype)])))


def _generator(seed: int):
    """Not ``default_rng``: while the noise-free fake data are built, the runner swaps that name for a stand-in without draws."""
    return np.random.Generator(np.random.PCG64(seed))


def shuffled(extra: np.ndarray, pass_reco: np.ndarray, seed: int = SHUFFLE_SEED) -> np.ndarray:
    """The same pairs of values, handed out at random among the detected events."""
    out, det = np.array(extra, copy=True), np.flatnonzero(pass_reco)
    out[det] = out[_generator(seed).permutation(det)]
    return out


def true_columns(inputs: dict, columns=(3, 4)) -> np.ndarray:
    """True q3 and true W as the extra columns. Refuses if a detected event has no true values."""
    det, tru = (np.asarray(inputs[k], bool) for k in ("pass_reco", "pass_truth"))
    if np.any(det & ~tru):
        raise TraceError(f"{int(np.sum(det & ~tru))} detected events do not pass the truth selection")
    return np.asarray(inputs["MCgen"])[:, list(columns)]


def more_protons(n_protons: np.ndarray, inputs: dict, half: np.ndarray) -> np.ndarray:
    """1.3^(number of stored true protons), scaled so that in each half every fine cell of the five observables keeps its
    total; the events off the grid together keep theirs. So the true cross section is the starting simulation's in both
    halves. Events that fail the truth selection keep the weight 1."""
    n_protons, half = np.asarray(n_protons), np.asarray(half, bool)
    m, w = np.asarray(inputs["pass_truth"], bool), np.asarray(inputs["w_truth"], float)
    if n_protons.shape != m.shape or np.any(n_protons < 0) or not np.all(n_protons == np.round(n_protons)):
        raise TraceError("the proton numbers are not one whole number per event")
    shape = tuple(len(e) - 1 for e in inputs["edges"])
    size = int(np.prod(shape)) + 1
    r = np.ones(len(m))
    for side in (half, ~half):
        sel = m & side
        cell = flat_index(np.asarray(inputs["MCgen"])[sel], inputs["edges"]) + 1  # 0: off the grid
        raw = PROTON_BASE ** n_protons[sel].astype(float)
        old, new = MA.cell_sums(cell, w[sel], size), MA.cell_sums(cell, w[sel] * raw, size)
        r[sel] = raw * np.divide(old, new, out=np.ones(size), where=new > 0)[cell]
        kept = MA.cell_sums(cell, w[sel] * r[sel], size)
        dev = float(np.max(np.abs(np.divide(kept, old, out=np.ones(size), where=old > 0) - 1.0)))
        if not dev <= SUM_RTOL:
            raise TraceError(f"a fine cell's total moved by {dev:.3e}")
    return r


__all__ = ["LAST", "LoopTracer", "change_start", "completeness", "more_protons", "shuffled", "traced_unfold", "true_columns", "widen"]
