#!/usr/bin/env python3
"""The result of the two pion variations, from the processes' sums (job pionfsi).   readout.py SUMS.jsonl --out NEW.json

A bin's shift is (its share of all charged-current events with the variation's weights) / (the same with weights 1) - 1; grwght1p's variations don't
change the total cross section. The statistical error is the delete-one-process jackknife, so it needs no assumption about the weights.

THE RULE, fixed before the run: "less than 1% in every bin" holds if |shift| + 2 errors is below 1% for both variations at -1 and +1 sigma in all
seven E_avail bins at 139.57 MeV. Otherwise the note gives the largest shift. The 135 MeV shifts are printed beside the note's old 0.74% and 0.82%
and decide nothing.
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np

from pion_sums import DIALS, EDGES, MASS, need

LIMIT, PROCESSES = 0.01, 120
OLD = {"FrInel_pi": 0.00745, "FrAbs_pi": 0.00824}              # 135 MeV, 2 million events, genie_fsi_*_xsec3d_summary.txt


def shift(B, A):
    """B: ... x 3 x bins, A: ... x 3 -> the shift at -1 and +1 sigma, ... x 2 x bins, the last row of bins being their sum."""
    B = np.concatenate([B, B.sum(-1, keepdims=True)], -1)
    r = B / A[..., None]
    return r[..., [0, 2], :] / r[..., [1], :] - 1


def with_error(B, A):
    """Value from all processes, error from leaving out one at a time."""
    n = len(B)
    left_out = shift(B.sum(0) - B, A.sum(0) - A)
    return shift(B.sum(0), A.sum(0)), np.sqrt((n - 1) / n * ((left_out - left_out.mean(0)) ** 2).sum(0))


def readout(rows):
    need(sorted(r["process"] for r in rows) == list(range(PROCESSES)), f"not the {PROCESSES} processes, once each")
    need(len({r["events"] for r in rows}) == 1, "the processes made different numbers of events")
    for r in rows:                                             # a variation that does nothing would pass the rule with a shift of 0
        for key, b in r["bins"].items():
            need(b[0] != b[1] and b[2] != b[1], f"process {r['process']}, {key} MeV: the variation doesn't change the weights")
    out = {"events": sum(r["events"] for r in rows), "charged_current": sum(r["cc"] for r in rows), "in_phase_space": sum(r["inside"] for r in rows),
           "outside_the_bins": {m: sum(r["outside_the_bins"][m] for r in rows) for m in MASS}, "edges_GeV": EDGES, "shifts": {}}
    for d in DIALS:
        A = np.array([r["all_cc"][d] for r in rows])
        for m in MASS:
            v, e = with_error(np.array([r["bins"][f"{d}/{m}"] for r in rows]), A)
            need(np.isfinite(v).all() and np.isfinite(e).all(), f"{d}, {m} MeV: an empty bin")
            out["shifts"][f"{d}/{m}"] = {"sigma": [-1, 1], "bins": v[:, :-1].tolist(), "bins_error": e[:, :-1].tolist(), "total": v[:, -1].tolist(), "total_error": e[:, -1].tolist()}
    top = {k: float((np.abs(s["bins"]) + 2 * np.array(s["bins_error"])).max()) for k, s in out["shifts"].items()}
    out["largest_shift"] = {k: float(np.abs(s["bins"]).max()) for k, s in out["shifts"].items()}
    out["largest_shift_plus_two_errors"] = top
    out["less_than_1_percent_in_every_bin"] = all(top[f"{d}/139.57"] < LIMIT for d in DIALS)
    return out


def show(o):
    print(f"{o['events']} events, {o['charged_current']} charged-current, {o['in_phase_space']} in the phase space; outside the bins: {o['outside_the_bins']}")
    for k, s in o["shifts"].items():
        print(f"\n{k} MeV: shift of dsigma/dE_avail in %, with its statistical error\n  bin (GeV)       -1 sigma          +1 sigma")
        for i, (a, b) in enumerate(zip(EDGES, EDGES[1:])):
            print(f"  {a:4.1f} - {b:5.1f}  " + "   ".join(f"{100 * s['bins'][j][i]:+.3f} +- {100 * s['bins_error'][j][i]:.3f}" for j in (0, 1)))
        print("  all           " + "   ".join(f"{100 * s['total'][j]:+.3f} +- {100 * s['total_error'][j]:.3f}" for j in (0, 1)))
    for d in DIALS:
        print(f"\n{d}, largest shift: {100 * o['largest_shift'][d + '/139.57']:.2f}% at 139.57 MeV, {100 * o['largest_shift'][d + '/135']:.2f}% at 135 MeV (the note's old value: {100 * OLD[d]:.2f}%)", end="")
    print("\n\n'less than 1% in every bin' at 139.57 MeV:", "HOLDS" if o["less_than_1_percent_in_every_bin"] else "DOES NOT HOLD: the note gives the largest shift")


def main(argv=None):
    ap = argparse.ArgumentParser(allow_abbrev=False)
    ap.add_argument("sums", type=Path)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    need(not a.out.exists(), f"{a.out} exists")
    o = readout([json.loads(x) for x in a.sums.read_text().splitlines()])
    show(o)
    a.out.write_text(json.dumps(o, indent=1) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
