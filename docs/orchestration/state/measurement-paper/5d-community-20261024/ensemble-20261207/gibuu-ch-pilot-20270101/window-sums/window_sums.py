"""For one finished run of the small test: each GiBUU log searched whole, and the muon weights in windows of energy.

Runs on the login node from stdin, with the run's folder as working folder. It opens only products.sha256, pilot.json and
the log and event file of the four runs, and writes only to stdout. Exit 0 if everything is there and agrees with
products.sha256 and pilot.json, else 3; what could be read is printed either way.
"""
import hashlib
import io
import json
import math
import os
import re
import sys

TASKS = (3001, 3101, 3002, 3102)
WINDOWS = ((10, 15), (15, 20), (20, 30), (30, 50))          # GeV; the lower edge belongs to the window
LEPTONS = (901, 902, 903)
# hc_combine.py's own two patterns; a test compares them
FATAL = re.compile(r"ERROR opening|STOP:|Fortran runtime error|forrtl: severe")
NOTICE = re.compile(r"ERROR\s+opening|STOP\s*:|bounds?\s+(?:check|error)|"
                    r"(?:above|below|greater than|less than|exceeds).*?bound|"
                    r"out of (?:array )?bounds|Fortran runtime error", re.I)


def read(path):
    """All bytes of a plain file; a link is refused."""
    with open(os.open(path, os.O_RDONLY | os.O_NOFOLLOW), "rb") as f:
        return f.read()


def search(raw):
    """Each pattern over every line: null, or the number of lines, the texts found and the first line."""
    found = dict(FATAL=None, NOTICE=None)
    lines = 0
    for line in io.TextIOWrapper(io.BytesIO(raw), encoding="utf-8", errors="replace"):
        lines += 1
        for name, pattern in (("FATAL", FATAL), ("NOTICE", NOTICE)):
            match = pattern.search(line)
            if match:
                if found[name] is None:
                    found[name] = dict(lines=0, texts={}, first=dict(line_number=lines, line=line.rstrip("\n")[:300]))
                found[name]["lines"] += 1
                text = match.group()[:80]
                found[name]["texts"][text] = found[name]["texts"].get(text, 0) + 1
    return dict(found, all_lines=lines)


def sums(raw):
    """One muon per event, or an error, as in hc_combine.py."""
    muons, keys = {}, set()
    for i, line in enumerate(io.TextIOWrapper(io.BytesIO(raw), encoding="utf-8", errors="replace"), 1):
        fields = line.partition("#")[0].split()
        if not fields:
            continue
        r = [float(x) for x in fields]
        if len(r) != 15 or not all(map(math.isfinite, r)):
            raise ValueError("bad row %d" % i)
        key = (r[0], r[1])
        keys.add(key)
        if r[2] in LEPTONS:
            if key in muons or r[4] <= 0:
                raise ValueError("second or invalid muon in row %d" % i)
            muons[key] = (r[14], r[4])
    if not keys or len(muons) != len(keys):
        raise ValueError("%d events, %d muons" % (len(keys), len(muons)))

    def add(rows):
        return dict(muons=len(rows), sum_w=math.fsum(rows), sum_w2=math.fsum(w*w for w in rows))
    out = dict(all=add([w for e, w in muons.values()]))
    for lo, hi in WINDOWS:
        out["%d-%d" % (lo, hi)] = add([w for e, w in muons.values() if lo <= e < hi])
    return out


def main():
    faults, pins, pilot, runs = [], {}, {}, {}
    try:
        for row in read("products.sha256").decode().splitlines():
            digest, name = row.split("  ", 1)
            pins[name] = digest
        raw = read("pilot.json")
        if pins.get("pilot.json") != hashlib.sha256(raw).hexdigest():
            faults.append("pilot.json differs from products.sha256")
        for grid in json.loads(raw.decode())["grids"].values():
            for target in ("C", "H"):
                pilot[grid[target]["task"]] = grid[target]
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        faults.append("products.sha256 or pilot.json: %s" % exc)
    for n in TASKS:
        run = runs[str(n)] = dict(log=None, events=None)
        for name, key, work in (("gibuu.log", "log", search), ("FinalEvents.dat", "events", sums)):
            path = "gen/%d/%s" % (n, name)
            try:
                raw = read(path)
                digest = hashlib.sha256(raw).hexdigest()
                if pins.get(path) != digest:
                    faults.append("%s differs from products.sha256" % path)
                run[key] = dict(work(raw), sha256=digest)
            except (OSError, ValueError) as exc:
                faults.append("%s: %s" % (path, exc))
        if run["events"]:
            # the job's own sum and count over the same file
            t4, t5 = (pilot.get(n, {}).get(k) or {} for k in ("T4", "T5"))
            total = run["events"]["all"]
            if total["muons"] != t4.get("muons") or not math.isclose(total["sum_w"], t5.get("sigma", math.nan), rel_tol=1e-12):
                faults.append("run %d: pilot.json has another number or sum of muons" % n)
    print("BEGIN WINDOW-SUMS")
    print(json.dumps(dict(runs=runs, faults=faults), indent=1, sort_keys=True))
    print("END WINDOW-SUMS")
    return 3 if faults else 0


if __name__ == "__main__":
    sys.exit(main())
