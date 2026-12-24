#!/usr/bin/env python3
"""Reproduce the compute-director's classification of the rerun witness STOP (2026-12-10).

Rule: volatile = timing; paths compared after root substitution. A diff line is
  class (i)  if its meta key ends in "refinement.seconds" (wall time), or
  class (ii) if its meta key ends in "forcedbins_filename" and the old value equals the new one after
             substituting the old run root pfbs-20261209 -> pfbs-20261210 (the rerun's one required change).
Anything else is OTHER. Exit 0 only if every line is (i) or (ii); 1 otherwise.
    classify_witness_diffs.py <pfbs-witness-62950872.json>
"""
import json
import re
import sys

OLD, NEW = "/pscratch/sd/j/josephrb/pfbs-20261209/", "/pscratch/sd/j/josephrb/pfbs-20261210/"
LINE = re.compile(r"^(?P<file>[^:]+\.npz):meta\.(?P<key>[^:]+): (?P<old>.+) != (?P<new>.+)$")


def classify(diff: str) -> str:
    m = LINE.match(diff)
    if not m:
        return "OTHER"
    key = m["key"]
    if key == "refinement.seconds" or key.endswith(".refinement.seconds"):
        float(m["old"]), float(m["new"])  # wall times are numbers
        return "i"
    if key.endswith("forcedbins_filename"):
        old, new = json.loads(m["old"]), json.loads(m["new"])
        if isinstance(old, str) and old.startswith(OLD) and old.replace(OLD, NEW, 1) == new:
            return "ii"
    return "OTHER"


def main(path: str) -> int:
    doc = json.load(open(path))
    diffs = doc["diffs"]
    counts = {"i": 0, "ii": 0, "OTHER": 0}
    for d in diffs:
        c = classify(d)
        counts[c] += 1
        if c == "OTHER":
            print("OTHER:", d)
    print(json.dumps({"witness": doc["witness"], "compared": doc["compared"], "diffs": len(diffs), **counts}))
    return 0 if counts["OTHER"] == 0 and len(diffs) == counts["i"] + counts["ii"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
