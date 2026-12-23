#!/usr/bin/env python3
"""The purity-subtracted pseudo-experiments at 139.57 MeV, read by section 2 of tier3-design's RULES.md (sha256 2af27cfb..., fixed before any result).

    python3 -B read_purity139.py --results DIR --out FILE.json

DIR is the unpacked run folder. It reads the nine fits with background, the four without, and the background share: simulation only. It never opens
out/data/. For each of the 42 cells in available energy and W: the residual (result / truth - 1, in percent) of every experiment, its mean and its
standard error. Then the rules' conditions for the six highest-W cells EW5, 11, 17, 23, 29 and 35, and the wording that they allow.

MEASURES: the bias of purity subtraction in pseudo-experiments at nominal truth. PRELIMINARY until version 2 is released.
CANNOT AUTHORIZE: a sentence of the note, or opening the fit of the data.
"""
import argparse
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
REPO = next(p for p in HERE.parents if (p / "nd-unfolding").is_dir())
sys.path.insert(0, str(REPO / "nd-unfolding"))
import s5c_coverage  # noqa: E402

RULES = REPO / "docs/orchestration/state/v2-20261130/purity139-20261222/RULES.md"
RULES_SHA = "2af27cfb8d6ca23d15fdcd6d1482f97822eaf704543951a1382881bb6ff9d61e"
SIX = [f"EW{i}" for i in (5, 11, 17, 23, 29, 35)]
SEEDS = {"bkg": range(73001, 73010), "nobkg": range(73001, 73005)}
SHARED = range(73001, 73005)                                                # the seeds of both sets
META = {"config": "deterministic", "estimator_seed": 42, "iters": 5, "truth": "nominal", "amplitude": 0.0,
        "input_npz_sha256": "3fcf34c28da5c79ed174a87b2e4342a37d448c64721712c09333402e7685aa0f"}


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def residuals(folder, U):
    """{set: array (experiments, cells)} in percent, after a check of every file's sha256 and record."""
    listed = dict(reversed(ln.split("  ")) for ln in (folder / "products.sha256").read_text().splitlines())
    out = {}
    for kind, seeds in SEEDS.items():
        rows = []
        for s in seeds:
            name = f"out/{kind}/{kind}_s{s}.npz"
            if sha(folder / name) != listed[name]:
                raise SystemExit(f"STOP {name}: another sha256 than in products.sha256")
            with np.load(folder / name, allow_pickle=False) as z:
                m, x, t = json.loads(str(z["meta"])), z["xsec_flat"], z["xtrue_flat"]
            want = META | {"pseudo_seed": s, "split_key": s, "no_background": kind == "nobkg"}
            bad = [k for k, v in want.items() if m[k] != v]
            if bad or not (np.all(np.isfinite(x)) and np.all(np.isfinite(t))):
                raise SystemExit(f"STOP {name}: {', '.join(bad) or 'a number that is not finite'}")
            rows.append(100 * ((U @ x) / (U @ t) - 1))
        out[kind] = np.array(rows)
    return out


def summary(r):
    return r.mean(0), r.std(0, ddof=1) / np.sqrt(len(r))


def verdict(names, r):
    """The rows of the rules' table that can be decided from these fits."""
    at = [names.index(c) for c in SIX]
    seven = at + [names.index("EW41")]
    mean, se = summary(r["bkg"])
    low = bool(np.all(mean[at] < -3 * se[at]))
    out = {"six_low_by_more_than_3_se": low, "smallest_significance": float(np.min(-mean[at] / se[at])),
           "low_range_percent": sorted([float(-mean[at].max()), float(-mean[at].min())]), "seven_cells_range_percent": [float(mean[seven].min()), float(mean[seven].max())]}
    four = r["bkg"][[list(SEEDS["bkg"]).index(s) for s in SHARED]].mean(0)
    ratio = np.abs(r["nobkg"].mean(0)[at]) / np.abs(four[at])
    out |= {"ratio_without_over_with": dict(zip(SIX, ratio.tolist())), "largest_ratio": float(ratio.max())}
    out["cause"] = ("the background causes it" if low and np.all(ratio < 0.1) else "the background causes most of it" if low and np.all(ratio < 0.5) else "no statement about the cause")
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0], allow_abbrev=False)
    ap.add_argument("--results", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    if sha(RULES) != RULES_SHA:
        raise SystemExit("STOP the rules are not the committed ones")
    contract = json.loads((REPO / "docs/orchestration/state/s5c/contract.json").read_text())
    U, names = s5c_coverage.reported_functionals(contract)
    keep = [names.index(f"EW{i}") for i in range(42)]
    U, names = U[keep], [names[i] for i in keep]
    r = residuals(a.results, U)
    share = json.loads((a.results / "out/background_share.json").read_text())
    if share["inputs_sha256"]["of_inputs_5d_v2.npz"] != META["input_npz_sha256"]:
        raise SystemExit("STOP the background share was made from other events")
    res = {"schema": "purity139-bias/1", "status": "PRELIMINARY", "definition": "139", "rules_sha256": RULES_SHA, "cells": names, "seeds": {k: list(v) for k, v in SEEDS.items()},
           "background_over_signal_high_W": share["background_over_signal"], "products_sha256": sha(a.results / "products.sha256"), "program_sha256": sha(__file__)}
    for k, x in r.items():
        mean, se = summary(x)
        res[k] = {"n": len(x), "mean_percent": mean.tolist(), "standard_error_percent": se.tolist(), "each_percent": x.tolist()}
    res["verdict"] = verdict(names, r)
    with open(a.out, "x") as f:
        f.write(json.dumps(res, indent=1) + "\n")
    print(json.dumps(res["verdict"], indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
