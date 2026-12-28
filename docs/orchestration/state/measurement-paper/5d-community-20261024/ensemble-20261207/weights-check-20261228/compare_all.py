#!/usr/bin/env python3
"""compare_all.py OWN_DIR THEIR_DIR [--unfoldings 2204]: ownbins.py's and newbins.py's results in the ten binnings, term by term.

Limits: cross section and every unfolding's value in every bin 1e-10 (relative); every matrix element 1e-9 of the two bins' total uncertainties; each source's own
uncertainty 1e-4 (relative) where it is above 0.01% of the bin. Labels, edges, names, shapes and the places with nan have to be the same. Anything that is missing,
or can't be compared, fails; so does a bin without an event of one of the run periods (its other terms are compared). It prints differences and counts, and no value of a cross section. Exit 0 only if everything is met.
"""
import argparse
import sys
from pathlib import Path

import numpy as np

T = ("statistics", "flux", "interaction", "detector", "shifted_kinematics", "response", "normalization", "starting_shape", "run_periods", "scaling")
NAMES = ("pt_pz", "pt", "pz", "total", "eavail", "q3", "W", "eavail_q3", "eavail_W", "sixteen")
LABEL = {"as in our result": "scaling as in our result", "carried over": "scaling carried over, by assumption",
         "no scaling": "no scaling available: too small by an unknown amount", "empty": "empty"}


def relative(x, y):
    """Largest |y / x - 1|, with zeros only where both are zero; nan or a zero on one side gives inf."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    if x.shape != y.shape or not (np.isfinite(x).all() and np.isfinite(y).all()) or ((x == 0) != (y == 0)).any():
        return np.inf
    g = x != 0
    return float(np.max(np.abs(y[g] / x[g] - 1))) if g.any() else 0.0


def one(a, b, unfoldings):
    """(problems, {what: largest difference})"""
    bad, d, n = [], {}, a["f"].size
    labels = [LABEL[x] for x in a["labels"].tolist()]
    if labels != b["labels"].tolist():
        bad.append("labels")
    if sorted(k for k in a if k.startswith("edges_")) != sorted(k for k in b if k.startswith("edges_")) or any(not np.array_equal(a[k], b[k]) for k in a if k.startswith("edges_")):
        bad.append("edges")
    na, nb = a["names"].tolist(), b["names"].tolist()
    if sorted(na) != sorted(nb) or len(set(na)) != len(na) or unfoldings not in (None, len(na)):
        return [*bad, "names of the unfoldings"], d
    d["f"] = relative(a["f"], b["f"])
    d["X"] = relative(a["X"], np.asarray(b["X"])[[nb.index(m) for m in na]])
    use = ~(a["labels"] == "empty")
    scaled = use & ~(a["labels"] == "no scaling")
    lack = a["lacks_a_period"]
    if lack.any():
        bad.append(f"{int(lack.sum())} bins lack a run period: this term and the two sums can't be compared there")
    if not use.any():
        return [*bad, "no bin with events"], d
    with np.errstate(invalid="ignore"):
        sig = np.sqrt(sum(np.diag(a[f"V_{k}"]) for k in T if k != "scaling" and not (k == "run_periods" and lack.any())) + np.where(scaled, np.diag(a["V_scaling"]), 0))
    if not (sig[use] > 0).all():
        return [*bad, "a bin without an uncertainty"], d
    own = 0.0
    for k in ("total", "without_scaling", *T):
        x, y = a[f"V_{k}"], b[f"V_{k}"]
        if x.shape != (n, n) or y.shape != (n, n):
            return [*bad, f"shape of V_{k}"], d
        inside = scaled if k in ("total", "scaling") else use       # an empty bin, and the scaling where none is available, have no value to compare
        if k in ("total", "without_scaling", "run_periods"):
            inside = inside & ~lack
        full = np.ix_(~lack, ~lack)
        if k in ("total", "without_scaling") and not np.array_equal(np.isnan(x[full]), np.isnan(y[full])):
            bad.append(f"nan in V_{k}")
        g = np.ix_(inside, inside)
        if not inside.any():
            d[k] = 0.0
            continue
        d[k] = float(np.max(np.abs(x[g] - y[g]) / np.outer(sig, sig)[g])) if np.isfinite(x[g]).all() and np.isfinite(y[g]).all() else np.inf
        with np.errstate(invalid="ignore"):
            sx, sy = np.sqrt(np.diag(x)[inside]), np.sqrt(np.diag(y)[inside])
        q = sx > 1e-4 * a["f"][inside]
        own = max(own, relative(sx[q], sy[q]))
    d["own uncertainty"] = own
    d["share_outside_cells, absolute"] = float(np.max(np.abs(a["share_outside_cells"][use] - b["share_outside_cells"][use])))
    d["share_undefined, absolute"] = float(np.max(np.abs(a["share_undefined"][use] - b["share_undefined"][use])))
    limit = {"f": 1e-10, "X": 1e-10, "own uncertainty": 1e-4, "share_outside_cells, absolute": 1e-9, "share_undefined, absolute": 1e-9}
    bad += [k for k, v in d.items() if not v <= limit.get(k, 1e-9)]       # so nan fails as well
    return bad, d


def main():
    p = argparse.ArgumentParser(allow_abbrev=False)
    p.add_argument("own", type=Path)
    p.add_argument("their", type=Path)
    p.add_argument("--unfoldings", type=int)
    a = p.parse_args()
    fail, worst = 0, {}
    for n in NAMES:
        try:
            x, y = (dict(np.load(d / f"{n}.npz", allow_pickle=False)) for d in (a.own, a.their))
            bad, d = one(x, y, a.unfoldings)
            size = x["f"].size
        except (OSError, KeyError, ValueError, IndexError, TypeError) as e:
            bad, d, size = [f"can't be compared: {type(e).__name__}"], {}, 0
        fail += bool(bad)
        for k, v in d.items():
            worst[k] = max(worst.get(k, 0.0), v)
        print(f"{n:10s} {'FAIL ' + str(bad) if bad else 'ok'}  {size} bins" + (f", {int((x['labels'] == 'empty').sum())} empty, {len(x['names'])} unfoldings" if size else ""))
    print("largest differences:")
    for k, v in worst.items():
        print(f"  {k:32s} {v:.1e}")
    print(f"{'ALL TEN BINNINGS AGREE' if not fail else f'{fail} BINNINGS FAIL'}")
    return int(bool(fail))


if __name__ == "__main__":
    sys.exit(main())
