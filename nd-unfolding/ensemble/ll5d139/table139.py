#!/usr/bin/env python3
"""LL5D-139's job table: the 1,060 members, their tasks of four, their repeats four to a node, the pilot, and each member's command.

    table139.py --producer-repo M' --world F --pins F --out NEW_DIR        writes table139.json and roster139.tsv, prints their sha256

It is generated, not committed: product names of pseudo-experiments hold their seeds. The same inputs give the same bytes, and a job takes the table
only at the sha256 named in its GO. ``world139.json`` holds every path and digest that the calls need; a null in it, or in the pins file, refuses.

Repeats (declaration section 7): the first member of every task. The first task of each tune is repeated alone on a node; the others go four to a job, in
task order.

MEASURES: nothing. CANNOT AUTHORIZE: a job.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent
REPO = _HERE.parents[2]
for _p in (_HERE, _HERE.parent):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))
import bind139  # noqa: E402
import ens_capture as cap  # noqa: E402
import ensemble_common as ec  # noqa: E402

SCHEMA, SCHEMA_WORLD = "ll5d139-table/1", "ll5d139-world/1"
WORLD = _HERE / "world139.json"
LANES = 4
FILE_FLAGS = ("--npz", "--bkg", "--flux-constraint", "--flux-table")
DIRS = {"bank": "bank", "detector_dir": "detector-dir", "prep": "prep"}
#: the 135 release's class of each role (make_launch_tables.release_classes)
CLASS = {**dict.fromkeys(("central", "seed", "block", "stat"), "LL5D null roles"), "toy": "LL5D toys", "clipmean": "LL5D extras", "control": "LL5D extras"}
FENCE = "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/rpd-reco/p0e1-20261126/production-config.ready.json"
WRAPPER = "nd-unfolding/ensemble/ll5d139/ens_ll5d_139.py"
RUNNER = "nd-unfolding/ensemble/ll5d139/run139.py"
DEFINITION = "nd-unfolding/pv-ladder/readouts/h2_definition.json"
HEX64 = re.compile(r"[0-9a-f]{64}")
#: LL5D's own calibration settings (receipts-ll5d/calib-3), and each step's time limit in seconds, as at 135. A gate took 11 hours there, on one core with
#: 285 GB, so each gate has a node to itself
CALIB = ["--draws", "3000", "--sets", "10000", "--workers", "64", "--budget-seconds", "16200"]
STEP_SECONDS = {"calib": 18000, "vicheck": 3600, "gate-g18": 111600, "gate-ar23": 111600}


class Refusal(bind139.Refusal):
    pass


def need(ok, why: str) -> None:
    if not ok:
        raise Refusal(why)


def load_world(path: Path, pins: dict, *, clip_prep: bool) -> dict:
    """The world file, with no null in what is asked for. ``clip_prep``: the gates' two sealed files must be there too."""
    raw = Path(path).read_bytes()
    w = json.loads(raw)
    need(w.get("schema") == SCHEMA_WORLD, f"{path}: not {SCHEMA_WORLD}")
    null = []

    def full(name, d):
        if not (isinstance(d, dict) and set(d) == {"path", "sha256"} and isinstance(d["path"], str) and HEX64.fullmatch(str(d["sha256"]))):
            null.append(name)
    for f in FILE_FLAGS:
        full(f, (w.get("files") or {}).get(f))
    for k in ("pins", "manifest", "inputs"):
        full(k, w.get(k))
        need(k in null or not Path(w[k]["path"]).is_absolute(), f"{k}: not a path in the repository")
    null += [k for k in DIRS if not isinstance(w.get(k), str)]
    if clip_prep:
        for t in ("g18", "ar23"):
            full(f"clip_prep {t}", (w.get("clip_prep") or {}).get(t))
    need(not null, f"UNBOUND: {null} are not filled in {path}")
    for flag, pin in (("--npz", "input_npz"), ("--bkg", "bkg_dump")):
        need(w["files"][flag]["sha256"] == pins["pins"][pin]["sha256"], f"{flag} is not the pinned {pin}")
    return {**w, "sha256": hashlib.sha256(raw).hexdigest()}


def world_argv(w: dict) -> list[str]:
    """The files that every LL5D call reads. The committed ones are named relative to the repository, where every step runs."""
    f = w["files"]
    return ["--npz", f["--npz"]["path"], "--bkg", f["--bkg"]["path"], "--bank", w["bank"], "--detector-dir", w["detector_dir"], "--pins", w["pins"]["path"],
            "--expect-pins-sha256", w["pins"]["sha256"], "--flux-constraint", f["--flux-constraint"]["path"], "--flux-table", f["--flux-table"]["path"],
            "--expect-flux-table-sha256", f["--flux-table"]["sha256"], "--prep", w["prep"], "--manifest", w["manifest"]["path"],
            "--expect-manifest-sha256", w["manifest"]["sha256"]]


def writer_argv(w: dict, m: dict, out) -> list[str]:
    argv = ["unfold", *world_argv(w), "--truth", m["truth"], "--role", m["role"], "--items", m["item"], "--out", str(out), "--threads", str(w["threads"])]
    if m["role"] == "clipmean":
        argv += ["--clip-prep", w["clip_prep"][m["truth"]]["path"], "--expect-clip-prep-sha256", w["clip_prep"][m["truth"]]["sha256"]]
    return argv


def member_cmd(t: dict, m: dict, wrapper: Path, producer: Path, tables: Path, census: dict, out) -> list[str]:
    """One member's command, run with the wrapper checkout as the working directory."""
    w = t["world"]
    return [str(Path(wrapper) / WRAPPER), "run", "--producer-repo", str(producer), "--pins", str(Path(wrapper) / t["pins"]["path"]),
            "--expect-pins-sha256", t["pins"]["sha256"], "--input-manifest", str(Path(wrapper) / w["inputs"]["path"]), "--expect-input-manifest-sha256",
            w["inputs"]["sha256"], "--roster", str(Path(tables) / "roster139.tsv"), "--expect-roster-sha256", t["roster_sha256"], "--dir-census",
            census["path"], "--expect-dir-census-sha256", census["sha256"], "--", *writer_argv(w, m, out)]


def step_cmd(w: dict, pins: dict, step: str, wrapper: Path, producer: Path, out: Path, calibration=None) -> list[str]:
    """calib, vicheck or one gate, through run139.py. ``calibration``: (path, sha256, npz sha256), for a gate."""
    need(step in STEP_SECONDS, f"{step!r} is not a step that runs in a job")
    gate = step.startswith("gate-")
    need(bool(calibration) == gate, "a gate, and only a gate, takes the calibration")
    cmd = [str(Path(wrapper) / RUNNER), "--producer-repo", str(producer), "--pins", str(Path(wrapper) / pins["path"]), "--expect-pins-sha256", pins["sha256"]]
    args = [*world_argv(w), "--definition", DEFINITION, "--time-limit-seconds", str(STEP_SECONDS[step]), "--out", str(out)]
    if step == "calib":
        args += CALIB
    if gate:
        for k in ("cresp", "staged"):
            need(isinstance(w.get(k), str), f"UNBOUND: {k} is not filled in the world file")
        cmd += ["--cresp", w["cresp"]]
        args += ["--truth", step[len("gate-"):], "--staged", w["staged"], "--calibration", calibration[0], "--expect-calibration-sha256", calibration[1],
                 "--expect-calibration-npz-sha256", calibration[2]]
    if step == "vicheck":
        need(isinstance(w.get("cresp"), str), "UNBOUND: cresp is not filled in the world file")
        cmd += ["--cresp", w["cresp"]]
    return [*cmd, "gate" if gate else step, "--", *args]


def all_members() -> tuple[list[dict], list[dict]]:
    """The 1,060 members in the order of LL5D's own item list, and the pilot's ten."""
    import ens_ll5d_139 as e139
    m = bind139.modules()
    b = m["ll5d_b"]
    with bind139.bound("walls"):
        rows = [(t, r, i) for t in b.TRUTHS for r, i in b.items(t)] + [("data", "control", c) for c in b.CONTROLS]
        pilot = [tuple(p) for p in b.PILOT]
        out = [{"name": b.product_name(*x)[:-len(".npz")], "product": b.product_name(*x), "truth": x[0], "role": x[1], "item": x[2],
                "route": e139.route_of(x[1], [x[2]]), "class": CLASS[x[1]]} for x in rows]
    need(len({x["name"] for x in out}) == len(out) == 1060 and set(pilot) <= set(rows), "the members are not the declaration's 1,060, with the pilot among them")
    return out, [out[rows.index(p)] for p in pilot]


def chunks(xs: list, n: int = LANES) -> list[list]:
    return [xs[i:i + n] for i in range(0, len(xs), n)]


def repeats(tasks: list[list[str]], truth: dict) -> list[list[int]]:
    """Each repeat job's tasks. The first two jobs have one task each, the first of either tune."""
    alone = [next(k for k, t in enumerate(tasks) if truth[t[0]] == x) for x in ("g18", "ar23")]
    return [[k] for k in alone] + chunks([k for k in range(len(tasks)) if k not in alone])


def check_inputs(w: dict, repo: Path) -> int:
    """The input manifest parses at 139, and has each file and directory that a call reads, at its digest."""
    raw = (Path(repo) / w["inputs"]["path"]).read_bytes()
    need(ec.sha256_bytes(raw) == w["inputs"]["sha256"], "the input manifest is not at its sha256")
    entries = ec.input_manifest(raw, "139")
    for name, f in [*w["files"].items(), ("pins", w["pins"]), ("manifest", w["manifest"]), *w["clip_prep"].items()]:
        need(ec.match_input(f["path"], entries)["sha256"] == f["sha256"], f"{name}: the input manifest has another digest")
    for k in ("pins", "manifest"):
        need(ec.sha256_file(Path(repo) / w[k]["path"]) == w[k]["sha256"], f"{k} is not at its sha256")
    return len(entries)


def build(world: Path, pins_path: Path, repo: Path = REPO) -> tuple[dict, bytes]:
    pins = bind139.read_pins(pins_path)
    bind139.require(pins, bind139.NEEDS["unfold"])
    w = load_world(world, pins, clip_prep=True)
    n = check_inputs(w, repo)
    members, pilot = all_members()
    roster = "\n".join([f"# {ec.SCHEMA_ROSTER}", "\t".join(ec.ROSTER_COLUMNS), *("\t".join(
        ("139", m["class"], "ll5d_b", m["name"], cap.argv_sha256(writer_argv(w, m, "/out")))) for m in members)]) + "\n"
    names = [m["name"] for m in members]
    tasks = chunks(names)
    return {"schema": SCHEMA, "definition": "139", "declaration_sha256": bind139.DECLARATION_SHA256, "producer_commit": bind139.MPRIME, "world": w,
            "pins": {"path": str(Path(pins_path).resolve().relative_to(Path(repo).resolve())), "sha256": pins["sha256"]},
            "input_npz_sha256": pins["pins"]["input_npz"]["sha256"], "inputs": n, "fence": {"path": FENCE, "sha256": ec.sha256_file(Path(repo) / FENCE)},
            "members": members, "tasks": tasks, "repeats": repeats(tasks, {m["name"]: m["truth"] for m in members}),
            "pilot": chunks([m["name"] for m in pilot]), "roster_sha256": ec.sha256_bytes(roster.encode())}, roster.encode()


def main(argv=None) -> int:
    p = argparse.ArgumentParser(allow_abbrev=False)
    p.add_argument("--producer-repo", type=Path, required=True)
    p.add_argument("--world", type=Path, default=WORLD)
    p.add_argument("--pins", type=Path, default=bind139.PINS)
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args(argv)
    try:
        sys.path.insert(0, str(a.producer_repo / "nd-unfolding"))
        table, roster = build(a.world, a.pins)
        need(not a.out.exists(), f"{a.out} exists")
        a.out.mkdir(parents=True)
        raw = (json.dumps(table, indent=1, sort_keys=True) + "\n").encode()
        for name, b in (("table139.json", raw), ("roster139.tsv", roster)):
            (a.out / name).write_bytes(b)
    except (bind139.Refusal, ec.Refused) as exc:
        print(json.dumps({"table139": "STOP", "refused": str(exc)}))
        return 2
    print(json.dumps({"table139": "PASS", "table_sha256": ec.sha256_bytes(raw), "roster_sha256": table["roster_sha256"], "members": len(table["members"]),
                      "tasks": len(table["tasks"]), "repeat_jobs": len(table["repeats"]), "pilot_tasks": len(table["pilot"])}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
