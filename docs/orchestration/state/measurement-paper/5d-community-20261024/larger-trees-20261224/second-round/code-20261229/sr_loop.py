#!/usr/bin/env python3
"""The unfolding loop with more columns: for the first fit (methods 1 and 1 + 3), for the last fit and the fit for missed events (3 and 1 + 3).

THE LOOP IS NOT RE-IMPLEMENTED. It is ``omnifold_nn_core.omnifold_loop``, seen through ``lp_arms.LoopTracer``, whose checks stay. More detector
columns lie in MCreco and in the measured rows, which the loop hands to the first fit alone. More true columns are added inside the wrappers of
the other two fits; the loop's own MCgen keeps its five columns, so the extraction sums over them.

EVERY EXTRA COLUMN OF EVERY FIT is compared, by checksum, with the columns' file at the same events: ``first_rows`` and ``true_rows`` are worked
out here from the event numbers, and not taken from what the loop received.

MEASURES: one unfold on simulated truths. CANNOT AUTHORIZE: a change of the method, or any statement about data.
"""
from __future__ import annotations

import hashlib
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
if str(HERE.parents[7] / "nd-unfolding/loop_tests") not in sys.path:
    sys.path.insert(0, str(HERE.parents[7] / "nd-unfolding/loop_tests"))
import lp_arms as LA  # noqa: E402
from lp_arms import A, MA  # noqa: E402
from s5e_trace import TraceError, flat_index  # noqa: E402

FIVE = 5
SHUFFLE_SEED = 1
NEUTRON_BASE, NEUTRON_UNIT, NEUTRON_MOST = 1.3, 0.2, 5.0  # 1.3^(energy / 0.2 GeV, at most 5)


def digest(x) -> str:
    """Of the values as float32: the files hold float32, and a fit may be given them as float64."""
    return hashlib.sha256(np.ascontiguousarray(np.asarray(x, np.float32)).tobytes()).hexdigest()


class Wide(LA.LoopWrapped):
    def _with(self, X, what):
        t = self._tracer
        if t.true is None or self._role == "step1":
            return X
        X, more = np.asarray(X), t.true_rows(self._role, what)
        if len(more) != len(X):
            raise TraceError(f"{self._role}: {len(more)} rows of true columns for {len(X)} events")
        return np.column_stack([X, more.astype(X.dtype)])

    def fit(self, X, y, sample_weight=None):
        X = self._with(X, "fit")
        self._tracer.check_columns(self._role, "fit", X)
        return super().fit(X, y, sample_weight=sample_weight)

    def predict_proba(self, X):
        X = self._with(X, "ask")
        self._tracer.check_columns(self._role, "ask", X)
        return super().predict_proba(X)

    def predict(self, X):
        X = self._with(X, "ask")
        self._tracer.check_columns(self._role, "ask", X)
        return super().predict(X)


class WideTracer(LA.LoopTracer):
    """``first``: what the first fit's extra columns must be, simulation then fake data, or None. ``true``: the true columns of the loop's
    simulated events, or None. Both in the loop's own order: the unfolded half's events that pass the truth selection."""

    def __init__(self, ctx, callback, r, first=None, true=None):
        super().__init__(ctx, callback, r)
        self.first, self.true = first, None if true is None else np.asarray(true, np.float32)
        if self.true is not None and (self.true.ndim != 2 or len(self.true) != self.n or not np.all(np.isfinite(self.true))):
            raise TraceError("the true columns are not one finite row per simulated event")
        self.seen = {}
        self.want = {}
        if first is not None:
            mc, fake = (np.asarray(x, np.float32) for x in first)
            self.want.update({("step1", "fit"): digest(np.concatenate([mc, fake])), ("step1", "ask"): digest(mc)})
        if self.true is not None:
            self.want.update({(role, what): digest(self.true_rows(role, what)) for role in ("step2", "reg") for what in ("fit", "ask")})

    def true_rows(self, role, what):
        t = self.true
        if role == "reg":
            return t[self.pr] if what == "fit" else t[~self.pr]
        return np.concatenate([t, t]) if what == "fit" else t

    def check_columns(self, role, what, X):
        extra = np.asarray(X)[:, FIVE:]
        want = self.want.get((role, what))
        if (want is None) != (extra.shape[1] == 0):
            raise TraceError(f"{role}: {extra.shape[1]} extra columns")
        if want is not None:
            if digest(extra) != want:
                raise TraceError(f"{role}: an extra column isn't the file's at the same events")
            self.seen[role, what] = self.seen.get((role, what), 0) + 1

    def factory(self, original):
        make_lp = super().factory(original)

        def make(kind, nvars, seed=None):
            return tuple(Wide(self, w._role, w._inner) for w in make_lp(kind, nvars, seed=seed))
        return make

    def note_model(self, model) -> None:
        super().note_model(model)
        self.models[-1]["splits_by_column"] = [int(x) for x in model.booster_.feature_importance("split")]

    def record(self):
        return {**super().record(), "extra_columns_checked": {f"{r} {w}": n for (r, w), n in sorted(self.seen.items())},
                "extra_columns_sha256": {f"{r} {w}": h for (r, w), h in sorted(self.want.items())}}


def traced_unfold(unf_in: dict, recorder, seed: int, threads: int, iters: int, r_rows, first=None, true=None):
    """``lp_arms.traced_unfold`` with ``WideTracer``. ``true`` has one row per event of ``unf_in``; the loop drops those that fail the truth
    selection, and so does this function. In every iteration each fit's columns are checked, or there is no result."""
    if true is not None:
        true = np.asarray(true)[np.asarray(unf_in["pass_truth"], bool)]
    saved = A.ArmTracer
    A.ArmTracer = lambda ctx, callback, _label, r: WideTracer(ctx, callback, r, first, true)
    try:
        xs, params, tracer = A.traced_unfold_arm(unf_in, recorder, seed, threads, iters, "second-round", r_rows)
    finally:
        A.ArmTracer = saved
    if tracer.seen != dict.fromkeys(tracer.want, iters):
        raise TraceError(f"extra columns were checked {tracer.seen}, not {iters} times each")
    return xs, params, tracer


# ------------------------------------------------------------------------------------------- the inputs
def shuffled(columns: np.ndarray, side: np.ndarray, seed: int = SHUFFLE_SEED) -> np.ndarray:
    """The same rows, handed out at random among the detected events of each half by itself; one order for all columns together."""
    columns, side = np.asarray(columns), np.asarray(side, bool)
    if len(columns) != len(side):
        raise TraceError("not one row per detected event")
    out, rng = np.array(columns, copy=True), LA._generator(seed)
    for half in (True, False):
        rows = np.flatnonzero(side == half)
        out[rows] = columns[rng.permutation(rows)]
    return out


def widen(inputs: dict, bkg: dict, columns: np.ndarray) -> tuple[dict, dict, np.ndarray]:
    """MCreco with more columns; ``columns`` has one row per DETECTED event. Undetected events get zeros, and so do the background's rows:
    these runs have no background. Also returns the columns for every event."""
    reco, det, columns = np.asarray(inputs["MCreco"]), np.asarray(inputs["pass_reco"], bool), np.asarray(columns)
    if columns.ndim != 2 or len(columns) != det.sum() or not np.all(np.isfinite(columns)):
        raise TraceError("not one finite row of columns per detected event")
    every = np.zeros((len(reco), columns.shape[1]), np.float32)
    every[det] = columns
    b = np.asarray(bkg["bkg_reco"])
    return (dict(inputs, MCreco=np.column_stack([reco, every.astype(reco.dtype)])),
            dict(bkg, bkg_reco=np.column_stack([b, np.zeros((len(b), columns.shape[1]), b.dtype)])), every)


def fake_data_rows(inputs: dict, half: np.ndarray, r: np.ndarray, obs: np.ndarray) -> np.ndarray:
    """The event numbers behind the noise-free fake data's rows, in their order: the detected events of the fake-data half with a positive
    weight, inside the window. Refuses unless the five observables agree with ``obs`` bit for bit."""
    from s5n_pseudo import fid_mask
    rows = np.flatnonzero(np.asarray(half, bool) & np.asarray(inputs["pass_reco"], bool))
    rows = rows[2.0 * np.asarray(inputs["w_reco"])[rows] * np.asarray(r)[rows] > 0]
    five = np.asarray(inputs["MCreco"])[:, :FIVE]
    rows = rows[fid_mask(five[rows], inputs["edges"])]
    if five[rows].tobytes() != np.ascontiguousarray(np.asarray(obs)[:, :FIVE]).tobytes():
        raise TraceError("the fake data's rows are not the events that they should be")
    return rows


def first_rows(inputs: dict, every: np.ndarray, half: np.ndarray, rows: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """What the first fit must see: the unfolded half's detected events, then the fake data."""
    side = ~np.asarray(half, bool) & np.asarray(inputs["pass_truth"], bool) & np.asarray(inputs["pass_reco"], bool)
    return every[side], every[rows]


def harder_neutrons(energy: np.ndarray, inputs: dict, half: np.ndarray) -> np.ndarray:
    """1.3^(the stored neutrons' summed kinetic energy / 0.2 GeV, at most 5), scaled as ``lp_arms.more_protons`` scales: in each half every
    fine cell of the five observables keeps its total. Events that fail the truth selection keep the weight 1."""
    energy, half = np.asarray(energy, float), np.asarray(half, bool)
    m, w = np.asarray(inputs["pass_truth"], bool), np.asarray(inputs["w_truth"], float)
    if energy.shape != m.shape or not np.all(np.isfinite(energy)) or np.any(energy < 0):
        raise TraceError("the neutrons' energy is not one number of at least 0 per event")
    raw_all = NEUTRON_BASE ** np.minimum(energy / NEUTRON_UNIT, NEUTRON_MOST)
    size, r = int(np.prod([len(e) - 1 for e in inputs["edges"]])) + 1, np.ones(len(m))
    for side in (half, ~half):
        sel = m & side
        cell = flat_index(np.asarray(inputs["MCgen"])[sel], inputs["edges"]) + 1  # 0: off the grid
        old, new = MA.cell_sums(cell, w[sel], size), MA.cell_sums(cell, w[sel] * raw_all[sel], size)
        r[sel] = raw_all[sel] * np.divide(old, new, out=np.ones(size), where=new > 0)[cell]
        kept = MA.cell_sums(cell, w[sel] * r[sel], size)
        dev = float(np.max(np.abs(np.divide(kept, old, out=np.ones(size), where=old > 0) - 1.0)))
        if not dev <= LA.SUM_RTOL:
            raise TraceError(f"a fine cell's total moved by {dev:.3e}")
    return r


def constant(n: int) -> np.ndarray:
    return np.zeros((n, 4), np.float32)
