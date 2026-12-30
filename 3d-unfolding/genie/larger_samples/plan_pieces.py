#!/usr/bin/env python3
"""The list of processes for the larger samples, from the measuring job's table (declaration of the larger generator samples, section 2).

    plan_pieces.py table.tsv > plan.tsv          (price and sizes go to stderr)

For each sample and slice the measured processes made n or 2n events; for each step (generate, convert) that gives a start-up time and a time per event.
Where converting 2n events took no longer than converting n (NuWro: the short processes start converting all at once and wait for each other), the whole time
of the 2n events counts as time per event, and the start-up on top: an upper limit. A process gets as many events as fit into TARGET seconds and into its
share of the node's memory: the peak measured, and for each further event its files and the growth of the peak from n to 2n events. The slice from 50 to 100 GeV wasn't
measured: it takes the time, memory and size per event of 10 to 50 GeV, times HIGH. If all samples together need more than 15 node-hours, the first slice
shrinks by whole millions, for the three generators alike. The seeds follow each other from SEED0. Longest processes first. STOP on a failed row, on a
memory of 0 KiB (not measured) and if generating more events took no longer.
"""
import csv
import math
import sys

SAMPLES = ("genie_cv", "genie_mec", "nuwro")
EVENTS = (20_000_000, 10_000_000, 1_000_000)
LANES, SEED0, TARGET, HIGH = 120, 7200000, 1500, 2.0
FILL = (30, 2.5e-5)                     # seconds for reading and adding up: start and per event (4 s for 200,000 events, measured on our machine)
LANE_KIB = 400 * 1024 ** 2 / LANES      # 400 GiB of the node's 512
START, PRICE = 0.25, 15                 # hours before the first process; node-hours at most


def stop(why):
    raise SystemExit("STOP " + why)


def measured(rows):
    """{(sample, slice): (start-up seconds, seconds per event, peak KiB, KiB per event of files and of growing memory)}"""
    table = {}
    for r in rows:
        name = f"{r['sample']} {r['slice_GeV']} {r['lane']} {r['step']}"
        if r["rc"] != "0" or r["events_made"] != r["events_asked"] or not r["bytes"].isdigit():
            stop(f"{name} failed")
        if not r["peak_KiB"].isdigit() or int(r["peak_KiB"]) == 0:
            stop(f"{name}: memory not measured")
        x = table.setdefault((r["sample"], r["slice_GeV"]), {}).setdefault(r["step"], {})
        x.setdefault(int(r["events_asked"]), []).append((float(r["seconds"]), int(r["peak_KiB"]), int(r["bytes"]) / 1024))
    out = {}
    for key, steps in table.items():
        sizes = sorted({n for x in steps.values() for n in x})
        if set(steps) != {"generate", "convert"} or len(sizes) != 2 or any(len(x) != 2 for x in steps.values()):
            stop(f"{key}: not two steps with two numbers of events each")
        start = per = peak = files = grow = 0
        for step, x in steps.items():
            (t1, p1, _), (t2, p2, _) = ([sum(v) / len(v) for v in zip(*x[n])] for n in sizes)
            slope, first = (t2 - t1) / (sizes[1] - sizes[0]), max(0.0, t1 - (t2 - t1) / (sizes[1] - sizes[0]) * sizes[0])
            if slope <= 0:
                if step == "generate":
                    stop(f"{key}: {slope} seconds per event")
                slope, first = t2 / sizes[1], t1
            start, per = start + first, per + slope
            grow = max(grow, (p2 - p1) / (sizes[1] - sizes[0]))
            peak = max(peak, *(v[1] for y in x.values() for v in y))
            files += max(v[2] / n for n, y in x.items() for v in y)
        out[key] = (start, per, peak, files + grow)
    return out


def size(total, m):
    """(processes, events of each): the fewest equal processes that fit into the time and the memory"""
    start, per, peak, more = m
    most = min((TARGET - start - FILL[0]) / (per + FILL[1]), (LANE_KIB - peak) / more)
    pieces = max(1, math.ceil(total / most)) if most > 0 else stop("no process fits")
    while total % pieces:
        pieces += 1
    return pieces, total // pieces


def plan(m, first=EVENTS[0]):
    rows = []
    for s in SAMPLES:
        lo = "0.5" if s == "nuwro" else "0"
        low, mid = m[s, f"{lo}-10"], m[s, "10-50"]
        for (a, b), total, x in (((lo, "10"), first, low), (("10", "50"), EVENTS[1], mid), (("50", "100"), EVENTS[2], (mid[0], *(HIGH * v for v in mid[1:])))):
            k, n = size(total, x)
            rows.append([s, a, b, k, n, x[0] + FILL[0] + n * (x[1] + FILL[1])])
    rows.sort(key=lambda r: -r[5])
    seed = SEED0
    for r in rows:
        r.insert(5, seed)
        seed += r[3]
    return rows


def hours(rows):
    """Node-hours: all processes on LANES places, one longest process as a margin for the end, and the start."""
    return sum(r[3] * r[6] for r in rows) / LANES / 3600 + max(r[6] for r in rows) / 3600 + START


def main(argv):
    with open(argv[0], newline="") as f:
        m = measured(csv.DictReader(f, delimiter="\t"))
    want = {(s, x) for s in SAMPLES for x in ("0.5-10" if s == "nuwro" else "0-10", "10-50")}
    if set(m) != want:
        stop(f"the table holds {sorted(m)}")
    first = EVENTS[0]
    while hours(rows := plan(m, first)) > PRICE:
        first -= 1_000_000
        if first <= 0:
            stop(f"more than {PRICE} node-hours without the first slice")
    print("# generator\tGeV from\tto\tprocesses\tevents of each\tfirst seed")
    for r in rows:
        print(*r[:6], sep="\t")
        print(f"{r[0]} {r[1]}-{r[2]}: {r[3]} processes of {r[4]} events, {r[6]:.0f} s each", file=sys.stderr)
    print(f"first slice {first} events; {hours(rows):.2f} node-hours; {sum(r[3] for r in rows)} processes; last seed {rows[-1][5] + rows[-1][3] - 1}", file=sys.stderr)


if __name__ == "__main__":
    main(sys.argv[1:])
