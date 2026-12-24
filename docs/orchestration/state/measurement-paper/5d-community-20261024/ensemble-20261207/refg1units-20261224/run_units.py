#!/usr/bin/env python3
"""Make the IBU units of REF-G1-139 on one node (refg1units-20261224). job.sh starts it; standard library only.

    python3 -B run_units.py <code copy> <node folder> <PW>

The units are all that the reader needs, less those named in <PW>/made.txt (empty for the first job; a second job makes only what is missing).

1. One process makes the first unit of each kind, one after the other. Measured: each unit's time, the process's peak memory, and the most that its copies of the
   inputs took in the node's memory. If the projected time of the rest is above CAP_H, the job stops here (exit 7): the declaration sends that to the director.
2. As many processes as fit, at most LANES, share the other units: that number times the measured memory, plus 20 %, must fit into what the node has free. The
   number is printed. The program loads its inputs once per process.
3. STOP_H after its start the job ends the processes that still run, and after GRACE_S more it ends them hard. That is a planned end (exit 0): finished units stay good, and the log says PART and names the rest.
4. The finished units go into ONE tar in PW: each has a PASS marker that names the product's sha256.

The units and the copies of the inputs stay in <node folder>, which is the node's memory, so scratch gets no unit files. The logs name units, times and G-draw's
verdict, never a value of a result.
Exit: 0 all units made, or stopped at STOP_H; 3 a process failed; 5 the units aren't what they should be; 7 the projection, or no process fits. After 3 and 5 the finished
units are in the tar as well, but fetch_remote.sh brings it after 0 only."""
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
MARGIN = 1.2            # the director, 2026-12-24: the measured memory plus 20 %
SLOWER = 2.0            # 24 processes share the memory's bandwidth; with 8 of them a unit took about 14 s in November
CAP_H = 5.0             # node-hours on this one node: the declaration's cap
STOP_H = 2.2            # hours after the start; the job's own limit is 2:30 h
GRACE_S = 180           # after that, all processes together have this long to end; then they are ended hard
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
    """Units of one kind read the same sort of files and take about the same time and memory."""
    k = unit.split(":")
    if k[0] != "universe":
        return k[0]
    return "detector" if k[1] in DETECTOR else "Flux" if k[1] == "Flux" else "CV" if k[1] == "CV" else "bank"


def first_of_each(units):
    first = {}
    for u in units:
        first.setdefault(kind(u), u)
    return list(first.values())


def command(code, node, units):
    return [sys.executable, "-B", str(code / "nd-unfolding/ref_g1_139/ref_g1_139.py"), "--config", "v2", *(x for u in units for x in ("--unit", u)), "--out", str(node / "units"), "--threads", "4"]


def start(code, node, units, log):
    with open(log, "x") as f:
        return subprocess.Popen(command(code, node, units), stdout=f, stderr=subprocess.STDOUT)


def size(folder):
    """Bytes in a folder that a running process fills and empties."""
    total = 0
    for at, _, names in os.walk(folder):
        for n in names:
            try:
                total += os.lstat(os.path.join(at, n)).st_size
            except FileNotFoundError:
                pass
    return total


def watch(p, copies):
    """Wait for one process: its exit code, its peak memory and the most that its copies took, both in bytes."""
    most = 0
    while True:
        most = max(most, size(copies))
        pid, status, used = os.wait4(p.pid, os.WNOHANG)
        if pid:
            p.returncode = os.waitstatus_to_exitcode(status)
            return p.returncode, used.ru_maxrss * 1024, most
        time.sleep(0.2)


def free_memory():
    """What the node can still give, in bytes; not more than Slurm gave the job, if it names a limit."""
    kib = int(re.search(r"(?m)^MemAvailable:\s+(\d+) kB$", Path("/proc/meminfo").read_text()).group(1))
    limit = int(os.environ.get("SLURM_MEM_PER_NODE") or 0)                       # MiB; 0 is the whole node
    return min(kib * 1024, limit * 2 ** 20) if limit else kib * 1024


def seconds(log):
    """The program's own line per unit: {"unit": ..., "seconds": ...}."""
    return {r["unit"]: r["seconds"] for r in (json.loads(ln) for ln in log.read_text().splitlines() if ln.startswith('{"unit"'))}


def project(left, per, load, n):
    """Hours from here to the end with n processes: each loads once, then makes its share; one unit more, because the shares aren't equal."""
    return SLOWER * (load + sum(k * per[x] for x, k in Counter(map(kind, left)).items()) / n + max(per.values())) / 3600


def lanes(left, n):
    """The units dealt out one by one, kind after kind, so that each process gets the same mix."""
    rest = sorted(left, key=lambda u: (kind(u), u))
    return [x for x in (rest[i::n] for i in range(n)) if x]


def finished(units, folder):
    """The units with a PASS marker for their own product, those without a marker, and every file that shouldn't be there."""
    names, good, wrong = {file_name(u): u for u in units}, [], []
    for f in sorted(os.listdir(folder)):
        n = f.split(".", 1)[0]
        if n not in names or not re.fullmatch(r"(npz|done|npz\.partial-\d+\.tmp)", f.partition(".")[2]):
            wrong.append(f)
        elif f.endswith(".done"):
            try:
                done = json.loads((folder / f).read_text())
            except ValueError:
                continue                                                         # its process was ended while it wrote the marker
            p = folder / f"{n}.npz"
            ok = p.is_file() and (done.get("unit"), done.get("verdict"), done.get("sha256")) == (n, "PASS", hashlib.sha256(p.read_bytes()).hexdigest())
            (good if ok else wrong).append(names[n] if ok else f)
    return good, [u for u in units if u not in set(good) and f"{file_name(u)}.done" not in wrong], wrong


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
    t0 = time.time()
    cfg = json.loads((code / "nd-unfolding/ref_g1_139/config.json").read_text())
    every, made = roster(cfg, json.loads((code / cfg["listing"]["path"]).read_text())), (pw / "made.txt").read_text().split()
    if len(set(every)) != len(every) or len(set(made)) != len(made) or not set(made) < set(every):
        raise Stop(5, "the list of units has one twice, or made.txt names one that isn't in it, or all of them")
    units = [u for u in every if u not in set(made)]
    logs = pw / "lanes"
    logs.mkdir()
    print(f"{len(units)} units: {dict(Counter(map(kind, units)))}; made before: {len(made)}", flush=True)

    first = first_of_each(units)
    rc, memory, copies = watch(start(code, node, first, logs / "first.log"), node / "tmp")
    wall = time.time() - t0
    if rc:
        raise Stop(3, f"the first process ended with {rc}")
    took = seconds(logs / "first.log")
    if set(took) != {file_name(u) for u in first}:
        raise Stop(5, "the first process didn't time every unit")
    left, per, load = [u for u in units if u not in first], {kind(u): took[file_name(u)] for u in first}, max(0.0, wall - sum(took.values()))
    free, need = free_memory(), MARGIN * (memory + copies)
    n = min(LANES, int(free / need))
    print(f"first units: {per} s each, {load:.0f} s to load; one process: {memory / 1e9:.2f} GB of memory and {copies / 1e9:.2f} GB of copies; free on the node: {free / 1e9:.1f} GB", flush=True)
    print(f"PROCESSES {n} of {LANES}: each needs {need / 1e9:.2f} GB with the margin of {MARGIN}", flush=True)
    if n < 1:
        raise Stop(7, "not even one process fits")
    hours = project(left, per, load, n)
    print(f"projection for the rest: {hours:.2f} h, with what is done {hours + wall / 3600:.2f} h (cap {CAP_H}; the job stops itself after {STOP_H} h)", flush=True)
    if hours + wall / 3600 > CAP_H:
        raise Stop(7, "the projection is above the declaration's cap: to the director")

    shares = lanes(left, n)
    jobs, late = [start(code, node, x, logs / f"lane{i:02d}.log") for i, x in enumerate(shares)], []
    for i, j in enumerate(jobs):
        try:
            j.wait(timeout=max(0.0, t0 + STOP_H * 3600 - time.time()))
        except subprocess.TimeoutExpired:
            j.terminate()
            late.append(i)
    end, hard = time.time() + GRACE_S, []
    for i in late:                                                               # one that doesn't end must not cost the finished units
        try:
            jobs[i].wait(timeout=max(0.0, end - time.time()))
        except subprocess.TimeoutExpired:
            jobs[i].kill()
            hard.append(i)
    for i in hard:
        try:
            jobs[i].wait(timeout=30)
        except subprocess.TimeoutExpired:
            pass                                                                 # it hangs in the system; Slurm ends it with the job
    if hard:
        print(f"{len(hard)} processes didn't end by themselves within {GRACE_S} s and were ended hard: {hard}", flush=True)
    bad = {i: rc for i, rc in enumerate(j.poll() for j in jobs) if rc and not (i in late and rc == -15 or i in hard and rc == -9)}
    print(f"{len(jobs)} processes ended after {(time.time() - t0) / 60:.1f} min; ended by the job at {STOP_H} h: {len(late)}; with an error: {bad}", flush=True)

    good, missing, wrong = finished(units, node / "units")
    print(f"UNITS {len(good)} of {len(units)} PASS; units.tar sha256={pack(good, node / 'units', pw / 'units.tar')}", flush=True)
    if missing:
        print(f"MISSING {' '.join(missing)}", flush=True)
    lost = sorted(set(missing) - {u for i in (*late, *bad) for u in shares[i]})      # its process neither failed nor was ended by the job
    if wrong or lost:
        raise Stop(5, f"{len(lost)} units are missing without a reason {lost[:3]}, and {len(wrong)} files are wrong: {wrong[:3]}")
    if bad:
        raise Stop(3, f"{len(bad)} processes failed")
    if missing:
        print(f"PART: the job stopped itself after {STOP_H} h, and {len(missing)} units are still to make", flush=True)


def main(argv):
    try:
        run(*map(Path, argv))
    except Stop as e:
        print(f"STOP {e}", flush=True)
        return e.rc
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
