"""ENSEMBLE §7 item 1 (A), one class's member table, generated from committed records only.

    python3 -I make_arrays_a_tables.py --class <universes|seeds|universes139|cresp135|setA> --repo <checkout> --commit <40-hex main commit> \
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
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

import numpy as np

HERE_DIR = Path(__file__).resolve().parent
PILOT_DIR = HERE_DIR.parent / "pilot-20261208"
if str(PILOT_DIR) not in sys.path:
    sys.path.insert(0, str(PILOT_DIR))
import make_pilot_tables as mpt  # noqa: E402
if str(HERE_DIR) not in sys.path:
    sys.path.insert(0, str(HERE_DIR))
import check_packing_arrays_a as cp  # noqa: E402  (fetch_sections: the one top-level reader of an arrays-a fetch)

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
SEEDS_DEFINITION = {"def": "135", "run": "KI-113 fix validation (the director, 2026-12-12): each member a fixed "
                           "reproduction, bound to its stored S1 reference by the completeness identity through "
                           "fixval/ens_data_fix.py (not a v2 number)",
                    "not_139_because": "ENSEMBLE-DECLARATION.md:169: the 139 seeds wait on S1 admission and step 2b"}
#: ENSEMBLE §1: `s1/tasks-pilot.tsv:3-9`, `s1/tasks-prod.tsv:2-17` (line 2 of tasks-pilot is CV: not a universe)
ROSTER_LINES = ((mpt.UNI_TASKS, range(3, 10)), (PROD_TASKS, range(2, 18)))
#: pilot-c's stage namespace, as separate pairs in this order (pilot-c's check_input_roots)
INPUT_ROOTS = tuple(f"{mpt.S}/{d}" for d in ("inputs", "bank", "bank_detector", "inputs-flux"))
#: seeds read only the staged central npz and background dump, both under inputs/ (read 1 of the seeds widening,
#: MAJOR 1: a universes-only root would make a seeds run depend on directories it never reads)
SEED_INPUT_ROOTS = (f"{mpt.S}/inputs",)
Refused = mpt.Refused
#: the KI-113 fix validation (the director's ruling (5), 2026-12-12): a bootstrap member the fix reaches runs through
#: fixval/ens_data_fix.py --fix-validation on a producer that carries the fix. Its code set is M': the reference's
#: digests with the fix's declared files at their declared digests (every other file the reference's). The fix's
#: declared files are the committed ensemble-fix-files/1 record FIX_FILES.
FIXVAL = "nd-unfolding/ensemble/fixval/ens_data_fix.py"
FIX_FILES = f"{HERE}/fix-files-ki113.json"
FIX_SCHEMA = "ensemble-fix-files/1"


def fix_record(repo, commit) -> tuple[dict, str]:
    """The committed fix record at --commit and its sha256; anything but an exact ensemble-fix-files/1 refuses."""
    raw = mpt.show(repo, commit, FIX_FILES, binary=True)
    try:
        doc = json.loads(raw)
    except ValueError as exc:
        raise Refused(f"{FIX_FILES}: {exc}") from None
    if not isinstance(doc, dict) or set(doc) != {"schema", "pr", "head", "files"} or doc["schema"] != FIX_SCHEMA \
            or not (type(doc["pr"]) is int and doc["pr"] > 0) or not re.fullmatch(r"[0-9a-f]{40}", str(doc["head"])) \
            or not isinstance(doc["files"], dict) or not doc["files"] \
            or not all(re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]*\.py", str(k)) and re.fullmatch(r"[0-9a-f]{64}", str(v))
                       for k, v in doc["files"].items()):
        raise Refused(f"{FIX_FILES} is not an exact {FIX_SCHEMA} record")
    return doc, hashlib.sha256(raw).hexdigest()


def mprime_code(repo, commit, producer, meta, fix: dict) -> dict:
    """M' at --producer: the reference's .py digests with the fix's declared files at their declared digests; at least
    one declared file is in the set and differs from the reference (else it is not a fix validation)."""
    ref = {k: v for k, v in meta["code_sha256"].items() if k.endswith(".py")}
    want = {k: fix["files"].get(k, v) for k, v in ref.items()}
    if want == ref:
        raise Refused("the fix's declared files change no file of the reference's code set")
    return mpt.code_set(repo, commit, producer, {"code_sha256": want})


def fixval_cmd(cmd: list[str], fix_sha: str) -> list[str]:
    """An ensemble_data member cmd run through the fix validation: the same arguments after ``--``."""
    if not cmd or cmd[0] != f"{{W}}/{mpt.WRAPPER}":
        raise Refused(f"the member cmd does not run {mpt.WRAPPER}")
    return [f"{{W}}/{FIXVAL}", "--fix-validation", "--fix-files", f"{{W}}/{FIX_FILES}",
            "--expect-fix-files-sha256", fix_sha, "--", *cmd[1:]]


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
    fix, fix_sha = fix_record(repo, commit)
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
        code = mprime_code(repo, commit, producer, meta, fix)
        base = f"{HERE}/tables/attempts/{name}"
        inputs = {f"{base}/argv.json": argv}
        cmd = [f"{{W}}/{mpt.WRAPPER}", "--writer", writer, "--argv-json", f"{{W}}/{base}/argv.json",
               "--reference", f"{{W}}/{ref_path}", "--expect-reference-sha256", ref_sha,
               "--table", "{TABLE}", "--dtype", DTYPE, "--out", "{OUT}", "--out-root", "{ROOT}"]
        for r in SEED_INPUT_ROOTS:
            cmd += ["--input-root", r]
        cmd = fixval_cmd(cmd + ["--producer-repo", "{PROD}"], fix_sha)
        files.update({k: json.dumps(v, indent=1, sort_keys=True) + "\n" for k, v in inputs.items()})
        members.append({
            "name": name, "pair": pair, "task_line": f"{path}:{line}", "writer": writer, "dtype": DTYPE,
            "producer_commit": producer, "producer_argv": argv, "reference": ref_path, "reference_sha256": ref_sha,
            "relocation": {}, "read_pins": {}, "cmd": cmd,
            "inputs_sha256": {**{k: hashlib.sha256(files[k].encode()).hexdigest() for k in sorted(inputs)},
                              FIX_FILES: fix_sha},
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
            "fix": {"path": FIX_FILES, "sha256": fix_sha, "pr": fix["pr"], "head": fix["head"], "files": fix["files"]},
            "table": {"path": "table/of_inputs_5d.table.npz", "cmd": make_table},
            "members": members}, files


# ----------------------------------------------------------------- set A, DEF 135: the C-SAMECODE validation (LANE 2)
#: LANE 2 (the director, 2026-12-12): set A's 135 C-SAMECODE validation at the fixed producer, ONE member. It is
#: pilot-c's m1 (pilot-20261208/make_pilot_tables.MEMBERS[0]: s5p/s2-num-tasks.tsv:6 cut to --pairs=1:101), a
#: C_stat set A product of the frozen release, run through fixval/ens_data_fix.py --fix-validation exactly as a seeds
#: member: bound to its stored S1 reference by the completeness identity (rtol 1e-12, ens_identity.TOLERANCE).
SETA = {"class": "setA", "writer": "s5p_numerics", "ensemble": "C_stat set A", "n_release": 50,
        "name": "data_b1_j101", "tasks": mpt.NUM_TASKS, "line": 6, "pair": "1:101", "tag": "data"}
SETA_DEFINITION = {"def": "135", "run": "set A's C-SAMECODE validation (the director, LANE 2, 2026-12-12): ONE fixed "
                          "reproduction of pilot-c's m1, bound to its stored S1 reference by the completeness identity "
                          "through fixval/ens_data_fix.py (not a v2 number)"}


def build_setA(repo, commit, producer):
    """The set-A validation table: one member, built by the seeds rules (`build_seeds`) from pilot-c m1's task line."""
    rows = mpt.receipt(repo, commit)
    roots = mpt.fence(repo, commit)
    roster = manifest_roster(repo, commit, SETA["ensemble"], SETA["n_release"])
    writer, name, pair = SETA["writer"], SETA["name"], SETA["pair"]
    fix, fix_sha = fix_record(repo, commit)
    line_argv = mpt.task_argv(repo, commit, SETA["tasks"], SETA["line"], writer)
    opts = [t.partition("=")[0] for t in line_argv if t.startswith("--")]
    if "--" in opts or len(opts) != len(set(opts)):
        raise Refused(f"{SETA['tasks']}:{SETA['line']}: a repeated option or '--'")
    if mpt.option(line_argv, "--tag") != SETA["tag"] or mpt.option(line_argv, "--construction") != "data":
        raise Refused(f"{SETA['tasks']}:{SETA['line']}: not the data construction tagged {SETA['tag']!r}")
    pairs = [t for t in line_argv if t.startswith("--pairs=")]
    if len(pairs) != 1 or pair not in pairs[0][len("--pairs="):].split(","):
        raise Refused(f"{SETA['tasks']}:{SETA['line']}: --pairs= does not list {pair}")
    if name != f"{SETA['tag']}_b{pair.split(':')[0]}_j{pair.split(':')[1]}":
        raise Refused(f"{name} is not the product name of pair {pair}")
    ref_path = f"{mpt.REFS}/{name}.npz"
    raw = mpt.show(repo, commit, ref_path, binary=True)
    ref_sha = hashlib.sha256(raw).hexdigest()
    if roster.get(f"{name}.npz") != ref_sha:
        raise Refused(f"{name}: not a {SETA['ensemble']} row of the frozen roster with sha256 {ref_sha}")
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
    code = mprime_code(repo, commit, producer, meta, fix)
    base = f"{HERE}/tables/attempts-setA/{name}"
    files = {f"{base}/argv.json": json.dumps(argv, indent=1, sort_keys=True) + "\n"}
    cmd = [f"{{W}}/{mpt.WRAPPER}", "--writer", writer, "--argv-json", f"{{W}}/{base}/argv.json",
           "--reference", f"{{W}}/{ref_path}", "--expect-reference-sha256", ref_sha,
           "--table", "{TABLE}", "--dtype", DTYPE, "--out", "{OUT}", "--out-root", "{ROOT}"]
    for r in SEED_INPUT_ROOTS:
        cmd += ["--input-root", r]
    cmd = fixval_cmd(cmd + ["--producer-repo", "{PROD}"], fix_sha)
    member = {
        "name": name, "pair": pair, "task_line": f"{SETA['tasks']}:{SETA['line']}", "writer": writer, "dtype": DTYPE,
        "producer_commit": producer, "producer_argv": argv, "reference": ref_path, "reference_sha256": ref_sha,
        "relocation": {}, "read_pins": {}, "cmd": cmd,
        "inputs_sha256": {f"{base}/argv.json": hashlib.sha256(files[f"{base}/argv.json"].encode()).hexdigest(),
                          FIX_FILES: fix_sha},
        "reads_receipted": {p: rows[p] for p in sorted(reads)}, "code_sha256": code,
        "repeat": {"record": "run.json", "products": ["product/*.npz"],
                   "bitwise": ["product/ensemble-columns/*.npz", "product/ensemble-union/*.npz"]}}
    make_table = [f"{{W}}/{mpt.WRAPPER}", "--writer", writer, "--argv-json", f"{{W}}/{base}/argv.json",
                  "--table", "{TABLE}", "--make-table", "--out-root", "{ROOT}"]
    for r in SEED_INPUT_ROOTS:
        make_table += ["--input-root", r]
    make_table += ["--producer-repo", "{PROD}"]
    return {"schema": SCHEMA, "class": SETA["class"], "writer": writer, "dtype": DTYPE, "commit": commit,
            "producer_commit": producer, "staging_root": mpt.S, "input_roots": list(SEED_INPUT_ROOTS),
            "receipt": mpt.RECEIPT, "flux_receipt": None,
            "manifest": {"path": MANIFEST, "sha256": MANIFEST_SHA},
            "fence": {"path": mpt.FENCE, "sha256": mpt.FENCE_SHA},
            "definition": SETA_DEFINITION,
            "fix": {"path": FIX_FILES, "sha256": fix_sha, "pr": fix["pr"], "head": fix["head"], "files": fix["files"]},
            "table": {"path": "table/of_inputs_5d.table.npz", "cmd": make_table},
            "members": [member]}, files


# ------------------------------------------------------------------------------------ universes, DEF 139 (production)
#: The DEF 139 production of the universes (the director's rulings D1-D3, 2026-12-11; ENSEMBLE D:76-84, :126-130,
#: :145, :162-165): the SAME 175 members, one per universe, each run reference-free (C-SAMECODE against its class's
#: passing 135 validation, C-INPUT against inputs-139.json, the frozen ensemble-roster/1), reading eav139's DEF 139
#: inputs IN PLACE on pscratch (D2), with the ONE designated background dump d1ea28f5 (D:163). The 7 U-A universes
#: ALSO run as DEF 139 reproductions (C-ANCHOR: C-BIND against their U-A products, each on its own lane's dump; D1):
#: a separate gate, never a class row.
U139 = "universes139"
U139_DEFINITION = {"def": "139",
                   "run": "production: reference-free (C-SAMECODE, C-INPUT, the frozen ensemble-roster/1), reading "
                          "eav139's DEF 139 inputs in place (the director's D2, 2026-12-11)",
                   "anchors": "the 7 U-A universes also run as DEF 139 reproductions, C-BIND against their U-A "
                              "products on their own lanes' dumps (D1): a separate gate, not class rows"}
PS = "/pscratch/sd/j/josephrb/"
V2 = PS + "eav139-b1-run2/out/"
INPUTS139 = f"{ENS}/inputs-139-20261211/inputs-139.json"
COMMON = "nd-unfolding/ensemble/ensemble_common.py"
#: every 135 read's DEF 139 in-place equivalent (inputs-139-20261211/test_inputs_139.py's in-place layout)
IN_PLACE = {f"{mpt.S}/inputs/of_inputs_5d.npz": V2 + "of_inputs_5d_v2.npz",
            f"{mpt.S}/inputs/bkg_dump.npz": PS + "eav139-u1a/lane4/out/bkg/bkg_dump.npz",
            f"{mpt.S}/inputs-flux/flux_integral_universes_MEFHC.root":
                PS + "eav139-u1a/lane6/stage/flux_integral_universes_MEFHC.root"}
IN_PLACE_DIRS = {f"{mpt.S}/bank": V2 + "bank_v2", f"{mpt.S}/bank_detector": V2 + "bank_detector_v2"}
#: the plainly readable roots: A1's out dir (the npz and both banks), the designated dump's dir, the flux stage
#: the wrapper's --input-root values: each must be an existing DIRECTORY (ensemble_data.allowed_roots), so the signal
#: npz and the two banks are read under their common directory binding 1's out/ (read 1 of universes139, BLOCKER)
INPUT_ROOTS_139 = (V2.rstrip("/"), PS + "eav139-u1a/lane4/out/bkg", PS + "eav139-u1a/lane6/stage")
PATH_OPTS = ("--npz", "--bkg", "--flux-universe-file")
DIR_OPTS = ("--bank", "--weights-dir")
#: D3 (the director, 2026-12-11): each member's C-SAMECODE validation is pilot-c's passing 135 member of its argv
#: shape: a Flux universe (its executed set has flux_universe.py), a --weights-dir universe, a plain-bank universe
PILOT_C_FETCH = f"{ENS}/pilot-c-run-20261209/submit-fetch-20261210T093229Z/s.out"
#: its bytes (read 2 of setA139, D01): pilot-c's fetch prints UNFRAMED log tails between its blocks, so no top-level
#: region can exclude them; the evidence is frozen instead, and fetch_files reads its blocks byte-exactly, once each
PILOT_C_FETCH_SHA = "fdfef4ea4f4ae74ea75781213b1335b0853817a31d68221abafd1d997f7546f1"
PILOT_C_MAIN = PS + "ensemble-pilot-c-20261209/main/"
VALIDATIONS = {"flux": ("m3-float32", "Flux:0"), "detector": ("m4-float32", "MinosEfficiency:0"),
               "plain": ("m2-float32", "2p2h:0")}
#: binding 1's records of what it wrote into the two 139 banks (weight_keys probes these directories at run time)
B1 = "docs/orchestration/state/v2-20261130/eavail139/binding1/receipts/fetch-run2-20261203/fetch-run2-20261203/out/"
BANK_V2_RECORD = B1 + "bank_v2/cv.npz.eavail139.json.txt"
BANK_DET_RECORD = B1 + "bank_detector_v2/detector-dump.json.eavail139.json.txt"
#: the 7 U-A universes (lanes 6 and 7 of binding-u1's U-A; the director's D1)
UA = "docs/orchestration/state/v2-20261130/eavail139/binding-u1/"
UA_MANIFEST = UA + "receipts/fetch-ua-20261206/npz.manifest.txt"
ANCHOR_LANES = (6, 7)
ATT139 = f"{HERE}/tables/attempts-139"
ROSTER139 = f"{HERE}/tables/rosters/universes-139.tsv"
ANCHOR_ROSTER = f"{HERE}/tables/rosters/anchors-139.tsv"


def load_common(repo, commit):
    """The wrapper's own ensemble_common at --commit (input_manifest, match_input), executed from its committed
    bytes, so the pins here are matched exactly as the wrapper will match them."""
    import types
    mod = types.ModuleType("ensemble_common_at_commit")
    exec(compile(mpt.show(repo, commit, COMMON), COMMON, "exec"), mod.__dict__)
    return mod


def in_place(path: str) -> str:
    """A 135 staged read's DEF 139 file, in place on eav139's pscratch."""
    if path in IN_PLACE:
        return IN_PLACE[path]
    for src, dst in IN_PLACE_DIRS.items():
        rest = path[len(src) + 1:]
        if path.startswith(src + "/") and rest and "/" not in rest:
            return f"{dst}/{rest}"
    raise Refused(f"{path}: no DEF 139 in-place equivalent")


def set_option(argv: list[str], name: str, value: str) -> None:
    hits = [i for i, tok in enumerate(argv) if tok == name]
    if len(hits) != 1 or hits[0] + 1 >= len(argv):
        raise Refused(f"{name} occurs {len(hits)} times")
    argv[hits[0] + 1] = value


def argv_139(argv: list[str], entries: list, ec) -> list[str]:
    """The 135 member's producer argv with every input re-pointed in place and the two input pins the manifest's."""
    out = list(argv)
    for name in PATH_OPTS:
        if name in out:
            set_option(out, name, in_place(mpt.option(out, name)))
    for name in DIR_OPTS:
        if name in out:
            d = IN_PLACE_DIRS.get(mpt.option(out, name))
            if d is None:
                raise Refused(f"{name} {mpt.option(out, name)} has no DEF 139 bank")
            set_option(out, name, d)
    set_option(out, "--expect-npz-sha256", ec.match_input(mpt.option(out, "--npz"), entries)["sha256"])
    set_option(out, "--expect-bkg-sha256", ec.match_input(mpt.option(out, "--bkg"), entries)["sha256"])
    for tok in out:
        if tok.startswith("/") and not any(tok == r or tok.startswith(r + "/") for r in INPUT_ROOTS_139):
            raise Refused(f"{tok} lies outside the DEF 139 input roots")
    return out


def bank_names(repo, commit) -> dict[str, set]:
    """{bank dir: the file names binding 1 wrote there}, from its committed records."""
    v2 = json.loads(mpt.show(repo, commit, BANK_V2_RECORD))
    src = v2["source_dir"].rstrip("/")
    names = {Path(r["path"]).name for r in v2["reads"] if str(Path(r["path"]).parent) == src}
    if "cv.npz" not in names or len(names - {"cv.npz"}) != v2["copied"]:     # cv.npz is patched, the rest copied
        raise Refused(f"{BANK_V2_RECORD}: {len(names)} bank reads, not cv.npz and its {v2['copied']} copied files")
    det = json.loads(mpt.show(repo, commit, BANK_DET_RECORD))
    dnames = set(det["copied"]) | set(det["changed"])
    if len(dnames) != len(det["copied"]) + len(det["changed"]):
        raise Refused(f"{BANK_DET_RECORD}: a file both copied and changed")
    return {V2 + "bank_v2": names, V2 + "bank_detector_v2": dnames}


def expected_reads(argv: list[str], banks: dict) -> set[str]:
    """What ensemble_data.read_pins_by will pin for this argv at DEF 139: the npz, the dump, the bank's cv.npz, the
    flux file for a Flux universe, and the weights s5p_universe.weight_keys picks by probing <tag>_denom_nd.npy in the
    weights directory, probed here in binding 1's record of that directory (the director's weight_keys caveat)."""
    reads = {mpt.option(argv, "--npz"), mpt.option(argv, "--bkg"), mpt.option(argv, "--bank") + "/cv.npz"}
    universe = mpt.option(argv, "--universes")
    if universe.startswith("Flux:"):
        reads.add(mpt.option(argv, "--flux-universe-file"))
    wdir = mpt.option(argv, "--weights-dir") if "--weights-dir" in argv else mpt.option(argv, "--bank")
    tag = universe.replace(":", "_")
    keys = ("wt", "wr", "denom_nd", "bkgw") if f"{tag}_denom_nd.npy" in banks[wdir] else ("wt", "wr", "tdw", "bkgw")
    for key in keys:
        if f"{tag}_{key}.npy" not in banks[wdir]:
            raise Refused(f"{wdir}/{tag}_{key}.npy: binding 1 wrote no such file")
        reads.add(f"{wdir}/{tag}_{key}.npy")
    return reads


def fetch_files(raw: bytes) -> dict:
    """{path: (sha256, text)} of every ``== FILE <path> sha256=<hex> bytes=<n>`` block of pilot-c's committed fetch, at
    its pinned bytes, each block read byte-exactly (its header's byte count, sha256 and the dump's newline). A path
    printed twice refuses, so a block-shaped line in a log tail can never replace or add to the evidence it repeats."""
    if hashlib.sha256(raw).hexdigest() != PILOT_C_FETCH_SHA:
        raise Refused(f"{PILOT_C_FETCH} is not its pinned bytes {PILOT_C_FETCH_SHA}")
    out, i = {}, 0
    while i < len(raw):
        j = raw.find(b"\n", i)
        nxt = len(raw) if j < 0 else j + 1
        m = cp.FILE_HEAD.fullmatch(raw[i:nxt].rstrip(b"\n"))
        if not m:
            i = nxt
            continue
        path, sha, n = m[1].decode(), m[2].decode(), int(m[3])
        body = raw[nxt:nxt + n]
        if len(body) != n or raw[nxt + n:nxt + n + 1] != b"\n" or hashlib.sha256(body).hexdigest() != sha:
            raise Refused(f"{PILOT_C_FETCH}: the block {path} is not its header's bytes, sha256 and newline")
        if path in out:
            raise Refused(f"{PILOT_C_FETCH}: {path} is printed twice")
        out[path] = (sha, body.decode())
        i = nxt + n + 1
    return out


def dumped(files: dict, path: str) -> tuple[str, dict]:
    """A dumped file's sha256 and parsed JSON (its bytes were re-hashed by fetch_files)."""
    if path not in files:
        raise Refused(f"{PILOT_C_FETCH} dumps no {path}")
    sha, text = files[path]
    return sha, json.loads(text)


def validations(repo, commit) -> dict:
    """D3's three pilot-c validations, each a PASSING 135 reproduction of its universe, run by the wrapper at
    --commit (C-SAMECODE compares its wrapper digests), parsed from pilot-c's committed submit fetch."""
    files = fetch_files(mpt.show(repo, commit, PILOT_C_FETCH, binary=True))
    wrapper = {Path(p).name: hashlib.sha256(mpt.show(repo, commit, p, binary=True)).hexdigest()
               for p in (mpt.WRAPPER, COMMON)}
    out = {}
    for shape, (att, universe) in VALIDATIONS.items():
        done_sha, done = dumped(files, f"{PILOT_C_MAIN}{att}/ensemble_data.done")
        run_sha, run = dumped(files, f"{PILOT_C_MAIN}{att}/run.json")
        bind = obj(obj(run.get("controls")).get("C-BIND"))
        checks = {"done": done.get("schema") == "ensemble-data/1" and done.get("verdict") == "PASS"
                  and obj(done.get("products")).get("run.json") == run_sha,
                  "verdict": run.get("verdict") == "PASS", "mode": run.get("mode") == "reproduction",
                  "C-BIND": bind.get("pass") is True, "definition": run.get("definition") == "135",
                  "writer": run.get("writer") == WRITER, "class": run.get("data_classes") == [CLASS],
                  "wrapper": run.get("wrapper_code_sha256") == wrapper,
                  "universe": mpt.option(run.get("task_argv") or [], "--universes") == universe}
        failed = [k for k, v in checks.items() if not v]
        if failed:
            raise Refused(f"validation {att} ({universe}): {failed}")
        out[shape] = {"done": f"{PILOT_C_MAIN}{att}/ensemble_data.done", "sha256": done_sha, "universe": universe,
                      "executed": {Path(k).name: v for k, v in obj(run.get("code")).items()},
                      "reference_code": {k: v for k, v in obj(run.get("reference_code_sha256")).items()
                                         if k.endswith(".py")}}
    return out


def obj(x) -> dict:
    return x if isinstance(x, dict) else {}


def shape_of(argv: list[str]) -> str:
    if mpt.option(argv, "--universes").startswith("Flux:"):
        return "flux"
    return "detector" if "--weights-dir" in argv else "plain"


def dump(doc) -> str:
    return json.dumps(doc, indent=1, sort_keys=True) + "\n"


def roster_text(rows) -> str:
    return "".join(f"{line}\n" for line in ("# ensemble-roster/1", "definition\tclass\twriter\tstem\ttask_argv_sha256",
                                            *("\t".join(r) for r in rows)))


def anchors(repo, commit, entries, ec, base_by_universe, producer) -> tuple[list[dict], dict, str]:
    """The 7 C-ANCHOR reproductions (D1): for each U-A universe, U-A's OWN committed producer argv (binding-u1's
    config-ua-lane<N>.json rerun step, its dump pin filled from the U-A fetch manifest), output re-pointed to the
    wrapper's; the reference is the U-A product in place, at its fetch-manifest sha256. Returns (members, files,
    the anchor roster text)."""
    lines = mpt.show(repo, commit, UA_MANIFEST).splitlines()

    def manifest_sha(tail):
        hits = [ln.split() for ln in lines if ln.split()[-1:] == [tail]]
        if len(hits) != 1 or len(hits[0]) != 3 or not re.fullmatch(r"[0-9a-f]{64}", hits[0][0]):
            raise Refused(f"{UA_MANIFEST}: {len(hits)} well-formed lines for {tail}, not one")
        return hits[0][0]

    members, files, rows = [], {}, []
    for lane in ANCHOR_LANES:
        dump_path = f"{PS}eav139-u1a/lane{lane}/out/bkg/bkg_dump.npz"
        dump_sha = manifest_sha(f"./out/lane{lane}/out/bkg/bkg_dump.npz")
        if ec.match_input(dump_path, entries)["sha256"] != dump_sha:
            raise Refused(f"lane {lane}'s dump is not inputs-139's entry")
        config = json.loads(mpt.show(repo, commit, f"{UA}config-ua-lane{lane}.json"))
        for step in config["steps"]:
            argv = step.get("argv") or []
            if step.get("kind") != "rerun" or "--universes" not in argv or mpt.option(argv, "--universes") == "CV":
                continue
            universe = mpt.option(argv, "--universes")
            name = f"S1_{universe.replace(':', '_')}"
            out_dir = mpt.option(argv, "--out")
            rel = out_dir[len(f"{PS}eav139-u1a/"):] if out_dir.startswith(f"{PS}eav139-u1a/lane{lane}/out/") else None
            if rel is None:
                raise Refused(f"U-A lane {lane} {universe}: --out {out_dir} is not under the lane's out/")
            ref = f"{out_dir}/{name}.npz"
            ref_sha = manifest_sha(f"./out/{rel}/{name}.npz")       # the manifest's paths: ./out/lane<N>/out/...
            run = list(argv)
            if mpt.option(run, "--expect-bkg-sha256") != "__SHA__" or mpt.option(run, "--bkg") != dump_path:
                raise Refused(f"U-A lane {lane} {universe}: not the lane's own dump with a filled pin")
            set_option(run, "--expect-bkg-sha256", dump_sha)
            set_option(run, "--out", "$OUT/product")
            if mpt.option(run, "--npz") != V2 + "of_inputs_5d_v2.npz" or \
                    mpt.option(run, "--expect-npz-sha256") != ec.match_input(V2 + "of_inputs_5d_v2.npz", entries)["sha256"]:
                raise Refused(f"U-A lane {lane} {universe}: not A1's npz at its inputs-139 pin")
            base = base_by_universe.get(universe)
            if base is None:
                raise Refused(f"U-A lane {lane} {universe}: not a universe of the 135 table")
            # the production argv of the same universe differs ONLY in the dump, its pin and the lane's flux copy
            prod = argv_139(base["producer_argv"], entries, ec)
            diff = [i for i, (x, y) in enumerate(zip(run, prod)) if x != y]
            allowed = {mpt.option(run, "--bkg"), mpt.option(run, "--expect-bkg-sha256"),
                       mpt.option(run, "--flux-universe-file")}
            if len(run) != len(prod) or any(run[i] not in allowed for i in diff):
                raise Refused(f"U-A lane {lane} {universe}: its argv differs from the production argv elsewhere")
            pins = {mpt.option(run, "--bank") + "/cv.npz": ec.match_input(V2 + "bank_v2/cv.npz", entries)["sha256"]}
            if universe.startswith("Flux:"):
                pins[mpt.option(run, "--flux-universe-file")] = ec.match_input(IN_PLACE[
                    f"{mpt.S}/inputs-flux/flux_integral_universes_MEFHC.root"], entries)["sha256"]
            d = f"{ATT139}/anchor-{name}"
            files[f"{d}/argv.json"] = dump(run)
            files[f"{d}/read-pins.json"] = dump(pins)
            roots = sorted({*INPUT_ROOTS_139, f"{PS}eav139-u1a/lane{lane}/out/bkg", f"{PS}eav139-u1a/lane{lane}/stage",
                            out_dir})
            members.append({"name": name, "universe": universe, "lane": lane, "producer_argv": run,
                            "reference": ref, "reference_sha256": ref_sha, "read_pins": pins,
                            "code_sha256": base["code_sha256"], "input_roots": roots, "repeat": base["repeat"],
                            "argv_sha256": hashlib.sha256(files[f"{d}/argv.json"].encode()).hexdigest()})
            rows.append(("universes", f"U-A lane {lane} (139)", "fine-grid unfold", f"{name}.npz", ref_sha,
                         f"pscratch:{ref}"))
    if len(members) != 7:
        raise Refused(f"{len(members)} U-A universes, not 7")
    roster = "ensemble\tset\tcontent\tfile_name\tsha256\tlocation\n" + "".join("\t".join(r) + "\n" for r in rows)
    return members, files, roster


def build_universes_139(repo, commit, producer):
    """The DEF 139 universes table (see the block comment above U139)."""
    base, _ = build(repo, commit, producer)        # the 135 table: roster, argv, reads and code, all checked there
    ec = load_common(repo, commit)
    raw = mpt.show(repo, commit, INPUTS139, binary=True)
    inputs_sha = hashlib.sha256(raw).hexdigest()
    try:
        entries = ec.input_manifest(raw, "139")
    except ec.Refused as exc:
        raise Refused(str(exc)) from None
    banks = bank_names(repo, commit)
    vals = validations(repo, commit)
    # C-SAMECODE runs each member on its validation's EXECUTED producer set: every file of it must be --producer's
    executed = {}
    for shape, v in vals.items():
        rel = {f"{'2d-unfolding' if n == 'unfold_2d_omnifold_unbinned.py' else 'nd-unfolding'}/{n}": d
               for n, d in v["executed"].items()}
        for path, digest in rel.items():
            if hashlib.sha256(mpt.show(repo, producer, path, binary=True)).hexdigest() != digest:
                raise Refused(f"validation {shape}: {path} at {producer} is not the executed {digest}")
        executed[shape] = dict(sorted(rel.items()))
    roots = mpt.fence(repo, commit)
    members, files, rows = [], {}, []
    for m in base["members"]:
        name = m["name"]
        try:
            argv = argv_139(m["producer_argv"], entries, ec)
            reads = {}
            for p in sorted([*m["reads_receipted"], *m["read_pins"]]):
                q = in_place(p)
                reads[q] = ec.match_input(q, entries)["sha256"]
        except ec.Refused as exc:
            raise Refused(f"{name}: {exc}") from None
        if set(reads) != expected_reads(argv, banks):
            raise Refused(f"{name}: the 135 reads mapped in place are not what the wrapper will pin at DEF 139")
        for p in [*reads, *(t for t in argv if t.startswith("/"))]:
            if mpt.fenced(p, roots):
                raise Refused(f"{name}: {p} lies under a cov2d protected path")
        shape = shape_of(argv)
        # the validation's product code set is this member's 135 code set (the wrapper derives the member's code
        # from it, then compares with what the validation executed)
        if {Path(k).name: v for k, v in m["code_sha256"].items()} != vals[shape]["reference_code"]:
            raise Refused(f"{name}: its 135 code set is not its {shape} validation's")
        d = f"{ATT139}/{name}"
        files[f"{d}/argv.json"] = dump(argv)
        argv_sha = hashlib.sha256(files[f"{d}/argv.json"].encode()).hexdigest()
        rows.append(("139", CLASS, WRITER, name, argv_sha))
        members.append({"name": name, "universe": m["universe"], "task_line": m["task_line"], "writer": WRITER,
                        "dtype": DTYPE, "producer_commit": producer, "producer_argv": argv, "stem": name,
                        "task_argv_sha256": argv_sha, "validation": shape, "reads": reads,
                        "code_sha256": executed[shape], "repeat": m["repeat"]})
    files[ROSTER139] = roster_text(rows)
    roster_sha = hashlib.sha256(files[ROSTER139].encode()).hexdigest()
    in_roots = [x for r in INPUT_ROOTS_139 for x in ("--input-root", r)]
    for m in members:
        v = vals[m["validation"]]
        argv_rel = f"{ATT139}/{m['name']}/argv.json"
        m["cmd"] = [f"{{W}}/{mpt.WRAPPER}", "--writer", WRITER, "--argv-json", f"{{W}}/{argv_rel}",
                    "--table", "{TABLE}", "--dtype", DTYPE, "--out", "{OUT}", "--out-root", "{ROOT}",
                    "--definition", "139", "--reference-free",
                    "--input-manifest", f"{{W}}/{INPUTS139}", "--expect-input-manifest-sha256", inputs_sha,
                    "--validation", v["done"], "--expect-validation-sha256", v["sha256"],
                    "--roster", f"{{W}}/{ROSTER139}", "--expect-roster-sha256", roster_sha,
                    *in_roots, "--producer-repo", "{PROD}"]
        m["inputs_sha256"] = {argv_rel: m["task_argv_sha256"], ROSTER139: roster_sha, INPUTS139: inputs_sha}
    by_universe = {m["universe"]: m for m in base["members"]}
    amembers, afiles, aroster = anchors(repo, commit, entries, ec, by_universe, producer)
    files.update(afiles)
    files[ANCHOR_ROSTER] = aroster
    aroster_sha = hashlib.sha256(aroster.encode()).hexdigest()
    for a in amembers:
        d = f"{ATT139}/anchor-{a['name']}"
        a["cmd"] = [f"{{W}}/{mpt.WRAPPER}", "--writer", WRITER, "--argv-json", f"{{W}}/{d}/argv.json",
                    "--reference", a["reference"], "--expect-reference-sha256", a["reference_sha256"],
                    "--table", "{TABLE}", "--dtype", DTYPE, "--out", "{OUT}", "--out-root", "{ROOT}",
                    "--definition", "139", "--roster", f"{{W}}/{ANCHOR_ROSTER}", "--expect-roster-sha256", aroster_sha,
                    "--read-pins", f"{{W}}/{d}/read-pins.json",
                    *(x for r in a.pop("input_roots") for x in ("--input-root", r)), "--producer-repo", "{PROD}"]
        a["inputs_sha256"] = {f"{d}/argv.json": a.pop("argv_sha256"),
                              f"{d}/read-pins.json": hashlib.sha256(files[f"{d}/read-pins.json"].encode()).hexdigest(),
                              ANCHOR_ROSTER: aroster_sha}
        a.update(writer=WRITER, dtype=DTYPE, producer_commit=producer)    # its evidence is C-BIND (no witness)
    first = members[0]
    make_table = [f"{{W}}/{mpt.WRAPPER}", "--writer", WRITER, "--argv-json", f"{{W}}/{ATT139}/{first['name']}/argv.json",
                  "--table", "{TABLE}", "--make-table", "--out-root", "{ROOT}", "--definition", "139",
                  *in_roots, "--producer-repo", "{PROD}"]
    return {"schema": SCHEMA, "class": U139, "writer": WRITER, "dtype": DTYPE, "commit": commit,
            "producer_commit": producer, "definition": U139_DEFINITION, "input_roots": list(INPUT_ROOTS_139),
            "input_manifest": {"path": INPUTS139, "sha256": inputs_sha},
            "roster": {"path": ROSTER139, "sha256": roster_sha},
            "validations": {k: {"done": v["done"], "sha256": v["sha256"], "universe": v["universe"],
                                "executed": executed[k]} for k, v in vals.items()},
            "fence": {"path": mpt.FENCE, "sha256": mpt.FENCE_SHA},
            "table": {"path": "table/of_inputs_5d_v2.table.npz", "cmd": make_table},
            "members": members,
            "anchors": {"roster": {"path": ANCHOR_ROSTER, "sha256": aroster_sha}, "members": amembers}}, files


# ------------------------------------------------------------------------- C_resp, DEF 135 (the class's validation)
#: C_resp's 135 validation (ENSEMBLE D:81-84: a class whose code set has no pilot member first runs ONE of its own
#: members by C-BIND on 135, as a fenced validation step before its 139 array). The class's references are the 11
#: committed MP-1 S1 unfolds (RELEASE-MANIFEST.tsv, ensemble C_resp, "fine-grid unfold"); each is a central DATA unfold
#: (`--construction data --pairs=-:-`, mp1_s1_tables.py:51-58), so no KI-113 replica. Their recorded code set is the
#: laterals' (s5p_numerics 7ad8ca0f, unfold_2d 8ebe0277, s5c_unfold 510d749a), which `code_set` re-derives at the
#: producer. The member's argv is the MP-1 S1 unfold line (mp1_s1_tables.py:51-58; the literal unfold-all.tsv line is
#: not committed, ENSEMBLE §1 table) on the tape-stage copies of its dumps (tapestage-20261212, cresp group), whose
#: sha256 must equal the reference's own input pins. ONE member: the table step builds one table from ITS dump
#: (ENSEMBLE §403, one table per dump), so the 11-table class is C_resp 139's design, not this one's.
CRESP = {"class": "cresp135", "writer": "s5p_numerics", "ensemble": "C_resp", "members": ("mp1s1_zero_b-_j-",)}
CRESP_TOP = "/pscratch/sd/j/josephrb/ensemble-tapestage-20261212"
CRESP_ROOT = f"{CRESP_TOP}/cresp/lateral"
CRESP_RECEIPT = f"{ENS}/tapestage-20261212/receipts/fetch-20261212T042344Z/s.out"
CRESP_RECEIPT_SHA = "b34842b7102f20b93d7b4831c90172b297e829b05acae66a7b8f6e4247935a02"
CRESP_DEFINITION = {"def": "135", "run": "C_resp's 135 validation: one member by C-BIND against its committed MP-1 S1 "
                                         "reference (ENSEMBLE D:81-84); the class's 139 array waits on it"}
CRESP_ATT = f"{HERE}/tables/attempts-cresp"


def cresp_receipt(repo, commit) -> dict[str, dict]:
    """{staged path: {sha256, bytes, pin}} of the tape-stage cresp group: the receipt JSON in the fetch OUT's s.out
    (schema tapestage-receipt/1, verdict PASS, dest_top the stage top), each row once."""
    raw = mpt.show(repo, commit, CRESP_RECEIPT, binary=True)
    if hashlib.sha256(raw).hexdigest() != CRESP_RECEIPT_SHA:
        raise Refused(f"{CRESP_RECEIPT} at {commit} is not the pinned tape-stage receipt")
    lines = raw.decode().splitlines()
    try:
        i = lines.index("{")
        doc = json.loads("\n".join(lines[i:lines.index("}", i) + 1]))
    except ValueError as exc:
        raise Refused(f"{CRESP_RECEIPT}: no receipt JSON ({exc})") from None
    if (doc.get("schema"), doc.get("verdict"), doc.get("dest_top")) != ("tapestage-receipt/1", "PASS", CRESP_TOP):
        raise Refused(f"{CRESP_RECEIPT}: not a PASS tapestage-receipt/1 for {CRESP_TOP}")
    rows = {}
    members = obj(obj(doc.get("groups")).get("cresp")).get("members")
    if not isinstance(members, list) or not all(isinstance(r, dict) for r in members):
        raise Refused(f"{CRESP_RECEIPT}: its cresp members are not a list of row objects")   # read-cresp-2, MINOR
    for r in members:
        path = f"{CRESP_TOP}/{r.get('dest')}"
        size = r.get("bytes")
        if path in rows or not mpt.HEX64.fullmatch(str(r.get("sha256"))) or not isinstance(size, int) \
                or isinstance(size, bool) or size <= 0:
            raise Refused(f"{CRESP_RECEIPT}: the row for {path} is repeated or malformed")
        rows[path] = {"sha256": r["sha256"], "bytes": r["bytes"], "pin": r.get("pin")}
    if len(rows) != 33:
        raise Refused(f"{CRESP_RECEIPT}: {len(rows)} cresp rows, not 33 (22 dumps, 11 unfolds)")
    return rows


def cresp_roster(repo, commit) -> dict[str, tuple[str, str]]:
    """{file name: (sha256, committed path)} of the C_resp fine-grid unfold rows of the frozen roster."""
    raw = mpt.show(repo, commit, MANIFEST, binary=True)
    if hashlib.sha256(raw).hexdigest() != MANIFEST_SHA:
        raise Refused(f"{MANIFEST} at {commit} is not the frozen roster")
    lines = raw.decode().splitlines()
    head = lines[0].split("\t")
    col = {k: head.index(k) for k in ("ensemble", "content", "file_name", "sha256", "location")}
    out = {}
    for line in lines[1:]:
        f = line.split("\t")
        if f[col["ensemble"]] == CRESP["ensemble"] and f[col["content"]] == "fine-grid unfold":
            loc = f[col["location"]]
            if not loc.startswith("repo:") or f[col["file_name"]] in out:
                raise Refused(f"C_resp row {f[col['file_name']]}: repeated, or its location is not repo:")
            out[f[col["file_name"]]] = (f[col["sha256"]], loc[len("repo:"):])
    if len(out) != 11:
        raise Refused(f"the roster has {len(out)} C_resp fine-grid unfold rows, not 11")
    return out


#: the reference's meta, key by key and of the same type, as the generated command makes it: its options, and
#: s5p_numerics' defaults for the ones it leaves out (estimator seed 42, no capacity, amplitude 0.0, nominal truth;
#: read-cresp-2, MINOR: an absent key or another seed refuses)
CRESP_META = {"construction": "data", "config": "R", "iters": 5, "threads": 32, "estimator_seed": 42, "capacity": None,
              "amplitude": 0.0, "truth": "nominal", "bootstrap_seed": None, "jitter_seed": None, "pseudo_seed": None,
              "split_key": None, "fixed_split_seed": None, "eavail_ratio_sha256": None}


def cresp_argv(variant: str, npz: str, bkg: str, npz_sha: str, bkg_sha: str) -> list[str]:
    """The MP-1 S1 unfold line (mp1_s1_tables.py:51-58) on the staged dumps, its --out the wrapper's own subtree."""
    return ["--npz", npz, "--bkg", bkg, "--expect-npz-sha256", npz_sha, "--expect-bkg-sha256", bkg_sha,
            "--config", "R", "--iters", "5", "--construction", "data", "--pairs=-:-", "--tag", f"mp1s1_{variant}",
            "--threads", "32", "--out", "$OUT/product"]


def build_cresp135(repo, commit, producer):
    """C_resp's 135 validation table: ONE member, C-BIND against its committed reference, at the producer whose files
    hash to the reference's recorded code set."""
    rows = cresp_receipt(repo, commit)
    roots = mpt.fence(repo, commit)
    roster = cresp_roster(repo, commit)
    # the receipt's 33 rows are EXACTLY each roster variant's lateral dump, its background and its unfold, the unfold at
    # the roster's digest (read-cresp-1, MINOR): a repinned receipt of another composition refuses
    variants = [re.fullmatch(r"mp1s1_([a-z0-9_]+)_b-_j-\.npz", f) for f in sorted(roster)]
    if None in variants:
        raise Refused(f"a C_resp roster row is not mp1s1_<variant>_b-_j-.npz: {sorted(roster)}")
    want = {f"{CRESP_TOP}/cresp/{d}" for v in variants for d in
            (f"lateral/lat_{v.group(1)}.npz", f"lateral/lat_{v.group(1)}_bkg.npz", f"unf/{v.group(0)}")}
    if set(rows) != want or any(rows[f"{CRESP_TOP}/cresp/unf/{f}"]["sha256"] != roster[f][0] for f in roster):
        raise Refused(f"{CRESP_RECEIPT}: its rows are not the roster variants' dumps, backgrounds and unfolds")
    writer, members, files = CRESP["writer"], [], {}
    for name in CRESP["members"]:
        m = re.fullmatch(r"mp1s1_([a-z0-9_]+)_b-_j-", name)
        if m is None or f"{name}.npz" not in roster:
            raise Refused(f"{name}: not a C_resp row of the frozen roster")
        variant = m.group(1)
        ref_sha, ref_path = roster[f"{name}.npz"]
        raw = mpt.show(repo, commit, ref_path, binary=True)
        if hashlib.sha256(raw).hexdigest() != ref_sha:
            raise Refused(f"{name}: {ref_path} is not the roster's {ref_sha}")
        meta = json.loads(str(np.load(io.BytesIO(raw), allow_pickle=False)["meta"]))
        bad = sorted(k for k, v in CRESP_META.items() if k not in meta or type(meta[k]) is not type(v) or meta[k] != v)
        if bad:
            raise Refused(f"{name}: the reference is not a central data unfold of the MP-1 S1 line at the defaults its "
                          f"command uses (R, 5 iters, 32 threads, estimator seed 42): {bad}")
        npz, bkg = f"{CRESP_ROOT}/lat_{variant}.npz", f"{CRESP_ROOT}/lat_{variant}_bkg.npz"
        reads = {npz: meta["input_npz_sha256"], bkg: meta["bkg_dump_sha256"]}
        for p, digest in reads.items():
            if obj(rows.get(p)).get("sha256") != digest:
                raise Refused(f"{name}: {p} is not a tape-stage receipt row with the reference's pin {digest}")
            if mpt.fenced(p, roots):
                raise Refused(f"{name}: {p} lies under a cov2d protected path")
        argv = cresp_argv(variant, npz, bkg, *reads.values())
        code = mpt.code_set(repo, commit, producer, meta)
        base = f"{CRESP_ATT}/{name}"
        files[f"{base}/argv.json"] = json.dumps(argv, indent=1, sort_keys=True) + "\n"
        cmd = [f"{{W}}/{mpt.WRAPPER}", "--writer", writer, "--argv-json", f"{{W}}/{base}/argv.json",
               "--reference", f"{{W}}/{ref_path}", "--expect-reference-sha256", ref_sha,
               "--table", "{TABLE}", "--dtype", DTYPE, "--out", "{OUT}", "--out-root", "{ROOT}",
               "--input-root", CRESP_ROOT, "--producer-repo", "{PROD}"]
        members.append({
            "name": name, "pair": "-:-", "task_line": "measurement-paper/phase1/mp1/mp1_s1_tables.py:51-58",
            "writer": writer, "dtype": DTYPE, "producer_commit": producer, "producer_argv": argv,
            "reference": ref_path, "reference_sha256": ref_sha, "relocation": {}, "read_pins": {}, "cmd": cmd,
            "inputs_sha256": {f"{base}/argv.json": hashlib.sha256(files[f"{base}/argv.json"].encode()).hexdigest()},
            "reads": dict(sorted(reads.items())), "code_sha256": code,
            "repeat": {"record": "run.json", "products": ["product/*.npz"],
                       "bitwise": ["product/ensemble-columns/*.npz", "product/ensemble-union/*.npz"]}})
    first = members[0]
    make_table = [f"{{W}}/{mpt.WRAPPER}", "--writer", writer, "--argv-json", f"{{W}}/{CRESP_ATT}/{first['name']}/argv.json",
                  "--table", "{TABLE}", "--make-table", "--out-root", "{ROOT}", "--input-root", CRESP_ROOT,
                  "--producer-repo", "{PROD}"]
    stem = Path(first["producer_argv"][1]).stem
    return {"schema": SCHEMA, "class": CRESP["class"], "writer": writer, "dtype": DTYPE, "commit": commit,
            "producer_commit": producer, "staging_root": CRESP_TOP, "input_roots": [CRESP_ROOT],
            "receipt": {"path": CRESP_RECEIPT, "sha256": CRESP_RECEIPT_SHA}, "flux_receipt": None,
            "manifest": {"path": MANIFEST, "sha256": MANIFEST_SHA},
            "fence": {"path": mpt.FENCE, "sha256": mpt.FENCE_SHA},
            "definition": CRESP_DEFINITION,
            "table": {"path": f"table/{stem}.table.npz", "cmd": make_table},
            "members": members}, files


# ----------------------------------------------------------------------- C_resp, DEF 139 (C-BIND against U-B's 2e)
#: C_resp's DEF 139 array (ENSEMBLE §2 inputs table: `mp1_<v>_v2.npz` x 11, "WAIT on P's revision, then U-B"). eav139's
#: U-B (binding-u1 §4, job 63090886, COMPLETED 0:0) ran step 2e: the MP-1 S1 unfold line on each of P rev 3's
#: `mp1_<v>_v2.npz` with the REBOUND `lat_<v>_bkg.npz`, one product per variant. Every C_resp row therefore HAS a DEF
#: 139 reference, so each of the 11 members is a DEF 139 reproduction by C-BIND (the wrapper's `--definition 139`
#: with a roster: universes139's C-ANCHOR form), never reference-free. Pins come only from the committed U-B fetch
#: (`receipts/fetch-20261213-ub`, eav139's PASS lanes): the products and rebound backgrounds from its npz.manifest,
#: each cross-checked with the lane's steps.json; the patched dumps from the steps' verify rows. The argv is U-B's own
#: committed config-ub-lane<N>.json step with its `__SHA__` filled and `--out` re-pointed, and must equal the MP-1 S1
#: line (`cresp_argv`). One kinematics table PER DUMP (ENSEMBLE §403): 11 tables, one per member.
CRESP139 = {"class": "cresp139", "writer": "s5p_numerics", "ensemble": "C_resp"}
UB = "docs/orchestration/state/v2-20261130/eavail139/binding-u1/"
UB_FETCH = UB + "receipts/fetch-20261213-ub/"
UB_MANIFEST = UB_FETCH + "npz.manifest.txt"
UB_MANIFEST_SHA = "f10321640340bef3bf94a954642789fdf1896a25799b9022ac97cfc26cbf3294"
UB_STEPS_SHA = {1: "56a4b57cba33b1af061b58804952f25866e900fb886d5ee168f3374c9c755eed",
                2: "9b51e83b9aa9c6906c0205c4a5b3aae2b02d7dece78b2817eefd9f1e274179c4",
                3: "db491d06681f4c2817fffa669c9350126cbda8445f9c7bec21d182ed5f47dfc0",
                4: "33b2a8db0f987fa5e925bb3155c322cdfbbc9abef75b1544aee2f006404c5171",
                5: "122febc341065a39b801637a1324c460813cd1d92f5700934b20cc1b74edd7ca",
                6: "7af5df5f8c4f537c5dc48ee0589bbfcae420de75d930e85142d5db6d1f56d370",
                7: "28f02f6dc7bdcec04434c6aa8937eef0c084604da95c3c0119a89414a32b121a"}
UB_JOB = "63090886"
UB_ROOT = PS + "eav139-u1b/"
UB_P3 = PS + "eav139-b3-p3/mp1/out"
UB_DEPLOY = UB_ROOT + "deploy-4e4b4f56/"
#: U-B's 2e ran s5p_numerics from its deploy-4e4b4f56; the class's producer (c1cba7bf, cresp135's) has every file of
#: that deploy's code record byte for byte, except this one: 4e4b4f56 ADDS s5p_truths' `fine_ratio` truth kind (commit
#: 66cf3129), which the MP-1 S1 line (truth nominal) never dispatches, and s5p_truths is outside the product's recorded
#: code set (s5n_pseudo.code_digests). Pinned on both sides: any other difference refuses.
UB_CODE_DIFF = {"nd-unfolding/s5p_truths.py": ("6c6dbc052785fbcbb37f0a1475d6222ed264fd67a3f7741df45c5233a34d0632",
                                               "da60de3faf9972e58d5a980a20aec9c1c367aa06cfae7c41dabadbb53bb8ff2b")}
CRESP139_DEFINITION = {"def": "139", "run": "C_resp's DEF 139 array: its 11 rows by C-BIND against eav139's U-B 2e "
                                            "products (binding-u1 §4, job 63090886); it waits on cresp135's "
                                            "VALIDATION PASS (ENSEMBLE D:81-84)"}
CRESP139_ATT = f"{HERE}/tables/attempts-cresp139"
CRESP139_ROSTER = f"{HERE}/tables/rosters/cresp-139.tsv"


def ub_fetch_pass(repo, commit) -> None:
    """The U-B fetch is a PASS on every lane cresp139 takes a pin from (eav139, 2026-12-14: pins only from PASS lanes):
    the connect's rc 0, the job COMPLETED 0:0, no STOP line, and each lane's evidence and SHA256SUMS checks OK."""
    if mpt.show(repo, commit, UB_FETCH + "rc.txt").strip() != "0":
        raise Refused(f"{UB_FETCH}rc.txt is not 0")
    job = mpt.show(repo, commit, UB_FETCH + "sacct-job.txt").strip().split("|")
    if job[:4] != [UB_JOB, "eav139_u1b", "COMPLETED", "0:0"]:
        raise Refused(f"{UB_FETCH}sacct-job.txt is not job {UB_JOB} eav139_u1b COMPLETED 0:0: {job[:4]}")
    if mpt.show(repo, commit, UB_FETCH + "STOP-LINES.txt") != "":
        raise Refused(f"{UB_FETCH}STOP-LINES.txt is not empty")
    for lane in UB_STEPS_SHA:
        if mpt.show(repo, commit, f"{UB_FETCH}evidence-lane{lane}.txt") != "EVIDENCE OK\n":
            raise Refused(f"U-B lane {lane}: its evidence is not exactly EVIDENCE OK")
        if not re.fullmatch(r"SUMS OK \([0-9]+ verified\)\n", mpt.show(repo, commit, f"{UB_FETCH}sums-check-lane{lane}.txt")):
            raise Refused(f"U-B lane {lane}: its SHA256SUMS check is not OK")


def ub_manifest(repo, commit) -> dict[str, str]:
    """{fetched path (./out/lane<N>/out/...): sha256} of the pinned U-B npz manifest, each path once."""
    raw = mpt.show(repo, commit, UB_MANIFEST, binary=True)
    if hashlib.sha256(raw).hexdigest() != UB_MANIFEST_SHA:
        raise Refused(f"{UB_MANIFEST} at {commit} is not the pinned U-B npz manifest")
    out = {}
    for line in raw.decode().splitlines()[1:]:
        f = line.split()
        if len(f) != 3 or not re.fullmatch(r"[0-9a-f]{64}", f[0]) or not f[1].isdigit() or f[2] in out:
            raise Refused(f"{UB_MANIFEST}: a malformed or repeated line: {line!r}")
        out[f[2]] = f[0]
    return out


def ub_steps(repo, commit, lane: int) -> dict[str, dict]:
    """{step name: step} of U-B lane ``lane``'s steps.json, at its pin, each name once."""
    raw = mpt.show(repo, commit, f"{UB_FETCH}out/lane{lane}/out/steps.json", binary=True)
    if hashlib.sha256(raw).hexdigest() != UB_STEPS_SHA[lane]:
        raise Refused(f"U-B lane {lane}: steps.json is not the pinned {UB_STEPS_SHA[lane]}")
    steps = json.loads(raw)
    if not isinstance(steps, list) or not all(isinstance(s, dict) and isinstance(s.get("step"), str) for s in steps):
        raise Refused(f"U-B lane {lane}: steps.json is not a list of step objects")
    names = [s["step"] for s in steps]
    if len(set(names)) != len(names):
        raise Refused(f"U-B lane {lane}: steps.json repeats a step")
    return {s["step"]: s for s in steps}


def ub_code(repo, producer, config: dict, lane: int) -> None:
    """Every file of U-B's deploy-4e4b4f56 code record is the producer's, byte for byte, except UB_CODE_DIFF's."""
    code = obj(config.get("code"))
    mine = {k[len(UB_DEPLOY):]: v for k, v in code.items() if k.startswith(UB_DEPLOY)}
    if "nd-unfolding/s5p_numerics.py" not in mine:
        raise Refused(f"U-B lane {lane}: its code record has no {UB_DEPLOY}nd-unfolding/s5p_numerics.py")
    for rel, digest in sorted(mine.items()):
        got = hashlib.sha256(mpt.show(repo, producer, rel, binary=True)).hexdigest()
        if rel in UB_CODE_DIFF:
            if (got, digest) != UB_CODE_DIFF[rel]:
                raise Refused(f"U-B lane {lane}: {rel} is {got} at the producer and {digest} in U-B, not the pinned pair")
        elif got != digest:
            raise Refused(f"U-B lane {lane}: {rel} at {producer} is {got}, not U-B's executed {digest}")


def build_cresp139(repo, commit, producer):
    """C_resp's DEF 139 table: the 11 roster rows, each a DEF 139 reproduction by C-BIND against its U-B 2e product,
    one kinematics table per member's dump."""
    ub_fetch_pass(repo, commit)
    roster = cresp_roster(repo, commit)
    manifest = ub_manifest(repo, commit)
    roots = mpt.fence(repo, commit)
    found = {}
    for lane in sorted(UB_STEPS_SHA):
        config = json.loads(mpt.show(repo, commit, f"{UB}config-ub-lane{lane}.json"))
        steps = ub_steps(repo, commit, lane)
        ub_code(repo, producer, config, lane)
        for st in config.get("steps") or []:
            if st.get("kind") != "rerun" or st.get("tool") != UB_DEPLOY + "nd-unfolding/s5p_numerics.py":
                continue
            m = re.fullmatch(r"rerun-mp1s1_([a-z0-9_]+)", str(st.get("name")))
            if m is None or m.group(1) in found:
                raise Refused(f"U-B lane {lane}: an s5p_numerics step {st.get('name')!r} is unnamed or repeated")
            found[m.group(1)] = (lane, st, steps)
    want = {re.fullmatch(r"mp1s1_([a-z0-9_]+)_b-_j-\.npz", f) for f in roster}
    if None in want or set(found) != {v.group(1) for v in want}:
        raise Refused(f"U-B's 2e variants {sorted(found)} are not the roster's 11 C_resp rows")
    writer, members, files, rows = CRESP139["writer"], [], {}, []
    for variant in sorted(found):
        lane, st, steps = found[variant]
        name = f"mp1s1_{variant}_b-_j-"
        out = f"{UB_ROOT}lane{lane}/out"
        npz, bkg = f"{UB_P3}/mp1_{variant}_v2.npz", f"{out}/bkg_{variant}/lat_{variant}_bkg.npz"
        ref = f"{out}/mp1s1_{variant}/{name}.npz"
        verify = [s for s in steps.values() if s.get("kind") == "verify" and s.get("path") == npz]
        if len(verify) != 1 or verify[0].get("sha256") != verify[0].get("expect") \
                or not re.fullmatch(r"[0-9a-f]{64}", str(verify[0].get("sha256"))):
            raise Refused(f"{name}: lane {lane}'s steps verify {npz} {len(verify)} times, or not at its expected digest")
        npz_sha = verify[0]["sha256"]
        rb, run = steps.get(f"rerun-bkg_{variant}"), steps.get(f"rerun-mp1s1_{variant}")
        bkg_sha = manifest.get(f"./out/lane{lane}/out/bkg_{variant}/lat_{variant}_bkg.npz")
        ref_sha = manifest.get(f"./out/lane{lane}/out/mp1s1_{variant}/{name}.npz")
        if not (isinstance(rb, dict) and rb.get("rc") == 0 and rb.get("outputs") == {bkg: bkg_sha} and bkg_sha):
            raise Refused(f"{name}: the rebound background is not lane {lane}'s rc-0 output at the manifest's digest")
        if not (isinstance(run, dict) and run.get("rc") == 0 and run.get("outputs") == {ref: ref_sha} and ref_sha):
            raise Refused(f"{name}: the reference is not lane {lane}'s rc-0 2e product at the manifest's digest")
        argv = list(st.get("argv") or [])
        if mpt.option(argv, "--npz") != npz or mpt.option(argv, "--bkg") != bkg \
                or mpt.option(argv, "--out") != f"{out}/mp1s1_{variant}" or argv.count("__SHA__") != 2:
            raise Refused(f"{name}: lane {lane}'s 2e argv does not read {npz} and {bkg} into {out}/mp1s1_{variant}")
        set_option(argv, "--expect-npz-sha256", npz_sha)
        set_option(argv, "--expect-bkg-sha256", bkg_sha)
        set_option(argv, "--out", "$OUT/product")
        if argv != cresp_argv(variant, npz, bkg, npz_sha, bkg_sha):
            raise Refused(f"{name}: lane {lane}'s 2e argv is not the MP-1 S1 unfold line")
        mroots = sorted({UB_P3, f"{out}/bkg_{variant}", f"{out}/mp1s1_{variant}"})
        for p in (npz, bkg, ref, *mroots):
            if mpt.fenced(p, roots):
                raise Refused(f"{name}: {p} lies under a cov2d protected path")
        ref135_sha, ref135_path = roster[f"{name}.npz"]
        raw = mpt.show(repo, commit, ref135_path, binary=True)
        if hashlib.sha256(raw).hexdigest() != ref135_sha:
            raise Refused(f"{name}: {ref135_path} is not the roster's {ref135_sha}")
        # the member's code set: the recorded code set of its 135 reference at the producer (the wrapper re-derives it
        # from the 139 reference's meta at run time; ub_code has shown U-B executed those same bytes)
        code = mpt.code_set(repo, commit, producer, json.loads(str(np.load(io.BytesIO(raw), allow_pickle=False)["meta"])))
        base = f"{CRESP139_ATT}/{name}"
        files[f"{base}/argv.json"] = dump(argv)
        rows.append(("C_resp", f"U-B lane {lane} (139)", "fine-grid unfold", f"{name}.npz", ref_sha, f"pscratch:{ref}"))
        members.append({
            "name": name, "pair": "-:-", "lane": lane,
            "task_line": f"{UB}config-ub-lane{lane}.json rerun-mp1s1_{variant}",
            "writer": writer, "dtype": DTYPE, "producer_commit": producer, "producer_argv": argv,
            "reference": ref, "reference_sha256": ref_sha, "relocation": {}, "read_pins": {},
            "reads": dict(sorted({npz: npz_sha, bkg: bkg_sha}.items())), "code_sha256": code, "input_roots": mroots,
            "table": f"table/{Path(npz).stem}.table.npz",
            "repeat": {"record": "run.json", "products": ["product/*.npz"],
                       "bitwise": ["product/ensemble-columns/*.npz", "product/ensemble-union/*.npz"]}})
    files[CRESP139_ROSTER] = roster_text_header(rows)
    roster_sha = hashlib.sha256(files[CRESP139_ROSTER].encode()).hexdigest()
    tables = []
    for m in members:
        argv_rel = f"{CRESP139_ATT}/{m['name']}/argv.json"
        in_roots = [x for r in m["input_roots"] for x in ("--input-root", r)]
        m["cmd"] = [f"{{W}}/{mpt.WRAPPER}", "--writer", writer, "--argv-json", f"{{W}}/{argv_rel}",
                    "--reference", m["reference"], "--expect-reference-sha256", m["reference_sha256"],
                    "--table", "{TABLE}", "--dtype", DTYPE, "--out", "{OUT}", "--out-root", "{ROOT}",
                    "--definition", "139", "--roster", f"{{W}}/{CRESP139_ROSTER}", "--expect-roster-sha256", roster_sha,
                    *in_roots, "--producer-repo", "{PROD}"]
        m["inputs_sha256"] = {argv_rel: hashlib.sha256(files[argv_rel].encode()).hexdigest(), CRESP139_ROSTER: roster_sha}
        tables.append({"member": m["name"], "path": m["table"],
                       "cmd": [f"{{W}}/{mpt.WRAPPER}", "--writer", writer, "--argv-json", f"{{W}}/{argv_rel}",
                               "--table", "{TABLE}", "--make-table", "--out-root", "{ROOT}", "--definition", "139",
                               *in_roots, "--producer-repo", "{PROD}"]})
    return {"schema": SCHEMA, "class": CRESP139["class"], "writer": writer, "dtype": DTYPE, "commit": commit,
            "producer_commit": producer, "definition": CRESP139_DEFINITION,
            "input_roots": sorted({r for m in members for r in m["input_roots"]}),
            "ub": {"manifest": {"path": UB_MANIFEST, "sha256": UB_MANIFEST_SHA}, "job": UB_JOB,
                   "steps": {str(k): {"path": f"{UB_FETCH}out/lane{k}/out/steps.json", "sha256": v}
                             for k, v in UB_STEPS_SHA.items()}, "code_diff": {k: list(v) for k, v in UB_CODE_DIFF.items()}},
            "manifest": {"path": MANIFEST, "sha256": MANIFEST_SHA},
            "roster": {"path": CRESP139_ROSTER, "sha256": roster_sha},
            "fence": {"path": mpt.FENCE, "sha256": mpt.FENCE_SHA},
            "tables": tables, "members": members}, files


def roster_text_header(rows) -> str:
    """An ensemble-roster TSV (the wrapper's roster_member columns), one row per member."""
    return "ensemble\tset\tcontent\tfile_name\tsha256\tlocation\n" + "".join("\t".join(r) + "\n" for r in rows)


# ----------------------------------------------------------------------------- set A, DEF 139 (production, KI-113 fixed)
#: DIR-RULING-SETA139-SCOPE-20261215 (a): set A's 50 C_stat bootstrap rows data_b{b}_j{100+b} (s2-num-tasks lines 6-15,
#: five pairs a line), each run reference-free at DEF 139 through fixval/ens_data_fix.py --reference-free on P''
#: (1a087925, PTAG producer-abdc88c5-ki113): C-SAMECODE against the setA fix validation (swap 6: a fix validation of THIS
#: fix whose executed set is M'), C-INPUT against inputs-139.json, the frozen ensemble-roster/1. The central data_b-_j-
#: is NOT a member (swap 6 refuses b = "-"; it is a separate item). The validation is read from a COMMITTED fetch of the
#: setA fix validation's PASS (``--validation-fetch``): until that fetch is committed no real table exists.
SA139 = {"class": "setA139", "writer": "s5p_numerics", "ensemble": "C_stat set A", "n_release": 50,
         "lines": tuple(range(6, 16)), "tag": "data"}
SA139_DEFINITION = {"def": "139",
                    "run": "production: reference-free through ens_data_fix.py --reference-free (C-SAMECODE against "
                           "the setA fix validation, C-INPUT, the frozen ensemble-roster/1), reading eav139's DEF 139 "
                           "inputs in place (DIR-RULING-SETA139-SCOPE-20261215 (a))",
                    "not_members": "the central data_b-_j- (the fix does not reach b = '-'; a separate item)",
                    "u_a": "the comparison with U-A's 50 replicas and central is a DECLARED difference, not a gate"}
#: the npz and the designated dump only: an s5p_numerics data member reads nothing else (INPUT_ROOTS_139 less the flux
#: stage, which only a Flux universe reads)
SA139_INPUT_ROOTS = (V2.rstrip("/"), PS + "eav139-u1a/lane4/out/bkg")
ATT_SA139 = f"{HERE}/tables/attempts-setA139"
ROSTER_SA139 = f"{HERE}/tables/rosters/setA-139.tsv"
SA139_VAL_MEMBER = "data_b1_j101"         # the setA fix validation's one member (SETA["name"])


def fixval_digests(repo, commit) -> dict:
    """ens_data_fix's wrapper_code_digests (swap 3) at --commit: ensemble_data's and ensemble_common's, plus each
    fixval/*.py but test_*.py as fixval/<name> (fixval_core.fixval_code_digests)."""
    out = {Path(p).name: hashlib.sha256(mpt.show(repo, commit, p, binary=True)).hexdigest() for p in (mpt.WRAPPER, COMMON)}
    fdir = str(Path(FIXVAL).parent)
    names = sorted(p for p in mpt.git(repo, "ls-tree", "-r", "--name-only", commit, fdir + "/").split()
                   if p.endswith(".py") and "/" not in p[len(fdir) + 1:] and not Path(p).name.startswith("test_"))
    if not names:
        raise Refused(f"{fdir}: no fixval module at {commit}")
    out.update({f"fixval/{Path(p).name}": hashlib.sha256(mpt.show(repo, commit, p, binary=True)).hexdigest()
                for p in names})
    return out


SETA_PW_RE = re.compile(r"/pscratch/sd/j/josephrb/ensemble-arraysa-setA-[0-9]{8}T[0-9]{6}Z")
SETA_TABLE = f"{HERE}/tables/arrays-a-setA.json"
SETA_RUN_SCHEMA = "ensemble-arrays-a-run/1"            # run_arrays_a.RUN_SCHEMA
#: the pin ensemble_data.code_pins adds to every member's code set beside the reference's (ensemble_data.py:545-546)
SA139_STAGE1 = "nd-unfolding/s5p_stage1_inspect.py"
_PW_LINE = re.compile(rb"host=\S+ start=\S+ PW=(\S+)")
_FOOTER = re.compile(rb"end=\S+ rc=0")
#: the wrapper files the frozen guard runs from (ensemble_data imports ensemble_common and evw5d; evw5d loads
#: ess_capture at its pin; fixval_core imports ens_capture and ens_identity), materialized from --commit's blobs
FROZEN_PATHS = ("nd-unfolding/ensemble", "nd-unfolding/evw5d/evw5d.py", "nd-unfolding/ess_e/ess_capture.py")
#: run in the child (python -I, env -i, cwd a temp dir): every materialized file is first re-hashed against
#: --commit's git blob id (and nothing else is there), THEN the frozen fix_code_guard and code_pins run
_FROZEN_CHILD = r'''
import hashlib, json, sys
from pathlib import Path
cfg = json.loads(Path(sys.argv[1]).read_text())
w = Path(cfg["wrapper"])
def stop(why):
    print(json.dumps({"refused": why})); sys.exit(3)
have = sorted(str(p.relative_to(w)) for p in w.rglob("*") if p.is_file())
if have != sorted(cfg["blobs"]):
    stop("the materialized wrapper is not exactly --commit's files")
for rel, blob in cfg["blobs"].items():
    data = (w / rel).read_bytes()
    if hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest() != blob:
        stop(f"{rel} is not --commit's blob {blob}")
sys.dont_write_bytecode = True
sys.path[:0] = [str(w / "nd-unfolding/ensemble/fixval"), str(w / "nd-unfolding/ensemble")]
import fixval_core as fv
import ensemble_data as ed
names = cfg["names"]
fv.cap._tracked_by_basename = lambda root: {k: list(v) for k, v in names.items()}
try:
    guard = fv.fix_code_guard([cfg["reference"]], cfg["producer"], cfg["fix"])
    row = guard["rows"][0]
    pins = ed.code_pins({"code_sha256": row["files"]}, Path(cfg["producer"]), cfg["writer"])
except (fv.ec.Refused, ed.Stop) as exc:
    stop(str(exc))
print(json.dumps({"files": row["files"], "reference_files": row["reference_files"],
                  "pins": {str(Path(p).relative_to(cfg["producer"])): v for p, v in pins.items()}}))
'''


def _materialize(repo, commit, dest: Path) -> dict:
    """--commit's FROZEN_PATHS under ``dest`` (git archive), and {repo-relative path: git blob id} from git ls-tree."""
    tar = dest.parent / "frozen.tar"
    subprocess.run(["git", "-C", str(repo), "archive", "-o", str(tar), commit, *FROZEN_PATHS], check=True,
                   capture_output=True)
    with tarfile.open(tar) as tf:
        tf.extractall(dest, filter="data")
    tar.unlink()
    blobs = {}
    for line in mpt.git(repo, "ls-tree", "-r", commit, "--", *FROZEN_PATHS).splitlines():
        meta, _, path = line.partition("\t")
        mode, kind, blob = meta.split()
        if kind != "blob" or mode not in ("100644", "100755"):
            raise Refused(f"{path}: not a plain file at {commit}")
        blobs[path] = blob
    return blobs


def frozen_guard(repo, commit, producer: str, fix: dict, fix_sha: str, ref_name: str, ref_raw: bytes) -> dict:
    """swap 6's own M' derivation (read 2 of setA139, M3): the FROZEN fixval_core.fix_code_guard on the committed release
    npz, the KI-113 record and --producer's tracked tree (every declared file tracked once at its declared digest,
    present in the reference or not; every other recorded file the producer's of that basename; a real delta), then
    the frozen ensemble_data.code_pins on its M' set. Both run from --commit's bytes in a child (python -I -B, env -i,
    cwd a temp dir) that re-hashes them against --commit's blobs first. Returns {"files", "reference_files", "pins"}
    (pins: repo-relative path -> sha256, the stage-1 pin included at the frozen value)."""
    names: dict = {}
    for rel in mpt.git(repo, "ls-tree", "-r", "--name-only", producer).splitlines():
        names.setdefault(Path(rel).name, []).append(rel)
    meta = json.loads(str(np.load(io.BytesIO(ref_raw), allow_pickle=False)["meta"]))
    recorded = {k.rsplit(":", 1)[-1] for k in obj(meta.get("code_sha256"))}
    with tempfile.TemporaryDirectory(prefix="arraysa-frozen-") as tmp:
        t = Path(tmp)
        wrapper, prod, ref = t / "wrapper", t / "producer", t / "ref" / ref_name
        blobs = _materialize(repo, commit, wrapper)
        for base in {*fix["files"], *recorded}:
            for rel in names.get(base, []):
                (prod / rel).parent.mkdir(parents=True, exist_ok=True)
                (prod / rel).write_bytes(mpt.show(repo, producer, rel, binary=True))
        prod.mkdir(exist_ok=True)
        ref.parent.mkdir()
        ref.write_bytes(ref_raw)
        cfg = t / "cfg.json"
        cfg.write_text(json.dumps({"wrapper": str(wrapper), "blobs": blobs, "names": names, "producer": str(prod),
                                   "reference": str(ref), "writer": SA139["writer"],
                                   "fix": {"path": FIX_FILES, "sha256": fix_sha, "pr": fix["pr"], "head": fix["head"],
                                           "files": fix["files"]}}))
        (t / "cwd").mkdir()
        r = subprocess.run(["/usr/bin/env", "-i", "PATH=/usr/bin:/bin", sys.executable, "-I", "-B", "-c", _FROZEN_CHILD,
                            str(cfg)], cwd=t / "cwd", capture_output=True, text=True, stdin=subprocess.DEVNULL,
                           timeout=600)
    try:
        out = json.loads(r.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        raise Refused(f"the frozen guard did not run (rc {r.returncode}): {r.stderr[-600:]}") from None
    if r.returncode != 0 or "refused" in out:
        raise Refused(f"the frozen guard refuses the setA fix validation's code: {out.get('refused')}")
    return out


def strict_json(raw: bytes, what: str):
    """JSON with no repeated key and no NaN/Infinity (the wrapper's own reader refuses both)."""
    def pairs(items):
        keys = [k for k, _ in items]
        if len(keys) != len(set(keys)):
            raise Refused(f"{what}: a repeated JSON key")
        return dict(items)

    def constant(c):
        raise Refused(f"{what}: the JSON constant {c}")
    try:
        return json.loads(raw.decode("utf-8"), object_pairs_hook=pairs, parse_constant=constant)
    except (UnicodeDecodeError, ValueError) as exc:
        raise Refused(f"{what}: not JSON ({exc})") from None


def setA_fetch(raw: bytes, fetch: str) -> tuple[str, dict]:
    """(the PW, {path: bytes}) of a committed fetch_arrays_a.sh output read at the TOP level (read 2 of setA139, M2):
    the PW is the first line's (never a line inside a dumped log), a production setA PW; the evidence is the blocks
    before the first top-level TAIL or MANIFEST line (check_packing_arrays_a.fetch_sections), never a block-shaped
    line in an unframed log tail; and the fetch ended (its last line ``end=... rc=0``) after its manifest."""
    try:
        pre, blocks, end = cp.fetch_sections(raw)
    except cp.Unreadable as exc:
        raise Refused(f"{fetch}: {exc}") from None
    m = _PW_LINE.fullmatch(pre[0]) if pre else None
    if not m or not SETA_PW_RE.fullmatch(m[1].decode()):
        raise Refused(f"{fetch}: its first line is not the PW line of a setA production PW")
    lines = raw[end:].split(b"\n")
    if not (raw.endswith(b"\n") and raw[end:].startswith((b"== TAIL ", b"== MANIFEST")) and b"== MANIFEST" in raw[end:]
            and _FOOTER.fullmatch(lines[-2])):
        raise Refused(f"{fetch}: not a whole fetch (its manifest, then a last line end=... rc=0)")
    return m[1].decode(), blocks


def setA_validation(repo, commit, fetch: str, producer: str, fix: dict, fix_sha: str) -> dict:
    """The setA fix validation's PASS, from its COMMITTED fetch (fetch_arrays_a.sh of ONE setA production PW):

    * the fetch, read at the top level (setA_fetch): the PW from its first line, the evidence before any log tail;
    * task 0's main and repeat records (the class has one member, so one task), each a PASS of the committed setA
      table at its sha, at --producer, at ONE deploy commit, on the plan.json committed at that commit, sharing their
      preflight and kinematics table; main's one attempt and repeat's witness both data_b1_j101 at rc 0, PASS, checks
      PASS on two named nodes, and C-REPEAT PASS on that pair (read 2 of setA139, M1);
    * the member's three records the fetch dumps (main/task-0/data_b1_j101/): the done chain as
      ensemble_common.done_chain checks it; the member's SHA256SUMS lists the bitwise digests C-REPEAT compared; its
      run.json ran on main's attempt node, on the first step's kinematics table, with this PW's deploy reference and
      producer paths, and its task_argv is the committed argv.json at the setA table's digest;
    * run.json, field by field as ensemble_data.validation_code and swap 6 check it (verdict, mode, C-BIND pass and
      kind, the fix record, the argv snapshot, definition 135, writer, class, wrapper digests, the reference);
    * the code: swap 6's own derivation, by the FROZEN fix_code_guard and code_pins (frozen_guard): the run's
      reference_code_sha256 is the guard's reference files, its executed set the code_pins of the guard's M' set, and
      the setA table's code set plus the stage-1 pin is that set too (read 2 of setA139, M3).

    Returns the done marker's absolute path and sha256, the executed set (repo-relative paths) and the fetch."""
    raw = mpt.show(repo, commit, fetch, binary=True)
    pw, blocks = setA_fetch(raw, fetch)
    traw = mpt.show(repo, commit, SETA_TABLE, binary=True)
    tsha = hashlib.sha256(traw).hexdigest()
    table = strict_json(traw, SETA_TABLE)
    if [m.get("name") for m in table.get("members", [])] != [SA139_VAL_MEMBER] or table.get("producer_commit") != producer:
        raise Refused(f"{SETA_TABLE}: not the one-member setA table at {producer}")
    member = table["members"][0]
    argv_keys = [k for k in member.get("inputs_sha256", {}) if k.endswith(f"/attempts-setA/{SA139_VAL_MEMBER}/argv.json")]
    if len(argv_keys) != 1:
        raise Refused(f"{SETA_TABLE}: its member pins no one argv.json")
    argv_sha = member["inputs_sha256"][argv_keys[0]]
    argv_raw = mpt.show(repo, commit, argv_keys[0], binary=True)
    if hashlib.sha256(argv_raw).hexdigest() != argv_sha:
        raise Refused(f"{argv_keys[0]} is not the setA table's argv digest {argv_sha}")
    tasks = sorted(p for p in blocks if re.fullmatch(r"(main|repeat)/task-[0-9]+/arrays-run\.json", p))
    if tasks != ["main/task-0/arrays-run.json", "repeat/task-0/arrays-run.json"]:
        raise Refused(f"{fetch}: the task records are {tasks}, not task 0's main and repeat")
    want_table = {"path": f"{pw}/tables/arrays-a-setA.json", "sha256": tsha}
    recs = {k: strict_json(blocks[f"{k}/task-0/arrays-run.json"], f"{k}/task-0/arrays-run.json") for k in ("main", "repeat")}
    main, rep = recs["main"], recs["repeat"]
    deploy = main.get("deploy_commit")
    if not (isinstance(deploy, str) and re.fullmatch(r"[0-9a-f]{40}", deploy)):
        raise Refused(f"{fetch}: task 0's main record names no deploy commit")
    try:
        plan_raw = mpt.show(repo, deploy, f"{HERE}/plan.json", binary=True)
    except subprocess.CalledProcessError:
        raise Refused(f"{HERE}/plan.json is not readable at the deploy commit {deploy}") from None
    want_plan = {"path": f"{pw}/deploy/wrapper/{HERE}/plan.json", "sha256": hashlib.sha256(plan_raw).hexdigest()}
    want_kin = {"path": f"{pw}/first/{obj(table.get('table')).get('path')}"}
    for k, rec in recs.items():
        kin = obj(rec.get("kinematics_table"))
        pre = obj(rec.get("preflight"))
        if not (rec.get("schema") == SETA_RUN_SCHEMA and rec.get("pass") == k and rec.get("class") == "setA"
                and rec.get("task") == 0 and rec.get("table") == want_table and rec.get("producer_commit") == producer
                and rec.get("pass_all") is True and rec.get("deploy_commit") == deploy and rec.get("plan") == want_plan
                and pre.get("pass") is True and isinstance(pre.get("job"), str) and pre == obj(main.get("preflight"))
                and set(kin) == {"path", "sha256"} and kin.get("path") == want_kin["path"]
                and HEX64_RE.fullmatch(str(kin.get("sha256"))) and kin == obj(main.get("kinematics_table"))):
            raise Refused(f"{fetch}: {k}/task-0/arrays-run.json is not a PASS of the committed setA table {tsha} on "
                          f"the deploy's committed plan, sharing main's preflight and kinematics table")
    rows = {}
    for k, rec in recs.items():
        att = rec.get("attempts")
        row = att.get(SA139_VAL_MEMBER) if isinstance(att, dict) else None
        if list(att or {}) != [SA139_VAL_MEMBER] or not isinstance(row, dict) or row.get("rc") != 0 \
                or row.get("verdict") != "PASS" or obj(row.get("checks")).get("pass") is not True or not row.get("node"):
            raise Refused(f"{fetch}: task 0's {k} attempt is not {SA139_VAL_MEMBER} at rc 0, PASS, checks PASS, on a "
                          "named node")
        rows[k] = row
    crep = obj(obj(obj(rep.get("c_repeat")).get("attempts")).get(SA139_VAL_MEMBER))
    if obj(rep.get("c_repeat")).get("pass") is not True or crep.get("pass") is not True \
            or crep.get("nodes") != [rows["main"]["node"], rows["repeat"]["node"]] \
            or rows["main"]["node"] == rows["repeat"]["node"]:
        raise Refused(f"{fetch}: task 0's repeat is not a C-REPEAT PASS of main's attempt on another node")
    base = f"main/task-0/{SA139_VAL_MEMBER}"
    for name in ("ensemble_data.done", "run.json", "SHA256SUMS"):
        if f"{base}/{name}" not in blocks:
            raise Refused(f"{fetch} dumps no {base}/{name}")
    done_raw, run_raw, sums_raw = (blocks[f"{base}/{n}"] for n in ("ensemble_data.done", "run.json", "SHA256SUMS"))
    done, run = strict_json(done_raw, f"{base}/ensemble_data.done"), strict_json(run_raw, f"{base}/run.json")
    ec = load_common(repo, commit)
    try:
        listed = ec.parse_sums(sums_raw)
    except (ec.Refused, UnicodeDecodeError) as exc:
        raise Refused(f"{base}/SHA256SUMS: {exc}") from None
    chain = (isinstance(done, dict) and done.get("schema") == "ensemble-data/1" and done.get("verdict") == "PASS"
             and done.get("sha256sums", "SHA256SUMS") == "SHA256SUMS"
             and done.get("sha256sums_sha256") == hashlib.sha256(sums_raw).hexdigest()
             and isinstance(done.get("products"), dict) and done["products"] == listed
             and done["products"].get("run.json") == hashlib.sha256(run_raw).hexdigest())
    bitwise = obj(crep.get("bitwise"))
    if not bitwise or not all(isinstance(v, list) and len(v) == 2 and v[0] == v[1] and listed.get(r) == v[0]
                              for r, v in bitwise.items()):
        raise Refused(f"{base}/SHA256SUMS does not list the bitwise digests C-REPEAT compared for this attempt")
    if not isinstance(run, dict):
        raise Refused(f"{base}/run.json is not a JSON object")
    bind = obj(obj(run.get("controls")).get("C-BIND"))
    cc = obj(bind.get("completeness_check"))
    fixrec = obj(bind.get("fix"))
    want_fix = {"sha256": fix_sha, "pr": fix["pr"], "head": fix["head"], "files": fix["files"]}
    # swap 6's committed_reference: the validation's reference is its member's ONE fine-grid row of the 135 release at
    # the release's digest (the setA table's), read from the repository and re-hashed
    release = manifest_roster(repo, commit, SA139["ensemble"], SA139["n_release"])
    ref_sha = release.get(f"{SA139_VAL_MEMBER}.npz")
    nraw = mpt.show(repo, commit, member.get("reference", ""), binary=True) if member.get("reference") else b""
    if not ref_sha or member.get("reference_sha256") != ref_sha or hashlib.sha256(nraw).hexdigest() != ref_sha:
        raise Refused(f"{SETA_TABLE}: its reference is not the release's {SA139_VAL_MEMBER}.npz at its digest")
    try:
        task_argv = strict_json(argv_raw, argv_keys[0])
    except Refused:
        task_argv = None
    prod_root = f"{pw}/deploy/producer-{producer}/"
    checks = {"done": chain,
              "verdict": run.get("verdict") == "PASS", "mode": run.get("mode") == "reproduction",
              "C-BIND": bind.get("pass") is True, "kind": bind.get("kind") == "fix-validation",
              "fix": {k: fixrec.get(k) for k in want_fix} == want_fix,
              "argv snapshot": cc.get("argv_sha256") == argv_sha and run.get("task_argv_sha256") == argv_sha,
              "task argv": task_argv is not None and run.get("task_argv") == task_argv,
              "definition": run.get("definition") == "135", "writer": run.get("writer") == SA139["writer"],
              "class": run.get("data_classes") == [SA139["ensemble"]],
              "reference": run.get("reference") == f"{pw}/deploy/wrapper/{member['reference']}"
              and run.get("reference_sha256") == ref_sha,
              "node": run.get("node") == rows["main"]["node"],
              "table": run.get("table") == want_kin["path"],
              "wrapper": run.get("wrapper_code_sha256") == fixval_digests(repo, commit)}
    failed = [k for k, v in checks.items() if not v]
    if failed:
        raise Refused(f"the setA fix validation {pw}/{base}: {failed}")
    # the code, as swap 6 derives it (M3): the frozen guard on the committed reference, the record and the producer
    g = frozen_guard(repo, commit, producer, fix, fix_sha, f"{SA139_VAL_MEMBER}.npz", nraw)
    py = lambda d: {k: v for k, v in d.items() if re.fullmatch(r"[a-zA-Z0-9_]+\.py", k)} if isinstance(d, dict) else {}  # noqa: E731
    if py(run.get("reference_code_sha256")) != py(g["reference_files"]) or not py(g["reference_files"]):
        raise Refused("the setA fix validation's reference_code_sha256 is not its committed reference's (swap 6)")
    code = obj(run.get("code"))
    want_run = {f"{prod_root}{rel}": v for rel, v in g["pins"].items()}
    if code != want_run:
        raise Refused(f"the setA fix validation's executed set is not swap 6's M' code pins under {prod_root}: "
                      f"{sorted(set(code) ^ set(want_run))}")
    want_table_code = {**member.get("code_sha256", {}), SA139_STAGE1: g["pins"].get(SA139_STAGE1)}
    if want_table_code != g["pins"]:
        raise Refused(f"{SETA_TABLE}'s code set plus {SA139_STAGE1} is not swap 6's M' code pins: "
                      f"{sorted(set(want_table_code) ^ set(g['pins']))}")
    return {"done": f"{pw}/{base}/ensemble_data.done", "sha256": hashlib.sha256(done_raw).hexdigest(),
            "executed": dict(sorted(g["pins"].items())), "fetch": fetch, "fetch_sha256": hashlib.sha256(raw).hexdigest()}


HEX64_RE = re.compile(r"[0-9a-f]{64}")


def build_setA139(repo, commit, producer, validation_fetch=None):
    """The DEF 139 set A table (see the block comment above SA139)."""
    if not validation_fetch:
        raise Refused("setA139 needs --validation-fetch: the committed fetch of the setA fix validation's PASS")
    fix, fix_sha = fix_record(repo, commit)
    val = setA_validation(repo, commit, validation_fetch, producer, fix, fix_sha)
    ec = load_common(repo, commit)
    raw = mpt.show(repo, commit, INPUTS139, binary=True)
    inputs_sha = hashlib.sha256(raw).hexdigest()
    try:
        entries = ec.input_manifest(raw, "139")
    except ec.Refused as exc:
        raise Refused(str(exc)) from None
    release = manifest_roster(repo, commit, SA139["ensemble"], SA139["n_release"])
    roots = mpt.fence(repo, commit)
    writer = SA139["writer"]
    members, files, rows = [], {}, []
    for line in SA139["lines"]:
        line_argv = mpt.task_argv(repo, commit, mpt.NUM_TASKS, line, writer)
        opts = [t.partition("=")[0] for t in line_argv if t.startswith("--")]
        if "--" in opts or len(opts) != len(set(opts)):
            raise Refused(f"{mpt.NUM_TASKS}:{line}: a repeated option or '--'")
        if mpt.option(line_argv, "--tag") != SA139["tag"] or mpt.option(line_argv, "--construction") != "data":
            raise Refused(f"{mpt.NUM_TASKS}:{line}: not the data construction tagged {SA139['tag']!r}")
        pairs = [t for t in line_argv if t.startswith("--pairs=")]
        if len(pairs) != 1:
            raise Refused(f"{mpt.NUM_TASKS}:{line}: --pairs= occurs {len(pairs)} times")
        for pair in pairs[0][len("--pairs="):].split(","):
            b, _, j = pair.partition(":")
            if not (b.isdigit() and j.isdigit() and int(j) == 100 + int(b)):
                raise Refused(f"{mpt.NUM_TASKS}:{line}: {pair} is not a set A pair b:100+b")
            name = f"data_b{b}_j{j}"
            if f"{name}.npz" not in release:
                raise Refused(f"{name} is not a {SA139['ensemble']} row of the frozen roster")
            try:
                argv = argv_139(mpt.restage(one_pair(line_argv, pair)), entries, ec)
                reads = {mpt.option(argv, o): ec.match_input(mpt.option(argv, o), entries)["sha256"]
                         for o in ("--npz", "--bkg")}
            except ec.Refused as exc:
                raise Refused(f"{name}: {exc}") from None
            for p in [*reads, *(t for t in argv if t.startswith("/"))]:
                if mpt.fenced(p, roots):
                    raise Refused(f"{name}: {p} lies under a cov2d protected path")
                if p not in reads and not any(p == r or p.startswith(r + "/") for r in SA139_INPUT_ROOTS):
                    raise Refused(f"{name}: {p} lies outside set A 139's input roots")
            if not all(any(p.startswith(r + "/") for r in SA139_INPUT_ROOTS) for p in reads):
                raise Refused(f"{name}: a read lies outside set A 139's input roots")
            d = f"{ATT_SA139}/{name}"
            files[f"{d}/argv.json"] = dump(argv)
            argv_sha = hashlib.sha256(files[f"{d}/argv.json"].encode()).hexdigest()
            rows.append(("139", SA139["ensemble"], writer, name, argv_sha))
            members.append({"name": name, "pair": pair, "task_line": f"{mpt.NUM_TASKS}:{line}", "writer": writer,
                            "dtype": DTYPE, "producer_commit": producer, "producer_argv": argv, "stem": name,
                            "task_argv_sha256": argv_sha, "validation": "setA", "reads": reads,
                            "code_sha256": val["executed"],
                            "repeat": {"record": "run.json", "products": ["product/*.npz"],
                                       "bitwise": ["product/ensemble-columns/*.npz", "product/ensemble-union/*.npz"]}})
    if sorted(f"{m['name']}.npz" for m in members) != sorted(release):
        raise Refused(f"the task lines' {len(members)} pairs are not the frozen roster's {len(release)} set A rows")
    files[ROSTER_SA139] = roster_text(rows)
    roster_sha = hashlib.sha256(files[ROSTER_SA139].encode()).hexdigest()
    in_roots = [x for r in SA139_INPUT_ROOTS for x in ("--input-root", r)]
    for m in members:
        argv_rel = f"{ATT_SA139}/{m['name']}/argv.json"
        ed = [f"{{W}}/{mpt.WRAPPER}", "--writer", writer, "--argv-json", f"{{W}}/{argv_rel}",
              "--table", "{TABLE}", "--dtype", DTYPE, "--out", "{OUT}", "--out-root", "{ROOT}",
              "--definition", "139", "--reference-free",
              "--input-manifest", f"{{W}}/{INPUTS139}", "--expect-input-manifest-sha256", inputs_sha,
              "--validation", val["done"], "--expect-validation-sha256", val["sha256"],
              "--roster", f"{{W}}/{ROSTER_SA139}", "--expect-roster-sha256", roster_sha,
              *in_roots, "--producer-repo", "{PROD}"]
        m["cmd"] = [f"{{W}}/{FIXVAL}", "--reference-free", "--fix-files", f"{{W}}/{FIX_FILES}",
                    "--expect-fix-files-sha256", fix_sha, "--", *ed[1:]]
        m["inputs_sha256"] = {argv_rel: m["task_argv_sha256"], ROSTER_SA139: roster_sha, INPUTS139: inputs_sha,
                              FIX_FILES: fix_sha}
    first = members[0]
    make_table = [f"{{W}}/{mpt.WRAPPER}", "--writer", writer, "--argv-json", f"{{W}}/{ATT_SA139}/{first['name']}/argv.json",
                  "--table", "{TABLE}", "--make-table", "--out-root", "{ROOT}", "--definition", "139",
                  *in_roots, "--producer-repo", "{PROD}"]
    return {"schema": SCHEMA, "class": SA139["class"], "writer": writer, "dtype": DTYPE, "commit": commit,
            "producer_commit": producer, "definition": SA139_DEFINITION, "input_roots": list(SA139_INPUT_ROOTS),
            "input_manifest": {"path": INPUTS139, "sha256": inputs_sha},
            "roster": {"path": ROSTER_SA139, "sha256": roster_sha},
            "fix": {"path": FIX_FILES, "sha256": fix_sha},
            "validations": {"setA": {"done": val["done"], "sha256": val["sha256"], "executed": val["executed"],
                                     "fetch": val["fetch"], "fetch_sha256": val["fetch_sha256"]}},
            "fence": {"path": mpt.FENCE, "sha256": mpt.FENCE_SHA},
            "table": {"path": "table/of_inputs_5d_v2.table.npz", "cmd": make_table},
            "members": members}, files


# ---------------------------------------------------- seeds139, DEF 139 (production on eav139's inputs, like setA139)
#: the 80 C_seed rows at DEF 139 (DIR-RULING-SEEDS135-RUN-1218; DIR-RULING-SEEDS135-FETCH-B-1218): reference-free through
#: ens_data_fix.py --reference-free on the seeds' fixed producer, C-SAMECODE against ONE seeds135 fix validation (main
#: element 0's first member, which run_arrays_a's repeat pass also witnesses), reading the npz and designated dump that
#: setA139 reads (an s5p_numerics data member reads nothing else). Its table exists only after the read-only (re-)fetch
#: of the seeds135 production PW, made by a fetch that dumps a seeds PW's member records, is committed.
SD139 = {"class": "seeds139", "writer": "s5p_numerics", "ensemble": "C_seed", "n_release": 80}
SD139_DEFINITION = {"def": "139",
                    "run": "production: reference-free through ens_data_fix.py --reference-free (C-SAMECODE against "
                           "seeds135's main element 0 witness, C-INPUT, the frozen ensemble-roster/1), reading eav139's "
                           "DEF 139 inputs in place (DIR-RULING-SEEDS135-RUN-1218)",
                    "gate": "the cited seeds135 fetch shows all 80 of its members PASS and every element's C-REPEAT PASS"}
ATT_SD139 = f"{HERE}/tables/attempts-seeds139"
ROSTER_SD139 = f"{HERE}/tables/rosters/seeds-139.tsv"
SD139_VAL_MEMBER = "S1seed45_b1_j101"     # the seeds table's first member: main element 0's first, its repeat witness
SEEDS_TABLE_PATH = f"{HERE}/tables/arrays-a-seeds.json"
SEEDS_PW = re.compile(r"/pscratch/sd/j/josephrb/ensemble-arraysa-seeds-[0-9]{8}T[0-9]{6}Z")


def seeds_fetch_blocks(raw: bytes, fetch: str) -> tuple[str, dict]:
    """setA_fetch's top-level reading for a seeds production PW: (the PW of the first line, {path: bytes})."""
    try:
        head_lines, sections, end = cp.fetch_sections(raw)
    except cp.Unreadable as exc:
        raise Refused(f"{fetch}: {exc}") from None
    first = _PW_LINE.fullmatch(head_lines[0]) if head_lines else None
    if first is None or not SEEDS_PW.fullmatch(first[1].decode()):
        raise Refused(f"{fetch}: the first line names no seeds production PW")
    tail = raw[end:]
    if not (raw.endswith(b"\n") and tail.startswith((b"== TAIL ", b"== MANIFEST")) and b"== MANIFEST" in tail
            and _FOOTER.fullmatch(tail.split(b"\n")[-2])):
        raise Refused(f"{fetch}: the fetch did not end (a manifest, then end=... rc=0 last)")
    return first[1].decode(), sections


def seeds_validation(repo, commit, fetch: str, producer: str, fix: dict, fix_sha: str) -> dict:
    """seeds135's PASS, from the COMMITTED read-only fetch of ONE seeds production PW (fetch_arrays_a.sh dumps each main
    member's done marker, SHA256SUMS and run.json for a seeds PW, as for setA):

    * the class gate: the elements are exactly main and repeat 0..n-1 for the deploy plan's members_per_task over the
      committed seeds table's members; every element record a PASS of that table at its sha, at --producer, at ONE
      deploy commit, on the plan committed there, all sharing one preflight and one kinematics table; each main
      element's attempts exactly its members (table order), each rc 0, PASS, checks PASS on a named node; each repeat
      element exactly its main element's first member, rc 0, PASS, and C-REPEAT PASS on another node;
    * the cited member (SD139_VAL_MEMBER, main element 0's first): its three dumped records and run.json, field by field,
      and its code by the FROZEN guard, exactly as setA_validation checks set A's one member.

    Returns the cited done marker's path and sha256, the executed set and the fetch."""
    raw = mpt.show(repo, commit, fetch, binary=True)
    pw, blocks = seeds_fetch_blocks(raw, fetch)
    traw = mpt.show(repo, commit, SEEDS_TABLE_PATH, binary=True)
    tsha = hashlib.sha256(traw).hexdigest()
    table = strict_json(traw, SEEDS_TABLE_PATH)
    tmembers = table.get("members") if isinstance(table.get("members"), list) else []
    names = [obj(m).get("name") for m in tmembers]
    if (table.get("class") != "seeds" or table.get("producer_commit") != producer or len(names) != SD139["n_release"]
            or len(set(names)) != len(names) or not names or names[0] != SD139_VAL_MEMBER):
        raise Refused(f"{SEEDS_TABLE_PATH}: not the {SD139['n_release']}-member seeds table at {producer} led by "
                      f"{SD139_VAL_MEMBER}")
    member = tmembers[0]
    akey = [k for k in obj(member.get("inputs_sha256")) if k.endswith(f"/tables/attempts/{SD139_VAL_MEMBER}/argv.json")]
    if len(akey) != 1:
        raise Refused(f"{SEEDS_TABLE_PATH}: {SD139_VAL_MEMBER} pins no one argv.json")
    asha = member["inputs_sha256"][akey[0]]
    araw = mpt.show(repo, commit, akey[0], binary=True)
    if hashlib.sha256(araw).hexdigest() != asha:
        raise Refused(f"{akey[0]} is not the seeds table's argv digest {asha}")
    elements = {p: strict_json(blocks[p], p) for p in blocks
                if re.fullmatch(r"(main|repeat)/task-[0-9]+/arrays-run\.json", p)}
    head = obj(elements.get("main/task-0/arrays-run.json"))
    deploy = head.get("deploy_commit")
    if not (isinstance(deploy, str) and re.fullmatch(r"[0-9a-f]{40}", deploy)):
        raise Refused(f"{fetch}: main element 0 names no deploy commit")
    try:
        praw = mpt.show(repo, deploy, f"{HERE}/plan.json", binary=True)
    except subprocess.CalledProcessError:
        raise Refused(f"{fetch}: the deploy {deploy} holds no readable {HERE}/plan.json") from None
    per = obj(obj(strict_json(praw, "plan.json").get("classes")).get("seeds")).get("members_per_task")
    if not (isinstance(per, int) and not isinstance(per, bool) and per >= 1):
        raise Refused(f"the plan at {deploy} gives the seeds no members_per_task")
    groups = [names[i:i + per] for i in range(0, len(names), per)]
    expect = sorted(f"{k}/task-{t}/arrays-run.json" for k in ("main", "repeat") for t in range(len(groups)))
    if sorted(elements) != expect:
        raise Refused(f"{fetch}: its element records are {sorted(elements)}, not {expect}")
    tref = {"path": f"{pw}/tables/arrays-a-seeds.json", "sha256": tsha}
    pref = {"path": f"{pw}/deploy/wrapper/{HERE}/plan.json", "sha256": hashlib.sha256(praw).hexdigest()}
    kpath = f"{pw}/first/{obj(table.get('table')).get('path')}"
    pre0, kin0 = obj(head.get("preflight")), obj(head.get("kinematics_table"))
    seen = {}
    for key in expect:                                          # every main element before any repeat element
        kind, t = key.split("/")[0], int(key.split("/")[1][len("task-"):])
        rec = elements[key]
        kin, pf = obj(rec.get("kinematics_table")), obj(rec.get("preflight"))
        if not (rec.get("schema") == SETA_RUN_SCHEMA and rec.get("pass") == kind and rec.get("class") == "seeds"
                and rec.get("task") == t and rec.get("table") == tref and producer == rec.get("producer_commit")
                and deploy == rec.get("deploy_commit") and rec.get("pass_all") is True and rec.get("plan") == pref
                and pf.get("pass") is True and isinstance(pf.get("job"), str) and pf == pre0
                and set(kin) == {"path", "sha256"} and kin.get("path") == kpath
                and HEX64_RE.fullmatch(str(kin.get("sha256"))) and kin == kin0):
            raise Refused(f"{fetch}: {key} is not a seeds PASS of {tsha} on the deploy's plan with element 0's "
                          "preflight and kinematics table")
        want = groups[t] if kind == "main" else groups[t][:1]
        att = rec.get("attempts")
        if not isinstance(att, dict) or sorted(att) != sorted(want):
            raise Refused(f"{fetch}: {key} attempted {sorted(att or {})}, not {want}")
        for name in want:
            row = obj(att[name])
            if not (row.get("rc") == 0 and row.get("verdict") == "PASS" and obj(row.get("checks")).get("pass") is True
                    and row.get("node")):
                raise Refused(f"{fetch}: {key}'s {name} is not rc 0, PASS, checks PASS on a named node")
            seen[(kind, name)] = row
        if kind == "repeat":
            w = want[0]
            cr = obj(rec.get("c_repeat"))
            one = obj(obj(cr.get("attempts")).get(w))
            n_main, n_rep = seen[("main", w)]["node"], seen[("repeat", w)]["node"]
            if cr.get("pass") is not True or one.get("pass") is not True or one.get("nodes") != [n_main, n_rep] \
                    or n_main == n_rep:
                raise Refused(f"{fetch}: {key} is no C-REPEAT PASS of {w} on a node other than main's")
    witness = obj(obj(obj(elements["repeat/task-0/arrays-run.json"].get("c_repeat")).get("attempts")).get(SD139_VAL_MEMBER))
    where = f"main/task-0/{SD139_VAL_MEMBER}"
    missing = [n for n in ("ensemble_data.done", "run.json", "SHA256SUMS") if f"{where}/{n}" not in blocks]
    if missing:
        raise Refused(f"{fetch} has no {where}/{missing[0]}: a fetch that dumps a seeds PW's member records is required")
    draw, rraw, sraw = (blocks[f"{where}/{n}"] for n in ("ensemble_data.done", "run.json", "SHA256SUMS"))
    done, run = strict_json(draw, f"{where}/ensemble_data.done"), strict_json(rraw, f"{where}/run.json")
    ec = load_common(repo, commit)
    try:
        sums = ec.parse_sums(sraw)
    except (ec.Refused, UnicodeDecodeError) as exc:
        raise Refused(f"{where}/SHA256SUMS: {exc}") from None
    chained = (isinstance(done, dict) and done.get("schema") == "ensemble-data/1" and done.get("verdict") == "PASS"
               and "SHA256SUMS" == done.get("sha256sums", "SHA256SUMS")
               and done.get("sha256sums_sha256") == hashlib.sha256(sraw).hexdigest()
               and isinstance(done.get("products"), dict) and done["products"] == sums
               and done["products"].get("run.json") == hashlib.sha256(rraw).hexdigest())
    bw = obj(witness.get("bitwise"))
    if not bw or not all(isinstance(v, list) and len(v) == 2 and v[0] == v[1] and sums.get(r) == v[0]
                         for r, v in bw.items()):
        raise Refused(f"{where}/SHA256SUMS lacks the bitwise digests element 0's C-REPEAT compared")
    if not isinstance(run, dict):
        raise Refused(f"{where}/run.json holds no JSON object")
    cbind = obj(obj(run.get("controls")).get("C-BIND"))
    comp = obj(cbind.get("completeness_check"))
    frec = obj(cbind.get("fix"))
    fwant = {"sha256": fix_sha, "pr": fix["pr"], "head": fix["head"], "files": fix["files"]}
    release = manifest_roster(repo, commit, SD139["ensemble"], SD139["n_release"])
    rsha = release.get(f"{SD139_VAL_MEMBER}.npz")
    rraw_npz = mpt.show(repo, commit, member.get("reference", ""), binary=True) if member.get("reference") else b""
    if not rsha or member.get("reference_sha256") != rsha or hashlib.sha256(rraw_npz).hexdigest() != rsha:
        raise Refused(f"{SEEDS_TABLE_PATH}: {SD139_VAL_MEMBER}'s reference is not the release row at its digest")
    try:
        targv = strict_json(araw, akey[0])
    except Refused:
        targv = None
    proot = f"{pw}/deploy/producer-{producer}/"
    verdicts = {"done chain": chained,
                "verdict": run.get("verdict") == "PASS", "mode": run.get("mode") == "reproduction",
                "C-BIND": cbind.get("pass") is True, "kind": cbind.get("kind") == "fix-validation",
                "fix": {k: frec.get(k) for k in fwant} == fwant,
                "argv snapshot": comp.get("argv_sha256") == asha and run.get("task_argv_sha256") == asha,
                "task argv": targv is not None and run.get("task_argv") == targv,
                "definition": "135" == run.get("definition"), "writer": run.get("writer") == SD139["writer"],
                "class": run.get("data_classes") == [SD139["ensemble"]],
                "reference": run.get("reference") == f"{pw}/deploy/wrapper/{member['reference']}"
                and run.get("reference_sha256") == rsha,
                "node": run.get("node") == seen[("main", SD139_VAL_MEMBER)]["node"],
                "table": run.get("table") == kpath,
                "wrapper": fixval_digests(repo, commit) == run.get("wrapper_code_sha256")}
    bad = [k for k, v in verdicts.items() if not v]
    if bad:
        raise Refused(f"the seeds135 fix validation {pw}/{where}: {bad}")
    guard = frozen_guard(repo, commit, producer, fix, fix_sha, f"{SD139_VAL_MEMBER}.npz", rraw_npz)
    pyf = lambda d: {k: v for k, v in d.items() if re.fullmatch(r"[a-zA-Z0-9_]+\.py", k)} if isinstance(d, dict) else {}  # noqa: E731
    if not pyf(guard["reference_files"]) or pyf(run.get("reference_code_sha256")) != pyf(guard["reference_files"]):
        raise Refused("seeds135's reference_code_sha256 is not its committed reference's (swap 6)")
    ran = obj(run.get("code"))
    expect_ran = {f"{proot}{rel}": v for rel, v in guard["pins"].items()}
    if ran != expect_ran:
        raise Refused(f"seeds135's executed set is not swap 6's M' pins under {proot}: {sorted(set(ran) ^ set(expect_ran))}")
    tcode = {**obj(member.get("code_sha256")), SA139_STAGE1: guard["pins"].get(SA139_STAGE1)}
    if tcode != guard["pins"]:
        raise Refused(f"{SEEDS_TABLE_PATH}'s {SD139_VAL_MEMBER} code set plus {SA139_STAGE1} is not swap 6's M' pins: "
                      f"{sorted(set(tcode) ^ set(guard['pins']))}")
    return {"done": f"{pw}/{where}/ensemble_data.done", "sha256": hashlib.sha256(draw).hexdigest(),
            "executed": dict(sorted(guard["pins"].items())), "fetch": fetch,
            "fetch_sha256": hashlib.sha256(raw).hexdigest()}


def build_seeds139(repo, commit, producer, validation_fetch=None):
    """The DEF 139 seeds table (see the block comment above SD139)."""
    if not validation_fetch:
        raise Refused("seeds139 needs --validation-fetch: the committed read-only fetch of the seeds135 production PW")
    fix, fix_sha = fix_record(repo, commit)
    val = seeds_validation(repo, commit, validation_fetch, producer, fix, fix_sha)
    ec = load_common(repo, commit)
    mraw = mpt.show(repo, commit, INPUTS139, binary=True)
    msha = hashlib.sha256(mraw).hexdigest()
    try:
        entries = ec.input_manifest(mraw, "139")
    except ec.Refused as exc:
        raise Refused(str(exc)) from None
    release = manifest_roster(repo, commit, SD139["ensemble"], SD139["n_release"])
    roots = mpt.fence(repo, commit)
    writer = SD139["writer"]
    members, files, rows = [], {}, []
    for path, line, name, pair, line_argv in roster_seeds(repo, commit):
        if f"{name}.npz" not in release:
            raise Refused(f"{name} is not a {SD139['ensemble']} row of the frozen roster")
        try:
            argv = argv_139(mpt.restage(one_pair(line_argv, pair)), entries, ec)
            reads = {mpt.option(argv, o): ec.match_input(mpt.option(argv, o), entries)["sha256"] for o in ("--npz", "--bkg")}
        except ec.Refused as exc:
            raise Refused(f"{name}: {exc}") from None
        for p in [*reads, *(t for t in argv if t.startswith("/"))]:
            if mpt.fenced(p, roots):
                raise Refused(f"{name}: {p} is under a cov2d protected path")
            if p not in reads and not any(p == r or p.startswith(r + "/") for r in SA139_INPUT_ROOTS):
                raise Refused(f"{name}: {p} is outside seeds139's input roots")
        if not all(any(p.startswith(r + "/") for r in SA139_INPUT_ROOTS) for p in reads):
            raise Refused(f"{name}: a read is outside seeds139's input roots")
        rel = f"{ATT_SD139}/{name}/argv.json"
        files[rel] = dump(argv)
        asha = hashlib.sha256(files[rel].encode()).hexdigest()
        rows.append(("139", SD139["ensemble"], writer, name, asha))
        members.append({"name": name, "pair": pair, "task_line": f"{path}:{line}", "writer": writer, "dtype": DTYPE,
                        "producer_commit": producer, "producer_argv": argv, "stem": name, "task_argv_sha256": asha,
                        "validation": "seeds", "reads": reads, "code_sha256": val["executed"],
                        "repeat": dict(REPEAT)})
    if sorted(release) != sorted(f"{m['name']}.npz" for m in members):
        raise Refused(f"the seed task lines' {len(members)} members are not the frozen roster's {len(release)} C_seed rows")
    files[ROSTER_SD139] = roster_text(rows)
    rsha = hashlib.sha256(files[ROSTER_SD139].encode()).hexdigest()
    iroots = [x for r in SA139_INPUT_ROOTS for x in ("--input-root", r)]
    for m in members:
        rel = f"{ATT_SD139}/{m['name']}/argv.json"
        inner = ["--writer", writer, "--argv-json", f"{{W}}/{rel}", "--table", "{TABLE}", "--dtype", DTYPE,
                 "--out", "{OUT}", "--out-root", "{ROOT}", "--definition", "139", "--reference-free",
                 "--input-manifest", f"{{W}}/{INPUTS139}", "--expect-input-manifest-sha256", msha,
                 "--validation", val["done"], "--expect-validation-sha256", val["sha256"],
                 "--roster", f"{{W}}/{ROSTER_SD139}", "--expect-roster-sha256", rsha, *iroots, "--producer-repo", "{PROD}"]
        m["cmd"] = [f"{{W}}/{FIXVAL}", "--reference-free", "--fix-files", f"{{W}}/{FIX_FILES}",
                    "--expect-fix-files-sha256", fix_sha, "--", *inner]
        m["inputs_sha256"] = {rel: m["task_argv_sha256"], ROSTER_SD139: rsha, INPUTS139: msha, FIX_FILES: fix_sha}
    tstep = [f"{{W}}/{mpt.WRAPPER}", "--writer", writer, "--argv-json", f"{{W}}/{ATT_SD139}/{members[0]['name']}/argv.json",
             "--table", "{TABLE}", "--make-table", "--out-root", "{ROOT}", "--definition", "139", *iroots,
             "--producer-repo", "{PROD}"]
    return {"schema": SCHEMA, "class": SD139["class"], "writer": writer, "dtype": DTYPE, "commit": commit,
            "producer_commit": producer, "definition": SD139_DEFINITION, "input_roots": list(SA139_INPUT_ROOTS),
            "input_manifest": {"path": INPUTS139, "sha256": msha},
            "roster": {"path": ROSTER_SD139, "sha256": rsha},
            "fix": {"path": FIX_FILES, "sha256": fix_sha},
            "validations": {"seeds": {k: val[k] for k in ("done", "sha256", "executed", "fetch", "fetch_sha256")}},
            "fence": {"path": mpt.FENCE, "sha256": mpt.FENCE_SHA},
            "table": {"path": "table/of_inputs_5d_v2.table.npz", "cmd": tstep},
            "members": members}, files


# ------------------------------------------------- laterals139 and periods139, DEF 139 (production on the rebind inputs)
#: laterals139 stage 2 and the run periods (DIR-RULING-PERIODS-P-VALIDATION-20261216, DIR-RULING-INPUTS-139-REBIND-
#: 20261216): every member runs reference-free at DEF 139 on its PATCHED dump and stage 1's REBOUND background, both
#: pinned by inputs-139-rebind.json (a separate declared C-INPUT pin; inputs-139.json is unchanged); the producer argv
#: is the class's own 135 argv with exactly those four values re-pointed and --out the wrapper's; one kinematics table
#: per dump. The manifest names stage 1's PW, so no table exists before stage 1's fetch is committed.
RB = f"{ENS}/inputs-139-rebind-20261216"
RB_INPUTS = f"{RB}/inputs-139-rebind.json"
RB_STAGE1 = f"{ENS}/laterals139-rebind-20261215"
RB_TABLE = f"{RB_STAGE1}/tables/rebind139.json"
RB_TABLE_SHA = "e5b6dce58ebd77d10e007de1b656ed054fae1ed41567a0fdc44633d68bf80488"
RB_PW = re.compile(r"ensemble-rebind139-[0-9]{8}T[0-9]{6}Z")
LAT139 = {"class": "laterals139", "writer": "s5p_numerics", "ensemble": "laterals", "n": 10}
LAT139_DEFINITION = {"def": "139",
                     "run": "production: reference-free (C-SAMECODE with §8 run 3, C-INPUT against inputs-139-rebind.json, "
                            "the frozen ensemble-roster/1) on binding 2's patched dumps and laterals139 stage 1's rebound "
                            "backgrounds; no C-ANCHOR (no DEF 139 lateral unfold exists: DECLARED)"}
LAT_TASKS = "docs/orchestration/state/s5p/s3-latunfold-tasks.tsv"
LAT_LINES = range(2, 12)                                  # the laterals' 135 task lines (ENSEMBLE §1)
#: C-SAMECODE: §8 run 3 (verify-arrays README "The latredump mode"), PW ensemble-latredump-20261210b, its committed fetch
LAT_VAL_FETCH = f"{ENS}/lateral-redump-20261209/run3-fetch-20261210T204139Z/s.out"
LAT_VAL_FETCH_SHA = "daa668879b02ea9785b41ed28bd2b646dbe8f1f7ae2fe05ed99e79a347174015"
LAT_VAL_DIR = PS + "ensemble-latredump-20261210b/main/BeamAngleX_0"
LAT139_PRODUCER = "c1cba7bfb214a82abde5580c72c9ef3c4704e73f"      # §8 run 3's deploy (its run.json code record)
ATT_LAT139 = f"{HERE}/tables/attempts-laterals139"
ROSTER_LAT139 = f"{HERE}/tables/rosters/laterals-139.tsv"
PER139 = {"class": "periods139", "writer": "s5p_numerics", "ensemble": "C_PL,5D", "n": 34}
PER139_DEFINITION = {"def": "139",
                     "run": "production: the 33 PA/PB/PC rows reference-free (C-SAMECODE with final-members' P, C-INPUT "
                            "against inputs-139-rebind.json, the frozen ensemble-roster/1) on P rev 3's patched dumps and "
                            "laterals139 stage 1's rebound backgrounds",
                     "anchors": "5b_ALL, a DEF 139 C-BIND reproduction of U-B lane 0's 1065176a (steps.json 469-474) on "
                                "its own patched dump and rebound background: a separate gate, not a class row"}
PER139_PRODUCER = "2c96065956d59b29a1ec0e7c611d52536f92a785"     # the 5B deploy (FD-CT-5B-REPORT.md:63) = U-B lane 0's
CT5B = "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/receipts-ct/5b"
CT5B_ROWS = ((f"{CT5B}/5b-inputs-steps.tsv", 6), *((f"{CT5B}/5b-periods-steps.tsv", n) for n in range(2, 35)))
LAUNCHER = "nd-unfolding/fd_ct_period_inputs.py"
#: C-SAMECODE: final-members' P (C_PL,5D, a 135 C-BIND of 5b_ALL vs 573effcb), mode p-only, its committed fetch
PER_VAL_DIR = PS + "ensemble-final-ponly-20261211/main/mP"
PER_VAL_FETCH = re.compile(re.escape(ENS) + r"/final-members-20261210/p-only-run/fetch-[0-9]{8}T[0-9]{6}Z/s\.out")
UB0_STEPS = f"{UB_FETCH}out/lane0/out/steps.json"
UB0_STEPS_SHA = "a212232679255e683d1da66e368ea9547d8c8df66d04211f53ffe3d1500632e5"
UB0_CONFIG = f"{UB}config-ub-lane0.json"
UB0_CONFIG_SHA = "9dd7d5ca"            # the prefix laterals139 stage 1 pins in full (make_rebind_table.UB_CONFIG0_SHA)
ATT_PER139 = f"{HERE}/tables/attempts-periods139"
ROSTER_PER139 = f"{HERE}/tables/rosters/periods-139.tsv"
ANCHOR_PER139 = f"{HERE}/tables/rosters/periods-anchor-139.tsv"
REPEAT = {"record": "run.json", "products": ["product/*.npz"],
          "bitwise": ["product/ensemble-columns/*.npz", "product/ensemble-union/*.npz"]}


def rebind_inputs(repo, commit, ec) -> tuple[str, list, str, dict]:
    """(the manifest's sha256, its entries, stage 1's PW name, {endpoint: {"npz": (path, sha), "bkg": (path, sha)}}):
    inputs-139-rebind.json at --commit is EXACTLY the stage-1 table's 13 patched dumps at their pins and one PW's 13
    rebound backgrounds, and every entry's receipt (a committed blob) holds its sha256, as the wrapper checks."""
    raw = mpt.show(repo, commit, RB_INPUTS, binary=True)
    try:
        entries = ec.input_manifest(raw, "139")
    except ec.Refused as exc:
        raise Refused(f"{RB_INPUTS}: {exc}") from None
    table_raw = mpt.show(repo, commit, RB_TABLE, binary=True)
    if hashlib.sha256(table_raw).hexdigest() != RB_TABLE_SHA:
        raise Refused(f"{RB_TABLE} is not the stage-1 table {RB_TABLE_SHA}")
    pws = {e["name"].split("/")[0] for e in entries if RB_PW.fullmatch(e["name"].split("/")[0])}
    if len(pws) != 1:
        raise Refused(f"{RB_INPUTS} names {sorted(pws)}, not ONE stage-1 PW")
    pw = pws.pop()
    by_name, out = {e["name"]: e for e in entries}, {}
    for ep in json.loads(table_raw)["endpoints"]:
        npz, bkg = ep["patched"]["path"][len(PS):], f"{pw}/out/{ep['out']}"
        if obj(by_name.get(npz)).get("sha256") != ep["patched"]["sha256"] or bkg not in by_name:
            raise Refused(f"{ep['endpoint']}: the manifest has no entry {npz} at the table's pin, or no {bkg}")
        out[ep["endpoint"]] = {"npz": (PS + npz, by_name[npz]["sha256"]), "bkg": (PS + bkg, by_name[bkg]["sha256"])}
    if len(entries) != 2 * len(out) or len(out) != 13:
        raise Refused(f"{RB_INPUTS} has {len(entries)} entries, not the 26 of the stage-1 table's 13 endpoints")
    for e in entries:
        if e["sha256"].encode() not in mpt.show(repo, commit, e["receipt"], binary=True):
            raise Refused(f"{RB_INPUTS}: the receipt {e['receipt']} does not hold {e['name']}'s sha256")
    return hashlib.sha256(raw).hexdigest(), entries, pw, out


def fetch_blocks(raw: bytes, what: str) -> dict:
    """{path: bytes} of every top-level ``== FILE`` block of a committed fetch, each byte-exact; a repeated path refuses."""
    out, i = {}, 0
    while i < len(raw):
        j = raw.find(b"\n", i)
        nxt = len(raw) if j < 0 else j + 1
        m = cp.FILE_HEAD.fullmatch(raw[i:nxt].rstrip(b"\n"))
        if not m:
            i = nxt
            continue
        path, n = m[1].decode(), int(m[3])
        body = raw[nxt:nxt + n]
        if len(body) != n or raw[nxt + n:nxt + n + 1] != b"\n" or hashlib.sha256(body).hexdigest() != m[2].decode():
            raise Refused(f"{what}: the block {path} is not its header's bytes, sha256 and newline")
        if path in out:
            raise Refused(f"{what}: {path} is printed twice")
        out[path] = body
        i = nxt + n + 1
    return out


def deploy_code(code: dict, what: str) -> dict:
    """{repository path: sha256} of a run record's ``code`` (deploy paths ``.../producer-<40 hex>/<repo path>``)."""
    out = {}
    for k, v in obj(code).items():
        m = re.fullmatch(r"/pscratch/\S+/deploy/producer-[0-9a-f]{40}/(\S+)", str(k))
        if not m or not HEX64_RE.fullmatch(str(v)) or m[1] in out:
            raise Refused(f"{what}: the code record's {k!r} is not a deploy producer path at a sha256")
        out[m[1]] = v
    if not out:
        raise Refused(f"{what}: the run record has no code")
    return dict(sorted(out.items()))


#: the producer modules ensemble_data.code_pins requires in a reference's code digests (writer s5p_numerics); a validation
#: record without one STOPs every job at C-PINS (read 2 of the rebind classes; run_arrays_a.REF_CODE_REQUIRED)
REF_CODE_REQUIRED = frozenset({"s5p_numerics.py", "s5c_unfold.py", "s5e_trace.py", "omnifold_nn_core.py", "xsec_nd.py",
                               "unfold_2d_omnifold_unbinned.py"})


def class_validation(repo, commit, producer, fetch, fetch_sha, vdir, klass) -> dict:
    """The class's C-SAMECODE validation, read from its COMMITTED fetch: the done marker and run.json the fetch dumps
    for ``vdir``, every field ensemble_data.validation_code checks (verdict PASS, mode reproduction, C-BIND pass,
    definition 135, the writer, THIS wrapper's digests at --commit), the class among its data classes, and its EXECUTED
    code set re-hashed at --producer."""
    raw = mpt.show(repo, commit, fetch, binary=True)
    if hashlib.sha256(raw).hexdigest() != fetch_sha:
        raise Refused(f"{fetch} is not {fetch_sha}")
    if not re.fullmatch(rb"end=\S+ rc=0", raw.rstrip(b"\n").rsplit(b"\n", 1)[-1]) or \
            re.search(rb"(?m)^FETCH-ERROR", raw):
        raise Refused(f"{fetch} does not end [end=... rc=0], or prints a FETCH-ERROR")
    # each block through check_packing's evidence_block (as the driver's check_rebind139 reads it): one top-level block,
    # one line beginning its header, and the MANIFEST's row for it (read 1 of the rebind classes, MAJOR B)
    pw = vdir.rsplit("/main/", 1)[0]
    try:
        done_b, run_b = (cp.evidence_block(raw, f"{vdir}/{n}", pw) for n in ("ensemble_data.done", "run.json"))
        done, run = json.loads(done_b), json.loads(run_b)
    except (cp.Unreadable, ValueError) as exc:       # read 2: a non-UTF-8 header or a malformed record refuses too
        raise Refused(f"{fetch}: {exc}") from None
    wrapper = {Path(p).name: hashlib.sha256(mpt.show(repo, commit, p, binary=True)).hexdigest()
               for p in (mpt.WRAPPER, COMMON)}
    bind = obj(obj(run.get("controls")).get("C-BIND"))
    checks = {"done": obj(done).get("schema") == "ensemble-data/1" and obj(done).get("verdict") == "PASS"
              and obj(obj(done).get("products")).get("run.json") == hashlib.sha256(run_b).hexdigest(),
              "verdict": run.get("verdict") == "PASS", "mode": run.get("mode") == "reproduction",
              "C-BIND": bind.get("pass") is True, "definition": run.get("definition") == "135",
              "writer": run.get("writer") == "s5p_numerics", "class": run.get("data_classes") == [klass],
              "wrapper": run.get("wrapper_code_sha256") == wrapper}
    failed = [k for k, v in checks.items() if not v]
    if failed:
        raise Refused(f"the {klass} validation {vdir}: {failed}")
    executed = deploy_code(run.get("code"), vdir)
    # the runtime's C-SAMECODE (ensemble_data.validation_code, code_pins): the record's reference_code_sha256 .py
    # basenames, each the executed file of that basename at its digest (read 1 MINOR: a record without it STOPs every job)
    ref_code = {k: v for k, v in obj(run.get("reference_code_sha256")).items() if re.fullmatch(r"[a-zA-Z0-9_]+\.py", k)}
    by_name = {Path(p).name: d for p, d in executed.items()}
    if not REF_CODE_REQUIRED <= set(ref_code) or any(by_name.get(k) != v for k, v in ref_code.items()):
        raise Refused(f"the {klass} validation {vdir}: its reference_code_sha256 lacks a code_pins module or is not its executed files")
    for path, digest in executed.items():
        if hashlib.sha256(mpt.show(repo, producer, path, binary=True)).hexdigest() != digest:
            raise Refused(f"the {klass} validation: {path} at {producer} is not the executed {digest}")
    return {"done": f"{vdir}/ensemble_data.done", "sha256": hashlib.sha256(done_b).hexdigest(), "fetch": fetch,
            "fetch_sha256": fetch_sha, "executed": executed,
            "reference_code": ref_code}


def pairs_of(argv: list[str], who: str) -> str:
    """The ONE ``--pairs=<b>:<j>`` token's value (the 135 task lines and the launcher's child spell it so)."""
    hits = [t for t in argv if t == "--pairs" or t.startswith("--pairs=")]
    if len(hits) != 1 or hits[0] == "--pairs":
        raise Refused(f"{who}: its argv gives --pairs {len(hits)} times, or not as --pairs=<b>:<j>")
    return hits[0][len("--pairs="):]


def repoint(argv: list[str], npz: tuple, bkg: tuple, who: str) -> list[str]:
    """``argv`` with --npz, --expect-npz-sha256, --bkg, --expect-bkg-sha256 and --out re-pointed; nothing else changes."""
    out = list(argv)
    for name, value in (("--npz", npz[0]), ("--expect-npz-sha256", npz[1]), ("--bkg", bkg[0]),
                        ("--expect-bkg-sha256", bkg[1]), ("--out", "$OUT/product")):
        set_option(out, name, value)
    keep = {"--npz", "--expect-npz-sha256", "--bkg", "--expect-bkg-sha256", "--out"}
    changed = {argv[i - 1] for i, (x, y) in enumerate(zip(argv, out)) if x != y}
    if not changed <= keep or len(out) != len(argv):
        raise Refused(f"{who}: re-pointing changed {sorted(changed - keep)}")
    return out


def rebind_member(name, task_line, argv, rb, roots_fenced, producer, code, validation, table) -> dict:
    reads = {rb["npz"][0]: rb["npz"][1], rb["bkg"][0]: rb["bkg"][1]}
    for p in [*reads, *(t for t in argv if t.startswith("/"))]:
        if mpt.fenced(p, roots_fenced):
            raise Refused(f"{name}: {p} lies under a cov2d protected path")
    return {"name": name, "task_line": task_line, "writer": "s5p_numerics", "dtype": DTYPE, "producer_commit": producer,
            "producer_argv": argv, "stem": name, "validation": validation, "reads": dict(sorted(reads.items())),
            "code_sha256": code, "table": table, "repeat": dict(REPEAT)}


def rebind_cmds(members, att, roster_rel, rows, inputs_sha, val, roots) -> dict:
    """Fill each member's argv file, roster row, reference-free cmd and inputs; returns the files."""
    files = {}
    for m in members:
        files[f"{att}/{m['name']}/argv.json"] = dump(m["producer_argv"])
        m["task_argv_sha256"] = hashlib.sha256(files[f"{att}/{m['name']}/argv.json"].encode()).hexdigest()
        rows.append(("139", m.pop("klass"), "s5p_numerics", m["name"], m["task_argv_sha256"]))
    files[roster_rel] = roster_text(rows)
    roster_sha = hashlib.sha256(files[roster_rel].encode()).hexdigest()
    in_roots = [x for r in roots for x in ("--input-root", r)]
    for m in members:
        argv_rel = f"{att}/{m['name']}/argv.json"
        m["cmd"] = [f"{{W}}/{mpt.WRAPPER}", "--writer", "s5p_numerics", "--argv-json", f"{{W}}/{argv_rel}",
                    "--table", "{TABLE}", "--dtype", DTYPE, "--out", "{OUT}", "--out-root", "{ROOT}",
                    "--definition", "139", "--reference-free",
                    "--input-manifest", f"{{W}}/{RB_INPUTS}", "--expect-input-manifest-sha256", inputs_sha,
                    "--validation", val["done"], "--expect-validation-sha256", val["sha256"],
                    "--roster", f"{{W}}/{roster_rel}", "--expect-roster-sha256", roster_sha,
                    *in_roots, "--producer-repo", "{PROD}"]
        m["inputs_sha256"] = {argv_rel: m["task_argv_sha256"], roster_rel: roster_sha, RB_INPUTS: inputs_sha}
    return files, roster_sha


def make_table_cmd(argv_rel: str, roots: list[str]) -> list[str]:
    return [f"{{W}}/{mpt.WRAPPER}", "--writer", "s5p_numerics", "--argv-json", f"{{W}}/{argv_rel}", "--table", "{TABLE}",
            "--make-table", "--out-root", "{ROOT}", "--definition", "139",
            *(x for r in roots for x in ("--input-root", r)), "--producer-repo", "{PROD}"]


def build_laterals139(repo, commit, producer):
    """The laterals' DEF 139 table (see the block comment above RB)."""
    if producer != LAT139_PRODUCER:
        raise Refused(f"laterals139's producer is §8 run 3's {LAT139_PRODUCER}, not {producer}")
    ec = load_common(repo, commit)
    inputs_sha, entries, pw, rb = rebind_inputs(repo, commit, ec)
    roster = manifest_roster(repo, commit, LAT139["ensemble"], LAT139["n"])
    val = class_validation(repo, commit, producer, LAT_VAL_FETCH, LAT_VAL_FETCH_SHA, LAT_VAL_DIR, "laterals")
    fenced_roots = mpt.fence(repo, commit)
    lines = mpt.show(repo, commit, LAT_TASKS).splitlines()
    members = []
    for n in LAT_LINES:
        toks = lines[n - 1].split("\t")
        m = re.fullmatch(r"latunf_([A-Za-z0-9_]+)", toks[0])
        if m is None or toks[1] != "s5p_numerics.py" or m[1] not in rb:
            raise Refused(f"{LAT_TASKS}:{n} is not a lateral endpoint's s5p_numerics.py unfold")
        E, argv = m[1], toks[2:]
        name = f"lat_{E}_b-_j-"
        if f"{name}.npz" not in roster or mpt.option(argv, "--tag") != f"lat_{E}" or pairs_of(argv, name) != "-:-":
            raise Refused(f"{name}: not a laterals roster row's central unfold ({LAT_TASKS}:{n})")
        run = repoint(argv, rb[E]["npz"], rb[E]["bkg"], name)
        for p, pin in (rb[E]["npz"], rb[E]["bkg"]):
            if ec.match_input(p, entries)["sha256"] != pin:
                raise Refused(f"{name}: {p} is not its manifest pin")
        mem = rebind_member(name, f"{LAT_TASKS}:{n}", run, rb[E], fenced_roots, producer, val["executed"], "laterals",
                            f"table/lat_{E}_v2.table.npz")
        mem["klass"] = LAT139["ensemble"]
        members.append(mem)
    if sorted(f"{m['name']}.npz" for m in members) != sorted(roster):
        raise Refused("the task lines' endpoints are not the frozen roster's 10 lateral rows")
    # each patched dump's own directory and stage 1's out/: one --input-root set for every member
    roots = sorted({str(Path(rb[E]["npz"][0]).parent) for E in rb if E not in ("PA", "PB", "PC")} | {f"{PS}{pw}/out"})
    for m in members:
        if any(not any(p.startswith(r + "/") for r in roots) for p in m["reads"]):
            raise Refused(f"{m['name']}: a read is outside the class's input roots {roots}")
    for r in roots:
        if mpt.fenced(r, fenced_roots):
            raise Refused(f"the input root {r} lies under a cov2d protected path")
    files, roster_sha = rebind_cmds(members, ATT_LAT139, ROSTER_LAT139, [], inputs_sha, val, roots)
    tables = [{"member": f"lat_{m['name'][4:-6]}_v2", "members": [m["name"]], "path": m["table"],
               "cmd": make_table_cmd(f"{ATT_LAT139}/{m['name']}/argv.json", roots)} for m in members]
    return {"schema": SCHEMA, "class": LAT139["class"], "writer": "s5p_numerics", "dtype": DTYPE, "commit": commit,
            "producer_commit": producer, "definition": LAT139_DEFINITION, "input_roots": roots,
            "input_manifest": {"path": RB_INPUTS, "sha256": inputs_sha},
            "roster": {"path": ROSTER_LAT139, "sha256": roster_sha},
            "validations": {"laterals": {k: val[k] for k in ("done", "sha256", "fetch", "fetch_sha256", "executed")}},
            "manifest": {"path": MANIFEST, "sha256": MANIFEST_SHA}, "stage1": {"path": RB_TABLE, "sha256": RB_TABLE_SHA},
            "fence": {"path": mpt.FENCE, "sha256": mpt.FENCE_SHA}, "tables": tables, "members": members}, files


def period_children(repo, commit) -> dict[str, tuple[list, dict, str]]:
    """{step name: (the child argv, the step's committed check_<P>.json, the row)} that fd_ct_period_inputs.run_unfold
    itself builds for the 34 C_PL,5D rows (ENSEMBLE §1: 5b-inputs-steps.tsv:6, 5b-periods-steps.tsv:2-34): the launcher
    loaded from the 5B deploy's blob, each row parsed by its own build_args, only its process and file effects stubbed
    (final-members' capture, make_final_c.capture_child, for all 34 rows)."""
    import importlib.util
    import types
    out = {}
    with tempfile.TemporaryDirectory(prefix="periods139-") as tmp:
        src = Path(tmp) / "fd_ct_period_inputs.py"
        src.write_bytes(mpt.show(repo, PER139_PRODUCER, LAUNCHER, binary=True))
        for path, n in CT5B_ROWS:
            row = mpt.show(repo, commit, path).splitlines()[n - 1]
            toks = row.split("\t")
            if toks[2:4] != ["fd_ct_period_inputs.py", "unfold"] or toks[1] in out:
                raise Refused(f"{path}:{n} is not a new fd_ct_period_inputs.py unfold step")
            spec = importlib.util.spec_from_file_location(f"fdct_{len(out)}", src)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            a = mod.build_args(toks[3:])
            if a.receipt.name != f"check_{a.period}.json":
                raise Refused(f"{path}:{n}: the step's receipt is {a.receipt}, not check_{a.period}.json")
            rec_raw = mpt.show(repo, commit, f"{CT5B}/run/inputs/check_{a.period}.json", binary=True)
            (Path(tmp) / f"check_{a.period}.json").write_bytes(rec_raw)
            a.receipt = Path(tmp) / f"check_{a.period}.json"
            seen = []
            mod.fresh = lambda *paths: None
            mod.require = lambda p, want, what: want
            mod.unfold_products = lambda o, t, p: []
            mod.subprocess = types.SimpleNamespace(
                run=lambda cmd, **kw: (seen.append(list(cmd)), types.SimpleNamespace(returncode=0))[1])
            if mod.run_unfold(a) != 0 or len(seen) != 1 or Path(seen[0][1]).name != "s5p_numerics.py":
                raise Refused(f"{path}:{n}: run_unfold did not build exactly one s5p_numerics.py child")
            out[toks[1]] = (seen[0][2:], json.loads(rec_raw), f"{path}:{n}", a.period)
    return out


def build_periods139(repo, commit, producer, validation_fetch=None):
    """The run periods' DEF 139 table (see the block comment above RB). ``validation_fetch`` is P's COMMITTED p-only
    fetch, ``<repo path>:<sha256>``."""
    if producer != PER139_PRODUCER:
        raise Refused(f"periods139's producer is the 5B deploy {PER139_PRODUCER}, not {producer}")
    vf = re.fullmatch(r"(\S+):([0-9a-f]{64})", str(validation_fetch))
    if vf is None or not PER_VAL_FETCH.fullmatch(vf[1]):
        raise Refused("periods139 needs --validation-fetch <P's committed p-only fetch s.out>:<sha256>")
    ec = load_common(repo, commit)
    inputs_sha, entries, pw, rb = rebind_inputs(repo, commit, ec)
    roster = manifest_roster(repo, commit, PER139["ensemble"], PER139["n"])
    val = class_validation(repo, commit, producer, vf[1], vf[2], PER_VAL_DIR, "C_PL,5D")
    fenced_roots = mpt.fence(repo, commit)
    children = period_children(repo, commit)
    members, anchor_child = [], None
    for step, (child, rec, row, period) in children.items():
        files_ = obj(rec.get("files"))
        lat_npz, lat_bkg = files_.get("lat_npz") or [None, None], files_.get("lat_bkg") or [None, None]
        if (mpt.option(child, "--npz"), mpt.option(child, "--expect-npz-sha256")) != tuple(lat_npz) or \
                (mpt.option(child, "--bkg"), mpt.option(child, "--expect-bkg-sha256")) != tuple(lat_bkg):
            raise Refused(f"{step}: its child argv does not read its check_{period}.json's lat_npz and lat_bkg")
        pairs = pairs_of(child, step)
        b = None if pairs == "-:-" else pairs[:-2] if re.fullmatch(r"[0-9]+:-", pairs) else "?"
        name = f"{mpt.option(child, '--tag')}_b{'-' if b is None else b}_j-"
        if f"{name}.npz" not in roster or name != f"5b_{period}_b{'-' if b is None else b}_j-":
            raise Refused(f"{step}: {name} is not a C_PL,5D roster row of period {period}")
        if period == "ALL":
            anchor_child = (step, child, row)
            continue
        run = repoint(child, rb[period]["npz"], rb[period]["bkg"], name)
        for p, pin in (rb[period]["npz"], rb[period]["bkg"]):
            if ec.match_input(p, entries)["sha256"] != pin:
                raise Refused(f"{name}: {p} is not its manifest pin")
        mem = rebind_member(name, row, run, rb[period], fenced_roots, producer, val["executed"], "periodP",
                            f"table/b5_{period}_v2.table.npz")
        mem["klass"] = PER139["ensemble"]
        members.append(mem)
    if anchor_child is None or len(members) != 33 or \
            sorted([f"{m['name']}.npz" for m in members] + ["5b_ALL_b-_j-.npz"]) != sorted(roster):
        raise Refused("the 34 rows' members are not the frozen roster's 33 period rows and 5b_ALL")
    roots = [PS + "eav139-b3-p3/b5/out", f"{PS}{pw}/out"]
    for m in members:
        if any(not any(p.startswith(r + "/") for r in roots) for p in m["reads"]):
            raise Refused(f"{m['name']}: a read is outside the class's input roots {roots}")
    files, roster_sha = rebind_cmds(members, ATT_PER139, ROSTER_PER139, [], inputs_sha, val, roots)
    # the ONE C-ANCHOR: 5b_ALL on U-B lane 0's own patched dump and rebound background, C-BIND vs its 1065176a
    ub_fetch_pass(repo, commit)
    if mpt.show(repo, commit, f"{UB_FETCH}evidence-lane0.txt") != "EVIDENCE OK\n" or not re.fullmatch(
            r"SUMS OK \([0-9]+ verified\)\n", mpt.show(repo, commit, f"{UB_FETCH}sums-check-lane0.txt")):
        raise Refused("U-B lane 0's evidence or SHA256SUMS check is not OK")
    steps_raw = mpt.show(repo, commit, UB0_STEPS, binary=True)
    config_raw = mpt.show(repo, commit, UB0_CONFIG, binary=True)
    if hashlib.sha256(steps_raw).hexdigest() != UB0_STEPS_SHA or \
            not hashlib.sha256(config_raw).hexdigest().startswith(UB0_CONFIG_SHA):
        raise Refused("U-B lane 0's steps.json or config is not the pinned bytes")
    steps = {s.get("step"): s for s in json.loads(steps_raw)}
    cfg = {s.get("name"): s for s in json.loads(config_raw)["steps"]}
    unf, bkg_step = cfg.get("rerun-unfold_ALL"), steps.get("rerun-bkg_ALL")
    npz_path = PS + "eav139-b3-p3/b5/out/b5_ALL_v2.npz"
    bkg_path = UB_ROOT + "lane0/out/bkg_ALL/lat_ALL_bkg.npz"
    ref = UB_ROOT + "lane0/out/unf_ALL/5b_ALL_b-_j-.npz"
    verify = [s for s in steps.values() if s.get("kind") == "verify" and s.get("path") == npz_path]
    ran = steps.get("rerun-unfold_ALL")
    ref_sha = ub_manifest(repo, commit).get("./out/lane0/out/unf_ALL/5b_ALL_b-_j-.npz")
    if len(verify) != 1 or verify[0].get("sha256") != verify[0].get("expect") or \
            not (isinstance(bkg_step, dict) and bkg_step.get("rc") == 0 and len(obj(bkg_step.get("outputs"))) == 1
                 and HEX64_RE.fullmatch(str(obj(bkg_step.get("outputs")).get(bkg_path)))) or \
            not (isinstance(ran, dict) and ran.get("rc") == 0 and ran.get("outputs") == {ref: ref_sha} and ref_sha):
        raise Refused("5b_ALL: U-B lane 0 did not verify b5_ALL_v2, rebind its background and unfold it at rc 0")
    npz_sha, bkg_sha = verify[0]["sha256"], bkg_step["outputs"][bkg_path]
    argv = list(obj(unf).get("argv") or [])
    if obj(unf).get("tool") != UB_ROOT + "deploy-2c960659/nd-unfolding/s5p_numerics.py" or \
            argv.count("__SHA__") != 2 or mpt.option(argv, "--npz") != npz_path or mpt.option(argv, "--bkg") != bkg_path:
        raise Refused("5b_ALL: U-B lane 0's rerun-unfold_ALL is not s5p_numerics at deploy-2c960659 on its own inputs")
    set_option(argv, "--expect-npz-sha256", npz_sha)
    set_option(argv, "--expect-bkg-sha256", bkg_sha)
    set_option(argv, "--out", "$OUT/product")
    step, child, row = anchor_child
    if repoint(child, (npz_path, npz_sha), (bkg_path, bkg_sha), "5b_ALL") != argv:
        raise Refused("5b_ALL: U-B's argv is not the 135 row's own child argv re-pointed")
    for p in (npz_path, bkg_path, ref):
        if mpt.fenced(p, fenced_roots):
            raise Refused(f"5b_ALL: {p} lies under a cov2d protected path")
    aroots = sorted({PS + "eav139-b3-p3/b5/out", UB_ROOT + "lane0/out/bkg_ALL", UB_ROOT + "lane0/out/unf_ALL"})
    aroster = roster_text_header([("C_PL,5D", "U-B lane 0 (139)", "fine-grid unfold", "5b_ALL_b-_j-.npz", ref_sha,
                                   f"pscratch:{ref}")])
    files[ANCHOR_PER139] = aroster
    aroster_sha = hashlib.sha256(aroster.encode()).hexdigest()
    a_rel = f"{ATT_PER139}/anchor-5b_ALL_b-_j-/argv.json"
    files[a_rel] = dump(argv)
    anchor = {"name": "5b_ALL_b-_j-", "task_line": row, "writer": "s5p_numerics", "dtype": DTYPE,
              "producer_commit": producer, "producer_argv": argv, "reference": ref, "reference_sha256": ref_sha,
              "read_pins": {}, "code_sha256": val["executed"], "table": "table/b5_ALL_v2.table.npz",
              "repeat": dict(REPEAT),
              "cmd": [f"{{W}}/{mpt.WRAPPER}", "--writer", "s5p_numerics", "--argv-json", f"{{W}}/{a_rel}",
                      "--reference", ref, "--expect-reference-sha256", ref_sha, "--table", "{TABLE}", "--dtype", DTYPE,
                      "--out", "{OUT}", "--out-root", "{ROOT}", "--definition", "139",
                      "--roster", f"{{W}}/{ANCHOR_PER139}", "--expect-roster-sha256", aroster_sha,
                      *(x for r in aroots for x in ("--input-root", r)), "--producer-repo", "{PROD}"],
              "inputs_sha256": {a_rel: hashlib.sha256(files[a_rel].encode()).hexdigest(), ANCHOR_PER139: aroster_sha}}
    tables = []
    for P in ("PA", "PB", "PC"):
        group = [m["name"] for m in members if m["table"] == f"table/b5_{P}_v2.table.npz"]
        tables.append({"member": f"b5_{P}_v2", "members": group, "path": f"table/b5_{P}_v2.table.npz",
                       "cmd": make_table_cmd(f"{ATT_PER139}/{group[0]}/argv.json", roots)})
    tables.append({"member": "b5_ALL_v2", "members": [anchor["name"]], "path": anchor["table"],
                   "cmd": make_table_cmd(a_rel, aroots)})
    return {"schema": SCHEMA, "class": PER139["class"], "writer": "s5p_numerics", "dtype": DTYPE, "commit": commit,
            "producer_commit": producer, "definition": PER139_DEFINITION, "input_roots": roots,
            "input_manifest": {"path": RB_INPUTS, "sha256": inputs_sha},
            "roster": {"path": ROSTER_PER139, "sha256": roster_sha},
            "validations": {"periodP": {k: val[k] for k in ("done", "sha256", "fetch", "fetch_sha256", "executed")}},
            "manifest": {"path": MANIFEST, "sha256": MANIFEST_SHA}, "stage1": {"path": RB_TABLE, "sha256": RB_TABLE_SHA},
            "ub": {"steps": {"path": UB0_STEPS, "sha256": UB0_STEPS_SHA}, "job": UB_JOB},
            "fence": {"path": mpt.FENCE, "sha256": mpt.FENCE_SHA}, "tables": tables, "members": members,
            "anchors": {"roster": {"path": ANCHOR_PER139, "sha256": aroster_sha}, "members": [anchor]}}, files


BUILDERS = {"universes": build, "seeds": build_seeds, U139: build_universes_139, CRESP["class"]: build_cresp135,
            "setA": build_setA, CRESP139["class"]: build_cresp139, SA139["class"]: build_setA139,
            LAT139["class"]: build_laterals139, PER139["class"]: build_periods139, SD139["class"]: build_seeds139}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--class", dest="cls", choices=tuple(BUILDERS), required=True)
    ap.add_argument("--repo", type=Path, required=True)
    ap.add_argument("--commit", required=True)
    ap.add_argument("--producer", required=True, help="the commit of the class's code set")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--validation-fetch", default=None,
                    help="setA139: the COMMITTED fetch (repo path) of the setA fix validation's PASS; periods139: "
                         "P's committed p-only fetch, <repo path>:<sha256>; seeds139: the committed read-only fetch "
                         "(repo path) of the seeds135 production PW")
    a = ap.parse_args(argv)
    if (a.validation_fetch is not None) != (a.cls in (SA139["class"], PER139["class"], SD139["class"])):
        raise SystemExit("REFUSED: --validation-fetch is required for, and only for, --class setA139, periods139 and "
                         "seeds139")
    for c in (a.commit, a.producer):
        if not re.fullmatch(r"[0-9a-f]{40}", c):
            raise SystemExit(f"REFUSED: {c} is not a 40-hex commit")
    target = a.out / f"arrays-a-{a.cls}.json"
    tops = {"universes": ("attempts",), "seeds": ("attempts",), U139: ("attempts-139", "rosters"),
            CRESP["class"]: ("attempts-cresp",), "setA": ("attempts-setA",),
            CRESP139["class"]: ("attempts-cresp139", "rosters/cresp-139.tsv"),
            SA139["class"]: ("attempts-setA139", "rosters/setA-139.tsv"),
            LAT139["class"]: ("attempts-laterals139", "rosters/laterals-139.tsv"),
            PER139["class"]: ("attempts-periods139", "rosters/periods-139.tsv", "rosters/periods-anchor-139.tsv"),
            SD139["class"]: ("attempts-seeds139", "rosters/seeds-139.tsv")}[a.cls]
    if target.exists() or any((a.out / t).exists() for t in tops):
        raise SystemExit(f"REFUSED: {target} or one of {[str(a.out / t) for t in tops]} exists")
    try:
        extra = {"validation_fetch": a.validation_fetch} if a.cls in (SA139["class"], PER139["class"], SD139["class"]) else {}
        table, files = BUILDERS[a.cls](a.repo, a.commit, a.producer, **extra)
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
