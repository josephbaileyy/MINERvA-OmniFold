#!/usr/bin/env python3
"""The 1.17 readout for events with q3 below 1.2 GeV (2026-12-24, director). DECIDED AFTER THE FIRST RESULT (README, "The second readout").

    python3 -I k_check_v2_lowq3.py --events FILE --out NEWDIR

READS: the eight simulated columns of k_check_v2_events.py and two more, true q3 (column 3 of MCgen) and reconstructed q3 (column 3 of MCreco). W passes
through the unzipping buffer and is not kept. Every other member is refused by name.

MEASURES: the readout of eavail_k_check.py, unchanged, once for true q3 in [0, 1.2) GeV and once for reconstructed q3 in [0, 1.2) GeV, and says by a rule
fixed before the run whether the overall ratio and the median are close to 1.17. CANNOT SHOW: how 1.17 was chosen. CANNOT AUTHORIZE: a change of the factor.
"""
import argparse
import hashlib
import json
import os
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
EVENTS_PROGRAM_SHA = "d21ab95fa25bd10f7ec49006582dd4694161d58909ee8a29bef6d3f81d372fa6"   # k_check_v2_events.py, as it ran on 2026-12-24
if hashlib.sha256((HERE / "k_check_v2_events.py").read_bytes()).hexdigest() != EVENTS_PROGRAM_SHA:
    raise SystemExit("[STOP] k_check_v2_events.py is not the file that ran")
sys.path.insert(0, str(HERE))
sys.dont_write_bytecode = True
import k_check_v2_events as V  # noqa: E402

K = V.K
V.COLUMNS = {**V.COLUMNS, "q3_true": ("MCgen", 3, "<f4"), "q3_reco": ("MCreco", 3, "<f4")}   # member_columns() allows what this names, and no more
Q3_MAX = 1.2                                              # GeV: the range of MINERvA's second low-recoil measurement (arXiv:2110.13372)
CLOSE = 0.05                                              # "close to 1.17": within 5% of it, 1.1115 to 1.2285
FIRST_ROWS_USED = 20_401_970                              # the first readout's rows, which this one must find again before it selects


def close(x):
    return None if x is None else bool(abs(x / K.K0 - 1) <= CLOSE)


def reading(sel):
    """The rule fixed before the run. sel: {"true q3": block, "reconstructed q3": block}."""
    mean, median = ([close(b[k]) for b in sel.values()] for k in ("k_sum", "k_median"))
    if None in mean + median:
        return "no reading: a selection is empty"
    if all(mean):
        return "A: at low q3, 1.17 is close to the average that our simulation gives" + ("" if all(median) else ", but not to the median in both selections")
    if any(mean):
        return "D: for the average, the answer depends on which q3 selects the events"
    if all(median):
        return "B: at low q3, 1.17 is close to the median event in our simulation, but not to the average"
    if any(median):
        return "D: 1.17 isn't close to the average, and for the median the answer depends on which q3 selects the events"
    return "C: at low q3, 1.17 is close neither to the average nor to the median in our simulation"


def main(argv=None, events_sha=V.EVENTS_SHA, rows_used=FIRST_ROWS_USED):
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    ap.add_argument("--events", required=True)
    ap.add_argument("--out", required=True)
    o = ap.parse_args(argv)
    try:
        if os.path.lexists(o.out):
            raise K.Stop(2, f"{o.out} exists; give a new directory")
        t0 = time.time()
        a, src = V.read_events(o.events, events_sha)
        used = int(K.select(a, "w_truth")[0].sum())
        if used != rows_used:
            raise K.Stop(5, f"{used} rows before the q3 selection, not the first readout's {rows_used}")
        out = {}
        for name, col in (("true q3", "q3_true"), ("reconstructed q3", "q3_reco")):
            m = (a[col] >= 0) & (a[col] < Q3_MAX)         # -9999, the stored value of a q3 that is not finite, is left out
            b = {k: v[m] for k, v in a.items()}
            out[name] = {**K.analyze(b, "w_truth"), "other_weight": {"weight": "w_reco", "global": K.analyze(b, "w_reco")["global"]},
                         "rows_outside_the_q3_range": int((~m).sum()), "rows_with_negative_q3": int((a[col] < 0).sum())}
        g = {k: v["global"] for k, v in out.items()}
        res = {"decided": "after the first result (k-check-v2.json, ae35208e...)", "q3_range_gev": [0, Q3_MAX], "close_means_within": CLOSE,
               "close_to_1.17": {n: {k: close(b[k]) for k in ("k_sum", "k_median")} for n, b in g.items()}, "reading": reading(g), "selections": out,
               "input": src, "columns": {k: list(v) for k, v in V.COLUMNS.items()}, "rows_note": V.ROWS, "events_program_sha256": EVENTS_PROGRAM_SHA,
               "code_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(), "wall_s": round(time.time() - t0, 2)}
        os.makedirs(o.out, mode=0o700)
        with open(os.path.join(o.out, "k-check-v2-lowq3.json"), "x") as fh:
            json.dump(res, fh, indent=1)
            fh.write("\n")
        print(f"[k] done; the numbers and the reading are in {o.out}/k-check-v2-lowq3.json")
        return 0
    except K.Stop as e:
        print(f"[STOP] {e}", file=sys.stderr)
        return e.code


if __name__ == "__main__":
    sys.exit(main())
