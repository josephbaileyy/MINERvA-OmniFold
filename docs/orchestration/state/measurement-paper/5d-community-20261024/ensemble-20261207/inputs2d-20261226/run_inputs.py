#!/usr/bin/env python3
"""Make the 2D run's input files on one node: run_inputs.py <code copy> <PW> <node folder>.

It starts nd-unfolding/one_program/two_variable_inputs.py once for each task, side by side, and makes nothing itself.
  1. LOOK    every one of the 25 event-loop files is there, a plain file, and has the recorded size.
  2. TRIAL   one task of each kind: the central file (it must come out as it is), a shifted version, a detector response, a run period, and
             the first weights. The eight detector variations start beside them; they take longest. The trial must end within 30 minutes.
  3. PLAN    from the trial's memory and time: how many tasks fit side by side, and whether all of them end in time. If not, it stops here.
  4. REST    all other tasks. After 110 minutes it stops itself; finished tasks stay finished.
Any task that fails ends the whole job: what runs is stopped, nothing new starts. After each task its record must name the sums in inputs.json.
Exit 0: every task done. 3: a file is missing. 4: a task or its record is wrong. 7: the trial or the plan is over its time. 8: stopped at 110 minutes.
Lines for the reader: LOOK, DONE, PLAN, TASKS, MISSING, STOP. They name files, counts, times and sums, no cross section."""
import json
import math
import os
import stat
import subprocess
import sys
import time
from pathlib import Path

PS = "/pscratch/sd/j/josephrb"
CV = (f"{PS}/eav139-b1-run2/out/of_inputs_5d_v2.npz", "3fcf34c28da5c79ed174a87b2e4342a37d448c64721712c09333402e7685aa0f")
CV_BKG = (f"{PS}/eav139-u1a/lane4/out/bkg/bkg_dump.npz", "d1ea28f5b593bf1fe2682c47b5fe76a26cb0a9898c422fbf58d19a2df7f6500a")
BANK, DETECTOR = f"{PS}/eav139-b1-run2/out/bank_v2", f"{PS}/eav139-b1-run2/out/bank_detector_v2"
FIRST = ("central", "shifted_BeamAngleX_0", "response_zero", "period_PC", "weights_0")
TRIAL_S, STOP_S = 1800, 6600
MOST, CHUNKS = 14, 7                   # processes at once; parts of the weight check
SPARE = 0.8                            # of the node's free memory
SLOWER = 1.5                           # many processes at once against the trial
KILL_S = 60


class Stop(Exception):
    def __init__(self, rc, why):
        super().__init__(why)
        self.rc = rc


def say(*a):
    print(*a, flush=True)


def tasks(listing, universes, detector_names, out, node):
    """name -> (arguments, what its record must say, the task it waits for)"""
    def events(name, root, npz, bkg, part, where):
        a = ["events", "--root", root["path"], "--old-npz", npz[0], "--old-bkg", bkg[0], "--cv-npz", CV[0], *(["--part"] if part else []),
             "--out", f"{where}/{name}_2v.npz", "--out-bkg", f"{where}/{name}_2v_bkg.npz"]
        want = {"kind": "events", "old_npz_sha256": npz[1], "old_bkg_sha256": bkg[1], "part": part, "central": name == "central"}
        return a, want | ({"root_bytes": root["bytes"]} if root["bytes"] else {}), None

    t = {"central": events("central", listing["detector_root"], CV, CV_BKG, False, node)}      # only its record is kept
    for f in listing["files"]:
        t[f["name"]] = events(f["name"], f["root"], *((f[k]["path"], f[k]["sha256"]) for k in ("old_npz", "old_bkg")), f["part"], out)
    t["detector"] = (["detector", "--root", listing["detector_root"]["path"], "--cv-npz", CV[0], "--old-dir", DETECTOR, "--bank", BANK, "--out", f"{out}/detector"],
                     {"kind": "detector", "cv_npz_sha256": CV[1], "root_bytes": listing["detector_root"]["bytes"]}, None)
    for k in range(CHUNKS):
        part = universes[k::CHUNKS]
        t[f"weights_{k}"] = (["weights", "--cv-npz", CV[0], "--old-dir", DETECTOR, "--bank", BANK, "--universes", ",".join(part), "--out", f"{out}/weights_{k}.json"],
                             {"kind": "weights", "universes": len(part), "not_finite_or_negative": []}, None)
    t["weights_detector"] = (["weights", "--cv-npz", CV[0], "--old-dir", DETECTOR, "--bank", f"{out}/detector", "--universes", ",".join(detector_names),
                              "--out", f"{out}/weights_detector.json"], {"kind": "weights", "universes": len(detector_names), "not_finite_or_negative": []}, "detector")
    return t


def record_of(args):
    out = Path(args[args.index("--out") + 1])
    return out / "detector.done" if args[0] == "detector" else out.with_suffix(".done")


def look(listing):
    """The event-loop files by name and size. A size that no record has is printed."""
    bad = 0
    for f in [*(x["root"] | {"name": x["name"]} for x in listing["files"]), listing["detector_root"] | {"name": "detector"}]:
        try:
            s = os.stat(f["path"])
            why = "" if stat.S_ISREG(s.st_mode) and s.st_size > 0 and s.st_size == (f["bytes"] or s.st_size) else f"another size or kind: {s.st_size}, not {f['bytes']}"
            size = s.st_size
        except OSError as e:
            why, size = f"not there: {e.strerror}", "-"
        bad += bool(why)
        say(f"LOOK {f['name']} {size} {why or 'OK'}")
    if bad:
        raise Stop(3, f"{bad} event-loop files are missing or not the recorded ones")


def free_kib():
    return int(next(x.split()[1] for x in Path("/proc/meminfo").read_text().splitlines() if x.startswith("MemAvailable:")))


class Lanes:
    def __init__(self, program, todo, logs, start):
        self.program, self.todo, self.logs, self.start = program, todo, logs, start
        self.running, self.done, self.peak, self.seconds = {}, [], {}, {}

    def age(self):
        return time.monotonic() - self.start

    def begin(self, name):
        with open(self.logs / f"{name}.log", "x") as log:
            p = subprocess.Popen([sys.executable, "-B", *self.program, *self.todo[name][0]], stdout=log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL)
        self.running[p.pid] = (name, time.monotonic(), p)

    def reap(self):
        """Waits for any one task for at most a second; checks what it left."""
        pid, status, used = os.wait4(-1, os.WNOHANG)
        if pid not in self.running:
            time.sleep(min(1.0, float(os.environ.get("TICK", "1"))))
            return
        name, t0, p = self.running.pop(pid)
        p.returncode = rc = os.waitstatus_to_exitcode(status)
        self.peak[name], self.seconds[name] = used.ru_maxrss, time.monotonic() - t0
        if rc:
            raise Stop(4, f"{name} ended with {rc}; see its log")
        args, want, _ = self.todo[name]
        rec = json.loads(record_of(args).read_text())
        wrong = [k for k, v in want.items() if rec.get(k) != v]
        if wrong:
            raise Stop(4, f"{name}: its record has another {', '.join(wrong)}")
        self.done.append(name)
        say(f"DONE {name} seconds={self.seconds[name]:.0f} peak_KiB={self.peak[name]}")

    def end(self):
        for _, _, p in self.running.values():
            p.terminate()
        limit = time.monotonic() + KILL_S
        for _, _, p in self.running.values():
            try:
                p.wait(max(0.1, limit - time.monotonic()))
            except subprocess.TimeoutExpired:
                p.kill()
                p.wait()
        self.running = {}


def plan(lanes, rest, free):
    """How many tasks at once, and the minute at which all of them should be done."""
    peak = max(lanes.peak.values())
    n = min(MOST, int(SPARE * free / peak))
    if n < 1:
        raise Stop(7, f"one task needs {peak} KiB, {free} are free")
    ends = lanes.age() + math.ceil(len(rest) / n) * SLOWER * max(lanes.seconds.values())
    say(f"PLAN {n} tasks at once, {len(rest)} left, peak {peak} KiB of {free} free, expected end after {ends / 60:.0f} minutes of {STOP_S // 60}")
    if ends > STOP_S:
        raise Stop(7, "the rest would not end in time")
    return n


def run(code, pw, node, start):
    listing = json.loads((code / "nd-unfolding/one_program/inputs.json").read_text())
    universes = (pw / "universes.txt").read_text().split()
    names = (pw / "detector.txt").read_text().split()
    out = pw / "out"
    look(listing)
    todo = tasks(listing, universes, names, out, node)
    out.mkdir()
    (pw / "lanes").mkdir()
    lanes = Lanes([str(pw / "one_task.py"), str(code)], todo, pw / "lanes", start)
    rc, why = 0, ""
    try:
        for name in ("detector", *FIRST):
            lanes.begin(name)
        while any(x not in lanes.done for x in FIRST):
            if lanes.age() > TRIAL_S:
                raise Stop(7, "the trial isn't done after 30 minutes")
            lanes.reap()
        rest = [n for n in todo if n not in FIRST and n != "detector"]
        rest.sort(key=lambda n: (n.startswith("weights"), n))                     # the long ones first
        n = plan(lanes, rest, free_kib())
        while rest or lanes.running:
            if lanes.age() > STOP_S:
                raise Stop(8, "stopped after 110 minutes")
            ready = [x for x in rest if todo[x][2] is None or todo[x][2] in lanes.done]
            while ready and len(lanes.running) < n:
                rest.remove(ready[0])
                lanes.begin(ready.pop(0))
            lanes.reap()
    except Stop as e:
        rc, why = e.rc, str(e)
    except (OSError, ValueError, KeyError) as e:
        rc, why = 4, f"{type(e).__name__}: {e}"
    finally:
        lanes.end()
    c = record_of(todo["central"][0])
    if "central" in lanes.done:
        (out / "central.done").write_bytes(c.read_bytes())
    say(f"TASKS {len(lanes.done)} of {len(todo)} done")
    left = [n for n in todo if n not in lanes.done]
    if left:
        say("MISSING", " ".join(left))
    if rc:
        say(f"STOP {why}")
    return rc


def main():
    start = time.monotonic()
    code, pw, node = (Path(x) for x in sys.argv[1:])
    try:
        return run(code, pw, node, start)
    except Stop as e:
        say(f"STOP {e}")
        return e.rc


if __name__ == "__main__":
    sys.exit(main())
