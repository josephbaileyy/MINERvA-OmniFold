#!/usr/bin/env python3
"""The reading test's own sums (no ROOT): which columns, are two outputs the same, and which way step B takes.

  reading.py columns LOOK_MC LOOK_DATA OCTOBER_MC OCTOBER_DATA EXTRA.txt OUT.json LOG [LOG ...]
  reading.py same A.root B.root            two outputs of the event program: every tree, column and value; prints the numbers of trees and columns, never of rows
  reading.py verdict COLUMNS.json TIMES.json OUT.json
October's lists are those of our old files of 1B (data-survey-20261022). THE RULE (PLAN.md, section 2, before any new file was opened):
REMOTE if the remote slim copies worked, gave the same output, and all periods would take under 48 h at the measured speed; otherwise MEMORY if copying whole
files would take at most 72 h; otherwise STOP. The speed is measured with five files at once and three; the limit for step B is eight."""
import fnmatch
import json
import re
import sys
from pathlib import Path

TOTAL = {"mc": 10698265309826, "data": 993727282495}        # bytes of all 2,307 new files, from cov2d's list of 1 January 2027
REMOTE_H, MEMORY_H = 48, 72
PLACE = {"truth": ("mc", "Truth"), "mc": ("mc", "MasterAnaDev"), "data": ("data", "MasterAnaDev")}      # the program's three chains: file and tree


def need(ok, why):
    if not ok:
        print(f"STOP {why}", flush=True)
        raise SystemExit(2)


def used(log):
    """{"truth"|"mc"|"data": names} from the three lists at a log's end"""
    out = {}
    for which, n, body in re.findall(r"^COLUMNS (\w+)\nNumber of branches: (\d+)\nPrint list of branch names\n(.*?)^end of list$", log, re.M | re.S):
        names = [ln.split()[1] for ln in body.splitlines()]
        need(len(names) == int(n) and which not in out, f"the list of {which} is not whole")
        out[which] = set(names)
    need(set(out) == {"truth", "mc", "data"} and all(out.values()), f"a log has the lists {sorted(out)}")
    return out


def columns(look_mc, look_data, oct_mc, oct_data, extra, to, *logs):
    look = {k: json.loads(Path(p).read_text()) for k, p in (("mc", look_mc), ("data", look_data))}
    old = {k: {n: {b[0]: b[1] for b in t["branches"]} for n, t in json.loads(Path(p).read_text())["trees"].items()} for k, p in (("mc", oct_mc), ("data", oct_data))}
    for k in look:
        need(set(old[k]) <= set(look[k]["trees"]), f"{k}: the new file has the trees {sorted(look[k]['trees'])}, ours {sorted(old[k])}")
        print(f"{k}: trees that ours don't have, left out: {sorted(set(look[k]['trees']) - set(old[k]))}")
        for n in sorted(old[k]):
            t = look[k]["trees"][n]
            new = {c: v[0] for c, v in t["columns"].items()}
            gone, more, other = sorted(set(old[k][n]) - set(new)), sorted(set(new) - set(old[k][n])), sorted(c for c in set(new) & set(old[k][n]) if new[c] != old[k][n][c])
            print(f"{k} {n}: {len(new)} columns, ours {len(old[k][n])}; gone {len(gone)} {gone[:40]}; new {len(more)} {more[:40]}; another type {len(other)} {other[:40]}")
    want = {"truth": set(), "mc": set(), "data": set()}
    for p in logs:
        for k, v in used(Path(p).read_text(errors="replace")).items():
            want[k] |= v
    counts = {k: len(v) for k, v in want.items()}
    pats = [ln.strip() for ln in Path(extra).read_text().splitlines() if ln.strip() and not ln.startswith("#")]
    hit = set()
    for w, (k, n) in PLACE.items():
        have = look[k]["trees"][n]["columns"]
        need(want[w] <= set(have), f"{n} ({k}) has no {sorted(want[w] - set(have))}, which the event program used")
        for p in pats:
            m = set(fnmatch.filter(have, p))
            want[w] |= m
            hit |= {p} if m else set()
    print("patterns that match nothing:", [p for p in pats if p not in hit])
    doc = {"mc": {"MasterAnaDev": sorted(want["mc"]), "Truth": sorted(want["truth"]), "Meta": "all"}, "data": {"MasterAnaDev": sorted(want["data"]), "Meta": "all"}}
    share = {}
    for k in look:
        size = sum(v[1] for n in doc[k] for c, v in look[k]["trees"][n]["columns"].items() if doc[k][n] == "all" or c in doc[k][n])
        share[k] = size / look[k]["size"]
    for w, (k, n) in PLACE.items():
        print(f"{w}: {counts[w]} columns used by the event program, {len(want[w])} with the extra ones")
    print("share of a file's bytes in these columns:", json.dumps({k: round(v, 5) for k, v in share.items()}))
    doc["share"] = share
    with open(to, "x") as fh:
        json.dump(doc, fh, indent=0)
    return 0


def equal(p, q):
    """The same values, bit for bit.  Columns that uproot can't interpret are compared as stored bytes."""
    import numpy as np
    try:
        import awkward as ak
        u, v = (ak.to_buffers(ak.to_packed(x.array(library="ak"))) for x in (p, q))
    except Exception:                                             # no reading for this type of column
        if p.num_baskets != q.num_baskets or p.num_baskets == 0:
            return p.num_baskets == q.num_baskets == 0
        raw = lambda b: [None if x is None else (x.dtype.str, x.tobytes()) for x in (np.asarray(b.data), b.byte_offsets)]      # the offsets hold the lengths of arrays
        return all(raw(p.basket(i)) == raw(q.basket(i)) for i in range(p.num_baskets))
    return u[0] == v[0] and u[1] == v[1] and set(u[2]) == set(v[2]) and all(np.asarray(u[2][k]).tobytes() == np.asarray(v[2][k]).tobytes() for k in u[2])


def same(a, b):
    import uproot
    x, y = uproot.open(a), uproot.open(b)
    kinds = [dict(f.classnames(cycle=False)) for f in (x, y)]
    need(kinds[0] == kinds[1], f"other objects: {sorted(set(kinds[0].items()) ^ set(kinds[1].items()))}")
    names = sorted(k for k, c in kinds[0].items() if c == "TTree")
    need(names, "no tree")
    bad = cols = rows = 0
    for k, c in kinds[0].items():
        if c.startswith("TParameter") and x[k].member("fVal") != y[k].member("fVal"):
            bad += 1
            print(f"DIFFERS {k}")
    for n in names:
        need(x[n].num_entries == y[n].num_entries and x[n].keys() == y[n].keys(), f"{n}: other rows or columns")
        rows += x[n].num_entries
        for c in x[n].keys():
            cols += 1
            if not equal(x[n][c], y[n][c]):
                bad += 1
                print(f"DIFFERS {n}.{c}")
    need(rows > 0, "no row")
    print(f"{'DIFFERENT' if bad else 'SAME'}: {len(names)} trees, {cols} columns, {bad} differ")          # no number of rows: in an output that is a number of selected events
    return 1 if bad else 0


def verdict(cols, times, to):
    share, t = json.loads(Path(cols).read_text())["share"], json.loads(Path(times).read_text())
    total = sum(TOTAL.values())
    out = {"slim_GB_all": {k: round(share[k] * TOTAL[k] / 1e9, 1) for k in TOTAL}, "same": t["same"]}
    need(t["same"] in ("yes", "no"), "no word on the two outputs")
    hours = lambda d: total / (d["full_bytes"] / d["seconds"]) / 3600
    out["remote_hours"] = round(hours(t["remote"]), 1) if t.get("remote") else None
    out["memory_hours"] = round(hours(t["memory"]), 1) if t.get("memory") else None
    if t["same"] == "no":
        out["way"] = "STOP"
    elif out["remote_hours"] is not None and hours(t["remote"]) < REMOTE_H:
        out["way"] = "REMOTE"
    elif out["memory_hours"] is not None and hours(t["memory"]) <= MEMORY_H:
        out["way"] = "MEMORY"
    else:
        out["way"] = "STOP"
    with open(to, "x") as fh:
        json.dump(out, fh, indent=1)
    print("VERDICT " + json.dumps(out))
    return 0


def main(argv):
    if len(argv) >= 8 and argv[0] == "columns":
        return columns(*argv[1:])
    if len(argv) == 3 and argv[0] == "same":
        return same(*argv[1:])
    if len(argv) == 4 and argv[0] == "verdict":
        return verdict(*argv[1:])
    need(False, "usage: columns ... | same A B | verdict COLUMNS TIMES OUT")


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
