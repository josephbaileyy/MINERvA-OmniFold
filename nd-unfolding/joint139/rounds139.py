#!/usr/bin/env python3
"""The power and calibration run of JOINT-139 as a fixed list of jobs, and the program that each job runs.

    python3 -B joint139/rounds139.py plan   --run run.json                 (prints the list; no scheduler)
    python3 -B joint139/rounds139.py submit --run run.json --script FILE    (on the login node, once)
    python3 -B joint139/rounds139.py slot NAME --run run.json               (what a job runs)
    python3 -B joint139/rounds139.py report --run run.json                  (after the jobs: how they ended, the charge and what it is above the limit)
    python3 -B joint139/rounds139.py end    --run run.json                  (after a fault, only if the director's amendment says "end")

All jobs are submitted at once, each waiting for those before it (declaration section 4, amendment 1 parts 1, 2 and 4):

  start                       checks every pinned file by its sha256. It is submitted on hold and released last, so a broken submission starts nothing.
  power-<set>-1 to -5         40 experiments each, eight at a time; then power-finish-1 to -3. A generator without a claim has no power sets
  round<r>-<G>-1 to -5        batch r of generator G, the same way; then round<r>-finish-1 to -3

A finish job looks at every batch of its round, repeats what may be repeated, and judges the round as soon as nothing is left to repeat. There are three,
because one can die too. The next round waits for finish 3. If no finish job judged a round, the next round's jobs record a fault.

Before its first experiment each job asks ``gate``: is there a fault; was a job cancelled from our own account; are the charges, running jobs included,
under LIMIT; may this round start; is the generator still running. If not, it ends at once. No step leaves a decision to a person. A fault also stops
the jobs that are running: each experiment looks for the fault's record before it begins, and those that have begun finish. The limit does not (section 4:
"jobs already running finish").

A batch counts when all its experiments exist and pass the form check. Only then are its files linked into the folder that s5p_seqstop.py and
s5p_joint.py read. So neither ever sees part of a batch.

What an experiment without a result means (``verdict``): the start marker says whether it began, Slurm's record how it ended.
  repeat   it never began; or a time limit, a memory limit, a node failure or a cancellation by NERSC ended it
  fault    a job was cancelled from our own account, or the experiment's program found another input than the frozen one
  close    anything else, or the third failure
A result that fails the form check is a fault, and so is a changed file and any error of the stopping program.
After a fault, ``end`` stops every generator at its last complete batch. A batch that the stopping program refuses, because one of its own experiments
gives a number that is not finite, is not a complete one: then the batch before it is the last. No other failure moves the end.

Printed: the generator or power set, the number of experiments, "go on" or "stopped", and "fault, for the director". The reasons lie in the status
folder (mode 0700), and each opening by this program is logged there.

MEASURES: nothing. CANNOT AUTHORIZE: a submission, a p-value, an evaluation.
"""
from __future__ import annotations

import argparse
import collections
import concurrent.futures
import datetime
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ND, REPO = HERE.parent, HERE.parents[1]
for _p in (HERE, ND):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))
import cells139  # noqa: E402
import design139  # noqa: E402
import noatime139  # noqa: E402
import ratios139  # noqa: E402
import s5p_form  # noqa: E402
import setup139  # noqa: E402

GENERATORS = setup139.GENERATORS
LIMIT, MARGIN = 240.0, 1.15                        # node-hours; the margin of the estimate before each round
BATCHES = [200] * 9 + [199]
POWER_N = 200
POWER = [(p, g) for g in ("mnvtune_v1", "genie_cv") for p in ("P1", "P2", "P3")]      # j = 0 to 5
PER_JOB, STEPS, THREADS = 40, 8, 32
FINISH = (1, 2, 3)
READ_BACK = (0, 30, 60)                             # seconds before each look at the queue after the submission
ALLOWED = ("TIMEOUT", "OUT_OF_MEMORY", "NODE_FAIL", "BOOT_FAIL")
OVER = ALLOWED + ("COMPLETED", "FAILED", "CANCELLED")
SCHEMA = "joint139-run/1"
ASK = (0, 30, 60, 120)                                                         # seconds before each question to Slurm, whose records may come a little late
REFUSES = 4, "a calibration experiment gives a number that is not finite"     # how s5p_seqstop.py says so: its exit code and its last line


class Fault(Exception):
    """Stops the whole run. The text goes into the status folder and is not printed."""

    def __init__(self, who: str, why: str):
        super().__init__(why)
        self.who = who


class Refused(Fault):
    """The stopping program refused the batch, because one of its experiments gives a number that is not finite. Only ``end`` tells it from another fault."""


# ------------------------------------------------------------------------------------------------------------------ the fixed list

def power_groups(no_claim=()) -> list:
    return [{"key": f"{p}-{g}", "null": g, "alternative": p, "first": 2451000 + 10000 * j, "count": POWER_N} for j, (p, g) in enumerate(POWER) if g not in no_claim]


def round_groups(r: int, no_claim=()) -> list:
    """Batch r (from 1) of each generator, in the declaration's order."""
    return [{"key": g, "null": g, "alternative": None, "first": 2200000 + 20000 * i + sum(BATCHES[:r - 1]), "count": BATCHES[r - 1]} for i, g in enumerate(GENERATORS) if g not in no_claim]


def groups(phase: str, no_claim=()) -> list:
    return power_groups(no_claim) if phase == "power" else round_groups(int(phase[5:]), no_claim)


def parts(group: dict) -> list:
    s = list(range(group["first"], group["first"] + group["count"]))
    return [s[i:i + PER_JOB] for i in range(0, len(s), PER_JOB)]


PHASES = ["power"] + [f"round{r}" for r in range(1, len(BATCHES) + 1)]


def slots(no_claim=()) -> list:
    """[(name, the jobs it waits for)] in the order of submission."""
    out, before = [("start", [])], ["start"]
    for phase in PHASES:
        names = [f"{phase}-{g['key']}-{k + 1}" for g in groups(phase, no_claim) for k in range(len(parts(g)))]
        out += [(n, before) for n in names]
        before = names
        for k in FINISH:
            out.append((f"{phase}-finish-{k}", before))
            before = [f"{phase}-finish-{k}"]
    return out


# --------------------------------------------------------------------------------------------------------------------- Slurm

class Slurm:
    def _rows(self, *args) -> list:
        for wait in (0, 20, 60, 120):
            time.sleep(wait)
            p = subprocess.run(["sacct", "-n", "-P", *args], capture_output=True, text=True)
            if p.returncode == 0:
                return [ln.split("|") for ln in p.stdout.splitlines() if ln]
        raise RuntimeError("sacct gave no answer")

    def jobs(self, ids: list) -> dict:
        """{job id: its record}. A job that Slurm's records don't have yet is missing; an empty charge is None. Both mean "not known"."""
        rows = self._rows("-X", "-j", ",".join(ids), "-o", "JobIDRaw,State,ElapsedRaw,NNodes,QOS")
        return {j: {"state": s, "elapsed": int(e) if e else None, "nodes": int(n or 0), "qos": q} for j, s, e, n, q in rows}

    def steps(self, job: str) -> dict:
        rows = self._rows("-j", job, "-o", "JobIDRaw,State,ExitCode")
        return {j.split(".", 1)[1]: {"state": s, "exit": x} for j, s, x in rows if "." in j}


def no_charge(row: dict | None) -> bool:
    return row is None or row["state"].split()[0] != "PENDING" and (row["elapsed"] is None or bool(row["elapsed"]) and not row["nodes"])


def missing(names: list) -> str:
    """What a report says beside the total."""
    return f"; NOT IN IT, because Slurm doesn't know them yet: the charges of {len(names)} jobs ({', '.join(names)})" if names else "; no charge is missing"


def stat_of(path) -> list:
    """Size, times and number of a file. Writing to it, or putting another in its place, changes this; nobody can set the last change time back."""
    s = os.stat(path)
    return [s.st_size, s.st_mtime_ns, s.st_ctime_ns, s.st_ino]


def hash_all(paths) -> dict:
    with concurrent.futures.ThreadPoolExecutor(16) as pool:
        return dict(zip(paths, pool.map(cells139.file_sha, paths)))


def changed_files(want: dict, seen: dict) -> list:
    """The files that no longer have their sha256. ``want`` {path: sha256}; ``seen`` {path: stat_of() from before they were all read}. Program and text
    files are always read in full; an array only if it isn't as it was seen, because reading all of them takes each job minutes."""
    gone = [p for p in want if not os.path.isfile(p)]
    read = [p for p in want if p not in gone and (Path(p).suffix in (".py", ".json", ".sh", ".txt") or seen.get(p) != stat_of(p))]
    got = hash_all(read)
    return gone + [p for p in read if got[p] != want[p]]


class Run:
    def __init__(self, path: Path, slurm=None):
        self.path, self.ended = Path(path), {}
        c = self.c = json.loads(self.path.read_text())
        if c.get("schema") != SCHEMA:
            raise SystemExit(f"{path}: not a run file")
        self.root, self.status, self.slurm = Path(c["root"]), Path(c["status"]), slurm or Slurm()
        self.design = json.loads(Path(c["design"]).read_text())

    # -- files of the status folder
    def record(self, name: str):
        p = self.status / name
        if not p.exists():
            return None
        self.log(name)
        return json.loads(p.read_text())

    def write(self, name: str, value) -> None:
        """Once: a record that is there is never replaced."""
        self.status.mkdir(mode=0o700, parents=True, exist_ok=True)
        tmp = self.status / f".{name}.{os.getpid()}"
        tmp.write_text(json.dumps(value, indent=1) + "\n")
        try:
            os.link(tmp, self.status / name)
        except FileExistsError:
            pass
        finally:
            tmp.unlink()

    def log(self, what: str) -> None:
        with open(self.status / "opened.log", "a") as f:
            f.write(f"{datetime.datetime.now(datetime.timezone.utc):%FT%TZ} job {os.environ.get('SLURM_JOB_ID')} rounds139.py {what}\n")

    # -- jobs
    def ids(self) -> dict:
        rows = [ln.split("\t") for ln in (self.root / "jobs.tsv").read_text().splitlines()]
        ids = {n: j for n, j in rows}
        if list(ids) != [n for n, _ in slots(self.c["no_claim"])] or len(set(ids.values())) != len(rows):
            raise Fault("run", "jobs.tsv is not the declared list")
        return ids

    def account(self) -> tuple[dict, dict]:
        """(job id: Slurm's record, slot: job id) for all jobs, after the check for a cancellation from our own account."""
        ids = self.ids()
        for wait in ASK:
            time.sleep(wait * self.c.get("wait", 1))
            rows = self.slurm.jobs(list(ids.values()))
            if set(rows) == set(ids.values()):
                break
        else:
            raise RuntimeError("sacct doesn't list every job")
        for name, j in ids.items():
            s = rows[j]["state"]
            by = re.search(r"by (\d+)", s)
            if s.startswith("CANCELLED") and (by is None or int(by[1]) == self.c["uid"]):
                raise Fault("run", f"{name} ({j}) was cancelled from our own account, or by nobody named: {s}")
        return rows, ids

    def charge(self, rows: dict, ids: dict, phases=None) -> float:
        """Node-hours. A charge that Slurm doesn't know yet counts as 0 here, until Slurm has it; ``not_known`` names it."""
        total = 0.0
        for name, j in ids.items():
            if phases is None or name.split("-")[0] in phases:
                r = rows.get(j)
                if r and r["elapsed"]:
                    total += r["elapsed"] / 3600 * r["nodes"] * self.c["queue_factor"][r["qos"]]
        return total

    def not_known(self, rows: dict, ids: dict) -> list:
        """The jobs whose charge Slurm doesn't know: no record, or a job that has started and has no time or no nodes."""
        return [name for name, j in ids.items() if no_charge(rows.get(j))]

    # -- experiments
    def folder(self, g: dict) -> tuple[Path, Path, str]:
        """(where its experiments are made, where a complete batch is linked, the tag)"""
        kind, tag = ("pow", f"pow_{g['key']}") if g["alternative"] else ("cal", f"cal_{g['key']}")
        return self.root / "work" / kind / g["key"], self.root / kind / g["key"], tag

    def form(self, g: dict) -> dict:
        d = self.design
        own = (d["power"] if g["alternative"] else d["nulls"])[g["key"]]["form"]
        return {**d["product_form"], "equal": {**d["product_form"]["equal"], **own["equal"]}}

    def product(self, g: dict, seed: int) -> Path:
        work, _, tag = self.folder(g)
        return work / f"{tag}_s{seed}.npz"

    def attempts(self, phase: str, g: dict, seed: int, ids: dict) -> list:
        """The jobs that were to make this experiment. A job that its gate turned away is not one of them."""
        # A finish job writes what it repeats before it starts, so one that died before that isn't one of them either
        k = (seed - g["first"]) // PER_JOB + 1
        out = [] if (self.status / f"away-{phase}-{g['key']}-{k}.json").exists() else [ids[f"{phase}-{g['key']}-{k}"]]
        for f in FINISH:
            given = self.record(f"given-{phase}-finish-{f}.json")
            if given and seed in given.get(g["key"], []):
                out.append(ids[f"{phase}-finish-{f}"])
        return out

    def verdict(self, g: dict, seed: int, job: str, rows: dict) -> str:
        """What the end of this attempt means: "repeat" or "close", or Fault."""
        work, _, tag = self.folder(g)
        marks = [p.name.rsplit(".", 1)[1] for p in (work / "started").glob(f"{tag}_s{seed}.{job}.*")]
        if not marks:
            return "repeat"
        if len(marks) > 1:
            raise Fault(g["key"], f"seed {seed} began twice in job {job}")
        job_state = rows[job]["state"].split()[0]                              # a cancellation from our own account is a fault before this point
        allowed = job_state in ALLOWED or job_state == "CANCELLED"
        step = self.step(job, marks[0], allowed)
        if step is None:
            return "repeat"
        state, code, signal = step["state"].split()[0], *map(int, step["exit"].split(":"))
        if state == "FAILED" and 0 < code < 128 and signal == 0:              # its own program ended it
            if code in (3, 4):
                raise Fault(g["key"], f"seed {seed}, job {job}: the experiment's program refused an input")
            return "close"
        return "repeat" if state in ALLOWED or allowed else "close"

    def step(self, job: str, n: str, allowed: bool) -> dict | None:
        """How this step ended. None if Slurm has no final record of it, but the job itself ended in a way that allows a repeat. Without either there is no
        ground for a decision, so this job ends and the next finish job asks again."""
        for wait in (0, 15, 30, 60, 120, 240):                                 # Slurm's record may come a little late
            got = self.ended.get(job, {}).get(n)
            if got is None or got["state"].split()[0] not in OVER:
                time.sleep(wait * self.c.get("wait", 1))
                self.ended[job] = self.slurm.steps(job)
                got = self.ended[job].get(n)
            if got is not None and got["state"].split()[0] in OVER:
                return got
        if allowed:
            return None
        raise RuntimeError(f"job {job}: step {n} has no final state")

    def look(self, phase: str, g: dict, rows: dict, ids: dict) -> tuple[int, list, list]:
        """(how many passed, experiments that may be repeated, experiments that close the batch). Every result that exists is form-checked first."""
        form, again, close = self.form(g), [], []
        for seed in range(g["first"], g["first"] + g["count"]):
            p = self.product(g, seed)
            if p.exists():
                got, why = s5p_form.problem(p, form, self.c.get("size", s5p_form.N_FINE))
                if why or got != seed:
                    raise Fault(g["key"], f"{p.name}: {why or 'another seed'}")
                continue
            ends = [self.verdict(g, seed, j, rows) for j in self.attempts(phase, g, seed, ids)]
            (close if "close" in ends or len(ends) >= 3 else again).append(seed)
        return g["count"] - len(again) - len(close), again, close

    def link(self, g: dict) -> None:
        """What is judged is the very file that passed the check: one of the same name that is something else is a fault."""
        _, final, _ = self.folder(g)
        final.mkdir(parents=True, exist_ok=True)
        for seed in range(g["first"], g["first"] + g["count"]):
            p = self.product(g, seed)
            if not (final / p.name).exists():
                os.link(p, final / p.name)
            if not os.path.samefile(p, final / p.name):
                raise Fault(g["key"], f"{final / p.name} is not the file that was checked")

    def unlink(self, g: dict) -> int:
        """Take this batch out of the folder that is judged. Its files stay in the work folder."""
        _, final, _ = self.folder(g)
        files = [self.product(g, s) for s in range(g["first"], g["first"] + g["count"])]
        mine = [p for p in files if p.exists() and (final / p.name).exists() and os.path.samefile(p, final / p.name)]
        for p in mine:
            (final / p.name).unlink()
        return len(mine)

    def only(self, key: str, batches: int) -> None:
        """The stopping program counts every array in the folder. So before it runs, the folder must hold the first ``batches`` batches and nothing else."""
        whole = [g for r in range(1, batches + 1) for g in round_groups(r) if g["key"] == key]
        want = {self.product(g, s).name for g in whole for s in range(g["first"], g["first"] + g["count"])}
        have = {p.name for p in (self.root / "cal" / key).glob("*.npz")}
        if have != want:
            raise Fault(key, f"the folder that is judged has {len(have - want)} files that don't belong to its {batches} batches, and {len(want - have)} are missing")

    # -- the questions before the first experiment
    def allowed(self, phase: str) -> list:
        """The groups of this phase that still run. The jobs before it have all ended, so without their record nobody can decide: a fault. After a round
        that left no generator running there is nothing to judge, so no later record is looked for."""
        go = [g["key"] for g in power_groups(self.c["no_claim"])]
        for name in ["start.json"] + [f"judged-{p}.json" for p in PHASES[:PHASES.index(phase)]]:
            before = self.record(name)
            if before is None:
                raise Fault("run", f"no {name}: the jobs that write it ended without it")
            go = before.get("go", go)
            if not go:
                break
        return go

    def pinned(self, seen: dict | None = None) -> None:
        """Every pinned file still has its sha256 (``changed_files``). ``seen``: {} reads them all; without it, what the first job saw."""
        if seen is None:
            seen = (self.record("start.json") or {}).get("seen", {})
        bad = changed_files({p: w["sha256"] for p, w in self.c["pinned"].items()}, seen)
        if bad:
            raise Fault("run", f"{len(bad)} files are not the frozen ones: {', '.join(bad[:5])}")

    def gate(self, name: str, phase: str) -> tuple[str | None, list]:
        """(why this job may start no experiment or None, the groups that still run)"""
        if (self.status / "fault.json").exists():
            return "fault", []
        self.pinned()
        rows, ids = self.account()
        if ids[name] != os.environ.get("SLURM_JOB_ID"):
            raise Fault("run", f"{name} is job {ids[name]} in the list, not this one")
        go = self.allowed(phase)
        if not go:
            return "phase", []
        return ("limit" if self.charge(rows, ids) >= LIMIT else None), go

    # -- making experiments
    def command(self, g: dict, seeds: list) -> list:
        c = self.c["inputs"]
        work, _, tag = self.folder(g)
        base = [sys.executable, "-B", str(HERE / "nullexp139.py"), "--npz", c["npz"], "--bkg", c["bkg"], "--expect-bkg-sha256", c["bkg_sha256"], "--bank", c["bank"],
                "--detector-dir", c["detector_dir"], "--hypothesis", self.c["hypotheses"][g["null"]], "--flux-weights", c["flux_weights"], "--threads", str(THREADS), "--tag", tag, "--out", str(work), "--stop-file", str(self.status / "fault.json")]
        if g["alternative"]:
            base += ["--alternative", self.c["alternatives"][g["alternative"]]]
        return base + ["--pseudo-seeds", f"{seeds[0]}:{seeds[-1]}"]

    def make(self, work: list) -> None:
        """Run [(group, seed)] on this node, STEPS at a time. A step makes its share one after the other and ends at its first error."""
        steps = []
        for k in range(STEPS):
            todo = [self.command(g, run) for g, run in runs(work[k::STEPS] if len(work) <= STEPS else work[k * len(work) // STEPS:(k + 1) * len(work) // STEPS])]
            if todo:
                steps.append(["srun", "--exact", "-N1", "-n1", f"-c{THREADS}", f"--mem={self.c['step_memory_gb']}G", sys.executable, "-B", str(Path(__file__).resolve()), "step", json.dumps(todo)])
        for p in [subprocess.Popen(s) for s in steps]:
            p.wait()


def runs(work: list) -> list:
    """[(group, seed)] as [(group, consecutive seeds)]."""
    out = []
    for g, s in work:
        if out and out[-1][0] is g and out[-1][1][-1] == s - 1:
            out[-1][1].append(s)
        else:
            out.append((g, [s]))
    return out


# ---------------------------------------------------------------------------------------------------------------- what a job does

def seqstop(run: Run, key: str, force: str | None = None) -> bool:
    """True: go on. Everything that the stopping program says goes into the status folder."""
    cmd = [sys.executable, "-B", str(ND / "s5p_seqstop.py"), "--design", run.c["design"], "--v", run.c["v"], "--null", key, "--status-dir", str(run.status)]
    p = subprocess.run(cmd + (["--force-stop", force] if force else []), capture_output=True, text=True)
    run.log(f"s5p_seqstop.py {key}")
    if p.returncode == REFUSES[0] and p.stderr.splitlines()[-1:] == [f"{key}: {REFUSES[1]}"]:
        raise Refused(key, f"the stopping program refused the batch: {p.stderr[-2000:]}")
    if p.returncode not in (0, 3) or (force and p.returncode != 3):
        raise Fault(key, f"the stopping program ended with {p.returncode}: {(p.stderr or p.stdout)[-2000:]}")
    if not re.fullmatch(rf"{re.escape(key)}: (\d+ experiments, )?(go on|stopped)", p.stdout.strip()):
        raise Fault(key, f"the stopping program printed something else: {p.stdout[:300]}")
    print(p.stdout.strip(), flush=True)
    return p.returncode == 0


def judge(run: Run, phase: str, go: list, incomplete: dict, passed: int) -> None:
    """``incomplete``: {key: "budget" or "closed"}. ``passed``: this phase's experiments that passed the form check."""
    run.pinned()                                                               # again, because this job may have made experiments since its gate
    for g in groups(phase, run.c["no_claim"]):
        if g["key"] in go and g["key"] not in incomplete:
            run.link(g)
    if phase == "power":
        for k in go:
            print(f"power {k}: {'complete' if k not in incomplete else 'not complete'}", flush=True)
        on = [g for g in GENERATORS if g not in run.c["no_claim"]]
    else:
        for k in go:
            run.only(k, int(phase[5:]) - (k in incomplete))
        on = [k for k in go if seqstop(run, k, incomplete.get(k))]
    n = PHASES.index(phase) + 1
    if on and n < len(PHASES):
        run.write(f"cost-{phase}.json", estimate(run, phase, on, n, passed))   # once: if a finish job died after this decision, its decision stands
    cost = run.record(f"cost-{phase}.json")
    if cost and cost["with_next_round"] > LIMIT:
        for k in on:
            seqstop(run, k, "budget")
        on = []
    run.write(f"judged-{phase}.json", {"go": on, "incomplete": incomplete, "passed": passed, "cost": cost})


def estimate(run: Run, phase: str, on: list, n: int, passed: int) -> dict:
    """Section 4: experiments x 1.15 x the mean charge. Power's numbers serve before the first round, calibration's after it. The charges are read now,
    after the round was judged. What this job and the finish jobs behind it still use, seconds each, isn't in them; the 1.15 has to cover it."""
    used = ["power"] if phase == "power" else PHASES[1:]
    passed += sum(run.record(f"judged-{ph}.json")["passed"] for ph in used[:used.index(phase)])
    if not passed:
        raise Fault("run", f"no experiment of {phase} passed, so the next round has no estimate")
    rows, ids = run.account()
    mean, so_far = run.charge(rows, ids, used) / passed, run.charge(rows, ids)
    need = len(on) * BATCHES[n - 1] * MARGIN * mean
    return {"so_far": so_far, "mean": mean, "passed": passed, "next_round": need, "with_next_round": so_far + need, "charges_not_known": run.not_known(rows, ids)}


def finish(run: Run, phase: str, k: int, why: str | None, go: list) -> None:
    if run.record(f"judged-{phase}.json"):
        return
    here = {g["key"]: g for g in groups(phase, run.c["no_claim"]) if g["key"] in go}
    rows, ids = run.account()
    state = {key: run.look(phase, g, rows, ids) for key, g in here.items()}
    again = {key: a for key, (_, a, c) in state.items() if a and not c}
    if again and why is None and run.charge(*run.account()) < LIMIT:           # asked again: the looks may have waited minutes for Slurm
        run.write(f"given-{phase}-finish-{k}.json", again)
        run.make([(here[key], s) for key, a in again.items() for s in a])
        rows, ids = run.account()
        state = {key: run.look(phase, g, rows, ids) for key, g in here.items()}
        again = {key: a for key, (_, a, c) in state.items() if a and not c}
        if again and run.charge(rows, ids) < LIMIT:
            if k < FINISH[-1]:
                return                                                         # the next finish job repeats them once more
            raise Fault(next(iter(again)), f"{phase}: an experiment may be repeated once more, but no job is left for it")
    judge(run, phase, go, {key: "closed" if c else "budget" for key, (_, a, c) in state.items() if a or c}, sum(n for n, _, _ in state.values()))


def slot(run: Run, name: str) -> int:
    if name not in dict(slots(run.c["no_claim"])):
        raise SystemExit(f"{name}: not in the list")
    run.status.mkdir(mode=0o700, parents=True, exist_ok=True)
    try:
        if name == "start":
            if not (run.status / "fault.json").exists():
                run.account()
                seen = {p: stat_of(p) for p in run.c["pinned"] if os.path.isfile(p)}      # before they are read
                run.pinned({})
                run.write("start.json", {"job": os.environ.get("SLURM_JOB_ID"), "run_sha256": cells139.file_sha(run.path), "seen": seen})
            return 0
        phase, rest = name.split("-", 1)
        why, go = run.gate(name, phase)
        if rest.startswith("finish-"):
            if go:
                finish(run, phase, int(rest[-1]), why, go)
            return 0
        key, part = rest.rsplit("-", 1)
        if why or key not in go:
            run.write(f"away-{name}.json", {"why": why or "stopped"})
            return 0
        g = next(g for g in groups(phase) if g["key"] == key)
        run.make([(g, s) for s in parts(g)[int(part) - 1]])
        return 0
    except Fault as e:
        run.write("fault.json", {"who": e.who, "why": str(e), "slot": name, "job": os.environ.get("SLURM_JOB_ID")})
        print(f"{e.who}: fault, for the director", flush=True)
        return 5


def end(run: Run) -> int:
    """After a fault: every generator that still runs stops at its last complete batch (amendment 1, part 1, "End"). The same if all jobs have ended and the
    last round was not judged. A batch that the stopping program refuses because one of its experiments gives a number that isn't finite (``Refused``) can't be
    judged: the one before it is the last, and end-<generator>.json says so. The line that is printed names the number of experiments, so this shows.
    A generator that has its final record keeps it, and a line says so. That is right even if the stopping program was killed just after: it writes this record
    last, in one piece, after all its checks. Nothing is judged if a pinned file or the run file changed. Any failure but ``Refused``, and a second refusal, stops here and goes to the director."""
    run.pinned()
    if (run.record("start.json") or {}).get("run_sha256") not in (None, cells139.file_sha(run.path)):
        raise Fault("run", "the run file is not the one that the first job read")
    phase = next((p for p in PHASES if not (run.status / f"judged-{p}.json").exists()), None)
    if phase is None:
        raise SystemExit("every round was judged")
    ids = list(run.ids().values())
    rows = run.slurm.jobs(ids)
    if set(rows) != set(ids):                                                  # it may still run
        raise SystemExit(f"Slurm's records don't have {len(set(ids) - set(rows))} of the {len(ids)} jobs, so it isn't known whether they have ended")
    states = {r["state"].split()[0] for r in rows.values()} - set(OVER)
    if states and not (run.status / "fault.json").exists():
        raise SystemExit("there is no fault, and not every job has ended")
    if states - {"PENDING"}:                                                   # a job that still waits will find the fault and start nothing
        raise SystemExit("some experiments are still running, and they may complete a batch")
    go = run.allowed(phase) if phase != "power" else [g for g in GENERATORS if g not in run.c["no_claim"]]
    if not go:
        raise SystemExit("every generator has stopped")
    for k in [k for k in go if (run.status / f"{k}-final.json").exists()]:     # by the round that was not recorded, or by an earlier ``end``
        print(f"{k}: stopped before this, its final record stays", flush=True)
        go.remove(k)
    batch = {g["key"]: g for g in round_groups(int(phase[5:]), run.c["no_claim"]) if g["key"] in go} if phase != "power" else {}
    for g in list(batch.values()):
        files = [run.product(g, s) for s in range(g["first"], g["first"] + g["count"])]
        if all(f.exists() and s5p_form.problem(f, run.form(g), run.c.get("size", s5p_form.N_FINE)) == (s, None) for f, s in zip(files, range(g["first"], g["first"] + g["count"]))):
            run.link(g)
        else:
            run.unlink(g)
            del batch[g["key"]]
    n = 0 if phase == "power" else int(phase[5:])
    for k in go:
        run.only(k, n if k in batch else max(n - 1, 0))
        try:
            seqstop(run, k, "run ended")
        except Refused as e:
            run.write(f"end-{k}.json", {"why": str(e)})
            if k not in batch or not run.unlink(batch[k]):
                raise
            run.only(k, n - 1)
            seqstop(run, k, "run ended")
    return 0


def report(run: Run) -> int:
    """How the jobs ended and what they cost; it opens no status file."""
    ids = run.ids()
    rows = run.slurm.jobs(list(ids.values()))
    states = collections.Counter(r["state"].split()[0] for r in rows.values())
    print(f"{len(ids)} jobs: " + ", ".join(f"{n} {s}" for s, n in sorted(states.items())))
    total = run.charge(rows, ids)
    print(f"charged {total:.3f} of {LIMIT:.0f} node-hours; {max(total - LIMIT, 0):.3f} above the limit{missing(run.not_known(rows, ids))}")
    return 0


def seconds(limit: str) -> int:
    """A Slurm time limit [days-]hours:minutes:seconds."""
    m = re.fullmatch(r"(?:(\d+)-)?(\d+):(\d\d):(\d\d)", limit)
    return sum(int(x or 0) * f for x, f in zip(m.groups(), (86400, 3600, 60, 1))) if m else -1


def read_back(want: dict, q: dict) -> str:
    """'' if Slurm lists every job as it was meant, still waiting; else the first difference. ``want``: {job id: (job name, nodes, time limit, what it waits
    for)}, the last as {("afterany", job id), ...}, empty for the job on hold. No job has ended yet, so Slurm still lists every one that is waited for.
    Slurm may take a moment to fill in the reason, so it is asked up to three times."""
    for wait in READ_BACK:
        time.sleep(wait)
        wrong = listed_otherwise(want, q)
        if not wrong:
            break
    return wrong


def waits_for(text: str) -> set | None:
    """Slurm's list "afterok:701(unfulfilled),afterok:702(unfulfilled)" as {(kind, job id)}; None if it reads otherwise."""
    out = set()
    for part in text.split(",") if text not in ("", "(null)") else []:
        m = re.fullmatch(r"(after\w+):(\d+(?::\d+)*)(?:\(\w+\))?", part)
        if not m:
            return None
        out |= {(m[1], j) for j in m[2].split(":")}
    return out


def listed_otherwise(want: dict, q: dict) -> str:
    p = subprocess.run(["squeue", "--me", "-h", "-j", ",".join(want), "-o", "%i|%j|%T|%a|%q|%D|%l|%r|%E"], capture_output=True, text=True)
    if p.returncode:
        return f"squeue: {p.stderr.strip()[:200]}"
    rows = {ln.split("|")[0]: ln.split("|")[1:] for ln in p.stdout.splitlines() if ln}
    if set(rows) != set(want):
        return f"{len(want)} jobs submitted, {len(set(rows) & set(want))} of them listed"
    for job, (name, nodes, limit, before) in want.items():
        got = rows[job]
        if got[:3] != [name, "PENDING", q["account"]] or not re.fullmatch(re.escape(q["qos"]) + r"(_\d)?", got[3]) or got[4] != str(nodes) \
                or seconds(got[5]) != seconds(limit) or got[6] != ("Dependency" if before else "JobHeldUser") or waits_for(got[7]) != before:
            return f"{name} ({job}) is listed as {'|'.join(got)}"
    return ""


def the_ratios(run: Run) -> None:
    """Each generator's hypothesis and each alternative is its own file, and every hypothesis was made with the design's cell list."""
    named = {**{run.c["hypotheses"][g]: "J-mnvtune_v1" if g == "mnvtune_v1" else f"F-{g}" for g in GENERATORS}, **{run.c["alternatives"][p]: p for p in ("P1", "P2", "P3")}}
    for path, name in named.items():
        if ratios139.read_ratio(path)["name"] != name:
            raise ratios139.Stop(f"{path} is not {name}")
    ratios139.one_list(run.c["hypotheses"].values(), Path(run.design["cells"]["path"]))


def slurm_name(prefix: str, name: str) -> str:
    """A job's name in Slurm. Only small letters, digits and underscores: cov2d's window guard and job register take no others."""
    out = f"{prefix}_{name}".replace("-", "_").lower()
    if not re.fullmatch("[a-z0-9_]+", out):
        raise SystemExit(f"{out} can't be a job's name")
    return out


def submit(run: Run, script: Path) -> int:
    """Every job once, in order, with the first on hold; the list is written line by line; the first is released when the list is whole
    and Slurm lists every job as it was meant."""
    design139.check(run.design)
    without = {g for g, s in run.design["nulls"].items() if s.get("no_claim")}
    if without != set(run.c["no_claim"]):
        raise SystemExit(f"without a claim: {sorted(without)} in the design, {sorted(run.c['no_claim'])} in the run file")
    the_ratios(run)
    mine = cells139.file_sha(run.path)                                         # each job compares the run file with it before it reads anything
    todo, tsv, q = slots(run.c["no_claim"]), run.root / "jobs.tsv", run.c["queue"]
    (run.root / "logs").mkdir(parents=True, exist_ok=True)
    ids, want = {}, {}
    with open(tsv, "x") as f:
        for name, before in todo:
            limit = q["finish_limit" if "finish" in name else "limit"]
            cmd = ["sbatch", "--parsable", "--no-requeue", "-J", slurm_name("j139", name), "-N1", "--exclusive", "-C", "cpu", "--licenses=scratch", "-A", q["account"], "-q", q["qos"], "-t", limit,
                   "-o", str(run.root / "logs" / "%x-%j.out")]
            cmd += [f"--dependency=afterany:{':'.join(ids[b] for b in before)}"] if before else ["--hold"]
            p = subprocess.run(cmd + [str(script), name, str(run.path.resolve()), mine], capture_output=True, text=True)
            job = p.stdout.strip().split(";")[0]
            if p.returncode or not job.isdigit() or job in want:
                print(f"STOP at {name}, {len(ids)} jobs submitted and all of them wait for a job on hold: {p.stderr.strip()[:300]}")
                return 6
            ids[name], want[job] = job, (slurm_name("j139", name), 1, limit, {("afterany", ids[b]) for b in before})
            f.write(f"{name}\t{job}\n")
            f.flush()
            os.fsync(f.fileno())
    run.ids()
    wrong = read_back(want, q)
    if wrong:
        print(f"STOP: {len(ids)} jobs submitted and all of them wait for a job on hold: {wrong}")
        return 6
    print(f"all {len(ids)} jobs are listed as they were meant", flush=True)        # this fails if the connection is gone, and then nothing is released
    p = subprocess.run(["scontrol", "release", ids["start"]], capture_output=True, text=True)
    if p.returncode:
        print(f"STOP: {len(ids)} jobs submitted, but the first is still on hold: {p.stderr.strip()[:300]}")
        return 6
    print(f"SUBMITTED {len(ids)} jobs, {ids['start']} to {ids[todo[-1][0]]}")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0], allow_abbrev=False)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for cmd in ("plan", "submit", "slot", "end", "report"):
        p = sub.add_parser(cmd, allow_abbrev=False)
        p.add_argument("--run", type=Path, required=True)
        if cmd == "slot":
            p.add_argument("name")
        if cmd == "submit":
            p.add_argument("--script", type=Path, required=True)
    sub.add_parser("step").add_argument("commands")
    a = ap.parse_args(argv)
    if a.cmd == "step":
        for c in json.loads(a.commands):
            rc = subprocess.run(c).returncode
            if rc:
                return rc if rc > 0 else 128 - rc
        return 0
    if a.cmd in ("submit", "end"):                                             # typed on the login node; a job is in the checkout already (job139.sh)
        a.run, a.script = a.run.resolve(), a.script.resolve() if a.cmd == "submit" else None
        os.chdir(REPO)                                                         # the design names its files relative to it, for this program and the stopping program
    run = Run(a.run)
    if a.cmd == "plan":
        for name, before in slots(run.c["no_claim"]):
            print(name, "after", ",".join(before) or "nothing (on hold)")
        return 0
    if a.cmd == "end":
        try:
            return end(run)
        except Fault as e:
            run.write(f"end-fault-{datetime.datetime.now(datetime.timezone.utc):%Y%m%dT%H%M%S%fZ}.json", {"who": e.who, "why": str(e)})
            print(f"{e.who}: fault, for the director")
            return 5
    return submit(run, a.script) if a.cmd == "submit" else report(run) if a.cmd == "report" else slot(run, a.name)


if __name__ == "__main__":
    noatime139.install()                                                       # before any file is read
    raise SystemExit(main())
