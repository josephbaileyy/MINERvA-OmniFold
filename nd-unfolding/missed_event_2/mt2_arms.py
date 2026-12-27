#!/usr/bin/env python3
"""MT2 arms: the first test's traced unfold (``missed_event/met_arms.py``) for truths with weight 0, and the arm OW.

Rules (sha256 ``RULES_SHA256``): "the missed-event test at the other eight closure truths", sections 3 and 5. "The first
test" is met_arms.py with its declaration. Its files are pinned and don't change: this module calls them, with its own
tracer in place of theirs for the length of one unfold. The loop is not re-implemented.

WEIGHT 0. A generator that has nothing in a fine bin gives that bin's events the true weight 0. The first test had no such
event, and its tracer refuses them. Here 0 is an exact weight like any other: OD's factor r / w_push is 0 there, and the
control asks for w_pull = 0 exactly, because w_pull / r - 1 does not exist. Every other event has the first test's
control. (Tier 3's test at 139.57 MeV gave these events 1e-4 instead.)

OW is OD with weights in the regressor's fit, where the loop passes none: w_push x w_truth x odds on the detected events, with
w_push as it stands at the start of the iteration.

* THE CLASSIFIER is a new estimator of step 2's type with step 2's own settings, copied after the loop's settings are in
  force. It is fitted once, before the first iteration, on the events the loop unfolds (truth selection passed): the five true
  observables, 1 for missed and 0 for detected, weight w_truth. It gets no true weight, so one split has one set of odds.
* THE ODDS are p / (1 - p), p clipped as the loop clips it, and cut at ``ODDS_CUT``.
* ``unit=True`` puts 1 in place of every weight. That fit must be OD's, bit for bit (section 5). For tests only.

MEASURES: one unfold's weights per fine truth cell. CANNOT AUTHORIZE: a reading, an estimator change (OD and OW use the
truth), or any statement about data.
"""
from __future__ import annotations

import hashlib
import sys
from pathlib import Path

import numpy as np

_ND = Path(__file__).resolve().parents[1]
for _p in (_ND, _ND / "tier3", _ND / "missed_event"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))
import met_arms as MA  # noqa: E402
from s5e_trace import TraceError, reweight_like_loop  # noqa: E402

RULES_SHA256 = "fe42778c44e5aaa5f70ba8aa58d85c182495bd5be19c4499c97783f2b8587c27"
ARMS = ("B0", "OD", "CA", "OW")
ITERS = dict.fromkeys(ARMS, 5)
ODDS_CUT = 50.0
FIRST_TEST_ARM = {"B0": "B0", "OD": "OD", "CA": "CA", "OW": "OD"}  # whose rule and checks an arm has


class OddsWrapped(MA.MetWrapped):
    """``MetWrapped``, plus OW's classifier before the first fit of all and OW's weights in the regressor's fit."""

    def fit(self, X, y, sample_weight=None):
        t = self._tracer
        if t.odds_arm and self._role == "step1" and t.odds is None:
            t.train_odds()
        if t.odds_arm and self._role == "reg":
            if sample_weight is not None:
                raise TraceError("the loop passed the regressor a sample weight: OW replaces none")
            sample_weight = t.regressor_weight()
            if len(sample_weight) != len(y):
                raise TraceError("OW: the weights do not match the regressor's rows")
            t.given = np.array(sample_weight, copy=True)
        return super().fit(X, y, sample_weight=sample_weight)


class Tracer(MA.MetTracer):
    """``MetTracer`` for weights that may be 0, and for OW. ``gen``: the pass-truth rows' true observables, for OW only."""

    def __init__(self, ctx: dict, callback, arm: str, r: np.ndarray, tflat: np.ndarray, ncell: int, gen=None,
                 unit: bool = False):
        if arm not in ARMS:
            raise ValueError(f"unknown arm {arm!r}")
        r = np.asarray(r, float)
        if not np.all(np.isfinite(r)) or np.any(r < 0):
            raise TraceError("a true weight is negative or not finite")
        self.zero = r == 0
        super().__init__(ctx, callback, FIRST_TEST_ARM[arm], np.where(self.zero, 1.0, r), tflat, ncell)
        self.r = r
        self.odds_arm, self.unit, self.gen = arm == "OW", bool(unit), gen
        self.odds = self.given = self.step2 = None
        self.evidence.update(arm=arm, zero_weight_events={"det": int(np.sum(self.zero & self.pr)),
                                                          "miss": int(np.sum(self.zero & ~self.pr))}, odds=None, ow_fits=0)

    def factory(self, original):
        make_met = super().factory(original)

        def make(kind, nvars, seed=None):
            ests = tuple(OddsWrapped(self, w._role, w._inner) for w in make_met(kind, nvars, seed=seed))
            self.step2 = ests[1]._inner
            return ests
        return make

    # -- OW ---------------------------------------------------------------------------------------
    def train_odds(self) -> None:
        """The odds of being missed, for the detected events, and their record. Called once, before step 1's first fit."""
        if self.k != 0 or self.gen is None or len(self.gen) != self.n:
            raise TraceError("OW: the classifier is fitted before the first iteration, on the unfolded events")
        clf = type(self.step2)(**self.step2.get_params())
        clf.fit(self.gen, np.where(self.pr, 0.0, 1.0), sample_weight=self.w_truth)
        whole = reweight_like_loop(clf.predict_proba(self.gen))
        self.odds = np.minimum(whole[self.pr], ODDS_CUT)
        cut, w = whole[self.pr] > ODDS_CUT, self.w_truth[self.pr]
        f = w * self.odds
        self.evidence["odds"] = {
            "sha256": hashlib.sha256(np.ascontiguousarray(self.odds).tobytes()).hexdigest(), "cut": ODDS_CUT,
            "same_settings_as_step2": clf.get_params() == self.step2.get_params(), "detected": int(self.pr.sum()),
            "at_cut": int(cut.sum()), "weight_share_at_cut": float(w[cut].sum() / w.sum()),
            "effective_number": float(f.sum() ** 2 / np.sum(f ** 2))}

    def regressor_weight(self) -> np.ndarray:
        """OW's weights at this iteration: ``w_push`` is still the one the iteration started from."""
        w = self.w_push[self.pr] * self.w_truth[self.pr] * self.odds
        return np.ones(len(w)) if self.unit else w

    # -- the arm's control, at every iteration ----------------------------------------------------
    def arm_check(self, k, w_pull, w_push, new_w):
        if self.arm != "OD":  # B0, CA: neither divides by r
            super().arm_check(k, w_pull, w_push, new_w)
            return
        zero = self.zero & self.pr
        if np.any(w_pull[zero] != 0):
            raise TraceError(f"iteration {k}: a detected event with true weight 0 has another one")
        true = self.r
        self.r = np.where(self.zero, 1.0, true)
        try:
            super().arm_check(k, np.where(zero, 1.0, w_pull), w_push, new_w)
        finally:
            self.r = true
        if self.odds_arm:
            if self.given is None or not np.array_equal(self.given, self.regressor_weight()):
                raise TraceError(f"OW: iteration {k}: the regressor's weights are not w_push x w_truth x odds")
            self.evidence["ow_fits"] += 1
            self.given = None


class Recorder(MA.MetRecorder):
    """``MetRecorder``, plus for OW the detected events' sum of w_truth x odds per fine cell and off the grid."""

    def arrays(self, tracer: Tracer) -> dict:
        out = super().arrays(tracer)
        if tracer.odds_arm:
            w = np.zeros(tracer.n)
            w[tracer.pr] = tracer.w_truth[tracer.pr] * tracer.odds
            out["wtodds_det"], out["wtodds_off_det"] = self.split(w, tracer.pr)
        return out


_first_test_unfold = MA.traced_unfold


def traced_unfold(unf_in: dict, recorder: Recorder, seed: int, threads: int, iters: int, arm: str, r_rows: np.ndarray,
                  unit: bool = False) -> tuple[np.ndarray, list, Tracer]:
    """The first test's ``traced_unfold``, unchanged, building ``Tracer`` where it names ``MetTracer``."""
    if arm not in ARMS or (unit and arm != "OW"):
        raise ValueError(f"unknown arm {arm!r}, or unit weights for an arm that has none")
    gen = np.asarray(unf_in["MCgen"])[np.asarray(unf_in["pass_truth"], bool)] if arm == "OW" else None
    saved = MA.MetTracer
    MA.MetTracer = lambda ctx, callback, _, r, tflat, ncell: Tracer(ctx, callback, arm, r, tflat, ncell, gen, unit)
    try:
        xs, params, tracer = _first_test_unfold(unf_in, recorder, seed, threads, iters, FIRST_TEST_ARM[arm], r_rows)
    finally:
        MA.MetTracer = saved
    if arm == "OW" and (tracer.evidence["ow_fits"] != iters or not tracer.evidence["odds"]["same_settings_as_step2"]):
        raise TraceError(f"OW: {tracer.evidence['ow_fits']} weighted fits in {iters} iterations, or a classifier of other settings")
    return xs, params, tracer
