"""The §8 lateral re-dump's endpoint table, generated from committed records only.

    python3 -I make_latredump_tables.py --repo <checkout> --commit <40-hex main commit> \
        --producer <40-hex> --out tables            # refuses if tables/latredump.json exists
    python3 -I make_latredump_tables.py --repo <checkout> --commit <40-hex> --producer <40-hex> --check tables

Every value comes from a file committed at --commit, read with `git show <commit>:<path>`. It refuses, writing
nothing, unless all of these hold:
- the ten dump task lines (s5p/s2-dump-tasks.tsv:3 for BeamAngleX_0, s5p/s3-latdump-tasks.tsv:2-10 for the other
  nine) run `s5p_input_dumps.py lateral` with exactly --omnifile, --cv-npz, --out and --out-bkg. None passes --mcfile,
  so the dumper used its default, which is read from the producer's own source (s5p_input_dumps.py:202). That default
  must be the inventory's row 733 path and sha256 (the director's ruling F1, 2026-12-09);
- each endpoint's CFS copy, which the dump reads instead of its deleted pscratch original, is named in the copy's own
  record (2d-closeout/stageB/diagnostics/copy: copy_stageC_inputs.sh DST, SHA256SUMS.active.dst). Its sha256 equals the
  merged-input pin of the original (merged-input-hashes/p4-merged-20260718/standard.sha256) and the inventory row;
- the --mcfile copy is the CFS source that the ref-c2c1 stage re-read at d40aea69 (fd/receipts-ref-c2c1/step2/stage/
  stage.json "MC"); cov2d (2026-12-09): the pscratch original lies under a protected path, the CFS copy does not;
- the --cv-npz is the staged copy of of_inputs_5d.npz, a RECEIPT row of the merged staging receipt with sha256 07fccc1a;
- each re-unfold argv is that endpoint's latunf line (s5p/s3-latunfold-tasks.tsv:2-11) with only the four input
  operands re-pointed and --out replaced. Its old pins equal the reference's input_npz_sha256 and bkg_dump_sha256;
- each reference (s1/readout/s1_assembly/lat_<E>_b-_j-.npz) is a `laterals` row of the frozen roster with that sha256;
- the producer commit reproduces every *.py digest of every reference's code_sha256. The same commit holds the dumper
  that made the original dumps, whose lateral path is unchanged at main (`detector()` alone changed, 913b0a7a);
- the producer also holds, at the wrapper's own pins (ess_capture.CODE_SHA), the three files the wrapper hashes there
  besides the reference's code set: s5e_trace.py, s5p_stage1_inspect.py and xsec_nd.py;
- no path an endpoint reads or writes lies under one of the 36 cov2d protected paths of the fence the wrapper pins.

The table's `dump.argv` and `unfold.argv` carry placeholders that the job fills: {DUMPS} the dump pass's directory;
{NPZ_SHA} and {BKG_SHA} the digests the dump pass measured (§8 (iv): "--expect-*-sha256 set to the new digests").
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import re
import shlex
import subprocess
import sys
from pathlib import Path

import numpy as np

SCHEMA = "ensemble-latredump-tables/1"
PAPER = "docs/orchestration/state/measurement-paper/5d-community-20261024"
ENS = f"{PAPER}/ensemble-20261207"
HERE = f"{ENS}/lateral-redump-20261209"
FENCE = f"{PAPER}/fd/rpd-reco/p0e1-20261126/production-config.ready.json"
FENCE_SHA = "f92d034df0db5bf487f689b0efc1eb8862396303647fa1172ad5e6eaa3f4c47a"   # ensemble_data.FENCE_SHA
WRAPPER = "nd-unfolding/ensemble/ensemble_data.py"
ROSTER = f"{PAPER}/release-finegrid-20261207/RELEASE-MANIFEST.tsv"
ROSTER_SHA = "c4b08f33001a0370cde594863b0084668afd89205c0e3c064d24bbd142bc4a4b"   # ensemble_data.ROSTER_SHA
REFS = f"{PAPER}/s1/readout/s1_assembly"
S5P = "docs/orchestration/state/s5p"
S2_DUMP = (f"{S5P}/s2-dump-tasks.tsv", 3)
S3_DUMP = f"{S5P}/s3-latdump-tasks.tsv"
S3_UNF = f"{S5P}/s3-latunfold-tasks.tsv"
INPUTS = "docs/orchestration/state/ensemble-inputs-inventory-20261207/INPUTS.tsv"
MC_ROW = 733
COPY = "docs/orchestration/state/2d-closeout/stageB/diagnostics/copy"
MERGED = "docs/orchestration/state/merged-input-hashes/p4-merged-20260718/standard.sha256"
STAGE_JSON = f"{PAPER}/fd/receipts-ref-c2c1/step2/stage/stage.json"
RECEIPT = f"{ENS}/staging-20261208/run-20261208T094415Z/c.out"
DUMPER = "nd-unfolding/s5p_input_dumps.py"
ESS = "nd-unfolding/ess_e/ess_capture.py"
WRAPPER_PINNED = ("nd-unfolding/s5e_trace.py", "nd-unfolding/s5p_stage1_inspect.py", "nd-unfolding/xsec_nd.py")
ORIG = "/pscratch/sd/j/josephrb/MINERvA-OmniFold"
ORIG_NPZ = f"{ORIG}/nd-unfolding/of_inputs_5d.npz"
ORIG_ACTIVE = f"{ORIG}/nd-unfolding/active_universe_5d/standard/merged"
ORIG_LAT = "/pscratch/sd/j/josephrb/s5p-20260926/lateral"
ORIG_LATUNF = "/pscratch/sd/j/josephrb/s5p-20260926/runs/s3/latunf"
S = "/pscratch/sd/j/josephrb/ensemble-stage-20261208"
STAGED_NPZ = f"{S}/inputs/of_inputs_5d.npz"
CV_SHA = "07fccc1abc7204bc29349b4ba96850986fe91e909e83fc54e8d1a6b3922a649f"
ENDPOINTS = ("BeamAngleX_0", "BeamAngleX_1", "BeamAngleY_0", "BeamAngleY_1", "MuonResolution_0", "MuonResolution_1",
             "Muon_Energy_MINERvA_0", "Muon_Energy_MINERvA_1", "Muon_Energy_MINOS_0", "Muon_Energy_MINOS_1")
#: s3-latunfold-tasks.tsv's latunf operands other than the four inputs and --out, exactly
UNFOLD_FIXED = ("--config", "R", "--iters", "5", "--construction", "data", "--pairs=-:-", "--threads", "32")
HEX40 = re.compile(r"[0-9a-f]{40}")
HEX64 = re.compile(r"[0-9a-f]{64}")


class Refused(Exception):
    pass


def git(repo, *args, binary=False):
    out = subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True)
    return out.stdout if binary else out.stdout.decode()


def show(repo, commit, path, binary=False):
    return git(repo, "show", f"{commit}:{path}", binary=binary)


def line(repo, commit, path, number):
    lines = show(repo, commit, path).splitlines()
    if number < 1 or number > len(lines):
        raise Refused(f"{path} has no line {number}")
    return lines[number - 1]


def fence(repo, commit):
    raw = show(repo, commit, FENCE, binary=True)
    if hashlib.sha256(raw).hexdigest() != FENCE_SHA:
        raise Refused(f"{FENCE} at {commit} is not the fence the wrapper pins")
    roots = [r.rstrip("/") for r in json.loads(raw)["cov2d_protected_paths"]]
    if len(roots) != 36:
        raise Refused(f"the fence lists {len(roots)} protected paths, not 36")
    return roots


def fenced(path, roots):
    path = path.rstrip("/")
    return any(path == r or path.startswith(r + "/") for r in roots)


def options(tokens, names):
    """Parse `--name value` pairs; refuse any other token, a repeat, or a missing name."""
    got, i = {}, 0
    while i < len(tokens):
        tok = tokens[i]
        if tok not in names or i + 1 >= len(tokens) or tok in got:
            raise Refused(f"unexpected, repeated or valueless operand {tok!r}")
        got[tok] = tokens[i + 1]
        i += 2
    if set(got) != set(names):
        raise Refused(f"operands {sorted(got)} are not {sorted(names)}")
    return got


def dump_line(repo, commit, endpoint):
    if endpoint == "BeamAngleX_0":
        path, number = S2_DUMP
        name = "dump_lateral_BeamAngleX_0"
    else:
        path, number = S3_DUMP, 2 + ENDPOINTS[1:].index(endpoint)
        name = f"latdump_{endpoint}"
    toks = line(repo, commit, path, number).split("\t")
    if toks[:3] != [name, "s5p_input_dumps.py", "lateral"]:
        raise Refused(f"{path}:{number} is {toks[:3]}, not {name}'s lateral dump")
    ops = options(toks[3:], ("--omnifile", "--cv-npz", "--out", "--out-bkg"))
    want = {"--omnifile": f"{ORIG_ACTIVE}/runEventLoopOmniFold_5D_MEFHC_active_{endpoint}.root",
            "--cv-npz": ORIG_NPZ, "--out": f"{ORIG_LAT}/lat_{endpoint}.npz",
            "--out-bkg": f"{ORIG_LAT}/lat_{endpoint}_bkg.npz"}
    if ops != want:
        raise Refused(f"{path}:{number}'s operands are not the recorded lateral dump's")
    return f"{path}:{number}", ops


def unfold_line(repo, commit, endpoint, ops):
    number = 2 + ENDPOINTS.index(endpoint)
    toks = line(repo, commit, S3_UNF, number).split("\t")
    if toks[:2] != [f"latunf_{endpoint}", "s5p_numerics.py"]:
        raise Refused(f"{S3_UNF}:{number} is not latunf_{endpoint}")
    argv = toks[2:]
    # Walk the argv as operands: `--pairs=-:-` is one token, every other option takes the next token as its value.
    fixed, rest, i = [], [], 0
    while i < len(argv):
        if argv[i] == "--pairs=-:-":
            fixed.append(argv[i])
            i += 1
            continue
        if i + 1 >= len(argv):
            raise Refused(f"{S3_UNF}:{number}: {argv[i]!r} has no value")
        (fixed if argv[i] in ("--config", "--iters", "--construction", "--threads") else rest).extend(argv[i:i + 2])
        i += 2
    if tuple(fixed) != UNFOLD_FIXED:
        raise Refused(f"{S3_UNF}:{number}'s fixed operands {fixed} are not {list(UNFOLD_FIXED)}")
    pairs = options(rest, ("--npz", "--bkg", "--expect-npz-sha256", "--expect-bkg-sha256", "--tag", "--out"))
    if (pairs["--npz"], pairs["--bkg"]) != (ops["--out"], ops["--out-bkg"]):
        raise Refused(f"{S3_UNF}:{number} does not unfold that endpoint's dump")
    if pairs["--tag"] != f"lat_{endpoint}" or pairs["--out"] != ORIG_LATUNF:
        raise Refused(f"{S3_UNF}:{number}: tag or out is not the recorded latunf's")
    for key in ("--expect-npz-sha256", "--expect-bkg-sha256"):
        if not HEX64.fullmatch(pairs[key]):
            raise Refused(f"{S3_UNF}:{number}: {key} is not 64 hex")
    template = []
    for i, tok in enumerate(argv):
        prev = argv[i - 1] if i else None
        template.append({"--npz": f"{{DUMPS}}/lat_{endpoint}.npz", "--bkg": f"{{DUMPS}}/lat_{endpoint}_bkg.npz",
                         "--expect-npz-sha256": "{NPZ_SHA}", "--expect-bkg-sha256": "{BKG_SHA}",
                         "--out": "$OUT/product"}.get(prev, tok))
    return f"{S3_UNF}:{number}", pairs, template


def sums(text, strip=""):
    rows = {}
    for raw in text.splitlines():
        digest, _, name = raw.partition("  ")
        if not HEX64.fullmatch(digest) or not name or name in rows:
            raise Refused(f"malformed or repeated sha256 line {raw!r}")
        rows[name[len(strip):] if name.startswith(strip) else name] = digest
    return rows


def cfs_dir(repo, commit):
    src = show(repo, commit, f"{COPY}/copy_stageC_inputs.sh")
    m = re.search(r"^DST=(/global/cfs/\S+)$", src, re.M)
    if not m:
        raise Refused("copy_stageC_inputs.sh names no CFS DST")
    if 'cp --preserve=timestamps,mode "$SRC_A/{}" "$DST/active_universe_5d_standard_merged/"' not in src \
            or f"SRC_A={ORIG_ACTIVE}" not in src:
        raise Refused("copy_stageC_inputs.sh does not copy the active omnifiles to DST/active_universe_5d_standard_merged")
    log = show(repo, commit, f"{COPY}/copy.log")
    if "SHA256 MATCH: 10 active + 2 npz" not in log:
        raise Refused("copy.log does not record the destination sha256 match")
    return f"{m[1]}/active_universe_5d_standard_merged"


def inventory(repo, commit):
    rows = list(csv.reader(io.StringIO(show(repo, commit, INPUTS)), delimiter="\t"))
    return rows[0], rows


def mcfile(repo, commit, producer, header, rows):
    if DUMPER not in git(repo, "ls-tree", "-r", "--name-only", producer).split():
        raise Refused(f"{DUMPER} is not tracked at {producer}")
    pattern = re.compile(r'^    l\.add_argument\("--mcfile", type=Path, default=Path\("([^"]+)"\)\)$')
    hits = [pattern.match(l) for l in show(repo, producer, DUMPER).splitlines()]
    hits = [m[1] for m in hits if m]
    cited = pattern.match((show(repo, commit, DUMPER).splitlines() + [""] * 202)[201])
    if len(hits) != 1 or cited is None or cited[1] != hits[0]:
        raise Refused(f"the producer's --mcfile default is not one line equal to {DUMPER}:202 at {commit}")
    default = hits[0]
    row = dict(zip(header, rows[MC_ROW - 1]))
    if row["input_path"] != default or row["producer_read"] != f"{DUMPER}:157" or not HEX64.fullmatch(row["sha256"]):
        raise Refused(f"{INPUTS}:{MC_ROW} is not the dumper's --mcfile default read")
    stage = json.loads(show(repo, commit, STAGE_JSON))["files"]["MC"]
    if not (stage["pass"] is True and stage["atime_moved"] is False
            and stage["pin"] == stage["copy_reread_sha256"] == stage["digest_through_noatime_open"] == row["sha256"]
            and stage["source"].startswith("/global/cfs/")
            and stage["source"].endswith("/2d-unfolding/baseline_flux/runEventLoopMC_MEFHC.root")):
        raise Refused(f"{STAGE_JSON} does not verify a CFS copy of the --mcfile at {row['sha256']}")
    return {"original": default, "path": stage["source"], "sha256": row["sha256"], "bytes": stage["bytes"],
            "evidence": [f"{DUMPER}:202 at {commit} (the same default at {producer})", f"{INPUTS}:{MC_ROW}", STAGE_JSON]}


def staged_npz(repo, commit):
    hits = [l.split("\t") for l in show(repo, commit, RECEIPT).splitlines() if l.startswith(f"RECEIPT\t{STAGED_NPZ}\t")]
    if len(hits) != 1 or hits[0][4] != CV_SHA:
        raise Refused(f"{RECEIPT} has no single RECEIPT row for {STAGED_NPZ} at {CV_SHA}")
    _, path, size, mtime_ns, sha = hits[0]
    return {"original": ORIG_NPZ, "path": path, "size": int(size), "mtime_ns": int(mtime_ns), "sha256": sha,
            "evidence": RECEIPT}


def roster(repo, commit):
    raw = show(repo, commit, ROSTER, binary=True)
    if hashlib.sha256(raw).hexdigest() != ROSTER_SHA:
        raise Refused(f"{ROSTER} at {commit} is not the roster the wrapper pins")
    return list(csv.DictReader(io.StringIO(raw.decode()), delimiter="\t"))


def code_set(repo, producer, meta):
    files = set(git(repo, "ls-tree", "-r", "--name-only", producer).split())
    got = {}
    for name, digest in sorted(meta["code_sha256"].items()):
        if not name.endswith(".py"):
            continue
        top = "2d-unfolding" if name == "unfold_2d_omnifold_unbinned.py" else "nd-unfolding"
        path = f"{top}/{name}"
        if path not in files:
            raise Refused(f"{path} is not tracked at {producer}")
        got[path] = hashlib.sha256(show(repo, producer, path, binary=True)).hexdigest()
        if got[path] != digest:
            raise Refused(f"{path} at {producer} is {got[path]}, not the reference's {digest}")
    return got


def wrapper_pins(repo, commit, producer):
    """The producer files the data wrapper itself pins against ess_capture.CODE_SHA (ensemble_data.py code_pins and
    the --make-table step): they must hold at the producer too, or every re-unfold STOPs at C-PINS."""
    src = show(repo, commit, ESS)
    block = re.search(r"^CODE_SHA = \{\n(.*?)^\}", src, re.S | re.M)
    if not block:
        raise Refused(f"{ESS} has no CODE_SHA block")
    pins = dict(re.findall(r'^\s+"([^"]+)": "([0-9a-f]{64})",$', block[1], re.M))
    got = {}
    for rel in WRAPPER_PINNED:
        if rel not in pins:
            raise Refused(f"{ESS} CODE_SHA does not pin {rel}")
        got[rel] = hashlib.sha256(show(repo, producer, rel, binary=True)).hexdigest()
        if got[rel] != pins[rel]:
            raise Refused(f"{rel} at {producer} is {got[rel]}, not the wrapper's pin {pins[rel]}")
    return got


def build(repo, commit, producer):
    roots = fence(repo, commit)
    header, inv = inventory(repo, commit)
    mc = mcfile(repo, commit, producer, header, inv)
    cv = staged_npz(repo, commit)
    cfs = cfs_dir(repo, commit)
    dst = sums(show(repo, commit, f"{COPY}/SHA256SUMS.active.dst"))
    merged = sums(show(repo, commit, MERGED), strip="nd-unfolding/active_universe_5d/standard/merged/")
    inv_by_path = {r[2]: r for r in inv[1:]}
    rows = roster(repo, commit)
    dumper_sha = hashlib.sha256(show(repo, producer, DUMPER, binary=True)).hexdigest()
    endpoints, code = [], None
    for endpoint in ENDPOINTS:
        dump_at, ops = dump_line(repo, commit, endpoint)
        unf_at, pins, template = unfold_line(repo, commit, endpoint, ops)
        base = ops["--omnifile"].rsplit("/", 1)[1]
        source = f"{cfs}/{base}"
        sha = dst.get(base)
        inv_row = inv_by_path.get(ops["--omnifile"])
        if sha is None or merged.get(base) != sha or inv_row is None or inv_row[5] != sha:
            raise Refused(f"{base}: the CFS copy, merged-input and inventory sha256s are not one value")
        name = f"lat_{endpoint}_b-_j-.npz"
        ref_path = f"{REFS}/{name}"
        raw = show(repo, commit, ref_path, binary=True)
        ref_sha = hashlib.sha256(raw).hexdigest()
        meta = json.loads(str(np.load(io.BytesIO(raw), allow_pickle=False)["meta"]))
        if (pins["--expect-npz-sha256"], pins["--expect-bkg-sha256"]) != (meta["input_npz_sha256"], meta["bkg_dump_sha256"]):
            raise Refused(f"{endpoint}: the latunf pins are not the reference's input digests")
        hit = [r for r in rows if r["file_name"] == name and r["sha256"] == ref_sha and r["ensemble"] == "laterals"
               and r["content"] == "fine-grid unfold"]
        if len(hit) != 1:
            raise Refused(f"{name} at {ref_sha} is not exactly one `laterals` row of the frozen roster")
        this = code_set(repo, producer, meta)
        if code is not None and this != code:
            raise Refused(f"{endpoint}: its reference records a different code set")
        code = this
        argv = ["lateral", "--omnifile", source, "--cv-npz", cv["path"], "--mcfile", mc["path"],
                "--out", f"{{DUMPS}}/lat_{endpoint}.npz", "--out-bkg", f"{{DUMPS}}/lat_{endpoint}_bkg.npz"]
        reads = [source, cv["path"], mc["path"], f"{{W}}/{ref_path}"]
        for path in [*reads, *argv, *template]:
            if path.startswith("/") and fenced(path, roots):
                raise Refused(f"{endpoint}: {path} lies under a cov2d protected path")
        endpoints.append({
            "endpoint": endpoint,
            "source": {"path": source, "sha256": sha, "original": ops["--omnifile"],
                       "evidence": [f"{COPY}/SHA256SUMS.active.dst", MERGED, f"{INPUTS} ({ops['--omnifile']})"]},
            "dump": {"task_line": dump_at, "argv": argv,
                     "outputs": [f"lat_{endpoint}.npz", f"lat_{endpoint}_bkg.npz"],
                     "old_npz_sha256": pins["--expect-npz-sha256"], "old_bkg_sha256": pins["--expect-bkg-sha256"]},
            "unfold": {"task_line": unf_at, "argv": template, "tag": f"lat_{endpoint}"},
            "reference": {"path": ref_path, "sha256": ref_sha, "name": name, "slurm_job": meta.get("slurm_job"),
                          "roster_row": hit[0]["replica_id"]},
            "repeat": {"record": "run.json", "products": ["product/*.npz"],
                       "bitwise": ["product/ensemble-columns/*.npz", "product/ensemble-union/*.npz"]}})
    code = {**code, **wrapper_pins(repo, commit, producer)}
    return {"schema": SCHEMA, "commit": commit, "producer_commit": producer,
            "dumper": {"path": DUMPER, "revision": producer, "sha256": dumper_sha},
            "code_sha256": code, "cv_npz": cv, "mcfile": mc, "cfs_dir": cfs,
            "fence": {"path": FENCE, "sha256": FENCE_SHA}, "roster": {"path": ROSTER, "sha256": ROSTER_SHA},
            "wrapper": WRAPPER, "endpoints": endpoints}


def render(table):
    return json.dumps(table, indent=1, sort_keys=True) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", type=Path, required=True)
    ap.add_argument("--commit", required=True)
    ap.add_argument("--producer", required=True, help="the 40-hex commit of the lateral code set and of the dumper")
    out = ap.add_mutually_exclusive_group(required=True)
    out.add_argument("--out", type=Path)
    out.add_argument("--check", type=Path, help="refuse unless DIR/latredump.json equals the regenerated bytes")
    a = ap.parse_args(argv)
    for c in (a.commit, a.producer):
        if not HEX40.fullmatch(c):
            raise SystemExit(f"REFUSED: {c} is not a 40-hex commit")
    try:
        data = render(build(a.repo, a.commit, a.producer))
    except Refused as exc:
        raise SystemExit(f"REFUSED: {exc}")
    digest = hashlib.sha256(data.encode()).hexdigest()
    if a.check is not None:
        have = (a.check / "latredump.json").read_text()
        if have != data:
            raise SystemExit(f"REFUSED: {a.check / 'latredump.json'} differs from the regenerated table ({digest})")
        print(f"{digest}  {a.check / 'latredump.json'}  check OK")
        return 0
    a.out.mkdir(parents=True, exist_ok=True)
    target = a.out / "latredump.json"
    with open(target, "x") as fh:
        fh.write(data)
    print(f"{digest}  {target}  endpoints=10")
    return 0


if __name__ == "__main__":
    sys.exit(main())
