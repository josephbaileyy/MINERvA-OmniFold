"""The LL5D data-central M' check's generator (fs4-readout, 2026-12-13; README.md is the spec and its rulings).

Every derived file is written here from committed sources, by exact substitutions whose counts are asserted (the
pilot part's ``make_pilot_part.py`` precedent). The substitution lists ARE the allowlist of change classes: the test
re-derives each file and refuses any other byte. Nothing below types a digest, a commit or an identity that a
committed file states: each is parsed from its source, and the source is named.

* ``tables/code-delta.json`` (committed): the declared producer code delta. OLD is the producer commit RS4's data
  central ran (pilot-c's m1-float32 row, ``producer_commit``); NEW is M' (``ens_ll5d_cbind.MPRIME``, tier3's
  constant for the KNOWN_ISSUES 113 merge). For each ``.py`` file RS4's reference records (``reference_code_sha256``
  in RS4's main data-central run.json, printed in the committed fetch), the sha256 of ``git show OLD:path`` must be
  the recorded digest; a file whose ``git show NEW:path`` differs is a delta row, the others are ``unchanged`` rows.
  The director's count is asserted: 5 rows. RS4's ``product_identity_sha256`` (main and repeat, equal) is parsed from
  the same fetch, each run.json block checked against the sha256 and size its header prints.
* ``tables/dc-members.json`` (REGENERATED at the login, never committed; only its sha256 in ``tables/SHA256SUMS``):
  ONE attempt, the pilot part's own data-central row (``make_pilot_part.central_row``, imported) with these changes:
  its cmd runs ``ens_data_delta.py`` with the code-delta table, its sha256 and RS4's identity, then ``--`` and the
  row's ensemble_data argv unchanged; its ``producer_commit`` is NEW; its ``code_sha256`` the same files at NEW;
  its ``inputs_sha256`` also binds the entrypoint and the code-delta table. Its argv file is the pilot part's
  committed ``tables/central/argv.json`` (checked equal to its derivation), not a copy. pilot-c's table step, fence
  and staging are carried unchanged.
* ``check_input_roots_dc.py``: the pilot part's ``check_input_roots_p.py`` with one change class: a command that
  runs ``ens_data_delta.py`` is checked as the ensemble_data entry its argv after ``--`` is.
* ``sbatch_dc.sh``, ``login_dc.sh``, ``fetch_dc.sh``, ``connect_dc.sh``: the pilot part's generated scripts with
  substitutions (asserted counts): one mode ``run``; the driver is pilot-c's FROZEN ``run_pilot_c.py``, unchanged
  (S2-S9 serve only ll5d_b attempts: S4 and S9 refuse a roster with none); no class table, endpoints, sealed
  directory or S7 input; the job's TL 00:45:00.

``--check`` writes nothing; it exits 1 if a committed file would change or a login gate refuses (``login_gates``:
the login's committed-file gates replayed in bash, L1-L7). ``--out DIR`` writes the regenerated table into DIR
(refusing an existing file) after checking the committed files are this generation.

    python3 -I -B make_dc.py [--check | --write | --out DIR]
"""
import argparse
import hashlib
import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path

sys.dont_write_bytecode = True

HERE = Path(__file__).resolve().parent
ENS = HERE.parent
REPO = HERE.parents[6]
REL = HERE.relative_to(REPO).as_posix()
PP = ENS / "ll5d-pilot-part-20261210"
PILOT_C = ENS / "pilot-c-20261209"
PILOT = ENS / "pilot-20261208"
RS4 = ENS / "ll5d-pilot-part-run-20261211/fetch-smoke-20261212T054149Z/s.out"
#: the committed RS4 fetch's sha256 (read 3 finding 5): its records are the frozen inputs; a regenerated or edited
#: copy is refused
RS4_SHA256 = "7cbe6a1b54557942e7685ccaa1f348f97839e05ea083c12adee5e047c35372ae"
CBIND = REPO / "nd-unfolding/ensemble/fixval/ens_ll5d_cbind.py"
N_DELTA = 5                         # the director's count, 2026-12-12: five files differ abdc88c5 -> a4fde1d9
PW = "/pscratch/sd/j/josephrb/ensemble-ll5d-datacentral-mprime-20261213"
JOB = "ensdcm"
TL = "00:45:00"
THIS = "1.5"                        # node-h: 2 jobs x 1 node x TL
NEED_KIB = 10485760                 # 10 GiB: one 1.1 GB table, 2 x one product, its column and side file
OUTROOT = "/Users/josephbailey/ens-build-data/ll5d-datacentral-mprime"
ENTRY = "ens_data_delta.py"
OLD_ENTRY = "{W}/nd-unfolding/ensemble/ensemble_data.py"


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


pp = load("make_pilot_part", PP / "make_pilot_part.py")
render_power = load("render_power", REPO / "docs/orchestration/fleet-power/render_power.py")
sha, subst, dump = pp.sha, pp.subst, pp.dump


def git_show(commit, path):
    r = subprocess.run(["git", "-C", str(REPO), "show", f"{commit}:{path}"], capture_output=True)
    if r.returncode != 0:
        raise SystemExit(f"REFUSED: git show {commit}:{path}: {r.stderr.decode(errors='replace').strip()[:200]}")
    return r.stdout


# ---------------------------------------------------------------------------------------- STEP 1: the tables

def rs4_runs():
    """RS4's main and repeat data-central run.json, each the block its fetch header names, checked against the sha256
    and size that header prints; and the line of each block's product_identity_sha256 field."""
    raw_all = RS4.read_bytes()
    if sha(raw_all) != RS4_SHA256:
        raise SystemExit(f"REFUSED: {RS4.name} is not the pinned RS4 fetch {RS4_SHA256}")
    lines = raw_all.decode().splitlines(keepends=True)
    head = re.compile(r"^== FILE \S+/(main|repeat)/data-central/run\.json sha256=([0-9a-f]{64}) bytes=(\d+)\n$")
    runs = {}
    for i, line in enumerate(lines):
        m = head.match(line)
        if not m:
            continue
        raw = "".join(lines[i + 1:]).encode()[:int(m[3])]
        if sha(raw) != m[2]:
            raise SystemExit(f"REFUSED: {RS4.name}:{i + 1}: the {m[1]} run.json block is not its header's sha256")
        doc = json.loads(raw)
        if m[1] in runs:
            raise SystemExit(f"REFUSED: {RS4.name} prints two {m[1]} data-central run.json blocks")
        at = [j + 1 for j in range(i + 1, len(lines)) if lines[j].startswith(' "product_identity_sha256": ')]
        runs[m[1]] = {"doc": doc, "header_line": i + 1, "identity_line": at[0]}
    if sorted(runs) != ["main", "repeat"]:
        raise SystemExit(f"REFUSED: {RS4.name} prints data-central run.json blocks {sorted(runs)}, not main and repeat")
    return runs


def rs4_identity(runs):
    ids = {k: v["doc"]["product_identity_sha256"] for k, v in runs.items()}
    if len(set(ids.values())) != 1 or not all(v["doc"]["verdict"] == "PASS" for v in runs.values()):
        raise SystemExit(f"REFUSED: RS4's main and repeat identities {ids} differ or a verdict is not PASS")
    return ids["main"]


def commits():
    pc = json.loads((PILOT_C / "tables/pilot-members.json").read_text())
    m1 = [a for a in pc["attempts"] if a["attempt"] == "m1-float32"]
    found = re.findall(r'^MPRIME = "([0-9a-f]{40})"$', CBIND.read_text(), re.M)
    if len(m1) != 1 or len(found) != 1:
        raise SystemExit("REFUSED: pilot-c's m1-float32 row or ens_ll5d_cbind.MPRIME is not single")
    return m1[0]["producer_commit"], found[0]


def code_path(name):
    """ensemble_data.code_pins' rule: unfold_2d_omnifold_unbinned.py lives in 2d-unfolding, every other file in
    nd-unfolding."""
    return f"{'2d-unfolding' if name == 'unfold_2d_omnifold_unbinned.py' else 'nd-unfolding'}/{name}"


def code_delta():
    runs = rs4_runs()
    old, new = commits()
    main = runs["main"]["doc"]
    rec = {k: v for k, v in main["reference_code_sha256"].items() if k.endswith(".py")}
    if rec != {k: v for k, v in runs["repeat"]["doc"]["reference_code_sha256"].items() if k.endswith(".py")}:
        raise SystemExit("REFUSED: RS4's main and repeat record different reference code sets")
    ran = {k.split("/deploy/", 1)[-1].split("/", 1)[0] for k in main["code"]}
    if ran != {f"producer-{old}"}:
        raise SystemExit(f"REFUSED: RS4's data central ran its code from {sorted(ran)}, not producer-{old}")
    files, same = [], []
    for name in sorted(rec):
        path = code_path(name)
        o, n = sha(git_show(old, path)), sha(git_show(new, path))
        if o != rec[name]:
            raise SystemExit(f"REFUSED: {path} at {old} is {o}, not RS4's recorded {rec[name]}")
        (files if o != n else same).append({"path": path, "old_sha256": o, "new_sha256": n})
    if len(files) != N_DELTA:
        raise SystemExit(f"REFUSED: {len(files)} files differ {old} -> {new}, not the ruled {N_DELTA}")
    ident = rs4_identity(runs)
    pins = {}
    for k in ("reference_sha256", "roster_sha256"):     # the inputs RS4 ran, bound by the entrypoint (read 3 finding 1)
        got = {runs[p]["doc"].get(k) for p in ("main", "repeat")}
        if len(got) != 1 or not re.fullmatch(r"[0-9a-f]{64}", str(next(iter(got)))):
            raise SystemExit(f"REFUSED: RS4's main and repeat {k} {sorted(map(str, got))} are not one sha256")
        pins[k] = got.pop()
    return {"schema": "ensemble-data-code-delta/1", "old_commit": old, "new_commit": new, "files": files,
            "unchanged": same,
            "rs4": {"product_identity_sha256": ident, **pins, "source": RS4.relative_to(REPO).as_posix(),
                    "main_line": runs["main"]["identity_line"], "repeat_line": runs["repeat"]["identity_line"]},
            "note": f"GENERATED by {REL}/make_dc.py: each sha256 is git show <commit>:<path>; old = the producer "
                    "RS4's data central ran (pilot-c's m1-float32 row), checked equal to RS4's recorded reference "
                    "code; new = M' (ens_ll5d_cbind.MPRIME)."}


def dc_row(delta, delta_sha):
    argv_rel = f"{pp.REL}/tables/central/argv.json"
    argv = pp.central_argv()
    if argv != (REPO / argv_rel).read_bytes():
        raise SystemExit(f"REFUSED: the pilot part's committed {argv_rel} is not its derivation")
    row = pp.central_row(argv_rel, sha(argv), pp.central_reference())
    if row["cmd"][0] != OLD_ENTRY or row["producer_commit"] != delta["old_commit"]:
        raise SystemExit("REFUSED: the pilot part's data-central row does not run ensemble_data at the old producer")
    keys = sorted(row["code_sha256"])
    if keys != sorted([r["path"] for r in delta["files"]] + [r["path"] for r in delta["unchanged"]]):
        raise SystemExit(f"REFUSED: the row's code_sha256 files {keys} are not the code-delta table's")
    entry = f"{REL}/{ENTRY}"
    row.update(
        cmd=["{W}/" + entry, "--code-delta", f"{{W}}/{REL}/tables/code-delta.json",
             "--expect-code-delta-sha256", delta_sha, "--expect-identity", delta["rs4"]["product_identity_sha256"],
             "--", *row["cmd"][1:]],
        producer_commit=delta["new_commit"],
        code_sha256={k: sha(git_show(delta["new_commit"], k)) for k in keys},
        inputs_sha256={**row["inputs_sha256"], entry: sha((HERE / ENTRY).read_bytes()),
                       f"{REL}/tables/code-delta.json": delta_sha},
        note="the 135 data central at M': the pilot part's data-central row (make_pilot_part.central_row) run "
             f"through {ENTRY} (C-BIND across the declared code delta, tables/code-delta.json), at producer M'.")
    return row


def check_frozen(runs, read=lambda rel: (REPO / rel).read_bytes(), entry=None):
    """RS4's records (its run.json wrapper_code_sha256, main and repeat) are the frozen digests of ensemble_data.py
    and ensemble_common.py: the C-BIND this check wraps is the one RS4 ran (read 2 finding 5). And the entrypoint's
    TABLE_SHA256 copy is the generated table's sha256 (read 2 finding 1); ``entry`` is (entrypoint text, table sha)."""
    frozen = [r["doc"].get("wrapper_code_sha256") for r in runs.values()]
    if not frozen[0] or frozen[0] != frozen[1] or sorted(frozen[0]) != ["ensemble_common.py", "ensemble_data.py"]:
        raise SystemExit(f"REFUSED: RS4's main and repeat wrapper digests {frozen} are absent, differ or are not "
                         "exactly ensemble_common.py and ensemble_data.py")
    for name, digest in sorted(frozen[0].items()):
        if sha(read(f"nd-unfolding/ensemble/{name}")) != digest:
            raise SystemExit(f"REFUSED: nd-unfolding/ensemble/{name} is not the {digest} RS4 ran")
    if entry is not None:
        found = re.findall(r'^TABLE_SHA256 = "([0-9a-f]{64})"$', entry[0], re.M)
        if found != [entry[1]]:
            raise SystemExit(f"REFUSED: {ENTRY}'s TABLE_SHA256 {found} is not the generated table's {entry[1]}")


def tables():
    delta = dump(code_delta())
    check_frozen(rs4_runs(), entry=((HERE / ENTRY).read_text(), sha(delta)))
    doc0 = json.loads(delta)
    pc = json.loads((PILOT_C / "tables/pilot-members.json").read_text())
    doc = {"schema": "ensemble-pilot-tables/1", "table": pc["table"], "fence": pc["fence"],
           "staging_root": pc["staging_root"], "receipt": pc["receipt"], "commit": pc["commit"],
           "flux_addendum": pc["flux_addendum"], "attempts": [dc_row(doc0, sha(delta))],
           "note": f"GENERATED by {REL}/make_dc.py: ONE attempt, the 135 data central at M' (README.md); pilot-c's "
                   "table step, fence and staging carried unchanged."}
    return {"tables/code-delta.json": delta, "tables/dc-members.json": dump(doc)}


# --------------------------------------------------------------------------------- STEP 2: the roots checker

ROOTS_PAIRS = [
    ('"""GENERATED by ll5d-pilot-part-20261210/make_pilot_part.py from pilot-c-20261209/check_input_roots.py.',
     '"""GENERATED by ll5d-datacentral-mprime-20261213/make_dc.py from ll5d-pilot-part-20261210/check_input_roots_p.py:\n'
     'a command that runs ens_data_delta.py (this package) is checked as the ensemble_data entry its argv after "--"\n'
     'is (delta_entry); nothing else differs. The pilot part\'s header follows.\n\n'
     'GENERATED by ll5d-pilot-part-20261210/make_pilot_part.py from pilot-c-20261209/check_input_roots.py.', 1),
    ("    python3 -I -B check_input_roots_p.py --ref-root DIR TABLE.json [TABLE.json ...]\n",
     "    python3 -I -B check_input_roots_dc.py --ref-root DIR TABLE.json [TABLE.json ...]\n", 1),
    ('\n\nclass Refused(Exception):\n    pass\n',
     '\nDELTA = "{W}/' + REL + '/' + ENTRY + '"\n\n\nclass Refused(Exception):\n    pass\n\n\n'
     'def delta_entry(cmd, label):\n'
     '    """dc: [DELTA, its own options, "--", ensemble_data argv] is checked as [ENTRY, ensemble_data argv]."""\n'
     '    if not cmd or cmd[0] != DELTA:\n'
     '        return cmd\n'
     '    if cmd.count("--") != 1:\n'
     '        raise Refused(f"{label}: {DELTA} takes exactly one \\"--\\" before the ensemble_data argv")\n'
     '    return [ENTRY, *cmd[cmd.index("--") + 1:]]\n', 1),
    ("        for cmd, label, attempt in rows:\n",
     "        for cmd, label, attempt in rows:\n            cmd = delta_entry(cmd, label)\n", 1),
    ('print("REFUSED: usage: check_input_roots_p.py', 'print("REFUSED: usage: check_input_roots_dc.py', 1),
]


def roots_src():
    return subst((PP / "check_input_roots_p.py").read_text(), ROOTS_PAIRS, "check_input_roots_p.py")


# ------------------------------------------------------------------------------------- STEP 3: the shell side

HC = PILOT_C.relative_to(REPO).as_posix()
HPL = PILOT.relative_to(REPO).as_posix()
#: what the job and the login execute or read from the deploy, beside this package's own committed files
BOUND_OTHER = (f"{HC}/run_pilot_c.py", f"{HC}/tables/pilot-members.json",
               f"{HPL}/pilot_refs.py", f"{HPL}/tables/attempts/m1-float32/argv.json",
               f"{pp.REL}/make_pilot_part.py", f"{pp.REL}/check_input_roots_p.py", f"{pp.REL}/tables/central/argv.json",
               pp.RELEASE.relative_to(REPO).as_posix(), RS4.relative_to(REPO).as_posix(),
               "setup_salloc_env.sh", "nd-unfolding/ess_e/ess_capture.py", "nd-unfolding/evw5d/evw5d.py")


def bound_rows(generated):
    """path -> sha256 for the login's bound heredoc: the generated files' bytes from this build, every other file's
    from this checkout (nd-unfolding/ensemble/*.py and fixval/*.py, tests excluded, read from the tree)."""
    ens = sorted(p.relative_to(REPO).as_posix() for d in ("nd-unfolding/ensemble", "nd-unfolding/ensemble/fixval")
                 for p in (REPO / d).glob("*.py") if not p.name.startswith("test_"))
    own = [f"{REL}/make_dc.py", f"{REL}/{ENTRY}"]
    rows = {f: sha((REPO / f).read_bytes()) for f in (*BOUND_OTHER, *ens, *own)}
    rows.update({f"{REL}/{rel}": sha(b) for rel, b in generated.items()})
    return dict(sorted(rows.items()))


SBATCH_HEAD_OLD = """# The LL5D pilot part's job script, GENERATED by ll5d-pilot-part-20261210/make_pilot_part.py from
# pilot-c-20261209/sbatch_c.sh: RUN is run_pilot_part.py; the class table and endpoint manifest come as two more
# arguments (each PATH:SHA under <PW>/tables/, the login's regenerated copies) and the tables as absolute specs; the
# driver gets --class-table, --endpoints, --sealed <PW>.sealed/<pass> (outside PW: no fetch lists it) and S7's
# --s1-npz (<PW>/refs-s7/<member>, staged by s7_refs.py at the login).
"""
SBATCH_HEAD = """# The LL5D data-central M' check's job script, GENERATED by ll5d-datacentral-mprime-20261213/make_dc.py from
# ll5d-pilot-part-20261210/sbatch_part.sh: RUN is pilot-c's FROZEN run_pilot_c.py; no class table, endpoint manifest,
# sealed directory or S7 input; the tables come as absolute specs under <PW>/tables/ (the login's regenerated copy).
"""


def sbatch_src():
    return subst((PP / "sbatch_part.sh").read_text(), [
        (SBATCH_HEAD_OLD, SBATCH_HEAD, 1),
        ("#   sbatch ... sbatch_part.sh <PW> <M> <main|repeat> <roster> <class table spec> <endpoints spec> <tables spec> [...]\n",
         "#   sbatch ... sbatch_dc.sh <PW> <M> <main|repeat> <roster> <tables spec> [...]\n", 1),
        ("PW=$1; M=$2; PASS=$3; ROSTER=$4; CT=$5; EP=$6; shift 6\n", "PW=$1; M=$2; PASS=$3; ROSTER=$4; shift 4\n", 1),
        (f"RUN={pp.REL}/run_pilot_part.py\n", f"RUN={HC}/run_pilot_c.py\n", 1),
        ('for s in "$CT" "$EP" "$@"; do', 'for s in "$@"; do', 1),
        ('[ -d "$PW.sealed" ] && [ ! -L "$PW.sealed" ] || stop "no sealed directory $PW.sealed"\n', "", 1),
        ('X=(--class-table "$CT" --endpoints "$EP" --sealed "$PW.sealed/$PASS" --s1-npz '
         '"$PW/refs-s7/pscratch/sd/j/josephrb/s1-20261024/s1_assembly.npz")\n', "", 1),
        (' "${T[@]}" "${X[@]}"\n', ' "${T[@]}"\n', 2),
        ("Submitted twice by login_part.sh:", "Submitted twice by login_dc.sh:", 1),
        ("(written by login_part.sh before", "(written by login_dc.sh before", 1),
        ("then hands over to run_pilot.py,\n", "then hands over to run_pilot_c.py,\n", 1),
        ("all the same (run_pilot.py), so", "all the same (run_pilot_c.py), so", 1),
        ("(run_pilot.py refuses a repeat on it)", "(run_pilot_c.py refuses a repeat on it)", 1),
        ('echo "run_pilot rc=$rc"\n', 'echo "run_pilot_c rc=$rc"\n', 1),
    ], "sbatch_part.sh")


LOGIN_HEAD = """#!/bin/bash
# The LL5D data-central M' check's login step (saul), sent on stdin by connect_dc.sh as `bash -s <M> run`. GENERATED
# by ll5d-datacentral-mprime-20261213/make_dc.py from ll5d-pilot-part-20261210/login_part.sh. The differences: one
# mode (run), its PW and job prefix (ensdcm, also the queue gate's), TL 00:45:00 and NEED_KIB; ONE attempt (the
# data central at M', README.md); its table is REGENERATED from the clone (make_dc.py --out) and checked against the
# committed tables/SHA256SUMS; no class table, endpoint manifest, sealed directory or S7 input; the roots check is
# check_input_roots_dc.py; the preflight and the job's driver are pilot-c's FROZEN run_pilot_c.py; the job script is
# sbatch_dc.sh. M is the commit that merges this package (named in the director's GO). In order, each refusing
# with STOP, and every command whose output a gate reads must itself succeed:
#   1. M is 40 hex; PW is new; no ensdcm* job and no enspilot* job (a pilot's, on the same inputs) is queued; no
#      cov2d job is unended (squeue, sacct);
#   2. iris: this submit's reservation THIS (2 jobs x 1 node x TL) is at most half the m3246_g balance;
#   3. lfs quota: the pscratch headroom holds NEED_KIB;
#   4. PW is reserved by an exclusive mkdir (two concurrent submits cannot share it);
#   5. the deploy: a fresh clone at M, clean, the bound blobs; the table REGENERATED and checked against its committed
#      SHA256SUMS; one detached worktree per producer commit the preflight resolves (the attempt's, M', and the table
#      step's, pilot-c's table entry), clean at its commit; the --input-root
#      pairs (check_input_roots_dc.py: the data central's {REF} root compared on its expanded path, $PW/refs);
#   6. the PREFLIGHT (run_pilot_c.py --pass preflight): the exact ROSTER, committed inputs, every read fenced before it
#      is touched, receipted reads by size and mtime_ns, the producer clone's code_sha256;
#   7. no Flux member is scheduled; the data central's tape reference (pilot_refs.py: hsi get + Python tarfile, never
#      htar), by size and sha256;
#   8. sbatch of a PRIVATE copy of the job script whose sha256 is the bound one: the main job HELD (its id written at
#      once), the repeat job after it (afterany, its id written at once), both TimeLimits read back, the main job
#      released. Any failure after a job id exists cancels every job submitted.
# Writes only under PW. Reads, besides the deploy: the staged inputs (6, 7: lstat) and the reference tar on HPSS (7).
# Not under set -u.
"""


#: the queue gate: neither this check's jobs nor a pilot's (the pilot part's gate, kept: the same central reads the
#: same staged inputs, make_pilot_part.py's atime record)
QUEUE_AWK = f"awk 'index($2, \"{JOB}\") == 1 || index($2, \"enspilot\") == 1'"
#: the pilot part's one-line gate counted the filter's output with wc, so a failing awk read as an empty queue (read 2
#: finding 6); here the filter's own status is checked before its output is
# the cov2d filter fails closed too (read 3 finding 6): a failing awk is not an empty list
CV_OLD = "TIMEOUT|OUT_OF_MEMORY|NODE_FAIL|PREEMPTED|BOOT_FAIL|DEADLINE)/')\n"
CV_NEW = "TIMEOUT|OUT_OF_MEMORY|NODE_FAIL|PREEMPTED|BOOT_FAIL|DEADLINE)/') || stop \"the cov2d filter failed\"\n"
QUEUE_OLD = ("[ \"$(printf '%s\\n' \"$sq\" | awk -v j=enspilot 'index($2, j) == 1' | wc -l | tr -d ' ')\" = \"0\" ] "
             "|| stop \"an enspilot* job is queued or running\"\n")
QUEUE_NEW = (f"qj=$(printf '%s\\n' \"$sq\" | {QUEUE_AWK}) || stop \"the queue filter failed\"\n"
             f"[ -z \"$qj\" ] || stop \"an {JOB}* or enspilot* job is queued or running: $qj\"\n")
#: the queue read sees every partition (cov2d's fence, R4/R5 2026-12-12): without --all a job in a hidden partition
#: is not listed, and the gate reads an empty queue
SQ_OLD = "sq=$(squeue --me -h -o '%i %j %T %l %D') || stop \"squeue failed\"\n"
SQ_NEW = "sq=$(squeue --all --me -h -o '%i %j %T %l %D') || stop \"squeue failed\"\n"
#: the producer listing: every scheduled attempt's producer AND the table step's (run_pilot_c.py's preflight resolves
#: producer-<table producer_commit> before it returns; read 1 finding 9)
PRODUCERS_PY = ('d = [json.load(open(t)) for t in sys.argv[1:]]\n'
                'c = {a["producer_commit"] for x in d for a in x["attempts"] if not a.get("deferred")}\n'
                'c |= {x["table"]["producer_commit"] for x in d if x.get("table")}\n')


def login_src(generated):
    src = (PP / "login_part.sh").read_text()
    head = src[:src.index("M=$1; MODE=$2\n")]
    rows = "".join(f"{s}  {f}\n" for f, s in bound_rows(generated).items())
    old_rows = src[src.index("cat > \"$PW/bound.sha256\" <<'SUMS'\n") + len("cat > \"$PW/bound.sha256\" <<'SUMS'\n"):
                   src.index("SUMS\n(cd \"$W\" && sha256sum -c")]
    table_old = src[src.index('"$PYL" -I -B "$W/$HL/make_launch_tables.py"'):src.index("TF=(); RT=()\n")]
    table_new = ('"$PYL" -I -B "$W/$HDC/make_dc.py" --out "$PW/tables/dc" || stop "the data-central table"\n'
                 '(cd "$PW/tables/dc" && sha256sum -c "$W/$HDC/tables/SHA256SUMS") || stop "the regenerated table is not '
                 'tables/SHA256SUMS"\n'
                 "msha=$(awk '$2 == \"dc-members.json\" {print $1}' \"$W/$HDC/tables/SHA256SUMS\")\n"
                 '[[ $msha =~ ^[0-9a-f]{64}$ ]] || stop "tables/SHA256SUMS names no single dc-members.json digest"\n'
                 'TABLES=$PW/tables/dc/dc-members.json:$msha\necho "tables $TABLES"\n')
    consts = re.search(r"^HPP=\S+\nHL=\S+\nCOMMIT=[0-9a-f]{40}\nPRODUCER=[0-9a-f]{40}\n", src, re.M)[0]
    if not consts.startswith(f"HPP={pp.REL}\nHL={pp.HL}\n"):
        raise SystemExit("REFUSED: login_part.sh's HPP/HL lines are not the pilot part's")
    return subst(src, [
        (head, LOGIN_HEAD, 1),
        (consts, f"HDC={REL}\n", 1),
        ("NEED_KIB=52428800                  # 50 GiB: one 1.1 GB table, 2 x 8 attempts' products, columns and side files\n",
         f"NEED_KIB={NEED_KIB}                  # 10 GiB: one 1.1 GB table, 2 x one product, its column and side file\n", 1),
        ("  submit) J=enspilotp; PW=$P/ensemble-ll5d-pilot-part-20261210; QOS=regular; THIS=3.0; TL=01:30:00 ;;\n"
         "  smoke)  J=enspilotps; PW=$P/ensemble-ll5d-pilot-part-resmoke4-20261212; QOS=regular; THIS=2.0; TL=01:00:00 ;;\n"
         '  *) echo "STOP mode must be submit or smoke"; exit 2 ;;\n',
         f"  run) J={JOB}; PW={PW}; QOS=regular; THIS={THIS}; TL={TL} ;;\n"
         '  *) echo "STOP mode must be run"; exit 2 ;;\n', 1),
        ("ROSTER=ll5d_ar23_toy_all_4761060,ll5d_ar23_central_T,ll5d_ar23_clipmean_all,data-central\n",
         "ROSTER=data-central\n", 1),
        ("FLUX_SCHEDULED=0; SEALED=$PW.sealed; TABLES=\n", "FLUX_SCHEDULED=0; TABLES=\n", 1),
        ('[[ $COMMIT =~ ^[0-9a-f]{40}$ && $PRODUCER =~ ^[0-9a-f]{40}$ ]] || { echo "STOP the table commits are not filled"; exit 2; }\n'
         '[ -e "$SEALED" ] && { echo "STOP $SEALED exists"; exit 2; }\n', "", 1),
        (SQ_OLD, SQ_NEW, 1),
        (QUEUE_OLD, QUEUE_NEW, 1),
        (CV_OLD, CV_NEW, 1),
        ('c = {a["producer_commit"] for t in sys.argv[1:] for a in json.load(open(t))["attempts"] if not a.get("deferred")}\n',
         PRODUCERS_PY, 1),
        ('mkdir -m 0700 "$SEALED" || stop "could not reserve $SEALED (exists?)"\n', "", 1),
        (old_rows, rows, 1),
        (table_old, table_new, 1),
        ('"$PYL" -I -B "$W/$HPP/check_input_roots_p.py" --ref-root', '"$PYL" -I -B "$W/$HDC/check_input_roots_dc.py" --ref-root', 1),
        ('(cd "$PW" && "$PYL" -I -B "$W/$HPP/s7_refs.py" --tables "$S7T" --dest "$PW/refs-s7" --work "$PW/refs-s7-tar") \\\n'
         '  || stop "S7\'s tape input (S1\'s assembly)"\n', "", 1),
        ('(cd "$PW" && "$PYL" -I -B "$W/$HPP/run_pilot_part.py" --pass preflight --wrapper "$W" --producers "$DD" --roster "$ROSTER" \\\n'
         '  --refs "$PW/refs" "${RT[@]}" --class-table "$CT" --endpoints "$EP" --sealed "$SEALED/preflight" \\\n'
         '  --s1-npz "$S1NPZ") || stop "the preflight"\n',
         '(cd "$PW" && "$PYL" -I -B "$W/$HC/run_pilot_c.py" --pass preflight --wrapper "$W" --producers "$DD" --roster "$ROSTER" \\\n'
         '  --refs "$PW/refs" "${RT[@]}") || stop "the preflight"\n', 1),
        ("JOB=$PW/job/sbatch_part.sh\n", "JOB=$PW/job/sbatch_dc.sh\n", 1),
        ('cp "$W/$HPP/sbatch_part.sh" "$JOB"', 'cp "$W/$HDC/sbatch_dc.sh" "$JOB"', 1),
        ('want=$(awk -v f="$HPP/sbatch_part.sh"', 'want=$(awk -v f="$HDC/sbatch_dc.sh"', 1),
        ('"$JOB" "$PW" "$M" main "$ROSTER" "$CT" "$EP" $TABLES)', '"$JOB" "$PW" "$M" main "$ROSTER" $TABLES)', 1),
        ('"$JOB" "$PW" "$M" repeat "$ROSTER" "$CT" "$EP" $TABLES)', '"$JOB" "$PW" "$M" repeat "$ROSTER" $TABLES)', 1),
    ], "login_part.sh")


FETCH_HEAD = """#!/bin/bash
# The LL5D data-central M' check's fetch (saul), sent on stdin by connect_dc.sh as `bash -s fetch run`. GENERATED by
# ll5d-datacentral-mprime-20261213/make_dc.py from ll5d-pilot-part-20261210/fetch_part.sh: one kind (run) and its PW;
# the body is the pilot part's (records absent here, such as relocation.json, are skipped as there) except that each
# tail is framed by its byte count, `== TAIL <label> bytes=<n>`, so no text a member printed is read as framing
# (verdict_dc.py; read 3 finding 10). Read-only:
# it prints what the two jobs left under PW, for the laptop to commit UNREAD. No npz is printed: each npz appears as a
# sha256 and size line only. Printed: sacct of the jobs named in PW/main.jobid and PW/repeat.jobid (a partial submit is
# reported as such), the job logs, login.log, both passes' pilot-run.json, c-repeat.json, and per attempt run.json or
# STOP.json, ensemble_data.done, SHA256SUMS and the last 80 lines of its stderr. Not under set -u.
"""


TAIL_OLD = ('tl() {  # tl N FILE LABEL\n'
            '  one "$2" || { fail "$3 is not a regular single-name file; not read"; return; }\n'
            '  echo "== TAIL $3"; tail -n "$1" "$2" || fail "tail $3"\n}\n')
TAIL_NEW = ('tl() {  # tl N FILE LABEL: the tail, framed by its byte count (the x keeps its trailing newlines)\n'
            '  one "$2" || { fail "$3 is not a regular single-name file; not read"; return; }\n'
            '  local t n\n'
            '  t=$(tail -n "$1" "$2" && echo x) || { fail "tail $3"; return; }\n'
            '  t=${t%x}; n=$(printf \'%s\' "$t" | LC_ALL=C wc -c) || { fail "the size of the tail $3"; return; }\n'
            '  printf \'== TAIL %s bytes=%s\\n%s\\n\' "$3" "${n//[[:space:]]/}" "$t"\n}\n')


def fetch_src():
    src = (PP / "fetch_part.sh").read_text()
    head = src[:src.index('[ "$1" = fetch ]')]
    return subst(src, [
        (head, FETCH_HEAD, 1),
        (TAIL_OLD, TAIL_NEW, 1),
        ("case \"$2\" in\n  submit) PW=/pscratch/sd/j/josephrb/ensemble-ll5d-pilot-part-20261210 ;;\n"
         "  smoke)  PW=/pscratch/sd/j/josephrb/ensemble-ll5d-pilot-part-resmoke4-20261212 ;;\n"
         '  *) echo "STOP the kind must be submit or smoke"; exit 2 ;;\n',
         f"case \"$2\" in\n  run) PW={PW} ;;\n" + '  *) echo "STOP the kind must be run"; exit 2 ;;\n', 1),
    ], "fetch_part.sh")


CONNECT_HEAD = """#!/bin/bash
# The LL5D data-central M' check's laptop launcher: ONE attached connect to saul per call. GENERATED by
# ll5d-datacentral-mprime-20261213/make_dc.py from ll5d-pilot-part-20261210/connect_part.sh: one mode (run, which takes
# the pilot part's smoke gates: the generator check on M's clean checkout, here make_dc.py --check) and no submit
# mode, so no smoke-pass.txt; the names, the OUT root and the blinding scan's table directories differ.
#   connect_dc.sh <sha256 of this file named in the GO> <cov2d window token> run <M> [--check-only]
#   connect_dc.sh <sha256 of this file named in the GO> <cov2d window token> fetch run [--check-only]
# run sends login_dc.sh as `bash -s <M> run` (the deploy at M, the gates, the two sbatch jobs); fetch sends
# fetch_dc.sh as `bash -s fetch run` (read-only: records, logs, sacct, a manifest; no npz). Before a run connects, M
# must be a commit and every bound row of the login snapshot must be M's blob in this checkout (exit 7). Both cert
# gates pass only a whole number of at most 9 digits that is enough (exit 4); certleft is the director's 2026-12-13
# Option A form (unpiped). Power: AC only (exit 3). Each script goes on stdin as the private snapshot whose bytes
# were hashed against its pin; nothing else is sent. ssh runs with NO config file (-F /dev/null). Runs only on the
# director's GO for THIS file's sha and that mode (and, for run, M), inside cov2d's held window.
"""

#: the pilot part's power gate accepts battery at 25% or more; every launcher since 2026-12-13 is AC-only (cov2d's
#: fence of this package, 2026-12-13)
POWER_OLD = """case "$batt" in
  "Now drawing from 'AC Power'"*) power=AC ;;
  "Now drawing from 'Battery Power'"*)
    pct=$(printf '%s\\n' "$batt" | /usr/bin/sed -n 's/.*[[:space:]]\\([0-9]\\{1,3\\}\\)%;.*/\\1/p' | /usr/bin/head -n 1)
    { [[ $pct =~ ^[0-9]{1,3}$ ]] && [ "$pct" -ge 25 ] && [ "$pct" -le 100 ]; } || { echo "REFUSED: on battery at [$pct]%, not 25-100%"; exit 3; }
    power="battery $pct%" ;;
  *) echo "REFUSED: the power source is unreadable"; exit 3 ;;
esac
"""
POWER_NEW = """case "$batt" in "Now drawing from 'AC Power'"*) power=AC ;; *) echo "REFUSED: not on AC power"; exit 3 ;; esac
"""
#: the pilot part's certleft pipes ssh-keygen into sed, so ssh-keygen's own rc never gates. The director's 2026-12-13
#: Option A form (eav139's connect_f0_stage.sh at 6427c175: its read-3 tightening and the C10 exact-shape from-date): unpiped; "Valid:" exactly once,
#: on its own line; only the seconds left leave the function; any failure prints -1 or nothing, and both callers
#: accept only an integer
CERT_OLD = """certleft() {
  local end
  end=$(TZ=UTC ssh-keygen -L -f "$CERT" 2>/dev/null | sed -n 's/^ *Valid: from [^ ]* to \\([0-9T:-]*\\)$/\\1/p')
  [[ "$end" =~ ^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}$ ]] || { echo -1; return; }
  echo $(( $(TZ=UTC date -j -f %Y-%m-%dT%H:%M:%S "$end" +%s) - $(date -u +%s) ))
}
"""
CERT_NEW = """certleft() {   # director 12-13 (Option A): unpiped, so ssh-keygen's rc gates; only the seconds left leave this function
  # (director 12-13 on C10) the expiry is taken only from a WHOLE line of the exact shape "<spaces>Valid: from <date>
  # to <date>", and "Valid:" must occur exactly once. A failure prints -1, or nothing (an arithmetic error,
  # silenced); the callers accept only an integer, so either STOPs. No cert field reaches stdout or stderr.
  local out
  local end
  local e
  local n
  local re
  re=$'\\n''[ ]*Valid: from [0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2} to ([0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2})'$'\\n'
  out=$(TZ=UTC ssh-keygen -L -f "$CERT" 2>/dev/null) || { echo -1; return; }
  [[ "${out#*Valid:}" != "$out" && "${out#*Valid:*Valid:}" == "$out" ]] || { echo -1; return; }
  [[ $'\\n'"$out"$'\\n' =~ $re ]] || { echo -1; return; }
  end=${BASH_REMATCH[1]}
  e=$(TZ=UTC date -j -f %Y-%m-%dT%H:%M:%S "$end" +%s 2>/dev/null) || { echo -1; return; }
  n=$(date -u +%s 2>/dev/null) || { echo -1; return; }
  { echo $(( e - n )); } 2>/dev/null
}
"""


def connect_src(login_sha, fetch_sha):
    src = (PP / "connect_part.sh").read_text()
    head = src[:src.index("# BLINDING (the director's binding rule, 2026-12-08)")]
    smoke_pass = src[src.index('if [ "$MODE" = submit ]; then\n'):src.index('echo "gates passed:')]
    return render_power.apply(subst(src, [
        (head, CONNECT_HEAD, 1),
        ("OUTROOT=/Users/josephbailey/ens-build-data/ll5d-pilot-part\n", f"OUTROOT={OUTROOT}\n", 1),
        ("SL=$HERE/login_part.sh\nSF=$HERE/fetch_part.sh\n", "SL=$HERE/login_dc.sh\nSF=$HERE/fetch_dc.sh\n", 1),
        (re.search(r"SL_SHA=[0-9a-f]{64}\nSF_SHA=[0-9a-f]{64}\n", src)[0], f"SL_SHA={login_sha}\nSF_SHA={fetch_sha}\n", 1),
        ("  submit|smoke) [ \"$#\" -eq 4 ] || { [ \"$#\" -eq 5 ] && [ \"$5\" = --check-only ]; } || "
         "{ echo \"REFUSED: usage: <sha> <token> submit|smoke <M> [--check-only]\"; exit 2; }\n",
         "  run) [ \"$#\" -eq 4 ] || { [ \"$#\" -eq 5 ] && [ \"$5\" = --check-only ]; } || "
         "{ echo \"REFUSED: usage: <sha> <token> run <M> [--check-only]\"; exit 2; }\n", 1),
        ("{ echo \"REFUSED: usage: <sha> <token> fetch submit|smoke [--check-only]\"; exit 2; }\n",
         "{ echo \"REFUSED: usage: <sha> <token> fetch run [--check-only]\"; exit 2; }\n", 1),
        ('          case "$KIND" in submit|smoke) ;; *) echo "REFUSED: the fetch kind must be submit or smoke"; exit 2 ;; esac\n',
         '          case "$KIND" in run) ;; *) echo "REFUSED: the fetch kind must be run"; exit 2 ;; esac\n', 1),
        ('  *) echo "REFUSED: usage: <sha> <token> submit|smoke <M> | fetch submit|smoke [--check-only]"; exit 2 ;;\n',
         '  *) echo "REFUSED: usage: <sha> <token> run <M> | fetch run [--check-only]"; exit 2 ;;\n', 1),
        ('if [ "$MODE" = smoke ]; then\n  # register L06', 'if [ "$MODE" = run ]; then\n  # register L06', 1),
        ("  # smoke connect (make_pilot_part.py --check: login_gates replays the rendered login), on M's own tree (read 9 B1:\n",
         "  # run connect (make_dc.py --check: login_gates replays the rendered login), on M's own tree (read 9 B1:\n", 1),
        ('  for pin in "login_part.sh $SL_SHA" "fetch_part.sh $SF_SHA" "connect_part.sh ${l%% *}"; do\n',
         '  for pin in "login_dc.sh $SL_SHA" "fetch_dc.sh $SF_SHA" "connect_dc.sh ${l%% *}"; do\n', 1),
        ('  gc=$("$PYC" -I -B "$HERE/make_pilot_part.py" --check 2>&1); rc=$?\n',
         '  gc=$("$PYC" -I -B "$HERE/make_dc.py" --check 2>&1); rc=$?\n', 1),
        ('|| g9 "make_pilot_part.py --check rc $rc:', '|| g9 "make_dc.py --check rc $rc:', 1),
        ('index($2, "/ll5d-pilot-part-20261210/tables/"))', f'index($2, "/ll5d-pilot-part-20261210/tables/") || index($2, "/{HERE.name}/tables/"))', 1),
        (smoke_pass, "", 1),
        (POWER_OLD, POWER_NEW, 1),
        (CERT_OLD, CERT_NEW, 1),
    ], "connect_part.sh"))


# --------------------------------------------------------------------------------------------- the login gates

def table_producers(tables):
    """The producer commits run_pilot_c.py resolves before its preflight returns, computed from the driver itself
    (its load_tables): each scheduled attempt's, and the one table entry's."""
    rpc = load("run_pilot_c_gates", PILOT_C / "run_pilot_c.py")
    specs = [f"{t}:{sha(Path(t).read_bytes())}" for t in tables]
    roster = [a["attempt"] for t in tables for a in json.loads(Path(t).read_text())["attempts"]]
    attempts, _, spec, _ = rpc.load_tables(specs, roster)
    return {a["producer_commit"] for a in attempts if not a.get("deferred")} | {spec["producer_commit"]}


#: every login line that names RT or TABLES, in order (read 4 finding 3: an `unset "RT"` or a `TABLES+=` anywhere
#: changes this list); the stanza, the preflight, the tape references and the two sbatch lines
RT_TABLES_LINES = [
    'FLUX_SCHEDULED=0; TABLES=',
    'TABLES=$PW/tables/dc/dc-members.json:$msha',
    'echo "tables $TABLES"',
    'TF=(); RT=()',
    'for t in $TABLES; do',
    '  TF+=("${t%:*}"); RT+=(--tables "$t")',
    '  --refs "$PW/refs" "${RT[@]}") || stop "the preflight"',
    '(cd "$PW" && "$PYL" -I -B "$W/$HERE/pilot_refs.py" "${RT[@]}" --dest "$PW/refs" --work "$PW/refs-tar") || stop "the tape references"',
    'main=$(sbatch --parsable --hold "${SB[@]}" -J "${J}_main" -o "$PW/logs/%x_%j.out" "$JOB" "$PW" "$M" main "$ROSTER" $TABLES) || stop "sbatch main"',
    'rep=$(sbatch --parsable "${SB[@]}" --dependency="afterany:$main" -J "${J}_repeat" -o "$PW/logs/%x_%j.out" "$JOB" "$PW" "$M" repeat "$ROSTER" $TABLES) \\',
]


PREFLIGHT_LINES = ['(cd "$PW" && "$PYL" -I -B "$W/$HC/run_pilot_c.py" --pass preflight --wrapper "$W" --producers "$DD" '
                   '--roster "$ROSTER" \\', '  --refs "$PW/refs" "${RT[@]}") || stop "the preflight"']


def login_gates(out):
    """The pilot part's register L06 (make_pilot_part.login_gates) for login_dc.sh: every gate of the login that depends
    only on committed files, REPLAYED here from the rendered login's own lines in bash, so `--check` (connect_dc.sh
    runs it before the run connect) refuses what the login would. One `login gate <name>: PASS` line each; a refusal
    raises SystemExit. Not here (NERSC state): squeue, sacct, iris, quota, PW, the clone, the worktrees, the preflight's
    staged reads, the tape reference, sbatch.

    L1  the constants block (login start through the FLUX_SCHEDULED check), replayed for mode run: PW, J, QOS, THIS,
        TL are this generator's constants, HDC is this package, ROSTER is data-central.
    L2  the table stanza (after "bound blobs differ" through the PRODUCERS listing), replayed with the deploy at this
        checkout and PW at a scratch dir: make_dc.py --out, sha256sum -c against tables/SHA256SUMS, TF/RT, the
        --input-root line, the producer listing.
    L3  the --input-root line again with the real PW; --ref-root, the preflight's --refs and pilot_refs.py's --dest
        are one directory.
    L4  each listed producer commit is in M's clone (make_pilot_part.producer_ancestor).
    L5  the job script's lines, replayed against the login's bound heredoc: the copy's digest is the committed
        sbatch_dc.sh's.
    L6  ROSTER is the tables' attempts, each once.
    L7  the listed producers are EXACTLY the commits run_pilot_c.py resolves (table_producers: the driver's own
        load_tables), so the preflight finds every producer clone (read 1 finding 9).
    """
    import os
    import shutil
    import tempfile
    login = out["login_dc.sh"].decode()
    lines = login.split("\n")

    def refuse(why):
        raise SystemExit(f"REFUSED: login gate {why}")

    sentinel = f"REPLAY-END {os.urandom(8).hex()}"

    def replay(script, args, what, env):
        try:
            r = subprocess.run(["/bin/bash", "--norc", "--noprofile", "-c", script + f'\necho "{sentinel}"\n', "login",
                                *args], capture_output=True, text=True, timeout=900, env=env)
        except (OSError, subprocess.SubprocessError) as exc:
            refuse(f"{what}: {exc}")
        if r.returncode != 0:
            refuse(f"{what}: rc {r.returncode}: {(r.stdout + r.stderr)[-600:]}")
        got = r.stdout.splitlines()
        stops = [l for l in got + r.stderr.splitlines() if l.startswith("STOP")]
        if stops or not got or got[-1] != sentinel or got.count(sentinel) != 1:
            refuse(f"{what}: STOP {stops[:3]} or no single sentinel at the end: {r.stdout[-400:]}")
        return r.stdout

    def at(line):
        hits = [k for k, l in enumerate(lines) if l == line]
        if len(hits) != 1:
            refuse(f"the login has {len(hits)} lines {line!r}")
        return hits[0]

    def values(text):
        return dict(l.partition("=")[::2] for l in text.splitlines())

    r = subprocess.run(["git", "-C", str(REPO), "rev-parse", "HEAD"], capture_output=True, text=True)
    if r.returncode != 0:
        refuse("L1 HEAD: git rev-parse failed")
    m = r.stdout.strip()
    gitdir = os.path.dirname(shutil.which("git") or "/usr/bin/git")
    base = {"PATH": f"{gitdir}:/usr/bin:/bin", "LC_ALL": "C", "HOME": "/nonexistent"}
    head = "\n".join(lines[:at('[[ $FLUX_SCHEDULED =~ ^[01]$ ]] || { echo "STOP FLUX_SCHEDULED is not filled"; exit 2; }')
                           + 1])
    show = ("\nprintf '%s\\n' \"PW=$PW\" \"J=$J\" \"QOS=$QOS\" \"THIS=$THIS\" \"TL=$TL\" \"ROSTER=$ROSTER\" \"HDC=$HDC\" "
            "\"HC=$HC\" \"HERE=$HERE\" \"FLUX_SCHEDULED=$FLUX_SCHEDULED\"\n")
    c = values(replay(head + show, [m, "run"], "L1 the constants block (run)", base).rsplit("\n", 2)[0])
    want = {"PW": PW, "J": JOB, "QOS": "regular", "THIS": THIS, "TL": TL, "ROSTER": "data-central", "HDC": REL,
            "HC": PILOT_C.relative_to(REPO).as_posix(), "HERE": PILOT.relative_to(REPO).as_posix(),
            "FLUX_SCHEDULED": "0"}
    if {k: c.get(k) for k in want} != want:
        refuse(f"L1 the constants block: {({k: c.get(k) for k in want})} is not {want}")
    bad = subprocess.run(["/bin/bash", "--norc", "--noprofile", "-c", head, "login", m, "submit"], capture_output=True,
                         text=True, timeout=60, env=base)
    if bad.returncode == 0 or "STOP mode must be run" not in bad.stdout:
        refuse("L1 the constants block accepts a mode other than run")
    out_lines = ["login gate L1 the constants block replayed (run; another mode STOPs): PASS"]
    stanza = "\n".join(lines[at('(cd "$W" && sha256sum -c "$PW/bound.sha256") || stop "bound blobs differ"') + 1:
                             at("for c in $PRODUCERS; do")])
    if re.search(r"^\s*(git|sbatch|scancel|scontrol|rm|mv|hsi|htar)\b", stanza, flags=re.M):
        refuse("L2 the table stanza runs a command this replay must not")
    with tempfile.TemporaryDirectory(prefix="dc-gates-") as d:
        d = Path(d)
        env = dict(base)
        if not shutil.which("sha256sum", path=base["PATH"]):
            (d / "bin").mkdir()
            (d / "bin/sha256sum").write_text('#!/bin/bash\nexec /usr/bin/shasum -a 256 "$@"\n')
            (d / "bin/sha256sum").chmod(0o755)
            env["PATH"] = f"{d / 'bin'}:{env['PATH']}"
        pw = d / "pw"
        pw.mkdir()
        pre = 'stop() { echo "STOP $*"; exit 2; }; W=$1; PW=$2; PYL=$3; HDC=$4; HC=$5\n'
        post = ("\nprintf 'TFN=%s\\n' \"${#TF[@]}\"; [ \"${#TF[@]}\" -eq 0 ] || printf 'TF=%s\\n' \"${TF[@]}\"; "
                "printf 'PRODUCERS=%s\\n' \"$PRODUCERS\"; printf 'RT=%s\\n' \"${RT[@]}\"\n")
        got = replay(pre + stanza + post, [str(REPO), str(pw), sys.executable, c["HDC"], c["HC"]],
                     "L2 the table stanza", env)
        tf = [l[3:] for l in got.splitlines() if l.startswith("TF=")]
        tfn = [l[4:] for l in got.splitlines() if l.startswith("TFN=")]
        producers = [l[10:] for l in got.splitlines() if l.startswith("PRODUCERS=")]
        rt = [l[3:] for l in got.splitlines() if l.startswith("RT=")]
        if tfn != ["1"] or len(tf) != 1 or len(producers) != 1 or not producers[0].split():
            refuse(f"L2 the table stanza: TF {tf} (count {tfn}), PRODUCERS {producers}")
        # the preflight's and the jobs' --tables argument is RT: one spec, the table TF names at its own sha256
        if rt != ["--tables", f"{tf[0]}:{sha(Path(tf[0]).read_bytes())}"]:
            refuse(f"L2 the table stanza: RT {rt} is not --tables {tf[0]}:<its sha256>")
        # and the call sites use what the replay checked (read 3 finding 4): RT is assigned only by the stanza, TABLES
        # only by its default and the stanza, the preflight is pilot-c's with the deploy's producers, both sbatch
        # lines pass $TABLES
        named = [l for l in lines if re.search(r"\b(RT|TABLES)\b", l)]
        pre = [i for i, l in enumerate(lines) if "run_pilot_c.py\" --pass preflight" in l]
        sb = [l for l in lines if re.match(r"(main|rep)=\$\(sbatch ", l)]
        if (named != RT_TABLES_LINES
                or len(pre) != 1 or lines[pre[0]:pre[0] + 2] != PREFLIGHT_LINES
                or len(sb) != 2 or not all(re.search(r'"\$JOB" "\$PW" "\$M" (main|repeat) "\$ROSTER" \$TABLES\)( |$)', l)
                                           for l in sb)):
            refuse(f"L2 the call sites: the RT/TABLES lines {[l for l in named if l not in RT_TABLES_LINES]} (of "
                   f"{len(named)}), preflight {pre}, sbatch {sb}")
        listed = producers[0].split()
        out_lines.append(f"login gate L2 the table stanza replayed (1 table, {len(listed)} producers) and its call "
                         "sites: PASS")
        roots = [l for l in lines if l.startswith('"$PYL" -I -B "$W/$HDC/check_input_roots_dc.py" ') and "|| stop" in l]
        if len(roots) != 1:
            refuse(f"L3 the --input-root line: {len(roots)} lines")
        ref_root = re.findall(r'--ref-root "([^"]+)"', roots[0])
        pre_refs = re.findall(r'--refs "([^"]+)" "\$\{RT\[@\]\}"', login)
        dest = re.findall(r'pilot_refs\.py" "\$\{RT\[@\]\}" --dest "([^"]+)"', login)
        if not (len(ref_root) == len(pre_refs) == len(dest) == 1 and ref_root[0] == pre_refs[0] == dest[0]):
            refuse(f"L3 --input-root pairs: --ref-root {ref_root}, --refs {pre_refs}, --dest {dest}")
        replay('stop() { echo "STOP $*"; exit 2; }; W=$1; HDC=$2; PW=$3; PYL=$4; shift 4; TF=("$@"); ' + roots[0],
               [str(REPO), c["HDC"], c["PW"], sys.executable, *tf], f"L3 --input-root pairs (PW {c['PW']})", env)
        out_lines.append("login gate L3 --input-root pairs (the run PW; --ref-root = --refs = --dest): PASS")
        notes = []
        for commit in listed:
            why, note = pp.producer_ancestor(REPO, commit)
            if why:
                refuse(f"L4 producer commits: {why}")
            notes += [note] if note else []
        out_lines.append(f"login gate L4 producer commits in M's clone ({len(listed)}"
                         f"{'; ' + '; '.join(notes) if notes else ', all ancestors of HEAD'}): PASS")
        j0 = at("JOB=$PW/job/sbatch_dc.sh")
        j1 = at('[[ $want =~ ^[0-9a-f]{64}$ ]] && [ "$(sha256sum "$JOB" | cut -d\' \' -f1)" = "$want" ] '
                '|| stop "the job script copy is not the bound one"')
        if j1 != j0 + 3:
            refuse(f"L5 the job script's lines are not the four-line copy-and-check block ({j0}, {j1})")
        s0 = at("cat > \"$PW/bound.sha256\" <<'SUMS'")
        s1 = [k for k in range(s0 + 1, len(lines)) if lines[k] == "SUMS"]
        if not s1 or s1[0] == s0 + 1:
            refuse("L5 the bound.sha256 heredoc has no body or no end")
        (pw / "job").mkdir()
        (pw / "bound.sha256").write_text("\n".join(lines[s0 + 1:s1[0]]) + "\n")
        replay('stop() { echo "STOP $*"; exit 2; }; W=$1; PW=$2; HDC=$3\n' + "\n".join(lines[j0:j1 + 1]),
               [str(REPO), str(pw), c["HDC"]], "L5 the job script's bound digest", env)
        out_lines.append("login gate L5 the job script's bound digest replayed: PASS")
        roster = c["ROSTER"].split(",")
        attempts = [a["attempt"] for f in tf for a in json.loads(Path(f).read_text())["attempts"]]
        if sorted(roster) != sorted(attempts) or len(set(roster)) != len(roster):
            refuse(f"L6 ROSTER {roster} is not the tables' attempts {attempts}")
        out_lines.append(f"login gate L6 ROSTER is the tables' {len(roster)} attempts: PASS")
        need = table_producers(tf)
        if set(listed) != need or len(listed) != len(need):
            refuse(f"L7 the login lists producers {sorted(listed)}, the driver resolves {sorted(need)}")
        out_lines.append(f"login gate L7 the listed producers are the {len(need)} the driver resolves: PASS")
    return out_lines


# ------------------------------------------------------------------------------------------------- the build

REGENERATED = ("tables/dc-members.json",)
COMMITTED = ("tables/code-delta.json", "check_input_roots_dc.py", "sbatch_dc.sh", "login_dc.sh", "fetch_dc.sh",
             "connect_dc.sh", "tables/SHA256SUMS")


def build():
    out = tables()
    out["check_input_roots_dc.py"] = roots_src().encode()
    out["tables/SHA256SUMS"] = "".join(f"{sha(out[r])}  {r.removeprefix('tables/')}\n" for r in REGENERATED).encode()
    out["sbatch_dc.sh"] = sbatch_src().encode()
    out["login_dc.sh"] = login_src({r: out[r] for r in ("check_input_roots_dc.py", "sbatch_dc.sh", "tables/SHA256SUMS",
                                                       "tables/code-delta.json")}).encode()
    out["fetch_dc.sh"] = fetch_src().encode()
    out["connect_dc.sh"] = connect_src(sha(out["login_dc.sh"]), sha(out["fetch_dc.sh"])).encode()
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    mode = ap.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check", action="store_true", help="exit 1 if a committed file would change")
    mode.add_argument("--write", action="store_true", help="write the committed files")
    mode.add_argument("--out", type=Path, help="write the regenerated table here, checked against SHA256SUMS")
    a = ap.parse_args(argv)
    out = build()
    drift = [rel for rel in COMMITTED if not (HERE / rel).is_file() or (HERE / rel).read_bytes() != out[rel]]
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
