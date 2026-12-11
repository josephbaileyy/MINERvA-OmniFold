"""ENSEMBLE §7 item 1 (A), the universes class: its member table, generated from committed records only.

    python3 -I make_arrays_a_tables.py --repo <checkout> --commit <40-hex main commit> \
        --producer <40-hex universes code set> --out tables

One member per universe, 175 in all: the class's frozen roster is RELEASE-MANIFEST.tsv's `universes` x
`fine-grid unfold` rows (ENSEMBLE §1, "The frozen roster file"). Every value comes from a file committed at --commit,
read with `git show <commit>:<path>`, through the pilot generator's own functions (`make_pilot_tables`, imported, not
copied):
- the producer argv: `s1/tasks-pilot.tsv` lines 3-9 and `s1/tasks-prod.tsv` lines 2-17 (ENSEMBLE §1's roster lines),
  each line CUT to one universe (§1, "One member per run"), every protected input re-pointed to its STAGED copy;
- each reference product (`s1/readout/s1_assembly/S1_<universe>.npz`): its sha256 and meta;
- the staged copies' digests: the merged staging receipt (RECEIPT rows) and, for the 100 Flux universes, the flux
  addendum's receipt (required here: the pilot's "deferred" route is not offered);
- the code set: every `*.py` of each reference's `code_sha256` must hash, at --producer, to the recorded digest.

It refuses, writing nothing, if the roster is not exactly the manifest's 175 universes rows (by product name AND
sha256), if a task line runs another writer or names a universe twice, if any read the wrapper pins is not a RECEIPT row
with that sha256, if a reference's input digests differ from the task's pins, if --producer does not reproduce a
reference's code digests, or if any path an attempt reads or writes lies under one of the 36 cov2d protected paths.

Writes `<out>/arrays-a-universes.json` (schema `ensemble-arrays-a/1`) and, per member, the inputs the wrapper reads
(`<out>/attempts/<name>/argv.json`, `relocation.json`, and `read-pins.json` for a Flux universe), so the job deploys
committed bytes only. Each member's "cmd" carries pilot-c's placeholders: {W} the wrapper checkout, {PROD} the
producer clone, {TABLE} the kinematics table, {OUT} the member's fresh output directory, {ROOT} the output root.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import re
import sys
from pathlib import Path

import numpy as np

HERE_DIR = Path(__file__).resolve().parent
PILOT_DIR = HERE_DIR.parent / "pilot-20261208"
if str(PILOT_DIR) not in sys.path:
    sys.path.insert(0, str(PILOT_DIR))
import make_pilot_tables as mpt  # noqa: E402

SCHEMA = "ensemble-arrays-a/1"
CLASS = "universes"
WRITER = "s5p_universe"
DTYPE = "float32"                                   # ENSEMBLE §3.2 (Joseph)
N_MEMBERS = 175                                     # ENSEMBLE §1 table and RELEASE-MANIFEST.tsv
PAPER = mpt.PAPER
ENS = mpt.ENS
HERE = f"{ENS}/arrays-a-20261210"
MANIFEST = f"{PAPER}/release-finegrid-20261207/RELEASE-MANIFEST.tsv"
MANIFEST_SHA = "c4b08f33001a0370cde594863b0084668afd89205c0e3c064d24bbd142bc4a4b"   # ENSEMBLE §1
FLUX_RECEIPT = f"{ENS}/staging-20261208/flux-addendum-20261208/run-20261208T163624Z/d.out"
PROD_TASKS = f"{PAPER}/s1/tasks-prod.tsv"
#: ENSEMBLE §1: `s1/tasks-pilot.tsv:3-9`, `s1/tasks-prod.tsv:2-17` (line 2 of tasks-pilot is CV: not a universe)
ROSTER_LINES = ((mpt.UNI_TASKS, range(3, 10)), (PROD_TASKS, range(2, 18)))
#: pilot-c's stage namespace, as separate pairs in this order (pilot-c's check_input_roots)
INPUT_ROOTS = tuple(f"{mpt.S}/{d}" for d in ("inputs", "bank", "bank_detector", "inputs-flux"))
Refused = mpt.Refused


def manifest_roster(repo, commit) -> dict[str, str]:
    """The frozen roster: product file name -> sha256, from the manifest's universes fine-grid rows."""
    raw = mpt.show(repo, commit, MANIFEST, binary=True)
    if hashlib.sha256(raw).hexdigest() != MANIFEST_SHA:
        raise Refused(f"{MANIFEST} at {commit} is not {MANIFEST_SHA}")
    lines = raw.decode().splitlines()
    head = lines[0].split("\t")
    col = {k: head.index(k) for k in ("ensemble", "content", "file_name", "sha256")}
    out = {}
    for line in lines[1:]:
        f = line.split("\t")
        if f[col["ensemble"]] == CLASS and f[col["content"]] == "fine-grid unfold":
            if f[col["file_name"]] in out:
                raise Refused(f"the manifest lists {f[col['file_name']]} twice")
            out[f[col["file_name"]]] = f[col["sha256"]]
    if len(out) != N_MEMBERS:
        raise Refused(f"the manifest has {len(out)} {CLASS} fine-grid rows, not {N_MEMBERS}")
    return out


def roster_universes(repo, commit) -> list[tuple[str, int, str, list[str]]]:
    """(task file, line, universe, the line's argv) for each universe, in roster order; each universe once."""
    out, seen = [], set()
    for path, lines in ROSTER_LINES:
        for line in lines:
            argv = mpt.task_argv(repo, commit, path, line, WRITER)
            for u in mpt.option(argv, "--universes").split(","):
                if not re.fullmatch(r"[A-Za-z0-9_]+:\d+", u) or u in seen:
                    raise Refused(f"{path}:{line}: universe {u!r} is malformed or repeated")
                seen.add(u)
                out.append((path, line, u, argv))
    return out


def one_universe(argv: list[str], universe: str) -> list[str]:
    """The task line's argv with --universes cut to ONE universe (ENSEMBLE §1, "One member per run")."""
    hits = [i for i, tok in enumerate(argv) if tok == "--universes"]
    if len(hits) != 1:
        raise Refused(f"--universes occurs {len(hits)} times")
    return [*argv[:hits[0] + 1], universe, *argv[hits[0] + 2:]]


def build(repo, commit, producer):
    rows = mpt.receipt(repo, commit)
    roots = mpt.fence(repo, commit)
    flux_row = mpt.receipt(repo, commit, FLUX_RECEIPT, expect=None).get(mpt.STAGED[mpt.ORIG_FLUX])
    if flux_row is None or flux_row["sha256"] != mpt.FLUX_SHA:
        raise Refused(f"{FLUX_RECEIPT} has no RECEIPT row for {mpt.STAGED[mpt.ORIG_FLUX]} with sha256 {mpt.FLUX_SHA}")
    rows = {**rows, mpt.STAGED[mpt.ORIG_FLUX]: flux_row}
    roster = manifest_roster(repo, commit)
    members, files = [], {}
    for path, line, universe, line_argv in roster_universes(repo, commit):
        name = f"S1_{universe.replace(':', '_')}"
        ref_path = f"{mpt.REFS}/{name}.npz"
        raw = mpt.show(repo, commit, ref_path, binary=True)
        ref_sha = hashlib.sha256(raw).hexdigest()
        if roster.get(f"{name}.npz") != ref_sha:
            raise Refused(f"{name}: not a {CLASS} row of the frozen roster with sha256 {ref_sha}")
        meta = json.loads(str(np.load(io.BytesIO(raw), allow_pickle=False)["meta"]))
        argv = mpt.restage(one_universe(line_argv, universe))
        npz_pin, bkg_pin = mpt.option(argv, "--expect-npz-sha256"), mpt.option(argv, "--expect-bkg-sha256")
        if (npz_pin, bkg_pin) != (meta["input_npz_sha256"], meta["bkg_dump_sha256"]):
            raise Refused(f"{name}: the task's input pins are not the reference's")
        bank = mpt.option(argv, "--bank")
        reads = {mpt.option(argv, "--npz"): npz_pin, mpt.option(argv, "--bkg"): bkg_pin, f"{bank}/cv.npz": mpt.CV_SHA}
        wdir = mpt.option(argv, "--weights-dir") if "--weights-dir" in argv else bank
        tag = universe.replace(":", "_")
        for key, digest in meta["bank_weight_sha256"].items():
            reads[f"{wdir}/{tag}_{key}.npy"] = digest
        if meta["bank"] != mpt.ORIG_BANK or meta["flux_universe_file"] != mpt.ORIG_FLUX:
            raise Refused(f"{name}: the saved path fields are not the originals the relocation maps")
        relocation = {"bank": {meta["bank"]: bank},
                      "flux_universe_file": {meta["flux_universe_file"]: mpt.option(argv, "--flux-universe-file")}}
        read_pins = {}
        if universe.startswith("Flux:"):
            read_pins = {mpt.option(argv, "--flux-universe-file"): mpt.FLUX_SHA}
            reads[mpt.STAGED[mpt.ORIG_FLUX]] = mpt.FLUX_SHA
        for p in [*reads, *read_pins, *(t for t in argv if t.startswith("/"))]:
            if mpt.fenced(p, roots):
                raise Refused(f"{name}: {p} lies under a cov2d protected path")
        for p, digest in reads.items():
            row = rows.get(p)
            if row is None or row["sha256"] != digest:
                raise Refused(f"{name}: {p} is not a staging RECEIPT row with sha256 {digest}")
        code = mpt.code_set(repo, commit, producer, meta)
        base = f"{HERE}/tables/attempts/{name}"
        inputs = {f"{base}/argv.json": argv, f"{base}/relocation.json": relocation}
        cmd = [f"{{W}}/{mpt.WRAPPER}", "--writer", WRITER, "--argv-json", f"{{W}}/{base}/argv.json",
               "--reference", f"{{W}}/{ref_path}", "--expect-reference-sha256", ref_sha,
               "--table", "{TABLE}", "--dtype", DTYPE, "--out", "{OUT}", "--out-root", "{ROOT}",
               "--relocation", f"{{W}}/{base}/relocation.json"]
        if read_pins:
            inputs[f"{base}/read-pins.json"] = read_pins
            cmd += ["--read-pins", f"{{W}}/{base}/read-pins.json"]
        for r in INPUT_ROOTS:
            cmd += ["--input-root", r]
        cmd += ["--producer-repo", "{PROD}"]
        files.update({k: json.dumps(v, indent=1, sort_keys=True) + "\n" for k, v in inputs.items()})
        members.append({
            "name": name, "universe": universe, "task_line": f"{path}:{line}", "writer": WRITER, "dtype": DTYPE,
            "producer_commit": producer, "producer_argv": argv, "reference": ref_path, "reference_sha256": ref_sha,
            "relocation": relocation, "read_pins": read_pins, "cmd": cmd,
            "inputs_sha256": {k: hashlib.sha256(files[k].encode()).hexdigest() for k in sorted(inputs)},
            "reads_receipted": {p: rows[p] for p in sorted(reads)}, "code_sha256": code,
            # C-REPEAT (§6): the product by check_rerun, every other file bit for bit (pilot-c's rule)
            "repeat": {"record": "run.json", "products": ["product/*.npz"],
                       "bitwise": ["product/ensemble-columns/*.npz", "product/ensemble-union/*.npz"]}})
    if sorted(f"{m['name']}.npz" for m in members) != sorted(roster):
        raise Refused("the task lines' universes are not the frozen roster's")
    first = members[0]
    make_table = [f"{{W}}/{mpt.WRAPPER}", "--writer", WRITER, "--argv-json", f"{{W}}/{HERE}/tables/attempts/{first['name']}/argv.json",
                  "--table", "{TABLE}", "--make-table", "--out-root", "{ROOT}"]
    for r in INPUT_ROOTS:
        make_table += ["--input-root", r]
    make_table += ["--producer-repo", "{PROD}"]
    return {"schema": SCHEMA, "class": CLASS, "writer": WRITER, "dtype": DTYPE, "commit": commit,
            "producer_commit": producer, "staging_root": mpt.S, "input_roots": list(INPUT_ROOTS),
            "receipt": mpt.RECEIPT, "flux_receipt": FLUX_RECEIPT,
            "manifest": {"path": MANIFEST, "sha256": MANIFEST_SHA},
            "fence": {"path": mpt.FENCE, "sha256": mpt.FENCE_SHA},
            "table": {"path": "table/of_inputs_5d.table.npz", "cmd": make_table},
            "members": members}, files


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", type=Path, required=True)
    ap.add_argument("--commit", required=True)
    ap.add_argument("--producer", required=True, help="the commit of the universes' code set")
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    for c in (a.commit, a.producer):
        if not re.fullmatch(r"[0-9a-f]{40}", c):
            raise SystemExit(f"REFUSED: {c} is not a 40-hex commit")
    target = a.out / "arrays-a-universes.json"
    if target.exists() or (a.out / "attempts").exists():
        raise SystemExit(f"REFUSED: {target} or {a.out / 'attempts'} exists")
    try:
        table, files = build(a.repo, a.commit, a.producer)
    except Refused as exc:
        raise SystemExit(f"REFUSED: {exc}")
    prefix = f"{HERE}/tables/"
    for rel, text in sorted(files.items()):
        dest = a.out / rel[len(prefix):]
        dest.parent.mkdir(parents=True, exist_ok=True)
        with open(dest, "x") as fh:
            fh.write(text)
    data = json.dumps(table, indent=1, sort_keys=True) + "\n"
    with open(target, "x") as fh:
        fh.write(data)
    print(f"{hashlib.sha256(data.encode()).hexdigest()}  {target}  members={len(table['members'])} files={len(files)}")


if __name__ == "__main__":
    sys.exit(main())
