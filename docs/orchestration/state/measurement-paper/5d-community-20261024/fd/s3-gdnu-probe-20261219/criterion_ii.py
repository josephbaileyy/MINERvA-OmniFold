#!/usr/bin/env python3
"""Criterion (ii) of DIR-RULING-S3-GATEA-1219, decided from the probe's committed listing by rule, with no reading by eye
(DIR-RULING-S3-GATEA-PROBE-SCOPE-1219): (ii) passes iff, for EACH of the four excluded CMCs, the keys that differ
between its ModelConfiguration.xml and GDNu20_01a's include at least one key other than HadronTransp-Model.

    python3 -I -B criterion_ii.py <listing.out>     prints one line per CMC and a VERDICT line; exit 0 PASS, 1 FAIL,
                                                    2 if the listing is not a complete, clean probe output (INCOMPLETE)

INCOMPLETE (never PASS) unless: the listing ends with "PROBE DONE"; each of the four has exactly one keydiff block; each
block has only K lines, then exactly one S line of the form "S params-a A params-b B differing-keys N unparsed 0" with
A > 0, B > 0 and N equal to the number of K lines, then "rc=0". It prints keys only, never a value (the listing holds
none for the excluded files).
"""
from __future__ import annotations

import re
import sys

EXCLUDED = ("AR23_20i", "G18_10a", "G18_02a", "G21_11a")
FSI = "HadronTransp-Model"
S_RE = re.compile(r"^S params-a ([0-9]+) params-b ([0-9]+) differing-keys ([0-9]+) unparsed ([0-9]+)$")


def blocks(text: str) -> dict[str, list[list[str]]]:
    """each excluded CMC's keydiff blocks: the lines after its '== keydiff' header up to the next '== ' line"""
    out: dict[str, list[list[str]]] = {e: [] for e in EXCLUDED}
    cur = None
    for line in text.splitlines():
        m = re.fullmatch(r"== keydiff GDNu20_01a (\S+)", line)
        if m:
            cur = out.setdefault(m.group(1), [])
            cur.append([])
            continue
        if line.startswith("== ") or line.startswith("utc-end ") or line == "PROBE DONE":
            cur = None
            continue
        if cur is not None:
            cur[-1].append(line)
    return out


def judge(text: str) -> tuple[int, list[str]]:
    lines: list[str] = []
    if not text.endswith("PROBE DONE\n"):
        return 2, ["INCOMPLETE: the listing does not end with PROBE DONE", "VERDICT: INCOMPLETE"]
    bl = blocks(text)
    extra = sorted(k for k in bl if k not in EXCLUDED)
    if extra:
        return 2, [f"INCOMPLETE: keydiff blocks for CMCs outside the four: {extra}", "VERDICT: INCOMPLETE"]
    ok = True
    for e in EXCLUDED:
        if len(bl[e]) != 1:
            return 2, [f"INCOMPLETE: {e} has {len(bl[e])} keydiff blocks, not 1", "VERDICT: INCOMPLETE"]
        b = bl[e][0]
        k = [l[2:] for l in b if l.startswith("K ")]
        rest = [l for l in b if not l.startswith("K ")]
        m = S_RE.match(rest[0]) if rest else None
        if (len(rest) != 2 or rest[1] != "rc=0" or not m or b[:len(k)] != ["K " + x for x in k]
                or int(m.group(4)) != 0 or int(m.group(1)) == 0 or int(m.group(2)) == 0 or int(m.group(3)) != len(k)
                or len(set(k)) != len(k)):
            return 2, [f"INCOMPLETE: {e}'s keydiff block is not clean: {rest[:3]}", "VERDICT: INCOMPLETE"]
        other = [x for x in k if x != FSI]
        this = bool(other)
        ok = ok and this
        lines.append(f"{e}: {len(k)} differing keys, {len(other)} other than {FSI}: "
                     f"{'NOT FSI-ONLY' if this else 'FSI-ONLY OR IDENTICAL'}; keys {k}")
    lines.append("VERDICT: (ii) " + ("PASS" if ok else "FAIL"))
    return (0 if ok else 1), lines


def main(argv: list[str]) -> int:
    if len(argv) != 1:
        print("usage: criterion_ii.py <listing.out>")
        return 2
    with open(argv[0], encoding="utf-8", errors="strict") as f:
        rc, lines = judge(f.read())
    print("\n".join(lines))
    return rc


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
