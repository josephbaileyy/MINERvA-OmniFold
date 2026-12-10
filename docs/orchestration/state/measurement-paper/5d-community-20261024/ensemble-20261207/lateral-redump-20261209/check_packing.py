"""The packing check of a §8 lateral re-dump fetch (the director, 2026-12-10): the steps of one wave start together.

Run 2's main pass (job 62951480) ran its steps one after another: each step took the job's four GPUs (sacct AllocTRES
gres/gpu=4), so srun held the next step until the previous one ended (pilot-c's smoke 62927881 had the same defect;
its check_packing.py is the model for this one). run_latredump.py's GPU steps now carry --gres=none. This check reads
a fetch's sacct block and the table, and in every §8 job (JobName enslat_dump, enslat_main or enslat_repeat):

* no numbered step's AllocTRES names a GPU (gres/gpu);
* the steps are grouped as run_latredump.py launches them: the table's endpoints in order, LANES at a time, as the
  dump steps (enslat_dump), the kinematics-table steps ``table-<endpoint>`` and then the member steps (enslat_main),
  or the member steps (enslat_repeat);
* a wave is either absent or complete. A wave with only some of its steps is a FAIL, except in a live job when every
  step it has is at most TOL_S seconds old (ElapsedRaw): waves() starts its lanes one after another, so a fetch can
  land between them; that wave is reported as starting and checks nothing. A wave no step of which exists is
  reported as not reached in a live job, and is a FAIL in any job that has ended (COMPLETED, FAILED, CANCELLED,
  TIMEOUT, ...: Copilot's read, 2026-12-10, MAJOR 2), so a failed or cancelled pass never prints PACKING PASS;
* the Start times of one complete wave's steps lie within TOL_S seconds of one another.

    python3 -I -B check_packing.py FETCH_S_OUT TABLE.json

Prints a line per job and wave, then PACKING PASS or PACKING FAIL. Exit 0 on PASS, 1 on FAIL, 2 on an unreadable input
or when no wave could be checked (fail closed: an empty sacct block never passes).
"""
import json
import re
import sys
from datetime import datetime
from pathlib import Path

TOL_S = 5
LANES = 4                                   # run_latredump.LANES (the test binds the two)
JOBS = {"enslat_dump": ("",), "enslat_main": ("table-", ""), "enslat_repeat": ("",)}
PENDING = ("PENDING",)
#: states of a job whose next wave may still begin
LIVE = ("RUNNING", "COMPLETING", "CONFIGURING", "SUSPENDED", "REQUEUED", "RESIZING")


class Unreadable(Exception):
    pass


def sacct_rows(text):
    m = re.search(r"^== sacct [^\n]*\n(JobID\|[^\n]*)\n(.*?)(?=^== |\Z)", text, re.S | re.M)
    if not m:
        raise Unreadable("no '== sacct' block with a JobID| header")
    head = m[1].split("|")
    for col in ("JobID", "JobName", "State", "Start", "AllocTRES"):
        if col not in head:
            raise Unreadable(f"the sacct header has no {col} column")
    rows = []
    for line in m[2].splitlines():
        if not line.strip():
            continue
        cells = line.split("|")
        if len(cells) != len(head):
            raise Unreadable(f"a sacct row has {len(cells)} cells, the header {len(head)}: {line}")
        rows.append(dict(zip(head, cells)))
    if not rows:
        raise Unreadable("the sacct block has no rows")
    return rows


def young(row):
    """A step at most TOL_S seconds old by its ElapsedRaw; a missing or unreadable value is never young."""
    try:
        return 0 <= int(row.get("ElapsedRaw", "")) <= TOL_S
    except ValueError:
        return False


def endpoints(table):
    names = [e["endpoint"] for e in json.loads(Path(table).read_text())["endpoints"]]
    if not names or len(set(names)) != len(names):
        raise Unreadable("the table names no endpoint, or one twice")
    return names


def check(text, names):
    rows = sacct_rows(text)
    jobs = {r["JobID"]: r for r in rows if re.fullmatch(r"\d+", r["JobID"]) and r["JobName"] in JOBS}
    lines, ok, checked = [], True, 0
    if not jobs:
        return False, ["FAIL: no §8 job (enslat_dump, enslat_main, enslat_repeat) in the sacct block"], 0
    for job, row in sorted(jobs.items()):
        name, state = row["JobName"], row["State"].split()[0] if row["State"].split() else ""
        steps = {}
        for r in rows:
            if re.fullmatch(rf"{job}\.\d+", r["JobID"]):
                if r["JobName"] in steps:
                    raise Unreadable(f"{name} has two steps named {r['JobName']}")
                steps[r["JobName"]] = r
        if state in PENDING:
            lines.append(f"--   {name} {job}: {state}, no step yet")
            continue
        for r in steps.values():
            if "gres/gpu" in r["AllocTRES"]:
                ok = False
                lines.append(f"FAIL {name} step {r['JobID']} ({r['JobName']}) holds GPUs: {r['AllocTRES']}")
        expected = {f"{p}{e}" for p in JOBS[name] for e in names}
        for extra in sorted(set(steps) - expected):
            ok = False
            lines.append(f"FAIL {name}: step {steps[extra]['JobID']} ({extra}) is no step of this pass")
        for prefix in JOBS[name]:
            for w, i in enumerate(range(0, len(names), LANES), 1):
                members = [f"{prefix}{e}" for e in names[i:i + LANES]]
                label = f"{name} {'table ' if prefix else ''}wave {w}"
                present = [m for m in members if m in steps]
                if not present:
                    if state not in LIVE:
                        ok = False
                        lines.append(f"FAIL {label}: no step in a job that ended {state}")
                    else:
                        lines.append(f"--   {label}: not reached ({state})")
                    continue
                if len(present) != len(members):
                    if state in LIVE and all(young(steps[m]) for m in present):
                        lines.append(f"--   {label}: starting ({', '.join(present)} of {', '.join(members)}, "
                                     f"each <= {TOL_S} s old)")
                        continue
                    ok = False
                    lines.append(f"FAIL {label}: only {', '.join(present)} of {', '.join(members)} started")
                    continue
                try:
                    starts = {m: datetime.fromisoformat(steps[m]["Start"]) for m in members}
                except ValueError:
                    ok = False
                    lines.append(f"FAIL {label}: a step never started ({', '.join(steps[m]['Start'] for m in members)})")
                    continue
                spread = (max(starts.values()) - min(starts.values())).total_seconds()
                good = spread <= TOL_S
                ok &= good
                checked += 1
                lines.append(f"{'ok  ' if good else 'FAIL'} {label}: starts spread {spread:.0f} s (tolerance {TOL_S} s): "
                             + ", ".join(f"{m} {steps[m]['Start']}" for m in members))
    return ok, lines, checked


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 2:
        print("usage: check_packing.py FETCH_S_OUT TABLE.json", file=sys.stderr)
        return 2
    try:
        ok, lines, checked = check(Path(argv[0]).read_text(), endpoints(argv[1]))
    except (Unreadable, OSError, ValueError, KeyError) as exc:
        print(f"UNREADABLE: {exc}")
        return 2
    print("\n".join(lines))
    if ok and not checked:
        print("PACKING NOT CHECKED: no complete wave in the fetch")
        return 2
    print(f"PACKING {'PASS' if ok else 'FAIL'}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
