#!/usr/bin/env python3
"""The rules of the four loop tests (DECLARATION.md, sections 1, 3 and 7) as functions of arrays. No file is read here.

A result is {set: values in its bins}, for the three ``SETS``. The error is ln(unfolded / true) / sigma, with sigma the
relative uncertainty; a set's error E is its rms over the bins. Several truths are pooled as root mean square.

Each test can only rule its change out: "survives" means that it wasn't ruled out, and nothing more.
"""
from __future__ import annotations

import numpy as np

SETS = ("cells", "E_avail,W", "E_avail,q3")
BINS = {"cells": 16, "E_avail,W": 42, "E_avail,q3": 34}
FLOOR = 0.2  # tests A, C and D: a smaller error counts as this much
MAX_RATIO = 0.90  # a gain of 10%
MAX_LOSS = 1.10  # test D at "more protons", in any set
HALF = 0.5  # test N
WORSE = 1.05  # printed only
A_NOTE = ("This is about the plain average over these three starts, at these truths; it is no verdict on weighted averages or "
          "other starts. The tilt and the older GiBUU lie close to today's start and favour it over the average.")
OUT, IN, NONE = "ruled out", "survives", "no result"


class RuleError(ValueError):
    pass


def rms(x) -> float:
    return float(np.sqrt(np.mean(np.square(np.asarray(x, float)))))


def errors(new: dict, ref: dict, true: dict, sigma: dict) -> dict:
    """One truth and split: {set: {"new": E, "ref": E, "bad_new": n, "bad_ref": n}}. A bin is bad if its unfolded value is
    zero, negative or not finite. E of the change is None with a bad bin; a bad bin of the reference alone gets the
    change's error."""
    out = {}
    for s in SETS:
        n, r, t, w = (np.asarray(x[s], float) for x in (new, ref, true, sigma))
        if any(x.shape != (BINS[s],) for x in (n, r, t, w)):
            raise RuleError(f"{s}: not {BINS[s]} bins")
        if not (np.all(np.isfinite(t) & (t > 0)) and np.all(np.isfinite(w) & (w > 0))):
            raise RuleError(f"{s}: a true value or an uncertainty isn't positive")
        ok_n, ok_r = (np.isfinite(x) & (x > 0) for x in (n, r))
        z = [np.log(np.where(ok, x, t) / t) / w for ok, x in ((ok_n, n), (ok_r, r))]
        z[1] = np.where(ok_r, z[1], z[0])
        clean = bool(ok_n.all())
        out[s] = {"new": rms(z[0]) if clean else None, "ref": rms(z[1]) if clean or ok_r.all() else None,
                  "bad_new": int(np.sum(~ok_n)), "bad_ref": int(np.sum(~ok_r))}
    return out


def _log_ratio(rows: list, s: str, floor: float) -> float:
    """ln(E of the change / E of the reference) in one set, pooled over the truths of one split."""
    new, ref = (max(rms([x[s][k] for x in rows]), floor) for k in ("new", "ref"))
    if not new > 0 or not ref > 0:
        raise RuleError(f"{s}: an error is exactly zero, so it has no logarithm")
    return float(np.log(new / ref))


def gain(data: dict, truths, floor: float = FLOOR) -> dict:
    """``data[split][truth]`` from ``errors``. Ratios below 1 are gains; ``ratio`` is the number the rules use."""
    d = np.array([[_log_ratio([rows[t] for t in truths], s, floor) for s in SETS] for rows in data.values()])
    return {"ratio": float(np.exp(d.mean())), "sets": dict(zip(SETS, np.exp(d.mean(0)).tolist())),
            "splits": dict(zip(data, np.exp(d.mean(1)).tolist())),
            "worse_sets": [s for s, x in zip(SETS, np.exp(d.mean(0))) if x > WORSE]}


def missing(data: dict, truths, n_splits: int = 2) -> bool:
    return len(data) != n_splits or any(rows.get(t) is None for rows in data.values() for t in truths)


def bad_bins(data: dict, truths) -> int:
    return sum(rows[t][s]["bad_new"] for rows in data.values() for t in truths for s in SETS)


def judge_gain(data: dict, truths) -> dict:
    """The rule common to A, C and D: a gain of at least 10%, pooled over ``truths``."""
    if missing(data, truths):
        return {"verdict": NONE, "why": "a run that the rule needs is missing"}
    if bad_bins(data, truths):
        return {"verdict": OUT, "why": "a bin without a value at a judged truth"}
    g = gain(data, truths)
    each = {t: gain(data, [t]) for t in truths}
    ok = g["ratio"] <= MAX_RATIO
    return {"verdict": IN if ok else OUT, "why": "a gain of at least 10%" if ok else "a gain below 10%", **g, "each_truth": each}


def judge_a(data: dict, truths=("q3", "gibuu", "gibuu_old")) -> dict:
    """GiBUU alone is printed beside the pooled gain (``at_gibuu_alone``) and decides nothing."""
    out = judge_gain(data, truths)
    if "each_truth" in out:
        out.update(at_gibuu_alone=out["each_truth"]["gibuu"]["ratio"], notes=[A_NOTE])
    return out


def judge_d(data: dict, truths=("q3", "gibuu", "nuwro", "protons"), hidden: str = "protons") -> dict:
    out = judge_gain(data, truths)
    if "each_truth" not in out:
        return out
    lost = [s for s, x in out["each_truth"][hidden]["sets"].items() if x > MAX_LOSS]
    if lost:
        out.update(verdict=OUT, why=f"at more protons the error grows by more than 10% in {', '.join(lost)}", lost_sets=lost)
    return out


def judge_c(by_iterations: dict, truths=("q3", "gibuu", "nuwro")) -> dict:
    """``by_iterations``: {5: data, 10: data}, both against today's method after five."""
    if set(by_iterations) != {5, 10}:
        raise RuleError("test C is read after five and after ten iterations")
    each = {k: judge_gain(d, truths) for k, d in by_iterations.items()}
    said = {v["verdict"] for v in each.values()}
    notes = []
    if IN in said:
        notes.append("This can't be told apart from simply having larger trees.")
        if each[5]["verdict"] != IN:
            notes.append("About 4% of the gain could come from the ten iterations alone.")
    return {"verdict": IN if IN in said else NONE if NONE in said else OUT, "after": each, "notes": notes}


def judge_n(rows: dict, tilt: str = "q3", steps: str = "gibuu") -> dict:
    """``rows[variant][truth]`` is a list, one entry per training seed, of {"large": errors against the larger trees,
    "small": errors against small trees}. The logs are averaged over the sets and the seeds. No lower limit on the errors;
    the numbers with it are printed as ``with_floor``."""
    out = {}
    for name, v in rows.items():
        if any(not v.get(t) or any(x is None for x in v[t]) for t in (tilt, steps)):
            out[name] = {"verdict": NONE, "why": "a run that the rule needs is missing"}
            continue
        if any(x["large"][s]["bad_new"] for t in (tilt, steps) for x in v[t] for s in SETS):
            out[name] = {"verdict": OUT, "why": "a bin without a value at a judged truth"}
            continue
        r = {t: {against: _seeds([x[against] for x in v[t]], 0.0) for against in ("large", "small")} for t in (tilt, steps)}
        at_tilt = r[tilt]["large"]["ratio"] < HALF
        at_steps = r[steps]["large"]["ratio"] < HALF and r[tilt]["small"]["ratio"] <= 1
        out[name] = {"verdict": IN if at_tilt or at_steps else OUT, "passes_at": [t for t, ok in ((tilt, at_tilt), (steps, at_steps)) if ok],
                     "ratios": r, "with_floor": {t: _seeds([x["large"] for x in v[t]], FLOOR)["ratio"] for t in (tilt, steps)},
                     "more_than_small_trees_at_gibuu": bool(r[steps]["small"]["ratio"] > 1)}
    said = [v["verdict"] for v in out.values()]
    return {"verdict": IN if IN in said else NONE if NONE in said or not said else OUT, "variants": out}


def _seeds(per_seed: list, floor: float) -> dict:
    d = np.array([[_log_ratio([x], s, floor) for s in SETS] for x in per_seed])
    return {"ratio": float(np.exp(d.mean())), "largest": float(np.exp(d.mean(1).max())),
            "sets": dict(zip(SETS, np.exp(d.mean(0)).tolist()))}
