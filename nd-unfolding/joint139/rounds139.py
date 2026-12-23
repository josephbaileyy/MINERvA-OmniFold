#!/usr/bin/env python3
"""The power and calibration run of JOINT-139 as a fixed list of jobs, and the program that each job runs.

    python3 -B joint139/rounds139.py plan   --run run.json                 (prints the list; no scheduler)
    python3 -B joint139/rounds139.py submit --run run.json --script FILE    (on the login node, once)
    python3 -B joint139/rounds139.py slot NAME --run run.json               (what a job runs)
    python3 -B joint139/rounds139.py end    --run run.json                  (after a fault, only if the director's amendment says "end")

All jobs are submitted at once, each waiting for those before it (declaration section 4, amendment 1 parts 1, 2 and 4):

  start                       checks every pinned file by its sha256. It is submitted on hold and released last, so a broken submission starts nothing.
  power-<set>-1 to -5         40 experiments each, eight at a time; then power-finish-1 to -3
  round<r>-<G>-1 to -5        batch r of generator G, the same way; then round<r>-finish-1 to -3

A finish job looks at every batch of its round. Finish 1 and 2 repeat what may be repeated and judge the round as soon as nothing is left to repeat.
Finish 3 only judges, if the two before it didn't. The next round waits for finish 3.

Before its first experiment each job asks ``gate``: is there a fault; was a job cancelled from our own account; are the charges, running jobs included,
under LIMIT; may this round start; is the generator still running. If not, it ends at once. No step leaves a decision to a person.

A batch counts when all its experiments exist and pass the form check. Only then are its files linked into the folder that s5p_seqstop.py and
s5p_joint.py read. So neither ever sees part of a batch.

What an experiment without a result means (``verdict``): the start marker says whether it began, Slurm's record how it ended.
  repeat   it never began; or a time limit, a memory limit, a node failure or a cancellation by NERSC ended it
  fault    a job was cancelled from our own account, or the experiment's program found another input than the frozen one
  close    anything else, or no repeat is left
A result that fails the form check is a fault, and so is a changed file and any error of the stopping program.

Printed: the generator or power set, the number of experiments, "go on" or "stopped", and "fault, for the director". The reasons lie in the status
folder (mode 0700), and each opening by this program is logged there.

MEASURES: nothing. CANNOT AUTHORIZE: a submission, a p-value, an evaluation.
"""
from __future__ import annotations

import argparse
import datetime
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ND = HERE.parent
for _p in (HERE, ND):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))
import cells139  # noqa: E402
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


class Fault(Exception):
    """Stops the whole run. The text goes into the status folder and is not printed."""

    def __init__(self, who: str, why: str):
        super().__init__(why)
        self.who = who


# ------------------------------------------------------------------------------------------------------------------ the fixed list

def power_groups() -> list:
    return [{"key": f"{p}-{g}", "null": g, "alternative": p, "first": 2451000 + 10000 * j, "count": POWER_N} for j, (p, g) in enumerate(POWER)]


def round_groups(r: int) -> list:
    """Batch r (from 1) of each generator, in the declaration's order."""
    return [{"key": g, "null": g, "alternative": None, "first": 2200000 + 20000 * i + sum(BATCHES[:r - 1]), "count": BATCHES[r - 1]} for i, g in enumerate(GENERATORS)]


def groups(phase: str) -> list:
    return power_groups() if phase == "power" else round_groups(int(phase[5:]))


def parts(group: dict) -> list:
    s = list(range(group["first"], group["first"] + group["count"]))
    return [s[i:i + PER_JOB] for i in range(0, len(s), PER_JOB)]


PHASES = ["power"] + [f"round{r}" for r in range(1, len(BATCHES) + 1)]


def slots(no_claim=()) -> list:
    """[(name, the jobs it waits for)] in the order of submission."""
    out, before = [("start", [])], ["start"]
    for phase in PHASES:
        names = [f"{phase}-{g['key']}-{k + 1}" for g in groups(phase) if phase == "power" or g["key"] not in no_claim for k in range(len(parts(g)))]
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
        rows = self._rows("-X", "-j", ",".join(ids), "-o", "JobIDRaw,State,ElapsedRaw,NNodes,QOS")
        return {j: {"state": s, "elapsed": int(e or 0), "nodes": int(n or 0), "qos": q} for j, s, e, n, q in rows}

    def steps(self, job: str) -> dict:
        rows = self._rows("-j", job, "-o", "JobIDRaw,State,ExitCode")
        return {j.split(".", 1)[1]: {"state": s, "exit": x} for j, s, x in rows if "." in j}


class Run:
    def __init__(self, path: Path, slurm=None):
        self.path = Path(path)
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
        rows = self.slurm.jobs(list(ids.values()))
        if set(rows) != set(ids.values()):
            raise RuntimeError("sacct doesn't list every job")
        for name, j in ids.items():
            s = rows[j]["state"]
            by = re.search(r"by (\d+)", s)
            if s.startswith("CANCELLED") and (by is None or int(by[1]) == self.c["uid"]):
                raise Fault("run", f"{name} ({j}) was cancelled from our own account, or by nobody named: {s}")
        return rows, ids

    def charge(self, rows: dict, ids: dict, phases=None) -> float:
        total = 0.0
        for name, j in ids.items():
            if phases is None or name.split("-")[0] in phases:
                r = rows[j]
                if r["elapsed"]:
                    total += r["elapsed"] / 3600 * r["nodes"] * self.c["queue_factor"][r["qos"]]
        return total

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
        k = (seed - g["first"]) // PER_JOB + 1
        out = [] if (self.status / f"away-{phase}-{g['key']}-{k}.json").exists() else [ids[f"{phase}-{g['key']}-{k}"]]
        for f in FINISH[:2]:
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
        step = self.steps(job).get(marks[0]) if len(marks) == 1 else None
        if step is None:
            return "close"
        state, code, signal = step["state"].split()[0], *map(int, step["exit"].split(":"))
        if state == "FAILED" and 0 < code < 128 and signal == 0:              # its own program ended it
            if code in (3, 4):
                raise Fault(g["key"], f"seed {seed}, job {job}: the experiment's program refused an input")
            return "close"
        job_state = rows[job]["state"].split()[0]                              # a cancellation from our own account is a fault before this point
        return "repeat" if state in ALLOWED or job_state in ALLOWED or job_state == "CANCELLED" else "close"

    def steps(self, job: str) -> dict:
        for wait in (0, 15, 30, 60, 120, 240):                                 # Slurm's record may come a little late
            time.sleep(wait * self.c.get("wait", 1))
            got = self.slurm.steps(job)
            if all(s["state"].split()[0] in OVER for k, s in got.items() if k.isdigit()):
                return got
        raise RuntimeError(f"job {job}: a step has no final state")

    def look(self, phase: str, g: dict, rows: dict, ids: dict) -> tuple[list, list]:
        """(experiments that may be repeated, experiments that close the batch). Every result that exists is form-checked first."""
        form, again, close = self.form(g), [], []
        for seed in range(g["first"], g["first"] + g["count"]):
            p = self.product(g, seed)
            if p.exists():
                got, why = s5p_form.problem(p, form, self.c.get("size", s5p_form.N_FINE))
                if why or got != seed:
                    raise Fault(g["key"], f"{p.name}: {why or 'another seed'}")
                continue
            ends = [self.verdict(g, seed, j, rows) for j in self.attempts(phase, g, seed, ids)]
            (close if "close" in ends else again).append(seed)
        return again, close

    def link(self, g: dict) -> None:
        _, final, _ = self.folder(g)
        final.mkdir(parents=True, exist_ok=True)
        for seed in range(g["first"], g["first"] + g["count"]):
            p = self.product(g, seed)
            if not (final / p.name).exists():
                os.link(p, final / p.name)

    # -- the questions before the first experiment
    def allowed(self, phase: str) -> list:
        """The groups of this phase that still run; [] if the phase may not start."""
        if phase == "power":
            return [g["key"] for g in power_groups()] if self.record("start.json") else []
        before = self.record(f"judged-{PHASES[PHASES.index(phase) - 1]}.json")
        return before["go"] if before else []

    def pinned(self, full: bool) -> None:
        """Every pinned file has its frozen size, and with ``full`` its sha256. The program files are always read in full."""
        for path, want in self.c["pinned"].items():
            p = Path(path)
            if not p.is_file() or p.stat().st_size != want["bytes"] or ((full or p.suffix in (".py", ".json", ".sh")) and cells139.file_sha(p) != want["sha256"]):
                raise Fault("run", f"{path} is not the frozen file")

    def gate(self, name: str, phase: str) -> tuple[str | None, list]:
        """(why this job may start no experiment or None, the groups that still run)"""
        if (self.status / "fault.json").exists():
            return "fault", []
        self.pinned(full=False)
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
                "--detector-dir", c["detector_dir"], "--hypothesis", self.c["hypotheses"][g["null"]], "--flux-weights", c["flux_weights"], "--threads", str(THREADS), "--tag", tag, "--out", str(work)]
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
    if p.returncode not in (0, 3) or (force and p.returncode != 3):
        raise Fault(key, f"the stopping program ended with {p.returncode}: {(p.stderr or p.stdout)[-2000:]}")
    if not re.fullmatch(rf"{re.escape(key)}: (\d+ experiments, )?(go on|stopped)", p.stdout.strip()):
        raise Fault(key, f"the stopping program printed something else: {p.stdout[:300]}")
    print(p.stdout.strip(), flush=True)
    return p.returncode == 0


def judge(run: Run, phase: str, go: list, incomplete: dict, rows: dict, ids: dict) -> None:
    """``incomplete``: {key: "budget" or "closed"}."""
    for g in groups(phase):
        if g["key"] in go and g["key"] not in incomplete:
            run.link(g)
    if phase == "power":
        for k in go:
            print(f"power {k}: {'complete' if k not in incomplete else 'not complete'}", flush=True)
        on = [g for g in GENERATORS if g not in run.c["no_claim"]]
    else:
        on = [k for k in go if seqstop(run, k, incomplete.get(k))]
    n = PHASES.index(phase) + 1
    cost = None
    if on and n < len(PHASES):
        cost = estimate(run, phase, on, n, rows, ids)
        if cost["with_next_round"] > LIMIT:
            for k in on:
                seqstop(run, k, "budget")
            on = []
    run.write(f"judged-{phase}.json", {"go": on, "incomplete": incomplete, "cost": cost})


def estimate(run: Run, phase: str, on: list, n: int, rows: dict, ids: dict) -> dict:
    """Section 4: experiments x 1.15 x the mean charge. Power's numbers serve before the first round, calibration's after it."""
    used = ["power"] if phase == "power" else PHASES[1:]
    passed = sum(run.product(g, s).exists() for ph in used for g in groups(ph) for s in range(g["first"], g["first"] + g["count"]))
    if not passed:
        raise Fault("run", f"no experiment of {phase} passed, so the next round has no estimate")
    mean, so_far = run.charge(rows, ids, used) / passed, run.charge(rows, ids)
    need = len(on) * BATCHES[n - 1] * MARGIN * mean
    return {"so_far": so_far, "mean": mean, "passed": passed, "next_round": need, "with_next_round": so_far + need}


def finish(run: Run, phase: str, k: int, why: str | None, go: list) -> None:
    if run.record(f"judged-{phase}.json"):
        return
    here = {g["key"]: g for g in groups(phase) if g["key"] in go}
    rows, ids = run.account()
    state = {key: run.look(phase, g, rows, ids) for key, g in here.items()}
    again = {key: a for key, (a, c) in state.items() if a and not c}
    if again and k < 3 and why is None:
        run.write(f"given-{phase}-finish-{k}.json", again)
        run.make([(here[key], s) for key, a in again.items() for s in a])
        rows, ids = run.account()
        state = {key: run.look(phase, g, rows, ids) for key, g in here.items()}
        again = {key: a for key, (a, c) in state.items() if a and not c}
        if again and k == 1 and run.charge(rows, ids) < LIMIT:
            return                                                             # finish 2 repeats them once more
    rows, ids = run.account()
    limit = why == "limit" or run.charge(rows, ids) >= LIMIT
    judge(run, phase, go, {key: "budget" if not c and limit else "closed" for key, (a, c) in state.items() if a or c}, rows, ids)


def slot(run: Run, name: str) -> int:
    if name not in dict(slots(run.c["no_claim"])):
        raise SystemExit(f"{name}: not in the list")
    run.status.mkdir(mode=0o700, parents=True, exist_ok=True)
    try:
        if name == "start":
            if not (run.status / "fault.json").exists():
                run.account()
                run.pinned(full=True)
                run.write("start.json", {"job": os.environ.get("SLURM_JOB_ID")})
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
    """After a fault: every generator that still runs stops at its last complete batch (amendment 1, part 1, "End")."""
    if not (run.status / "fault.json").exists():
        raise SystemExit("there is no fault")
    phase = next((p for p in PHASES if not (run.status / f"judged-{p}.json").exists()), None)
    if phase is None:
        raise SystemExit("every round was judged before the fault")
    go = run.allowed(phase) if phase != "power" else [g for g in GENERATORS if g not in run.c["no_claim"]]
    for g in round_groups(int(phase[5:])) if phase != "power" else []:
        files = [run.product(g, s) for s in range(g["first"], g["first"] + g["count"])]
        if g["key"] in go and all(f.exists() and s5p_form.problem(f, run.form(g), run.c.get("size", s5p_form.N_FINE))[1] is None for f in files):
            run.link(g)
    for k in go:
        seqstop(run, k, "closed")
    return 0


def seconds(limit: str) -> int:
    """A Slurm time limit [days-]hours:minutes:seconds."""
    m = re.fullmatch(r"(?:(\d+)-)?(\d+):(\d\d):(\d\d)", limit)
    return sum(int(x or 0) * f for x, f in zip(m.groups(), (86400, 3600, 60, 1))) if m else -1


def read_back(want: dict, q: dict) -> str:
    """'' if Slurm lists every job as it was meant, still waiting; else the first difference. ``want``: {job id: (job name, nodes, time limit, on hold)}.
    Slurm may take a moment to fill in the reason, so it is asked up to three times."""
    for wait in READ_BACK:
        time.sleep(wait)
        wrong = listed_otherwise(want, q)
        if not wrong:
            break
    return wrong


def listed_otherwise(want: dict, q: dict) -> str:
    p = subprocess.run(["squeue", "--me", "-h", "-j", ",".join(want), "-o", "%i|%j|%T|%a|%q|%D|%l|%r"], capture_output=True, text=True)
    if p.returncode:
        return f"squeue: {p.stderr.strip()[:200]}"
    rows = {ln.split("|")[0]: ln.split("|")[1:] for ln in p.stdout.splitlines() if ln}
    if set(rows) != set(want):
        return f"{len(want)} jobs submitted, {len(set(rows) & set(want))} of them listed"
    for job, (name, nodes, limit, held) in want.items():
        got = rows[job]
        if got[:3] != [name, "PENDING", q["account"]] or not re.fullmatch(re.escape(q["qos"]) + r"(_\d)?", got[3]) or got[4] != str(nodes) \
                or seconds(got[5]) != seconds(limit) or got[6] != ("JobHeldUser" if held else "Dependency"):
            return f"{name} ({job}) is listed as {'|'.join(got)}"
    return ""


def submit(run: Run, script: Path) -> int:
    """Every job once, in order, with the first on hold; the list is written line by line; the first is released when the list is whole
    and Slurm lists every job as it was meant."""
    ratios139.one_list(run.c["hypotheses"].values(), Path(run.design["cells"]["path"]))
    todo, tsv, q = slots(run.c["no_claim"]), run.root / "jobs.tsv", run.c["queue"]
    (run.root / "logs").mkdir(parents=True, exist_ok=True)
    ids, want = {}, {}
    with open(tsv, "x") as f:
        for name, before in todo:
            limit = q["finish_limit" if "finish" in name else "limit"]
            cmd = ["sbatch", "--parsable", "--no-requeue", "-J", f"j139-{name}", "-N1", "--exclusive", "-C", "cpu", "--licenses=scratch", "-A", q["account"], "-q", q["qos"], "-t", limit,
                   "-o", str(run.root / "logs" / "%x-%j.out")]
            cmd += [f"--dependency=afterany:{':'.join(ids[b] for b in before)}"] if before else ["--hold"]
            p = subprocess.run(cmd + [str(script), name, str(run.path.resolve())], capture_output=True, text=True)
            job = p.stdout.strip().split(";")[0]
            if p.returncode or not job.isdigit():
                print(f"STOP at {name}, {len(ids)} jobs submitted and all of them wait for a job on hold: {p.stderr.strip()[:300]}")
                return 6
            ids[name], want[job] = job, (f"j139-{name}", 1, limit, not before)
            f.write(f"{name}\t{job}\n")
            f.flush()
            os.fsync(f.fileno())
    run.ids()
    wrong = read_back(want, q)
    if wrong:
        print(f"STOP: {len(ids)} jobs submitted and all of them wait for a job on hold: {wrong}")
        return 6
    p = subprocess.run(["scontrol", "release", ids["start"]], capture_output=True, text=True)
    if p.returncode:
        print(f"STOP: {len(ids)} jobs submitted, but the first is still on hold: {p.stderr.strip()[:300]}")
        return 6
    print(f"SUBMITTED {len(ids)} jobs, {ids['start']} to {ids[todo[-1][0]]}")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0], allow_abbrev=False)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for cmd in ("plan", "submit", "slot", "end"):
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
    run = Run(a.run)
    if a.cmd == "plan":
        for name, before in slots(run.c["no_claim"]):
            print(name, "after", ",".join(before) or "nothing (on hold)")
        return 0
    return submit(run, a.script) if a.cmd == "submit" else end(run) if a.cmd == "end" else slot(run, a.name)


if __name__ == "__main__":
    raise SystemExit(main())
