#!/usr/bin/env python3
"""Fail loudly unless every citation in citations.tsv holds at the pinned commit.

Usage: check_citations.py SHA [citations.tsv]
Each row is path<TAB>line<TAB>needle; the needle must occur in that 1-indexed line of
`git show SHA:path`. Exit 0 if all hold, 1 if any fails, 2 on bad input. Records only: it reads
the named blobs and nothing else.
"""
import os
import subprocess
import sys


def main(argv):
    if len(argv) not in (2, 3) or len(argv[1]) != 40:
        print("usage: check_citations.py SHA40 [citations.tsv]", file=sys.stderr)
        return 2
    sha = argv[1]
    tsv = argv[2] if len(argv) == 3 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "citations.tsv")
    rows = []
    with open(tsv, encoding="utf-8") as fh:
        for n, raw in enumerate(fh, 1):
            if not raw.strip() or raw.startswith("#"):
                continue
            parts = raw.rstrip("\n").split("\t")
            if len(parts) != 3 or not parts[1].isdigit():
                print(f"BAD ROW {n}: {raw!r}", file=sys.stderr)
                return 2
            rows.append((parts[0], int(parts[1]), parts[2]))
    if not rows:
        print("no citations", file=sys.stderr)
        return 2
    bad = 0
    for path, line, needle in rows:
        res = subprocess.run(["git", "show", f"{sha}:{path}"], capture_output=True)
        if res.returncode != 0:
            print(f"FAIL {path}:{line}: not at {sha[:8]}")
            bad += 1
            continue
        lines = res.stdout.decode("utf-8").split("\n")
        if line > len(lines) or needle not in lines[line - 1]:
            print(f"FAIL {path}:{line}: needle not in line")
            bad += 1
        else:
            print(f"OK   {path}:{line}")
    print(f"CITATIONS {len(rows) - bad}/{len(rows)} hold at {sha}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
