#!/usr/bin/env python3
"""Make all IBU units of REF-G1-139 on one node (refg1units-20261224). job.sh starts it; standard library only.

    python3 -B run_units.py <code copy> <node folder> <PW>

1. One process makes one unit of each kind, one after the other. From their times it projects the whole job. If the projection is above LIMIT_H, it stops here
   (exit 7): that goes to the director, and nothing is made smaller to fit.
2. LANES processes share the other units, each process its own list. The program loads its inputs once per process.
3. Every unit must be there with a PASS marker that names the product's sha256, and nothing else may be there. Then all units go into ONE tar in PW.

The units and the program's copies of the inputs stay in <node folder>, which is the node's memory, so scratch gets no unit files. The logs name units, times and
G-draw's verdict, never a value of a result. Exit: 0; 3 a process failed; 5 the units are not complete; 7 the projection is too high."""
import hashlib
import json
import os
import re
import subprocess
import sys
import tarfile
import time
from collections import Counter
from pathlib import Path

LANES = 24
SLOWER = 2.0            # 24 processes share the memory's bandwidth; with 8 of them a unit took about 14 s in November
LIMIT_H = 2.2           # hours on the one node, under the job's 2:30 h and the declaration's 5 node-hours
FIRST = ("central", "universe:CV", "replica:1", "universe:GEANT_Neutron:0", "universe:Flux:0", "universe:MaCCQE:0", "vertex:genie_mec")
DETECTOR = ("GEANT_Neutron", "GEANT_Pion", "GEANT_Proton", "MinosEfficiency")


class Stop(Exception):
    def __init__(self, rc, why):
        super().__init__(why)
        self.rc = rc


def roster(cfg, listing):
    """Every unit that the limits and the read open (ref_g1_139_read.units_environment), in the program's spelling."""
    r = cfg["replicas"]
    universes = sorted(re.fullmatch(r"S1_(.+)_(\d+)\.npz", Path(f["path"]).name).group(1, 2) for f in listing["files"]["e_universes"])
    return ["central", "universe:CV", *(f"replica:{b}" for b in range(r["first"], r["last"] + 1)), *(f"universe:{b}:{i}" for b, i in universes),
            *(f"vertex:{v}" for v in cfg["vertices"]), *(f"closure:{c}" for c in cfg["closures"])]


def file_name(unit):
    kind, _, rest = unit.partition(":")
    return f"replica_b{rest}" if kind == "replica" else unit.replace(":", "_")


def kind(unit):
    """Units of one kind read the same sort of files and take about the same time."""
    k = unit.split(":")
    if k[0] != "universe":
        return k[0]
    return "detector" if k[1] in DETECTOR else "Flux" if k[1] == "Flux" else "CV" if k[1] == "CV" else "bank"


def command(code, node, units):
    return [sys.executable, "-B", str(code / "nd-unfolding/ref_g1_139/ref_g1_139.py"), "--config", "v2", *(x for u in units for x in ("--unit", u)), "--out", str(node / "units"), "--threads", "4"]


def seconds(log):
    """The program's own line per unit: {"unit": ..., "seconds": ...}."""
    return {r["unit"]: r["seconds"] for r in (json.loads(ln) for ln in log.read_text().splitlines() if ln.startswith('{"unit"'))}


def project(units, took, wall):
    """Hours on the node from here to the end: each process loads once, then makes its share; one unit more, because the shares aren't equal."""
    per = {kind(u): took[file_name(u)] for u in FIRST}
    left = Counter(kind(u) for u in units if u not in FIRST)
    if set(left) - set(per):
        raise Stop(5, f"no timed unit for {sorted(set(left) - set(per))}")
    load = max(0.0, wall - sum(took.values()))
    return SLOWER * (load + sum(n * per[k] for k, n in left.items()) / LANES + max(per.values())) / 3600, per, load


def lanes(units):
    """The units dealt out one by one, kind after kind, so that each process gets the same mix."""
    rest = sorted((u for u in units if u not in FIRST), key=lambda u: (kind(u), u))
    return [rest[i::LANES] for i in range(LANES)]


def check(units, folder):
    want = {f"{file_name(u)}.{x}" for u in units for x in ("npz", "done")}
    have = set(os.listdir(folder))
    if have != want:
        raise Stop(5, f"{len(want - have)} files are missing and {len(have - want)} are too many, for example {sorted(have ^ want)[:3]}")
    for u in units:
        n = file_name(u)
        done = json.loads((folder / f"{n}.done").read_text())
        if (done.get("unit"), done.get("verdict"), done.get("sha256")) != (n, "PASS", hashlib.sha256((folder / f"{n}.npz").read_bytes()).hexdigest()):
            raise Stop(5, f"{n}: the marker isn't a PASS for this product")


def pack(units, folder, target):
    """One tar and its sha256, first under another name, so that a file with the right name is always whole."""
    part = target.with_name(target.name + ".part")
    with tarfile.open(part, "x:") as t:
        for n in sorted(f"{file_name(u)}.{x}" for u in units for x in ("npz", "done")):
            t.add(folder / n, arcname=f"units/{n}")
    if target.exists():
        raise Stop(5, f"{target} exists")
    os.rename(part, target)
    return hashlib.sha256(target.read_bytes()).hexdigest()


def run(code, node, pw):
    cfg = json.loads((code / "nd-unfolding/ref_g1_139/config.json").read_text())
    units = roster(cfg, json.loads((code / cfg["listing"]["path"]).read_text()))
    if len(set(units)) != len(units) or not set(FIRST) <= set(units):
        raise Stop(5, "the list of units has one twice, or lacks one of the first")
    logs = pw / "lanes"
    logs.mkdir()
    print(f"{len(units)} units: {dict(Counter(map(kind, units)))}", flush=True)
    t0 = time.time()
    with open(logs / "first.log", "x") as f:
        rc = subprocess.run(command(code, node, FIRST), stdout=f, stderr=subprocess.STDOUT).returncode
    wall = time.time() - t0
    if rc:
        raise Stop(3, f"the first process ended with {rc}")
    took = seconds(logs / "first.log")
    if set(took) != {file_name(u) for u in FIRST}:
        raise Stop(5, "the first process didn't time every unit")
    hours, per, load = project(units, took, wall)
    print(f"first units: {per} s each, {load:.0f} s to load; projection for the rest: {hours:.2f} h, with what is done {hours + wall / 3600:.2f} h (limit {LIMIT_H})", flush=True)
    if hours + wall / 3600 > LIMIT_H:
        raise Stop(7, "the projection is above the limit: to the director")
    share = [x for x in lanes(units) if x]
    jobs = []
    for i, x in enumerate(share):
        with open(logs / f"lane{i:02d}.log", "x") as f:
            jobs.append(subprocess.Popen(command(code, node, x), stdout=f, stderr=subprocess.STDOUT))
    bad = {i: rc for i, rc in enumerate(j.wait() for j in jobs) if rc}
    print(f"{len(jobs)} processes ended after {(time.time() - t0) / 60:.1f} min; with an error: {bad}", flush=True)
    if bad:
        raise Stop(3, f"{len(bad)} processes failed")
    check(units, node / "units")
    print(f"UNITS {len(units)} all PASS; units.tar sha256={pack(units, node / 'units', pw / 'units.tar')}", flush=True)


def main(argv):
    try:
        run(*map(Path, argv))
    except Stop as e:
        print(f"STOP {e}", flush=True)
        return e.rc
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
