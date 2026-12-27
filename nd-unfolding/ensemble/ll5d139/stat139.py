#!/usr/bin/env python3
"""The other 1,950 statistical replicas per tune at 139.57 MeV, for the joint test of the 205 muon bins (DECLARATION JOINT205-139).

    stat139.py list --table F:SHA --out NEW_DIR                                            (writes stat139.json and its roster; prints both sums)
    stat139.py --base-roster F --expect-base-roster-sha256 H run <ens_ll5d_139's arguments>          (one call: several replicas of one tune in a row)

THE LIST. Replicas 51 to 2,000 of either tune, and 1 to 4 again as controls. LL5D's writer takes many items in one call, reads its inputs once and unfolds
them in order; a call here has five (four in the trial). It leaves two files per replica and eight per call, where a call per replica left ten or more.
Everything else is the main run's: the world file, the pins, the producer's code, ens_ll5d_139.py.

THE RUNNER. LL5D's writer has 50 replicas. ens_ll5d_b's own amendment A2 opens 51 to 2,000 for one call, and only if the call's arguments are those of the
same tune's replica 1 but for the items and the output folder. ens_ll5d_139 never passes that reference. This program does, and takes it only if its sum is the
one that the MAIN RUN's roster has for replica 1: so a new replica can't run with other arguments than the 50 old ones.

MEASURES, when run: unfolded replicas. CANNOT AUTHORIZE: a job, a reading, a statement about coverage. It prints no value of a product.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))
import bind139  # noqa: E402
import class139 as c139  # noqa: E402
import ens_ll5d_139 as e139  # noqa: E402
import ensemble_common as ec  # noqa: E402
import table139 as t139  # noqa: E402

SCHEMA, SCHEMA_RUN = "ll5d139-stat/1", "ll5d139-stat-run/1"
TUNES = ("g18", "ar23")
OLD, LAST = 50, 2000                                                # the main run has 1 to 50; the declaration wants 2,000
CONTROLS = (1, 2, 3, 4)
TRIAL_CALLS, TRIAL_ITEMS, ITEMS, LANES = 3, 4, 5, 8                 # the trial's node: 2 control calls and 3 new ones per tune, four replicas each
PARTS = 12                                                          # nodes of the large step, each with 64 or 65 calls, eight side by side
ROSTER = "roster139.tsv"
OPTS = ("--base-roster", "--expect-base-roster-sha256")
USAGE = " ".join(f"{o} V" for o in OPTS) + " run <ens_ll5d_139's arguments> | list --table F:SHA --out NEW_DIR"
need = t139.need


def call(tune: str, ids) -> dict:
    ids = list(ids)
    return {"name": f"stat-{tune}-{ids[0]}-{ids[-1]}", "truth": tune, "role": "stat", "route": "fix", "items": ids}


def as_member(c: dict) -> dict:
    """The call in the form that table139's command builder takes."""
    return {**c, "item": ",".join(map(str, c["items"]))}


def members(c: dict) -> list[dict]:
    """The call's replicas, each as a member of the main run's table would be."""
    return [{"name": f"ll5d_{c['truth']}_stat_{b}", "product": f"ll5d_{c['truth']}_stat_{b}.npz", "truth": c["truth"], "role": "stat", "item": str(b), "route": "fix",
             "class": t139.CLASS["stat"]} for b in c["items"]]


def plan() -> tuple[list[dict], list[dict]]:
    """(the trial's eight calls, the other calls). The two together hold 51 to 2,000 of either tune once, and the controls."""
    trial, rest = [call(t, CONTROLS) for t in TUNES], []
    for t in TUNES:
        new = list(range(OLD + 1, LAST + 1))
        k = TRIAL_CALLS * TRIAL_ITEMS
        trial += [call(t, new[i:i + TRIAL_ITEMS]) for i in range(0, k, TRIAL_ITEMS)]
        rest += [call(t, new[i:i + ITEMS]) for i in range(k, len(new), ITEMS)]
    need(len(trial) == LANES, "the trial is not one node's")
    return trial, rest


def build(t: dict, t_sha: str) -> tuple[dict, bytes]:
    """The list and its roster, from the main run's table alone."""
    trial, rest = plan()
    rows = [("139", m["class"], "ll5d_b", m["name"], e139.cap.argv_sha256(t139.writer_argv(t["world"], as_member(c), "/out"))) for c in trial + rest for m in members(c)]
    need(len({r[3] for r in rows}) == len(rows) == 2 * (LAST - OLD + len(CONTROLS)), "a replica is listed twice, or is missing")
    roster = ("\n".join([f"# {ec.SCHEMA_ROSTER}", "\t".join(ec.ROSTER_COLUMNS), *("\t".join(r) for r in rows)]) + "\n").encode()
    return {"schema": SCHEMA, "table_sha256": t_sha, "base_roster_sha256": t["roster_sha256"], "roster_sha256": ec.sha256_bytes(roster),
            "trial": trial, "tasks": [rest[k::PARTS] for k in range(PARTS)]}, roster


def read_list(path: Path, want: str, t: dict, t_sha: str) -> dict:
    """The list at its sum, and exactly the one that ``build`` makes from this table."""
    raw = Path(path).read_bytes()
    s = json.loads(raw)
    need(ec.sha256_bytes(raw) == want and s == build(t, t_sha)[0], f"{path} is not the list given, or not this table's")
    return s


def table_for(t: dict, s: dict) -> dict:
    """The main run's table with this list's roster in place of its own: what a call's command and its check are made from."""
    return {**t, "roster_sha256": s["roster_sha256"]}


def reference(wargv: list[str], roster: bytes) -> list[str]:
    """The arguments of the same tune's replica 1, at the sum that the main run's roster has for it."""
    a, ref = e139.eb.parse_writer_argv(wargv), list(wargv)
    need(ref.count("--items") == 1, "the call names its items twice, or in another form")
    ref[ref.index("--items") + 1] = "1"
    ec.roster_row(roster, "139", "ll5d_b", f"ll5d_{a.truth}_stat_1", e139.cap.argv_sha256(ref))     # refuses if it isn't that row
    return ref


def split(argv: list[str]) -> tuple[dict, list[str]]:
    need("run" in argv, f"usage: {USAGE}")
    k = argv.index("run")
    need(k == 2 * len(OPTS) and sorted(argv[:k:2]) == sorted(OPTS), f"usage: {USAGE}")
    return dict(zip(argv[:k:2], argv[1:k:2])), argv[k + 1:]


def run(argv: list[str]) -> int:
    real, used = e139.eb.run, []
    try:
        o, rest = split(argv)
        w = e139.eb.parse_writer_argv(e139.split_args(rest)[1])
        ids = [int(x) for x in w.item_list]
        need(w.role == "stat" and w.truth in TUNES and w.items == ",".join(map(str, ids)), "this program runs statistical replicas of one tune")
        need(ids == list(CONTROLS) or (min(ids) > OLD and max(ids) <= LAST and ids == list(range(ids[0], ids[-1] + 1))),
             "the replicas are not the four controls, and not a row of new ones")
        roster = e139.cap._pinned(o["--base-roster"], o["--expect-base-roster-sha256"], "the main run's roster")
        reference(e139.split_args(rest)[1], roster)                 # before anything is loaded

        def with_reference(wargv, ref, *a, **k):
            need(ref is None and not used, "the writer is called twice, or with another reference")
            used.append(reference(wargv, roster))
            return real(wargv, used[0], *a, **k)
    except (*e139.STOPS, ValueError) as exc:
        print(json.dumps({"stat139": "STOP", "refused": f"{type(exc).__name__}: {exc}"[:1500]}), flush=True)
        return e139.RC_STOP
    e139.eb.run = with_reference
    try:
        rc = e139.run_main(rest)
    finally:
        e139.eb.run = real
    for done in sorted(Path(w.out).glob(f"RUN-*-{os.getpid()}.done")) if rc == 0 else ():
        ec.write_json_atomic(done.with_name(done.name[:-len(".done")] + ".stat139.json"), {
            "schema": SCHEMA_RUN, "done": done.name, "done_sha256": ec.sha256_file(done), "items": ids, "base_roster_sha256": o["--expect-base-roster-sha256"],
            "reference_argv_sha256": e139.cap.argv_sha256(used[0]), "stat139_sha256": ec.sha256_file(Path(__file__).resolve())})
    print(json.dumps({"stat139": "PASS" if rc == 0 else "FAIL", "truth": w.truth, "first": ids[0], "last": ids[-1]}), flush=True)
    return rc


def write_list(argv: list[str]) -> int:
    p = argparse.ArgumentParser(allow_abbrev=False)
    p.add_argument("--table", required=True)
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args(argv)
    path, _, want = a.table.rpartition(":")
    try:
        s, roster = build(c139.load_table(Path(path), want), want)
        raw = (json.dumps(s, indent=1, sort_keys=True) + "\n").encode()
        a.out.mkdir(parents=True)                                   # fails if it is there
        (a.out / "stat139.json").write_bytes(raw)
        (a.out / ROSTER).write_bytes(roster)
    except c139.BROKEN as exc:
        print(json.dumps({"stat139": "STOP", "refused": f"{type(exc).__name__}: {exc}"[:1500]}))
        return 2
    print(json.dumps({"stat139": "PASS", "list_sha256": ec.sha256_bytes(raw), "roster_sha256": s["roster_sha256"], "trial_calls": len(s["trial"]),
                      "tasks": len(s["tasks"]), "calls": sum(map(len, s["tasks"])), "replicas": sum(len(c["items"]) for x in (s["trial"], *s["tasks"]) for c in x)}))
    return 0


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    return write_list(argv[1:]) if argv[:1] == ["list"] else run(argv)


if __name__ == "__main__":
    sys.exit(main())
