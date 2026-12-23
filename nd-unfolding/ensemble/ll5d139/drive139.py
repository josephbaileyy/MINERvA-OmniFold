#!/usr/bin/env python3
"""LL5D-139's job driver: what one node does. Started by sbatch139.sh only.

    drive139.py --pass first|pilot|main|repeat|debug --index N --pw PW --wrapper W --producer P --table F:SHA
    drive139.py --pass step --step calib|vicheck|gate-g18|gate-ar23 --pw PW --wrapper W --producer P [--calibration F:SHA:NPZSHA]

    first     hashes every file of the three input folders once (ens_capture.dir_census) into PW/census.json. Every member cites it
    pilot N   the pilot's task N
    main N    production task N, four members at once
    repeat N  repeat job N: the first member of each of its tasks. The four original nodes come from main/task-K/launch-run.json. If this node is
              one of them, NOTHING is written, and the exit code is 12: the job may be submitted again, under a new GO
    debug     the pilot's ten members up to the estimator's first step (ENS_DRY_RUN=1), in a debug folder only
    step      calib, vicheck or a gate, through run139.py

Each pass writes its own new folder with ``launch-run.json`` (``ll5d139-run/1``). A member counts only if class139.check_member passes on this node;
the class check runs the same function again on the copied files. No value of a product is computed or printed.

Exit: 0 PASS, 1 FAIL, 2 refused before anything ran, 12 a repeat on a node of its originals.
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

_HERE = Path(__file__).resolve().parent
REPO = _HERE.parents[2]
_E = REPO / "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207"
for _p in (_HERE, _HERE.parent, _E / "ll5d-launch-20261209", _E / "pilot-20261208"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))
import bind139  # noqa: E402
import class139 as c139  # noqa: E402
import ens_capture as cap  # noqa: E402
import ens_ll5d_139 as e139  # noqa: E402
import ensemble_common as ec  # noqa: E402
import run_ll5d_launch as rll  # noqa: E402  (LL5D's own driver: its step launcher and its checks of a deploy)
import run_pilot as rp  # noqa: E402
import table139 as t139  # noqa: E402

RC_SAME_NODE = 12
#: files and folders that one pass may write: about ten per member are expected (EST), measured in the pilot
#: login139.sh reserves room for all of them: 3,000 + 265 x 68 for the main run, 68 x 68 for the repeats (a test adds them up)
FILES_BASE, FILES_PER_MEMBER, FILES_OTHER = 4, 16, 20
STOPS = (*e139.STOPS, rll.Refused, rp.Refused, *c139.BROKEN)


def now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def named(spec: str) -> tuple[Path, str]:
    path, _, sha = spec.rpartition(":")
    return Path(path), sha


def nameless(f, *args):
    """``f``'s result. A refusal keeps its reason but no path: these checks can meet protected names, and a job's log is committed."""
    try:
        return f(*args)
    except (rll.Refused, rp.Refused, ec.Refused) as exc:
        raise bind139.Refusal(re.sub(r"[\w.-]*(/[\w.-]+)+", "<path>", str(exc))) from None


def deploy(a) -> dict:
    """The two checkouts are clean, hold every file that a member opens, and are the code that the class verdicts proved."""
    t139.need(Path(a.wrapper).resolve() == REPO, "this driver is not the wrapper checkout's own")
    return {"wrapper_head": nameless(rll.deploy_head, a.wrapper), "sparse_files": nameless(rll.check_sparse, a.wrapper, a.producer),
            "proof": nameless(e139.class_proof, a.producer)}


def no_blinded(cmds: dict, reads: list[str], fence: dict, wrapper: Path) -> None:
    """No command or input names a fenced path or anything under a .tape folder (LL5D's own two checks)."""
    roots = rp.fence_roots(wrapper, fence)
    for r in reads:
        t139.need(not rp.fenced(r, roots) and not any(x.startswith(r.rstrip("/") + "/") for x in roots), "an input is under, at or above a protected path (its name is not printed)")
    for name, cmd in cmds.items():
        nameless(rp.check_blinding, name, cmd, reads, wrapper)


def reads_of(w: dict) -> list[str]:
    return [*(f["path"] for f in w["files"].values()), *(w[k] for k in t139.DIRS), *(f["path"] for f in w["clip_prep"].values() if f and f.get("path"))]


def this_node() -> str:
    """The node by Slurm's own name, as every member's run record has it (ens_capture.attempt_node)."""
    node = cap.attempt_node()["node"]
    t139.need(bool(node) and bool(os.environ.get("SLURM_JOB_ID")), "SLURMD_NODENAME or SLURM_JOB_ID is not set: this runs in a job only")
    return node


def base(a, kind: str, **more) -> dict:
    return {"schema": c139.SCHEMA_RUN, "pass": kind, "index": a.index, "node": this_node(), "slurm_job": os.environ.get("SLURM_JOB_ID"),
            "slurm_array": [os.environ.get("SLURM_ARRAY_JOB_ID"), os.environ.get("SLURM_ARRAY_TASK_ID")], "start_utc": now(), **more}


def finish(root: Path, rec: dict, ok: bool) -> int:
    """The folder's record. It counts the files too: more than the cap is a FAIL (the director, LL5D-ROOM-1223)."""
    rec["files"], rec["files_cap"] = sum(1 for _ in root.rglob("*")), FILES_BASE + FILES_PER_MEMBER * len(rec["members"]) if rec.get("members") else FILES_OTHER
    if rec["files"] > rec["files_cap"]:
        rec["why"], ok = f"{rec['files']} files and folders, over the cap of {rec['files_cap']}" + (f"; {rec['why']}" if "why" in rec else ""), False
    rec.update(verdict="PASS" if ok else "FAIL", end_utc=now())
    rll.write_json_x(root / "launch-run.json", rec)
    print(json.dumps({"drive139": rec["verdict"], "pass": rec["pass"], "index": rec["index"]}), flush=True)
    return 0 if ok else 1


def census_of(pw: Path) -> dict:
    d = json.loads((pw / "first" / "launch-run.json").read_text())
    t139.need(d.get("verdict") == "PASS" and ec.sha256_file(pw / "first" / "census.json") == d["census"]["sha256"], "the folder's census is missing, failed or changed")
    return d["census"]


def run_members(a, t: dict, root: Path, names: list[str], census: dict, dry: bool = False) -> tuple[dict, bool]:
    """Up to four members at once, each in its own srun step and its own new folder."""
    members = {m["name"]: m for m in t["members"]}
    cmds = {n: t139.member_cmd(t, members[n], a.wrapper, a.producer, a.table[0].parent, census, root / n) for n in names}
    no_blinded(cmds, reads_of(t["world"]), t["fence"], a.wrapper)
    (root / "logs").mkdir()
    rows, running = {}, []
    for n, cmd in cmds.items():
        proc, argv, files = rll.launch(cmd, root / "logs" / n, a.srun, a.python, n)
        rows[n] = {"argv": argv, "start_utc": now()}
        running.append((n, proc, files, time.monotonic()))
    for n, proc, files, started in running:
        rows[n]["rc"] = proc.wait()
        rows[n].update(seconds=round(time.monotonic() - started, 1), end_utc=now())
        for fh in files:
            fh.close()
    for n in names:
        try:
            if dry:
                lines = [x for x in (root / "logs" / f"{n}.out").read_text().splitlines() if x.startswith("DRY-RUN")]
                t139.need(rows[n]["rc"] == 0 and len(lines) == 1 and lines[0].startswith("DRY-RUN PASS reached-estimator") and f"product={n}.npz" in lines[0].split(),
                          "it did not stop at the estimator's first step")
            else:
                got = c139.check_member(root / n, members[n], t)
                t139.need(rows[n]["rc"] == 0, f"rc {rows[n]['rc']}")
                rows[n].update(product_sha256=got["product_sha256"], union_sha256=got["union_sha256"])
            rows[n]["verdict"] = "PASS"
        except STOPS as exc:
            rows[n].update(verdict="FAIL", why=f"{type(exc).__name__}: {exc}"[:500])
    return rows, all(r["verdict"] == "PASS" for r in rows.values())


def first(a, t: dict, dep: dict) -> int:
    root = a.pw / "first"
    root.mkdir()
    w, rec = t["world"], base(a, "first", table_sha256=a.table[1], deploy=dep)
    try:
        no_blinded({}, reads_of(w), t["fence"], a.wrapper)
        sha = cap.dir_census("139", a.wrapper / w["inputs"]["path"], w["inputs"]["sha256"], {Path(w[k]): role for k, role in t139.DIRS.items()}, root / "census.json")
        for f in [*w["files"].values(), *w["clip_prep"].values()]:
            t139.need(ec.sha256_file(Path(f["path"])) == f["sha256"], f"{f['path']} is not at its sha256")
        rec["census"] = {"path": str(root / "census.json"), "sha256": sha}
    except STOPS as exc:
        rec["why"] = f"{type(exc).__name__}: {exc}"[:1000]
    return finish(root, rec, "why" not in rec)


def tasks(a, t: dict, dep: dict, kind: str) -> int:
    lists = t["pilot" if kind == "pilot" else "tasks"]
    t139.need(0 <= a.index < len(lists), f"{kind} has no task {a.index}")
    census = census_of(a.pw)
    root = a.pw / kind / f"task-{a.index}"
    root.mkdir(parents=True)
    rec = base(a, kind, table_sha256=a.table[1], deploy=dep, census=census)
    rec["members"], ok = run_members(a, t, root, lists[a.index], census)
    return finish(root, rec, ok)


def repeat(a, t: dict, dep: dict) -> int:
    t139.need(0 <= a.index < len(t["repeats"]), f"there is no repeat job {a.index}")
    ks = t["repeats"][a.index]
    originals = {k: c139.record_of(a.pw / "main" / f"task-{k}", a.table[1], "main", k) for k in ks}
    nodes = {k: r["node"] for k, r in originals.items()}
    if this_node() in nodes.values():
        print(json.dumps({"drive139": "SAME-NODE", "pass": "repeat", "index": a.index, "node": this_node(), "written": "nothing"}), flush=True)
        return RC_SAME_NODE
    t139.need(os.environ.get("SLURM_JOB_ID") not in {r["slurm_job"] for r in originals.values()}, "a repeat runs in its own job")
    census = census_of(a.pw)
    root = a.pw / "repeat" / f"job-{a.index}"
    root.mkdir(parents=True)
    rec = base(a, "repeat", table_sha256=a.table[1], deploy=dep, census=census, tasks=ks, original_nodes=nodes, alone_on_the_node=len(ks) == 1)
    names = [t["tasks"][k][0] for k in ks]
    rec["members"], ok = run_members(a, t, root, names, census)
    members = {m["name"]: m for m in t["members"]}
    for k, n in zip(ks, names):                                    # a member that failed is compared too, if it wrote its product
        equal = c139.compared(a.pw / "main" / f"task-{k}" / n, root / n, members[n])
        rec["members"][n]["equal_to_the_original"] = equal
        if not equal:
            why = rec["members"][n].get("why")
            rec["members"][n].update(verdict="FAIL", why=("the repeat differs from the original" if equal is False else "no product to compare") + (f"; {why}" if why else ""))
            ok = False
    return finish(root, rec, ok)


def debug(a, t: dict, dep: dict) -> int:
    t139.need(cap.debug_pw(a.pw) == a.pw.resolve(), "the debug pass runs only in a debug folder")
    rc = first(a, t, dep)
    if rc:
        return rc
    root = a.pw / "debug"
    root.mkdir()
    rec, ok = base(a, "debug", table_sha256=a.table[1], deploy=dep, members={}), True
    os.environ[cap.DRY_RUN_ENV] = "1"
    try:
        for i, names in enumerate(t["pilot"]):
            (root / f"wave-{i}").mkdir()
            rows, good = run_members(a, t, root / f"wave-{i}", names, census_of(a.pw), dry=True)
            rec["members"].update(rows)
            ok &= good
    finally:
        del os.environ[cap.DRY_RUN_ENV]
    return finish(root, rec, ok)


def step(a) -> int:
    dep = deploy(a)
    pins = bind139.read_pins(a.wrapper / "nd-unfolding/ensemble/ll5d139/pins139.json")
    w = t139.load_world(a.wrapper / "nd-unfolding/ensemble/ll5d139/world139.json", pins, clip_prep=False)
    cal = None
    if a.calibration:
        rest, npz = named(a.calibration)
        cal = (*map(str, named(str(rest))), npz)
    root = a.pw / "step" / a.step
    p = {"path": "nd-unfolding/ensemble/ll5d139/pins139.json", "sha256": pins["sha256"]}
    cmd = t139.step_cmd(w, p, a.step, a.wrapper, a.producer, root / f"{a.step}.json", cal)
    no_blinded({a.step: cmd}, [*reads_of(w), *(w[k] for k in ("cresp", "staged") if w.get(k))], {"path": t139.FENCE, "sha256": ec.sha256_file(a.wrapper / t139.FENCE)}, a.wrapper)
    root.mkdir(parents=True)
    a.index = a.step
    rec = base(a, "step", deploy=dep, world_sha256=w["sha256"], argv=cmd)
    with open(root / "out.txt", "x") as o, open(root / "err.txt", "x") as e:
        rec["rc"] = subprocess.run([a.python, "-B", *cmd], stdin=subprocess.DEVNULL, stdout=o, stderr=e).returncode
    rec["files_sha256"] = {f.name: ec.sha256_file(f) for f in sorted(root.iterdir()) if f.is_file()}
    return finish(root, rec, rec["rc"] == 0)


def parse(argv) -> argparse.Namespace:
    p = argparse.ArgumentParser(allow_abbrev=False)
    p.add_argument("--pass", dest="which", choices=("first", "pilot", "main", "repeat", "debug", "step"), required=True)
    p.add_argument("--index", type=int, default=0)
    for k in ("pw", "wrapper", "producer"):
        p.add_argument(f"--{k}", type=Path, required=True)
    p.add_argument("--table", type=named, default=None)
    p.add_argument("--step", choices=tuple(t139.STEP_SECONDS), default=None)
    p.add_argument("--calibration", default=None)
    a = p.parse_args(argv)
    a.srun, a.python = rll.SRUN, sys.executable
    if (a.which == "step") != (a.step is not None) or (a.which == "step") != (a.table is None):
        p.error("--pass step takes --step and no --table; every other pass takes --table")
    return a


def main(argv=None) -> int:
    a = parse(argv)
    try:
        t139.need(cap.DRY_RUN_ENV not in os.environ, f"{cap.DRY_RUN_ENV} is set: only the debug pass sets it, in its own process")
        this_node()
        t139.need(a.which == "debug" or cap.debug_pw(a.pw) is None, "a production pass never runs in a debug folder")
        os.chdir(a.wrapper)                                       # the calls name the repository's files relative to it
        if a.which == "step":
            return step(a)
        t = c139.load_table(*a.table)
        roster = a.table[0].parent / "roster139.tsv"
        t139.need(ec.sha256_file(roster) == t["roster_sha256"], "the roster is not the table's")
        dep = deploy(a)
        return {"first": first, "repeat": repeat, "debug": debug}[a.which](a, t, dep) if a.which not in ("main", "pilot") else tasks(a, t, dep, a.which)
    except STOPS as exc:
        print(json.dumps({"drive139": "STOP", "pass": a.which, "refused": f"{type(exc).__name__}: {exc}"[:2000]}), flush=True)
        return 2


if __name__ == "__main__":
    sys.exit(main())
