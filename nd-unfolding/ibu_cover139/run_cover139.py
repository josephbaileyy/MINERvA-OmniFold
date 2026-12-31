#!/usr/bin/env python3
"""One node's share of binned IBU's coverage test at 139.57 MeV (S296): which unfoldings it makes, how many side by side, and one archive of them. sbatch_cover139.sh starts it.

    run_cover139.py trial|main --part K --node FOLDER --out FOLDER

trial   the first two pseudo-experiments of each tune. It measures time, memory and size and predicts the node-hours of all 1,431 unfoldings; above CAP it stops (exit 7).
main    part K of two, on two nodes at once: the other 1,427. A repeat is never made on the node of its first run: the trial's four aren't on the trial's node, the eight of the
        covariance go to the other part. One run of each kind goes first and is measured; then as many processes as the memory allows, at most LANES.

A process (ibu_cover139.py) loads the events once and makes up to CHUNK members of one tune and role. If one fails, nothing new starts. The files are made in the node's memory (--node) and go
into <out>/part-K.tar in the folders that ibu_cover139_read.py expects, with part-K.tsv (name, sha256, bytes) and node-K.txt. The log names runs, times and sizes, never a value of a result.
Exit: 0 all made; 3 a process failed; 4 no time left for the rest; 5 a file is missing or extra; 7 the prediction is above the limit, or no process fits."""
from __future__ import annotations

import argparse
import functools
import hashlib
import json
import math
import os
import re
import socket
import subprocess
import sys
import tarfile
import time
from collections import Counter
from pathlib import Path
from typing import NamedTuple

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import ibu_cover139 as C  # noqa: E402
import ibu_cover139_read as RD  # noqa: E402
import table139  # noqa: E402

PROGRAM, REPO, B139 = HERE / "ibu_cover139.py", C.REPO, C.bind139
OWN = "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/ll5d139-own-20261227/own139.json"
OWN_SHA = "fd22be9b6c3e3c8997bb7f8fc6865fc7fa54d9c5f48fc4208a419b33efd315b8"
PARTS, LANES, THREADS, CHUNK = 2, 24, 4, 8
MARGIN = 1.2            # the measured memory plus 20 %
SLOWER = 2.0            # many processes share the memory's bandwidth: with 22 of them REF-G1-139's units took 1.5 times as long as the first ones
CAP = 10.0              # node-hours for everything, the trial included: the declaration's section 9, step 4
LAST_START = {"trial": 1200.0, "main": 7200.0}      # seconds; no process starts later


class Stop(Exception):
    def __init__(self, rc: int, why: str):
        super().__init__(why)
        self.rc = rc


class Run(NamedTuple):
    folder: str
    truth: str
    role: str
    item: str

    @property
    def name(self) -> str:
        return f"{self.folder}/{RD.file_name(*self)}"

    @property
    def own(self) -> bool:
        return self.folder in ("own", "again-own") or (self.folder == "control" and self.item in ("MaRES_0", "Flux_0"))

    @property
    def kind(self) -> str:
        """Runs of one kind read the same sort of files and take about the same time and memory."""
        detector = self.role == "block" and self.item.rpartition("_")[0] in B139.modules()["sa"].DETECTOR_BANDS
        return "own weights" if self.own else "detector" if detector else self.role


@functools.cache
def roster() -> tuple[Run, ...]:
    """All 1,431, with the seeds of 139.57 MeV: outside ``bound`` LL5D's own list is the one of 135 MeV."""
    with B139.bound("walls"):
        return tuple(Run(folder, *who) for folder, members in RD.members().items() for who in members)


def trial_runs() -> list[Run]:
    return [Run("main", *r[1:]) for r in roster() if r.folder == "again" and r.role == "toy"]


def part_of() -> dict[Run, int]:
    """The main job's runs, each with its part: kind after kind, dealt out in turn; a repeat of the covariance goes where its first run isn't."""
    left, out = [r for r in roster() if r not in set(trial_runs())], {}
    firsts = [r for r in left if not r.folder.startswith("again") or r.role == "toy"]
    for i, r in enumerate(sorted(firsts, key=lambda r: r.kind)):               # sorted keeps the roster's order within a kind
        out[r] = i % PARTS
    for r in left:
        if r not in out:
            out[r] = 1 - out[Run({"again": "main", "again-own": "own"}[r.folder], *r[1:])]
    return out


def world() -> dict:
    return {**table139.load_world(table139.WORLD, B139.read_pins(), clip_prep=True), "threads": THREADS}


def command(runs: list[Run], w: dict, node: Path) -> list[str]:
    """One process: members of one folder, tune and role."""
    a, out = runs[0], node / runs[0].folder
    C.need(all(r[:3] == a[:3] and r.own == a.own for r in runs), "a process makes members of one kind only")
    head = [sys.executable, "-I", "-B", str(PROGRAM)]
    if a.folder == "shifted":
        C.need(len(runs) == 1, "a process takes one shifted-muon file")
        row = dict(x.split("\t", 1) for x in (HERE / "shifted-muons.tsv").read_text().splitlines())[a.item].split("\t")
        return [*head, "shifted", "--npz", ":".join(row[:2]), "--bkg", ":".join(row[2:4]), "--name", a.item, "--out", str(out)]
    own = []
    if a.own:
        listed = C.own139.read_list(C.own139.bytes_of(REPO / OWN), OWN_SHA)
        own = ["--own", OWN, "--expect-own-sha256", OWN_SHA, "--map", listed["map"]["path"]]
    pins = B139.read_pins()
    member = {"truth": a.truth, "role": a.role, "item": ",".join(r.item for r in runs)}
    return [*head, "unfold", "--pins", str(B139.PINS), "--expect-pins-sha256", pins["sha256"], *own, "--", *table139.writer_argv(w, member, out)]


def chunks(runs: list[Run]) -> list[list[Run]]:
    """Processes' shares, the slow kinds first."""
    groups: dict = {}
    for r in runs:
        groups.setdefault((r.folder, r.truth, r.role, r.own), []).append(r)
    order = ("toy", "shifted", "stat", "central", "clipmean", "control", "block")
    out = []
    for key in sorted(groups, key=lambda k: (order.index(k[2]), k)):
        n = 1 if key[0] == "shifted" else CHUNK
        out += [groups[key][i:i + n] for i in range(0, len(groups[key]), n)]
    return out


# ------------------------------------------------------------------------------------------------- the processes

def free_memory() -> int:
    """What the node can still give, in bytes; not more than Slurm gave the job, if it names a limit."""
    kib = int(re.search(r"(?m)^MemAvailable:\s+(\d+) kB$", Path("/proc/meminfo").read_text()).group(1))
    limit = int(os.environ.get("SLURM_MEM_PER_NODE") or 0)                      # MiB; 0 is the whole node
    return min(kib * 1024, limit * 2 ** 20) if limit else kib * 1024


def fitting(peak: float, free: float) -> int:
    n = min(LANES, int(free / (MARGIN * peak)))
    if n < 1:
        raise Stop(7, f"not even one process fits: {peak / 1e9:.1f} GB with the margin of {MARGIN}, {free / 1e9:.1f} GB free")
    return n


class Pool:
    """Starts processes, at most ``n`` at once, and measures each."""

    def __init__(self, w: dict, node: Path, logs: Path, t0: float, last: float, poll: float = 0.5):
        self.w, self.node, self.logs, self.t0, self.last, self.poll = w, node, logs, t0, last, poll
        self.rows, self.failed, self.late = [], [], 0

    def run(self, shares: list[list[Run]], n: int) -> None:
        waiting, active = list(shares), {}
        while waiting or active:
            if self.failed:
                waiting = []
            while waiting and len(active) < n:
                if time.time() - self.t0 > self.last:
                    self.late, waiting = len(waiting), []
                    break
                runs = waiting.pop(0)
                log = self.logs / f"{len(self.rows) + len(active):03d}-{runs[0].folder}-{runs[0].truth}-{runs[0].role}.log"
                with open(log, "x") as fh:
                    p = subprocess.Popen(command(runs, self.w, self.node), stdout=fh, stderr=subprocess.STDOUT, cwd=REPO)
                active[p.pid] = (p, runs, log, time.time())
            for pid in list(active):
                got, status, used = os.wait4(pid, os.WNOHANG)
                if got:
                    p, runs, log, start = active.pop(pid)
                    p.returncode = os.waitstatus_to_exitcode(status)
                    self.ended(runs, log, p.returncode, time.time() - start, used.ru_maxrss * 1024)
            time.sleep(self.poll)

    def ended(self, runs: list[Run], log: Path, rc: int, wall: float, peak: int) -> None:
        took = {Path(d["out"]).name: d["seconds_unfold"] for d in (json.loads(x) for x in log.read_text().splitlines() if x.startswith('{"out"'))}
        ok = rc == 0 and list(took) == [Path(r.name).name for r in runs] and all((self.node / r.name).is_file() for r in runs)
        self.rows.append({"runs": runs, "seconds": list(took.values()), "load": max(0.0, wall - sum(took.values())), "peak": peak})
        print(f"{'PASS' if ok else 'FAIL'} {log.name} rc={rc} runs={len(runs)} wall={wall:.0f}s peak={peak / 1e9:.2f}GB", flush=True)
        if not ok:
            self.failed.append(log.name)

    def check(self) -> None:
        if self.failed:
            raise Stop(3, f"{len(self.failed)} processes failed: {self.failed}")
        if self.late:
            raise Stop(4, f"{self.late} processes were not started: no time left")

    @property
    def peak(self) -> int:
        return max(r["peak"] for r in self.rows)


def hours(rows: list[dict], counts: Counter, loads: int, n: int) -> float:
    """Hours of one node with ``n`` processes, SLOWER included. A kind that wasn't measured counts like the slowest one."""
    per: dict = {}
    for r in rows:
        per.setdefault(r["runs"][0].kind, []).extend(r["seconds"])
    slowest = max(max(v) for v in per.values())
    total = sum(k * (max(per[x]) if x in per else slowest) for x, k in counts.items()) + loads * max(r["load"] for r in rows)
    return SLOWER * (total / n + slowest * CHUNK) / 3600


# ------------------------------------------------------------------------------------------------- one part

def pack(runs: list[Run], node: Path, out: Path, part: int) -> list[str]:
    """The archive of the finished files; it is there under its name only when it is whole. Returns the names that are missing or extra."""
    here = {str(p.relative_to(node)) for p in node.rglob("*") if p.is_file() and p.suffix != ".json"}          # the writer's own record of access times stays behind
    want = {r.name for r in runs}
    lines = [f"{n}\t{C.file_sha(node / n)}\t{(node / n).stat().st_size}\n" for n in sorted(here & want)]
    (out / f"part-{part}.tsv").write_text("".join(lines))
    (out / f"node-{part}.txt").write_text(socket.gethostname() + "\n")
    tmp = out / f"part-{part}.tar.part"
    with tarfile.open(tmp, "x:") as t:
        for f in (f"part-{part}.tsv", f"node-{part}.txt"):
            t.add(out / f, arcname=f)
        for n in sorted(here & want):
            t.add(node / n, arcname=n)
    os.rename(tmp, out / f"part-{part}.tar")
    sha = hashlib.sha256((out / f"part-{part}.tar").read_bytes()).hexdigest()
    size = sum(int(x.rsplit("\t", 1)[1]) for x in lines)
    print(f"FILES {len(lines)} of {len(want)}, {size / 1e6:.1f} MB; part-{part}.tar sha256={sha}", flush=True)
    return sorted(here ^ want)


def the_rest(pool: Pool, runs: list[Run], t0: float, last: float) -> None:
    """The main job's part: one run of each kind, measured; then the others."""
    first = list({r.kind: r for r in reversed(runs)}.values())
    pool.run([[r] for r in first], len(first))
    pool.check()
    rest = chunks([r for r in runs if r not in set(first)])
    n = fitting(pool.peak, free_memory())
    more = hours(pool.rows, Counter(r.kind for x in rest for r in x), len(rest), n)
    so_far = time.time() - t0
    print(f"PROCESSES {n} of {LANES}; the rest should take {more:.2f} h at most, after {so_far / 3600:.2f} h", flush=True)
    if so_far + 3600 * more > last:
        raise Stop(7, "the rest doesn't fit into this job's time")
    pool.run(rest, n)
    pool.check()


def work(step: str, part: int, node: Path, out: Path, poll: float = 0.5) -> None:
    t0, w, logs = time.time(), world(), out / f"processes-{part}"
    logs.mkdir()
    everything = roster()
    runs = trial_runs() if step == "trial" else [r for r, k in part_of().items() if k == part]
    print(f"{step}, part {part}, {socket.gethostname()}: {len(runs)} of {len(everything)} unfoldings {dict(Counter(r.kind for r in runs))}", flush=True)
    pool, wrong = Pool(w, node, logs, t0, LAST_START[step], poll), None
    try:
        if step == "trial":
            shares = chunks(runs)
            pool.run(shares, len(shares))
            pool.check()
            n = fitting(pool.peak, free_memory())
            used = (time.time() - t0) / 3600
            all_h = used + hours(pool.rows, Counter(r.kind for r in everything), len(chunks(everything)), n)
            secs = [s for r in pool.rows for s in r["seconds"]]
            print(f"MEASURED {max(secs):.0f} s for the slowest unfolding, {max(r['load'] for r in pool.rows):.0f} s to load, {pool.peak / 1e9:.2f} GB per process; {n} of {LANES} processes fit on a node", flush=True)
            print(f"PREDICTED {all_h:.2f} node-hours for all {len(everything)} unfoldings, trial included and with the factor of {SLOWER}; the limit is {CAP}", flush=True)
            if all_h > CAP:
                raise Stop(7, "the prediction is above the declaration's limit: the run stops and the director is asked")
        else:
            the_rest(pool, runs, t0, LAST_START[step])
    finally:
        wrong = pack(runs, node, out, part)                                      # what is finished is kept, whatever stopped the rest
        if wrong:
            print(f"NOT AS LISTED {len(wrong)}: {wrong[:3]}", flush=True)
    if wrong:
        raise Stop(5, "a file is missing or extra")


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0], allow_abbrev=False)
    p.add_argument("step", choices=("trial", "main"))
    p.add_argument("--part", type=int, required=True)
    p.add_argument("--node", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args(argv)
    if a.part not in range(1 if a.step == "trial" else PARTS):
        p.error("the trial has part 0, the main job parts 0 and 1")
    try:
        work(a.step, a.part, a.node, a.out)
    except Stop as e:
        print(f"STOP {e}", flush=True)
        return e.rc
    except (C.Stop, B139.Refusal, OSError, KeyError, ValueError) as e:
        print(f"STOP {type(e).__name__}: {e}"[:1500], flush=True)
        return C.RC_STOP
    print(f"DONE {a.step} part {a.part}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
