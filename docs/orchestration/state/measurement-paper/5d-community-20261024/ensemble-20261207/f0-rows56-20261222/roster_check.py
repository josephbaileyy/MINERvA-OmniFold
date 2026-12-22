#!/usr/bin/env python3
"""F0 rows 5-6: check that every retained reference has exactly one task line (eav139, 2026-12-22).

    python3 -I -B roster_check.py <repo checkout>

Reads two committed records: SHA256SUMS.f0b lines 143-8465 (the 7,176 + 1,147 references) and
state/s5p/prod/tables/{cal,pow}-*.tsv (the argv, several seeds a line). A line makes <--out>/<--tag>_s<seed>.npz for
each seed of --pseudo-seeds. Standard library only; exit 1 on any failed check. It prints counts, never a value of a
product."""
import collections
import glob
import os
import sys

S = "docs/orchestration/state/"
F0B = S + ("measurement-paper/5d-community-20261024/fd/retention-20261110/hpss-20261111/manifests/SHA256SUMS.f0b")
VARY = {"--pseudo-seeds", "--tag", "--out", "--hypothesis", "--alternative", "--alternative-truth",
        "--alternative-amplitude"}


def need(cond, msg):
    if not cond:
        sys.exit(f"FAIL {msg}")


def options(cells):
    o, k = {}, 0
    while k < len(cells):
        need(cells[k].startswith("--") and cells[k] not in o, f"option {cells[k]!r}")
        if k + 1 < len(cells) and not cells[k + 1].startswith("--"):
            o[cells[k]], k = cells[k + 1], k + 2
        else:
            o[cells[k]], k = True, k + 1
    return o


def main(repo):
    os.chdir(repo)
    rows = [ln.rstrip("\n").split(None, 1) for ln in open(F0B)]
    need(len(rows) == 8545, f"SHA256SUMS.f0b has {len(rows)} lines")
    refs = {"5 (calibration)": rows[142:7318], "6 (power)": rows[7318:8465]}
    made, values, nseeds, lines = {}, collections.defaultdict(collections.Counter), collections.Counter(), 0
    for t in sorted(glob.glob(S + "s5p/prod/tables/*.tsv")):
        for ln in open(t):
            if ln.startswith("#") or not ln.strip():
                continue
            c = ln.rstrip("\n").split("\t")
            need(c[1] == "s5p_nullexp.py", f"{t}: writer {c[1]}")
            o = options(c[2:])
            a, b = (int(x) for x in (o["--pseudo-seeds"].split(":") * 2)[:2])
            lines, nseeds[b - a + 1] = lines + 1, nseeds[b - a + 1] + 1
            for k, v in o.items():
                values[k][v] += 1
            for s in range(a, b + 1):
                p = f"{o['--out']}/{o['--tag']}_s{s}.npz"
                need(p not in made, f"two task lines make {p}")
                made[p] = os.path.basename(t)
    print(f"task lines {lines}; seeds a line {dict(sorted(nseeds.items()))}; products the lines make {len(made)}")
    for row, r in refs.items():
        need(all(p in made for _, p in r), f"row {row}: a reference no task line makes")
        d = collections.Counter(os.path.basename(os.path.dirname(p)) for _, p in r)
        print(f"row {row}: {len(r)} references, each made by exactly one line")
        for k, n in sorted(d.items()):
            print(f"  {k} {n}")
    both = [p for r in refs.values() for _, p in r]
    need(len(set(both)) == len(both) == 8323, "the references are not 8,323 distinct paths")
    need(len({h for r in refs.values() for h, _ in r}) == 8323, "two references share a sha256")
    same = {k: next(iter(v)) for k, v in values.items() if k not in VARY}
    need(all(len(v) == 1 and sum(v.values()) == lines for k, v in values.items() if k not in VARY),
         "an option outside VARY differs between lines")
    need("--no-nuisance" not in values and "--mc-fraction" not in values, "a line switches the nuisance draw off or cuts the MC")
    print("the same in every line: " + " ".join(sorted(same)))
    print("PASS")


if __name__ == "__main__":
    main(*sys.argv[1:])
