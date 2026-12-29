#!/usr/bin/env python3
"""One node's share of LL5D-139's repeated blocks (own139.py), eight runs side by side. Started by job_own139.sh only.

    drive_own139.py --step trial|all|again --part K --pw PW --wrapper W --producer P --table F:SHA --own F:SHA --main MAIN_FOLDER --last-start SECONDS
                    [--only NAME,NAME]
    drive_own139.py trial-ok --pw PW --table-sha SHA --own-sha SHA          (on the login node, before `all`)

    trial   hashes the three input folders once into PW/first (drive139's own first pass), then class_own139.TRIAL's eight runs
    all     part K of the other 342 runs, in PW/own/all-K. Needs PW/own/trial-0, with all eight runs' files good and a mean time of MEAN_MAX at most
    again   the runs named in --only: each must have failed before with nothing but the crash at Python's end (KNOWN_ISSUES 132), and once at most

As soon as one run ends, the next one starts, as in ens-build's fv_batch.py. fv_batch.py itself can't be used: it hands copies of the inputs to the runs,
and LL5D's weights are pinned by their path. Everything else is drive139's: the checks of the two checkouts, the fence of protected paths, the member's
command, the record. A run counts only if class_own139.check_run passes on this node, which compares it with the main run's block.

A run that ended with an exit code but whose files pass every check may run again, once, by a call of its own; the others go on. After any other failure
nothing new starts on this node. Nothing starts after --last-start seconds. No value of a product is computed or printed.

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
import class_own139 as co  # noqa: E402
import drive139 as d139  # noqa: E402
import ens_capture as cap  # noqa: E402
import ensemble_common as ec  # noqa: E402
import own139  # noqa: E402
import run_pilot as rp  # noqa: E402
import table139 as t139  # noqa: E402

LANES, POLL = 8, 1.0
MEAN_MAX = 1100.0      # seconds per run: a part's 86 runs are 11 rounds of 8. At 1,100 s the last round starts at 11,000 s (last start 11,200 s, limit 12,600 s)
OWN = "nd-unfolding/ensemble/ll5d139/own139.py"
need = own139.need


def command(a, t: dict, own: dict, m: dict, census: dict, out: Path) -> list[str]:
    """The member's own command, with own139.py in front of ``run``."""
    cmd = t139.member_cmd(t, m, a.wrapper, a.producer, a.table[0].parent, census, out)
    need(cmd[1] == "run", "the member's command has another form")
    return [str(a.wrapper / OWN), "--own", str(a.own[0]), "--expect-own-sha256", a.own[1], "--map", own["map"]["path"], *cmd[1:]]


def judge(a, t: dict, own: dict, m: dict, out: Path, rc: int) -> dict:
    n = m["name"]
    try:
        got = co.check_run(out, m, t, own, a.own[1], co.original(a.main, t, a.table[1], n)[0])
    except d139.STOPS as exc:
        return {"verdict": "FAIL", "why": f"{type(exc).__name__}: {exc}"[:500], "may_run_again": False}
    keep = {k: got[k] for k in ("product_sha256", "union_sha256", "kind")}
    return {**keep, "verdict": "PASS"} if rc == 0 else {**keep, "verdict": "FAIL", "why": f"rc {rc} after a run that passed every check", "may_run_again": True}


def work(a, t: dict, own: dict, root: Path, names: list[str], census: dict) -> tuple[dict, bool]:
    members = co.wanted(t, own)
    cmds = {n: command(a, t, own, members[n], census, root / n) for n in names}
    d139.no_blinded(cmds, [*d139.reads_of(t["world"]), own["map"]["path"], str(a.main)], t["fence"], a.wrapper)
    (root / "logs").mkdir()
    t0, waiting, active, rows, stopped = time.monotonic(), list(names), [], {}, False
    while waiting or active:
        while waiting and len(active) < LANES:
            n = waiting.pop(0)
            if stopped or time.monotonic() - t0 > a.last_start:
                rows[n] = {"verdict": "FAIL", "why": "not started: " + ("another run failed" if stopped else "no time left"), "may_run_again": False}
                continue
            proc, argv, files = rp.launch(cmds[n], root / "logs" / n, a.srun, a.python, n)
            rows[n] = {"argv": argv, "start_utc": d139.now()}
            active.append((n, proc, files, time.monotonic()))
        for x in [x for x in active if x[1].poll() is not None]:
            active.remove(x)
            n, proc, files, start = x
            for fh in files:
                fh.close()
            rows[n].update(rc=proc.returncode, seconds=round(time.monotonic() - start, 1), end_utc=d139.now())
            rows[n].update(judge(a, t, own, members[n], root / n, proc.returncode))
            stopped |= rows[n]["verdict"] != "PASS" and not rows[n]["may_run_again"]
            print(f"{d139.now()} {n} {rows[n]['verdict']} {rows[n]['seconds']} s", flush=True)
        time.sleep(a.poll)
    return rows, all(r["verdict"] == "PASS" for r in rows.values())


def again(a, t: dict, own: dict) -> list[str]:
    """The runs of --only, each with one earlier try that may be repeated."""
    names, earlier = a.only.split(","), {}
    for root in [a.pw / "own" / "trial-0", *(a.pw / "own" / f"all-{k}" for k in range(co.PARTS))]:
        if (root / "launch-run.json").exists():
            earlier.update(json.loads((root / "launch-run.json").read_text())["members"])
    for n in names:
        need(n in co.wanted(t, own) and earlier.get(n, {}).get("may_run_again") is True, f"{n} may not run again")
    need(len(set(names)) == len(names), "a run is named twice")
    return names


def trial_ok(pw: Path, t_sha: str, own_sha: str) -> float:
    """The mean time of the trial's eight runs, if all their files are good and the rest fits into its time limit."""
    f = pw / "own" / "trial-0" / "launch-run.json"
    rec = json.loads(f.read_text()) if f.is_file() else {}
    rows = list((rec.get("members") or {}).values())
    good = [x["verdict"] == "PASS" or x.get("may_run_again") is True for x in rows]
    need((rec.get("own_sha256"), rec.get("table_sha256"), len(good), all(good)) == (own_sha, t_sha, len(co.TRIAL), True),
         "the trial of this folder is not good, or had another list or table")
    mean = sum(x["seconds"] for x in rows) / len(rows)
    need(mean <= MEAN_MAX, f"a run took {mean:.0f} s on average, more than {MEAN_MAX:.0f}: the rest would pass the 15 node-hours. Stop and ask the director")
    return mean


def run(a, t: dict, own: dict, dep: dict) -> int:
    need((a.main / "first" / "launch-run.json").is_file() and a.main.resolve() != a.pw.resolve(), "--main is not the main run's folder")
    if a.step == "trial":
        rc = d139.first(a, t, dep)
        if rc:
            return rc
    else:
        trial_ok(a.pw, a.table[1], a.own[1])
    names = again(a, t, own) if a.step == "again" else co.share(t, own, a.step, a.index)
    census = d139.census_of(a.pw)
    root = a.pw / "own" / f"{a.step}-{a.index}"
    root.mkdir(parents=True)                                       # fails if this part has been started before
    rec = d139.base(a, f"own-{a.step}", table_sha256=a.table[1], own_sha256=a.own[1], deploy=dep, census=census, main_run=a.main.name)
    rec["members"], ok = work(a, t, own, root, names, census)
    return d139.finish(root, rec, ok)


def parse(argv) -> argparse.Namespace:
    p = argparse.ArgumentParser(allow_abbrev=False)
    p.add_argument("--step", choices=("trial", "all", "again"), required=True)
    p.add_argument("--part", dest="index", type=int, required=True)
    for k in ("pw", "wrapper", "producer", "main"):
        p.add_argument(f"--{k}", type=Path, required=True)
    for k in ("table", "own"):
        p.add_argument(f"--{k}", type=d139.named, required=True)
    p.add_argument("--last-start", type=float, required=True)
    p.add_argument("--only")
    a = p.parse_args(argv)
    a.srun, a.python, a.poll = rp.SRUN, sys.executable, POLL
    if not 0 <= a.index < (co.PARTS if a.step == "all" else 1) or (a.step == "again") != bool(a.only):
        p.error("trial and again have part 0 only, all has parts 0 to 3, and only again takes --only")
    return a


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] == ["trial-ok"]:
        p = argparse.ArgumentParser(allow_abbrev=False)
        p.add_argument("--pw", type=Path, required=True)
        for k in ("--table-sha", "--own-sha"):
            p.add_argument(k, required=True)
        b = p.parse_args(argv[1:])
        try:
            print(f"the trial is good; a run took {trial_ok(b.pw, b.table_sha, b.own_sha):.0f} s on average, the limit is {MEAN_MAX:.0f}")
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
        need(ec.sha256_file(a.table[0].parent / "roster139.tsv") == t["roster_sha256"], "the roster is not the table's")
        own = own139.read_list(a.own[0].read_bytes(), a.own[1])
        return run(a, t, own, d139.deploy(a))
    except d139.STOPS as exc:
        print(json.dumps({"drive_own139": "STOP", "step": a.step, "part": a.index, "refused": f"{type(exc).__name__}: {exc}"[:2000]}), flush=True)
        return 2


if __name__ == "__main__":
    sys.exit(main())
