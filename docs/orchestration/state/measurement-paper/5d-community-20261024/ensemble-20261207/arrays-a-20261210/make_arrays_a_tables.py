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


def fetch_files(text: str) -> dict:
    """{path: (sha256, text)} of every ``== FILE <path> sha256=<hex> bytes=<n>`` block of a committed fetch."""
    out, cur, buf = {}, None, []
    for line in text.split("\n"):
        m = re.fullmatch(r"== FILE (\S+) sha256=([0-9a-f]{64}) bytes=(\d+)", line)
        if m:
            if cur:
                out[cur[0]] = (cur[1], "\n".join(buf))
            cur, buf = m.groups(), []
        elif cur is not None:
            buf.append(line)
    if cur:
        out[cur[0]] = (cur[1], "\n".join(buf))
    return out


def dumped(files: dict, path: str) -> tuple[str, dict]:
    """A dumped file's sha256 and parsed JSON, its text re-hashing to the fetch's sha256 (with or without the final
    newline the dump drops)."""
    if path not in files:
        raise Refused(f"{PILOT_C_FETCH} dumps no {path}")
    sha, text = files[path]
    if sha not in {hashlib.sha256(t.encode()).hexdigest() for t in (text, text + "\n", text.rstrip("\n"),
                                                                    text.rstrip("\n") + "\n")}:
        raise Refused(f"{path}: the dumped text does not re-hash to the fetch's {sha}")
    return sha, json.loads(text)


def validations(repo, commit) -> dict:
    """D3's three pilot-c validations, each a PASSING 135 reproduction of its universe, run by the wrapper at
    --commit (C-SAMECODE compares its wrapper digests), parsed from pilot-c's committed submit fetch."""
    files = fetch_files(mpt.show(repo, commit, PILOT_C_FETCH))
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


# ---------------------------------------------------------------------- central + stat set A, DEF 139 (reproduction)
#: Central and stat set A on DEF 139 (the director's ruling A, 2026-12-12; ENSEMBLE D:162-164): the 51 members (the
#: central data_b-_j- and the 50 set-A replicas data_b<k>_j<100+k>) ALREADY have 139.57 products from binding U-A
#: (fetch-ua npz.manifest.txt). EVERY member is a DEF 139 reproduction: C-BIND against its U-A product, bit for bit,
#: on ITS lane's background dump, from U-A's own committed argv (config-ua-lane<N>.json rerun steps) cut to ONE pair.
#: No member is reference-free. C-SAMECODE: pilot-c's m1 (C_stat set A, 135, PASS) is the class's validation.
#: Each member reads ITS lane's dump at the path U-A recorded, and match_input matches by path: inputs-139.json names
#: only lane 4's (and lanes 6-7's) dump, so lane 4 (6 members) builds on it alone; lanes 0-3 and 5 (45) join when
#: ens-build's addendum manifest naming their dumps exists at --commit (the director: inputs-139.json is never
#: modified). Producer: U-A ran every set-A and central step from deploy-abdc88c5, pilot-c m1's producer too.
CS139 = "centralstat139"
CS_DEFINITION = {"def": "139", "run": "reproduction: C-BIND against the binding U-A products (D:162-164)",
                 "ruling": "the director's ruling A, 2026-12-12: every member a C-BIND reproduction on its lane's dump"}
CS_ADDENDUM = f"{ENS}/inputs-139-centralstat-20261212/inputs-139-centralstat.json"
CS_LANES = (0, 1, 2, 3, 4, 5)                       # U-A's set-A and central lanes (6-7 are universe pilots)
CS_PRODUCER = "abdc88c52b909cfc1eb658ae97bd9defc8f640e7"  # deploy-abdc88c5 (config-ua-lane0-5.json), pilot-c m1's
CS_WRITER = "s5p_numerics"
CS_VALIDATION = ("m1-float32", "C_stat set A")
CS_ENSEMBLES = {"C_stat set A": 50, "central (CV) result": 1}
ATT_CS = f"{HERE}/tables/attempts-cs139"
ROSTER_CS = f"{HERE}/tables/rosters/centralstat-139.tsv"
#: the options a U-A argv may differ in from the validation's (inputs, their pins, the output, the one pair)
CS_FREE = ("--npz", "--bkg", "--expect-npz-sha256", "--expect-bkg-sha256", "--out", "--pairs")


def options(argv: list[str]) -> dict[str, str]:
    """An s5p_numerics argv's options in either form (--x v or --x=v); a repeat, a bare flag or a stray token refuses."""
    out, i = {}, 0
    while i < len(argv):
        tok = argv[i]
        if not tok.startswith("--"):
            raise Refused(f"a stray token {tok!r}")
        name, eq, val = tok.partition("=")
        if not eq:
            if i + 1 >= len(argv) or argv[i + 1].startswith("--"):
                raise Refused(f"{name} has no value")
            val, i = argv[i + 1], i + 1
        if name in out or not val:
            raise Refused(f"{name} repeated or empty")
        out[name] = val
        i += 1
    return out


def single_pair(argv: list[str], pair: str) -> list[str]:
    """The argv with its ONE --pairs option (either form, kept) cut to one pair."""
    hits = [i for i, t in enumerate(argv) if t == "--pairs" or t.startswith("--pairs=")]
    if len(hits) != 1:
        raise Refused(f"--pairs occurs {len(hits)} times")
    out = list(argv)
    if out[hits[0]] == "--pairs":
        out[hits[0] + 1] = pair
    else:
        out[hits[0]] = f"--pairs={pair}"
    return out


def pair_name(pair: str) -> str:
    """data_b<k>_j<100+k> for a set-A pair, data_b-_j- for the central's -:-."""
    if pair == "-:-":
        return "data_b-_j-"
    m = re.fullmatch(r"([0-9]+):([0-9]+)", pair)
    if not m or int(m.group(2)) != 100 + int(m.group(1)):
        raise Refused(f"pair {pair!r} is not b:100+b or -:-")
    return f"data_b{m.group(1)}_j{m.group(2)}"


def cs_validation(repo, commit, producer) -> dict:
    """pilot-c's m1 (C-SAMECODE for C_stat set A): a PASSING DEF 135 reproduction of the class by the wrapper at
    --commit; its executed producer set must be --producer's files."""
    files = fetch_files(mpt.show(repo, commit, PILOT_C_FETCH))
    att, cls = CS_VALIDATION
    done_sha, done = dumped(files, f"{PILOT_C_MAIN}{att}/ensemble_data.done")
    run_sha, run = dumped(files, f"{PILOT_C_MAIN}{att}/run.json")
    wrapper = {Path(p).name: hashlib.sha256(mpt.show(repo, commit, p, binary=True)).hexdigest()
               for p in (mpt.WRAPPER, COMMON)}
    checks = {"done": done.get("schema") == "ensemble-data/1" and done.get("verdict") == "PASS"
              and obj(done.get("products")).get("run.json") == run_sha,
              "verdict": run.get("verdict") == "PASS", "mode": run.get("mode") == "reproduction",
              "C-BIND": obj(obj(run.get("controls")).get("C-BIND")).get("pass") is True,
              "definition": run.get("definition") == "135", "writer": run.get("writer") == CS_WRITER,
              "class": run.get("data_classes") == [cls], "wrapper": run.get("wrapper_code_sha256") == wrapper}
    failed = [k for k, v in checks.items() if not v]
    if failed:
        raise Refused(f"validation {att}: {failed}")
    executed = {f"{'2d-unfolding' if Path(k).name == 'unfold_2d_omnifold_unbinned.py' else 'nd-unfolding'}/"
                f"{Path(k).name}": v for k, v in obj(run.get("code")).items()}
    for path, digest in executed.items():
        if hashlib.sha256(mpt.show(repo, producer, path, binary=True)).hexdigest() != digest:
            raise Refused(f"validation {att}: {path} at {producer} is not the executed {digest}")
    return {"done": f"{PILOT_C_MAIN}{att}/ensemble_data.done", "sha256": done_sha,
            "executed": dict(sorted(executed.items())), "task_argv": run.get("task_argv") or []}


def build_centralstat_139(repo, commit, producer):
    """The DEF 139 central + stat set A table (see the block comment above CS139)."""
    if producer != CS_PRODUCER:
        raise Refused(f"--producer {producer} is not U-A's and pilot-c m1's {CS_PRODUCER}")
    ec = load_common(repo, commit)
    manifests, entries = [], []
    for path in (INPUTS139, CS_ADDENDUM):
        try:
            raw = mpt.show(repo, commit, path, binary=True)
        except Exception:                                   # the addendum is not at --commit yet: lanes 0-1 wait
            if path == CS_ADDENDUM:
                continue
            raise
        try:
            entries += ec.input_manifest(raw, "139")
        except ec.Refused as exc:
            raise Refused(f"{path}: {exc}") from None
        manifests.append({"path": path, "sha256": hashlib.sha256(raw).hexdigest()})
    addendum = len(manifests) == 2

    def has_entry(path):
        try:
            ec.match_input(path, entries)
            return True
        except ec.Refused:
            return False
    lanes = [ln for ln in CS_LANES if has_entry(f"{PS}eav139-u1a/lane{ln}/out/bkg/bkg_dump.npz")]
    if addendum and lanes != list(CS_LANES):
        raise Refused(f"with the addendum, lanes {lanes} have their dump entries, not all of {list(CS_LANES)}")
    val = cs_validation(repo, commit, producer)
    vopts = options(val["task_argv"])
    roster = {}
    for ens, n in CS_ENSEMBLES.items():
        got = manifest_roster(repo, commit, ens, n)
        roster.update({k: ens for k in got})
    lines = mpt.show(repo, commit, UA_MANIFEST).splitlines()

    def manifest_sha(tail):
        hits = [ln.split() for ln in lines if ln.split()[-1:] == [tail]]
        if len(hits) != 1 or len(hits[0]) != 3 or not re.fullmatch(r"[0-9a-f]{64}", hits[0][0]):
            raise Refused(f"{UA_MANIFEST}: {len(hits)} well-formed lines for {tail}, not one")
        return hits[0][0]

    a1 = V2 + "of_inputs_5d_v2.npz"
    a1_sha = ec.match_input(a1, entries)["sha256"]
    fence = mpt.fence(repo, commit)
    members, files, rows = [], {}, []
    for lane in lanes:
        dump_path = f"{PS}eav139-u1a/lane{lane}/out/bkg/bkg_dump.npz"
        dump_sha = manifest_sha(f"./out/lane{lane}/out/bkg/bkg_dump.npz")
        try:
            if ec.match_input(dump_path, entries)["sha256"] != dump_sha:
                raise Refused(f"lane {lane}'s dump is not its input manifest's entry")
        except ec.Refused as exc:
            raise Refused(f"lane {lane}'s dump: {exc}") from None
        config = json.loads(mpt.show(repo, commit, f"{UA}config-ua-lane{lane}.json"))
        for step in config["steps"]:
            argv = step.get("argv") or []
            if step.get("kind") != "rerun" or not any(t == "--pairs" or t.startswith("--pairs=") for t in argv):
                continue
            opts = options(argv)
            if (opts.get("--construction"), opts.get("--tag")) != ("data", "data"):
                raise Refused(f"U-A lane {lane} {step.get('name')}: not a data replica step")
            if opts["--npz"] != a1 or opts["--expect-npz-sha256"] != a1_sha:
                raise Refused(f"U-A lane {lane} {step.get('name')}: not A1's npz at its inputs-139 pin")
            if opts["--bkg"] != dump_path or opts["--expect-bkg-sha256"] != "__SHA__":
                raise Refused(f"U-A lane {lane} {step.get('name')}: not the lane's own dump with a pin to fill")
            # the U-A argv differs from the validation's (pilot-c m1) ONLY in inputs, pins, output and pair
            if {k: v for k, v in opts.items() if k not in CS_FREE} != \
                    {k: v for k, v in vopts.items() if k not in CS_FREE}:
                raise Refused(f"U-A lane {lane} {step.get('name')}: its options differ from the validation's")
            out_dir = opts["--out"]
            if not out_dir.startswith(f"{PS}eav139-u1a/lane{lane}/out/"):
                raise Refused(f"U-A lane {lane} {step.get('name')}: --out {out_dir} is not under the lane's out/")
            rel = out_dir[len(f"{PS}eav139-u1a/"):]
            for pair in opts["--pairs"].split(","):
                name = pair_name(pair)
                if f"{name}.npz" not in roster or any(m["name"] == name for m in members):
                    raise Refused(f"{name}: not a roster member, or repeated")
                ref = f"{out_dir}/{name}.npz"
                ref_sha = manifest_sha(f"./out/{rel}/{name}.npz")
                run = single_pair(argv, pair)
                set_option(run, "--expect-bkg-sha256", dump_sha)
                set_option(run, "--out", "$OUT/product")
                for p in (a1, dump_path, ref):
                    if mpt.fenced(p, fence):
                        raise Refused(f"{name}: {p} lies under a cov2d protected path")
                d = f"{ATT_CS}/{name}"
                files[f"{d}/argv.json"] = dump(run)
                files[f"{d}/read-pins.json"] = dump({})
                roots = sorted({V2.rstrip("/"), f"{PS}eav139-u1a/lane{lane}/out/bkg", out_dir})
                members.append({"name": name, "lane": lane, "step": step.get("name"), "pair": pair,
                                "writer": CS_WRITER, "dtype": DTYPE, "producer_commit": producer,
                                "producer_argv": run, "reference": ref, "reference_sha256": ref_sha,
                                "read_pins": {}, "reads": {a1: a1_sha, dump_path: dump_sha},
                                "code_sha256": val["executed"], "input_roots": roots,
                                "repeat": {"record": "run.json", "products": ["product/*.npz"],
                                           "bitwise": ["product/ensemble-columns/*.npz",
                                                       "product/ensemble-union/*.npz"]}})
                rows.append((roster[f"{name}.npz"], f"U-A lane {lane} (139)", "fine-grid unfold", f"{name}.npz",
                             ref_sha, f"pscratch:{ref}"))
    want = set(roster)
    have = {f"{m['name']}.npz" for m in members}
    if not have <= want:
        raise Refused("a member is not in the frozen roster")
    if addendum and have != want:
        raise Refused(f"{len(have)} members with the addendum, not the roster's {len(want)}")
    rtext = "ensemble\tset\tcontent\tfile_name\tsha256\tlocation\n" + "".join("\t".join(r) + "\n" for r in rows)
    files[ROSTER_CS] = rtext
    rsha = hashlib.sha256(rtext.encode()).hexdigest()
    for m in members:
        d = f"{ATT_CS}/{m['name']}"
        m["cmd"] = [f"{{W}}/{mpt.WRAPPER}", "--writer", CS_WRITER, "--argv-json", f"{{W}}/{d}/argv.json",
                    "--reference", m["reference"], "--expect-reference-sha256", m["reference_sha256"],
                    "--table", "{TABLE}", "--dtype", DTYPE, "--out", "{OUT}", "--out-root", "{ROOT}",
                    "--definition", "139", "--roster", f"{{W}}/{ROSTER_CS}", "--expect-roster-sha256", rsha,
                    "--read-pins", f"{{W}}/{d}/read-pins.json",
                    *(x for r in m.pop("input_roots") for x in ("--input-root", r)), "--producer-repo", "{PROD}"]
        m["inputs_sha256"] = {f"{d}/argv.json": hashlib.sha256(files[f"{d}/argv.json"].encode()).hexdigest(),
                              f"{d}/read-pins.json": hashlib.sha256(files[f"{d}/read-pins.json"].encode()).hexdigest(),
                              ROSTER_CS: rsha}
    first = members[0]
    troots = sorted({V2.rstrip("/"), f"{PS}eav139-u1a/lane{first['lane']}/out/bkg"})
    make_table = [f"{{W}}/{mpt.WRAPPER}", "--writer", CS_WRITER, "--argv-json", f"{{W}}/{ATT_CS}/{first['name']}/argv.json",
                  "--table", "{TABLE}", "--make-table", "--out-root", "{ROOT}", "--definition", "139",
                  *(x for r in troots for x in ("--input-root", r)), "--producer-repo", "{PROD}"]
    all_roots = sorted({V2.rstrip("/"), *(f"{PS}eav139-u1a/lane{ln}/out" for ln in lanes)})
    return {"schema": SCHEMA, "class": CS139, "writer": CS_WRITER, "dtype": DTYPE, "commit": commit,
            "producer_commit": producer, "definition": CS_DEFINITION, "lanes": lanes,
            "input_roots": all_roots, "input_manifests": manifests,
            "roster": {"path": ROSTER_CS, "sha256": rsha},
            "validation": {"done": val["done"], "sha256": val["sha256"], "executed": val["executed"]},
            "fence": {"path": mpt.FENCE, "sha256": mpt.FENCE_SHA},
            "table": {"path": "table/of_inputs_5d_v2.table.npz", "cmd": make_table},
            "members": members}, files


BUILDERS = {"universes": build, "seeds": build_seeds, U139: build_universes_139, CS139: build_centralstat_139}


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
    tops = {"universes": ("attempts",), "seeds": ("attempts",), U139: ("attempts-139", "rosters"),
            CS139: ("attempts-cs139", "rosters")}[a.cls]
    if target.exists() or any((a.out / t).exists() for t in tops):
        raise SystemExit(f"REFUSED: {target} or one of {[str(a.out / t) for t in tops]} exists")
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
