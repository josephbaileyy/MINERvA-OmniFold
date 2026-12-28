#!/usr/bin/env python3
"""A very small Slurm for test_truew139.py. Its name decides which command it is; the jobs lie in $T/jobs.json, every call in $T/calls.

It knows holds, afterok and --kill-on-invalid-dep, as Slurm does: a job whose afterok can't be fulfilled any more is cancelled if it asked for that, and
otherwise waits forever (DependencyNeverSatisfied). ``run_queue`` runs what may run, one job after the other."""
import json
import os
import re
import subprocess
import sys
from pathlib import Path

T = Path(os.environ.get("T", "."))   # the test sets it for its own calls
OPEN = ("PENDING", "RUNNING")


def jobs():
    p = T / "jobs.json"
    return json.loads(p.read_text()) if p.exists() else {}


def save(j):
    (T / "jobs.json").write_text(json.dumps(j, indent=1))


def main():
    me, a, j = Path(sys.argv[0]).name, sys.argv[1:], jobs()
    with (T / "calls").open("a") as f:
        f.write(" ".join([me, *a]) + "\n")
    fail = os.environ.get("FAIL", "")
    if me == "sbatch":
        name = a[a.index("-J") + 1]
        if fail == f"sbatch {name}":
            return 1
        dep = next((x.split("=", 1)[1] for x in a if x.startswith("--dependency=")), "")
        i = str(700 + len(j) + 1)
        j[i] = {"name": name, "state": "PENDING", "held": "--hold" in a, "dep": dep, "kill": "--kill-on-invalid-dep=yes" in a, "limit": a[a.index("-t") + 1],
                "account": a[a.index("-A") + 1], "argv": a[a.index("-e") + 2:], "out": a[a.index("-o") + 1].replace("%j", i), "err": a[a.index("-e") + 1].replace("%j", i)}
        save(j)
        print("nonsense" if fail == f"number {name}" else i)
    elif me == "scontrol" and a[0] == "release":
        if fail == f"release {j[a[1]]['name']}":
            return 1
        j[a[1]]["held"] = False
        save(j)
    elif me == "scontrol":
        x = j[a[2]]
        if fail == f"account {x['name']}":
            x["account"] = "m3246"
        reason = "Dependency" if x["name"].endswith("splits") else "JobHeldUser" if x["held"] else "None"   # Slurm may show either for a held job that waits
        print(f"JobId={a[2]} JobName={x['name']}\n   UserId=josephrb(1) Priority={0 if x['held'] else 5} Account={x['account']} QOS=regular_1\n"
              f"   JobState={x['state']} Reason={reason} Dependency={x['dep'] or '(null)'}\n   TimeLimit={x['limit']} NumNodes=1-1 NumCPUs=256")
    elif me == "squeue" and "%E" in a:
        x = j[a[a.index("-j") + 1]]
        print("" if fail == f"dep {x['name']}" else x["dep"] + "(unfulfilled)" if x["dep"] else "(null)")
    elif me == "squeue":
        print(os.environ.get("SQ", ""), end="")
        print("".join(f"{i} {x['name']} {x['state']}\n" for i, x in j.items() if x["state"] in OPEN), end="")
    elif me == "scancel":
        names = [a[k + 1] for k, x in enumerate(a) if x == "-n"]
        for i, x in j.items():
            if x["state"] in OPEN and (i in a or x["name"] in names):
                x["state"] = "CANCELLED"
        save(j)
    elif me == "sacct":
        print(os.environ.get("SA", ""), end="")
        print("".join(f"{i}|{x['name']}|{x['state']}\n" for i, x in j.items()), end="")
    return 0


def run_queue(env):
    """Until nothing moves: cancel or run each job that is neither held nor waiting."""
    moved = True
    while moved:
        moved, j = False, jobs()
        for i, x in j.items():
            if x["state"] != "PENDING" or x["held"]:
                continue
            m = re.fullmatch(r"afterok:(\d+)", x["dep"])
            before = j[m[1]]["state"] if m else "COMPLETED"
            if before in OPEN:
                continue
            if before != "COMPLETED":
                if x["kill"]:
                    x["state"], moved = "CANCELLED", True
                continue
            with open(x["out"], "w") as o, open(x["err"], "w") as e:
                r = subprocess.run(["bash", *x["argv"]], stdout=o, stderr=e, env={**env, "SLURM_JOB_ID": i}, timeout=300)
            x["state"], moved = "COMPLETED" if r.returncode == 0 else "FAILED", True
            break
        save(j)
    return {x["name"]: x["state"] for x in jobs().values()}


if __name__ == "__main__":
    sys.exit(main())
