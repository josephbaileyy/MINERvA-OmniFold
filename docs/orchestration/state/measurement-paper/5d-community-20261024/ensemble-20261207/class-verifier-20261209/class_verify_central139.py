#!/usr/bin/env python3
"""The class manifest and class report of the 139 central result (DIR 2026-12-22, option 1).

    python3 -I -B class_verify_central139.py --root NEWDIR --out NEWDIR --src FILE [--src FILE ...] [--allow-no-witness]

The class ``central (CV) result`` has one member, ``data_b-_j-.npz``. Its 139 run is member r1 of the refree leg: main
job 63016699, repeat job 63016700, mode reproduction (it was bound to U-A's central, 5beac1b5; `../central139-20261222/
README.md`). ensemble_class_verify.py checks such a member, but its roster is the frozen 135 release's, and no manifest
hook reads that PW. This program supplies those two things and nothing else: every check of the member and of its
repeat is ensemble_class_verify's own, unchanged.

Inputs:
- FETCH, the committed fetch of the refree leg, gives each run's run.json, ensemble_data.done and SHA256SUMS. The two
  done markers give the sha256 of every data file. No digest is typed here except the committed files' own.
- CMODEL, a committed fetch, holds the main run's product.
- each --src is a data file, recognised by its sha256 alone. One that is not a file of these two runs is refused.
- ROSTER is the leg's committed 139 roster. The member's reference is its row's sha256.
The files are written into --root (new) at their paths in the PW, `main/r1/...` and `repeat/r1/...`.

What it refuses (exit 2, no report):
- a run that is not the recorded one: job, mode, definition, class, reference, or a passing verdict;
- a missing main file, or a repeat whose recorded side file or column is not the main run's;
- a product, or the reference, at a digest the frozen 135 release lists (ROSTER139-R1-A-1222's second half);
- C-REPEAT with 0 witnesses compared, unless --allow-no-witness. The verifier asks no witness of a reproduction member,
  so its C-REPEAT would pass with nothing compared. With the flag the verdict line says so.
A witness that is given and does not pass (another product, or the main run's own node) is a failed check, exit 3: the
report and the lines under the verdict give the verifier's reason.
The repeat is the witness when its own product is given. Its side file and column have the main run's recorded sha256s,
so the main run's copies stand in for them; the report names them.

Exit 0 PASS, 2 REFUSED, 3 a check failed (the report is written). The report is ensemble-class-verify/1 with one more
key, ``central139``.
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[6]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "arrays-a-20261210"))
import class_manifest_arrays_a as cm  # noqa: E402
import ensemble_class_verify as v  # noqa: E402

CLASS = "central (CV) result"
MEMBER = "data_b-_j-.npz"
FETCH = HERE.parent / "refree-leg-20261210/receipts/fetch-submit-20261211T182158Z/s.out"
FETCH_SHA = "04c918f96048f4eb2aa00206db295c96618ac0aa95a0eae01f5a79bd233dd5b8"
CMODEL = HERE.parent / "cmodel139-20261222/receipts/fetch-20261222T044854Z/s.out.txt"
CMODEL_SHA = "e3f87f60cc607005b260b40341b7277367a72367597cb38ca6725725eb3e72e4"
ROSTER = HERE.parent / "refree-leg-20261210/rosters/anchor-139.tsv"
ROSTER_SHA = "b8c2a75df13da462f7c65f4fad2573acc361a637144770b61fe73275b2b83339"
MAIN, REPEAT = "main/r1", "repeat/r1"
JOBS = {MAIN: "63016699", REPEAT: "63016700"}
RECORDS = ("run.json", "ensemble_data.done", "SHA256SUMS")
PRODUCT = f"product/{MEMBER}"
SIDE = "product/ensemble-union/data_b-_j-.union.npz"
COLUMN = "product/ensemble-columns/data_b-_j-.w.npz"
Refused = v.Refused


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def block(raw, attempt, name):
    """The bytes of one '== FILE <path> sha256=<hex> bytes=<n>' block of FETCH, at the header's own digest."""
    pat = rb"^== FILE (?:\S*/)?" + re.escape(f"{attempt}/{name}".encode()) + rb" sha256=([0-9a-f]{64}) bytes=(\d+)\n"
    hits = list(re.finditer(pat, raw, re.M))
    if len(hits) != 1:
        raise Refused(f"the fetch has {len(hits)} blocks for {attempt}/{name}, not one")
    body = raw[hits[0].end():hits[0].end() + int(hits[0][2])]
    if sha(body) != hits[0][1].decode():
        raise Refused(f"the fetch's block for {attempt}/{name} is not at its header's sha256")
    return body


def packed(raw, digest):
    """The base64 file at ``digest`` in CMODEL ('== FILE <set> <name> sha256=<hex> bytes=<n>', then base64 lines)."""
    hits = list(re.finditer(rb"^== FILE \S+ \S+ sha256=" + digest.encode() + rb" bytes=\d+\n((?:[A-Za-z0-9+/=]+\n)+)",
                            raw, re.M))
    if len(hits) != 1:
        raise Refused(f"the committed fetch has {len(hits)} files at {digest}, not one")
    body = base64.b64decode(hits[0][1].replace(b"\n", b""), validate=True)
    if sha(body) != digest:
        raise Refused(f"the committed fetch's file is not at {digest}")
    return body


def run_of(fetch, attempt, reference):
    """One run's three records and its data files' digests, checked against what this program is for."""
    raw = {n: block(fetch, attempt, n) for n in RECORDS}
    run, done = (v.strict_json(raw[n], f"{attempt}/{n}") for n in RECORDS[:2])
    want = {"slurm_job": JOBS[attempt], "mode": "reproduction", "definition": "139", "data_classes": [CLASS],
            "reference_sha256": reference, "roster_sha256": ROSTER_SHA, "verdict": "PASS"}
    bad = {k: run.get(k) for k, x in want.items() if run.get(k) != x}
    if bad:
        raise Refused(f"{attempt}: run.json is not the recorded run's: {bad}")
    if not (isinstance(run.get("node"), str) and run["node"]):
        raise Refused(f"{attempt}: run.json names no node")
    products = done.get("products")
    if done.get("verdict") != "PASS" or not isinstance(products, dict) \
            or set(products) != {PRODUCT, SIDE, COLUMN, "run.json"}:
        raise Refused(f"{attempt}: the done marker is not a passing one of the four files")
    if (products["run.json"], done.get("sha256sums_sha256")) != (sha(raw["run.json"]), sha(raw["SHA256SUMS"])):
        raise Refused(f"{attempt}: the done marker does not name its own run.json and SHA256SUMS")
    return {"raw": raw, "node": run["node"], "files": {k: products[k] for k in (PRODUCT, SIDE, COLUMN)}}


def sources(paths, known):
    """{sha256: bytes} of the --src files. A file that no run lists is refused, so a wrong copy is never passed over."""
    got = {}
    for p in paths:
        raw = Path(p).read_bytes()
        if sha(raw) not in known:
            raise Refused(f"--src {p} is at {sha(raw)}, which neither run lists")
        got[sha(raw)] = raw
    return got


def write(root, rel, raw):
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as fh:
        fh.write(raw)


def row_of(attempt, run, reference):
    f = run["files"]
    return {"member": MEMBER, "reference_sha256": reference, "done": f"{attempt}/ensemble_data.done",
            "done_sha256": sha(run["raw"]["ensemble_data.done"]), "product": f"{attempt}/{PRODUCT}",
            "product_sha256": f[PRODUCT], "side": f"{attempt}/{SIDE}", "side_sha256": f[SIDE],
            "column": f"{attempt}/{COLUMN}", "column_sha256": f[COLUMN], "attempt": attempt,
            "rejected_attempts": "-", "rerun_sha256": "-"}


def verify_on(roster, roster_sha, argv):
    """ensemble_class_verify.verify, whole and unchanged, on this roster instead of the frozen one."""
    saved = v.ROSTER, v.ROSTER_SHA
    v.ROSTER, v.ROSTER_SHA = roster, roster_sha
    try:
        return v.verify(v.parse(argv))
    finally:
        v.ROSTER, v.ROSTER_SHA = saved


def build(a):
    roster_raw = v.pinned(ROSTER, ROSTER_SHA, "the 139 roster")
    members = v.roster_members(roster_raw, CLASS)
    if set(members) != {MEMBER}:
        raise Refused(f"the roster's members of {CLASS} are {sorted(members)}, not {MEMBER} alone")
    reference = members[MEMBER]
    fetch = v.pinned(FETCH, FETCH_SHA, "the refree leg's fetch")
    runs = {t: run_of(fetch, t, reference) for t in (MAIN, REPEAT)}
    mf, rf = runs[MAIN]["files"], runs[REPEAT]["files"]
    if (rf[SIDE], rf[COLUMN]) != (mf[SIDE], mf[COLUMN]):
        raise Refused("the repeat's recorded side file or column is not the main run's bit for bit")
    released = set()
    for line in v.pinned(v.ROSTER, v.ROSTER_SHA, "the release roster").decode().split("\n"):
        released.update(c for c in line.split("\t") if v.HEX64.fullmatch(c))
    clash = sorted({reference, mf[PRODUCT], rf[PRODUCT]} & released)
    if clash:
        raise Refused(f"the 135 release lists {clash}")
    have = sources(a.src, {*mf.values(), *rf.values()})
    have.setdefault(mf[PRODUCT], packed(v.pinned(CMODEL, CMODEL_SHA, "the main product's fetch"), mf[PRODUCT]))
    missing = [k for k in (SIDE, COLUMN) if mf[k] not in have]
    if missing:
        raise Refused(f"no --src is the main run's {missing}")
    witness = rf[PRODUCT] in have
    if not witness and not a.allow_no_witness:
        raise Refused("C-REPEAT would compare 0 witnesses: give the repeat's product with --src, or --allow-no-witness")
    a.root.mkdir()
    a.out.mkdir()
    for t in (MAIN, REPEAT) if witness else (MAIN,):
        for n, raw in runs[t]["raw"].items():
            write(a.root, f"{t}/{n}", raw)
        for k, d in runs[t]["files"].items():
            write(a.root, f"{t}/{k}", have[d])
    man = cm.tsv(v.MANIFEST_SCHEMA, v.MANIFEST_COLUMNS, [row_of(MAIN, runs[MAIN], reference)])
    cm.write_new(a.out / "class-manifest.tsv", man)
    argv = ["--class", CLASS, "--manifest", str(a.out / "class-manifest.tsv"), "--expect-manifest-sha256",
            sha(man.encode()), "--root", str(a.root), "--report", str(a.out / "class-verify.json")]
    if witness:
        rep = cm.tsv(v.REPEATS_SCHEMA, v.REPEATS_COLUMNS, [row_of(REPEAT, runs[REPEAT], reference)])
        cm.write_new(a.out / "class-repeats.tsv", rep)
        argv += ["--repeats", str(a.out / "class-repeats.tsv"), "--expect-repeats-sha256", sha(rep.encode())]
    report = verify_on(ROSTER, ROSTER_SHA, argv)
    n = len(report["C-REPEAT"]["witnesses"])
    if report["C-REPEAT"]["pass"] and n != int(witness):
        raise Refused(f"C-REPEAT passed with {n} passing witnesses, not {int(witness)}")
    nodes = runs[MAIN]["node"], runs[REPEAT]["node"]
    report["central139"] = {
        "definition": "139", "witness_given": witness, "witnesses_passed": n,
        "main": {"attempt": MAIN, "slurm_job": JOBS[MAIN], "node": nodes[0]},
        "repeat": {"attempt": REPEAT, "slurm_job": JOBS[REPEAT], "node": nodes[1]},
        "repeat_on_a_different_node": nodes[0] != nodes[1],
        "main_run_copies_used_for_the_repeat": {k: rf[k] for k in (SIDE, COLUMN)} if witness else {},
        "why_copies": "the repeat's recorded sha256s of these files are the main run's" if witness else None,
        "sources": {str(p.relative_to(HERE.parent)) if p.is_relative_to(HERE.parent) else str(p): d for p, d in
                    ((FETCH, FETCH_SHA), (CMODEL, CMODEL_SHA), (ROSTER, ROSTER_SHA))}}
    return report


def main(argv=None):
    ap = argparse.ArgumentParser(allow_abbrev=False)
    ap.add_argument("--root", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--src", type=Path, action="append", default=[])
    ap.add_argument("--allow-no-witness", action="store_true")
    a = ap.parse_args(argv)
    try:
        for p in (a.root, a.out):
            if os.path.lexists(p):
                raise Refused(f"{p} exists")
        report = build(a)
        v.publish_report(a.out / "class-verify.json", json.dumps(report, indent=1, sort_keys=True) + "\n")
    except (Refused, cm.Refused, v.Incomplete, OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        print(f"REFUSED: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 2
    c, r, x = report["C-COMPLETE"], report["C-REPEAT"], report["central139"]
    ok = c["pass"] and r["pass"]
    said = ("0 witnesses, nothing compared" if not x["witness_given"] else
            "1 witness compared" if x["witnesses_passed"] else
            "its witness was compared or refused, and did not pass")
    print(f"CENTRAL139 {'PASS' if ok else 'FAIL'}: C-COMPLETE {c['n_verified']}/{c['n_roster']}, C-REPEAT "
          f"{'PASS' if r['pass'] else 'FAIL'} ({said}); main on {x['main']['node']}, repeat on {x['repeat']['node']}")
    for k, why in {**report["failed"], **r["failed"]}.items():
        print(f"  {k}: {why}")
    return 0 if ok else 3


if __name__ == "__main__":
    sys.exit(main())
