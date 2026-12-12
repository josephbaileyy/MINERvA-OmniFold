"""The LL5D pilot part's generator (ens-build, 2026-12-10; DESIGN.md is the spec and its rulings).

Every file this package derives is written here, from committed sources, by exact substitutions whose counts are
asserted (pilot-c's ``make_pilot_c.py`` precedent). The substitution lists ARE the allowlist of change classes: the
test re-derives each file and refuses any other byte. Nothing below types a digest or a member name that a committed
file already states; each one is parsed from its source and the source is named.

STEP 1. Three outputs are REGENERATED, never committed, exactly as the LL5D launch package treats its
class table (its README, "The class table is regenerated, not committed"): they name member products by file name,
which the receipt-artifact gate reads as bare citations of missing files, and the toy's ``--items`` token, which
test_ll5d Seeds refuses in a tracked file. Only their sha256 is committed (``tables/SHA256SUMS``); the login
regenerates them with ``--out`` and refuses other bytes. The generator is deterministic.


* ``tables/central/argv.json``: the data central's producer argv. It is pilot-20261208's m1-float32 argv.json with
  ONE substitution, ``--pairs=1:101`` -> ``--pairs=-:-``. That is ``s2-num-tasks.tsv:2``'s task ``n1_data_ctrl``
  pair ``-:-`` (``data_b-_j-``), moved onto the staged inputs exactly as m1 was moved from line 6. The re-derivation
  from the TSV line is the test's.
* ``tables/endpoints.json``: §8 run 3's ten endpoint side files. Each path and sha256 is parsed from the committed
  final fetch (``lateral-redump-20261209/run3-fetch-20261210T204139Z/s.out``) with its line number. The job reads
  them IN PLACE and refuses on a mismatch (the director, ruling 1).
* ``tables/pilot-part-members.json``: the four attempts, the three ll5d_b rows in wave 1 and the data central in wave 2
  (``atime_order``). The first three are rows of the LL5D class
  table (``make_launch_tables.build`` at the login's pinned COMMIT and PRODUCER, checked against
  ``ll5d-launch-20261209/tables/SHA256SUMS``). Their commands come from ``run_ll5d_launch.step_cmd``, the production
  builder. pilot-c's table step and fence are carried unchanged.
  - member 8: the toy row named at ENSEMBLE-DECLARATION.md §6, row 8;
  - member 9: ``ll5d_ar23_central_T`` (§6 row 9);
  - the clipmean extra ``ll5d_ar23_clipmean_all`` (LR, 2026-12-10), unnamed in the launch gate;
  - the data central, from pilot-c's m1-float32 row (stage --input-root pairs included) with the central's argv and
    its tape reference (``RELEASE-MANIFEST.tsv:52``), unnamed in the launch gate.
* ``tables/s7-inputs.json``: S7's one tape input, S1's ``s1_assembly.npz``, read only by ``s7_refs.py`` (not a roster
  attempt). Its digest is ``fd_1b_score.S1_NPZ_SHA256``; its member, bytes, tar path, tar size and md5 are parsed from
  the retention-20261110 records (SHA256SUMS, htar, hashcreate, hsi listing). Its ``fence_scope`` names the HPSS path
  and both local paths for cov2d (the director, 2026-12-10).

STEP 2. ``run_pilot_part.py`` (committed): pilot-c's ``run_pilot_c.py`` with DESIGN.md's step-2 change classes
S1-S8, each one substitution in ``run_src()`` with its asserted count. S7 (C-LAT/C-SURR, DESIGN.md "S7") is
``S7_FUNCS`` and its call site; its placeholders (the two bound sha256 from their records, the paths it reads) are
filled by ``s7_fill_pairs()``. The allowlist test re-derives it and refuses any other byte. ``s7_refs.py``
(committed) is the FROZEN ``pilot-20261208/pilot_refs.py`` with one added check: the fetched tar's size and md5
against its archive record, before any member is read.

STEP 3. ``sbatch_part.sh``, ``login_part.sh``, ``fetch_part.sh`` and ``connect_part.sh`` (committed): pilot-c's
generated scripts with substitutions (asserted counts) for the names, the tables regenerated at the login and passed
by absolute PATH:SHA, the driver's three options, and the sealed directory ``<PW>.sealed`` outside PW. The login's
bound heredoc is written from this checkout.

``--check`` writes nothing and exits 1 if a committed file (argv.json, the driver, s7_refs.py, the four scripts,
SHA256SUMS) would change. ``--out DIR`` writes
the three regenerated tables into DIR (refusing existing files) after checking them against SHA256SUMS.

    python3 -I -B make_pilot_part.py [--check | --write | --out DIR]
"""
import argparse
import copy
import hashlib
import importlib.util
import json
import os
import posixpath
import re
import sys
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
ENS = HERE.parent
REPO = HERE.parents[6]
REL = HERE.relative_to(REPO).as_posix()
PILOT, PILOT_C, LAUNCH = ENS / "pilot-20261208", ENS / "pilot-c-20261209", ENS / "ll5d-launch-20261209"
LATREDUMP = ENS / "lateral-redump-20261209"
DECLARATION = ENS / "ENSEMBLE-DECLARATION.md"
RELEASE = HERE.parents[1] / "release-finegrid-20261207/RELEASE-MANIFEST.tsv"
S2_TASKS = REPO / "docs/orchestration/state/s5p/s2-num-tasks.tsv"
FETCH = LATREDUMP / "run3-fetch-20261210T204139Z/s.out"
PW_LAT = "/pscratch/sd/j/josephrb/ensemble-latredump-20261210b"
EXTRA = "ll5d_ar23_clipmean_all"            # LR, 2026-12-10 (DESIGN.md): "all" bounds "minus2" within the tune
CENTRAL = "data_b-_j-"
N_ENDPOINTS = 10
#: S7 (DESIGN.md "S7"): the tape record of S1's assembly, the bound C-LAT module's record, and the inputs it reads
RETENTION = HERE.parents[1] / "fd/retention-20261110/hpss-20261111"
S1_GROUP = "s1_cmodel_cresp_tables"
LAT_README = ENS / "ll5d-lat-20261210/README.md"
S7_DEST, S7_WORK = "refs-s7", "refs-s7-tar"
S7_PATHS = {"X01": "docs/orchestration/state/2d-closeout/c04-repair/products/minos_rescaled.npz",
            "LAT_DIR": "docs/orchestration/state/measurement-paper/5d-community-20261024/s1/readout/s1_assembly",
            "LAT_SF1": "docs/orchestration/state/2d-closeout/stageF/methods/sf1/manifest/inputs-sha256.txt",
            "LAT_SF1_DIR": "/pscratch/sd/j/josephrb/s5p-20260926/runs/s3/latunf"}


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def sha(b):
    return hashlib.sha256(b).hexdigest()


def subst(src, pairs, name):
    for old, new, count in pairs:
        n = src.count(old)
        if n != count:
            raise SystemExit(f"REFUSED: {name}: {old!r} occurs {n} times, not {count}")
        src = src.replace(old, new)
    return src


def dump(doc):
    return (json.dumps(doc, indent=1, sort_keys=True) + "\n").encode()


def login_pins():
    """COMMIT and PRODUCER as the LL5D launch login pins them (ll5d_login.sh), never typed here."""
    text = (LAUNCH / "ll5d_login.sh").read_text()
    out = {}
    for key in ("COMMIT", "PRODUCER"):
        found = re.findall(rf"^{key}=([0-9a-f]{{40}})\s", text, re.M)
        if len(found) != 1:
            raise SystemExit(f"REFUSED: ll5d_login.sh pins {key} {len(found)} times, not once")
        out[key] = found[0]
    return out


def class_table():
    """The LL5D class table, built in process by the launch package's own generator and checked against its
    committed SHA256SUMS (the bytes ``make_launch_tables.main`` writes)."""
    mlt = load("make_launch_tables", LAUNCH / "make_launch_tables.py")
    pins = login_pins()
    table, _manifest = mlt.build(REPO, pins["COMMIT"], pins["PRODUCER"])
    raw = (json.dumps(table, indent=1, sort_keys=True) + "\n").encode()
    sums = dict(reversed(line.split()) for line in (LAUNCH / "tables/SHA256SUMS").read_text().splitlines() if line)
    if sums.get("ll5d-launch.json") != sha(raw):
        raise SystemExit(f"REFUSED: the regenerated class table is {sha(raw)}, not SHA256SUMS' "
                         f"{sums.get('ll5d-launch.json')}")
    return table, sha(raw), pins


def declared_member(n):
    """The member name of ENSEMBLE §6's row n, parsed from the declaration's roster table."""
    rows = re.findall(rf"^\| {n} \| `ll5d_b` \| `(ll5d_[A-Za-z0-9_]+)` \|", DECLARATION.read_text(), re.M)
    if len(rows) != 1:
        raise SystemExit(f"REFUSED: ENSEMBLE §6 has {len(rows)} ll5d_b rows numbered {n}, not 1")
    return rows[0]


def central_argv():
    src = (PILOT / "tables/attempts/m1-float32/argv.json").read_text()
    return subst(src, [('"--pairs=1:101"', '"--pairs=-:-"', 1)], "m1-float32/argv.json").encode()


def central_reference():
    """RELEASE-MANIFEST.tsv's central row (line 52): its sha256, bytes and tape location."""
    lines = RELEASE.read_text().splitlines()
    head = lines[0].split("\t")
    row = dict(zip(head, lines[51].split("\t")))
    if row.get("file_name") != f"{CENTRAL}.npz" or row.get("set") != "central":
        raise SystemExit(f"REFUSED: RELEASE-MANIFEST.tsv:52 is not the central {CENTRAL}.npz row")
    tar, sep, member = row["location"].removeprefix("hpss:").partition("#")
    if not sep or not tar.endswith(".tar"):
        raise SystemExit(f"REFUSED: RELEASE-MANIFEST.tsv:52's location {row['location']!r} is not tar#member")
    return {"bytes": int(row["bytes"]), "hpss_tar": tar, "member": member, "sha256": row["sha256"]}


def endpoints():
    """§8 run 3's ten main side files, each with its sha256 and line in the committed final fetch."""
    pat = re.compile(rf"^([0-9a-f]{{64}})  ({re.escape(PW_LAT)}/main/([A-Za-z_]+_[01])/product/ensemble-union/"
                     r"lat_\3_b-_j-\.union\.npz)$")
    rows = []
    for i, line in enumerate(FETCH.read_text().splitlines(), 1):
        m = pat.match(line)
        if m:
            rows.append({"endpoint": m.group(3), "path": m.group(2), "sha256": m.group(1), "line": i})
    if len(rows) != N_ENDPOINTS or len({r["endpoint"] for r in rows}) != N_ENDPOINTS:
        raise SystemExit(f"REFUSED: the fetch lists {len(rows)} main side files, not {N_ENDPOINTS} distinct")
    return {"schema": "ensemble-ll5d-pilot-part-endpoints/1",
            "source": {"path": FETCH.relative_to(REPO).as_posix(), "sha256": sha(FETCH.read_bytes())},
            "note": f"GENERATED by {REL}/make_pilot_part.py: §8 run 3's main side files, read IN PLACE by the job; "
                    "each read re-hashes and refuses a mismatch (the director, 2026-12-10).",
            "endpoints": sorted(rows, key=lambda r: r["endpoint"])}


def one(found, what):
    if len(found) != 1:
        raise SystemExit(f"REFUSED: {what}: {len(found)} matches, not 1")
    return found[0]


def s7_reference():
    """S1's assembly on tape, every field parsed from its committed record: the digest is fd_1b_score.S1_NPZ_SHA256;
    the member is the line of the group's SHA256SUMS with that digest; its bytes are htar's verify line; the tar's
    HPSS path and md5 are the hashcreate log's, its size the post-archive hsi listing's (the director, 2026-12-10:
    the tar is checked against size and md5 before anything is extracted)."""
    want = one(re.findall(r'^S1_NPZ_SHA256 = "([0-9a-f]{64})"$', (REPO / "nd-unfolding/fd_1b_score.py").read_text(), re.M),
               "fd_1b_score.S1_NPZ_SHA256")
    logs = RETENTION / "cluster/logs"
    sums = RETENTION / f"manifests/SHA256SUMS.{S1_GROUP}"
    path = one([p.strip() for d, p in (ln.split(None, 1) for ln in sums.read_text().splitlines() if ln.strip())
                if d == want], f"{sums.name}: S1's digest")
    if not path.startswith("/"):
        raise SystemExit(f"REFUSED: {sums.name} lists {path!r}, not an absolute path")
    member = path.lstrip("/")
    md5, tar = one(re.findall(rf"^([0-9a-f]{{32}}) \(md5\) (/home/\S+/{S1_GROUP}\.tar)$",
                              (logs / f"hashcreate-{S1_GROUP}.log.txt").read_text(), re.M), "the hashcreate log")
    tar_bytes = one(re.findall(rf"^\S+\s+\d+\s+\S+\s+\S+\s+(\d+)\s.*\s{S1_GROUP}\.tar$",
                               (logs / "hsi-ls-after.txt").read_text(), re.M), "hsi-ls-after.txt")
    nbytes = one(re.findall(rf"^HTAR: v {re.escape(member)}, (\d+) bytes",
                            (logs / f"htar-{S1_GROUP}.log.txt").read_text(), re.M), "the htar log")
    return {"hpss_tar": tar, "member": member, "sha256": want, "bytes": int(nbytes), "tar_bytes": int(tar_bytes),
            "tar_md5": md5}


def s7_table():
    ref = s7_reference()
    return {"schema": "ensemble-ll5d-pilot-part-s7-inputs/1",
            "attempts": [{"attempt": "s7-s1-assembly", "reference_tape": ref}],
            "fence_scope": [f"hpss:{ref['hpss_tar']}", f"<PW>/{S7_WORK}/0.tar", f"<PW>/{S7_DEST}/{ref['member']}"],
            "note": f"GENERATED by {REL}/make_pilot_part.py: S7's one tape input, S1's assembly, read by s7_refs.py "
                    "only (not a roster attempt). fence_scope lists the HPSS path and both local paths, for cov2d's "
                    "check against the 36 protected paths (the director, 2026-12-10)."}


def s7_pins():
    """The two bound files' sha256, from their committed records: ens_ll5d_lat.py from ll5d-lat-20261210/README.md's
    file table (the director's binding), v2_f2d_grade.py from DESIGN.md's grader pin (tier3-design)."""
    lat = one(re.findall(r"^\| `nd-unfolding/ensemble/ens_ll5d_lat.py` \| `([0-9a-f]{64})` \|$", LAT_README.read_text(),
                         re.M), "ll5d-lat README: ens_ll5d_lat.py")
    grader = one(re.findall(r"`7722f0848e8c3a263ed7b23a673b705fce3d28ba`, file sha256 `([0-9a-f]{64})`",
                            (HERE / "DESIGN.md").read_text()), "DESIGN.md: the grader pin")
    for rel, want in (("nd-unfolding/ensemble/ens_ll5d_lat.py", lat), ("nd-unfolding/v2_f2d_grade.py", grader)):
        if sha((REPO / rel).read_bytes()) != want:
            raise SystemExit(f"REFUSED: {rel} in this checkout is not the bound {want}")
    return {"LAT_SHA256": lat, "GRADER_SHA256": grader}


def ll5d_rows(table, rll):
    by_name = {m["name"]: m for m in table["members"]}
    picks = [(8, declared_member(8)), (9, declared_member(9)), ("clipmean-extra", EXTRA)]
    rows = []
    for member, name in picks:
        m = by_name.get(name)
        if m is None or m["set"] != "rerun":
            raise SystemExit(f"REFUSED: {name} is not a rerun-set row of the class table")
        row = rll.attempt(m)
        row.update({
            "member": member, "wave": 1, "product": m["product"], "producer_commit": table["producer_commit"],
            "reference_tape": m["reference_tape"], "make_out": True, "threads": table["world"]["threads"],
            "cmd": rll.step_cmd(table, Path("{W}"), Path("{PROD}"), Path("{REF}"), m, "{OUT}", None),
            "deferred": None, "gate": None, "dtype": None, "inputs_sha256": {}, "reads": {},
            "note": f"the LL5D class table's rerun row {name}; cmd by run_ll5d_launch.step_cmd (production's)."})
        rows.append(row)
    return rows


def central_row(argv_rel, argv_sha, ref):
    pc = json.loads((PILOT_C / "tables/pilot-members.json").read_text())
    m1 = [a for a in pc["attempts"] if a["attempt"] == "m1-float32"]
    if len(m1) != 1:
        raise SystemExit("REFUSED: pilot-c's pilot-members.json has no single m1-float32 row")
    old_argv = "{W}/" + (PILOT / "tables/attempts/m1-float32/argv.json").relative_to(REPO).as_posix()
    old_ref = "{W}/" + m1[0]["reference"]
    text = subst(json.dumps(m1[0], sort_keys=True), [
        (json.dumps(old_argv), json.dumps("{W}/" + argv_rel), 1),
        (json.dumps(old_ref), json.dumps("{REF}/" + ref["member"]), 1),
        (json.dumps(m1[0]["reference_sha256"]), json.dumps(ref["sha256"]), 2),   # the cmd's and the field
        ('"--pairs=1:101"', '"--pairs=-:-"', 1),                                 # producer_argv
        # ensemble_data.allowed_roots admits out-root, the wrapper, the producer and each --input-root only, and its
        # guard confines plain reads to them: the staged tape copy under {REF} is a root of its own (smoke 62995317,
        # data-central rc 8 = RC_STOP before create_out; the director's fix (a), 2026-12-11).
        ('"--input-root", "/pscratch/sd/j/josephrb/ensemble-stage-20261208/inputs-flux"',
         '"--input-root", "/pscratch/sd/j/josephrb/ensemble-stage-20261208/inputs-flux", "--input-root", "{REF}"', 1),
    ], "pilot-c m1-float32 row")
    row = json.loads(text)
    # Wave 2, after every ll5d_b member: its plain reads of the shared stage inputs moved their atime under the
    # members' guards when it shared wave 1 (re-smoke 2, main 63020952; the director's ruling, 2026-12-11).
    row.update({"attempt": "data-central", "member": "data-central", "name": CENTRAL, "wave": 2,
                "reference": "{REF}/" + ref["member"], "reference_tape": ref,
                "inputs_sha256": {argv_rel: argv_sha},
                "note": "the 135 data central, C-BIND against its tape copy (RELEASE-MANIFEST.tsv:52; ENSEMBLE §6). "
                        "pilot-c's m1-float32 row with the central's argv (tables/central/argv.json) and reference."})
    return row


def staged_paths(att, root):
    """Every path under the staging root that an attempt names: each absolute token of its cmd and of its
    producer_argv (the writer's argv behind --argv-json), a --flag=PATH's value included, and each key of its recorded
    reads, spelled by posixpath.normpath (a `..`, `.` or `//` spelling, a trailing slash) with its leading slashes
    collapsed to one (normpath keeps exactly two; read 13 F1). A directory stands for
    everything under it (an --input-root admits its whole tree to the reader). Not seen (read 12 D1; none occurs in
    these tables): a symlink into the stage, a relative path or a placeholder that resolves into it, a path inside
    another token form (-I/path, a comma list)."""
    toks = [*att["cmd"], *(att.get("producer_argv") or ())]
    keys = [t.split("=", 1)[1] if t.startswith("--") and "=" in t else t for t in toks]
    for field in ("reads", "reads_hashed", "reads_receipted"):
        keys += list(att.get(field) or ())
    root = "/" + posixpath.normpath(root).lstrip("/")
    keys = ["/" + posixpath.normpath(k).lstrip("/") for k in keys if k.startswith("/")]
    return {k for k in keys if k == root or k.startswith(root + "/")}


def shares(p, q):
    return p == q or p.startswith(q + "/") or q.startswith(p + "/")


def writer_flags(cmd):
    return [t.split("=", 1)[1] for t in cmd if t.startswith("--writer=")] + \
        [cmd[i + 1] for i, t in enumerate(cmd[:-1]) if t == "--writer"]


def atime_order(attempts, root, guarded, wrapper):
    """An ll5d_b member's atime guard (ll5d_b.py: inv.atime_check at its end, exit ATIME_RC) is valid only if no plain
    reader touches its inputs while it runs: in re-smoke 2 (main 63020952) the data central's plain reads in the same
    wave moved the atime of two shared stage inputs and failed all three members (the director's ruling and rule L07,
    2026-12-11). run_waves ends every attempt of a wave before the next wave starts, so any other row that shares a
    staged path with an ll5d_b row must be in a strictly later wave. A guarded row that names no staged path is refused:
    the check would hold vacuously. A row is taken as guarded only if its label says so AND its cmd runs the guarded
    wrapper with no other --writer (read 13 F2: a plain reader relabelled would be exempt). A plain reader OUTSIDE this
    job is the cov2d window rule's, not this check's."""
    for x in attempts:
        if x.get("writer") == guarded and (not any(t.endswith("/" + wrapper) for t in x["cmd"])
                                           or any(w != guarded for w in writer_flags(x["cmd"]))):
            raise SystemExit(f"REFUSED: atime order: {x['attempt']} is labelled {guarded} but its cmd does not run "
                             f"{wrapper} alone")
    rows = [x for x in attempts if x.get("writer") == guarded]
    if not rows:
        raise SystemExit("REFUSED: atime order: the tables have no atime-guarded row")
    for g in rows:
        mine = staged_paths(g, root)
        if not mine:
            raise SystemExit(f"REFUSED: atime order: {g['attempt']} names no path under {root}")
        for x in attempts:
            if x.get("writer") == guarded:
                continue
            both = sorted(p for p in staged_paths(x, root) if any(shares(p, q) for q in mine))
            if both and not x["wave"] > g["wave"]:
                raise SystemExit(f"REFUSED: atime order: {x['attempt']} (wave {x['wave']}) reads {both[0]}, an input "
                                 f"of the atime-guarded {g['attempt']} (wave {g['wave']}), and is not in a later wave")


def tables():
    rll = load("run_ll5d_launch", LAUNCH / "run_ll5d_launch.py")
    table, table_sha, pins = class_table()
    argv = central_argv()
    argv_rel = f"{REL}/tables/central/argv.json"
    ref = central_reference()
    pc = json.loads((PILOT_C / "tables/pilot-members.json").read_text())
    doc = {"schema": "ensemble-pilot-tables/1", "table": pc["table"], "fence": pc["fence"],
           "staging_root": pc["staging_root"], "receipt": pc["receipt"], "commit": pc["commit"],
           "flux_addendum": pc["flux_addendum"],
           "class_table": {"sha256": table_sha, "commit": pins["COMMIT"], "producer": pins["PRODUCER"]},
           "attempts": ll5d_rows(table, rll) + [central_row(argv_rel, sha(argv), ref)],
           "note": f"GENERATED by {REL}/make_pilot_part.py: the LL5D pilot part's four attempts (DESIGN.md); "
                   "pilot-c's table step, fence and staging carried unchanged."}
    atime_order(doc["attempts"], doc["staging_root"], rll.WRITER, rll.WRAPPER)
    return {"tables/central/argv.json": argv, "tables/endpoints.json": dump(endpoints()),
            "tables/pilot-part-members.json": dump(doc), "tables/s7-inputs.json": dump(s7_table())}


# ------------------------------------------------------------------------------------------ STEP 2: the driver
# run_pilot_part.py is pilot-c's run_pilot_c.py with the change classes S1-S6 and S8 of DESIGN.md's step-2 list,
# each one exact substitution below with its asserted count; S7 (C-LAT/C-SURR) is S7_FUNCS and its call site.

S1_HEAD = '''"""GENERATED by ll5d-pilot-part-20261210/make_pilot_part.py from pilot-c-20261209/run_pilot_c.py (its DESIGN.md,
step 2). It differs from run_pilot_c.py only in these change classes, each an exact substitution whose count the
generator asserts:
S2 it imports the LL5D launch package's driver as rll (which imports the FROZEN pilot-20261208/run_pilot.py);
S3 parse() takes --class-table PATH:SHA256 (the login's regenerated ll5d-launch.json), --endpoints PATH:SHA256 (the
   regenerated endpoints.json) and --sealed DIR (absolute, outside --root and --main-root);
S4 every pass runs rll.gates() WHOLE, with which="debug" (in gates() that value skips exactly the plan) and
   set="rerun"; checks each ll5d_b attempt's cmd and C-REPEAT spec against the class table's own step_cmd and
   attempt; and re-hashes Section 8 run 3's ten endpoint side files IN PLACE, after the fence and blinding checks;
S5 an ll5d_b attempt passes only if rll.member_checks() also passes (exact product, side-file controls, C-RERUN by
   rerun-check, zip members);
S6 the record carries ll5d_gates, endpoints, sealed and each ll5d_b attempt's checks;
S7 after the members, in the main pass: C-LAT per lateral band and C-SURR on member 8's toy, by the bound code only
   (ens_ll5d_lat.py, tier3-design's v2_f2d_grade.py) against fd_1b_score.surrogate as ll5d_b.py:613 calls it; parse()
   takes --s1-npz (S1's staged assembly, checked in the preflight); a miss above 1e-12 or a refusal sets
   c_surr.stop (a STOP to the director), never pass_all; the arrays go to --sealed only;
S8 main() also catches rll.Refused (run_pilot.Refused);
S9 the atime order at run time (guarded_order: every attempt that is not ll5d_b runs after the last ll5d_b wave), and
   the main pass's table step, a plain reader of the shared --npz, runs after that wave, not before the members.

pilot-c's own header follows.

GENERATED by pilot-c-20261209/make_pilot_c.py from pilot-20261208/run_pilot.py. It differs only in SRUN's
'''

S2_IMPORT = '''from pathlib import Path

LAUNCH = Path(__file__).resolve().parent.parent / "ll5d-launch-20261209"
if str(LAUNCH) not in sys.path:
    sys.path.insert(0, str(LAUNCH))
import run_ll5d_launch as rll  # noqa: E402
'''

S3_ARGS = '''    ap.add_argument("--python", default=sys.executable)
    ap.add_argument("--class-table", required=True, help="the LL5D class table ll5d-launch.json, PATH:SHA256")
    ap.add_argument("--endpoints", required=True, help="Section 8 run 3's endpoints.json, PATH:SHA256")
    ap.add_argument("--sealed", type=Path, required=True, help="the sealed directory, outside every fetched root")
    ap.add_argument("--s1-npz", type=Path, required=True, help="S7: S1's staged s1_assembly.npz (s7_refs.py)")
'''

S3_CHECK = '''    a.roster = [x for x in a.roster.split(",") if x]
    fetched = [r for r in (a.root, a.main_root) if r is not None]
    fetched += [r.parent for r in fetched]              # <PW>/<pass>: the fetch lists all of <PW>
    if not a.sealed.is_absolute() or any(Path(os.path.realpath(a.sealed)).is_relative_to(os.path.realpath(r))
                                         for r in fetched):
        ap.error("--sealed must be absolute and outside --root and --main-root (the fetch takes those)")
    return a
'''

S4_FUNCS = '''

#: ll5d-pilot-part S4. The LL5D launch package's gates, called WHOLE (limitation-resolver, 2026-12-10), with
#: which="debug": in run_ll5d_launch.gates that value skips exactly the plan (its load_named and check_plan), and the
#: plan's gate ll5d_pilot_part is the one this pilot part exists to pass. Everything else runs: the table against the
#: committed SHA256SUMS, its sources and pins pair, the producer clone, the reads, the fence, the blinding rule and
#: A3 Section 6's relocation verdict.
ENDPOINTS_SCHEMA = "ensemble-ll5d-pilot-part-endpoints/1"
N_ENDPOINTS = 10


def check_endpoints(spec, wrapper, fence):
    """Section 8 run 3's endpoint side files, read IN PLACE (the director, 2026-12-10): each is fence- and
    blinding-checked before it is touched, must be a regular file (not a link), and must re-hash to the manifest."""
    doc, ref = rll.load_named(spec, ENDPOINTS_SCHEMA)
    rows = doc.get("endpoints") or []
    if len(rows) != N_ENDPOINTS or len({r["endpoint"] for r in rows}) != N_ENDPOINTS \\
            or len({r["path"] for r in rows}) != N_ENDPOINTS:
        raise Refused(f"the endpoint manifest lists {len(rows)} rows, not {N_ENDPOINTS} distinct endpoints")
    roots = fence_roots(wrapper, fence)
    real_roots = [*roots, *(os.path.realpath(x) for x in roots)]
    for r in rows:
        check_blinding(f"endpoint {r['endpoint']}", [], [r["path"]], wrapper)
        if not os.path.isabs(r["path"]) or fenced(r["path"], roots):
            raise Refused(f"endpoint {r['endpoint']}: {r['path']} is not absolute or lies under a cov2d protected path")
    out = []
    for r in rows:
        p = Path(r["path"])
        if p.is_symlink() or not p.is_file():
            raise Refused(f"endpoint {r['endpoint']}: {p} is not a regular file")
        if fenced(os.path.realpath(p), real_roots):
            raise Refused(f"endpoint {r['endpoint']}: {p} resolves under a cov2d protected path")
        got = sha256_file(p)
        if got != r["sha256"]:
            raise Refused(f"endpoint {r['endpoint']}: {p} is {got}, not {r['sha256']}")
        out.append({"endpoint": r["endpoint"], "path": r["path"], "sha256": got, "pass": True})
    return {"manifest": ref, "endpoints": out, "pass": True}


def ll5d_gates(a, wrapper, attempts, fence, out_reloc):
    ll5d = [x for x in attempts if x.get("writer") == rll.WRITER]
    commits = sorted({x["producer_commit"] for x in ll5d})
    if not ll5d or len(commits) != 1:
        raise Refused(f"the ll5d_b attempts name {len(commits)} producer commits, not 1")
    if a.refs is None:
        raise Refused("the ll5d_b attempts need --refs (the tape references)")
    ns = argparse.Namespace(table=a.class_table, wrapper=wrapper, which="debug", set="rerun",
                            producer=producer(a.producers, commits[0]), refs=a.refs.resolve(), python=a.python)
    g = rll.gates(ns, out_reloc)
    if g["table"]["producer_commit"] != commits[0]:
        raise Refused(f"the class table's producer {g['table']['producer_commit']} is not the attempts' {commits[0]}")
    by_name = {m["name"]: m for m in g["members"]}
    for x in ll5d:
        m = by_name.get(x["attempt"])
        if m is None:
            raise Refused(f"{x['attempt']} is not a rerun-set row of the class table")
        want = rll.step_cmd(g["table"], Path("{W}"), Path("{PROD}"), Path("{REF}"), m, "{OUT}", None)
        if x["cmd"] != want or x.get("repeat") != rll.attempt(m)["repeat"]:
            raise Refused(f"{x['attempt']}: its cmd or C-REPEAT spec is not the class table's")
    ends = check_endpoints(a.endpoints, wrapper, fence)
    rec = {"which": "debug", "which_means": "run_ll5d_launch.gates skips exactly the plan (load_named, check_plan)",
           "set": "rerun", "class_table": g["table_ref"], "producer_commit": commits[0], "n_reads": g["n_reads"],
           "relocation_verdict": {"verdict": g["relocation_verdict"], "path": str(out_reloc),
                                  "sha256": sha256_file(out_reloc)},
           "attempts": sorted(x["attempt"] for x in ll5d)}
    return g, ns, rec, ends


def ll5d_member_checks(a, att, out, root):
    """ll5d-pilot-part S5: the launch package's own member checks; any error is a failed check, never a crash."""
    g, ns = a.ll5d
    member = {m["name"]: m for m in g["members"]}[att["attempt"]]
    try:
        return rll.member_checks(g, ns, member, out, root)
    except (Refused, rll.Refused, OSError, ValueError, KeyError) as exc:
        return {"pass": False, "error": f"{type(exc).__name__}: {exc}"}


def launch(cmd, log, srun, python, name):
'''

S4_PREFLIGHT = '''        if a.which == "preflight":
            with tempfile.TemporaryDirectory() as tmp:
                _, _, gates_rec, ends = ll5d_gates(a, wrapper, attempts, fence, Path(tmp) / "relocation.json")
            print(f"preflight: ll5d gates PASS ({gates_rec['n_reads']} reads checked), "
                  f"{len(ends['endpoints'])} endpoints re-hashed", flush=True)
            s7 = s7_preflight(a, wrapper, fence)
            print(f"preflight: S7 inputs PASS (S1 {s7['sha256']}, {len(s7['modules'])} bound modules)", flush=True)
            return 0
'''

S4_MAIN = '''        root.mkdir(parents=True)
        g, ns, record["ll5d_gates"], record["endpoints"] = ll5d_gates(a, wrapper, attempts, fence,
                                                                       root / "relocation.json")
        record["sealed"] = str(a.sealed)
        a.ll5d = (g, ns)
'''

S5_VERDICT = '''                       **read_record(out, att, logs / att["attempt"], rc))
            if att.get("writer") == rll.WRITER:
                row["checks"] = ll5d_member_checks(a, att, out, root)
                if row["verdict"] == "PASS" and not row["checks"]["pass"]:
                    row["verdict"] = "STOP"
'''

S8_CATCH = '''    except (Refused, rll.Refused, OSError, ValueError, KeyError) as exc:
        print(f"STOP: {exc}", file=sys.stderr)
'''


S7_FUNCS = r'''

#: ll5d-pilot-part S7 (DESIGN.md "S7"): C-LAT and C-SURR after the members, from the union ingredients, by BOUND code
#: only: ens_ll5d_lat.py (Δ_b^∪, C-LAT; the director's binding, #2004) and tier3-design's v2_f2d_grade.py (the frozen
#: sign, the surrogate, the 1e-12 check; commit 7722f084), against fd_1b_score.surrogate called as ll5d_b.py:613 calls
#: it. No grader logic is written here. A miss above 1e-12, or any refusal, is a STOP to the director (stop = true);
#: it never moves pass_all. The grading arrays go to --sealed only.
import importlib  # noqa: E402

import numpy as np  # noqa: E402

LAT_SHA256 = "@LAT_SHA256@"
GRADER_SHA256 = "@GRADER_SHA256@"
DEFINITION = "nd-unfolding/pv-ladder/readouts/h2_definition.json"
X01 = "@X01@"
LAT_DIR = "@LAT_DIR@"
LAT_SF1 = "@LAT_SF1@"
LAT_SF1_DIR = "@LAT_SF1_DIR@"
SURR_RTOL = 1e-12
REFUSAL_CHARS = 400       # the fetched record carries a bounded refusal; the detail is in the job log
S7_MODULES = ("ens_ll5d_lat", "v2_f2d_grade", "fd_1b_score", "s1_assemble")


def s7_modules(wrapper):
    """The bound modules from the wrapper checkout. Each must load from that checkout (not an earlier sys.path entry
    or an already imported copy), and the two bound files must be their bound sha256."""
    nd = (wrapper / "nd-unfolding").resolve()
    for d in (nd, nd / "ensemble"):
        if str(d) not in sys.path:
            sys.path.insert(0, str(d))
    mods = {n: importlib.import_module(n) for n in S7_MODULES}
    for n, m in mods.items():
        if Path(m.__file__).resolve().parent not in (nd, nd / "ensemble"):
            raise Refused(f"S7: {n} loaded from {m.__file__}, not the wrapper checkout")
    for n, want in (("ens_ll5d_lat", LAT_SHA256), ("v2_f2d_grade", GRADER_SHA256)):
        got = sha256_file(Path(mods[n].__file__))
        if got != want:
            raise Refused(f"S7: {n}.py is {got}, not the bound {want}")
    return mods


def s7_preflight(a, wrapper, fence):
    """Before any job: S1's staged assembly is a regular file outside the fence with S1's digest, and the bound
    modules load."""
    m = s7_modules(wrapper)
    if ".." in Path(a.s1_npz).parts:   # abspath collapses it before any link resolves: checked != loaded
        raise Refused(f"S7: {a.s1_npz} names a parent directory (..)")
    p = Path(os.path.abspath(a.s1_npz))
    roots = fence_roots(wrapper, fence)
    if fenced(p, roots) or fenced(os.path.realpath(p), [*roots, *(os.path.realpath(x) for x in roots)]):
        raise Refused(f"S7: {p} lies under a cov2d protected path")
    if p.is_symlink() or not p.is_file():
        raise Refused(f"S7: {p} is not a regular file")
    got, want = sha256_file(p), m["fd_1b_score"].S1_NPZ_SHA256
    if got != want:
        raise Refused(f"S7: {p} is {got}, not S1's {want}")
    return {"s1_npz": str(p), "sha256": got,
            "modules": {n: sha256_file(Path(x.__file__)) for n, x in m.items()}}


def remade_deltas(s1, X_T, sa):
    """rm["deltas"], ll5d_b.py:444-449 at the producer (remade() itself needs the block and stat products). The lines
    are ll5d_b's own, minus the two that fill its blocks and laws; a test compares them with the producer's blob."""
    deltas = {}
    for b in sa.LATERAL_BANDS:
        B = s1["blocks"][f"lat:{b}"]
        k = int(np.argmax(np.diag(B)))
        v = B[:, k] / math.sqrt(B[k, k]) if B[k, k] > 0 else np.zeros_like(X_T)   # B = v v^T, v = Delta_b / 2
        deltas[b] = 2 * v
    return deltas


def lateral_manifest(wrapper, root):
    """fd_1b_score.lateral_deltas keys its manifest on the ABSOLUTE path, and sf1's manifest lists the producer's
    pscratch paths. The committed copies under LAT_DIR get a manifest of their own, each with sf1's sha256 for its
    name; lateral_deltas re-hashes every file against it."""
    listed = {}
    for line in (wrapper / LAT_SF1).read_text().splitlines():
        t = line.split(None, 1)
        if len(t) == 2 and t[1].strip().startswith(LAT_SF1_DIR + "/"):
            listed[t[1].strip()[len(LAT_SF1_DIR) + 1:]] = t[0]
    names = sorted(n for n in listed if re.fullmatch(r"lat_[A-Za-z_]+_[01]_b-_j-\.npz", n))
    if len(names) != 10:
        raise Refused(f"S7: sf1's manifest lists {len(names)} lateral endpoint products, not 10")
    path = root / "lateral-manifest.txt"
    path.write_text("".join(f"{listed[n]}  {wrapper / LAT_DIR / n}\n" for n in names))
    return path, {n: listed[n] for n in names}


def side_of(product):
    """ens_capture.side_path: <out>/ensemble-union/<stem>.union.npz."""
    return product.parent / "ensemble-union" / (product.stem + ".union.npz")


def only_product(d, what):
    got = sorted(p for p in Path(d).glob("*.npz") if not p.is_symlink())
    if len(got) != 1:
        raise Refused(f"S7: {what}: {len(got)} products in {d}, not 1")
    return got[0]


def toy_draw(product, bands):
    """The toy's recorded draw (ll5d_b.toy_errors reads meta["draw"]): s_b and z, as the grader takes them."""
    with np.load(product, allow_pickle=False) as z:
        d = json.loads(str(z["meta"]))["draw"]
    return d, {b: np.array([float(d["lateral_s"][b])]) for b in bands}, np.array([float(d["normalization_z"])])


def s7_inputs(m, a, wrapper, root):
    """The reference side, each by its producer's own function with its own digest checks: S1 (f, the lat: blocks),
    the definition's 16-cell map and U16, the X01 rescale, and the 16-cell Δ_b from lateral_deltas called whole."""
    fs, sa = m["fd_1b_score"], m["s1_assemble"]
    definition, x01 = wrapper / DEFINITION, wrapper / X01
    s1 = fs.load_s1(a.s1_npz)
    fm = sa.fine_map(definition)
    U16 = sa.functional_matrix(fm)
    if not np.array_equal(U16.astype(np.float32), np.asarray(s1["U"]).astype(np.float32)):   # ll5d.same_functional
        raise Refused("S7: the definition's 16-cell functional is not S1's U (ll5d.same_functional)")
    sa.require_sha(a.inputs_npz, sa.INPUT_NPZ_SHA256, "of_inputs_5d.npz")
    with np.load(a.inputs_npz, allow_pickle=False) as z:
        flux = np.asarray(z["flux"], float)
    manifest, lat_shas = lateral_manifest(wrapper, root)
    delta16 = fs.lateral_deltas(s1, wrapper / LAT_DIR, definition, a.inputs_npz, x01, manifest)
    return {"s1": s1, "fm": fm, "U16": U16, "scale": sa.x01_scale(x01, flux), "delta16": delta16,
            "files": {"s1_npz": str(a.s1_npz), "inputs_npz": str(a.inputs_npz), "definition": str(definition),
                      "x01": str(x01), "lateral_manifest": str(manifest), "lateral_sha256": lat_shas}}


def c_surr(m, ins, endpoints, toy, ct, dc, sealed):
    """C-LAT per lateral band, then C-SURR on member 8's toy (ENSEMBLE §3.3, §5). Returns the record fragment: per
    check PASS/FAIL, the max-rel deviation and N. The arrays go to ``sealed`` only."""
    lat, g, fs, sa = (m[n] for n in S7_MODULES)
    FE = [np.asarray(g.FINE[k], float) for k in g.AXES]
    UE = lat.ec.union_edges(FE)
    if any(not np.array_equal(np.asarray(g.UNION[k], float), e) for k, e in zip(g.AXES, UE)):
        raise Refused("S7: the grader's union grid is not ensemble_common's")
    side = {}
    for r in endpoints:
        got, _ = lat.ec.read_npz_hashed(Path(r["path"]))
        if got != r["sha256"]:
            raise Refused(f"S7: endpoint {r['endpoint']} is {got} at re-read, not {r['sha256']}")
        side[r["endpoint"]], _ = lat.side_union(Path(r["path"]), FE)
        if sha256_file(Path(r["path"])) != got:
            raise Refused(f"S7: endpoint {r['endpoint']} changed while S7 read it")
    du, c_lat = {}, {}
    for b in sa.LATERAL_BANDS:
        du[b] = lat.lateral_delta_union(b, side[f"{b}_0"], side[f"{b}_1"], UE, FE,
                                        ins["scale"] if b == lat.MINOS else None)
        c_lat[b] = lat.check_lat(b, du[b], UE, FE, ins["U16"], ins["delta16"][b])
    draw, s, z = toy_draw(toy, sa.LATERAL_BANDS)
    x_raw_u, _ = lat.side_union(side_of(toy), FE)
    x_T_u, _ = lat.side_union(side_of(ct), FE)
    f_u, _ = lat.side_union(side_of(dc), FE)
    X_T = ins["U16"] @ sa.xs(ct)
    rm_deltas = remade_deltas(ins["s1"], X_T, sa)
    eps = g.lateral_signs({b: rm_deltas[b] / 2 for b in sa.LATERAL_BANDS}, ins["delta16"])
    ours = g.surrogate_union(g.c16_union(ins["fm"]), x_raw_u.ravel()[None, :], s, z, eps,
                             {b: du[b].ravel() for b in sa.LATERAL_BANDS}, x_T_u.ravel(), f_u.ravel(),
                             sa.NORM_FRACTION)
    X_raw = (ins["U16"] @ sa.xs(toy))[None, :]
    reference = fs.surrogate(X_raw, [draw], rm_deltas, ins["s1"]["f"], X_T)        # as ll5d_b.py:613 calls it
    if ours.shape != (1, len(X_T)) or reference.shape != ours.shape or not (
            np.isfinite(ours).all() and np.isfinite(reference).all() and (reference != 0).all()):
        raise Refused(f"S7: C-SURR's operands are not finite (1, {len(X_T)}) arrays with a nonzero reference")
    max_rel = g.surrogate_c16_check(ours, reference, rtol=math.inf)               # the number; the verdict is below
    try:
        g.surrogate_c16_check(ours, reference, rtol=SURR_RTOL)                    # the verdict, by the bound call
        bound_ok = True
    except g.Refusal:
        bound_ok = False
    if sealed.parent.is_symlink() or not sealed.parent.is_dir():
        raise Refused(f"S7: the sealed directory {sealed.parent} is not a directory")
    sealed.mkdir(mode=0o700)
    with open(sealed / "c_surr.npz", "xb") as fh:
        np.savez(fh, ours=ours, reference=reference,
                 **{f"delta16_{b}": ins["delta16"][b] for b in sa.LATERAL_BANDS},
                 **{f"delta_union_{b}": du[b] for b in sa.LATERAL_BANDS})
    ok = bool(bound_ok and max_rel <= SURR_RTOL)
    return {"c_lat": {b: {k: r[k] for k in ("pass", "max_rel", "rtol", "vanished")} for b, r in c_lat.items()},
            "max_rel": max_rel, "N": int(ours.shape[0]), "rtol": SURR_RTOL, "pass": ok, "eps": eps,
            "stop": not (ok and all(r["pass"] for r in c_lat.values())),
            "inputs": {**ins["files"], "toy": str(toy), "central_T": str(ct), "data_central": str(dc),
                       "endpoints": {r["endpoint"]: r["sha256"] for r in endpoints}}}


def recorded_product(out, att):
    """A product and its side file, each at the bytes its writer recorded: an ll5d_b run record's side_files entry
    (ens_capture: product, product_sha256, side, side_sha256), or the data central's ensemble_data.done (products: path
    under the attempt -> sha256). Both shapes are in the pilot-c smoke's fetch (fetch-smoke-20261209T205425Z/s.out:575,
    m5's RUN record; :335, m1's done file)."""
    if att.get("writer") == rll.WRITER:
        hits = sorted(p for p in out.glob(att["repeat"]["record"]) if p.is_file() and not p.is_symlink())
        if len(hits) != 1:
            raise Refused(f"S7: {att['attempt']}: {len(hits)} run records")
        rows = [s for s in json.loads(hits[0].read_text()).get("side_files") or [] if isinstance(s, dict)]
        if len(rows) != 1 or [rows[0].get("product")] != att["repeat"]["products"]:
            raise Refused(f"S7: {att['attempt']}: its run record does not name exactly its product")
        prod = out / rows[0]["product"]
        if rows[0].get("side") != side_of(prod).name:
            raise Refused(f"S7: {att['attempt']}: the recorded side file is {rows[0].get('side')}")
        want = {prod: rows[0].get("product_sha256"), side_of(prod): rows[0].get("side_sha256")}
    else:
        done = json.loads((out / "ensemble_data.done").read_text())
        listed = done.get("products") or {}
        prods = [k for k in listed if re.fullmatch(r"product/[^/]+\.npz", k)]
        if done.get("verdict") != "PASS" or len(prods) != 1:
            raise Refused(f"S7: {att['attempt']}: its done file does not pass with exactly one product")
        prod = out / prods[0]
        want = {prod: listed[prods[0]], side_of(prod): listed.get(side_of(prod).relative_to(out).as_posix())}
    for p, h in want.items():
        if p.is_symlink() or not p.is_file() or sha256_file(p) != h:
            raise Refused(f"S7: {p} is not the regular file its writer recorded ({h})")
    return prod, {str(p): h for p, h in want.items()}


def c_surr_step(a, wrapper, attempts, root, record, fence, mods=None):
    """S7 in the main pass, after every row is final. It never raises: a refusal, S7's own input checks included, is
    recorded with stop = true, and pass_all stays the attempts' alone."""
    try:
        rows = record["attempts"]
        if sorted(rows) != sorted(x["attempt"] for x in attempts) or not all(
                r.get("rc") == 0 and r.get("verdict") == "PASS" for r in rows.values()):
            return {"skipped": "an attempt did not exit 0 with PASS", "stop": True, "pass": False}
        pre = s7_preflight(a, wrapper, fence)
        m = mods or s7_modules(wrapper)
        g, _ = a.ll5d
        a.inputs_npz = Path(g["table"]["world"]["files"]["--npz"])
        pick = {k: [x for x in attempts if x.get("member") == k] for k in (8, 9)}
        data = [x for x in attempts if x.get("writer") != rll.WRITER]
        if len(data) != 1 or any(len(v) != 1 or v[0].get("writer") != rll.WRITER for v in pick.values()):
            raise Refused("S7: the roster has not exactly one member 8, one member 9 and one data central")
        files = {}
        toy, files["toy"] = recorded_product(root / pick[8][0]["attempt"], pick[8][0])
        ct, files["central_T"] = recorded_product(root / pick[9][0]["attempt"], pick[9][0])
        dc, files["data_central"] = recorded_product(root / data[0]["attempt"], data[0])
        ins = s7_inputs(m, a, wrapper, root)
        res = c_surr(m, ins, record["endpoints"]["endpoints"], toy, ct, dc, a.sealed)
        changed = [p for f in files.values() for p, h in f.items() if sha256_file(Path(p)) != h]
        if changed:
            raise Refused(f"S7: {changed} changed while S7 read them")
        res["inputs"]["recorded_sha256"] = files
        res["s7_inputs"] = pre
        return res
    except (Exception, SystemExit) as exc:  # noqa: BLE001 (s1_assemble refuses by SystemExit; any S7 failure is a STOP)
        return {"refused": f"{type(exc).__name__}: {exc}"[:REFUSAL_CHARS], "stop": True, "pass": False}


def launch(cmd, log, srun, python, name):
'''

S7_CALL = '''        if a.which == "main":
            record["c_surr"] = c_surr_step(a, wrapper, attempts, root, record, fence)
            cs = record["c_surr"]
            print(f"S7: C-LAT/C-SURR {'STOP' if cs['stop'] else 'PASS'} max_rel={cs.get('max_rel')} "
                  f"{cs.get('refused') or cs.get('skipped') or ''}", file=sys.stderr if cs["stop"] else sys.stdout,
                  flush=True)
        record["pass_all"] = ok
'''


#: The step-2 allowlist: (old, new, count) per change class, applied in order to run_pilot_c.py.

# S9 (LL5D re-smoke 3, the director 2026-12-11): the atime order at run time, and the table step after the guarded waves.
S9_ORDER_OLD = '''def load_tables(specs, roster):
'''
S9_ORDER = '''def guarded_order(attempts):
    \"\"\"S9, at run time, whatever the generator did: every attempt that is not atime-guarded (writer != ll5d_b) runs in a
    wave strictly after the last guarded wave, so no plain reader of this job (a data member; the table step, which
    run_waves runs after that wave) is alive while a guarded member's writer runs. Re-smoke 2 (63020952): data-central
    in the same wave; re-smoke 3 (63030116): a plain read at a member's start (the director, 2026-12-11).\"\"\"
    waves = [x["wave"] for x in attempts if x.get("writer") == rll.WRITER]
    if not waves:
        raise Refused("atime order: no atime-guarded attempt")
    for x in attempts:
        if x.get("writer") != rll.WRITER and not x["wave"] > max(waves):
            raise Refused(f"atime order: {x['attempt']} (wave {x['wave']}) is not atime-guarded and is not after "
                          f"the last guarded wave {max(waves)}")
    return max(waves)


def load_tables(specs, roster):
'''
S9_LANES_OLD = '''            raise Refused(f"wave {wave} schedules {n} attempts, over {LANES} lanes")
'''
S9_LANES = '''            raise Refused(f"wave {wave} schedules {n} attempts, over {LANES} lanes")
    guarded_order(attempts)
'''
S9_WAVES_OLD = '''def run_waves(attempts, values, a, root, record):
    logs = root / "logs"
    logs.mkdir()
    ok = True
    for wave in sorted({x["wave"] for x in attempts}):
        running = []
'''
S9_WAVES = '''def run_waves(attempts, values, a, root, record, after_guarded=None):
    \"\"\"Each wave runs to the exit of every attempt before the next. ``after_guarded`` (S9: the main pass's table step,
    a plain reader of the shared --npz) runs once, after the last atime-guarded wave and before any later wave; if it
    returns False no later wave runs.\"\"\"
    logs = root / "logs"
    logs.mkdir()
    ok = True
    last_guarded = guarded_order(attempts)
    for wave in sorted({x["wave"] for x in attempts}):
        if after_guarded is not None and wave > last_guarded:
            step, after_guarded = after_guarded, None
            if not step():
                return False
        running = []
'''
S9_WAVES_END_OLD = '''                                         for att, *_ in running), flush=True)
    return ok
'''
S9_WAVES_END = '''                                         for att, *_ in running), flush=True)
    if after_guarded is not None and not after_guarded():
        return False
    return ok
'''
S9_TABLE_OLD = '''        if a.which == "main":
            table = root / rel
            cmd = fill(spec["cmd"], {**values, "PROD": producer(a.producers, spec["producer_commit"]),
                                     "TABLE": table})
            (root / "logs-table").mkdir()
            started = time.monotonic()
            proc, argv_, files = launch(cmd, root / "logs-table" / "make-table", a.srun, a.python, "make-table")
            rc = proc.wait()
            for fh in files:
                fh.close()
            record["table"] = {"path": str(table), "argv": argv_, "rc": rc,
                               "seconds": round(time.monotonic() - started, 3),
                               "sha256": sha256_file(table) if rc == 0 and table.is_file() else None}
            if record["table"]["sha256"] is None:
                (root / "pilot-run.json").write_text(json.dumps(record, indent=1, sort_keys=True) + "\\n")
                print(f"STOP: the table step exited {rc}", file=sys.stderr)
                return 2
        else:
            record["table"] = {"path": str(table), "sha256": main_rec["table"]["sha256"], "from": "main pass"}
        values["TABLE"] = table.resolve()
        ok = run_waves(attempts, values, a, root, record)
'''
S9_TABLE = '''        table_step = None
        if a.which == "main":
            table = root / rel

            def table_step():                 # S9: a plain reader of the shared --npz, after the guarded waves only
                cmd = fill(spec["cmd"], {**values, "PROD": producer(a.producers, spec["producer_commit"]),
                                         "TABLE": table})
                (root / "logs-table").mkdir()
                started = time.monotonic()
                proc, argv_, files = launch(cmd, root / "logs-table" / "make-table", a.srun, a.python, "make-table")
                rc = proc.wait()
                for fh in files:
                    fh.close()
                record["table"] = {"path": str(table), "argv": argv_, "rc": rc,
                                   "seconds": round(time.monotonic() - started, 3),
                                   "sha256": sha256_file(table) if rc == 0 and table.is_file() else None}
                values["TABLE"] = table.resolve()
                return record["table"]["sha256"] is not None
        else:
            record["table"] = {"path": str(table), "sha256": main_rec["table"]["sha256"], "from": "main pass"}
            values["TABLE"] = table.resolve()
        ok = run_waves(attempts, values, a, root, record, after_guarded=table_step)
        if record.get("table", {}).get("sha256") is None:
            (root / "pilot-run.json").write_text(json.dumps(record, indent=1, sort_keys=True) + "\\n")
            print(f"STOP: the table step exited {record.get('table', {}).get('rc')}", file=sys.stderr)
            return 2
'''

RUN_PAIRS = [
    ('"""GENERATED by pilot-c-20261209/make_pilot_c.py from pilot-20261208/run_pilot.py. It differs only in SRUN\'s\n',
     S1_HEAD, 1),
    ("import sys\nimport time\n", "import sys\nimport tempfile\nimport time\n", 1),
    ("from pathlib import Path\n", S2_IMPORT, 1),
    ('    ap.add_argument("--python", default=sys.executable)\n', S3_ARGS, 1),
    ('    a.roster = [x for x in a.roster.split(",") if x]\n    return a\n', S3_CHECK, 1),
    ("\n\ndef launch(cmd, log, srun, python, name):\n", S4_FUNCS, 1),
    ('        if a.which == "preflight":\n            return 0\n', S4_PREFLIGHT, 1),
    ("        root.mkdir(parents=True)\n", S4_MAIN, 1),
    ('                       **read_record(out, att, logs / att["attempt"], rc))\n', S5_VERDICT, 1),
    ('    except (Refused, OSError, ValueError, KeyError) as exc:\n        print(f"STOP: {exc}", file=sys.stderr)\n',
     S8_CATCH, 1),
    ("import json\n", "import json\nimport math\n", 1),
    ("\n\ndef launch(cmd, log, srun, python, name):\n", S7_FUNCS, 1),
    ('        record["pass_all"] = ok\n', S7_CALL, 1),
    (S9_ORDER_OLD, S9_ORDER, 1),
    (S9_LANES_OLD, S9_LANES, 1),
    (S9_WAVES_OLD, S9_WAVES, 1),
    (S9_WAVES_END_OLD, S9_WAVES_END, 1),
    (S9_TABLE_OLD, S9_TABLE, 1),
]


def s7_fill_pairs():
    """S7_FUNCS' placeholders: the two bound sha256 (from their records) and the paths S7 reads, each exactly once."""
    return [(f'"@{k}@"', f'"{v}"', 1) for k, v in {**s7_pins(), **S7_PATHS}.items()]


def run_src():
    src = subst((PILOT_C / "run_pilot_c.py").read_text(), RUN_PAIRS, "run_pilot_c.py")
    return subst(src, s7_fill_pairs(), "S7_FUNCS").encode()


# ------------------------------------------------------------------------------------- STEP 3: the shell side
# Each script is pilot-c's GENERATED one with exact substitutions (asserted counts). The differences, by class:
# the package's names (PW, job prefix, OUT root, file names); the tables REGENERATED at the login (the class table by
# make_launch_tables.py, the pilot part's by this file's --out), each checked against its committed SHA256SUMS and
# passed by absolute PATH:SHA; the driver's --class-table/--endpoints/--sealed; the sealed directory <PW>.sealed,
# created 0700 by the login, OUTSIDE PW, so no fetch lists it; the bound heredoc at this checkout.

PW_SUBMIT, PW_SMOKE = "ensemble-ll5d-pilot-part-20261210", "ensemble-ll5d-pilot-part-resmoke4-20261212"
#: pscratch work dirs a pilot-part login already created: the login STOPs on an existing PW (login_part.sh "STOP $PW
#: exists"), so a mode may never be given one of these again. Each is kept untouched as its run's evidence (pilot-c's
#: USED_PW precedent, make_pilot_c.py).
USED_PW = {
    # smoke 1, jobs 62995317/62995318 (FAILED 3:0): its fetch lists /pscratch/sd/j/josephrb/
    # ensemble-ll5d-pilot-part-smoke-20261210/logs/enspilotps_main_62995317.out (ll5d-pilot-part-run-20261211/
    # fetch-smoke-20261211T055152Z/s.out:21)
    "ensemble-ll5d-pilot-part-smoke-20261210",
    # the re-smoke at M 077bb060 (2026-12-11, no jobs: the login refused at its input-roots gate after creating PW): its
    # OUT lists /pscratch/sd/j/josephrb/ensemble-ll5d-pilot-part-resmoke-20261211/tables/class/ll5d-launch.json
    # (ll5d-pilot-part-run-20261211/smoke-20261211T111700Z/s.out:87)
    "ensemble-ll5d-pilot-part-resmoke-20261211",
    # re-smoke 2 at M e52c0a88, jobs 63020952 (FAILED 3:0, the atime class)/63020954 (CANCELLED): its OUT lists
    # /pscratch/sd/j/josephrb/ensemble-ll5d-pilot-part-resmoke2-20261211/refs (ll5d-pilot-part-run-20261211/
    # smoke-20261211T152229Z/s.out:90)
    "ensemble-ll5d-pilot-part-resmoke2-20261211",
    # re-smoke 3 at M c9e8e312, jobs 63030116 (FAILED 3:0, an atime move at the members' start)/63030120: its OUT lists
    # /pscratch/sd/j/josephrb/ensemble-ll5d-pilot-part-resmoke3-20261211/tables/class/ll5d-launch.json
    # (ll5d-pilot-part-run-20261211/smoke-20261211T194944Z/s.out:87)
    "ensemble-ll5d-pilot-part-resmoke3-20261211",
}
J_SUBMIT, J_SMOKE = "enspilotp", "enspilotps"          # under the enspilot* squeue gate of every pilot login
OUTROOT = "/Users/josephbailey/ens-build-data/ll5d-pilot-part"
PYC = "/Users/josephbailey/miniconda3/bin/python3"   # the connect's interpreter for --check (not homebrew's bare python3)
HL = LAUNCH.relative_to(REPO).as_posix()
HC = PILOT_C.relative_to(REPO).as_posix()
#: what the job and the login execute or read from the deploy, beside this package's own committed files
BOUND_OTHER = (f"{HC}/tables/pilot-members.json",
               f"{PILOT.relative_to(REPO).as_posix()}/pilot_refs.py", f"{PILOT.relative_to(REPO).as_posix()}/run_pilot.py",
               f"{PILOT.relative_to(REPO).as_posix()}/tables/attempts/m1-float32/argv.json",
               f"{HL}/ll5d_login.sh", f"{HL}/ll5d_step.py", f"{HL}/make_launch_tables.py", f"{HL}/run_ll5d_launch.py",
               f"{HL}/tables/SHA256SUMS", f"{HL}/tables/rerun-manifest.tsv",
               DECLARATION.relative_to(REPO).as_posix(), RELEASE.relative_to(REPO).as_posix(),
               FETCH.relative_to(REPO).as_posix(), "setup_salloc_env.sh", "nd-unfolding/ess_e/ess_capture.py",
               "nd-unfolding/evw5d/evw5d.py")
#: S7's reads from the wrapper: the import closure of its four modules (measured by the test
#: test_s7_bound_covers_the_import_closure, which fails on any module missing here) and its data files.
S7_BOUND = tuple(f"nd-unfolding/{n}.py" for n in (
    "fd_1b_diag", "fd_1b_inv", "fd_1b_null", "fd_1b_score", "fd_1b_tasks", "fd_1b_toys", "fd_f1_tasks",
    "omnifold_nn_core", "s1_assemble", "s5c_pseudo", "s5c_unfold", "s5e_candidate", "s5e_deform", "s5e_trace",
    "s5n_pseudo", "s5p_nullexp", "s5p_numerics", "s5p_stage1_inspect", "s5p_truths", "s5p_universe", "v2_f2d_grade",
    "xsec_nd")) + ("2d-unfolding/uq/coverage_fixed_truth/score_coverage.py",
                   "nd-unfolding/pv-ladder/readouts/h2_definition.json", S7_PATHS["X01"], S7_PATHS["LAT_SF1"])


def roster():
    return ",".join([declared_member(8), declared_member(9), EXTRA, "data-central"])


def bound_rows(generated):
    """path -> sha256 for the login's bound heredoc: the generated files' bytes from this build, every other file's
    from this checkout (nd-unfolding/ensemble/*.py, tests excluded, read from the tree)."""
    ens = sorted(p.relative_to(REPO).as_posix() for p in (REPO / "nd-unfolding/ensemble").glob("*.py")
                 if not p.name.startswith("test_"))
    own = [f"{REL}/make_pilot_part.py"]
    lat = sorted(p.relative_to(REPO).as_posix() for p in (REPO / S7_PATHS["LAT_DIR"]).glob("lat_*_b-_j-.npz"))
    rows = {f: sha((REPO / f).read_bytes()) for f in (*BOUND_OTHER, *S7_BOUND, *lat, *ens, *own)}
    rows.update({f"{REL}/{rel}": sha(b) for rel, b in generated.items()})
    return dict(sorted(rows.items()))


def sbatch_src():
    return subst((PILOT_C / "sbatch_c.sh").read_text(), [
        ("# The COMBINED re-pilot's job script, GENERATED by pilot-c-20261209/make_pilot_c.py from pilot-20261208/sbatch_pilot.sh:\n"
         "# only RUN (run_pilot_c.py) and these comments differ. One GPU node, m3246_g. Submitted twice by login_c.sh: the main pass, then\n",
         "# The LL5D pilot part's job script, GENERATED by ll5d-pilot-part-20261210/make_pilot_part.py from\n"
         "# pilot-c-20261209/sbatch_c.sh: RUN is run_pilot_part.py; the class table and endpoint manifest come as two more\n"
         "# arguments (each PATH:SHA under <PW>/tables/, the login's regenerated copies) and the tables as absolute specs; the\n"
         "# driver gets --class-table, --endpoints, --sealed <PW>.sealed/<pass> (outside PW: no fetch lists it) and S7\'s\n"
         "# --s1-npz (<PW>/refs-s7/<member>, staged by s7_refs.py at the login).\n"
         "# One GPU node, m3246_g. Submitted twice by login_part.sh: the main pass, then\n", 1),
        ("#   sbatch ... sbatch_c.sh <PW> <M> <main|repeat> <roster> <tables spec> [<tables spec> ...]\n",
         "#   sbatch ... sbatch_part.sh <PW> <M> <main|repeat> <roster> <class table spec> <endpoints spec> <tables spec> [...]\n", 1),
        ("(written by login_c.sh before", "(written by login_part.sh before", 1),
        ("PW=$1; M=$2; PASS=$3; ROSTER=$4; shift 4\n", "PW=$1; M=$2; PASS=$3; ROSTER=$4; CT=$5; EP=$6; shift 6\n", 1),
        (f"\nRUN={HC}/run_pilot_c.py\n", f"\nRUN={REL}/run_pilot_part.py\n", 1),
        ('[ "$#" -ge 1 ] || stop "no tables"\n',
         '[ "$#" -ge 1 ] || stop "no tables"\n'
         'for s in "$CT" "$EP" "$@"; do [[ $s == "$PW"/tables/* && ${s##*:} =~ ^[0-9a-f]{64}$ ]] || stop "$s is not <PW>/tables/...:<sha256>"; done\n'
         '[ -d "$PW.sealed" ] && [ ! -L "$PW.sealed" ] || stop "no sealed directory $PW.sealed"\n', 1),
        ('T=(); for t in "$@"; do T+=(--tables "$W/$t"); done\n',
         'T=(); for t in "$@"; do T+=(--tables "$t"); done\n'
         'X=(--class-table "$CT" --endpoints "$EP" --sealed "$PW.sealed/$PASS" '
         f'--s1-npz "$PW/{S7_DEST}/{s7_reference()["member"]}")\n', 1),
        ('--roster "$ROSTER" "${T[@]}"\n', '--roster "$ROSTER" "${T[@]}" "${X[@]}"\n', 2),
    ], "sbatch_c.sh")


LOGIN_HEAD = """# The LL5D pilot part's login step (saul), sent on stdin by connect_part.sh as `bash -s <M> submit|smoke`. GENERATED
# by ll5d-pilot-part-20261210/make_pilot_part.py from pilot-c-20261209/login_c.sh. The differences: the package's PWs
# and job prefixes, one roster (ENSEMBLE §6 members 8 and 9, the clipmean extra, the data central) in both modes; the
# tables are REGENERATED from the clone (make_launch_tables.py at the LL5D launch package's pinned COMMIT and PRODUCER,
# then make_pilot_part.py --out), each checked against its committed SHA256SUMS, and passed as absolute PATH:SHA; the
# sealed directory <PW>.sealed is created 0700 beside PW; the preflight is run_pilot_part.py's (rll.gates whole, the
# endpoints re-hashed in place); the job script is sbatch_part.sh. M is the commit that merges this package (named in
# the director's GO). In order, each refusing
# with STOP, and every
"""


def login_src(generated):
    pins = login_pins()
    modes = (
        'case "$MODE" in\n'
        f'  submit) J={J_SUBMIT}; PW=$P/{PW_SUBMIT}; QOS=regular; THIS=3.0; TL=01:30:00 ;;\n'
        f'  smoke)  J={J_SMOKE}; PW=$P/{PW_SMOKE}; QOS=regular; THIS=2.0; TL=01:00:00 ;;\n'
        '  *) echo "STOP mode must be submit or smoke"; exit 2 ;;\n'
        'esac\n'
        f'ROSTER={roster()}\n'
        'FLUX_SCHEDULED=0; SEALED=$PW.sealed; TABLES=\n'
        'DD=$PW/deploy; W=$DD/wrapper\n')
    regen = (
        '"$PYL" -I -B "$W/$HL/make_launch_tables.py" --repo "$W" --commit "$COMMIT" --producer "$PRODUCER" '
        '--out "$PW/tables/class" \\\n  || stop "the class table\'s regeneration"\n'
        '(cd "$PW/tables/class" && sha256sum -c "$W/$HL/tables/SHA256SUMS") || stop "the regenerated class table is not '
        'the LL5D launch package\'s tables/SHA256SUMS"\n'
        '"$PYL" -I -B "$W/$HPP/make_pilot_part.py" --out "$PW/tables/part" || stop "the pilot part\'s tables"\n'
        '(cd "$PW/tables/part" && sha256sum -c "$W/$HPP/tables/SHA256SUMS") || stop "the regenerated pilot-part tables '
        'are not tables/SHA256SUMS"\n'
        'pick() { awk -v f="$2" \'$2 == f {print $1}\' "$1"; }\n'
        'csha=$(pick "$W/$HL/tables/SHA256SUMS" ll5d-launch.json); esha=$(pick "$W/$HPP/tables/SHA256SUMS" endpoints.json)\n'
        'msha=$(pick "$W/$HPP/tables/SHA256SUMS" pilot-part-members.json); ssha=$(pick "$W/$HPP/tables/SHA256SUMS" s7-inputs.json)\n'
        'for s in "$csha" "$esha" "$msha" "$ssha"; do [[ $s =~ ^[0-9a-f]{64}$ ]] || stop "a SHA256SUMS names no single table digest"; done\n'
        'CT=$PW/tables/class/ll5d-launch.json:$csha; EP=$PW/tables/part/endpoints.json:$esha\n'
        'TABLES=$PW/tables/part/pilot-part-members.json:$msha; S7T=$PW/tables/part/s7-inputs.json:$ssha\n'
        f'S1NPZ=$PW/{S7_DEST}/{s7_reference()["member"]}\n'
        'echo "class table $CT"; echo "endpoints $EP"; echo "tables $TABLES"\n')
    src = subst((PILOT_C / "login_c.sh").read_text(), [
        ("# The COMBINED re-pilot's login step (saul), sent on stdin by connect_c.sh as `bash -s <M> submit|smoke`.\n"
         "# GENERATED by pilot-c-20261209/make_pilot_c.py from pilot-20261208/pilot_login.sh. The modes differ\n"
         "# only in PW, job prefix, roster, tables, QOS, reservation and time limit (the smoke: debug QOS, TL 0:30, the table\n"
         "# step and one member per wrapper kind). The committed tables' --input-root pairs are checked (check_input_roots.py)\n"
         "# before the preflight. M is the commit that merges this package (named in the director's GO). In order, each refusing\n"
         "# with STOP, and every\n", LOGIN_HEAD, 1),
        ("#   4. PW is reserved by an exclusive mkdir (two concurrent submits cannot share it);\n"
         "#   5. the deploy: a fresh clone at M, clean, the bound blobs, each table's digest; one detached worktree per producer\n"
         "#      commit the tables schedule, each clean at its commit;\n"
         "#   6. the PREFLIGHT (run_pilot.py --pass preflight): the exact ROSTER, committed inputs, producer code pins, every read\n"
         "#      fenced before it is touched, receipted reads by size and mtime_ns;\n"
         "#   7. if the Flux member is scheduled: the staged flux file's sha256; then the tape references of members 5-7\n"
         "#      (pilot_refs.py: hsi get + Python tarfile, never htar), each by size and sha256;\n",
         "#   4. PW is reserved by an exclusive mkdir (two concurrent submits cannot share it), and <PW>.sealed beside it (0700);\n"
         "#   5. the deploy: a fresh clone at M, clean, the bound blobs; the class table and the pilot part's tables REGENERATED\n"
         "#      and checked against their committed SHA256SUMS; one detached worktree per producer commit the tables\n"
         "#      schedule, each clean at its commit; the tables' --input-root pairs (check_input_roots_p.py: the data central's\n"
         "#      {REF} root compared on its expanded path, $PW/refs);\n"
         "#   6. the PREFLIGHT (run_pilot_part.py --pass preflight): the exact ROSTER, committed inputs, every read fenced\n"
         "#      before it is touched, receipted reads by size and mtime_ns; rll.gates() whole (which=debug: all but the plan);\n"
         "#      the ten endpoint side files re-hashed in place;\n"
         "#   7. no Flux member is scheduled; the tape references of the four attempts (pilot_refs.py: hsi get + Python\n"
         "#      tarfile, never htar), each by size and sha256;\n", 1),
        (f"\nHC={HC}\n", f"\nHC={HC}\nHPP={REL}\nHL={HL}\nCOMMIT={pins['COMMIT']}\nPRODUCER={pins['PRODUCER']}\n", 1),
        ('for t in $TABLES; do [[ ${t##*:} =~ ^[0-9a-f]{64}$ ]] || { echo "STOP a table digest is not filled"; exit 2; }; done\n',
         '[[ $COMMIT =~ ^[0-9a-f]{40}$ && $PRODUCER =~ ^[0-9a-f]{40}$ ]] || { echo "STOP the table commits are not filled"; exit 2; }\n'
         '[ -e "$SEALED" ] && { echo "STOP $SEALED exists"; exit 2; }\n', 1),
        ('mkdir "$PW/logs" "$PW/job" || stop "mkdir under $PW"\n',
         'mkdir "$PW/logs" "$PW/job" || stop "mkdir under $PW"\n'
         'mkdir -m 0700 "$SEALED" || stop "could not reserve $SEALED (exists?)"\n', 1),
        ('(cd "$W" && sha256sum -c "$PW/bound.sha256") || stop "bound blobs differ"\n',
         '(cd "$W" && sha256sum -c "$PW/bound.sha256") || stop "bound blobs differ"\n' + regen, 1),
        ('  [ "$(cd "$W" && sha256sum "${t%:*}" | cut -d\' \' -f1)" = "${t##*:}" ] || stop "${t%:*} is not ${t##*:}"\n'
         '  TF+=("$W/${t%:*}"); RT+=(--tables "$W/${t%:*}:${t##*:}")\n',
         '  [ "$(sha256sum "${t%:*}" | cut -d\' \' -f1)" = "${t##*:}" ] || stop "${t%:*} is not ${t##*:}"\n'
         '  TF+=("${t%:*}"); RT+=(--tables "$t")\n', 1),
        ('(cd "$PW" && "$PYL" -I -B "$W/$HC/run_pilot_c.py" --pass preflight',
         f'(cd "$PW" && "$PYL" -I -B "$W/$HPP/s7_refs.py" --tables "$S7T" --dest "$PW/{S7_DEST}" --work "$PW/{S7_WORK}") \\\n'
         '  || stop "S7\'s tape input (S1\'s assembly)"\n'
         '(cd "$PW" && "$PYL" -I -B "$W/$HC/run_pilot_c.py" --pass preflight', 1),
        ('"$W/$HC/run_pilot_c.py" --pass preflight --wrapper "$W" --producers "$DD" --roster "$ROSTER" \\\n'
         '  --refs "$PW/refs" "${RT[@]}") || stop "the preflight"\n',
         '"$W/$HPP/run_pilot_part.py" --pass preflight --wrapper "$W" --producers "$DD" --roster "$ROSTER" \\\n'
         f'  --refs "{REF_ROOT}" "${{RT[@]}}" --class-table "$CT" --endpoints "$EP" --sealed "$SEALED/preflight" \\\n'
         '  --s1-npz "$S1NPZ") || stop "the preflight"\n', 1),
        ('"$PYL" -I -B "$W/$HC/check_input_roots.py" "${TF[@]}" || stop "the committed tables\' --input-root pairs"\n',
         f'"$PYL" -I -B "$W/$HPP/check_input_roots_p.py" --ref-root "{REF_ROOT}" "${{TF[@]}}" '
         '|| stop "the committed tables\' --input-root pairs"\n', 1),
        ("\nJOB=$PW/job/sbatch_c.sh\n", "\nJOB=$PW/job/sbatch_part.sh\n", 1),
        ('cp "$W/$HC/sbatch_c.sh" "$JOB"', 'cp "$W/$HPP/sbatch_part.sh" "$JOB"', 1),
        ("awk -v f=\"$HC/sbatch_c.sh\"", "awk -v f=\"$HPP/sbatch_part.sh\"", 1),
        ('"$JOB" "$PW" "$M" main "$ROSTER" $TABLES)', '"$JOB" "$PW" "$M" main "$ROSTER" "$CT" "$EP" $TABLES)', 1),
        ('"$JOB" "$PW" "$M" repeat "$ROSTER" $TABLES)', '"$JOB" "$PW" "$M" repeat "$ROSTER" "$CT" "$EP" $TABLES)', 1),
    ], "login_c.sh")
    src, n = re.subn(r"# --- TABLES[^\n]*\n.*?# --- end TABLES\n", "", src, count=1, flags=re.S)
    if n != 1:
        raise SystemExit("REFUSED: login_c.sh has no TABLES block")
    src, n = re.subn(r'case "\$MODE" in\n  submit\) J=enspilotc;.*?\nesac\nDD=\$PW/deploy; W=\$DD/wrapper\n',
                     lambda m: modes, src, count=1, flags=re.S)
    if n != 1:
        raise SystemExit("REFUSED: login_c.sh has no mode block")
    sums = "".join(f"{d}  {f}\n" for f, d in bound_rows(generated).items())
    src, n = re.subn(r"(<<'SUMS'\n).*?(\nSUMS\n)", lambda m: m[1] + sums.rstrip("\n") + m[2], src, count=1, flags=re.S)
    if n != 1:
        raise SystemExit("REFUSED: login_c.sh has no SUMS heredoc")
    return src


#: {REF}'s expansion at login: run_pilot_part.py's --refs and check_input_roots_p.py's --ref-root (one value)
REF_ROOT = "$PW/refs"
REF_ATTEMPT = "data-central"


def roots_src():
    """check_input_roots_p.py: pilot-c's login gate on the tables' --input-root pairs, with the data central's fifth
    root (fix (a), {REF}) admitted on its expanded path. The re-smoke's login refused fix (a) at pilot-c's checker
    (ll5d-pilot-part-run-20261211/smoke-20261211T111700Z/s.out:90; the director's ruling, 2026-12-11)."""
    return subst((PILOT_C / "check_input_roots.py").read_text(), [
        ('"""The combined re-pilot\'s --input-root check',
         '"""GENERATED by ll5d-pilot-part-20261210/make_pilot_part.py from pilot-c-20261209/check_input_roots.py. The data\n'
         f'central\'s entry (attempt "{REF_ATTEMPT}") carries a fifth --input-root, "{{REF}}", the staged tape copy\'s directory\n'
         '(fix (a)), compared on its EXPANDED path: --ref-root, the login\'s $PW/refs, the value run_pilot_part.py gets as\n'
         '--refs. Every other entry still carries exactly the four stage roots, and every named path still lies inside them.\n'
         'Nothing else differs (the director\'s ruling, 2026-12-11: the re-smoke\'s login refused fix (a) at pilot-c\'s\n'
         'checker, ll5d-pilot-part-run-20261211/smoke-20261211T111700Z/s.out:90).\n\n'
         'The combined re-pilot\'s --input-root check', 1),
        ("    python3 -I -B check_input_roots.py TABLE.json [TABLE.json ...]\n",
         "    python3 -I -B check_input_roots_p.py --ref-root DIR TABLE.json [TABLE.json ...]\n", 1),
        ('ROOTS = [f"{STAGE}/inputs", f"{STAGE}/bank", f"{STAGE}/bank_detector", f"{STAGE}/inputs-flux"]\n',
         'ROOTS = [f"{STAGE}/inputs", f"{STAGE}/bank", f"{STAGE}/bank_detector", f"{STAGE}/inputs-flux"]\n'
         f'REF_ATTEMPT = "{REF_ATTEMPT}"\n', 1),
        ('def check_entry(cmd, label, attempt=None):\n'
         '    roots = option_values(cmd, "--input-root")\n'
         '    if roots != ROOTS:\n'
         '        raise Refused(f"{label}: --input-root is {roots}, not the stage roots {ROOTS}")\n',
         'def check_entry(cmd, label, attempt=None, ref_root=None):\n'
         '    roots = option_values(cmd, "--input-root")\n'
         '    want = ROOTS\n'
         '    if attempt is not None and attempt.get("attempt") == REF_ATTEMPT:\n'
         '        roots = [ref_root if r == "{REF}" else r for r in roots]   # {REF} expanded as the login expands it\n'
         '        want = ROOTS + [ref_root]\n'
         '    if roots != want:\n'
         '        raise Refused(f"{label}: --input-root is {roots}, not {want}")\n', 1),
        ("def check(files):\n    entries = paths = 0\n",
         "def check(files, ref_root):\n    entries = paths = centrals = 0\n", 1),
        ("                paths += check_entry(cmd, label, attempt)\n                entries += 1\n",
         "                paths += check_entry(cmd, label, attempt, ref_root)\n                entries += 1\n"
         "                centrals += attempt is not None and attempt.get(\"attempt\") == REF_ATTEMPT\n", 1),
        ('    if not entries:\n        raise Refused("no ensemble_data entry in the tables")\n',
         '    if centrals > 1:\n'
         '        raise Refused(f"{centrals} ensemble_data entries are the {REF_ATTEMPT}, not one")   # one {REF} reader\n'
         '    if not entries:\n        raise Refused("no ensemble_data entry in the tables")\n', 1),
        ('    files = sys.argv[1:] if argv is None else argv\n'
         '    if not files:\n'
         '        print("REFUSED: usage: check_input_roots.py TABLE.json [...]")\n'
         '        return 1\n'
         '    try:\n'
         '        entries, paths = check(files)\n',
         '    args = sys.argv[1:] if argv is None else argv\n'
         '    if len(args) < 3 or args[0] != "--ref-root":\n'
         '        print("REFUSED: usage: check_input_roots_p.py --ref-root DIR TABLE.json [...]")\n'
         '        return 1\n'
         '    ref_root, files = args[1], args[2:]\n'
         '    if not (ref_root.startswith("/") and not ref_root.startswith("//") and ref_root != "/"\n'
         '            and posixpath.normpath(ref_root) == ref_root\n'
         '            and "{" not in ref_root and "}" not in ref_root and not inside(ref_root)\n'
         '            and not any(r.startswith(ref_root + "/") for r in ROOTS)):\n'
         '        print(f"REFUSED: input roots: --ref-root {ref_root!r} is not an absolute normal directory apart from the stage roots")\n'
         '        return 1\n'
         '    try:\n'
         '        entries, paths = check(files, ref_root)\n', 1),
        ('    print(f"input roots: {entries} ensemble_data entries carry the {len(ROOTS)} stage roots; {paths} named paths inside")\n',
         '    print(f"input roots: {entries} ensemble_data entries carry the {len(ROOTS)} stage roots ({REF_ATTEMPT} also '
         '{{REF}} = {ref_root}); {paths} named paths inside")\n', 1),
    ], "check_input_roots.py")


S7_CHECK_TAR = '''

def check_tar(local, ref):
    """ll5d-pilot-part S7: the fetched tar against its archive record (size and md5), before any member is read."""
    if not isinstance(ref.get("tar_bytes"), int) or not re.fullmatch(r"[0-9a-f]{32}", str(ref.get("tar_md5"))):
        raise Refused(f"{ref['hpss_tar']}: no archive record (tar_bytes, tar_md5)")
    size, h = os.stat(local).st_size, hashlib.md5()
    with open(local, "rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
    if (size, h.hexdigest()) != (ref["tar_bytes"], ref["tar_md5"]):
        raise Refused(f"{local}: {size} bytes md5 {h.hexdigest()}; its archive record is {ref['tar_bytes']} bytes md5 "
                      f"{ref['tar_md5']}")
    print(f"tar {ref['hpss_tar']} bytes={size} md5={h.hexdigest()}: the archive record", flush=True)


def extract(local, ref, dest):
'''


def s7_refs_src():
    """pilot-20261208/pilot_refs.py (FROZEN) with ONE added check, check_tar, called right after each hsi get."""
    return subst((PILOT / "pilot_refs.py").read_text(), [
        ('"""Retrieve the pilot\'s tape references (members 5-7) before any job is submitted. Login node only (hsi).\n',
         '"""GENERATED by ll5d-pilot-part-20261210/make_pilot_part.py from pilot-20261208/pilot_refs.py: S7\'s tape input,\n'
         "S1\'s s1_assembly.npz (tables/s7-inputs.json). ONE check is added: right after each hsi get, the local tar\'s size\n"
         "and md5 must equal its archive record (tar_bytes, tar_md5, from the retention-20261110 hsi listing and hashcreate\n"
         "log) before any member is read (the director, 2026-12-10). pilot_refs.py\'s own docstring follows.\n\n"
         "Retrieve the pilot\'s tape references (members 5-7) before any job is submitted. Login node only (hsi).\n", 1),
        ("\n\ndef extract(local, ref, dest):\n", S7_CHECK_TAR, 1),
        ('                tars[ref["hpss_tar"]] = fetch(ref["hpss_tar"], a.work, a.hsi, len(tars))\n',
         '                tars[ref["hpss_tar"]] = fetch(ref["hpss_tar"], a.work, a.hsi, len(tars))\n'
         '                check_tar(tars[ref["hpss_tar"]], ref)\n', 1),
    ], "pilot_refs.py")


#: The fetch's body after the PW choice, which replaces pilot-c's (fetch_c.sh from `[ -d "$PW" ]` to its end) as ONE
#: change class. Reads 3-6 (codex-school2, 2026-12-11) found readers in it that could reach <PW>.sealed through a link
#: or another name already in PW, or that failed open; the director approved this body and ruled the class residual
#: after it (DESIGN.md "Read 6"). Every reader reads a present file only if it is regular with ONE name; a link, a
#: second name, a control-character name or a non-directory in the read set stops every log and record reader; every
#: failure is a FETCH-ERROR (RC 3); the manifest's status is its pipeline's, not its text.
FETCH_BODY_START = '[ -d "$PW" ] || { echo "STOP no $PW"; exit 2; }\n'
FETCH_BODY = r"""[ -L "$PW" ] && { echo "STOP $PW is a link: nothing under it is read"; exit 2; }
[ -d "$PW" ] || { echo "STOP no $PW"; exit 2; }
echo "host=$(hostname) start=$(date -u +%FT%TZ)"
RC=0
fail() { printf 'FETCH-ERROR %s\n' "$*"; RC=3; }
present() { [ -e "$1" ] || [ -L "$1" ]; }
# one F: F is a regular file, not a link, with exactly one name (find must succeed AND print it)
one() { local n; [ -f "$1" ] && [ ! -L "$1" ] && n=$(find "$1" -maxdepth 0 -links 1 -print) && [ "$n" = "$1" ]; }
ids=
for k in main repeat; do
  j=$PW/$k.jobid
  present "$j" || { echo "$k job: none recorded (partial submit)"; continue; }
  one "$j" || { fail "$k.jobid is a link, has another name or is not a regular file; not read"; continue; }
  id=$(cat "$j") || { fail "cat $k.jobid"; continue; }
  [[ $id =~ ^[0-9]+$ ]] || { fail "$k.jobid does not hold one job id"; continue; }
  ids=${ids:+$ids,}$id; echo "$k job $id"
done
if [ -n "$ids" ]; then
  echo "== sacct $ids"
  sacct -j "$ids" -P -o JobID,JobName,State,ExitCode,Start,End,ElapsedRaw,NodeList,MaxRSS,AllocTRES || fail "sacct rc $?"
fi
# the gate: nothing below reads a log or record if the read set holds a link, another name of a file, a
# control-character name, or a non-directory where logs/main/repeat must be (each listed, %q-escaped)
bad=
for r in logs main repeat; do
  p=$PW/$r
  if [ -L "$p" ]; then bad="$bad$p (a link)"$'\n'; continue; fi
  present "$p" || continue
  [ -d "$p" ] || { bad="$bad$p (not a directory)"$'\n'; continue; }
  l=$(find -P "$p" \( -type l -o \( ! -type d -links +1 \) -o -name '*[[:cntrl:]]*' \) -print0 |
      while IFS= read -r -d '' x; do printf '%q\n' "$x"; done; exit "${PIPESTATUS[0]}") \
    || { fail "the scan of $r failed"; l="(the scan of $r failed)"; }
  bad="$bad${l:+$l$'\n'}"
done
for q in main/logs main/logs-table main/rerun repeat/logs repeat/logs-table repeat/rerun; do
  { [ -L "$PW/$q" ] || ! present "$PW/$q" || [ -d "$PW/$q" ]; } || bad="$bad$PW/$q (not a directory)"$'\n'
done
if [ -n "$bad" ]; then
  fail "links, other names, odd names or non-directories in the read set (below): no log or record is read"
  printf '%s' "$bad"
else
show() {
  one "$1" || { fail "$1 is not a regular single-name file; not read"; return; }
  local d s
  { d=$(sha256sum < "$1") && s=$(wc -c < "$1"); } || { fail "hash or size of $1"; return; }
  echo "== FILE $1 sha256=${d%% *} bytes=${s//[[:space:]]/}"; cat "$1" || fail "cat $1"; echo
}
tl() {  # tl N FILE LABEL
  one "$2" || { fail "$3 is not a regular single-name file; not read"; return; }
  echo "== TAIL $3"; tail -n "$1" "$2" || fail "tail $3"
}
for f in "$PW"/logs/*.out "$PW"/logs/*.log "$PW"/main/pilot-run.json "$PW"/repeat/pilot-run.json "$PW"/repeat/c-repeat.json \
         "$PW"/main/relocation.json "$PW"/repeat/relocation.json "$PW"/main/rerun/*.json "$PW"/repeat/rerun/*.json; do
  present "$f" && show "$f"
done
for pass in main repeat; do
  for d in "$PW/$pass"/*/; do
    present "${d%/}" || continue
    a=${d%/}; a=${a##*/}
    case "$a" in logs|logs-table|table|rerun) continue ;; esac
    for f in run.json STOP.json ensemble_data.done SHA256SUMS; do present "$d$f" && show "$d$f"; done
    for q in ensemble-union product product/ensemble-union; do      # read 7: a record parent that is not a directory
      { ! present "$d$q" || { [ -d "$d$q" ] && [ ! -L "$d$q" ]; }; } || fail "$pass/$a/$q is not a directory; its records are not read"
    done
    for f in "$d"ensemble-union/RUN-*.json "$d"ensemble-union/STOP-*.json "$d"product/ensemble-union/STOP-*.json "$d"atime-*.json; do
      present "$f" && show "$f"
    done
    present "$PW/$pass/logs/$a.err" && tl 80 "$PW/$pass/logs/$a.err" "$pass/logs/$a.err"
    present "$PW/$pass/logs/$a.out" && tl 20 "$PW/$pass/logs/$a.out" "$pass/logs/$a.out"
  done
  # an attempt that stopped before making its directory leaves only logs/<attempt>.err (smoke 62995317)
  for f in "$PW/$pass"/logs/*.err; do
    present "$f" || continue; a=${f##*/}; a=${a%.err}
    [ -d "$PW/$pass/$a" ] && continue
    tl 80 "$f" "$pass/logs/$a.err (no attempt directory)"
    present "${f%.err}.out" && tl 20 "${f%.err}.out" "$pass/logs/$a.out"
  done
  present "$PW/$pass/logs-table/make-table.err" && tl 80 "$PW/$pass/logs-table/make-table.err" "$pass/logs-table/make-table.err"
done
fi
echo "== MANIFEST (every file under PW except the deploy; a file with another name is listed, not hashed)"
man=$(
  find "$PW" -path "$PW/deploy" -prune -o -type f -print0 | sort -z | (   # a subshell even under lastpipe (read 7)
    bad=0
    while IFS= read -r -d '' p; do
      rel=${p#"$PW"/}
      if [[ $rel == *[[:cntrl:]]* ]]; then
        printf 'FETCH-ERROR a file name holds a control character, not hashed: %q\n' "$rel"; bad=1; continue
      fi
      n=$(find "$p" -maxdepth 0 -links 1 -print) || { echo "FETCH-ERROR the link count of $rel"; bad=1; continue; }
      if [ "$n" != "$p" ]; then printf 'not-hashed\t-\t%s\t(the file has another name)\n' "$rel"; continue; fi
      { d=$(sha256sum < "$p") && s=$(wc -c < "$p"); } || { echo "FETCH-ERROR hash or size of $rel"; bad=1; continue; }
      printf '%s\t%s\t%s\n' "${d%% *}" "${s//[[:space:]]/}" "$rel"
    done
    exit $bad
  )
  st=("${PIPESTATUS[@]}")
  [ "${st[0]}" = 0 ] || echo "FETCH-ERROR find rc ${st[0]}"
  [ "${st[1]}" = 0 ] || echo "FETCH-ERROR sort rc ${st[1]}"
  [ "${st[0]}${st[1]}${st[2]}" = 000 ]
) || fail "the manifest is incomplete (its FETCH-ERROR lines follow)"
printf '%s\n' "$man"
echo "end=$(date -u +%FT%TZ) rc=$RC"
exit $RC
"""


def fetch_src():
    src = (PILOT_C / "fetch_c.sh").read_text()
    body = src[src.index(FETCH_BODY_START):]
    if src.count(FETCH_BODY_START) != 1 or not body.endswith('echo "end=$(date -u +%FT%TZ) rc=$RC"\nexit $RC\n'):
        raise SystemExit("REFUSED: fetch_c.sh's body is not the one FETCH_BODY replaces")
    return subst(src, [
        ("# The COMBINED re-pilot's fetch (saul), sent on stdin by connect_c.sh as `bash -s fetch submit|smoke`. GENERATED\n"
         "# by pilot-c-20261209/make_pilot_c.py from pilot-20261208/pilot_fetch.sh: only the choice of PW differs.",
         "# The LL5D pilot part's fetch (saul), sent on stdin by connect_part.sh as `bash -s fetch submit|smoke`. GENERATED\n"
         "# by ll5d-pilot-part-20261210/make_pilot_part.py from pilot-c-20261209/fetch_c.sh: the PWs; each pass's\n"
         "# relocation.json and rerun/*.json are printed too. The sealed directory <PW>.sealed lies outside PW and is never\n"
         "# read or listed (ENSEMBLE :648, sealed until the bind). The body after the PW choice is make_pilot_part.py's\n"
         "# FETCH_BODY (reads 3-6; DESIGN.md \"Read 6\").", 1),
        ("  submit) PW=/pscratch/sd/j/josephrb/ensemble-pilot-c-20261209 ;;\n"
         "  smoke)  PW=/pscratch/sd/j/josephrb/ensemble-pilot-c-resmoke-20261210 ;;\n",
         f"  submit) PW=/pscratch/sd/j/josephrb/{PW_SUBMIT} ;;\n  smoke)  PW=/pscratch/sd/j/josephrb/{PW_SMOKE} ;;\n", 1),
        (body, FETCH_BODY, 1),
    ], "fetch_c.sh")


LOCK_LINE = ('[ -f "$LOCK" ] && /usr/bin/grep -qx "token=$TOKEN" "$LOCK" || '
             '{ echo "REFUSED: no held cov2d window with token $TOKEN"; exit 3; }\n')
#: register L06 (the director, 2026-12-11), read 8 B1 and read 9 B1: before a SMOKE connect, this checkout is M's tree (HEAD
#: is M, nothing changed or untracked) and the generator's check (login_gates) passes on it. A submit skips it: exit 8
#: binds the submit to the smoke's M, where this gate ran (the director's ruling on read 9, 2026-12-11). ADVISORY: the
#: NERSC login's own gates still fail closed; this spends no window on a refusal that committed files already decide.
CONNECT_GATE = r"""if [ "$MODE" = smoke ]; then
  # register L06 (the director, 2026-12-11): every login gate that depends only on committed files runs HERE, before a
  # smoke connect (make_pilot_part.py --check: login_gates replays the rendered login), on M's own tree (read 9 B1:
  # HEAD is M and the checkout is clean, so every input of the check is M's); the login, the fetch and this launcher
  # hashed here and at M against their pins, and the login's bound rows here. The re-smoke spent a window on such a gate.
  g9() { echo "REFUSED: the generator check: $*"; exit 9; }
  GROOT=$(cd "$REPOROOT" && pwd -P) || g9 "no repo root $REPOROOT"
  GREL=${HERE#"$GROOT"/}
  [ "$GREL" != "$HERE" ] || g9 "$HERE is not under $GROOT"
  head=$("$GIT" -C "$GROOT" rev-parse HEAD) || g9 "git rev-parse failed"
  [ "$head" = "$M" ] || g9 "the checkout is at $head, not M $M"
  dirty=$("$GIT" -C "$GROOT" status --porcelain --untracked-files=all) || g9 "git status failed"
  [ -z "$dirty" ] || g9 "the checkout is not clean: ${dirty:0:300}"
  # read 10 #2: status omits ignored files; an ignored copy of an input M lacks would feed --check. The generator's
  # unbound inputs lie under the 5d-community tree (the bound rows are hashed below).
  ign=$("$GIT" -C "$GROOT" status --porcelain --ignored --untracked-files=all -- "${GREL%/*/*}") || g9 "git status --ignored failed"
  [ -z "$ign" ] || g9 "ignored or untracked files under ${GREL%/*/*}: ${ign:0:300}"
  for pin in "login_part.sh $SL_SHA" "fetch_part.sh $SF_SHA" "connect_part.sh ${l%% *}"; do
    f=${pin% *}; want=${pin#* }
    s=$(shasum -a 256 "$HERE/$f") || g9 "cannot hash $f"
    [ "${s%% *}" = "$want" ] || g9 "$f here is ${s%% *}, not its pin $want"
    "$GIT" -C "$GROOT" cat-file blob "$M:$GREL/$f" >| "$SNAPDIR/blob" || g9 "$f is not a file at M"
    s=$(shasum -a 256 "$SNAPDIR/blob") || g9 "cannot hash $f at M"
    [ "${s%% *}" = "$want" ] || g9 "$f at M is ${s%% *}, not its pin $want"
  done
  brows=$(/usr/bin/awk '/^cat > .*bound[.]sha256.* <<.SUMS.$/ {on=1; next} /^SUMS$/ {on=0} on' "$SNAP") || g9 "awk failed"
  nb=0
  while read -r want rel; do
    [[ $want =~ ^[0-9a-f]{64}$ ]] && [ -n "$rel" ] || g9 "a malformed bound row [$want $rel]"
    s=$(shasum -a 256 "$GROOT/$rel") || g9 "cannot hash $rel"
    [ "${s%% *}" = "$want" ] || g9 "$rel here is ${s%% *}, not the bound $want"
    nb=$((nb + 1))
  done <<< "$brows"
  [ "$nb" -gt 0 ] || g9 "the login snapshot binds no file"
  gc=$("$PYC" -I -B "$HERE/make_pilot_part.py" --check 2>&1); rc=$?
  last=$(printf '%s\n' "$gc" | /usr/bin/tail -n 1)
  [ "$rc" -eq 0 ] && [ "$last" = "CHECK PASS" ] || g9 "make_pilot_part.py --check rc $rc: ${gc:$(( ${#gc} > 600 ? ${#gc} - 600 : 0 ))}"
  echo "generator check: $(printf '%s\n' "$gc" | /usr/bin/grep -c '^login gate .*: PASS$') login gates PASS on M's clean checkout; $nb bound files, the login, the fetch and this launcher are their pins here and at M"
fi
"""


def connect_src(login_sha, fetch_sha):
    src = subst((PILOT_C / "connect_c.sh").read_text(), [
        ("# The COMBINED re-pilot's laptop launcher: ONE attached connect to saul per call. GENERATED by\n"
         "# pilot-c-20261209/make_pilot_c.py from pilot-20261208/connect_pilot.sh.\n"
         "#   connect_c.sh <sha256 of this file named in the GO> <cov2d window token> submit|smoke <M> [--check-only]\n"
         "#   connect_c.sh <sha256 of this file named in the GO> <cov2d window token> fetch submit|smoke [--check-only]\n"
         "# submit|smoke sends login_c.sh as `bash -s <M> submit|smoke` (the deploy at M, the gates, the two sbatch jobs); fetch\n"
         "# sends fetch_c.sh as",
         "# The LL5D pilot part's laptop launcher: ONE attached connect to saul per call. GENERATED by\n"
         "# ll5d-pilot-part-20261210/make_pilot_part.py from pilot-c-20261209/connect_c.sh: the names, the OUT root and the\n"
         "# blinding scan's table directories differ.\n"
         "#   connect_part.sh <sha256 of this file named in the GO> <cov2d window token> submit|smoke <M> [--check-only]\n"
         "#   connect_part.sh <sha256 of this file named in the GO> <cov2d window token> fetch submit|smoke [--check-only]\n"
         "# submit|smoke sends login_part.sh as `bash -s <M> submit|smoke` (the deploy at M, the gates, the two sbatch jobs); fetch\n"
         "# sends fetch_part.sh as", 1),
        ("\nOUTROOT=/Users/josephbailey/ibu-chi-data/ensemble-pilot-c\n", f"\nOUTROOT={OUTROOT}\n", 1),
        ("\nSTAT=/usr/bin/stat\n", f"\nSTAT=/usr/bin/stat\nPYC={PYC}\n", 1),
        (LOCK_LINE, LOCK_LINE + CONNECT_GATE, 1),
        ("\nSL=$HERE/login_c.sh\nSF=$HERE/fetch_c.sh\n", "\nSL=$HERE/login_part.sh\nSF=$HERE/fetch_part.sh\n", 1),
        ('on && (index($2, "/pilot-20261208/tables/") || index($2, "/pilot-20261208/lr/") || index($2, "/pilot-c-20261209/tables/"))',
         'on && (index($2, "/pilot-20261208/tables/") || index($2, "/pilot-c-20261209/tables/") || '
         'index($2, "/ll5d-launch-20261209/tables/") || index($2, "/ll5d-pilot-part-20261210/tables/"))', 1),
    ], "connect_c.sh")
    for key, value in (("SL_SHA", login_sha), ("SF_SHA", fetch_sha)):
        src, n = re.subn(rf"^{key}=.*$", f"{key}={value}", src, count=1, flags=re.M)
        if n != 1:
            raise SystemExit(f"REFUSED: connect_c.sh has no {key}= line")
    return src


def producer_ancestor(repo, commit):
    """L4: is the producer commit in the login's clone? The login clones $URL whole and checks out M. An ancestor of
    HEAD (M at the smoke's connect) is there (read 9 B2). A commit outside M's history is there if a branch of the
    published repository contains it, so one on a remote-tracking ref passes with a note: refusing it would block a
    legitimate smoke (read 10 #1), and this check is advisory (the director, read 9). Returns (refusal or None, note)."""
    import subprocess
    ty = subprocess.run(["git", "-C", str(repo), "cat-file", "-t", commit], capture_output=True, text=True, timeout=60)
    if ty.returncode != 0 or ty.stdout.strip() != "commit":
        return f"{commit} is not a commit in this checkout", ""
    anc = subprocess.run(["git", "-C", str(repo), "merge-base", "--is-ancestor", commit, "HEAD"], capture_output=True,
                         text=True, timeout=120)
    if anc.returncode == 0:
        return None, ""
    if anc.returncode != 1:
        return f"{commit}: git merge-base failed rc {anc.returncode}: {anc.stderr.strip()[-200:]}", ""
    refs = subprocess.run(["git", "-C", str(repo), "for-each-ref", "--contains", commit, "--format=%(refname)",
                           "refs/remotes/origin"], capture_output=True, text=True, timeout=120)
    if refs.returncode == 0 and refs.stdout.split():
        return None, f"{commit[:12]} is outside HEAD's history, on {refs.stdout.split()[0]}"
    return f"{commit} is neither an ancestor of HEAD nor on a remote-tracking ref (M's clone may not have it)", ""


def login_gates(out):
    """Register L06 (the director, 2026-12-11): every gate of login_part.sh that depends only on committed files, run here
    by REPLAYING the rendered login's own lines in bash (read 8 M3), so `--check` (connect_part.sh runs it before every
    submit or smoke connect) refuses what the login would. Each gate prints one `login gate <name>: PASS` line; any
    refusal raises SystemExit. Not here, because they need NERSC state: squeue, sacct, iris, quota, the PW and sealed
    reservation, the clone and its cleanliness, the bound-blob check of the clone (the connect checks the same rows in
    its checkout and at M), the producer worktrees, S7's tape input, the preflight's staged reads, the flux file, the
    tape references, the job copy's write, sbatch and its checks.

    L1  the constants block (login start through "the table commits are not filled"), replayed for each mode.
    L2  the table stanza (after "bound blobs differ" through the PRODUCERS listing), replayed with the deploy pointed
        at this checkout and PW at a scratch dir: the class table and the pilot part's tables regenerated and checked
        against their SHA256SUMS by the login's own commands (sha256sum, or shasum -a 256 where macOS has no sha256sum),
        one digest per table, TF/RT, the --input-root line, the producer listing.
    L3  the --input-root line again with each mode's real PW (from L1) and L2's TF; --ref-root, the preflight's
        --refs and pilot_refs.py's --dest are one directory.
    L4  each listed producer commit is an ancestor of HEAD, or else on a remote-tracking ref (producer_ancestor).
    L5  the job script's lines (JOB= through "the job script copy is not the bound one"), replayed against the login's
        bound.sha256 heredoc: one bound digest, and it is the committed sbatch_part.sh.
    L6  ROSTER (from L1) is the tables' attempts, each once (the preflight's exact-roster check, on committed files).
    """
    import shutil
    import subprocess
    import tempfile
    login = out["login_part.sh"].decode()

    def refuse(why):
        raise SystemExit(f"REFUSED: login gate {why}")

    def run(argv, what, **kw):
        try:
            r = subprocess.run(argv, capture_output=True, text=True, timeout=900, **kw)
        except (OSError, subprocess.SubprocessError) as exc:
            refuse(f"{what}: {exc}")
        if r.returncode != 0:
            refuse(f"{what}: rc {r.returncode}: {(r.stdout + r.stderr)[-600:]}")
        return r.stdout

    sentinel = f"REPLAY-END {os.urandom(8).hex()}"

    def replay(script, args, what, env):
        """bash runs `script` (a slice of the rendered login) under `env` alone; it must reach the sentinel, exit 0, and
        print no STOP line, in a subshell or not (read 9 M4)"""
        try:
            r = subprocess.run(["/bin/bash", "--norc", "--noprofile", "-c", script + f'\necho "{sentinel}"\n', "login",
                                *args], capture_output=True, text=True, timeout=900, env=env)
        except (OSError, subprocess.SubprocessError) as exc:
            refuse(f"{what}: {exc}")
        if r.returncode != 0:
            refuse(f"{what}: rc {r.returncode}: {(r.stdout + r.stderr)[-600:]}")
        got = r.stdout
        lines_ = got.splitlines()
        stops = [l for l in lines_ + r.stderr.splitlines() if l.startswith("STOP")]   # stderr too (read 10 #3)
        if stops or not lines_ or lines_[-1] != sentinel or lines_.count(sentinel) != 1:
            refuse(f"{what}: STOP {stops[:3]} or no single sentinel at the end: {got[-400:]}")
        return got

    def region(first, last):
        """the full lines strictly after `first` through strictly before `last`: both unique, in order, non-empty"""
        a, b = at(first), at(last)
        if b <= a + 1:
            refuse(f"the region after {first!r} and before {last!r} is empty or out of order ({a}, {b})")
        return "\n".join(lines[a + 1:b])

    def at(line):
        """the index of the login's one full line `line`"""
        lines = login.split("\n")
        hits = [k for k, l in enumerate(lines) if l == line]
        if len(hits) != 1:
            refuse(f"the login has {len(hits)} lines {line!r}")
        return hits[0]

    def values(text):
        vals = {}
        for l in text.splitlines():
            k, _, v = l.partition("=")
            vals[k] = v
        return vals

    lines = login.split("\n")
    head = "\n".join(lines[:at('[[ $COMMIT =~ ^[0-9a-f]{40}$ && $PRODUCER =~ ^[0-9a-f]{40}$ ]] || '
                                 '{ echo "STOP the table commits are not filled"; exit 2; }') + 1])
    show = ("\nprintf '%s\\n' \"PW=$PW\" \"P=$P\" \"COMMIT=$COMMIT\" \"PRODUCER=$PRODUCER\" \"ROSTER=$ROSTER\" "
            "\"HPP=$HPP\" \"HL=$HL\" \"HC=$HC\"\n")
    m = run(["git", "-C", str(REPO), "rev-parse", "HEAD"], "L1 HEAD").strip()
    gitdir = os.path.dirname(shutil.which("git") or "/usr/bin/git")
    base = {"PATH": f"{gitdir}:/usr/bin:/bin", "LC_ALL": "C", "HOME": "/nonexistent"}   # env -i: no BASH_ENV, no ENV
    modes = {mode: values(replay(head + show, [m, mode], f"L1 the constants block ({mode})", base).rsplit("\n", 2)[0])
             for mode in ("smoke", "submit")}
    for mode, v in modes.items():
        if not (re.fullmatch(r"/\S+", v.get("PW", "")) and v.get("HPP") == REL):
            refuse(f"L1 the constants block ({mode}): PW {v.get('PW')!r}, HPP {v.get('HPP')!r}")
    if len({(v["COMMIT"], v["PRODUCER"], v["ROSTER"], v["HL"], v["HC"]) for v in modes.values()}) != 1:
        refuse("L1 the constants block: the modes differ outside PW")
    c = modes["smoke"]
    out_lines = ["login gate L1 the constants block replayed (smoke, submit): PASS"]
    stanza = region('(cd "$W" && sha256sum -c "$PW/bound.sha256") || stop "bound blobs differ"', "for c in $PRODUCERS; do")
    if re.search(r"^\s*(git|sbatch|scancel|scontrol|rm|mv|hsi|htar)\b", stanza, flags=re.M):
        refuse("L2 the table stanza runs a command this replay must not")
    with tempfile.TemporaryDirectory(prefix="pp-gates-") as d:
        d = Path(d)
        env = dict(base)
        if not shutil.which("sha256sum", path=base["PATH"]):
            (d / "bin").mkdir()
            (d / "bin/sha256sum").write_text('#!/bin/bash\nexec /usr/bin/shasum -a 256 "$@"\n')
            (d / "bin/sha256sum").chmod(0o755)
            env["PATH"] = f"{d / 'bin'}:{env['PATH']}"
        pw = d / "pw"
        pw.mkdir()
        pre = ('stop() { echo "STOP $*"; exit 2; }; W=$1; PW=$2; PYL=$3; HPP=$4; HL=$5; HC=$6; COMMIT=$7; '
               'PRODUCER=$8\n')
        post = ("\nprintf 'TFN=%s\\n' \"${#TF[@]}\"; [ \"${#TF[@]}\" -eq 0 ] || printf 'TF=%s\\n' \"${TF[@]}\"; "
                "printf 'PRODUCERS=%s\\n' \"$PRODUCERS\"\n")
        got = replay(pre + stanza + post, [str(REPO), str(pw), sys.executable, c["HPP"], c["HL"], c["HC"], c["COMMIT"],
                                           c["PRODUCER"]], "L2 the table stanza", env)
        tf = [l[3:] for l in got.splitlines() if l.startswith("TF=")]
        tfn = [l[4:] for l in got.splitlines() if l.startswith("TFN=")]
        producers = [l[10:] for l in got.splitlines() if l.startswith("PRODUCERS=")]
        if (tfn != [str(len(tf))] or not tf or "" in tf or len(set(tf)) != len(tf) or len(producers) != 1
                or not producers[0].split()):
            refuse(f"L2 the table stanza: TF {tf} (count {tfn}), PRODUCERS {producers}")
        out_lines.append(f"login gate L2 the table stanza replayed ({len(tf)} table, {len(producers[0].split())} "
                         "producers): PASS")
        roots = [l for l in lines if l.startswith('"$PYL" -I -B "$W/$HPP/check_input_roots_p.py" ') and "|| stop" in l]
        if len(roots) != 1:                    # a commented-out line is no roots line (read 9 M4)
            refuse(f"L3 the --input-root line: {len(roots)} lines")
        ref_root = re.findall(r'--ref-root "([^"]+)"', roots[0])
        pre_refs = re.findall(r'--refs "([^"]+)" "\$\{RT\[@\]\}"', login)
        dest = re.findall(r'pilot_refs\.py" "\$\{RT\[@\]\}" --dest "([^"]+)"', login)
        if not (len(ref_root) == len(pre_refs) == len(dest) == 1 and ref_root[0] == pre_refs[0] == dest[0]):
            refuse(f"L3 --input-root pairs: --ref-root {ref_root}, the preflight's --refs {pre_refs} and pilot_refs.py's "
                   f"--dest {dest} are not one directory")
        for mode, v in modes.items():
            replay('stop() { echo "STOP $*"; exit 2; }; W=$1; HPP=$2; PW=$3; PYL=$4; shift 4; TF=("$@"); ' + roots[0],
                   [str(REPO), v["HPP"], v["PW"], sys.executable, *tf], f"L3 --input-root pairs ({mode} PW {v['PW']})",
                   env)
        out_lines.append("login gate L3 --input-root pairs (each mode's PW; --ref-root = --refs = --dest): PASS")
        notes = []
        for commit in producers[0].split():
            why, note = producer_ancestor(REPO, commit)
            if why:
                refuse(f"L4 producer commits: {why}")
            notes += [note] if note else []
        out_lines.append(f"login gate L4 producer commits in M's clone ({len(producers[0].split())}"
                         f"{'; ' + '; '.join(notes) if notes else ', all ancestors of HEAD'}): PASS")
        j0 = at("JOB=$PW/job/sbatch_part.sh")
        j1 = at('[[ $want =~ ^[0-9a-f]{64}$ ]] && [ "$(sha256sum "$JOB" | cut -d\' \' -f1)" = "$want" ] '
                '|| stop "the job script copy is not the bound one"')
        if j1 != j0 + 3:
            refuse(f"L5 the job script's lines are not the four-line copy-and-check block ({j0}, {j1})")
        job = "\n".join(lines[j0:j1 + 1])
        s0 = at("cat > \"$PW/bound.sha256\" <<'SUMS'")
        s1 = [k for k in range(s0 + 1, len(lines)) if lines[k] == "SUMS"]
        if not s1 or s1[0] == s0 + 1:
            refuse("L5 the bound.sha256 heredoc has no body or no end")
        (pw / "job").mkdir()
        (pw / "bound.sha256").write_text("\n".join(lines[s0 + 1:s1[0]]) + "\n")
        replay('stop() { echo "STOP $*"; exit 2; }; W=$1; PW=$2; HPP=$3\n' + job, [str(REPO), str(pw), c["HPP"]],
               "L5 the job script's bound digest", env)
        out_lines.append("login gate L5 the job script's bound digest replayed: PASS")
        roster = c["ROSTER"].split(",")
        attempts = [a["attempt"] for f in tf for a in json.loads(Path(f).read_text())["attempts"]]
        if sorted(roster) != sorted(attempts) or len(set(roster)) != len(roster):
            refuse(f"L6 ROSTER {roster} is not the tables' attempts {attempts}")
        out_lines.append(f"login gate L6 ROSTER is the tables' {len(roster)} attempts: PASS")
    return out_lines


REGENERATED = ("tables/endpoints.json", "tables/pilot-part-members.json", "tables/s7-inputs.json")
COMMITTED = ("tables/central/argv.json", "run_pilot_part.py", "s7_refs.py", "check_input_roots_p.py", "sbatch_part.sh",
             "login_part.sh", "fetch_part.sh", "connect_part.sh")


def build():
    used = sorted({PW_SUBMIT, PW_SMOKE} & USED_PW)
    if used or PW_SUBMIT == PW_SMOKE:
        raise SystemExit(f"REFUSED: work dir {used or PW_SMOKE} already exists on pscratch or is shared by both modes")
    out = tables()
    out["run_pilot_part.py"] = run_src()
    out["s7_refs.py"] = s7_refs_src().encode()
    out["check_input_roots_p.py"] = roots_src().encode()
    sums = "".join(f"{sha(out[rel])}  {rel.removeprefix('tables/')}\n" for rel in REGENERATED)
    out["tables/SHA256SUMS"] = sums.encode()
    out["sbatch_part.sh"] = sbatch_src().encode()
    out["login_part.sh"] = login_src({rel: out[rel] for rel in ("run_pilot_part.py", "s7_refs.py", "sbatch_part.sh",
                                                                "check_input_roots_p.py", "tables/SHA256SUMS",
                                                                "tables/central/argv.json")}).encode()
    out["fetch_part.sh"] = fetch_src().encode()
    out["connect_part.sh"] = connect_src(sha(out["login_part.sh"]), sha(out["fetch_part.sh"])).encode()
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    mode = ap.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check", action="store_true", help="exit 1 if a committed file would change")
    mode.add_argument("--write", action="store_true", help="write the committed files (argv.json, SHA256SUMS)")
    mode.add_argument("--out", type=Path, help="write the regenerated tables here, checked against SHA256SUMS")
    a = ap.parse_args(argv)
    out = build()
    committed = (*COMMITTED, "tables/SHA256SUMS")
    drift = [rel for rel in committed if not (HERE / rel).is_file() or (HERE / rel).read_bytes() != out[rel]]
    if a.check:
        for rel in drift:
            print(f"DRIFT {rel}")
        gates_ok = False
        if not drift:   # the login gates read the committed files: only meaningful when they are this generation
            try:
                for line in login_gates(out):
                    print(line)
                gates_ok = True
            except SystemExit as exc:
                print(exc)
        print("CHECK", "PASS" if gates_ok else "FAIL")
        return 0 if gates_ok else 1
    if a.write:
        for rel in drift:
            (HERE / rel).parent.mkdir(parents=True, exist_ok=True)
            (HERE / rel).write_bytes(out[rel])
            if rel.endswith(".sh"):
                (HERE / rel).chmod(0o755)
            print(f"wrote {rel} {sha(out[rel])}")
        return 0
    if drift:
        print(f"REFUSED: the committed {drift} differ from this generation", file=sys.stderr)
        return 2
    targets = [a.out / Path(rel).name for rel in REGENERATED]
    if any(t.exists() for t in targets):
        print(f"REFUSED: refusing to overwrite {[str(t) for t in targets if t.exists()]}", file=sys.stderr)
        return 2
    a.out.mkdir(parents=True, exist_ok=True)
    for rel, t in zip(REGENERATED, targets):
        t.write_bytes(out[rel])
    print(json.dumps({"tables": "PASS", **{Path(rel).name: sha(out[rel]) for rel in REGENERATED}}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
