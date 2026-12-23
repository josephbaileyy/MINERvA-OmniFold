#!/usr/bin/env python3
"""Our efficiency against the paper's Fig. 5 in every published bin, for four countings (PLAN.md). Saved files only, no unfolding.

  python3 -I -B fig5_compare.py --check    the inputs and the bin counts, no efficiency
  python3 -I -B fig5_compare.py            everything in the plan, as JSON

The files, their sha256s and the loader are trace/trace2d.py's, itself checked by sha256. Bins are numbered pT * 16 + p||.
"""
import argparse
import hashlib
import importlib.util
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
TRACE = HERE.parent / "trace/trace2d.py"
TRACE_SHA = "dad3290d443f9bd820059cee2be59cfbf3428d428277bc530b6f8518a28515ea"
NPZ, SEEN = 16, 15  # the 40-60 column was seen before the plan
LIMIT, LIMITS, MEAN, SHARE = 0.0075, (0.005, 0.0075, 0.010), 0.005, 0.90
MIN_TELLING, CHANGE = 10, 0.05
EPS = 1e-12  # Fig. 5's values are decimal; a difference equal to a limit counts as within it


def trace2d():
    if hashlib.sha256(TRACE.read_bytes()).hexdigest() != TRACE_SHA:
        print("STOP: trace2d.py is not the reviewed file", file=sys.stderr)
        raise SystemExit(7)
    spec = importlib.util.spec_from_file_location("trace2d", TRACE)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def countings(d):
    """Selected events over the full truth denominator. 'off' has no moved events, so its 'out' is N's signal part."""
    def eff(c, anywhere):
        u = d[c]
        return np.divide(u["in"] + (u["out"] if anywhere else 0), u["den"], out=np.zeros(len(u["den"])), where=u["den"] > 0)
    return {"neither": eff("off", False), "R": eff("R", False), "N": eff("off", True), "both": eff("R", True)}


def closeness(ours, fig, area, bins):
    gap = (ours - fig)[bins]
    return {"bins": len(bins), "share": {str(x): float(np.mean(np.abs(gap) <= x + EPS)) for x in LIMITS},
            "mean": float(np.average(gap, weights=area[bins])), "largest": float(np.abs(gap).max())}


def verdict(c):
    def at(x):
        return c["share"][str(x)] >= SHARE - EPS and abs(c["mean"]) <= MEAN + EPS
    if len({at(x) for x in LIMITS}) > 1:
        return "NOT DECIDABLE"
    return "AGREES" if at(LIMIT) else "DOESN'T AGREE"


def telling(both, without, fig, bins):
    """The bins where the rule moves our own efficiency by more than the limit: is Fig. 5 closer to 'both'?"""
    t = bins[np.abs(both - without)[bins] > LIMIT + EPS]
    closer = np.abs(both - fig)[t] < np.abs(without - fig)[t]
    n, k = len(t), int(closer.sum())
    word = "NOT DECIDABLE" if n < MIN_TELLING else "SUPPORTED" if k >= SHARE * n - EPS else "AGAINST" if k <= n / 2 else "NOT DECIDABLE"
    return {"telling_bins": n, "closer_to_both": k, "reading": word, "not_closer": [int(b) for b in t[~closer]]}


def compare(d, reported):
    e, fig = countings(d), d["fig"]
    area = np.outer(np.diff(d["pt"]), np.diff(d["pz"])).ravel()
    bins = np.flatnonzero(reported)
    if not (fig[bins] > 0).all():
        raise SystemExit("STOP: Fig. 5 is blank in a published bin")
    other, seen = bins[bins % NPZ != SEEN], bins[bins % NPZ == SEEN]
    out = {"verdict_bins": len(other), "countings": {}, "column_40_60": {}}
    for k, x in e.items():
        c = closeness(x, fig, area, other)
        out["countings"][k] = {**c, "verdict": verdict(c)}
        out["column_40_60"][k] = closeness(x, fig, area, seen)
    out["test_N"] = telling(e["both"], e["R"], fig, other)
    out["test_R"] = telling(e["both"], e["N"], fig, other)
    out["changed_by_more_than_0.05"] = {k: [int(b) for b in bins if abs(e[k][b] - e["neither"][b]) > CHANGE] for k in ("R", "N", "both")}
    out["bins"] = [{"bin": int(b), "pt_row": int(b // NPZ), "pz_column": int(b % NPZ), "fig5": float(fig[b]),
                    **{k: float(x[b]) for k, x in e.items()}} for b in bins]
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args(argv)
    t = trace2d()
    d = t.load()
    m = t.Metric(d["cov"])
    ok = {"trace_controls": all(v["pass"] for v in t.controls(d, m).values()),
          "same_denominator": bool(np.array_equal(d["off"]["den"], d["R"]["den"])),
          "bins_205": int(m.mask.sum()) == 205, "bins_191_outside_40_60": int((m.cells % NPZ != SEEN).sum()) == 191}
    out = {"schema": "ibu-fig5-compare/1", "controls": ok, "controls_pass": all(ok.values())}
    if out["controls_pass"] and not a.check:
        out.update(compare(d, m.mask))
    print(json.dumps(out, indent=1))
    return 0 if out["controls_pass"] else 8


if __name__ == "__main__":
    sys.exit(main())
