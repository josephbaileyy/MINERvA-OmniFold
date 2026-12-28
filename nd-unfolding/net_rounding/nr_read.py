#!/usr/bin/env python3
"""The one read of the rounding test: the plan's limits on the finished products (plan: nr_design.PLAN_SHA256).

    nr_read.py --out DIR --to RESULT.json [--more net1,net2,trees]

A MOVEMENT is F(shift) / F(no shift) - 1 for each of the 153 reported quantities, divided by the gate's uncertainty. For each pair
of shifts (1,2), (3,4), ... the larger of the two counts; then the median and the maximum over the quantities; then the mean over
the pairs (``estimator_stability_analyze.stability_stats``, whose numbers this gives for the same input).

SINGLE NETWORK: that value for each of the five training seeds; their mean counts. AVERAGE: the mean of the five unfolded results
at the same shift, against the mean of the five without a shift.

STANDARD ERROR: of the mean over the pairs. For the single network the pairs share their shifts and the seeds share their events,
so the larger of two is used: over the pairs (averaged over the seeds) and over the seeds (averaged over the pairs).

OPEN: a value closer than two standard errors to its limit, before the added shifts. A method fails as soon as one of its two values
fails and isn't open; it passes if both are within their limits and neither is open.

MEASURES: the plan's values. CANNOT AUTHORIZE: a method, or any statement about bias or data.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ND, REPO = HERE.parent, HERE.parents[1]
for _p in (HERE, ND):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))
import nr_design as D  # noqa: E402

LIMITS = {"median": D.LIMIT_MEDIAN, "maximum": D.LIMIT_MAX}


def pairs(F: np.ndarray, base: np.ndarray, sigma: np.ndarray) -> dict[str, np.ndarray]:
    """F: one row for each shift. The median and the maximum of each pair of shifts."""
    F, base = np.asarray(F, float), np.asarray(base, float)
    if F.ndim != 2 or len(F) % 2 or not len(F) or F.shape[1:] != base.shape or sigma.shape != base.shape:
        raise ValueError("the shifts don't form pairs over the same quantities")
    if not (np.all(np.isfinite(F)) and np.all(np.isfinite(base)) and np.all(base != 0) and np.all(sigma > 0)):
        raise ValueError("a quantity is zero or not finite")
    z = np.abs(F / base - 1.0) / sigma
    top = np.maximum(z[::2], z[1::2])
    return {"median": np.median(top, axis=1), "maximum": np.max(top, axis=1)}


def _se(x: np.ndarray) -> float:
    return float(np.std(x, ddof=1) / math.sqrt(len(x))) if len(x) > 1 else math.inf


def summary(per_seed: list[dict]) -> dict:
    """One entry for each training seed (the average and today's method have one)."""
    out = {}
    for k in LIMITS:
        x = np.array([p[k] for p in per_seed])  # (seeds, pairs)
        se = _se(x.mean(axis=0))
        if len(x) > 1:
            se = max(se, _se(x.mean(axis=1)))
        out[k] = {"value": float(x.mean()), "standard_error": se, "largest_seed": float(x.mean(axis=1).max()), "largest_pair": float(x.max())}
    return out


def grade(s: dict, final: bool) -> str:
    """passes, fails or open."""
    fails = opens = False
    for k, limit in LIMITS.items():
        v, near = s[k]["value"], abs(s[k]["value"] - limit) < 2 * s[k]["standard_error"]
        if near and not final:
            opens = True
        elif v > limit:
            fails = True
    return "fails" if fails else "open" if opens else "passes"


def outcome(today: str, single: str, average: str) -> str:
    """The plan's table, for one network."""
    if "open" in (today, single, average):
        return "open: add shifts 11 to 20 for " + ", ".join(n for n, g in (("today's method", today), ("this network", single if single == "open" else average)) if g == "open")
    if today == "passes":
        return "no verdict: today's method passes, so the test can't tell methods apart"
    return {("passes", "passes"): "rounding is no reason against it; next comes its bias",
            ("fails", "passes"): "only the average is a candidate",
            ("fails", "fails"): "with this training it doesn't cure the rounding",
            ("passes", "fails"): "not expected: look for an error first, no verdict"}[single, average]


def pinned(path: str, want: str) -> dict:
    raw = (REPO / path).read_bytes()
    if hashlib.sha256(raw).hexdigest() != want:
        raise SystemExit(f"refused: {path} isn't the pinned file")
    return json.loads(raw)


def quantities() -> tuple[np.ndarray, np.ndarray]:
    """The matrix of the 153 reported quantities and their relative uncertainties. Only two fields of the receipt are used."""
    import s5c_coverage
    U, names = s5c_coverage.reported_functionals(pinned(D.CONTRACT, D.CONTRACT_SHA256))
    rec = pinned(D.SIGMA, D.SIGMA_SHA256)
    if list(rec["functional_names"]) != list(names) or len(names) != D.N_QUANTITIES:
        raise SystemExit("refused: the uncertainties belong to other quantities")
    return U, np.asarray(rec["sigma_rel_pct"], float) / 100.0


def evaluate(F: dict, sigma: np.ndarray, more: tuple[str, ...] = ()) -> dict:
    """F[run] = the reported quantities of every run (nr_design.Run)."""
    def rows(method, seed, background="fixed"):
        s = D.SHIFTS + (D.MORE_SHIFTS if method in more and background == "fixed" else ())
        return np.array([F[D.Run(method, background, seed, j)] for j in s])

    def base(method, seed):
        return F[D.Run(method, "fixed", seed, None)]

    out: dict = {"limits": LIMITS, "added_shifts": list(more), "methods": {}, "networks": {}}
    t = summary([pairs(rows("trees", D.TREE_SEED), base("trees", D.TREE_SEED), sigma)])
    t["grade"] = grade(t, "trees" in more)
    out["methods"]["trees"] = t
    r = summary([pairs(rows("trees", D.TREE_SEED, "refit"), F[D.Run("trees", "refit", D.TREE_SEED, None, True)], sigma)])
    out["methods"]["trees, background fit repeated (printed only)"] = r
    for m in D.NETS:
        by_seed = [(rows(m, s), base(m, s)) for s in D.NET_SEEDS]
        single = summary([pairs(x, b, sigma) for x, b in by_seed])
        X, B = np.mean([x for x, _ in by_seed], axis=0), np.mean([b for _, b in by_seed], axis=0)
        average = summary([pairs(X, B, sigma)])
        for s in (single, average):
            s["grade"] = grade(s, m in more)
        out["methods"][f"{m}, single"], out["methods"][f"{m}, average of {len(D.NET_SEEDS)}"] = single, average
        bases = np.array([b for _, b in by_seed])
        spread = np.std(bases, axis=0, ddof=1) / np.abs(B) / sigma
        one = np.sqrt(np.mean([np.var(np.vstack([b, x]) / b, axis=0, ddof=1) for x, b in by_seed], axis=0))
        avg = np.std(np.vstack([B, X]) / B, axis=0, ddof=1)
        # movement of the average = a part that all seeds share + 1/5 of a part of their own (both as variances)
        n = len(D.NET_SEEDS)
        own = np.maximum((one ** 2 - avg ** 2) * n / (n - 1), 0.0)
        shared = np.maximum(avg ** 2 - own / n, 0.0)
        out["networks"][m] = {
            "outcome": outcome(t["grade"], single["grade"], average["grade"]),
            "anything_moved": bool(any(np.any(x != b) for x, b in by_seed)),
            "repeat_identical": bool(np.array_equal(F[D.Run(m, "fixed", D.NET_SEEDS[0], None)], F[D.Run(m, "fixed", D.NET_SEEDS[0], None, True)])),
            "between_training_seeds": {"median": float(np.median(spread)), "maximum": float(np.max(spread))},
            "average_moves_less_by": float(np.median(one / np.where(avg > 0, avg, np.nan))) if np.all(avg > 0) else None,
            "expected_if_independent": math.sqrt(n),
            "movement_with_other_numbers": {k: float(np.median(np.sqrt(shared + own / k) / sigma)) for k in (1, 2, 5, 10, 20)}}
    return out


def main(argv=None) -> int:
    import nr_run as R
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--to", type=Path, required=True)
    ap.add_argument("--more", default="")
    a = ap.parse_args(argv)
    more = tuple(m for m in a.more.split(",") if m)
    if a.to.exists() or not set(more) <= set(D.METHODS):
        raise SystemExit("refused: the result exists, or an unknown method")
    checks = [R.check(a.out, "first"), R.check(a.out, "main")] + [R.check(a.out, "more", m) for m in more]
    if not all(c["passed"] for c in checks):
        raise SystemExit("refused: a run is missing or a control failed; no number was made")
    U, sigma = quantities()
    runs = [r for g in D.jobs().values() for r in g] + [r for m in more for r in D.runs(m, more=True)]
    F, codes, weights, versions = {}, set(), set(), set()
    for r in runs:
        x, meta = R.read(a.out, r)
        F[r] = U @ x
        codes.add(json.dumps(meta["code"], sort_keys=True))
        weights.add(meta["weights_sha256"])
        versions.add((r.method == "trees", R.library(meta)))
    if len(codes) != 1 or len(weights) != 1 or len(versions) != 2:
        raise SystemExit("refused: the runs don't share one program, one background fit, one GPU model and one set of versions")
    rec = {"plan_sha256": D.PLAN_SHA256, "runs": len(runs), "checks": checks, **evaluate(F, sigma, more)}
    a.to.write_text(json.dumps(rec, indent=1) + "\n")
    print(json.dumps({"written": str(a.to), "sha256": hashlib.sha256(a.to.read_bytes()).hexdigest()}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
