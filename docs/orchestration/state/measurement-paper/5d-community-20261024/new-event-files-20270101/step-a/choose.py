#!/usr/bin/env python3
"""Which files steps 0 and A read, chosen by rule before anybody has opened a new one.

  choose.py OLD.txt NEW.tsv files.tsv                     the choice
  choose.py files.tsv expected.json expected-step0.json   files and runs for the comparison programs, from files.tsv

OLD: the paths of our 2,307 event files (energy-constants-2/event-paths.txt).  NEW: MINERvA's public list with sizes (public-store-20270101T0330Z.tsv).  Old and new belong together by
sample, period, and run number, which is in the file's name.
Rule: period 1L whole. Of every other period the simulation file with the lowest run number, and five data files: of the runs whose new file is at least as large as the period's median,
in the order of their numbers, those at 1/10, 3/10, 5/10, 7/10 and 9/10 of the list. Step 0 reads all old data files and the same old simulation files.
EMPTY: runs whose new file has no events and no exposure, found on 1 January 2027 after the first job stopped there. They go out in both versions, as STEP-A-COUNTING-4 section 3 says for runs without
usable exposure; the old file stays in step 0.
files.tsv: table name, version, sample, period, run, bytes (new files only, else 0), path; old files that only step 0 needs have `step0` instead of `A` in the last column."""
import csv
import json
import re
import statistics
import sys

EMPTY = {("data", "1L", 19169)}
PERIODS = "1A 1B 1C 1D 1E 1F 1G 1L 1M 1N 1O 1P".split()


def add(to, key, what):
    if key in to:
        raise SystemExit(f"STOP two files of {key}: {to[key][1]} and {what[1]}")
    to[key] = what


def main(old, new, files):
    o, n = {}, {}
    for line in open(old):
        m = re.search(r"/(Data|MC)/(?:StandardMC/)?Playlist(\w+)/[^/]*_run(\d+)_Playlist\.root$", line.strip())
        add(o, (m[1].lower(), m[2], int(m[3])), (0, line.strip()))
    for r in csv.DictReader(open(new), delimiter="\t"):
        m = re.search(r"_FHC_(Data|MC)_Standard\w+_Run(\d+)_Playlist(\w+)\.root$", r["file"])
        if m:
            add(n, (m[1].lower(), m[3], int(m[2])), (int(r["bytes"]), r["folder"] + "/" + r["file"]))
    if len(o) != 2307 or set(o) != set(n):
        raise SystemExit(f"STOP {len(o)} old and {len(n)} new files, and they aren't the same runs")
    rows = []
    for sample in ("data", "mc"):
        for p in PERIODS:
            runs = sorted(k[2] for k in n if k[:2] == (sample, p))
            if p == "1L":
                take = [r for r in runs if (sample, p, r) not in EMPTY]
            elif sample == "mc":
                take = runs[:1]
            else:
                half = statistics.median(n[(sample, p, r)][0] for r in runs)
                big = [r for r in runs if n[(sample, p, r)][0] >= half]
                take = [big[(2 * k + 1) * len(big) // 10] for k in range(5)]
            assert len(set(take)) == len(take)
            for i, r in enumerate(take + [r for r in runs if r not in take and sample == "data"]):
                for version, d in (("old", o), ("new", n)):
                    size, path = d[(sample, p, r)]
                    if version == "new" and i >= len(take):
                        continue
                    rows.append((f"{version}_{sample}_{p}_{i}", version, sample, p, r, size, path, "A" if i < len(take) else "step0"))
    with open(files, "w") as fh:
        fh.writelines("\t".join(map(str, r)) + "\n" for r in rows)
    print({v: {s: [sum(r[1:3] == (v, s) and r[7] == u for r in rows) for u in ("A", "step0")] for s in ("data", "mc")} for v in ("old", "new")}, "new bytes", sum(r[5] for r in rows))


def lists(files, expected, step0):
    exp, exp0 = {}, {}
    for line in open(files):
        _, version, sample, p, run, _, path, use = line.rstrip("\n").split("\t")
        for e in ([exp] if use == "A" else []) + ([exp0] if version == "old" else []):
            e.setdefault(version, {}).setdefault(sample, {}).setdefault(p, {})[path.rsplit("/", 1)[1]] = [int(run)]
    for to, e in ((expected, exp), (step0, exp0)):
        with open(to, "w") as fh:
            json.dump(e, fh, indent=1, sort_keys=True)
            fh.write("\n")


if __name__ == "__main__":
    (main if sys.argv[3].endswith(".tsv") else lists)(*sys.argv[1:])
