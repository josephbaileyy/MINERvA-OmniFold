#!/usr/bin/env python3
"""The setup runs of JOINT-139 as a fixed list of jobs (declaration, sections 4 and 8, step 2).

    python3 -B joint139/setupjobs139.py plan   --run setup.json                (prints the list, one line per job, which the login step counts; no scheduler)
    python3 -B joint139/setupjobs139.py largest --run setup.json               (the largest charge that the time limits allow, for the form)
    python3 -B joint139/setupjobs139.py submit --run setup.json --script FILE   (on the login node, once)
    python3 -B joint139/setupjobs139.py slot NAME --run setup.json              (what a job runs)
    python3 -B joint139/setupjobs139.py report --run setup.json                 (after the jobs: what is missing, the charge, the peak memory)
    python3 -B joint139/setupjobs139.py start  --run setup.json                 (the first job's program)

setup.json is written by runfile139.py.

  start        checks every input by its sha256, and that the two folders of universes hold no other arrays but those that the setup file names as unread.
               Every other job waits for it and is not started if it fails. start.json holds the sizes for the main run
  flux         control 2. Every pilot job waits for it and is not started if it fails
  pilot-1      experiments 1 to 40 of the spread pilot on one node, and the same 40 again on a second node into pilot-copy/. Nothing reads the copy
               but the comparison (setup139.py repeat)
  pairs-1 to 5 the 16 noise-free half/quarter pairs of each of the five generators
  fits-1, 2    the twelve noise-free fits: fine, merged by 2, merged by 4, for four generators
  rfits-1, 2   the same three fits with the changed ratio files (rfiles139.py), for each generator with affected cells, up to one fifth (amendment 2).
               "for_r" of the setup file names these generators; ``submit`` compares it with the ratio files
  pilot-2 to 5 the other 160. They wait until pilot-1 has passed and every other job has ended, passed or not (amendment 1, clarification 1)

No job reads the data events for a comparison with a generator. A job that fails is not repeated by this program: it needs its own GO.

Before its first step each job asks ``gate``: is it the job of this name in jobs.tsv; is every input still the one that the first job read; are the
charges, running jobs included, under LIMIT; is none of its products there yet. pilot-2 to 5 also ask, each for itself, whether they fit (``estimate``).
If not, it starts nothing. Running jobs finish.

MEASURES: nothing by itself. CANNOT AUTHORIZE: a submission.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import cells139  # noqa: E402
import noatime139  # noqa: E402
import ratios139  # noqa: E402
import rfiles139  # noqa: E402
import rounds139 as rounds  # noqa: E402
import setup139  # noqa: E402

G5 = setup139.GENERATORS
PILOT_SEED, PILOT_N, LIMIT, MARGIN = 2150000, 200, 12.0, 1.15
LAST = [f"pilot-{k}" for k in range(2, PILOT_N // rounds.PER_JOB + 1)]
STEPS, THREADS, NODE_GB, SPARE = rounds.STEPS, rounds.THREADS, 512, 1.25
SCHEMA = "joint139-setup/1"


def ratio_name(g: str, kind: str = "F") -> str:
    return "J-mnvtune_v1" if g == "mnvtune_v1" else f"{kind}-{g}"


class Setup:
    def __init__(self, path: Path):
        self.path, self.c = Path(path), json.loads(Path(path).read_text())
        if self.c.get("schema") != SCHEMA:
            raise SystemExit(f"{path}: not a setup file")
        self.root = Path(self.c["root"])

    def ratio(self, name: str) -> str:
        return str(Path(self.c["ratios"]) / f"{name}-139.json")

    def common(self, program: str) -> list:
        c = self.c["inputs"]
        return [sys.executable, "-B", str(HERE / program), "--npz", c["npz"], "--bkg", c["bkg"], "--expect-bkg-sha256", c["bkg_sha256"], "--threads", str(THREADS)]

    def experiments(self, hyp: str, first: int, last: int, tag: str, out: str, *extra) -> dict:
        c = self.c["inputs"]
        return {"products": [f"{out}/{tag}_s{s}.npz" for s in range(first, last + 1)],
                "command": self.common("nullexp139.py") + ["--bank", c["bank"], "--detector-dir", c["detector_dir"], "--flux-weights", c["flux_weights"], "--hypothesis", self.ratio(hyp),
                                                           "--pseudo-seeds", f"{first}:{last}", "--tag", tag, "--out", str(self.root / out), *extra]}

    def slots(self) -> dict:
        """{name: ({the job it waits for: "afterok" or "afterany"}, [for each node, its steps])}, in the order of submission. A step makes the products it names."""
        c = self.c["inputs"]
        out = {"start": ({}, [[{"products": ["start.json"], "command": [sys.executable, "-B", str(HERE / "setupjobs139.py"), "start", "--run", str(self.path.resolve())]}]]),
               "flux": ({"start": "afterok"}, [[{"products": ["flux.json"], "command": [sys.executable, "-B", str(HERE / "setup139.py"), "flux", "--npz", c["npz"], "--bank", c["bank"], "--cells", self.c["cells"],
                                                                      "--flux-weights", c["flux_weights"], "--out", str(self.root / "flux.json")]}]])}
        n, each = rounds.PER_JOB, rounds.PER_JOB // STEPS
        pilot = {}
        for k in range(PILOT_N // n):
            first = PILOT_SEED + n * k
            node = lambda d: [self.experiments("J-mnvtune_v1", s, s + each - 1, "pilot", d) for s in range(first, first + n, each)]  # noqa: B023,E731
            pilot[f"pilot-{k + 1}"] = [node("pilot"), node("pilot-copy")] if k == 0 else [node("pilot")]
        out["pilot-1"] = ({"flux": "afterok"}, pilot["pilot-1"])
        steps = [self.experiments(ratio_name(g), s, s + 3, f"pair_{g}_{size}", f"pairs/{g}-{size}", "--development", size)
                 for i, g in enumerate(G5) for size in ("half", "quarter") for s in range(setup139.PAIR_SEED + 100 * i, setup139.PAIR_SEED + 100 * i + setup139.PAIRS, 4)]
        for k in range(0, len(steps), STEPS):
            out[f"pairs-{k // STEPS + 1}"] = ({"start": "afterok"}, [steps[k:k + STEPS]])
        fits = [f"{kind}-{g}" for g in G5[1:] for kind in ("F", "M2", "M4")]
        steps = [{"products": [f"fits/{f}.npz"], "command": self.common("fit139.py") + ["--ratio", self.ratio(f), "--out", str(self.root / "fits" / f"{f}.npz")]} for f in fits]
        for k in range(0, len(steps), 6):
            out[f"fits-{k // 6 + 1}"] = ({"start": "afterok"}, [steps[k:k + 6]])
        fits = [f"{kind}-{g}-for-r" for g in G5[1:] if g in self.c["for_r"] for kind in ("F", "M2", "M4")]
        steps = [{"products": [f"fits-for-r/{f}.npz"], "command": self.common("fit139.py") + ["--for-r", "--ratio", str(Path(self.c["ratios_for_r"]) / f"{f}-139.json"),
                                                                                              "--out", str(self.root / "fits-for-r" / f"{f}.npz")]} for f in fits]
        for k in range(0, len(steps), 6):
            out[f"rfits-{k // 6 + 1}"] = ({"start": "afterok"}, [steps[k:k + 6]])
        before = {"pilot-1": "afterok"} | {name: "afterany" for name in out if name not in ("start", "flux", "pilot-1")}
        return out | {name: (before, pilot[name]) for name in LAST}


def listed(setup: Setup) -> dict:
    """{name: job id} from jobs.tsv, which must be the declared list, each job with its own number."""
    rows = [ln.split("\t") for ln in (setup.root / "jobs.tsv").read_text().splitlines()]
    if [r[0] for r in rows] != list(setup.slots()) or len({r[1] for r in rows}) != len(rows):
        raise SystemExit("STOP jobs.tsv is not the declared list")
    return dict(rows)


def largest(setup: Setup) -> float:
    """The charge if every job before the last four pilot jobs starts early and runs up to its time limit; running jobs finish, so ``gate`` can't prevent it.
    The four then don't start. If they do, everything before them was under LIMIT, and they add their own time limits at most."""
    q = setup.c["queue"]
    node = rounds.seconds(q["limit"]) / 3600 * setup.c["queue_factor"][q["qos"]]
    return max(node * sum(len(nodes) for name, (_, nodes) in setup.slots().items() if name not in LAST), LIMIT + node * len(LAST))


def charged(setup: Setup, rows: dict) -> float:
    return sum(r["elapsed"] / 3600 * r["nodes"] * setup.c["queue_factor"][r["qos"]] for r in rows.values() if r["elapsed"])


def ended(row: dict) -> bool:
    return row["state"].split()[0] in rounds.OVER


def late(ids: dict, rows: dict, name: str) -> str:
    """What Slurm's records should say by now but don't, or ''. A last pilot job starts when all others have ended, so their ends and charges are due."""
    if set(rows) != set(ids.values()):
        return "Slurm's records don't have every job"
    if name in LAST:
        for n in ids:
            row = rows[ids[n]]
            if n not in LAST and not ended(row):
                return f"{n} has not ended"
            if ended(row) and (row["elapsed"] is None or row["elapsed"] and not row["nodes"]):
                return f"the charge of {n}, which has ended, is not known yet"
    return ""


def estimate(setup: Setup, ids: dict, rows: dict) -> str:
    """Why a last pilot job may not start, or ''. The charges of all jobs that have ended, and for each last pilot job that hasn't, MARGIN x pilot-1's charge per
    node, or its own charge so far if that is higher, must be at most LIMIT (amendment 1, clarification 1, section 3). The 1e-9 is for the rounding of the sum."""
    first = rows[ids["pilot-1"]]
    if first["state"].split()[0] != "COMPLETED" or not first["elapsed"]:
        return "pilot-1 has not passed"
    node = charged(setup, {"pilot-1": first}) / first["nodes"]
    todo = [charged(setup, {n: rows[ids[n]]}) for n in LAST if not ended(rows[ids[n]])]
    total = charged(setup, rows) - sum(todo) + sum(max(MARGIN * node, x) for x in todo)
    return f"{total:.3f} node-hours with the {len(todo)} pilot jobs still to do, the limit is {LIMIT}" if total > LIMIT + 1e-9 else ""


def gate(setup: Setup, name: str) -> str:
    """Why this job may start nothing, or ''."""
    ids = listed(setup)
    if ids[name] != os.environ.get("SLURM_JOB_ID"):
        return f"{name} is job {ids[name]} in the list, not this one"
    there = [f for steps in setup.slots()[name][1] for s in steps for f in s["products"] if os.path.lexists(setup.root / f)]
    if there:
        return f"{len(there)} products are there already: {', '.join(there[:3])}"
    if name != "start":
        seen = {p: r["seen"] for p, r in json.loads((setup.root / "start.json").read_text()).items()}
        bad = rounds.changed_files(setup.c["pinned"], seen)
        if bad:
            return f"{len(bad)} inputs are not the frozen ones: {', '.join(bad[:5])}"
    for wait in rounds.ASK:
        time.sleep(wait)
        rows = rounds.Slurm().jobs(list(ids.values()))
        why = late(ids, rows, name)
        if not why:
            break
    else:
        return f"{why}, after {sum(rounds.ASK)} seconds"
    spent = charged(setup, rows)
    if spent >= LIMIT:
        return f"{spent:.3f} node-hours are charged, the limit is {LIMIT}"
    return estimate(setup, ids, rows) if name in LAST else ""


def start(setup: Setup) -> int:
    """Every pinned file has its sha256, and the folders of universes hold exactly the arrays that are pinned or named as unread (the experiments take what is there); then start.json with each file's sha256, size and times."""
    pinned = setup.c["pinned"]
    known = {*pinned, *(p for g in setup.c["unread"] for p in g["files"])}
    for folder in setup.c["folders"]:
        have, want = {str(p) for p in Path(folder).iterdir() if p.suffix in (".npy", ".npz")}, {p for p in known if str(Path(p).parent) == folder}
        if have != want:
            print(f"STOP {folder}: {len(have - want)} arrays that are not in the list, {len(want - have)} missing: {', '.join(Path(p).name for p in sorted(have ^ want)[:5])}")
            return 5
    seen = {p: rounds.stat_of(p) for p in pinned if os.path.isfile(p)}         # before they are read
    bad = rounds.changed_files(pinned, {})
    if bad:
        print(f"STOP {len(bad)} of {len(pinned)} inputs have another sha256: {', '.join(bad[:5])}")
        return 5
    with open(setup.root / "start.json", "x") as f:
        json.dump({p: {"sha256": pinned[p], "bytes": s[0], "seen": s} for p, s in seen.items()}, f, indent=1)
    print(f"OK {len(pinned)} inputs")
    return 0


def slot(setup: Setup, name: str) -> int:
    """Run the steps of this job side by side; 0 only if every step ended with 0 and every product is there."""
    _, nodes = setup.slots()[name]
    hosts = subprocess.run(["scontrol", "show", "hostnames", os.environ["SLURM_JOB_NODELIST"]], capture_output=True, text=True, check=True).stdout.split()
    if len(hosts) != len(nodes) or len(set(hosts)) != len(hosts):
        raise SystemExit(f"{name}: {len(hosts)} nodes, {len(nodes)} needed")
    why = gate(setup, name)
    if why:
        print(f"STOP {name} starts nothing: {why}", flush=True)
        return 5
    for p in {Path(setup.root / f).parent for steps in nodes for s in steps for f in s["products"]}:
        p.mkdir(parents=True, exist_ok=True)
    running = [subprocess.Popen(["srun", "--exact", "-N1", "-n1", "-w", h, f"-c{THREADS}", f"--mem={setup.c['step_memory_gb']}G", *s["command"]]) for h, steps in zip(hosts, nodes) for s in steps]
    codes = [p.wait() for p in running]
    gone = [f for steps in nodes for s in steps for f in s["products"] if not (setup.root / f).exists()]
    print(f"{name}: {len(codes)} steps, {sum(c != 0 for c in codes)} failed; {len(gone)} products missing", flush=True)
    return 1 if any(codes) or gone else 0


def submit(setup: Setup, script: Path) -> int:
    """Each job once. The first goes in on hold with all others behind it, and is released when the list is whole and Slurm lists every job as
    it was meant."""
    ratios139.one_list([setup.ratio("J-mnvtune_v1"), *(setup.ratio(f"{kind}-{g}") for g in G5[1:] for kind in ("F", "M2", "M4"))], Path(setup.c["cells"]))
    need = {g: rfiles139.affected(g, Path(setup.c["ratios"]), Path(setup.c["cells"])) for g in G5[1:]}
    want = [g for g, n in need.items() if n["affected"] and not n["no_claim"]]
    if setup.c["for_r"] != want:
        raise SystemExit(f"the setup file repeats the fits for {setup.c['for_r']}, but the ratio files need it for {want}")
    for g in want:
        for kind in rfiles139.KINDS:
            name = f"{kind}-{g}"
            rfiles139.check(Path(setup.c["ratios_for_r"]) / f"{name}-for-r-139.json", Path(setup.ratio(name)), Path(setup.c["grids"]), need[g]["affected"], Path(setup.c["cells"]))
    rfiles139.same_lists(Path(setup.c["second_lists"]), Path(setup.c["ratios"]), Path(setup.c["cells"]))
    there = [f for _, nodes in setup.slots().values() for steps in nodes for s in steps for f in s["products"] if os.path.lexists(setup.root / f)]
    if there:
        raise SystemExit(f"{len(there)} products are there already: {', '.join(there[:3])}")
    setup.root.mkdir(parents=True, exist_ok=True)
    (setup.root / "logs").mkdir(exist_ok=True)
    q, ids, want, mine = setup.c["queue"], {}, {}, cells139.file_sha(setup.path)    # each job compares the setup file with it before it reads anything
    with open(setup.root / "jobs.tsv", "x") as f:
        for name, (needs, nodes) in setup.slots().items():
            cmd = ["sbatch", "--parsable", "--no-requeue", "-J", rounds.slurm_name("j139s", name), f"-N{len(nodes)}", "--exclusive", "-C", "cpu", "--licenses=scratch", "-A", q["account"], "-q", q["qos"], "-t", q["limit"],
                   "-o", str(setup.root / "logs" / "%x-%j.out")]
            kinds = {kind: ":".join(ids[n] for n, k in needs.items() if k == kind) for kind in needs.values()}
            cmd += [f"--dependency={','.join(f'{kind}:{jobs}' for kind, jobs in kinds.items())}", "--kill-on-invalid-dep=yes"] if needs else ["--hold"]
            p = subprocess.run(cmd + [str(script), name, str(setup.path.resolve()), mine], capture_output=True, text=True)
            job = p.stdout.strip().split(";")[0]
            if p.returncode or not job.isdigit() or job in want:
                print(f"STOP at {name}, {len(ids)} jobs submitted and all of them wait for a job on hold: {p.stderr.strip()[:300]}")
                return 6
            ids[name], want[job] = job, (rounds.slurm_name("j139s", name), len(nodes), q["limit"], {(kind, ids[n]) for n, kind in needs.items()})
            f.write(f"{name}\t{job}\n")
            f.flush()
            os.fsync(f.fileno())
    listed(setup)
    wrong = rounds.read_back(want, q)
    if wrong:
        print(f"STOP: {len(ids)} jobs submitted and all of them wait for a job on hold: {wrong}")
        return 6
    print(f"all {len(ids)} jobs are listed as they were meant", flush=True)        # this fails if the connection is gone, and then nothing is released
    p = subprocess.run(["scontrol", "release", ids["start"]], capture_output=True, text=True)
    if p.returncode:
        print(f"STOP: {len(ids)} jobs submitted, but the first is still on hold: {p.stderr.strip()[:300]}")
        return 6
    print(f"SUBMITTED {len(ids)} jobs, {min(ids.values())} to {max(ids.values())}")
    return 0


def gigabytes(text: str) -> float:
    m = re.fullmatch(r"([0-9.]+)([KMGT]?)", text)
    return float(m[1]) * {"": 1, "K": 1e3 * 1.024, "M": 1.024e3 ** 2, "G": 1.024e3 ** 3, "T": 1.024e3 ** 4}[m[2]] / 1e9 if m else 0.0


def report(setup: Setup) -> int:
    ids, slurm = listed(setup), rounds.Slurm()
    rows = slurm.jobs(list(ids.values()))
    unknown = [n for n, j in ids.items() if rounds.no_charge(rows.get(j))]
    rows = {j: {"state": "NO RECORD", "elapsed": None, "nodes": 0, "qos": ""} for j in ids.values()} | rows
    charge = charged(setup, rows)
    peak = {}
    for name, job in ids.items():
        got = [gigabytes(m) for j, m in slurm._rows("-j", job, "-o", "JobIDRaw,MaxRSS") if re.fullmatch(r"\d+\.\d+", j)]
        peak[name.split("-")[0]] = max([peak.get(name.split("-")[0], 0.0), *got])
        gone = [f for steps in setup.slots()[name][1] for s in steps for f in s["products"] if not (setup.root / f).exists()]
        print(f"{name}\t{job}\t{rows[job]['state']}\t{(rows[job]['elapsed'] or 0) * rows[job]['nodes'] / 3600:.3f} node-hours{' (not known yet)' if name in unknown else ''}\t{len(gone)} products missing")
    print(f"charged {charge:.3f} of {LIMIT} node-hours; {max(charge - LIMIT, 0):.3f} above the limit{rounds.missing(unknown)}")
    print("peak memory of a step, GB: " + ", ".join(f"{k} {v:.1f}" for k, v in peak.items()))
    print(f"eight steps with a 25% margin need {STEPS * SPARE * peak['pilot']:.0f} of {NODE_GB} GB")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0], allow_abbrev=False)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for cmd in ("plan", "largest", "submit", "slot", "report", "start"):
        p = sub.add_parser(cmd, allow_abbrev=False)
        p.add_argument("--run", type=Path, required=True)
        if cmd == "slot":
            p.add_argument("name")
        if cmd == "submit":
            p.add_argument("--script", type=Path, required=True)
    a = ap.parse_args(argv)
    setup = Setup(a.run)
    if a.cmd == "plan":
        for name, (needs, nodes) in setup.slots().items():
            print(f"{name}\t{len(nodes)} node{'s' * (len(nodes) > 1)}\t{sum(map(len, nodes))} steps\t{sum(len(s['products']) for steps in nodes for s in steps)} products\tafter {', '.join(needs) or 'the release'}")
        return 0
    if a.cmd == "largest":
        top = largest(setup)
        print(f"largest possible charge: {top:.1f} node-hours, {max(top - LIMIT, 0):.1f} above the limit of {LIMIT:.0f} (every job before the last {len(LAST)} pilot jobs runs up to its time limit)")
        return 0
    if a.cmd == "start":
        return start(setup)
    return submit(setup, a.script) if a.cmd == "submit" else report(setup) if a.cmd == "report" else slot(setup, a.name)


if __name__ == "__main__":
    noatime139.install()                                                       # before any file is read
    raise SystemExit(main())
