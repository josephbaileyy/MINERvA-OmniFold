#!/usr/bin/env python3
"""One node's share of the runs that explain the coverage test (why139.py): up to eight calls side by side. Started by job_why139.sh only.

    drive_why139.py --name RUN --part K --pw PW --wrapper W --producer P --table F:SHA --list F:SHA --main MAIN_FOLDER --last-start SECONDS [--rest N]
    drive_why139.py ok --name RUN --pw PW --table F:SHA --list F:SHA [--rest N]        (on the login node, before any step but the first)

RUN is one of the list's: D first, which hashes the three input folders once into PW/first, then A, C, and the second rounds. With --rest N, the RUN's calls that
have not passed, over N nodes: never started, cut off, or crashed at Python's end after every check. Once.

Any RUN but D needs D's four controls good: unfoldings in which nothing was changed, equal to the main run's bit for bit. A call counts only if
class_why139.check_call passes on this node. Its line goes into rows.jsonl at once, so a part that is cut off loses only the calls that were running. After a call that
fails otherwise than at Python's end, nothing new starts on this node, and --rest refuses. Nothing starts after --last-start seconds.

ACCESS TIMES. This process and every call it starts can open the inputs only with O_NOATIME (why139.guard). drive139.py's own first pass can't, so the one here differs.

Exit: 0 PASS, 1 FAIL, 2 refused before anything ran. No value of a product is computed or printed.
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
import class_why139 as cw  # noqa: E402
import drive139 as d139  # noqa: E402
import ens_capture as cap  # noqa: E402
import ensemble_common as ec  # noqa: E402
import run_pilot as rp  # noqa: E402
import table139 as t139  # noqa: E402
import why139  # noqa: E402

FILES_PER_CALL, FILES_BASE = 12, 7
PROGRAM = "nd-unfolding/ensemble/ll5d139/why139.py"
need = t139.need


def command(a, t: dict, s: dict, c: dict, census: dict, out: Path) -> list[str]:
    """The call's command: table139's own, with why139.py in front of ``run``."""
    cmd = t139.member_cmd(why139.table_for(t, s), why139.as_member(c), a.wrapper, a.producer, a.list[0].parent, census, out)
    need(cmd[1] == "run", "the member's command has another form")
    return [str(a.wrapper / PROGRAM), "--kind", c["kind"], *cmd[1:]]


def first(a, t: dict, dep: dict) -> int:
    """drive139.first, with every read of an input through O_NOATIME."""
    root = a.pw / "first"
    root.mkdir()
    w, rec = t["world"], d139.base(a, "first", table_sha256=a.table[1], deploy=dep)
    try:
        sha = cap.dir_census("139", a.wrapper / w["inputs"]["path"], w["inputs"]["sha256"], {Path(w[k]): role for k, role in t139.DIRS.items()}, root / "census.json")
        for f in w["files"].values():
            need(cap.sha256_file_noatime(Path(f["path"])) == f["sha256"], f"{Path(f['path']).name} is not at its sha256")
        rec["census"] = {"path": str(root / "census.json"), "sha256": sha}
    except d139.STOPS as exc:
        rec["why"] = f"{type(exc).__name__}: {exc}"[:1000]
    return d139.finish(root, rec, "why" not in rec)


def work(a, t: dict, s: dict, root: Path, calls: list[dict], census: dict, rec: dict) -> tuple[dict, bool]:
    cmds = {c["name"]: command(a, t, s, c, census, root / c["name"]) for c in calls}
    d139.no_blinded(cmds, [*d139.reads_of(t["world"]), str(a.main)], t["fence"], a.wrapper)
    (root / "logs").mkdir()

    def write(line: dict) -> None:
        with open(root / "rows.jsonl", "a") as fh:
            fh.write(json.dumps(line, sort_keys=True) + "\n")
            fh.flush()
            os.fsync(fh.fileno())
    write(rec)
    t0, waiting, running, rows, stopped = time.monotonic(), list(calls), [], {}, False
    while waiting or running:
        while waiting and len(running) < why139.LANES:
            c = waiting.pop(0)
            n = c["name"]
            rows[n] = {"replicas": len(c["items"])}
            if stopped or time.monotonic() - t0 > a.last_start:
                rows[n].update(verdict="FAIL", why="not started: " + ("another call failed" if stopped else "no time left"), may_run_again=True)
                continue
            proc, argv, files = rp.launch(cmds[n], root / "logs" / n, a.srun, a.python, n)
            rows[n].update(argv=argv, start_utc=d139.now())
            running.append((c, proc, files, time.monotonic()))
        for x in [x for x in running if x[1].poll() is not None]:
            running.remove(x)
            c, proc, files, start = x
            for fh in files:
                fh.close()
            row, rc = rows[c["name"]], proc.returncode
            row.update(rc=rc, seconds=round(time.monotonic() - start, 1), end_utc=d139.now())
            try:
                got = cw.check_call(root / c["name"], c, t, s, a.table[1], a.main)
                row.update(products=got["products"], unions=got["unions"], verdict="PASS" if rc == 0 else "FAIL")
                if rc:
                    row.update(why=f"rc {rc} after a call that passed every check", may_run_again=True)
            except d139.STOPS as exc:
                row.update(verdict="FAIL", why=f"{type(exc).__name__}: {exc}"[:500], may_run_again=False)
                stopped = True
            write({"name": c["name"], **{k: v for k, v in row.items() if k != "argv"}})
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
    print(json.dumps({"drive_why139": rec["verdict"], "pass": rec["pass"], "index": rec["index"], "files": rec["files"]}), flush=True)
    return 0 if ok else 1


def share(pw: Path, s: dict, name: str, t_sha: str, s_sha: str, n: int | None) -> list[list[dict]]:
    """The calls of each node of this step. Raises if D's controls aren't good, or if --rest was given another number of nodes than the missing calls take."""
    why = pw / "why"
    if name != "D":
        good = {c for root, x, k in cw.folders(why, s, "D") for c, row in cw.rows_of(root, x, k, t_sha, s_sha)[1].items() if row["verdict"] == "PASS"}
        lost = [c["name"] for c in cw.controls(s) if c["name"] not in good]
        need(not lost, f"these controls of D are not good: {lost}. Nothing else of these runs starts without them")
    if n is None:
        return s["runs"][name]
    need(any(x == name for _, x, _ in cw.folders(why, s, name)), f"{name} has not run")
    parts = why139.rounds(cw.rest_of(why, s, name, t_sha, s_sha))
    need(len(parts) == n, f"the missing calls of {name} take {len(parts)} nodes and not {n}")
    return parts


def run(a, t: dict, s: dict, dep: dict) -> int:
    need((a.main / "first" / "launch-run.json").is_file() and a.main.resolve() != a.pw.resolve(), "--main is not the main run's folder")
    label, parts = f"{a.name}-rest" if a.rest else a.name, share(a.pw, s, a.name, a.table[1], a.list[1], a.rest)
    need(0 <= a.index < len(parts), f"{label} has no part {a.index}")
    if label == "D":
        rc = first(a, t, dep)
        if rc:
            return rc
    census = d139.census_of(a.pw)
    root = a.pw / "why" / f"{label}-{a.index}"
    root.mkdir(parents=True)                                       # fails if this part has been started before
    rec = d139.base(a, f"why-{label}", table_sha256=a.table[1], list_sha256=a.list[1], deploy=dep, census=census, main_run=a.main.name)
    rec["members"], ok = work(a, t, s, root, parts[a.index], census, dict(rec))
    return finish(root, rec, ok)


def parse(argv) -> argparse.Namespace:
    p = argparse.ArgumentParser(allow_abbrev=False)
    p.add_argument("--name", required=True)
    p.add_argument("--part", dest="index", type=int, required=True)
    for k in ("pw", "wrapper", "producer", "main"):
        p.add_argument(f"--{k}", type=Path, required=True)
    for k in ("table", "list"):
        p.add_argument(f"--{k}", type=d139.named, required=True)
    p.add_argument("--last-start", type=float, required=True)
    p.add_argument("--rest", type=int)
    a = p.parse_args(argv)
    a.srun, a.python, a.poll = rp.SRUN, sys.executable, 1.0
    return a


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] == ["ok"]:
        p = argparse.ArgumentParser(allow_abbrev=False)
        p.add_argument("--name", required=True)
        p.add_argument("--pw", type=Path, required=True)
        for k in ("--table", "--list"):
            p.add_argument(k, type=d139.named, required=True)
        p.add_argument("--rest", type=int)
        b = p.parse_args(argv[1:])
        try:
            s = why139.read_list(*b.list, c139.load_table(*b.table), b.table[1])
            need(b.name in s["runs"], f"the list has no run {b.name}")
            print(f"{b.name} may start: {[len(x) for x in share(b.pw, s, b.name, b.table[1], b.list[1], b.rest)]} calls per node")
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
        why139.guard(why139.inputs_of(t["world"]))
        s = why139.read_list(*a.list, t, a.table[1])
        need(a.name in s["runs"], f"the list has no run {a.name}")
        need(ec.sha256_file(a.list[0].parent / why139.ROSTER) == s["roster_sha256"], "the roster is not the list's")
        return run(a, t, s, d139.deploy(a))
    except d139.STOPS as exc:
        print(json.dumps({"drive_why139": "STOP", "name": a.name, "part": a.index, "refused": f"{type(exc).__name__}: {exc}"[:2000]}), flush=True)
        return 2


if __name__ == "__main__":
    sys.exit(main())
