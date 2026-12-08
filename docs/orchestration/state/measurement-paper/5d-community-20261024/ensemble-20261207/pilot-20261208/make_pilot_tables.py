"""The ENSEMBLE pilot's attempt table for its data members (1-4), generated from committed records only.

    python3 -I make_pilot_tables.py --repo <checkout> --commit <40-hex main commit> \
        --producer-a <40-hex> --producer-u <40-hex> [--flux-receipt <repo path>] --out tables

Every value comes from a file committed at --commit, read with `git show <commit>:<path>`:
- the producer argv: s5p/s2-num-tasks.tsv row 6 (member 1, cut to --pairs=1:101) and s1/tasks-pilot.tsv rows 5, 3
  and 8 (members 2, 3, 4), with each protected input re-pointed to its STAGED copy;
- each reference product (s1/readout/s1_assembly/<name>.npz): its sha256 and its meta;
- the staged copies' digests: the merged staging receipt (staging-20261208/run-20261208T094415Z/c.out, RECEIPT rows);
- the producer commit of each code set: every `*.py` entry of the reference's code_sha256 must hash, at that commit,
  to the recorded digest (the wrapper's --producer-repo pins the same files again at run time).

It refuses, writing nothing, if any read the wrapper will pin (signal, background, bank cv.npz, each universe weight)
is not a RECEIPT row with that sha256, if a reference's input digests differ from the task's pins, if a code-set
commit does not reproduce its reference's code digests, or if any path an attempt reads or writes lies under one of
the 36 cov2d protected paths of the fence file the wrapper pins (ensemble_data.FENCE, FENCE_SHA).

Member 3's flux ROOT file is staged by a separate addendum (the director's ruling, 2026-12-08). With --flux-receipt
(a committed file of RECEIPT rows, read at --commit), member 3 is scheduled only if that receipt has a row for the
staged path with the pinned sha256; else the generator refuses. Without it, member 3 is written with
"deferred": the job skips it and records why ("if no receipt at pilot GO, member 3 goes to a second wave").

Besides pilot-members.json it writes, per attempt, the three inputs the wrapper reads (attempts/<attempt>/argv.json,
relocation.json, read-pins.json), so the job deploys committed bytes only. Each attempt's "cmd" is the wrapper's
argv with five placeholders the job fills: {W} the wrapper checkout, {PROD} the attempt's producer clone, {TABLE}
the kinematics table, {OUT} the attempt's fresh output directory, {ROOT} the output root.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import re
import shlex
import subprocess
import sys
from pathlib import Path

import numpy as np

SCHEMA = "ensemble-pilot-tables/1"
HERE = "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/pilot-20261208"
FENCE = "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/rpd-reco/p0e1-20261126/production-config.ready.json"
FENCE_SHA = "f92d034df0db5bf487f689b0efc1eb8862396303647fa1172ad5e6eaa3f4c47a"   # ensemble_data.FENCE_SHA
WRAPPER = "nd-unfolding/ensemble/ensemble_data.py"
S = "/pscratch/sd/j/josephrb/ensemble-stage-20261208"
PAPER = "docs/orchestration/state/measurement-paper/5d-community-20261024"
ENS = f"{PAPER}/ensemble-20261207"
RECEIPT = f"{ENS}/staging-20261208/run-20261208T094415Z/c.out"
NUM_TASKS = "docs/orchestration/state/s5p/s2-num-tasks.tsv"
UNI_TASKS = f"{PAPER}/s1/tasks-pilot.tsv"
REFS = f"{PAPER}/s1/readout/s1_assembly"
ORIG = "/pscratch/sd/j/josephrb/MINERvA-OmniFold"
ORIG_NPZ = f"{ORIG}/nd-unfolding/of_inputs_5d.npz"
ORIG_BKG = "/pscratch/sd/j/josephrb/s5c-20260924/runs/p2/bkg_dump.npz"
ORIG_BANK = f"{ORIG}/nd-unfolding/bank_sweep_5d_bkgaware"
ORIG_DET = "/pscratch/sd/j/josephrb/s5p-20260926/bank_detector"
ORIG_FLUX = f"{ORIG}/2d-unfolding/baseline_flux/flux_integral_universes_MEFHC.root"
STAGED = {ORIG_NPZ: f"{S}/inputs/of_inputs_5d.npz", ORIG_BKG: f"{S}/inputs/bkg_dump.npz",
          ORIG_BANK: f"{S}/bank", ORIG_DET: f"{S}/bank_detector",
          # The addendum's own directory (limitation-resolver, 2026-12-08): inputs/'s listing is receipted as is.
          ORIG_FLUX: f"{S}/inputs-flux/flux_integral_universes_MEFHC.root"}
FLUX_SHA = "5eecae84509ba8ededbe8fdee63508d8e36cd057cc0547a940383f80248580eb"   # c04-repair/REPORT.md:90
CV_SHA = "072643e1e86ed0f359fa2dc94b87eebe5c9437615c05df5fbeb65e7d89ce9e3b"     # ensemble_data.S1_BANK_CV_SHA
# member, writer, reference name, task file, 1-based line, wave; member 1 runs in both dtypes (§6)
MEMBERS = ((1, "s5p_numerics", "data_b1_j101", NUM_TASKS, 6, ("float32", "float64")),
           (2, "s5p_universe", "S1_2p2h_0", UNI_TASKS, 5, ("float32",)),
           (3, "s5p_universe", "S1_Flux_0", UNI_TASKS, 3, ("float32",)),
           (4, "s5p_universe", "S1_MinosEfficiency_0", UNI_TASKS, 8, ("float32",)))
WAVES = {"m1-float32": 1, "m2-float32": 1, "m3-float32": 1, "m4-float32": 1, "m1-float64": 2}
HEX64 = re.compile(r"[0-9a-f]{64}")


class Refused(Exception):
    pass


def git(repo, *args, binary=False):
    out = subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True)
    return out.stdout if binary else out.stdout.decode()


def show(repo, commit, path, binary=False):
    return git(repo, "show", f"{commit}:{path}", binary=binary)


def receipt(repo, commit, path=RECEIPT, expect=751):
    rows = {}
    for line in show(repo, commit, path).splitlines():
        if line.startswith("RECEIPT\t"):
            _, path, size, mtime_ns, sha = line.split("\t")
            if path in rows or not HEX64.fullmatch(sha):
                raise Refused(f"receipt row for {path} is repeated or malformed")
            rows[path] = {"size": int(size), "mtime_ns": int(mtime_ns), "sha256": sha}
    if expect is not None and len(rows) != expect:
        raise Refused(f"the staging receipt has {len(rows)} rows, not {expect}")
    if not rows:
        raise Refused(f"{path} has no RECEIPT row")
    return rows


def fence(repo, commit):
    raw = show(repo, commit, FENCE, binary=True)
    if hashlib.sha256(raw).hexdigest() != FENCE_SHA:
        raise Refused(f"{FENCE} at {commit} is not the fence the wrapper pins")
    roots = json.loads(raw)["cov2d_protected_paths"]
    if len(roots) != 36:
        raise Refused(f"the fence lists {len(roots)} protected paths, not 36")
    return [r.rstrip("/") for r in roots]


def fenced(path, roots):
    path = path.rstrip("/")
    return any(path == r or path.startswith(r + "/") for r in roots)


def task_argv(repo, commit, path, line, writer):
    toks = shlex.split(show(repo, commit, path).splitlines()[line - 1])
    if toks[1] != f"{writer}.py":
        raise Refused(f"{path}:{line} runs {toks[1]}, not {writer}.py")
    return toks[2:]


def restage(argv):
    out = []
    for tok in argv:
        if tok.startswith("/pscratch/"):
            if tok.startswith("/pscratch/sd/j/josephrb/s5p-20260926/runs/") or \
                    tok.startswith("/pscratch/sd/j/josephrb/s1-20261024/runs/"):
                tok = "$OUT/product"                      # the wrapper rewrites --out to its own fresh subtree
            elif tok in STAGED:
                tok = STAGED[tok]
            else:
                raise Refused(f"no staged copy for {tok}")
        out.append(tok)
    return out


def option(argv, name):
    hits = [argv[i + 1] for i, tok in enumerate(argv) if tok == name]
    if len(hits) != 1:
        raise Refused(f"{name} occurs {len(hits)} times")
    return hits[0]


def code_set(repo, commit, producer, meta):
    files = git(repo, "ls-tree", "-r", "--name-only", producer).split()
    want = {k: v for k, v in meta["code_sha256"].items() if k.endswith(".py")}
    got = {}
    for name, digest in sorted(want.items()):
        top = "2d-unfolding" if name == "unfold_2d_omnifold_unbinned.py" else "nd-unfolding"
        path = f"{top}/{name}"
        if path not in files:
            raise Refused(f"{path} is not tracked at {producer}")
        got[path] = hashlib.sha256(show(repo, producer, path, binary=True)).hexdigest()
        if got[path] != digest:
            raise Refused(f"{path} at {producer} is {got[path]}, not the reference's {digest}")
    return got


def build(repo, commit, producers, flux_receipt=None):
    rows = receipt(repo, commit)
    roots = fence(repo, commit)
    flux_row = None
    if flux_receipt is not None:
        flux_row = receipt(repo, commit, flux_receipt, expect=None).get(STAGED[ORIG_FLUX])
        if flux_row is None or flux_row["sha256"] != FLUX_SHA:
            raise Refused(f"{flux_receipt} has no RECEIPT row for {STAGED[ORIG_FLUX]} with sha256 {FLUX_SHA}")
    attempts, files = [], {}
    for member, writer, name, tasks, line, dtypes in MEMBERS:
        ref_path = f"{REFS}/{name}.npz"
        raw = show(repo, commit, ref_path, binary=True)
        ref_sha = hashlib.sha256(raw).hexdigest()
        meta = json.loads(str(np.load(io.BytesIO(raw), allow_pickle=False)["meta"]))
        argv = restage(task_argv(repo, commit, tasks, line, writer))
        if writer == "s5p_numerics":
            argv = [("--pairs=1:101" if tok.startswith("--pairs=") else tok) for tok in argv]
        npz_pin, bkg_pin = option(argv, "--expect-npz-sha256"), option(argv, "--expect-bkg-sha256")
        if (npz_pin, bkg_pin) != (meta["input_npz_sha256"], meta["bkg_dump_sha256"]):
            raise Refused(f"{name}: the task's input pins are not the reference's")
        reads = {option(argv, "--npz"): npz_pin, option(argv, "--bkg"): bkg_pin}
        relocation, read_pins, gate = {}, {}, None
        if writer == "s5p_universe":
            bank = option(argv, "--bank")
            reads[f"{bank}/cv.npz"] = CV_SHA
            universe = option(argv, "--universes")
            wdir = option(argv, "--weights-dir") if "--weights-dir" in argv else bank
            tag = universe.replace(":", "_")
            for key, digest in meta["bank_weight_sha256"].items():
                reads[f"{wdir}/{tag}_{key}.npy"] = digest
            relocation = {"bank": {meta["bank"]: bank},
                          "flux_universe_file": {meta["flux_universe_file"]: option(argv, "--flux-universe-file")}}
            if meta["bank"] != ORIG_BANK or meta["flux_universe_file"] != ORIG_FLUX:
                raise Refused(f"{name}: the saved path fields are not the originals the relocation maps")
            if universe.startswith("Flux:"):
                read_pins = {option(argv, "--flux-universe-file"): FLUX_SHA}
                gate = "flux-addendum"
        for path in [*reads, *read_pins, *(t for t in argv if t.startswith("/"))]:
            if fenced(path, roots):
                raise Refused(f"{name}: {path} lies under a cov2d protected path")
        for path, digest in reads.items():
            row = rows.get(path)
            if row is None or row["sha256"] != digest:
                raise Refused(f"{name}: {path} is not a staging RECEIPT row with sha256 {digest}")
        code = code_set(repo, commit, producers[member], meta)
        if gate is not None and flux_row is not None:
            reads[STAGED[ORIG_FLUX]] = FLUX_SHA
            rows = {**rows, STAGED[ORIG_FLUX]: flux_row}
        for dtype in dtypes:
            attempt = f"m{member}-{dtype}"
            base = f"{HERE}/tables/attempts/{attempt}"
            inputs = {f"{base}/argv.json": argv}
            cmd = [f"{{W}}/{WRAPPER}", "--writer", writer, "--argv-json", f"{{W}}/{base}/argv.json",
                   "--reference", f"{{W}}/{ref_path}", "--expect-reference-sha256", ref_sha,
                   "--table", "{TABLE}", "--dtype", dtype, "--out", "{OUT}", "--out-root", "{ROOT}"]
            if relocation:
                inputs[f"{base}/relocation.json"] = relocation
                cmd += ["--relocation", f"{{W}}/{base}/relocation.json"]
            if read_pins:
                inputs[f"{base}/read-pins.json"] = read_pins
                cmd += ["--read-pins", f"{{W}}/{base}/read-pins.json"]
            cmd += ["--producer-repo", "{PROD}"]
            files.update({k: json.dumps(v, indent=1, sort_keys=True) + "\n" for k, v in inputs.items()})
            deferred = None
            if gate is not None and flux_row is None:
                deferred = "no flux-addendum receipt was given at generation (director 2026-12-08: second wave)"
            attempts.append({
                "attempt": attempt, "member": member, "writer": writer, "name": name, "dtype": dtype,
                "wave": WAVES[attempt], "gate": gate, "deferred": deferred,
                "producer_commit": producers[member], "producer_argv": argv, "reference": ref_path,
                "reference_sha256": ref_sha, "relocation": relocation, "read_pins": read_pins, "cmd": cmd,
                "inputs_sha256": {k: hashlib.sha256(files[k].encode()).hexdigest() for k in sorted(inputs)},
                "reads_receipted": {p: rows[p] for p in sorted(reads)}, "code_sha256": code,
                # C-REPEAT (§6): the product is compared by check_rerun, every other file bit for bit.
                "repeat": {"record": "run.json", "products": ["product/*.npz"],
                           "bitwise": ["product/ensemble-columns/*.npz", "product/ensemble-union/*.npz"]}})
    first = next(a for a in attempts if a["attempt"] == "m1-float32")
    make_table = [f"{{W}}/{WRAPPER}", "--writer", "s5p_numerics", "--argv-json", f"{{W}}/{HERE}/tables/attempts/m1-float32/argv.json",
                  "--table", "{TABLE}", "--make-table", "--out-root", "{ROOT}", "--producer-repo", "{PROD}"]
    return {"schema": SCHEMA, "commit": commit, "staging_root": S, "receipt": RECEIPT,
            "fence": {"path": FENCE, "sha256": FENCE_SHA},
            "flux_addendum": {"path": STAGED[ORIG_FLUX], "sha256": FLUX_SHA, "receipt": flux_receipt},
            "table": {"path": "table/of_inputs_5d.table.npz", "producer_commit": first["producer_commit"],
                      "cmd": make_table},
            "attempts": attempts}, files


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", type=Path, required=True)
    ap.add_argument("--commit", required=True)
    ap.add_argument("--producer-a", required=True, help="the commit of code set A (member 1)")
    ap.add_argument("--producer-u", required=True, help="the commit of the universes' code set (members 2-4)")
    ap.add_argument("--flux-receipt", help="repo path of the flux addendum's committed receipt (RECEIPT rows)")
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    for c in (a.commit, a.producer_a, a.producer_u):
        if not re.fullmatch(r"[0-9a-f]{40}", c):
            raise SystemExit(f"REFUSED: {c} is not a 40-hex commit")
    target = a.out / "pilot-members.json"
    if target.exists() or (a.out / "attempts").exists():
        raise SystemExit(f"REFUSED: {target} or {a.out / 'attempts'} exists")
    try:
        table, files = build(a.repo, a.commit, {1: a.producer_a, 2: a.producer_u, 3: a.producer_u, 4: a.producer_u},
                             a.flux_receipt)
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
    print(f"{hashlib.sha256(data.encode()).hexdigest()}  {target}  attempts={len(table['attempts'])} files={len(files)}")


if __name__ == "__main__":
    sys.exit(main())
