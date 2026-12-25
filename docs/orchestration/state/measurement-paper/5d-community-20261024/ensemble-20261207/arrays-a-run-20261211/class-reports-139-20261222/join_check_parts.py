#!/usr/bin/env python3
"""The join's own check (class_join_roster139.check_part_report) of each report that is one part of its class, on the
committed bytes, as the join calls it for one part. The planted faults per report are controls: the check must refuse
each. Then what the join compares across set A's batches. Exit 0 only if every report is accepted, every control is
refused, and the batches agree and share nothing. It is not the join: no class gets a verdict here.
Run: python3 -B join_check_parts.py > join-check-parts.txt"""
import copy
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ENS = HERE.parents[1]
sys.path.insert(0, str(ENS / "class-verifier-20261209"))
import class_join_roster139 as j  # noqa: E402

ROS = ENS / "arrays-a-20261210" / "tables" / "rosters"
PARTS = ENS / "verify-arrays-20261211" / "parts"
#: folder -> (class, roster, part file)
REPORTS = {"periods139-centrals": ("C_PL,5D", "periods-139.tsv", "periods139.json"),
           "periods139r-replicas": ("C_PL,5D", "periods-139.tsv", "periods139r.json"),
           "setA139-b1-second": ("C_stat set A", "setA-139.tsv", None),
           "setA139-b2": ("C_stat set A", "setA-139-b2.tsv", None),
           "setA139-b3": ("C_stat set A", "setA-139-b3.tsv", None),
           "setA139-b4": ("C_stat set A", "setA-139-b4.tsv", None)}
SAME = ("producer_code_sha256", "wrapper_code_sha256", "input_manifest_sha256", "release_roster_sha256")


def read(path):
    raw = path.read_bytes()
    print(f"{hashlib.sha256(raw).hexdigest()}  {path.relative_to(ENS)}")
    return raw


def check(klass, entry, report, roster, part):
    try:
        return j.check_part_report(klass, entry, report, roster, part), ""
    except (j.Incomplete, j.Refused, ValueError, TypeError, AttributeError, KeyError) as exc:
        return None, f"{type(exc).__name__}: {exc}"


def controls(report, part):
    k = sorted(report["members"])[0]
    faults = {"a member dropped": lambda x: x["members"].pop(k),
              "the repeats not passed": lambda x: x["C-REPEAT"].update({"pass": False}),
              "a member failed": lambda x: x["failed"].update({k: "x"}),
              "another roster row": lambda x: x["members"][k].update(roster_row=None),
              "another roster": lambda x: x["roster"].update(sha256="0" * 64)}
    if part is not None:
        faults["another part file"] = lambda x: x["part"].update(sha256="0" * 64)
    for name, f in faults.items():
        x = copy.deepcopy(report)
        f(x)
        yield name, x


ok, batches = True, {}
read(ENS / "class-verifier-20261209" / "class_join_roster139.py")
read(ENS / "class-verifier-20261209" / "class_verify_roster139.py")
for folder, (klass, ros, part_file) in REPORTS.items():
    print(f"\n{folder}")
    report, roster = json.loads(read(HERE / folder / "class-verify.json.txt")), read(ROS / ros)
    raw = None if part_file is None else read(PARTS / part_file)
    part = None if raw is None else j.r.part_doc(raw)
    entry = {"name": folder, "report": {}, "roster": {"sha256": hashlib.sha256(roster).hexdigest()},
             "part": None if raw is None else {"sha256": hashlib.sha256(raw).hexdigest()}}
    got, why = check(klass, entry, report, roster, part)
    ok &= got is not None
    print("ACCEPTED " + json.dumps({k: v for k, v in got[0].items() if k not in ("name", "report", "roster", "part")})
          if got else f"NOT ACCEPTED {why}")
    for name, x in controls(report, part):
        bad, why = check(klass, entry, x, roster, part)
        ok &= bad is None
        print(f"  control, {name}: " + (f"refused ({why[:90]})" if bad is None else "ACCEPTED, WRONG"))
    if got and klass == "C_stat set A":
        batches[folder] = got
print("\nset A's batches together")
for key in SAME:
    n = len({s[key] for s, _ in batches.values()})
    ok &= n == 1
    print(f"  {key}: {n} value(s)")
names = [m for _, ms in batches.values() for m in ms]
ids = [x["product_identity_sha256"] for _, ms in batches.values() for x in ms.values()]
want = {f"data_b{b}_j{b + 100}.npz" for b in range(1, 2001)}
print(f"  members {len(names)}, distinct {len(set(names))}; product identities {len(ids)}, distinct {len(set(ids))}; "
      f"exactly b1 to b2000: {set(names) == want}")
ok &= len(names) == len(set(names)) == len(ids) == len(set(ids)) and set(names) == want
print("RESULT " + ("PASS" if ok else "FAIL"))
sys.exit(0 if ok else 1)
