#!/usr/bin/env python3
"""EAVAIL139 binding U1, U-C: the worst-case elapsed time of the U-C job, simulated in the supervisor's launch order.

Usage: uc_schedule.py BINDING_DIR      prints one line per lane and the makespan; exit 1 if the makespan with 15%
                                       headroom exceeds the filled connect's LIMIT_S

Per-unit caps are the MAXIMA measured in U-A (receipts/fetch-ua-20261206/out/lane*/out/steps.json):
- an S1 universe: the longest s5p_universe step (one universe each in U-A's 2a lanes);
- an unfold: the longest s5p_numerics step divided by its unfold count (5 per Set A row, 1 for O5);
- B5 re-dump: the longest rerun-bkg step; the other steps (verify, copy-fu): the largest per-lane sum.
Each U-C lane costs overhead + B5 + its unit count x the cap. The supervisor (eavail139_u1.sbatch.template) starts the
lanes in CONFIGS order, at most PAR at a time, each as soon as a slot frees; this replays that greedy order.
"""
import heapq
import json
import os
import re
import sys

UA = "receipts/fetch-ua-20261206/out"
HEADROOM = 1.15


def caps(bdir):
    uni, unf, bkg, over = 0.0, 0.0, 0.0, 0.0
    for lane in range(8):
        steps = json.load(open(os.path.join(bdir, UA, f"lane{lane}", "out", "steps.json")))
        over = max(over, sum(s.get("seconds", 0) for s in steps if s["kind"] != "rerun"))
        for s in steps:
            if s["kind"] != "rerun":
                continue
            n = s["step"]
            if n == "rerun-bkg":
                bkg = max(bkg, s["seconds"])
            elif n.startswith("rerun-s1_pilot_"):
                uni = max(uni, s["seconds"])
            elif n.startswith("rerun-rep"):
                unf = max(unf, s["seconds"] / 5)
            elif n == "rerun-o5":
                unf = max(unf, s["seconds"])
            else:
                sys.exit(f"REFUSED: unknown U-A step {n}")
    if not (uni and unf and bkg):
        sys.exit("REFUSED: a cap is zero (fails closed)")
    return uni, unf, bkg, over


def connect_fields(bdir):
    text = open(os.path.join(bdir, "eavail139_u1_connect_uc.sh")).read()
    get = lambda k: re.search(rf"^{k}=(\S+)$", text, re.M).group(1)
    configs = re.search(r'^CONFIGS="([^"]*)"$', text, re.M).group(1).split()
    return configs, int(get("PAR")), int(get("LIMIT_S"))


def main(argv):
    if len(argv) != 1:
        sys.exit(__doc__)
    bdir = argv[0]
    uni, unf, bkg, over = caps(bdir)
    configs, par, limit = connect_fields(bdir)
    cost = []
    for name in configs:
        c = json.load(open(os.path.join(bdir, name)))
        rr = [s for s in c["steps"] if s["kind"] == "rerun" and s["name"] != "rerun-bkg"]
        if len(rr) != 1:
            sys.exit(f"REFUSED: {name} has {len(rr)} producer steps")
        unit = uni if rr[0]["tool"].endswith("/s5p_universe.py") else unf
        cost.append((name, over + bkg + len(rr[0]["outputs"]) * unit))
    slots = [0.0] * par
    heapq.heapify(slots)
    for name, t in cost:
        start = heapq.heappop(slots)
        heapq.heappush(slots, start + t)
        print(f"{name} start {start:.0f} s, cost {t:.0f} s")
    span = max(slots)
    ok = span * HEADROOM <= limit
    print(f"caps: universe {uni} s, unfold {unf:.1f} s, B5 {bkg} s, other {over} s per lane (U-A maxima, M)")
    print(f"MAKESPAN {span:.0f} s; x{HEADROOM} = {span * HEADROOM:.0f} s; LIMIT_S {limit}: {'OK' if ok else 'OVER'}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
