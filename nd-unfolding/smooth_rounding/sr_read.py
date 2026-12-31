#!/usr/bin/env python3
"""The one read of candidate 10's rounding test (plan: sr_design.PLAN_SHA256).

    sr_read.py --out DIR --to RESULT.json [--taken DIR] [--second DIR2]

THE ORDER IS PART OF THE PLAN: all controls, then today's method, then candidate 10. A control that failed is named, and nothing
else is said. If today's method is within both limits in the first experiment, the program says only that the second one is needed.

THE MEASURE is ``nr_read.pairs``: |F(shift) / F(no shift) - 1| over the gate's relative uncertainty, the larger of each two shifts,
then the median and the maximum over the 153 quantities; here the mean over the pairs. Candidate 10: 25 pairs, today's method five,
and 25 in both experiments if the second one was needed.

MEASURES: the plan's yes or no. CANNOT AUTHORIZE: a method, or any statement about bias or data.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import sr_design as D  # noqa: E402  (sets the import path)
import nr_read  # noqa: E402
import sr_run as R  # noqa: E402

LIMITS = nr_read.LIMITS
OLD, NEW = "old limits (G at most 0.90)", "new limits (G at most 1.00)"


class ControlFailed(RuntimeError):
    pass


def averages(F: dict, method: str, shifts, sigma: np.ndarray) -> dict:
    p = nr_read.pairs(np.array([F[D.Run(method, j)] for j in shifts]), F[D.Run(method, None)], sigma)
    return {k: float(np.mean(v)) for k, v in p.items()}


def within(s: dict) -> bool:
    return all(s[k] <= LIMITS[k] for k in LIMITS)


def unusable(F: dict) -> bool:
    """One of candidate 10's quantities isn't finite, or is zero without a shift."""
    return bool(np.any(F[D.FIRST] == 0) or any(not np.all(np.isfinite(F[r])) for r in D.smooth()))


def one_solution(F: dict) -> bool:
    a, b = F[D.FIRST], F[D.REVERSE]
    ok = np.isfinite(a) & np.isfinite(b)
    return bool(np.all(np.isfinite(a) == np.isfinite(b)) and np.all(np.abs(b[ok] - a[ok]) <= D.REVERSE_RTOL * np.abs(a[ok])))


def stopped(out: Path) -> dict | None:
    """Candidate 10's stop by its own rules, or None. Every other stop leaves the test without an outcome."""
    found = R.stops(out)
    if any(s["kind"] != "method" for s in found.values()):
        raise ControlFailed("a run ended for a reason that the plan doesn't name")
    if not found:
        return None
    first = found.get(D.FIRST.rid)
    say = "gives no result with background" if first else "gives no result for a tiny shift or another order of the events"
    return {"outcome": "candidate 10 fails", "report": say, "stops": {k: v["why"] for k, v in found.items()}}


def load(out: Path, experiment: str, package: int, taken: Path | None, U: np.ndarray) -> dict:
    """The quantities of every run, after the controls."""
    c = R.check(out, experiment, package, taken)
    if not c["passed"]:
        raise ControlFailed("; ".join(sorted(c["failed"])) or f"{c['missing']} runs are missing")
    F = {r: U @ x for r, (x, _) in (R.taken(taken) if taken else {}).items()}
    for r in D.runs(experiment, package):
        if r not in F:
            F[r] = U @ R.read(out, r)[0]
    if not one_solution(F):
        raise ControlFailed("one solution (reverse order)")
    today = [F[r] for r in F if r.method == "trees"]
    if not all(np.all(np.isfinite(x)) for x in today) or np.any(F[D.Run("trees", None)] == 0):
        raise ControlFailed("today's method has a quantity that is zero or not finite")
    return F


def judge(first: dict, second: dict | None, sigma: np.ndarray) -> dict:
    """The plan's table, on the quantities of one experiment or of both."""
    short = averages(first, "trees", D.SHORT, sigma)
    rec: dict = {"limits": LIMITS, "today": {"one, 5 pairs": short}}
    if second is None:
        if within(short):
            return {"outcome": "none yet", "report": "today's method is within both limits: the second experiment is needed"}
        parts, told_apart, passed = {"one": first}, True, False
    else:
        if not within(short):
            raise ControlFailed("the second experiment wasn't needed")
        parts = {"one": first, "two": second}
        rec["today"] |= {f"{k}, 25 pairs": averages(F, "trees", D.SHIFTS, sigma) for k, F in parts.items()}
        passed = all(within(rec["today"][f"{k}, 25 pairs"]) for k in parts)
        told_apart = not passed
    rec["candidate_10"] = {k: None if unusable(F) else averages(F, "smooth", D.SHIFTS, sigma) for k, F in parts.items()}
    ok = all(s is not None and within(s) for s in rec["candidate_10"].values())
    return {"outcome": "candidate 10 is stable" if ok else "candidate 10 fails", "told_the_methods_apart": told_apart,
            "today_passed": passed, "limits_of_the_verdict": OLD if passed else NEW, **rec}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0], allow_abbrev=False)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--to", type=Path, required=True)
    ap.add_argument("--taken", type=Path, help="the network rounding test's folder, for today's method with shifts 1 to 10")
    ap.add_argument("--second", type=Path)
    a = ap.parse_args(argv)
    if a.to.exists():
        raise SystemExit("refused: the result exists")
    try:
        rec = stopped(a.out)
        if rec is None and a.second is not None:
            rec = stopped(a.second)
        if rec is None:
            U, sigma = nr_read.quantities()
            first = load(a.out, "one", 2 if a.second else 1, a.taken, U)
            rec = judge(first, load(a.second, "two", 2, None, U) if a.second else None, sigma)
        else:
            rec |= {"limits_of_the_verdict": NEW}
    except (ControlFailed, R.Refused) as e:
        print(f"no outcome: {e}. The director decides", file=sys.stderr)
        return 6
    if rec["outcome"] == "none yet":
        print(rec["report"])
        return 7
    a.to.write_text(json.dumps({"plan_sha256": D.PLAN_SHA256, **rec}, indent=1) + "\n")
    print(json.dumps({"written": str(a.to), "sha256": hashlib.sha256(a.to.read_bytes()).hexdigest()}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
