"""The post-run packing check of a pilot-c fetch (the director, 2026-12-09): the steps of one wave start together.

The smoke of 2026-12-09 (job 62927881) ran its wave-2 steps one after another: each step took the job's four GPUs
(sacct AllocTRES gres/gpu=4), so srun held the next step until the previous one ended. run_pilot_c.py's steps carry
--gres=none; this check reads the fetch's sacct block and passes only if, in every pass job (JobName ending _main or
_repeat):

* every scheduled attempt of the tables (deferred ones excepted) is a step of that job, named by its attempt;
* the Start times of one wave's steps lie within TOL_S seconds of one another;
* no numbered step's AllocTRES names a GPU (gres/gpu).

    python3 -I -B check_packing.py FETCH_S_OUT TABLE.json [TABLE.json ...]

Prints a line per job and wave, then PACKING PASS or PACKING FAIL. Exit 0 on PASS, 1 on FAIL, 2 on an unreadable input.
"""
import json
import re
import sys
from datetime import datetime
from pathlib import Path

TOL_S = 5
PASS_JOB = re.compile(r".+_(main|repeat)$")


class Unreadable(Exception):
    pass


def sacct_rows(text):
    m = re.search(r"^== sacct [^\n]*\n(JobID\|[^\n]*)\n(.*?)(?=^== |\Z)", text, re.S | re.M)
    if not m:
        raise Unreadable("no '== sacct' block with a JobID| header")
    head = m[1].split("|")
    for col in ("JobID", "JobName", "Start", "AllocTRES"):
        if col not in head:
            raise Unreadable(f"the sacct header has no {col} column")
    rows = [dict(zip(head, line.split("|"))) for line in m[2].splitlines() if line.strip()]
    if not rows:
        raise Unreadable("the sacct block has no rows")
    return rows


def waves(tables):
    out = {}
    for path in tables:
        doc = json.loads(Path(path).read_text())
        for a in doc["attempts"]:
            if a.get("deferred"):
                continue
            if a["attempt"] in out:
                raise Unreadable(f"attempt {a['attempt']} occurs twice across the tables")
            out[a["attempt"]] = a["wave"]
    if not out:
        raise Unreadable("the tables schedule no attempt")
    return out


def check(text, tables):
    rows, wave_of = sacct_rows(text), waves(tables)
    jobs = {r["JobID"]: r["JobName"] for r in rows if re.fullmatch(r"\d+", r["JobID"]) and PASS_JOB.fullmatch(r["JobName"])}
    lines, ok = [], bool(jobs)
    if not jobs:
        lines.append("FAIL: no pass job (JobName *_main or *_repeat) in the sacct block")
    for job, name in sorted(jobs.items()):
        steps = {r["JobName"]: r for r in rows if re.fullmatch(rf"{job}\.\d+", r["JobID"])}
        for r in steps.values():
            if "gres/gpu" in r["AllocTRES"]:
                ok = False
                lines.append(f"FAIL {name} step {r['JobID']} ({r['JobName']}) holds GPUs: {r['AllocTRES']}")
        for w in sorted(set(wave_of.values())):
            members = sorted(a for a, v in wave_of.items() if v == w)
            missing = [a for a in members if a not in steps]
            if missing:
                ok = False
                lines.append(f"FAIL {name} wave {w}: no step for {', '.join(missing)}")
                continue
            try:
                starts = {a: datetime.fromisoformat(steps[a]["Start"]) for a in members}
            except ValueError:
                ok = False
                lines.append(f"FAIL {name} wave {w}: a step never started ({', '.join(steps[a]['Start'] for a in members)})")
                continue
            spread = (max(starts.values()) - min(starts.values())).total_seconds()
            good = spread <= TOL_S
            ok &= good
            lines.append(f"{'ok  ' if good else 'FAIL'} {name} wave {w}: starts spread {spread:.0f} s (tolerance {TOL_S} s): "
                         + ", ".join(f"{a} {steps[a]['Start']}" for a in members))
    lines.append(f"PACKING {'PASS' if ok else 'FAIL'}")
    return ok, lines


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) < 2:
        print("usage: check_packing.py FETCH_S_OUT TABLE.json [TABLE.json ...]", file=sys.stderr)
        return 2
    try:
        ok, lines = check(Path(argv[0]).read_text(), argv[1:])
    except (Unreadable, OSError, ValueError, KeyError) as exc:
        print(f"UNREADABLE: {exc}")
        return 2
    print("\n".join(lines))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
