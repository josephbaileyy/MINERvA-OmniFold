#!/usr/bin/env python3
"""The rules of the test without W (section 3 of the note that ``wf_design.NOTE_SHA256`` names) as functions of arrays.

Per split and truth: ``shift[split][truth]`` and ``rounding[split][truth][seed]`` are from ``shifts``, ``errors[split][truth]``
from ``lp_rules.errors`` (without W against today).
S: rms of ln(result / today's result) / uncertainty over the bins, truths and splits of a set. S_round: the same for the rounding
repeats, seeds averaged as squares first. Q: the error without W over today's, as in the loop tests' declaration.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

_LOOP = Path(__file__).resolve().parents[1] / "loop_tests"
if str(_LOOP) not in sys.path:
    sys.path.insert(0, str(_LOOP))
import lp_rules as R  # noqa: E402

SETS, BINS = R.SETS, R.BINS
ROUNDING = 1.5  # outcome 1: S is at most this many S_round
SMALL = 0.1  # outcome 2: S in units of the uncertainty
Q_RANGE = (0.95, 1.05)
NONE = "no result"
SAYS = {1: "no difference", 2: "a difference too small to matter", 3: "W matters"}
MEANS = {1: "\"Measured W adds nothing\" holds for the first fit.",
         2: "The sentence should say \"almost nothing\" and give the largest S.",
         3: "The sentence \"measured W adds nothing\" has to change."}


def shifts(new: dict, ref: dict, sigma: dict) -> dict:
    """One truth and split: {set: {"z": the bins' shifts or None, "bad_new": n, "bad_ref": n}}."""
    out = {}
    for s in SETS:
        n, r, w = (np.asarray(x[s], float) for x in (new, ref, sigma))
        if any(x.shape != (BINS[s],) for x in (n, r, w)):
            raise R.RuleError(f"{s}: not {BINS[s]} bins")
        if not np.all(np.isfinite(w) & (w > 0)):
            raise R.RuleError(f"{s}: an uncertainty isn't positive")
        ok_n, ok_r = (np.isfinite(x) & (x > 0) for x in (n, r))
        whole = bool(ok_n.all() and ok_r.all())
        out[s] = {"z": np.log(n / r) / w if whole else None, "bad_new": int(np.sum(~ok_n)), "bad_ref": int(np.sum(~ok_r))}
    return out


def _bad(rows, which: str) -> int:
    return sum(x[s][which] for x in rows for s in SETS)


def judge(shift: dict, rounding: dict, errors: dict) -> dict:
    """The outcome, S, S_round and Q in each set. Every run must be there; the caller says "no result" if one is lost."""
    at = [(k, t) for k in shift for t in shift[k]]
    repeats = [x for k, t in at for x in rounding[k][t].values()]
    if len(at) != 6 or len(repeats) != 9 or any(not rounding[k][t] for k, t in at):
        raise R.RuleError(f"{len(at)} runs without W and {len(repeats)} rounding repeats, not 6 and 9")
    if _bad([shift[k][t] for k, t in at], "bad_ref") or _bad(repeats, "bad_ref") or _bad(repeats, "bad_new"):
        return {"outcome": None, "verdict": NONE, "why": "a bin without a value in a run of today's method or a rounding repeat"}
    lost = [s for s in SETS if any(shift[k][t][s]["bad_new"] for k, t in at)]
    S_round = {s: R.rms([np.sqrt(np.mean([R.rms(x[s]["z"]) ** 2 for x in rounding[k][t].values()])) for k, t in at]) for s in SETS}
    if lost:
        return {"outcome": 3, "verdict": SAYS[3], "why": f"a bin without a value without W, in {', '.join(lost)}", "sets": lost, "S_round": S_round}
    S = {s: R.rms([R.rms(shift[k][t][s]["z"]) for k, t in at]) for s in SETS}
    g = R.gain(errors, list(shift[at[0][0]]))
    Q = g["sets"]
    over = [s for s in SETS if not S[s] <= ROUNDING * S_round[s]]
    large = [s for s in SETS if not (S[s] <= SMALL and Q_RANGE[0] <= Q[s] <= Q_RANGE[1])]
    n = 1 if not over else 2 if not large else 3
    out = {"outcome": n, "verdict": SAYS[n], "S": S, "S_round": S_round, "Q": Q, "above_rounding": over}
    if n == 3:
        out["sets"] = large
        out["why"] = "; ".join(f"{s}: S = {S[s]:.3f}, the error {'grows' if Q[s] > 1 else 'falls' if Q[s] < 1 else 'stays'} (Q = {Q[s]:.3f})" for s in large)
    return out
