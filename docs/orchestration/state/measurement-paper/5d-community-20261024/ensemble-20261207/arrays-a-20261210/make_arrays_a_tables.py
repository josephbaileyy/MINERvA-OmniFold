"""ENSEMBLE §7 item 1 (A), one class's member table, generated from committed records only.

    python3 -I make_arrays_a_tables.py --class <universes|seeds> --repo <checkout> --commit <40-hex main commit> \
        --producer <40-hex code set> --out tables

`seeds` (C_seed, 80 members) is built by `build_seeds` (below); everything in this docstring up to "seeds" describes
`universes`, whose generation is unchanged.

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

Writes `<out>/arrays-a-<class>.json` (schema `ensemble-arrays-a/1`) and, per member, the inputs the wrapper reads
(`<out>/attempts/<name>/argv.json`, `relocation.json`, and `read-pins.json` for a Flux universe), so the job deploys
committed bytes only. Each member's "cmd" carries pilot-c's placeholders: {W} the wrapper checkout, {PROD} the
producer clone, {TABLE} the kinematics table, {OUT} the member's fresh output directory, {ROOT} the output root.

seeds: one member per (estimator seed, pair), 80 in all (4 seeds x 20 pairs): the frozen roster is RELEASE-MANIFEST.tsv's
`C_seed` x `fine-grid unfold` rows; the argv is `s1/tasks-seed.tsv` lines 2-9 (ENSEMBLE §1), each CUT to one
`--pairs=b:j` (§1, "One member per run", the pilot's m1 rule), the product name `<--tag>_b<b>_j<j>`; the reference is
`s1/readout/s1_assembly/<name>.npz`. The writer is `s5p_numerics` (no bank, no relocation, no read pins); its reads are
the staged central npz and background dump, each a staging RECEIPT row. The kinematics table is the central table
(ENSEMBLE §3.1: the seeds share it), made from the first member's argv as pilot-c's m1 made it.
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
SEEDS = {"class": "seeds", "writer": "s5p_numerics", "n": 80, "ensemble": "C_seed"}   # ENSEMBLE §1 table
DTYPE = "float32"                                   # ENSEMBLE §3.2 (Joseph)
N_MEMBERS = 175                                     # ENSEMBLE §1 table and RELEASE-MANIFEST.tsv
PAPER = mpt.PAPER
ENS = mpt.ENS
HERE = f"{ENS}/arrays-a-20261210"
MANIFEST = f"{PAPER}/release-finegrid-20261207/RELEASE-MANIFEST.tsv"
MANIFEST_SHA = "c4b08f33001a0370cde594863b0084668afd89205c0e3c064d24bbd142bc4a4b"   # ENSEMBLE §1
FLUX_RECEIPT = f"{ENS}/staging-20261208/flux-addendum-20261208/run-20261208T163624Z/d.out"
PROD_TASKS = f"{PAPER}/s1/tasks-prod.tsv"
SEED_TASKS = f"{PAPER}/s1/tasks-seed.tsv"
SEED_LINES = range(2, 10)                           # ENSEMBLE §1: `s1/tasks-seed.tsv:2-9`
#: the director (2026-12-11): every class table states its DEF. The seeds run the wrapper's default 135 (no
#: --definition in cmd): a REPRODUCTION, C-BIND against the stored S1 references; NOT the 139 production, whose seeds
#: wait on S1 admission and step 2b (ENSEMBLE-DECLARATION.md:169)
SEEDS_DEFINITION = {"def": "135", "run": "reproduction: C-BIND against the stored S1 references (not a v2 number)",
                    "not_139_because": "ENSEMBLE-DECLARATION.md:169: the 139 seeds wait on S1 admission and step 2b"}
#: ENSEMBLE §1: `s1/tasks-pilot.tsv:3-9`, `s1/tasks-prod.tsv:2-17` (line 2 of tasks-pilot is CV: not a universe)
ROSTER_LINES = ((mpt.UNI_TASKS, range(3, 10)), (PROD_TASKS, range(2, 18)))
#: pilot-c's stage namespace, as separate pairs in this order (pilot-c's check_input_roots)
INPUT_ROOTS = tuple(f"{mpt.S}/{d}" for d in ("inputs", "bank", "bank_detector", "inputs-flux"))
#: seeds read only the staged central npz and background dump, both under inputs/ (read 1 of the seeds widening,
#: MAJOR 1: a universes-only root would make a seeds run depend on directories it never reads)
SEED_INPUT_ROOTS = (f"{mpt.S}/inputs",)
Refused = mpt.Refused


def manifest_roster(repo, commit, ensemble=CLASS, n=N_MEMBERS) -> dict[str, str]:
    """The frozen roster: product file name -> sha256, from the manifest's <ensemble> fine-grid rows."""
    raw = mpt.show(repo, commit, MANIFEST, binary=True)
    if hashlib.sha256(raw).hexdigest() != MANIFEST_SHA:
        raise Refused(f"{MANIFEST} at {commit} is not {MANIFEST_SHA}")
    lines = raw.decode().splitlines()
    head = lines[0].split("\t")
    col = {k: head.index(k) for k in ("ensemble", "content", "file_name", "sha256")}
    out = {}
    for line in lines[1:]:
        f = line.split("\t")
        if f[col["ensemble"]] == ensemble and f[col["content"]] == "fine-grid unfold":
            if f[col["file_name"]] in out:
                raise Refused(f"the manifest lists {f[col['file_name']]} twice")
            out[f[col["file_name"]]] = f[col["sha256"]]
    if len(out) != n:
        raise Refused(f"the manifest has {len(out)} {ensemble} fine-grid rows, not {n}")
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


def one_pair(argv: list[str], pair: str) -> list[str]:
    """The task line's argv with --pairs= cut to ONE pair (ENSEMBLE §1, "One member per run")."""
    hits = [i for i, tok in enumerate(argv) if tok.startswith("--pairs=")]
    if len(hits) != 1 or "--pairs" in argv:
        raise Refused(f"--pairs= occurs {len(hits)} times (or a bare --pairs)")
    return [*argv[:hits[0]], f"--pairs={pair}", *argv[hits[0] + 1:]]


def roster_seeds(repo, commit) -> list[tuple[str, int, str, str, list[str]]]:
    """(task file, line, member name, pair, the line's argv) for each seed member, in roster order; each name once."""
    out, seen = [], set()
    for line in SEED_LINES:
        argv = mpt.task_argv(repo, commit, SEED_TASKS, line, SEEDS["writer"])
        # the wrapper's option rules (ensemble_data.producer_args): no repeated option (as --x or --x=v) and no '--'
        # (read 1 of the seeds widening, MINOR 4)
        opts = [t.partition("=")[0] for t in argv if t.startswith("--")]
        if "--" in opts or len(opts) != len(set(opts)):
            raise Refused(f"{SEED_TASKS}:{line}: a repeated option or '--'")
        tag = mpt.option(argv, "--tag")
        if not re.fullmatch(r"S1seed[0-9]+", tag) or mpt.option(argv, "--construction") != "data":
            raise Refused(f"{SEED_TASKS}:{line}: tag {tag!r} or construction is not a data seed line")
        if tag != f"S1seed{mpt.option(argv, '--estimator-seed')}":
            raise Refused(f"{SEED_TASKS}:{line}: --tag {tag} does not name its --estimator-seed")
        pairs = [t for t in argv if t.startswith("--pairs=")]
        if len(pairs) != 1:
            raise Refused(f"{SEED_TASKS}:{line}: --pairs= occurs {len(pairs)} times")
        for pair in pairs[0][len("--pairs="):].split(","):
            m = re.fullmatch(r"([0-9]+):([0-9]+)", pair)
            name = f"{tag}_b{m.group(1)}_j{m.group(2)}" if m else None
            if name is None or name in seen:
                raise Refused(f"{SEED_TASKS}:{line}: pair {pair!r} is malformed or repeated")
            seen.add(name)
            out.append((SEED_TASKS, line, name, pair, argv))
    return out


def build_seeds(repo, commit, producer):
    """The seeds class table (see the module docstring); the same refusals as `build`, for an s5p_numerics class."""
    rows = mpt.receipt(repo, commit)
    roots = mpt.fence(repo, commit)
    roster = manifest_roster(repo, commit, SEEDS["ensemble"], SEEDS["n"])
    writer, members, files = SEEDS["writer"], [], {}
    for path, line, name, pair, line_argv in roster_seeds(repo, commit):
        ref_path = f"{mpt.REFS}/{name}.npz"
        raw = mpt.show(repo, commit, ref_path, binary=True)
        ref_sha = hashlib.sha256(raw).hexdigest()
        if roster.get(f"{name}.npz") != ref_sha:
            raise Refused(f"{name}: not a {SEEDS['ensemble']} row of the frozen roster with sha256 {ref_sha}")
        meta = json.loads(str(np.load(io.BytesIO(raw), allow_pickle=False)["meta"]))
        argv = mpt.restage(one_pair(line_argv, pair))
        npz_pin, bkg_pin = mpt.option(argv, "--expect-npz-sha256"), mpt.option(argv, "--expect-bkg-sha256")
        if (npz_pin, bkg_pin) != (meta["input_npz_sha256"], meta["bkg_dump_sha256"]):
            raise Refused(f"{name}: the task's input pins are not the reference's")
        reads = {mpt.option(argv, "--npz"): npz_pin, mpt.option(argv, "--bkg"): bkg_pin}
        for p in [*reads, *(t for t in argv if t.startswith("/"))]:
            if mpt.fenced(p, roots):
                raise Refused(f"{name}: {p} lies under a cov2d protected path")
        for p, digest in reads.items():
            row = rows.get(p)
            if row is None or row["sha256"] != digest:
                raise Refused(f"{name}: {p} is not a staging RECEIPT row with sha256 {digest}")
        code = mpt.code_set(repo, commit, producer, meta)
        base = f"{HERE}/tables/attempts/{name}"
        inputs = {f"{base}/argv.json": argv}
        cmd = [f"{{W}}/{mpt.WRAPPER}", "--writer", writer, "--argv-json", f"{{W}}/{base}/argv.json",
               "--reference", f"{{W}}/{ref_path}", "--expect-reference-sha256", ref_sha,
               "--table", "{TABLE}", "--dtype", DTYPE, "--out", "{OUT}", "--out-root", "{ROOT}"]
        for r in SEED_INPUT_ROOTS:
            cmd += ["--input-root", r]
        cmd += ["--producer-repo", "{PROD}"]
        files.update({k: json.dumps(v, indent=1, sort_keys=True) + "\n" for k, v in inputs.items()})
        members.append({
            "name": name, "pair": pair, "task_line": f"{path}:{line}", "writer": writer, "dtype": DTYPE,
            "producer_commit": producer, "producer_argv": argv, "reference": ref_path, "reference_sha256": ref_sha,
            "relocation": {}, "read_pins": {}, "cmd": cmd,
            "inputs_sha256": {k: hashlib.sha256(files[k].encode()).hexdigest() for k in sorted(inputs)},
            "reads_receipted": {p: rows[p] for p in sorted(reads)}, "code_sha256": code,
            "repeat": {"record": "run.json", "products": ["product/*.npz"],
                       "bitwise": ["product/ensemble-columns/*.npz", "product/ensemble-union/*.npz"]}})
    if sorted(f"{m['name']}.npz" for m in members) != sorted(roster):
        raise Refused("the task lines' members are not the frozen roster's")
    first = members[0]
    make_table = [f"{{W}}/{mpt.WRAPPER}", "--writer", writer, "--argv-json", f"{{W}}/{HERE}/tables/attempts/{first['name']}/argv.json",
                  "--table", "{TABLE}", "--make-table", "--out-root", "{ROOT}"]
    for r in SEED_INPUT_ROOTS:
        make_table += ["--input-root", r]
    make_table += ["--producer-repo", "{PROD}"]
    return {"schema": SCHEMA, "class": SEEDS["class"], "writer": writer, "dtype": DTYPE, "commit": commit,
            "producer_commit": producer, "staging_root": mpt.S, "input_roots": list(SEED_INPUT_ROOTS),
            "receipt": mpt.RECEIPT, "flux_receipt": None,
            "manifest": {"path": MANIFEST, "sha256": MANIFEST_SHA},
            "fence": {"path": mpt.FENCE, "sha256": mpt.FENCE_SHA},
            "definition": SEEDS_DEFINITION,
            "table": {"path": "table/of_inputs_5d.table.npz", "cmd": make_table},
            "members": members}, files


BUILDERS = {"universes": build, "seeds": build_seeds}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--class", dest="cls", choices=tuple(BUILDERS), required=True)
    ap.add_argument("--repo", type=Path, required=True)
    ap.add_argument("--commit", required=True)
    ap.add_argument("--producer", required=True, help="the commit of the class's code set")
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    for c in (a.commit, a.producer):
        if not re.fullmatch(r"[0-9a-f]{40}", c):
            raise SystemExit(f"REFUSED: {c} is not a 40-hex commit")
    target = a.out / f"arrays-a-{a.cls}.json"
    if target.exists() or (a.out / "attempts").exists():
        raise SystemExit(f"REFUSED: {target} or {a.out / 'attempts'} exists")
    try:
        table, files = BUILDERS[a.cls](a.repo, a.commit, a.producer)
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
