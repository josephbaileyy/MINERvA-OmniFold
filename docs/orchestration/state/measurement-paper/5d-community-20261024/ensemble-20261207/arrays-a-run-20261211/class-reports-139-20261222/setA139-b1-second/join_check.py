#!/usr/bin/env python3
"""The join's own check of batch 1's two reports (the director, 2026-12-22): class_join_roster139.check_part_report on
the committed bytes, as the join calls it for one part. Prints what it read and its answer. Exit 0 only if it accepts
the second report and calls the first INCOMPLETE. Run: python3 -B join_check.py > join-check.txt"""
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ENS = HERE.parents[2]
sys.path.insert(0, str(ENS / "class-verifier-20261209"))
import class_join_roster139 as j  # noqa: E402

ROSTER = ENS / "arrays-a-20261210" / "tables" / "rosters" / "setA-139.tsv"


def read(path):
    raw = path.read_bytes()
    print(f"{hashlib.sha256(raw).hexdigest()}  {path.relative_to(ENS)}")
    return raw


for name in ("class_join_roster139.py", "class_verify_roster139.py"):
    read(ENS / "class-verifier-20261209" / name)
roster = read(ROSTER)
entry = {"name": "b1", "report": {}, "roster": {"sha256": hashlib.sha256(roster).hexdigest()}, "part": None}
got = {}
for folder in ("setA139-b1", "setA139-b1-second"):
    report = json.loads(read(HERE.parent / folder / "class-verify.json.txt"))
    try:
        part, _ = j.check_part_report("C_stat set A", entry, report, roster, None)
        got[folder] = "ACCEPTED"
        print(f"{folder}: ACCEPTED " + json.dumps({k: v for k, v in part.items() if k not in ("report", "roster", "part")}))
    except j.Incomplete as exc:
        got[folder] = "INCOMPLETE"
        print(f"{folder}: INCOMPLETE {exc}")
sys.exit(0 if got == {"setA139-b1": "INCOMPLETE", "setA139-b1-second": "ACCEPTED"} else 1)
