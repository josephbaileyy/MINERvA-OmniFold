"""Generate the stage0fetch package's table and pins from committed records; --check fails on any drift.

    python3 -I -B make_tapestage.py [--check]

Cloned from tapestage-20261212/make_tapestage.py. Writes (or, with --check, compares):

- tables/stage.json. Every number and digest in it is read from a committed record, never typed:
  - s0 (the KI-113 exact rebuild's Stage 0 inputs): the rows of the 5D Stage 0 INVENTORY.sha256 (425 rows) whose path
    is a set-A data product data_b<b>_j<100+b>.npz (b = 1..50), the central data_b-_j-.npz,
    nd-unfolding/of_inputs_5d.npz, or s5c-20260924/runs/p2/bkg_dump.npz (REF-G1, the director 2026-12-12): 53 rows,
    selected by command. The tar member is the path without its leading "/"
    (stage0_preserve.sh: tar strips it). A member's bytes come from a committed record of the SAME sha256 where one
    exists (RELEASE-MANIFEST.tsv's set-A rows; the pscr-20261112 fetch record for of_inputs_5d.npz; the 2026-11-11
    shared_inputs htar verify log joined by path to its SHA256SUMS.shared_inputs for bkg_dump.npz); else null, and
    its sha256 is the gate (the director, 2026-12-12). The tar's bytes and sha256 come from receipts-P/preserve.log's
    tar line, its md5 from the hashcreate line there.
  - a3 (A3-r16's data inputs, App. A's 1.43): the "inputs" of a3_rounding_shifts.json, 103 pscratch files, each with
    sha256 and bytes. They are in no HPSS tar.
- login_tapestage.sh's PINS block: the table spec, the bound.sha256 rows (the stager, the job script and the table),
  and NEED_KIB = ceil(1.5 x (the tar's bytes + the a3 bytes) / 1024); the login refuses unless the pscratch soft-quota
  headroom is at least NEED_KIB.
- tables/stage2.json, RUN 2 (the director, 2026-12-12: groups (c) and (d), a second run of this package under its own
  GO and TOP). Both groups are plain pscratch files, read by the stager's no-link walk:
  - rpd (Fig. 3's RPD inputs, group (c)): the 396 rows of ibu-chi's TSV (setA-completeness-20261212/rebuild/
    fetch-group-c-rpd.tsv, sha256 RPD_TSV_SHA): 12 lat inputs, pinned by the TSV and required to equal the HPSS
    SHA256SUMS.rpd_dumps row of the same path, with bytes from the rpd_dumps htar verify log; 372 unfolds and 12 truth
    files, UNPINNED (sha256 and bytes null: hash-and-record, the director 2026-12-12).
  - rb (group (d)): boot_nd_5d/res_boot_<i>.npz, i = 1..100. res_boot_1 is pinned (oi160-reproduction's stored.sha256:1,
    bytes from its DECLARATION.md:62); the other 99 are unpinned.
- login_tapestage.sh's PINS block: both tables' specs, both runs' bound rows (the stager, the job script, the run's
  table), NEED_KIB_SUBMIT (above) and NEED_KIB_SUBMIT2 = ceil(1.5 x (the pinned bytes + the stager's UNPINNED_BUDGET)
  / 1024): the stager stages unpinned files only up to that many bytes in all.
- tables/stage3.json, RUN 3 (the director, 2026-12-13: the gen5d group, a third run under its own GO and TOP): ONE
  group, g5, the five gen5d prediction npz on pscratch, PINNED BY SHA256 WITH bytes NULL (no committed record holds
  their sizes; the sha256 is the gate): genie_cv, genie_mec, gibuu_cv and nuwro_cv_xsec5d.npz from gen5d-build.json's
  generators.<g>.npz (the path) and .npz_sha256; gen5d_fluxfix/genie_cv_xsec5d_full.npz from its row of the s5p
  archive's SHA256SUMS-s5p-archive-20261006.txt.
- tables/stage3h.json, RUN 3's FALLBACK (only after the 12-18 pscratch purge): ONE group, g5h, the same five files as
  members s5p-20260926/<rel> of the A9 HPSS tar. The tar's sha256 is the hpss-20261206d record's "(a)" line (equal to
  its stream.sha256 and back.sha256 rows), its bytes the hsi-ls-after listing there; it has no md5 (null). Each
  member's sha256 is its pinned.sha256 row there, and must equal the run-3 pin of the same file.
- login_tapestage.sh's PINS block also: both run-3 table specs, their bound rows, and NEED_KIB_SUBMIT3 and
  NEED_KIB_SUBMIT3H = ceil(1.5 x (the pinned sized bytes, here 0, + the stager's UNPINNED_BUDGET) / 1024): the stager
  stages a file of no recorded size only within that budget.
- tables/stage4.json, RUN 4 (the director, 2026-12-21: DIR-RULING-KI113-ITEM5-1221 and DIR-RULING-FDCT5B-NO-PUT-1221;
  KI-113 item 5, the 5B period products): TWO groups.
  - e5b (a TAR group, streamed as s0 and g5h are): 36 members of the 5B Stage 0 tar, selected by command from the 5B
    INVENTORY.sha256 (51 rows): unf/{PA,PB,PC}/5b_<P>_b{-,<boot>}_j-.npz (PA boots 1001-1010, PB 2001-2010, PC
    3001-3010) and truth/truth_{PA,PB,PC}.npz. The member is the path without its leading "/" (GNU tar strips it,
    preserve.log). Each is pinned by its INVENTORY row with NO recorded size (bytes null: no committed record holds
    one). Cross-checks, each refusing on a mismatch: the 25 that RPD's stage0.json pins (inputs_sha256 "5b/<rel>") equal
    their INVENTORY rows, and each truth equals its check_<P>.json files.truth row. The tar's bytes and sha256 are
    preserve.log's tar line (equal to stage0-inputs.tar.sha256 and the put line's bytes), its md5 the md5 line there.
    The source also records non_lat_all_bytes_at_most: the tar's bytes less lat_ALL.npz and lat_ALL_bkg.npz (sizes from
    the eavail139 inventory line 17, whose sha256s must equal their INVENTORY rows), a bound on all 49 other entries,
    which must fit the stager's UNPINNED_BUDGET.
  - elat (a pscratch group, STRICT sized pins): dumps/lat_{PA,PB,PC}.npz and lat_{PA,PB,PC}_bkg.npz under FD5B_DIR,
    pinned by check_<P>.json files.lat_npz[1] and files.lat_bkg[1] (whose paths must be these), sized by the eavail139
    inventory line 17 (entries.<name>.stat.size, a regular file whose sha256 there must equal the pin).
- login_tapestage.sh's PINS block also: TABLE4, its bound row, and NEED_KIB_SUBMIT4 = ceil(1.5 x (the elat bytes + the
  stager's UNPINNED_BUDGET, which bounds the sizeless e5b members) / 1024). send_stage0.sh's PINS block: PINS4.
- connect_tapestage.sh's PINS block: SL_SHA, SF_SHA, SS_SHA, SR_SHA (login, fetch, send and receiver scripts) and every
  table spec, after the login's block is filled.
"""
import argparse
import ast
import hashlib
import importlib.util
import json
import math
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[6]
_rp_spec = importlib.util.spec_from_file_location("render_power", REPO / "docs/orchestration/fleet-power/render_power.py")
render_power = importlib.util.module_from_spec(_rp_spec)
_rp_spec.loader.exec_module(render_power)
PKG = HERE.relative_to(REPO).as_posix()
B = "docs/orchestration/state/measurement-paper/5d-community-20261024"
INV = "docs/orchestration/state/measurement-paper/5d-design-20261023/stage0/INVENTORY.sha256"
PLOG = "docs/orchestration/state/measurement-paper/5d-design-20261023/stage0/receipts-P/preserve.log"
MANIFEST = f"{B}/release-finegrid-20261207/RELEASE-MANIFEST.tsv"
PSCR = "docs/orchestration/state/2d-closeout/stageF/methods/methods-short-20261109/pscr-20261112/session/fetch.out.txt"
A3 = "docs/orchestration/state/s5e/cand/a3-rounding-shifts-20261109/cluster/a3_rounding_shifts.json"
HTARLOG = f"{B}/fd/retention-20261110/hpss-20261111/cluster/logs/htar-shared_inputs.log.txt"
HSUMS = f"{B}/fd/retention-20261110/hpss-20261111/manifests/SHA256SUMS.shared_inputs"
HPSS = "/home/j/josephrb/mnv-5d-stage0-inputs-20261023/stage0-inputs.tar"
DATA = "/pscratch/sd/j/josephrb/s5p-20260926/runs/s2/num/data/"
OFIN = "/pscratch/sd/j/josephrb/MINERvA-OmniFold/nd-unfolding/of_inputs_5d.npz"
BKG = "/pscratch/sd/j/josephrb/s5c-20260924/runs/p2/bkg_dump.npz"
A3_DIR = "/pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/data/"
DEST_TOP = "/pscratch/sd/j/josephrb/ensemble-stage0fetch-20261212"
QUOTA_FACTOR = 1.5
# ONE SUMS block for both runs: check_login_pins refuses a path pinned twice in one login (two blocks did, 2026-12-12)
BOUND = ("stage_tape.py", "sbatch_tapestage.sh", "tables/stage.json", "tables/stage2.json", "tables/stage3.json",
         "tables/stage3h.json", "tables/stage4.json")
# run 2
RPD_TSV = f"{B}/ensemble-20261207/setA-completeness-20261212/rebuild/fetch-group-c-rpd.tsv"
RPD_TSV_SHA = "bec325c8b088f66e992dede2d2e14803824223f0681b84d34da7e0a8c5a35d53"   # ibu-chi's TSV, 2026-12-12
RPD_SUMS = f"{B}/fd/retention-20261110/hpss-20261111/manifests/SHA256SUMS.rpd_dumps"
RPD_HTARLOG = f"{B}/fd/retention-20261110/hpss-20261111/cluster/logs/htar-rpd_dumps.log.txt"
RB_SUMS = "docs/orchestration/state/oi160-reproduction-20261029/stored.sha256"
RB_DECL = "docs/orchestration/state/oi160-reproduction-20261029/DECLARATION.md"
RPD_DIR = "/pscratch/sd/j/josephrb/fd-rpd-20261103/"
RB_DIR = "/pscratch/sd/j/josephrb/MINERvA-OmniFold/nd-unfolding/boot_nd_5d/"
DEST_TOP2 = "/pscratch/sd/j/josephrb/ensemble-stage0fetch2r-20261213"   # D01 (2026-12-13): renamed from ...2-20261212
G5_BUILD = "docs/orchestration/state/s5p/gen5d/gen5d-build.json"
G5_SUMS = "docs/orchestration/state/s5p/archive/SHA256SUMS-s5p-archive-20261006.txt"
G5_GENS = ("genie_cv", "genie_mec", "gibuu_cv", "nuwro_cv")
G5_FLUX = "gen5d_fluxfix/genie_cv_xsec5d_full.npz"
S5P_DIR = "/pscratch/sd/j/josephrb/s5p-20260926/"
A9_OUT = ("docs/orchestration/state/v2-20261130/eavail139/scoping-order3/hpss/receipts/hpss-20261206d/"
          "hpss-stdout.txt")
A9_TAR = "/home/j/josephrb/mnv-eav139-a9-hpss-20261206/eav139-a9-raw-20261206d.tar"
DEST_TOP3 = "/pscratch/sd/j/josephrb/ensemble-stage0fetch3-20261213"
DEST_TOP3H = "/pscratch/sd/j/josephrb/ensemble-stage0fetch3h-20261213"
# run 4 (the director, 2026-12-21): KI-113 item 5, the 5B period products
CT5B = f"{B}/fd/receipts-ct/5b/run"
INV5B = f"{CT5B}/preserve/INVENTORY.sha256"
PLOG5B = f"{CT5B}/preserve/preserve.log"
TSHA5B = f"{CT5B}/preserve/stage0-inputs.tar.sha256"
CHECK5B = {p: f"{CT5B}/inputs/check_{p}.json" for p in ("PA", "PB", "PC")}
RPD_STAGE0 = f"{B}/fd/receipts-rpd/run/stage0.json"
EAV_INV = "docs/orchestration/state/v2-20261130/eavail139/inventory/run-20261201/inventory.jsonl"
EAV_LINE = 17                                   # the fd-ct-5b-20261030/dumps directory's entries
TAR5B = "/home/j/josephrb/mnv-5d-ct-5b-20261030/stage0-inputs.tar"
FD5B_DIR = "/pscratch/sd/j/josephrb/fd-ct-5b-20261030/"
BOOT0 = {"PA": 1000, "PB": 2000, "PC": 3000}    # each period's ten boots are BOOT0+1 .. BOOT0+10
DEST_TOP4 = "/pscratch/sd/j/josephrb/ensemble-stage0fetch4-20261221"
RECORDS4 = (INV5B, PLOG5B, TSHA5B, *CHECK5B.values(), RPD_STAGE0, EAV_INV)


def text(rel):
    return (REPO / rel).read_bytes().decode()


def one(found, what):
    if len(found) != 1:
        raise SystemExit(f"make_tapestage: {what}: {len(found)} matches, not 1")
    return found[0]


def selected(path):
    """The 53 rows: set A's data_b<b>_j<100+b>.npz (b = 1..50), the central data_b-_j-.npz, of_inputs_5d.npz,
    bkg_dump.npz."""
    if path in (OFIN, BKG, DATA + "data_b-_j-.npz"):
        return True
    m = re.fullmatch(re.escape(DATA) + r"data_b([1-9][0-9]?)_j([0-9]+)\.npz", path)
    return bool(m) and 1 <= int(m[1]) <= 50 and int(m[2]) == 100 + int(m[1])


def known_bytes():
    """sha256 -> bytes from committed records of the same file: RELEASE-MANIFEST.tsv rows, the pscr fetch record, the
    shared_inputs htar verify lines (path, bytes) joined by path to SHA256SUMS.shared_inputs (sha256, path)."""
    out = {}
    rows = [l.split("\t") for l in text(MANIFEST).splitlines()]
    col = {k: rows[0].index(k) for k in ("sha256", "bytes")}
    for r in rows[1:]:
        out.setdefault(r[col["sha256"]], set()).add(int(r[col["bytes"]]))
    for n, sha_ in re.findall(rf"^FILE {re.escape(OFIN)} bytes=(\d+) sha256=([0-9a-f]{{64}}) ", text(PSCR), re.M):
        out.setdefault(sha_, set()).add(int(n))
    hsha = {p: s for s, p in re.findall(r"^([0-9a-f]{64})  (/\S+)$", text(HSUMS), re.M)}
    for rel, n in re.findall(r"^HTAR: v (pscratch/\S+), (\d+) bytes, ", text(HTARLOG), re.M):
        if "/" + rel in hsha:
            out.setdefault(hsha["/" + rel], set()).add(int(n))
    return out


def s0_group():
    inv = [l.split("  ", 1) for l in text(INV).splitlines()]
    if len(inv) != 425 or not all(len(r) == 2 for r in inv):
        raise SystemExit("make_tapestage: INVENTORY.sha256 is not 425 '<sha256>  <path>' rows")
    sizes = known_bytes()
    members = []
    for n, (sha_, path) in enumerate(inv, 1):
        if not selected(path):
            continue
        b = sizes.get(sha_, set())
        if len(b) > 1:
            raise SystemExit(f"make_tapestage: {sha_} has more than one recorded size {sorted(b)}")
        members.append({"member": path.lstrip("/"), "dest": f"s0/{path.rsplit('/', 1)[1]}", "sha256": sha_,
                        "bytes": b.pop() if b else None, "pin": f"{INV}:{n}"})
    if len(members) != 53:
        raise SystemExit(f"make_tapestage: {len(members)} INVENTORY rows selected, not 53")
    log = text(PLOG)
    sha_, nbytes = one(re.findall(r"^\[P\] \S+ tar ([0-9a-f]{64})  /pscratch/\S+/stage0-inputs\.tar bytes=(\d+)$", log,
                                  re.M), "the stage0 tar line in preserve.log")
    md5 = one(re.findall(rf"^([0-9a-f]{{32}}) \(md5\) {re.escape(HPSS)}$", log, re.M), "the stage0 md5")
    src = {"hpss": HPSS, "bytes": int(nbytes), "md5": md5, "sha256": sha_, "pscratch_copy": None, "records": [PLOG]}
    return {"source": src, "members": members}


def a3_group():
    inputs = json.loads(text(A3))["inputs"]
    members = []
    for path in sorted(inputs, key=lambda p: (p.count("/"), p)):
        rec = inputs[path]
        if not path.startswith(A3_DIR):
            raise SystemExit(f"make_tapestage: {path} is not under {A3_DIR}")
        members.append({"member": path, "dest": "a3/" + path[len(A3_DIR):], "sha256": rec["sha256"],
                        "bytes": rec["bytes"], "pin": f"{A3}:inputs"})
    if len(members) != 103:
        raise SystemExit(f"make_tapestage: {len(members)} a3 inputs, not 103")
    return {"source": {"kind": "pscratch-files", "records": [A3]}, "members": members}


def stager_budget():
    """The stager's UNPINNED_BUDGET, read from its source: exactly one top-level assignment of an integer literal."""
    tree = ast.parse((HERE / "stage_tape.py").read_text())
    found = [n.value for n in tree.body if isinstance(n, ast.Assign)
             and [getattr(t, "id", None) for t in n.targets] == ["UNPINNED_BUDGET"]]
    try:
        value = ast.literal_eval(one(found, "UNPINNED_BUDGET in stage_tape.py"))
    except ValueError:
        value = None
    if not (isinstance(value, int) and not isinstance(value, bool) and value > 0):
        raise SystemExit("make_tapestage: UNPINNED_BUDGET is not a positive integer literal")
    return value


def rpd_group():
    raw = (REPO / RPD_TSV).read_bytes()
    if sha(raw) != RPD_TSV_SHA:
        raise SystemExit(f"make_tapestage: {RPD_TSV} is {sha(raw)}, not ibu-chi's {RPD_TSV_SHA}")
    rows = [l.split("\t") for l in raw.decode().splitlines()]
    if rows[0] != ["kind", "sha256_pin", "path"] or not all(len(r) == 3 for r in rows):
        raise SystemExit(f"make_tapestage: {RPD_TSV} is not kind/sha256_pin/path rows")
    sums = {p: s for s, p in re.findall(r"^([0-9a-f]{64})  (/\S+)$", text(RPD_SUMS), re.M)}
    sizes = {"/" + p: int(n) for p, n in re.findall(r"^HTAR: v (pscratch/\S+), (\d+) bytes, ", text(RPD_HTARLOG), re.M)}
    members = []
    for n, (kind, pin, path) in enumerate(rows[1:], 2):
        if not path.startswith(RPD_DIR):
            raise SystemExit(f"make_tapestage: {path} is not under {RPD_DIR}")
        if kind == "input":
            if pin != sums.get(path) or path not in sizes:
                raise SystemExit(f"make_tapestage: {path}: the TSV pin is not SHA256SUMS.rpd_dumps' row, or no size")
            sha_, nbytes, rec = pin, sizes[path], f"{RPD_TSV}:{n}; {RPD_SUMS}; {RPD_HTARLOG}"
        elif kind in ("unfold", "truth") and pin == "-":
            sha_, nbytes, rec = None, None, f"{RPD_TSV}:{n} (unpinned)"
        else:
            raise SystemExit(f"make_tapestage: {RPD_TSV}:{n}: kind {kind!r} with pin {pin!r}")
        members.append({"member": path, "dest": "rpd/" + path[len(RPD_DIR):], "sha256": sha_, "bytes": nbytes,
                        "pin": rec})
    kinds = [r[0] for r in rows[1:]]
    if (len(members), kinds.count("input"), kinds.count("unfold"), kinds.count("truth")) != (396, 12, 372, 12):
        raise SystemExit(f"make_tapestage: {RPD_TSV} is not 12 input + 372 unfold + 12 truth rows")
    return {"source": {"kind": "pscratch-files", "records": [RPD_TSV, RPD_SUMS, RPD_HTARLOG]}, "members": members}


def rb_group():
    sha1 = one(re.findall(r"^([0-9a-f]{64})  boot_nd_5d/res_boot_1\.npz$", text(RB_SUMS), re.M), "res_boot_1 in stored.sha256")
    decl = text(RB_DECL).splitlines()[61]
    m = re.fullmatch(r"\| S_top `boot_nd_5d/res_boot_1\.npz` \| ([0-9,]+) \| .*\| `([0-9a-f]{16})…` \|.*", decl)
    if not m or not sha1.startswith(m[2]):
        raise SystemExit(f"make_tapestage: {RB_DECL}:62 is not res_boot_1's row of this sha256")
    members = []
    for i in range(1, 101):
        pinned = i == 1
        members.append({"member": f"{RB_DIR}res_boot_{i}.npz", "dest": f"rb/res_boot_{i}.npz",
                        "sha256": sha1 if pinned else None, "bytes": int(m[1].replace(",", "")) if pinned else None,
                        "pin": f"{RB_SUMS}:1; {RB_DECL}:62" if pinned else "unpinned"})
    return {"source": {"kind": "pscratch-files", "records": [RB_SUMS, RB_DECL]}, "members": members}


def g5_pins():
    """{path below S5P_DIR: (sha256, record)} for run 3's five files, from their committed records."""
    gens = json.loads(text(G5_BUILD))["generators"]
    pins = {}
    for g in G5_GENS:
        path, digest = gens[g]["npz"], gens[g]["npz_sha256"]
        if path != f"{S5P_DIR}gen5d/{g}_xsec5d.npz" or not re.fullmatch(r"[0-9a-f]{64}", str(digest)):
            raise SystemExit(f"make_tapestage: {G5_BUILD}: generators.{g} is not npz {S5P_DIR}gen5d/{g}_xsec5d.npz "
                             f"with a sha256")
        pins[path[len(S5P_DIR):]] = (digest, f"{G5_BUILD}:generators.{g}.npz_sha256")
    rows = [(n, m[1]) for n, line in enumerate(text(G5_SUMS).splitlines(), 1)
            if (m := re.fullmatch(r"([0-9a-f]{64})  (\S+)", line)) and m[2] == G5_FLUX]
    n, digest = one(rows, f"{G5_FLUX} in {G5_SUMS}")
    pins[G5_FLUX] = (digest, f"{G5_SUMS}:{n}")
    return pins


def g5_group():
    members = [{"member": S5P_DIR + rel, "dest": "g5/" + rel, "sha256": digest, "bytes": None, "pin": rec}
               for rel, (digest, rec) in sorted(g5_pins().items())]
    return {"source": {"kind": "pscratch-files", "records": [G5_BUILD, G5_SUMS]}, "members": members}


def sections(rel):
    """{name: [(line number, line)]} for each "===== <name>" section of a record; the head is section ""."""
    out, cur = {"": []}, ""
    for n, line in enumerate(text(rel).splitlines(), 1):
        if m := re.fullmatch(r"===== (\S+)", line):
            cur = m[1]
            if cur in out:
                raise SystemExit(f"make_tapestage: {rel}: section {cur} twice")
            out[cur] = []
        else:
            out[cur].append((n, line))
    return out


def g5h_group():
    sec = sections(A9_OUT)
    tar_sha = one([m[1] for _, l in sec[""] if (m := re.fullmatch(
        r"\(a\) the read-back stream equals the put stream: ([0-9a-f]{64})", l))], f"the (a) line of {A9_OUT}")
    for s in ("stream.sha256", "back.sha256"):
        if [l for _, l in sec[s] if l.strip()] != [tar_sha]:
            raise SystemExit(f"make_tapestage: {A9_OUT}: {s} is not the (a) line's {tar_sha}")
    name = A9_TAR.rsplit("/", 1)[1]
    nbytes = int(one([m[1] for _, l in sec["hsi-ls-after.txt"] if (m := re.fullmatch(
        rf"-\S+\s+\d+\s+\S+\s+\S+\s+(\d+)\s.*\s{re.escape(name)}", l))], f"{name} in hsi-ls-after.txt"))
    rows = {}
    for n, line in sec["pinned.sha256"]:
        if m := re.fullmatch(r"([0-9a-f]{64})  (\S+)", line):
            rows.setdefault(m[2], []).append((n, m[1]))
    members = []
    for rel, (digest, rec) in sorted(g5_pins().items()):
        n, got = one(rows.get("s5p-20260926/" + rel, []), f"s5p-20260926/{rel} in {A9_OUT}'s pinned.sha256")
        if got != digest:
            raise SystemExit(f"make_tapestage: {A9_OUT}:{n}: s5p-20260926/{rel} is {got}, not its run-3 pin {digest}")
        members.append({"member": "s5p-20260926/" + rel, "dest": "g5h/" + rel, "sha256": digest, "bytes": None,
                        "pin": f"{A9_OUT}:{n}; {rec}"})
    return {"source": {"hpss": A9_TAR, "bytes": nbytes, "md5": None, "sha256": tar_sha, "pscratch_copy": None,
                       "records": [A9_OUT]}, "members": members}


def e5b_selected(path):
    """Run 4's 36 rows: unf/<P>/5b_<P>_b{-,<boot>}_j-.npz (boot BOOT0[P]+1 .. +10) and truth/truth_<P>.npz."""
    m = re.fullmatch(re.escape(FD5B_DIR) + r"(unf/(P[ABC])/5b_(P[ABC])_b(-|[0-9]{4})_j-\.npz|truth/truth_(P[ABC])\.npz)",
                     path)
    if not m:
        return False
    if m[5]:
        return m[5] in BOOT0
    return m[2] == m[3] and m[2] in BOOT0 and (m[4] == "-" or 1 <= int(m[4]) - BOOT0[m[2]] <= 10)


def eav_dumps():
    """{name: (sha256, size)} of the fd-ct-5b-20261030/dumps entries, the eavail139 inventory's line EAV_LINE."""
    rec = json.loads(text(EAV_INV).splitlines()[EAV_LINE - 1])
    if rec.get("path") != FD5B_DIR + "dumps" or rec.get("kind") != "dir":
        raise SystemExit(f"make_tapestage: {EAV_INV}:{EAV_LINE} is not the {FD5B_DIR}dumps directory")
    out = {}
    for name, e in rec["entries"].items():
        if e.get("stat", {}).get("type") == "file" and positive_int(e["stat"].get("size")) \
                and re.fullmatch(r"[0-9a-f]{64}", str(e.get("sha256"))):
            out[name] = (e["sha256"], e["stat"]["size"])
    return out


def positive_int(n):
    return isinstance(n, int) and not isinstance(n, bool) and n > 0


def e5b_group():
    inv = [l.split("  ", 1) for l in text(INV5B).splitlines()]
    if len(inv) != 51 or not all(len(r) == 2 and re.fullmatch(r"[0-9a-f]{64}", r[0]) for r in inv):
        raise SystemExit(f"make_tapestage: {INV5B} is not 51 '<sha256>  <path>' rows")
    rpd = {k[len("5b/"):]: v for k, v in json.loads(text(RPD_STAGE0))["inputs_sha256"].items() if k.startswith("5b/")}
    truth = {}
    for p, rel in CHECK5B.items():
        path, digest = json.loads(text(rel))["files"]["truth"]
        truth[path] = (digest, f"{rel}:files.truth")
    members, crossed = [], 0
    for n, (sha_, path) in enumerate(inv, 1):
        if not e5b_selected(path):
            continue
        rel = path[len(FD5B_DIR):]
        pin = [f"{INV5B}:{n}"]
        if rel in rpd:
            if rpd[rel] != sha_:
                raise SystemExit(f"make_tapestage: {RPD_STAGE0}: 5b/{rel} is {rpd[rel]}, not {INV5B}:{n}'s {sha_}")
            pin.append(f"{RPD_STAGE0}:inputs_sha256.5b/{rel}")
            crossed += 1
        if path in truth:
            if truth[path][0] != sha_:
                raise SystemExit(f"make_tapestage: {truth[path][1]} is {truth[path][0]}, not {INV5B}:{n}'s {sha_}")
            pin.append(truth[path][1])
        members.append({"member": path.lstrip("/"), "dest": "e5b/" + rel, "sha256": sha_, "bytes": None,
                        "pin": "; ".join(pin)})
    if (len(members), crossed, len(rpd)) != (36, 25, 25) or len(truth) != 3:
        raise SystemExit(f"make_tapestage: {len(members)} 5B INVENTORY rows selected and {crossed} of {len(rpd)} RPD "
                         f"stage0.json 5b pins crossed, not 36 and 25 of 25")
    log = text(PLOG5B)
    tar_sha, nbytes = one(re.findall(r"^\[P\] \S+ tar ([0-9a-f]{64})  (/pscratch/\S+/stage0-inputs\.tar) bytes=(\d+)$",
                                     log, re.M), "the 5B tar line in preserve.log")[::2]
    side = text(TSHA5B).split()
    put = one(re.findall(rf"^put  '/pscratch/\S+/stage0-inputs\.tar' : '{re.escape(TAR5B)}' \( (\d+) bytes,", log, re.M),
              "the 5B tar's put line")
    if side[0] != tar_sha or put != nbytes:
        raise SystemExit(f"make_tapestage: {TSHA5B} or the put line disagrees with preserve.log's tar line {tar_sha}")
    md5 = one(re.findall(rf"^([0-9a-f]{{32}}) \(md5\) {re.escape(TAR5B)}$", log, re.M), "the 5B tar's md5")
    dumps, rows = eav_dumps(), {p: (s, n) for n, (s, p) in enumerate(inv, 1)}
    lat_all = 0
    for name in ("lat_ALL.npz", "lat_ALL_bkg.npz"):
        got = rows.get(FD5B_DIR + "dumps/" + name, (None, None))
        if name not in dumps or dumps[name][0] != got[0]:
            raise SystemExit(f"make_tapestage: {EAV_INV}:{EAV_LINE}: {name} is not its {INV5B} row")
        lat_all += dumps[name][1]
    bound = int(nbytes) - lat_all
    if not 0 < bound <= stager_budget():
        raise SystemExit(f"make_tapestage: the 5B tar's other entries ({bound} B at most) do not fit UNPINNED_BUDGET")
    src = {"hpss": TAR5B, "bytes": int(nbytes), "md5": md5, "sha256": tar_sha, "pscratch_copy": None,
           "non_lat_all_bytes_at_most": bound, "records": [PLOG5B, TSHA5B, INV5B, EAV_INV]}
    return {"source": src, "members": members}


def elat_group():
    dumps = eav_dumps()
    members = []
    for p, rel in CHECK5B.items():
        files = json.loads(text(rel))["files"]
        for key, name in (("lat_npz", f"lat_{p}.npz"), ("lat_bkg", f"lat_{p}_bkg.npz")):
            path, digest = files[key]
            if path != f"{FD5B_DIR}dumps/{name}" or not re.fullmatch(r"[0-9a-f]{64}", str(digest)):
                raise SystemExit(f"make_tapestage: {rel}: files.{key} is not {FD5B_DIR}dumps/{name} with a sha256")
            if dumps.get(name, (None,))[0] != digest:
                raise SystemExit(f"make_tapestage: {EAV_INV}:{EAV_LINE}: {name} is not {rel}'s files.{key} {digest}")
            members.append({"member": path, "dest": "elat/dumps/" + name, "sha256": digest, "bytes": dumps[name][1],
                            "pin": f"{rel}:files.{key}[1]; {EAV_INV}:{EAV_LINE}:entries.{name}.stat.size"})
    return {"source": {"kind": "pscratch-files", "records": [*CHECK5B.values(), EAV_INV]}, "members": members}


def table4_bytes():
    t = {"schema": "stage0fetch-run4/1", "dest_top": DEST_TOP4, "quota_factor": QUOTA_FACTOR,
         "unpinned_budget": stager_budget(), "groups": {"e5b": e5b_group(), "elat": elat_group()}}
    return (json.dumps(t, indent=1, sort_keys=True) + "\n").encode()


def table3_bytes(fallback=False):
    t = {"schema": "stage0fetch-run3h/1" if fallback else "stage0fetch-run3/1",
         "dest_top": DEST_TOP3H if fallback else DEST_TOP3, "quota_factor": QUOTA_FACTOR,
         "unpinned_budget": stager_budget(), "groups": {"g5h": g5h_group()} if fallback else {"g5": g5_group()}}
    return (json.dumps(t, indent=1, sort_keys=True) + "\n").encode()


def table2_bytes():
    t = {"schema": "stage0fetch-run2/1", "dest_top": DEST_TOP2, "quota_factor": QUOTA_FACTOR,
         "unpinned_budget": stager_budget(), "groups": {"rpd": rpd_group(), "rb": rb_group()}}
    return (json.dumps(t, indent=1, sort_keys=True) + "\n").encode()


def need_kib2(table):
    pinned = sum(m["bytes"] for g in table["groups"].values() for m in g["members"] if m["sha256"] and m["bytes"])
    return math.ceil(QUOTA_FACTOR * (pinned + table["unpinned_budget"]) / 1024)


def table_bytes():
    t = {"schema": "stage0fetch/1", "dest_top": DEST_TOP, "quota_factor": QUOTA_FACTOR,
         "groups": {"s0": s0_group(), "a3": a3_group()}}
    return (json.dumps(t, indent=1, sort_keys=True) + "\n").encode()


def sha(data):
    return hashlib.sha256(data).hexdigest()


def need_kib(table):
    a3 = sum(m["bytes"] for m in table["groups"]["a3"]["members"])
    return math.ceil(QUOTA_FACTOR * (table["groups"]["s0"]["source"]["bytes"] + a3) / 1024)


def fill(path, begin, end, body):
    src = path.read_bytes().decode()
    pat = re.compile(rf"(?ms)^{re.escape(begin)}\n.*?^{re.escape(end)}$")
    if len(pat.findall(src)) != 1:
        raise SystemExit(f"make_tapestage: {path.name} has not exactly one {begin!r} block")
    return pat.sub(lambda _: f"{begin}\n{body}{end}", src)


def generate():
    """Returns {relative path: new text} for every generated file."""
    tb, tb2, tb3, tb3h = table_bytes(), table2_bytes(), table3_bytes(), table3_bytes(fallback=True)
    table, table2, table3, table3h = json.loads(tb), json.loads(tb2), json.loads(tb3), json.loads(tb3h)
    tb4 = table4_bytes()                          # run 4
    table4 = json.loads(tb4)
    tabs = {"tables/stage.json": tb, "tables/stage2.json": tb2, "tables/stage3.json": tb3, "tables/stage3h.json": tb3h,
            "tables/stage4.json": tb4}
    out = {rel: data.decode() for rel, data in tabs.items()}

    def bound(rels):
        return "".join(f"{sha(tabs[rel] if rel in tabs else (HERE / rel).read_bytes())}  {PKG}/{rel}\n" for rel in rels)

    body = (f'TABLE="{PKG}/tables/stage.json:{sha(tb)}"\n'
            f'TABLE2="{PKG}/tables/stage2.json:{sha(tb2)}"\n'
            f'TABLE3="{PKG}/tables/stage3.json:{sha(tb3)}"\n'
            f'TABLE3H="{PKG}/tables/stage3h.json:{sha(tb3h)}"\n'
            f'TABLE4="{PKG}/tables/stage4.json:{sha(tb4)}"\n'
            f"NEED_KIB_SUBMIT={need_kib(table)}\n"
            f"NEED_KIB_SUBMIT2={need_kib2(table2)}\n"
            f"NEED_KIB_SUBMIT3={need_kib2(table3)}\n"
            f"NEED_KIB_SUBMIT3H={need_kib2(table3h)}\n"
            f"NEED_KIB_SUBMIT4={need_kib2(table4)}\n"
            "write_bound() {\ncat > \"$1\" <<'SUMS'\n" + bound(BOUND) + "SUMS\n}\n")
    login = fill(HERE / "login_tapestage.sh", "# --- PINS (written by make_tapestage.py; its --check fails on any drift)",
                 "# --- end PINS", body)
    out["login_tapestage.sh"] = login
    def pin_rows(t):   # read 7: "<sha256>  <dest>" per member of the run-3 table's one group
        return "".join(f"{m['sha256']}  {m['dest']}\n" for g in t["groups"].values() for m in g["members"]).rstrip("\n")
    send = fill(HERE / "send_stage0.sh", "# --- PINS (written by make_tapestage.py; its --check fails on any drift)",
                "# --- end PINS",
                f"PINS3='{pin_rows(table3)}'\nPINS3H='{pin_rows(table3h)}'\nPINS4='{pin_rows(table4)}'\n")
    out["send_stage0.sh"] = send
    pins = (f"SL_SHA={sha(login.encode())}\n"
            f"SF_SHA={sha((HERE / 'fetch_tapestage.sh').read_bytes())}\n"
            f"SS_SHA={sha(send.encode())}\n"
            f"SR_SHA={sha((HERE / 'recv_stage0.py').read_bytes())}\n"
            f'TABLE_SPEC="{PKG}/tables/stage.json:{sha(tb)}"\n'
            f'TABLE_SPEC2="{PKG}/tables/stage2.json:{sha(tb2)}"\n'
            f'TABLE_SPEC3="{PKG}/tables/stage3.json:{sha(tb3)}"\n'
            f'TABLE_SPEC3H="{PKG}/tables/stage3h.json:{sha(tb3h)}"\n'
            f'TABLE_SPEC4="{PKG}/tables/stage4.json:{sha(tb4)}"\n')
    out["connect_tapestage.sh"] = render_power.apply(fill(
        HERE / "connect_tapestage.sh",
        "# --- PINS (written by make_tapestage.py; its --check fails on any drift)",
        "# --- end PINS", pins))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(allow_abbrev=False)
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args(argv)
    out = generate()
    drift = [rel for rel, new in out.items() if not (HERE / rel).exists() or (HERE / rel).read_bytes() != new.encode()]
    if a.check:
        for rel in drift:
            print(f"DRIFT {PKG}/{rel}")
        print("make_tapestage --check: " + ("FAIL" if drift else "OK"))
        return 1 if drift else 0
    for rel in drift:
        (HERE / rel).parent.mkdir(parents=True, exist_ok=True)
        (HERE / rel).write_bytes(out[rel].encode())
        print(f"wrote {PKG}/{rel}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
