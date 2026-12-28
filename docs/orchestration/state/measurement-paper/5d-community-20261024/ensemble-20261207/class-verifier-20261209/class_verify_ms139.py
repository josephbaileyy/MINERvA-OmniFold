#!/usr/bin/env python3
"""The class report of the 139 model spread: 6 members and their 6 repeats.

    python3 -I -B class_verify_ms139.py --copy DIR --root NEWDIR --out NEWDIR

class_verify_roster139.py --kind B checks this class. It needs the class's 60 files in one folder, a manifest and a table of
the repeats. This program supplies those and calls it. Every check of a member or a repeat is the verifier's own code.

One thing differs from the verifier's command line. It takes ONE --expect-validation-sha256, and this class has two by
design (DIR-RULING-MS139-VALIDATION-1218; ../model-spread-139-20261218/README.md): the four data members were run against
the 135 run's ms_genie_mec, the two closure members against its ms_closure_nuwro. So each record is checked against the pin of its
own row in TABLE, the table the job ran. A record with the other row's validation fails.

Where the files come from (12 runs of 5 files: product, side file, run record, SHA256SUMS, done marker):
- FETCH, the committed fetch of the run. Its MANIFEST section gives every file's sha256 and size; it prints the 12 run records.
- CMODEL, a committed fetch, holds the 6 main products.
- --copy is the home copy of the run's folder. Every file in it must be one of the 60, at its own path and sha256.
- A repeat's side file that is in none of them is taken from the main run, if FETCH lists it at the main run's sha256. The report
  names these files.
All files are written into --root (new) at their paths in the run's folder.

Exit 0 PASS, 2 REFUSED (no report), 3 a check failed (the report is written). The report is ensemble-class-verify/1 with one
more key, ``ms139``; its ``validation_sha256`` is the pin of each member, not one value.
"""
from __future__ import annotations

import argparse
import copy
import json
import os
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import class_verify_central139 as c139  # noqa: E402
import class_verify_roster139 as r139  # noqa: E402

v, cm, sha = r139.v, c139.cm, c139.sha
Refused = v.Refused

CLASS = "model spread"
MS = HERE.parent / "model-spread-139-20261218"
FETCH = MS / "receipts/fetch-submit-20261220T115041Z/s.out.txt"
FETCH_SHA = "a0380cacc02f48d5bfe5345237338c12d46422107d118ff5a50cec5b1555fd34"
TABLE = MS / "tables/model-spread-139.json"
TABLE_SHA = "da036e67966053c9ef37b23cb3ab9113152b575c83a8b18c9afbbd84317a5dd1"
ROSTER = MS / "rosters/model-spread-139.tsv"
ROSTER_SHA = "eb57f824e6513c7af886072c1f892d8f51deb1ac65b7e67c1357ebf21ef478de"
INPUTS = MS / "ms139-inputs.json"
INPUTS_SHA = "1d83247709485026ea64c2b2e2e30507749d3483dfd69cc3db577a2f57fc7ee9"
CMODEL, CMODEL_SHA = c139.CMODEL, c139.CMODEL_SHA
#: the wrapper code the run was launched with: the pins of ../model-spread-139-20261218/login_ms.sh, by file name
CODE = {
    "ens_capture.py": "5bd80211121a10fcd62bb0040da802c672e95a380351636064ea078900b78b1f",
    "ens_pvl_unfold.py": "4acaf5d7b410a4df1271b1e63ac6b11e212bd2a76f64d9da65b0e727d296ff0b",
    "ensemble_common.py": "6ea6b9feda843707254f98f59614c9ab829754a84ac53866fc0a1e666587ea70",
    "ensemble_data.py": "cbf4d99c61b1dd98540723129a087766350d3ca06bc4b97e2bf7108c75a7eac6",
    "ess_capture.py": "4755681f6ba8bd5060fe6ed4902e940b71e3b641d87c978a1f8016faaec468da",
    "evw5d.py": "f6f5bbb5ea1c0c7a704dfcd64e1f214c587db1e64db3d9c9ae4e943ac01ad990",
}
PASSES = ("main", "repeat")
N_MEMBERS = 6


def table_rows(raw):
    """{attempt: (member, its validation's sha256)} of the table the job ran."""
    out = {}
    for a in v.strict_json(raw, "the table")["attempts"]:
        head = a["cmd"][:a["cmd"].index("--")]
        if head.count("--expect-validation-sha256") != 1:
            raise Refused(f"{a['attempt']}: its command does not have one --expect-validation-sha256")
        pin = head[head.index("--expect-validation-sha256") + 1]
        if not v.HEX64.fullmatch(pin):
            raise Refused(f"{a['attempt']}: its validation pin is not 64 hex")
        out[a["attempt"]] = (a["product"], pin)
    if len(out) != N_MEMBERS or len({m for m, _ in out.values()}) != N_MEMBERS:
        raise Refused(f"the table does not have {N_MEMBERS} attempts of {N_MEMBERS} members")
    return out


def listing(raw):
    """{path in the run's folder: (sha256, bytes)} from FETCH's MANIFEST section, which ends the fetch."""
    parts = raw.decode().split("\n== MANIFEST (every file under PW except the deploy)\n")
    if len(parts) != 2:
        raise Refused(f"the fetch has {len(parts) - 1} MANIFEST sections, not one")
    lines = parts[1].split("\n")
    if lines[-1] != "" or not re.fullmatch(r"end=\S+ rc=0", lines[-2]):
        raise Refused("the fetch does not end with rc=0 after its MANIFEST")
    out = {}
    for line in lines[:-2]:
        m = re.fullmatch(r"([0-9a-f]{64})\t(\d+)\t(\S+)", line)
        if m is None or m[3] in out:
            raise Refused(f"the fetch's MANIFEST has a line that is not one new file: {line[:80]!r}")
        out[m[3]] = (m[1], int(m[2]))
    return out


def run_files(files, attempt, member):
    """The 5 files of one run by their part, from the fetch's listing. Any other file in the run's folder is refused."""
    names = sorted(p[len(attempt) + 1:] for p in files if p.startswith(attempt + "/"))
    done = [n for n in names if n.endswith(".done")]
    stem = done[0][:-len(".done")] if len(done) == 1 else None
    want = {"product": member, "side": f"ensemble-union/{member[:-len('.npz')]}.union.npz", "done": f"{stem}.done",
            "sums": f"{stem}.SHA256SUMS", "record": f"ensemble-union/{stem}.json"}
    if stem is None or sorted(want.values()) != names:
        raise Refused(f"{attempt}: the fetch lists {names}, not the 5 files of one run")
    return {k: f"{attempt}/{n}" for k, n in want.items()}


def copied(root, wanted):
    """{path: bytes} of the home copy. A file that is not one of the 60, or is not at its sha256, is refused."""
    got = {}
    for p in sorted(root.rglob("*")):
        if p.is_symlink() or not (p.is_dir() or p.is_file()):
            raise Refused(f"--copy holds {p}, which is not a plain file")
        if p.is_dir():
            continue
        rel = p.relative_to(root).as_posix()
        raw = p.read_bytes()
        if rel not in wanted:
            raise Refused(f"--copy holds {rel}, which is not one of the class's files")
        if sha(raw) != wanted[rel][0]:
            raise Refused(f"--copy's {rel} is at {sha(raw)}, not the fetch's {wanted[rel][0]}")
        got[rel] = raw
    return got


def gather(copy_dir, fetch, runs, files):
    """({path: bytes} of all 60 files, the repeats' files taken from the main run)."""
    wanted = {p: files[p] for run in runs.values() for p in run["files"].values()}
    got = copied(copy_dir, wanted)
    cmodel = v.pinned(CMODEL, CMODEL_SHA, "the main products' fetch")
    from_main = []
    for (which, name), run in runs.items():
        for part, p in run["files"].items():
            if p in got:
                continue
            if part == "record":
                got[p] = c139.block(fetch, run["attempt"], p[len(run["attempt"]) + 1:])
            elif part == "product" and which == "main":
                got[p] = c139.packed(cmodel, wanted[p][0])
            elif part == "side" and which == "repeat":
                twin = runs["main", name]["files"]["side"]
                if wanted[twin] != wanted[p]:
                    raise Refused(f"{p} is missing, and the main run's side file is not the same file")
                if twin not in got:
                    raise Refused(f"{p} and the main run's side file are missing")
                got[p] = got[twin]
                from_main.append(p)
            else:
                raise Refused(f"{p} is in none of the sources")
            # c139.block and c139.packed check a file against its own header; this is the listing's sha256
    for p, (digest, size) in wanted.items():
        if (sha(got[p]), len(got[p])) != (digest, size):
            raise Refused(f"{p} is at {sha(got[p])} with {len(got[p])} bytes, not the listing's {digest}, {size}")
    return got, sorted(from_main)


def manifest_row(run, files):
    f = run["files"]
    return {"member": run["member"], "reference_sha256": "-", "done": f["done"], "done_sha256": files[f["done"]][0],
            "product": f["product"], "product_sha256": files[f["product"]][0], "side": f["side"],
            "side_sha256": files[f["side"]][0], "column": "-", "column_sha256": "-", "attempt": run["attempt"],
            "rejected_attempts": "-", "rerun_sha256": "-"}


def verify_with(pins, argv):
    """class_verify_roster139.verify, whole and unchanged, but each record against its own row's validation pin."""
    saved = r139.check_free_b

    def check_free_b(run, roster_row, a, entries, what="the run record"):
        own = copy.copy(a)
        own.expect_validation_sha256 = pins[f"{roster_row['stem']}.npz"]
        return saved(run, roster_row, own, entries, what)

    r139.check_free_b = check_free_b
    try:
        return r139.verify(r139.parse(argv))
    finally:
        r139.check_free_b = saved


def build(a):
    fetch = v.pinned(FETCH, FETCH_SHA, "the run's fetch")
    table = table_rows(v.pinned(TABLE, TABLE_SHA, "the run's table"))
    files = listing(fetch)
    runs = {(w, n): {"attempt": f"{w}/{n}", "member": m, "files": run_files(files, f"{w}/{n}", m)}
            for w in PASSES for n, (m, _) in table.items()}
    got, from_main = gather(a.copy, fetch, runs, files)
    a.root.mkdir()
    a.out.mkdir()
    for p, raw in got.items():
        c139.write(a.root, p, raw)
    man = cm.tsv(v.MANIFEST_SCHEMA, v.MANIFEST_COLUMNS, [manifest_row(r, files) for (w, _), r in runs.items() if w == "main"])
    rep = cm.tsv(v.REPEATS_SCHEMA, v.REPEATS_COLUMNS, [manifest_row(r, files) for (w, _), r in runs.items() if w == "repeat"])
    cm.write_new(a.out / "class-manifest.tsv", man)
    cm.write_new(a.out / "class-repeats.tsv", rep)
    cm.write_new(a.out / "code-pins.json", json.dumps(CODE, indent=1, sort_keys=True) + "\n")
    pins = dict(table.values())
    report = verify_with(pins, [
        "--kind", "B", "--class", CLASS, "--definition", "139", "--root", str(a.root),
        "--manifest", str(a.out / "class-manifest.tsv"), "--expect-manifest-sha256", sha(man.encode()),
        "--repeats", str(a.out / "class-repeats.tsv"), "--expect-repeats-sha256", sha(rep.encode()),
        "--roster-139", str(ROSTER), "--expect-roster-sha256", ROSTER_SHA,
        "--input-manifest", str(INPUTS), "--expect-input-manifest-sha256", INPUTS_SHA,
        "--expect-validation-sha256", next(iter(pins.values())),        # verify() needs one; verify_with replaces it
        "--expect-code-sha256", str(a.out / "code-pins.json"), "--report", str(a.out / "class-verify.json")])
    if report["C-REPEAT"]["pass"] and len(report["C-REPEAT"]["witnesses"]) != N_MEMBERS:
        raise Refused(f"C-REPEAT passed with {len(report['C-REPEAT']['witnesses'])} repeats, not {N_MEMBERS}")
    if report["C-COMPLETE"]["pass"] and set(report["members"]) != set(pins):
        raise Refused("C-COMPLETE passed with other members than the table's")
    report["validation_sha256"] = pins
    report["ms139"] = {
        "files": len(got), "repeat_files_taken_from_the_main_run": from_main,
        "why": "the fetch lists them at the main run's sha256",
        "sources": {p.relative_to(HERE.parent).as_posix() if p.is_relative_to(HERE.parent) else str(p): d for p, d in
                    ((FETCH, FETCH_SHA), (CMODEL, CMODEL_SHA), (TABLE, TABLE_SHA), (ROSTER, ROSTER_SHA),
                     (INPUTS, INPUTS_SHA))}}
    return report


def main(argv=None):
    ap = argparse.ArgumentParser(allow_abbrev=False)
    ap.add_argument("--copy", type=Path, required=True)
    ap.add_argument("--root", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    try:
        for p in (a.root, a.out):
            if os.path.lexists(p):
                raise Refused(f"{p} exists")
        if not a.copy.is_dir():
            raise Refused(f"--copy {a.copy} is not a folder")
        report = build(a)
        v.publish_report(a.out / "class-verify.json", json.dumps(report, indent=1, sort_keys=True) + "\n")
    except (Refused, cm.Refused, v.Incomplete, OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        print(f"REFUSED: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 2
    c, r = report["C-COMPLETE"], report["C-REPEAT"]
    ok = c["pass"] and r["pass"]
    print(f"MS139 {'PASS' if ok else 'FAIL'}: C-COMPLETE {'PASS' if c['pass'] else 'FAIL'} {c['n_verified']}/{c['n_roster']}, "
          f"C-REPEAT {'PASS' if r['pass'] else 'FAIL'} {len(r['witnesses'])}/{N_MEMBERS}")
    for k, why in {**report["failed"], **r["failed"]}.items():
        print(f"  {k}: {why}")
    if "code_error" in report:
        print(f"  code: {report['code_error']}")
    return 0 if ok else 3


if __name__ == "__main__":
    sys.exit(main())
