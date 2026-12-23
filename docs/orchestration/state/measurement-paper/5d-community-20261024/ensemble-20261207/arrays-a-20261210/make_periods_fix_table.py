"""The table of the run periods' KI-113 fix validation (class periodsfix, DEF 135, ONE member): 5b_PC_b3001_j-, a
C_PL,5D bootstrap product of the frozen release, remade on the fixed producer and bound to its stored reference by the
completeness identity (DIR-RULING PERIODS139-RERUN-1222). And the table of the 30 rerun replicas of periods139 that cite
its PASS (class periods139r, DEF 139).

    python3 -I -B make_periods_fix_table.py --repo <repo> --commit <40-hex> --producer <40-hex> --out <dir>
    ... --validation-fetch <repo path of the committed fetch of the periodsfix production PW>      (periods139r)

periods139r is the committed periods139 table's 30 members with a bootstrap seed, changed only as
run_arrays_a.periods_rerun says; the validation is read by make_arrays_a_tables.setA_validation at this class. For
periodsfix, everything is read from committed bytes at --commit: the 135 task line's own child argv (make_arrays_a_tables.
period_children), the frozen release manifest's row, and cov2d's staging receipt, whose three RECEIPT rows and one META
line are the member's inputs, its reference and the reference's recorded code set. The three files are read from the
stage; the source directory is named only in the 135 argv, whose paths are re-pointed here."""
import argparse
import hashlib
import io
import json
import re
import subprocess
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import make_arrays_a_tables as mt  # noqa: E402
import run_arrays_a as ra  # noqa: E402

mpt, Refused = mt.mpt, mt.Refused
CLS, NAME, STEP, PERIOD = "periodsfix", "5b_PC_b3001_j-", "ct5b_unfold_PC_b3001", "PC"
STAGE = mt.PS + "ensemble-periodsfix-stage-20261222"
STAGE_OUT = f"{mt.ENS}/p139fix-stage-20261222/receipts/stage-20261222T060818Z/s.out.txt"
STAGE_OUT_SHA = "3591e8896f18c76d8ed546899906a684d741c01eebec48c8ac40a524b19c78ac"
#: the fix route of this class and of the 30 replicas that cite it: ens_data_fix with one lookup replaced, because the
#: reference is on tape in the release manifest and ens_data_fix.committed_reference reads only its repo: rows
ROUTE = ra.PERIODFIX
DEFINITION = {"def": "135", "run": "the run periods' C-SAMECODE validation (KI 113): ONE fixed reproduction of "
                                   "5b_PC_b3001_j-, bound to its stored reference by the completeness identity (not a "
                                   "v2 number)"}


def stage(repo, commit) -> tuple[dict, dict]:
    """(the receipt's rows, the reference's meta), from the staging OUT at its pinned bytes: exactly the three files."""
    raw = mpt.show(repo, commit, STAGE_OUT, binary=True)
    if hashlib.sha256(raw).hexdigest() != STAGE_OUT_SHA:
        raise Refused(f"{STAGE_OUT} at {commit} is not the pinned staging receipt")
    rows = mpt.receipt(repo, commit, STAGE_OUT, 3)
    if set(rows) != {f"{STAGE}/{n}" for n in ("lat_PC.npz", "lat_PC_bkg.npz", f"{NAME}.npz")}:
        raise Refused(f"the staging receipt's files are not the spec's three: {sorted(rows)}")
    metas = [line[len("META\t"):] for line in raw.decode().splitlines() if line.startswith("META\t")]
    if len(metas) != 1:
        raise Refused(f"the staging receipt has {len(metas)} META lines, not one")
    return rows, json.loads(metas[0])


def build(repo, commit, producer) -> tuple[dict, dict]:
    rows, meta = stage(repo, commit)
    npz, bkg, ref = (f"{STAGE}/{n}" for n in ("lat_PC.npz", "lat_PC_bkg.npz", f"{NAME}.npz"))
    child, rec, line, period = mt.period_children(repo, commit)[STEP]
    if period != PERIOD or f"{mpt.option(child, '--tag')}_b{mt.pairs_of(child, STEP).replace(':', '_j')}" != NAME:
        raise Refused(f"{STEP} is not {NAME}'s task line")
    pins = (rows[npz]["sha256"], rows[bkg]["sha256"])
    if pins != (rec["files"]["lat_npz"][1], rec["files"]["lat_bkg"][1]) or \
            pins != (mpt.option(child, "--expect-npz-sha256"), mpt.option(child, "--expect-bkg-sha256")) or \
            pins != (meta.get("input_npz_sha256"), meta.get("bkg_dump_sha256")):
        raise Refused(f"{NAME}: the staged inputs are not the ones the 135 run and its product record")
    if (meta.get("bootstrap_seed"), meta.get("jitter_seed"), meta.get("construction")) != (3001, None, "data"):
        raise Refused(f"the staged reference's meta is not {NAME}'s")
    ref_sha = rows[ref]["sha256"]
    if mt.manifest_roster(repo, commit, mt.PER139["ensemble"], mt.PER139["n"]).get(f"{NAME}.npz") != ref_sha:
        raise Refused(f"{NAME}: the staged reference is not the frozen release's C_PL,5D product")
    fenced = mpt.fence(repo, commit)
    argv = mt.repoint(child, (npz, pins[0]), (bkg, pins[1]), NAME)
    for p in [STAGE, *rows, *(t for t in argv if t.startswith("/"))]:
        if mpt.fenced(p, fenced):
            raise Refused(f"{NAME}: {p} lies under a cov2d protected path")
    fix, fix_sha = mt.fix_record(repo, commit)
    code = mt.mprime_code(repo, commit, producer, meta, fix)
    argv_rel = f"{mt.HERE}/tables/attempts-periodsfix/{NAME}/argv.json"
    files = {argv_rel: json.dumps(argv, indent=1, sort_keys=True) + "\n"}
    head = [f"{{W}}/{mpt.WRAPPER}", "--writer", "s5p_numerics", "--argv-json", f"{{W}}/{argv_rel}"]
    cmd = mt.fixval_cmd([*head, "--reference", ref, "--expect-reference-sha256", ref_sha, "--table", "{TABLE}",
                         "--dtype", mt.DTYPE, "--out", "{OUT}", "--out-root", "{ROOT}", "--input-root", STAGE,
                         "--producer-repo", "{PROD}"], fix_sha)
    cmd[0] = f"{{W}}/{ROUTE}"
    member = {
        "name": NAME, "task_line": line, "writer": "s5p_numerics", "dtype": mt.DTYPE, "producer_commit": producer,
        "producer_argv": argv, "reference": ref, "reference_sha256": ref_sha, "relocation": {}, "read_pins": {},
        "cmd": cmd, "code_sha256": code, "reads_receipted": dict(sorted(rows.items())), "repeat": dict(mt.REPEAT),
        "inputs_sha256": {argv_rel: hashlib.sha256(files[argv_rel].encode()).hexdigest(), mt.FIX_FILES: fix_sha}}
    return {"schema": mt.SCHEMA, "class": CLS, "writer": "s5p_numerics", "dtype": mt.DTYPE, "commit": commit,
            "producer_commit": producer, "staging_root": STAGE, "input_roots": [STAGE], "receipt": STAGE_OUT,
            "receipt_sha256": STAGE_OUT_SHA, "flux_receipt": None, "definition": DEFINITION,
            "manifest": {"path": mt.MANIFEST, "sha256": mt.MANIFEST_SHA},
            "fence": {"path": mpt.FENCE, "sha256": mpt.FENCE_SHA},
            "fix": {"path": mt.FIX_FILES, "sha256": fix_sha, **{k: fix[k] for k in ("pr", "head", "files")}},
            "table": {"path": "table/lat_PC.table.npz", "cmd": [*head, "--table", "{TABLE}", "--make-table",
                                                                "--out-root", "{ROOT}", "--input-root", STAGE,
                                                                "--producer-repo", "{PROD}"]},
            "members": [member]}, files


def staged_ref(repo, commit, ref: str) -> tuple[bytes, str, str]:
    """mt.committed_ref for a reference on tape. The frozen guard reads one thing of the npz, its meta: this npz holds
    exactly the META line of the staging receipt, whose RECEIPT row gives the digest of the file it was read from."""
    rows, meta = stage(repo, commit)
    if ref != f"{STAGE}/{NAME}.npz":
        raise Refused(f"{ref} is not the staged reference")
    buf = io.BytesIO()
    np.savez(buf, meta=np.array(json.dumps(meta)))
    return buf.getvalue(), ref, rows[ref]["sha256"]


VALIDATION = {"class": CLS, "table": f"{mt.HERE}/tables/arrays-a-{CLS}.json", "member": NAME,
              "ensemble": mt.PER139["ensemble"], "n_release": mt.PER139["n"],
              "pw": re.compile(r"/pscratch/sd/j/josephrb/ensemble-arraysa-periodsfix-[0-9]{8}T[0-9]{6}Z"),
              "route": {"periodfix/ens_period_fix.py": ROUTE}, "attempts": "attempts-periodsfix", "reference": staged_ref}

#: fetch_arrays_a.sh hashes a file under 64 MiB and lists a bigger one size-only
SIZE_ONLY = 67108864


def whole_files(raw: bytes, fetch: str) -> None:
    """The validation's own files, by the fetch's MANIFEST (review of #2581, D2): the records alone do not show that the
    products are still there. main's six files (setA_validation holds SHA256SUMS to exactly a PASS's four) are present
    and not empty, at the sha256 SHA256SUMS and the dumped records give; the repeat's six are present and not empty, its column and union at the digests C-REPEAT compared. A
    column too big for the fetch to hash (64 MiB) is listed size-only: then it has the same size in both runs."""
    cp = mt.cp
    _, blocks = mt.setA_fetch(raw, fetch, VALIDATION["pw"], CLS)
    rows = {}
    for line in raw[raw.rfind(b"\n" + cp.MANIFEST_HEAD) + 1:].split(b"\n")[1:-2]:       # setA_fetch checked each row
        m = cp.MANIFEST_ROW.fullmatch(line)
        rows[m[3].decode("utf-8", "replace")] = (m[1].decode(), int(m[2]))
    base = {k: f"{k}/task-0/{NAME}" for k in ("main", "repeat")}
    digest = lambda f: hashlib.sha256(blocks[f"{base['main']}/{f}"]).hexdigest()               # noqa: E731
    records = {f: digest(f) for f in ("SHA256SUMS", "ensemble_data.done")}
    rep = mt.strict_json(blocks["repeat/task-0/arrays-run.json"], "repeat/task-0/arrays-run.json")
    bitwise = {f: v[0] for f, v in rep["c_repeat"]["attempts"][NAME]["bitwise"].items()}
    main = {**cp.parse_sums(blocks[f"{base['main']}/SHA256SUMS"]), **records}
    column, size = f"product/ensemble-columns/{NAME}.w.npz", {}
    for k, want in (("main", main), ("repeat", {**dict.fromkeys(main), **bitwise})):
        for f, sha in want.items():
            got, size[k, f] = rows.get(f"{base[k]}/{f}", ("absent", 0))
            if size[k, f] <= 0:
                raise Refused(f"{fetch}: {base[k]}/{f} is absent or empty in the fetch's manifest")
            if got == "size-only" and f == column and size[k, f] >= SIZE_ONLY:
                continue
            if not re.fullmatch(r"[0-9a-f]{64}", got) or sha not in (None, got):
                raise Refused(f"{fetch}: {base[k]}/{f} is {got}, not its recorded {sha}")
    if size["main", column] != size["repeat", column]:
        raise Refused(f"{fetch}: the column's size differs between the main run and its repeat")


RERUN = "periods139r"
RERUN_DEFINITION = {
    "def": "139",
    "run": "production: the 30 PA/PB/PC bootstrap replicas of periods139 rerun with the KI-113 fix, reference-free through "
           "ens_period_fix.py (C-SAMECODE against the periodsfix validation, C-INPUT against inputs-139-rebind.json, the "
           "frozen ensemble-roster/1) on the same inputs",
    "supersedes": "periods139's own 30 bootstrap members (producer 2c960659, without the fix); its 3 centrals and its "
                  "5b_ALL anchor stand"}


#: the replicas, in the source table's order: three dumps, ten bootstrap seeds each
REPLICAS = [f"5b_P{p}_b{b}_j-" for p, first in (("A", 1001), ("B", 2001), ("C", 3001)) for b in range(first, first + 10)]


def build_rerun(repo, commit, producer, validation_fetch) -> tuple[dict, dict]:
    if producer != ra.P139R_PRODUCER:
        raise Refused(f"{RERUN}'s producer is {ra.P139R_PRODUCER}, not {producer}")
    if validation_fetch != ra.P139R_FETCH:                           # the driver's own rule, so it takes what is built
        raise Refused(f"{validation_fetch} is not the accepted periodsfix production fetch {ra.P139R_FETCH}")
    try:
        out = mpt.show(repo, commit, validation_fetch, binary=True)
    except subprocess.CalledProcessError:
        raise Refused(f"{validation_fetch} is not a file of {commit}") from None
    if hashlib.sha256(out).hexdigest() != ra.P139R_FETCH_SHA:
        raise Refused(f"{validation_fetch} at {commit} is not the accepted fetch {ra.P139R_FETCH_SHA}")
    fix, fix_sha = mt.fix_record(repo, commit)
    val = mt.setA_validation(repo, commit, validation_fetch, producer, fix, fix_sha, VALIDATION)
    whole_files(out, validation_fetch)
    rel = f"{mt.HERE}/tables/arrays-a-periods139.json"
    raw = mpt.show(repo, commit, rel, binary=True)
    sums = mpt.show(repo, commit, f"{mt.HERE}/tables/SHA256SUMS").splitlines()
    if f"{hashlib.sha256(raw).hexdigest()}  arrays-a-periods139.json" not in sums:
        raise Refused(f"{rel} at {commit} is not the one its SHA256SUMS names")
    src = mt.strict_json(raw, rel)
    members, tables = ra.periods_rerun(src, val)
    if [m["name"] for m in members] != REPLICAS or [n for t in tables for n in t["members"]] != REPLICAS:
        raise Refused(f"{rel}'s bootstrap replicas are not the {len(REPLICAS)} of {RERUN}, in its members and its table steps")
    same = {k: src[k] for k in ("schema", "writer", "dtype", "fence", "input_manifest", "input_roots", "manifest", "roster",
                                "stage1")}
    return {**same, "class": RERUN, "commit": commit, "producer_commit": producer, "definition": RERUN_DEFINITION,
            "fix": {"path": mt.FIX_FILES, "sha256": fix_sha}, "validations": {ra.P139R_VAL: val}, "tables": tables,
            "members": members}, {}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", type=Path, required=True)
    ap.add_argument("--commit", required=True)
    ap.add_argument("--producer", required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--validation-fetch", help="periods139r: the committed fetch of the periodsfix production PW")
    a = ap.parse_args(argv)
    for c in (a.commit, a.producer):
        if not re.fullmatch(r"[0-9a-f]{40}", c):
            raise SystemExit(f"REFUSED: {c} is not a 40-hex commit")
    try:
        table, files = build(a.repo, a.commit, a.producer) if a.validation_fetch is None else \
            build_rerun(a.repo, a.commit, a.producer, a.validation_fetch)
    except Refused as exc:
        raise SystemExit(f"REFUSED: {exc}") from None
    files[f"{mt.HERE}/tables/arrays-a-{table['class']}.json"] = json.dumps(table, indent=1, sort_keys=True) + "\n"
    for rel, text in files.items():
        dest = a.out / Path(rel).relative_to(f"{mt.HERE}/tables")
        dest.parent.mkdir(parents=True, exist_ok=True)
        with open(dest, "x") as fh:
            fh.write(text)
        print(f"{hashlib.sha256(text.encode()).hexdigest()}  {rel}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
