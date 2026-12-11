#!/usr/bin/env python3
"""The class verifier hook for the laterals: §8 run 3's PW, written as the class manifest and repeats TSVs for
ensemble_class_verify.py (the director's ruling, 2026-12-11: a `latredump` verify mode, approved as designed).

    python3 -I -B class_manifest_latredump.py --pw PW --class laterals --out DIR

The laterals class (C_lat, 10 members) was captured by the §8 lateral re-dump's run 3
(`../lateral-redump-20261209/`, README "Run 3 passed"): PW `ensemble-latredump-20261210b`, jobs 62963094 (dump),
62963095 (main), 62963096 (repeat), every endpoint's (iv) C-BIND PASS and C-REPEAT PASS. Its re-unfolds ran under the
data wrapper `ensemble_data.py`, so each endpoint's output directory has the (A) layout the arrays-a hook reads
(``class_manifest_arrays_a.files_of``): `ensemble_data.done`, the product, one union side file, one column.

This hook reads ONLY the driver's records and the members' done markers in the PW. Every record is PINNED: the three
run records at the sha256 the committed run-3 fetch holds (`RECORDS`, from
`run3-fetch-20261210T204139Z/s.out`), and the table at the sha256 the latredump login bound (`TABLE_SHA`,
latredump_login.sh's TSPEC). Then, for each of the table's ten endpoints, in table order:
- the main and repeat records each name it once, with step rc 0 and (iv) PASS, on two different named nodes in two
  different Slurm jobs; c-repeat.json's row for it passes;
- its manifest row: member = the table's reference file name, reference_sha256 = its pin, attempt `main/<E>`;
- its witness row: attempt `repeat/<E>` (every endpoint was repeated, so every member has a witness).
Anything else refuses (exit 2); nothing is left out or substituted (the PW is one finished run). rejected_attempts
and rerun_sha256 are "-" (an (A) class; each endpoint ran once per pass). The output files and the printed lines are
exactly class_manifest_arrays_a's, so verify_guard checks them the same way.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "arrays-a-20261210"))
import class_manifest_arrays_a as cm  # noqa: E402

CLASS = "laterals"
PW_NAME = "ensemble-latredump-20261210b"            # run 3's PW (lateral-redump README, "Run 3 passed")
PW_PATH = f"/pscratch/sd/j/josephrb/{PW_NAME}"      # as run 3's records name it (they are pinned, so this is too)
FETCH = "lateral-redump-20261209/run3-fetch-20261210T204139Z/s.out"
#: the run records at the bytes the committed run-3 fetch holds (FETCH's '== FILE' blocks)
RECORDS = {"main/main-run.json": "14eb944094003ccbc485a3096f2a294a5db7eeb4d656b06f305ea6f68a3d4efc",
           "repeat/repeat-run.json": "79ac69c0c5ce370e5fb217332fe34d28273d238dd0d547c80500a1fd25af5802",
           "repeat/c-repeat.json": "f01281afab28a5d257010632e9dd54cdcf41830fdd97e023f464c2a3b85b37bb"}
RUN_SCHEMA = "ensemble-latredump-run/1"
CREPEAT_SCHEMA = "ensemble-latredump-c-repeat/1"
TABLE_REL = ("deploy/wrapper/docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/"
             "lateral-redump-20261209/tables/latredump.json")
TABLE_SHA = "1bbb5fc0297a1d0d207dd6e7cb6c04746600b5dfb05a13f4b19f9eab86dce959"   # latredump_login.sh TSPEC
N_ENDPOINTS = 10
Refused = cm.Refused
obj = cm.obj


def pinned(pw: Path, rel: str, digest: str) -> dict:
    path = pw / rel
    if cm.sha256(path) != digest:                    # cm.load refuses a symlink or a non-file before parsing
        raise Refused(f"{path} is not the record the committed run-3 fetch holds ({digest})")
    return cm.load(path)


def step_ok(row: dict) -> bool:
    return obj(row.get("step")).get("rc") == 0 and obj(row.get("test_iv")).get("pass") is True


def build(pw: Path) -> tuple[list[dict], list[dict]]:
    main = pinned(pw, "main/main-run.json", RECORDS["main/main-run.json"])
    rep = pinned(pw, "repeat/repeat-run.json", RECORDS["repeat/repeat-run.json"])
    crep = pinned(pw, "repeat/c-repeat.json", RECORDS["repeat/c-repeat.json"])
    want_table = {"path": f"{PW_PATH}/{TABLE_REL}", "sha256": TABLE_SHA}
    for rec, which in ((main, "main"), (rep, "repeat")):
        if not (rec.get("schema") == RUN_SCHEMA and rec.get("pass") == which and rec.get("pass_all") is True
                and rec.get("table") == want_table):
            raise Refused(f"the {which} record is not a passing {which} pass over the bound table")
    if not (crep.get("schema") == CREPEAT_SCHEMA and crep.get("pass") is True):
        raise Refused("c-repeat.json is not a passing C-REPEAT")
    table = pinned(pw, TABLE_REL, TABLE_SHA)
    ends = table.get("endpoints")
    names = [obj(e).get("endpoint") for e in ends] if isinstance(ends, list) else []
    if len(names) != N_ENDPOINTS or len(set(names)) != N_ENDPOINTS or not all(
            isinstance(n, str) and cm.NAME.fullmatch(n) for n in names):
        raise Refused(f"the table's endpoints {names} are not {N_ENDPOINTS} plain, unique names")
    for rec, what in ((main, "main"), (rep, "repeat"), (crep, "c-repeat")):
        if sorted(obj(rec.get("endpoints"))) != sorted(names):
            raise Refused(f"the {what} record's endpoints are not the table's")
    jobs = [main.get("slurm_job"), rep.get("slurm_job")]
    if not all(isinstance(j, str) and j for j in jobs) or jobs[0] == jobs[1]:
        raise Refused(f"the main and repeat passes are not two named Slurm jobs: {jobs}")
    rows, reps = [], []
    for e, name in zip(ends, names):
        m, r, c = main["endpoints"][name], rep["endpoints"][name], crep["endpoints"][name]
        nodes = [obj(m).get("node"), obj(r).get("node")]
        if not (step_ok(obj(m)) and step_ok(obj(r)) and all(isinstance(n, str) and n for n in nodes)
                and nodes[0] != nodes[1] and obj(c).get("pass") is True and obj(c).get("nodes") == nodes
                and obj(c).get("jobs") == jobs):
            raise Refused(f"{name}: its main and repeat steps, nodes or C-REPEAT row do not all pass")
        ref = obj(e.get("reference"))
        ref_name, ref_sha = ref.get("name"), ref.get("sha256")
        if not (isinstance(ref_name, str) and cm.NAME.fullmatch(ref_name) and ref_name.endswith(".npz")
                and cm.HEX.fullmatch(str(ref_sha))):
            raise Refused(f"{name}: the table's reference {ref!r} is not a plain .npz name with a sha256")
        row = cm.files_of(pw, f"main/{name}", ref_name)
        rows.append({"member": ref_name, "reference_sha256": ref_sha, **row,
                     "rejected_attempts": "-", "rerun_sha256": "-"})
        wit = cm.files_of(pw, f"repeat/{name}", ref_name)
        reps.append({"member": ref_name, **{k: wit[k] for k in cm.REPEATS_COLUMNS if k != "member"}})
    return rows, reps


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(allow_abbrev=False)
    ap.add_argument("--pw", type=Path, required=True)
    ap.add_argument("--class", dest="cls", required=True, choices=(CLASS,))
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    try:
        pw = a.pw.resolve()
        if pw.name != PW_NAME:
            raise Refused(f"{pw} is not run 3's PW {PW_NAME}")
        rows, reps = build(pw)
        a.out.mkdir(parents=True, exist_ok=True)
        man, rep = a.out / "class-manifest.tsv", a.out / "class-repeats.tsv"
        for path, text in ((man, cm.tsv(cm.MANIFEST_SCHEMA, cm.MANIFEST_COLUMNS, rows)),
                           (rep, cm.tsv(cm.REPEATS_SCHEMA, cm.REPEATS_COLUMNS, reps))):
            with path.open("x", encoding="ascii") as fh:
                fh.write(text)
        ms, rs = cm.sha256(man), cm.sha256(rep)
        print(json.dumps({"members": len(rows), "witnesses": len(reps), "manifest": f"{man}:{ms}",
                          "repeats": f"{rep}:{rs}"}))
        print(" ".join(["python3", "-I", "-B", str(cm.VERIFIER), "--class", a.cls, "--manifest", str(man),
                        "--expect-manifest-sha256", ms, "--root", str(pw), "--repeats", str(rep),
                        "--expect-repeats-sha256", rs, "--report", str(a.out / "class-verify.json")]))
        return 0
    except (Refused, OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        print(f"STOP: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
