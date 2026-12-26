#!/usr/bin/env python3
"""The first look at the fetched output, before the 2D run uses the files: python3 -B read_records.py <s.out of the fetch>

For each of the 24 event files: how many simulated events came on top of today's file, beside the 2,801 of the central file that have no true q3 or W, and how
many background events (the director, 26 December 2026). The 21 files of the whole exposure stand beside their median; the three run periods beside their sum.
It judges nothing. Exit 0: all 24 records are there; 1: one is missing, twice there or not readable."""
import json
import re
import statistics
import sys
from pathlib import Path

CENTRAL = 2801
NAME = re.compile(r"(?:shifted|response|period)_\w+")


def records(text):
    out = {}
    for name, body in re.findall(r"^== FILE out/(\w+)_2v\.done$\n(.*?)^== END out/\1_2v\.done$", text, re.M | re.S):
        if NAME.fullmatch(name):
            if name in out:
                raise ValueError(f"{name} is there twice")
            out[name] = json.loads(body)
    return out


def table(rec):
    whole = {n: r for n, r in rec.items() if not n.startswith("period")}
    mid = statistics.median(r["on_top"] for r in whole.values())
    lines = [f"{'file':32}{'on top':>8}{'- 2801':>8}{'- median':>10}{'selected':>10}{'background':>12}"]
    for n, r in sorted(whole.items(), key=lambda x: (-abs(x[1]["on_top"] - mid), x[0])):          # the one farthest from the others first
        lines.append(f"{n:32}{r['on_top']:8d}{r['on_top'] - CENTRAL:+8d}{r['on_top'] - mid:+10.1f}{r['on_top_selected']:10d}{r['background_on_top']:12d}")
    lines.append(f"median of the {len(whole)} files of the whole exposure: {mid:.1f}")
    part = {n: r for n, r in rec.items() if n.startswith("period")}
    for n, r in sorted(part.items()):
        lines.append(f"{n:32}{r['on_top']:8d}{'':18}{r['on_top_selected']:10d}{r['background_on_top']:12d}")
    s = sum(r["on_top"] for r in part.values())
    lines.append(f"sum of the {len(part)} run periods: {s}, {s - CENTRAL:+d} against {CENTRAL}")
    return "\n".join(lines)


def main():
    try:
        rec = records(Path(sys.argv[1]).read_text())
        n = (sum(not x.startswith("period") for x in rec), sum(x.startswith("period") for x in rec))
        if n != (21, 3):
            raise ValueError(f"{n[0]} records of the whole exposure and {n[1]} of run periods, not 21 and 3")
        print(table(rec))
    except (ValueError, KeyError) as e:
        print(f"STOP {type(e).__name__}: {e}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
