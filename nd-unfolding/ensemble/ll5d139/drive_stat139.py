#!/usr/bin/env python3
"""One node's share of the new statistical replicas (stat139.py): up to eight calls side by side, each with several replicas. Started by job_stat139.sh only.

    drive_stat139.py --step trial|all|again --part K --pw PW --wrapper W --producer P --table F:SHA --list F:SHA --main MAIN_FOLDER [--only NAME,NAME]
    drive_stat139.py trial-ok --pw PW --table-sha SHA --list-sha SHA          (on the login node, before `all`)

    trial   hashes the three input folders once into PW/first (drive139's own first pass), then the list's trial: the two control calls and six others
    all     task K of the list. Needs PW/stat/trial-0, with all eight calls good, and no call slower than SLOWEST seconds per replica
    again   the calls named in --only: each must have passed every check and then ended with an exit code, and it runs again once

All of a node's calls start together, so a call that fails doesn't stop another. A call counts only if class_stat139.check_call passes on this node, which
compares the controls with the main run's replicas. No value of a product is computed or printed.

Exit: 0 PASS, 1 FAIL, 2 refused before anything ran.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))
import class139 as c139  # noqa: E402
import class_stat139 as cs  # noqa: E402
import drive139 as d139  # noqa: E402
import ens_capture as cap  # noqa: E402
import ensemble_common as ec  # noqa: E402
import run_pilot as rp  # noqa: E402
import stat139  # noqa: E402
import table139 as t139  # noqa: E402

SLOWEST = 1150.0       # seconds per replica, of the trial's slowest call: ten take 11,500 s then, and a task ends at 12,600 s
FILES_PER_CALL, FILES_BASE = 12, 6
PROGRAM = "nd-unfolding/ensemble/ll5d139/stat139.py"
need = t139.need


def command(a, t: dict, s: dict, c: dict, census: dict, out: Path) -> list[str]:
    """The call's command: table139's own, with stat139.py in front of ``run``."""
    cmd = t139.member_cmd(stat139.table_for(t, s), stat139.as_member(c), a.wrapper, a.producer, a.list[0].parent, census, out)
    need(cmd[1] == "run", "the member's command has another form")
    return [str(a.wrapper / PROGRAM), "--base-roster", str(a.table[0].parent / stat139.ROSTER), "--expect-base-roster-sha256", t["roster_sha256"], *cmd[1:]]


def work(a, t: dict, s: dict, root: Path, calls: list[dict], census: dict) -> tuple[dict, bool]:
    cmds = {c["name"]: command(a, t, s, c, census, root / c["name"]) for c in calls}
    d139.no_blinded(cmds, [*d139.reads_of(t["world"]), str(a.main)], t["fence"], a.wrapper)
    need(len(calls) <= stat139.LANES, "more calls than a node takes")
    (root / "logs").mkdir()
    rows, running = {}, []
    for c in calls:
        n = c["name"]
        proc, argv, files = rp.launch(cmds[n], root / "logs" / n, a.srun, a.python, n)
        rows[n] = {"argv": argv, "replicas": len(c["items"]), "start_utc": d139.now()}
        running.append((c, proc, files, time.monotonic()))
    while running:
        for x in [x for x in running if x[1].poll() is not None]:
            running.remove(x)
            c, proc, files, start = x
            for fh in files:
                fh.close()
            row, rc = rows[c["name"]], proc.returncode
            row.update(rc=rc, seconds=round(time.monotonic() - start, 1), end_utc=d139.now())
            try:
                got = cs.check_call(root / c["name"], c, t, s, a.table[1], a.main)
                row.update(products=got["products"], unions=got["unions"], verdict="PASS" if rc == 0 else "FAIL")
                if rc:
                    row.update(why=f"rc {rc} after a call that passed every check", may_run_again=True)
            except d139.STOPS as exc:
                row.update(verdict="FAIL", why=f"{type(exc).__name__}: {exc}"[:500], may_run_again=False)
            print(f"{d139.now()} {c['name']} {row['verdict']} {row['seconds']} s", flush=True)
        time.sleep(a.poll)
    return rows, all(r["verdict"] == "PASS" for r in rows.values())


def finish(root: Path, rec: dict, ok: bool) -> int:
    """The folder's record, with its number of files: more than the cap is a FAIL."""
    rec["files"] = sum(1 for _ in root.rglob("*"))
    rec["files_cap"] = FILES_BASE + sum(2 * r["replicas"] + FILES_PER_CALL for r in rec["members"].values())
    if rec["files"] > rec["files_cap"]:
        rec["why"], ok = f"{rec['files']} files and folders, over the cap of {rec['files_cap']}", False
    rec.update(verdict="PASS" if ok else "FAIL", end_utc=d139.now())
    d139.rll.write_json_x(root / "launch-run.json", rec)
    print(json.dumps({"drive_stat139": rec["verdict"], "pass": rec["pass"], "index": rec["index"], "files": rec["files"]}), flush=True)
    return 0 if ok else 1


def again(a, s: dict) -> list[dict]:
    names, earlier = a.only.split(","), {}
    for root in [a.pw / "stat" / "trial-0", *(a.pw / "stat" / f"all-{k}" for k in range(len(s["tasks"])))]:
        if (root / "launch-run.json").exists():
            earlier.update(json.loads((root / "launch-run.json").read_text())["members"])
    calls = {c["name"]: c for x in (s["trial"], *s["tasks"]) for c in x}
    for n in names:
        need(n in calls and earlier.get(n, {}).get("may_run_again") is True, f"{n} may not run again")
    need(len(set(names)) == len(names), "a call is named twice")
    return [calls[n] for n in names]


def trial_ok(pw: Path, t_sha: str, s_sha: str) -> float:
    """The seconds per replica of the trial's slowest call, if all eight are good and a full call fits into a task."""
    f = pw / "stat" / "trial-0" / "launch-run.json"
    rec = json.loads(f.read_text()) if f.is_file() else {}
    rows = list((rec.get("members") or {}).values())
    good = [x["verdict"] == "PASS" or x.get("may_run_again") is True for x in rows]
    need((rec.get("list_sha256"), rec.get("table_sha256"), len(good), all(good)) == (s_sha, t_sha, stat139.LANES, True),
         "the trial of this folder is not good, or had another list or table")
    slow = max(x["seconds"] / x["replicas"] for x in rows)
    need(slow <= SLOWEST, f"the slowest call took {slow:.0f} s per replica, more than {SLOWEST:.0f}: a task would pass its time limit. Stop and ask the director")
    return slow


def run(a, t: dict, s: dict, dep: dict) -> int:
    need((a.main / "first" / "launch-run.json").is_file() and a.main.resolve() != a.pw.resolve(), "--main is not the main run's folder")
    need(0 <= a.index < (len(s["tasks"]) if a.step == "all" else 1), f"{a.step} has no part {a.index}")
    if a.step == "trial":
        rc = d139.first(a, t, dep)
        if rc:
            return rc
    else:
        trial_ok(a.pw, a.table[1], a.list[1])
    calls = again(a, s) if a.step == "again" else cs.calls_of(s, a.step, a.index)
    census = d139.census_of(a.pw)
    root = a.pw / "stat" / f"{a.step}-{a.index}"
    root.mkdir(parents=True)                                       # fails if this part has been started before
    rec = d139.base(a, f"stat-{a.step}", table_sha256=a.table[1], list_sha256=a.list[1], deploy=dep, census=census, main_run=a.main.name)
    rec["members"], ok = work(a, t, s, root, calls, census)
    return finish(root, rec, ok)


def parse(argv) -> argparse.Namespace:
    p = argparse.ArgumentParser(allow_abbrev=False)
    p.add_argument("--step", choices=("trial", "all", "again"), required=True)
    p.add_argument("--part", dest="index", type=int, required=True)
    for k in ("pw", "wrapper", "producer", "main"):
        p.add_argument(f"--{k}", type=Path, required=True)
    for k in ("table", "list"):
        p.add_argument(f"--{k}", type=d139.named, required=True)
    p.add_argument("--only")
    a = p.parse_args(argv)
    a.srun, a.python, a.poll = rp.SRUN, sys.executable, 1.0
    if (a.step == "again") != bool(a.only):
        p.error("again, and only again, takes --only")
    return a


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] == ["trial-ok"]:
        p = argparse.ArgumentParser(allow_abbrev=False)
        p.add_argument("--pw", type=Path, required=True)
        for k in ("--table-sha", "--list-sha"):
            p.add_argument(k, required=True)
        b = p.parse_args(argv[1:])
        try:
            print(f"the trial is good; its slowest call took {trial_ok(b.pw, b.table_sha, b.list_sha):.0f} s per replica, the limit is {SLOWEST:.0f}")
            return 0
        except d139.STOPS as exc:
            print(f"STOP {type(exc).__name__}: {exc}")
            return 2
    a = parse(argv)
    try:
        need(cap.DRY_RUN_ENV not in os.environ, f"{cap.DRY_RUN_ENV} is set")
        need(cap.debug_pw(a.pw) is None, "this is a debug folder")
        d139.this_node()
        os.chdir(a.wrapper)                                       # the calls name the repository's files relative to it
        t = c139.load_table(*a.table)
        s = stat139.read_list(*a.list, t, a.table[1])
        for d, want in ((a.table[0].parent, t["roster_sha256"]), (a.list[0].parent, s["roster_sha256"])):
            need(ec.sha256_file(d / stat139.ROSTER) == want, "a roster is not its table's")
        return run(a, t, s, d139.deploy(a))
    except d139.STOPS as exc:
        print(json.dumps({"drive_stat139": "STOP", "step": a.step, "part": a.index, "refused": f"{type(exc).__name__}: {exc}"[:2000]}), flush=True)
        return 2


if __name__ == "__main__":
    sys.exit(main())
