#!/usr/bin/env python3
"""MET arms: Tier 3's traced unfold with two new arms, and the sums per fine truth cell.

Declaration (sha256 ``DECLARATION_SHA256``): "does the weight transfer from detected to missed events work?", section 2.
"Detected" and "missed" events pass the truth selection and do, or don't, pass the reconstruction selection.

THE LOOP IS NOT RE-IMPLEMENTED, and Tier 3's code is not copied. ``traced_unfold`` calls ``t3p_arms.traced_unfold_arm``
with its tracer class rebound to ``MetTracer``; the bitwise rebuild of w_pull and w_push at every iteration and Tier 3's
own arm checks are inherited. B0, MO and OP run Tier 3's code and nothing else. The new arms:

* ``OD``: new_w = r / w_push on detected events, handed to the loop as it is. (OP hands it over as a probability
  p / (1 - p), which the loop clips at 1e-6 and which loses about q x 1e-16 of a factor q: above q of order 1e4 that
  breaks the 1e-12 of section 6.) The loop fits the regressor to those values, and its prediction on missed events is
  not touched.
* ``CA``: the regressor is fitted as usual. A missed event in a fine cell with at least ``MIN_DETECTED`` detected events
  gets m_D / w_push, with m_D the detected events' mean w_pull in that cell, weighted by w_truth and
  w_pull = w_push x new_w (new_w: the regressor's own fit target). In other cells, and off the grid, the regressor's
  value stays. CA reads no true weight.

MEASURES: one unfold's weights per fine truth cell. CANNOT AUTHORIZE: a reading, an estimator change (OD, MO and OP use
the truth), or any statement about data.
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np

_ND = Path(__file__).resolve().parents[1]
for _p in (_ND, _ND / "tier3"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))
import t3p_arms as A  # noqa: E402
from s5e_trace import TraceError, binned  # noqa: E402

DECLARATION_SHA256 = "1fc9f2c603d1f3e2288a26a945ada94275406154f9c177f58cb69d8eeb20ba3c"
NEW_ARMS = ("OD", "CA")
TRACED_ARMS = ("B0", "OD", "CA", "MO", "OP")
ITERS = {"B0": 5, "OD": 5, "CA": 5, "MO": 5, "OP": 2, "B0u": 5}  # B0u: B0 without the tracer
MIN_DETECTED = 20
ARM_TOL = 1e-12  # OD: |w_pull / r - 1| per detected event; CA: |w_pull - m_D| per missed event of a supported cell
SUM_RTOL = 1e-10  # the fine-cell sums against the event totals and against Tier 3's sixteen cells
SIDES = ("det", "miss")


def cell_sums(cell: np.ndarray, w: np.ndarray, n: int) -> np.ndarray:
    """``s5e_trace.binned`` (cell -1 is left out) without its accumulated rounding.

    Why: adding N terms one by one can lose N x u of the sum (u = 2^-53 = 1.1e-16). Equal weights do lose a good part
    of it: 1e-11 at a million events, above the 1e-12 the arms must meet.
    How: each weight is split into a multiple of ``unit`` and a rest of at most unit / 2. With |w| <= 2^e, fewer than
    2^b weights and unit = 2^(e + b - 52), the multiples add up exactly. In a cell of N events with mean weight m, the
    rests lose at most N x u x (N x unit / 2), which is N x u x 2^(b - 52) x (2^(e - 1) / m) of the cell's sum. For
    b = 24 (16.4 million rows) that is 4e-19 x (largest weight / m) at a million events in the cell and 7e-18 x the same
    with all of them in one cell: under 1e-13 up to a ratio of 1e4.
    So a sum is good to about 2u, and a ratio of two sums of products to about 6u = 7e-16, plus that rest."""
    w = np.asarray(w, float)
    top = float(np.max(np.abs(w), initial=0.0))
    if not 0 < top < math.inf:
        return binned(cell, w, n)
    unit = 2.0 ** (math.frexp(top)[1] + len(w).bit_length() - 52)
    whole = np.round(w / unit) * unit
    return binned(cell, whole, n) + binned(cell, w - whole, n)


class MetWrapped(A.ArmWrapped):
    """``ArmWrapped``, plus OD's factor for the detected events."""

    def exact_new_w(self, X):
        """OD: r / w_push on step 1's rows. The clip count is that of OP's form, which would have clipped them."""
        t = self._tracer
        q = t.oracle_new_w(pass_side=True)
        if len(q) != len(X):
            raise TraceError("OD: the oracle does not match step 1's rows")
        p = q / (1.0 + q)
        t.count_clip("step1", np.column_stack([1.0 - p, p]))
        t.nw_pass = np.array(q, copy=True)  # replaced by the regressor's target, made from q by the loop, when it runs
        return q


def reweight_for_od(original):
    """``omnifold_nn_core._reweight`` that takes OD's step-1 factor as it is; step 2 goes to the original."""
    def _reweight(events, clf):
        return clf.exact_new_w(events) if clf._role == "step1" else original(events, clf)
    return _reweight


class _Seen:
    """The regressor, keeping what it predicted, so that a check can compare it with what the loop received."""

    def __init__(self, inner):
        self.inner, self.out = inner, None

    def predict(self, X):
        out = self.inner.predict(X)
        self.out = np.array(out, dtype=float, copy=True)
        return out


class MetTracer(A.ArmTracer):
    """``ArmTracer`` for the five traced arms. ``tflat`` is each pass-truth row's fine truth cell, -1 off the grid."""

    def __init__(self, ctx: dict, callback, arm: str, r: np.ndarray, tflat: np.ndarray, ncell: int):
        if arm not in TRACED_ARMS:
            raise ValueError(f"unknown arm {arm!r}")
        # Tier 3's __init__ accepts its own arms only; the real name is set right after it
        super().__init__(ctx, callback, "B0" if arm in NEW_ARMS else arm, r)
        self.arm = arm
        self.tflat, self.ncell = np.asarray(tflat), int(ncell)
        if self.tflat.shape != (self.n,):
            raise TraceError("the fine cells do not match the pass-truth rows")
        n_det = np.bincount(self.tflat[self.pr & (self.tflat >= 0)], minlength=self.ncell)
        self.supported = n_det >= MIN_DETECTED
        # the missed events CA changes: on the grid, in a supported cell (index -1 is masked by the first condition)
        self.averaged = (self.tflat >= 0) & self.supported[self.tflat] & ~self.pr
        self.raw = None
        self.evidence.update(arm=arm, fill_is_regressors=[], max_abs_ca=[], ca_missed_kept=None)

    def factory(self, original):
        make_t3 = super().factory(original)

        def make(kind, nvars, seed=None):
            return tuple(MetWrapped(self, w._role, w._inner) for w in make_t3(kind, nvars, seed=seed))
        return make

    # -- the interventions -----------------------------------------------------------------------
    def detected_mean(self, w_pull_det: np.ndarray) -> np.ndarray:
        """m_D per fine cell: the detected events' mean w_pull weighted by w_truth; NaN where they hold no weight."""
        cell, w = self.tflat[self.pr], self.w_truth[self.pr]
        den = cell_sums(cell, w, self.ncell)
        num = cell_sums(cell, w * w_pull_det, self.ncell)
        return np.divide(num, den, out=np.full(self.ncell, np.nan), where=den > 0)

    def on_predict(self, role, X, inner):
        seen = _Seen(inner)
        out = super().on_predict(role, X, seen)
        if role != "reg":
            return out
        self.raw = seen.out  # None if the arm never asked the regressor (MO, OP)
        if self.arm == "CA":
            m_det = self.detected_mean(self.w_push[self.pr] * self.nw_pass)  # nw_pass: the regressor's fit target
            out = np.array(out, dtype=float, copy=True)
            use = self.averaged[~self.pr]
            out[use] = m_det[self.tflat[self.averaged]] / self.w_push[self.averaged]
            if not np.all(np.isfinite(out)):
                raise TraceError("CA: a supported cell's detected events hold no weight")
            self.fill = np.array(out, copy=True)
        return out

    # -- the arm's control, at every iteration ----------------------------------------------------
    def arm_check(self, k, w_pull, w_push, new_w):
        if self.arm not in NEW_ARMS:
            super().arm_check(k, w_pull, w_push, new_w)
            return
        ev, fail = self.evidence, ~self.pr
        if self.arm == "OD":
            dev = float(np.max(np.abs(w_pull[self.pr] / self.r[self.pr] - 1.0), initial=0.0))
            ev["max_rel_oracle"].append(dev)
            kept = fail
        else:
            m_det = self.detected_mean(w_pull[self.pr])
            on = self.averaged
            dev = float(np.max(np.abs(w_pull[on] - m_det[self.tflat[on]]))) if on.any() else 0.0
            ev["max_abs_ca"].append(dev)
            kept = fail & ~on
            ev["ca_missed_kept"] = int(kept.sum())
        if not dev <= ARM_TOL:
            raise TraceError(f"{self.arm}: iteration {k}: the arm's rule is off by {dev:.3e}")
        # without a missed event the loop does not ask the regressor, and there is nothing to compare
        same = not fail.any() or (self.raw is not None and new_w[kept].tobytes() == self.raw[kept[fail]].tobytes())
        ev["fill_is_regressors"].append(bool(same))
        if not same:
            raise TraceError(f"{self.arm}: iteration {k}: a missed event that keeps the regressor's value has another")
        self.raw = None


class MetRecorder(A.ArmRecorder):
    """``ArmRecorder`` plus, for detected and missed events apart, the sums per fine truth cell (``met_probe``'s
    docstring names every array)."""

    def __init__(self, unf_in: dict, r: np.ndarray, M16: np.ndarray, fm: np.ndarray, iters: int):
        super().__init__(unf_in, r, M16, fm, iters)
        self.fm = np.asarray(fm)
        self.side = {"det": self.pr, "miss": ~self.pr}
        self.sums, self.max_rel_close = {}, 0.0
        for s, sel in self.side.items():
            cell = self.tflat[sel]
            self.sums[f"n_{s}"] = np.bincount(cell[cell >= 0], minlength=self.ncell).astype(np.int64)
            self.sums[f"n_off_{s}"] = np.array(int(np.sum(cell < 0)), np.int64)
            for name, w in (("wt", self.wt), ("wtr", self.wt * self.r)):
                self.sums[f"{name}_{s}"], self.sums[f"{name}_off_{s}"] = self.split(w, sel)
            self.sums[f"wtpull_{s}"] = np.zeros((iters, self.ncell))
            self.sums[f"wtpull_off_{s}"] = np.zeros(iters)

    def split(self, w: np.ndarray, sel: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """One side's sum per fine cell and off the grid; refuses if the two don't add up to the events' total."""
        cells = cell_sums(self.tflat[sel], w[sel], self.ncell)
        off = np.array(float(np.sum(w[sel & (self.tflat < 0)])))
        total = float(np.sum(w[sel]))
        dev = abs(float(cells.sum() + off) / total - 1.0) if total else abs(float(cells.sum() + off))
        self.max_rel_close = max(self.max_rel_close, dev)
        if not dev <= SUM_RTOL:
            raise TraceError(f"the fine-cell sums miss the events' total by {dev:.3e}")
        return cells, off

    def on_iteration(self, k, w_pull, w_push, new_w):
        super().on_iteration(k, w_pull, w_push, new_w)
        for s, sel in self.side.items():
            self.sums[f"wtpull_{s}"][k - 1], self.sums[f"wtpull_off_{s}"][k - 1] = self.split(self.wt * w_pull, sel)

    def arrays(self, tracer: MetTracer) -> dict:
        return {**super().arrays(tracer), **self.sums, "completeness": self.comp.ravel(order="C"),
                "flux": np.asarray(self.flux, float), "data_pot": np.array(self.pot), "n_nucleons": np.array(self.nn),
                "cell_of_fine": self.fm.astype(np.int64)}


def to_cells(p, s: np.ndarray) -> np.ndarray:
    """A sum of w_truth x weight per fine cell as the sixteen cells' cross sections (cm^2 per nucleon), with a product's
    own completeness, flux, targets and exposure. The bin volume of ``xsec_nd`` and that of the cell matrix cancel. A
    fine cell without completeness adds nothing, as in the extraction."""
    comp, fm = np.asarray(p["completeness"]), np.asarray(p["cell_of_fine"])
    flux = np.repeat(np.asarray(p["flux"]), comp.size // len(p["flux"]))  # flux is per pT bin, the grid's first axis
    d = comp * flux * float(p["n_nucleons"]) * float(p["data_pot"])
    x = np.divide(np.asarray(s, float) * 1e4, d, out=np.zeros(comp.size), where=d > 0)
    return np.bincount(fm[fm >= 0], weights=x[fm >= 0], minlength=A.N_CELLS)


def traced_unfold(unf_in: dict, recorder: MetRecorder, seed: int, threads: int, iters: int, arm: str,
                  r_rows: np.ndarray) -> tuple[np.ndarray, list, MetTracer]:
    """``t3p_arms.traced_unfold_arm``, unchanged, building ``MetTracer`` where it names ``ArmTracer``. For OD alone the
    loop's ``_reweight`` takes the factor as it is."""
    saved = A.ArmTracer, A.onc._reweight
    A.ArmTracer = lambda ctx, callback, arm_, r: MetTracer(ctx, callback, arm_, r, recorder.tflat, recorder.ncell)
    if arm == "OD":
        A.onc._reweight = reweight_for_od(A.onc._reweight)
    try:
        return A.traced_unfold_arm(unf_in, recorder, seed, threads, iters, arm, r_rows)
    finally:
        A.ArmTracer, A.onc._reweight = saved
