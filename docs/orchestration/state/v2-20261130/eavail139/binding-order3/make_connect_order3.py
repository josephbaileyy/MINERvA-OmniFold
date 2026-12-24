#!/usr/bin/env python3
"""EAVAIL139 order 3: write the two connects from binding 3's reviewed connect template, by COUNTED block
replacements. Every sha and size is computed here from committed files; none is typed.

    python3 -I -B make_connect_order3.py [--check]

Writes, next to this file:
* eav139_order3_stage_connect.sh: ``stage OUT M [--check-only]``. It runs the stage (eav139_order3_stage.sh) on a
  Perlmutter login node, under its own GO (the director, 2026-12-12, condition (3));
* eav139_order3_connect.sh: ``submit OUT M`` / ``fetch JID OUT M`` for the one order 3 job, under a second GO.

The template is ../binding3/eavail139_b3p_connect.template.sh. Each replacement names a first and a last line of the
template, each matched EXACTLY once as a whole line (the last line is the first match at or after the first), and
the inclusive block between them is replaced. Every template line outside the named blocks is kept byte for byte,
in order (the test checks this). Blocks shared by the two connects (the local gates, power, cert, caffeinate and the
showquota rule) therefore stay the reviewed binding 3 code.

The job root is fixed here, ROOT=/pscratch/sd/j/josephrb/eav139-order3-20261215. It is a label, not a date
promise: the stage connect makes it (refuse-if-exists) and the job connect requires it.
"""
import hashlib
import json
import math
import os
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
import importlib.util  # noqa: E402  the fleet power predicate (docs/orchestration/fleet-power/), by path from the repo root
_rp_spec = importlib.util.spec_from_file_location(
    "render_power", Path(__file__).resolve().parents[6] / "docs/orchestration/fleet-power/render_power.py")
render_power = importlib.util.module_from_spec(_rp_spec)
_rp_spec.loader.exec_module(render_power)
REPO = HERE.parents[5]
B = "docs/orchestration/state/v2-20261130/eavail139/binding-order3"
TEMPLATE = HERE.parent / "binding3/eavail139_b3p_connect.template.sh"
ROOT = "/pscratch/sd/j/josephrb/eav139-order3-20261215"
JOB_NAME, STAGE_NAME = "eav139_order3", "eav139_order3_stage"
LIMIT, LIMIT_S = "00:30:00", "1800"
ATIME = HERE.parent / "scoping-order3/receipts/atime-20261206/atime.jsonl"
HPSS = HERE.parent / "scoping-order3/hpss/receipts/hpss-20261206d/hpss-stdout.txt"
DEPLOY_SIZE = HERE / "receipts/local-20261212/deploy-size.txt"
# the files the job reads from its deploy clone at M; the connect checks each one locally and on the remote
JOB_FILES = [f"{B}/eav139_order3_build.py", f"{B}/eav139_order3.sbatch", f"{B}/inputs.json",
             "3d-unfolding/genie/gen_to_xsec5d.py", "3d-unfolding/genie/gen5d_flux_reweight.py",
             "3d-unfolding/genie/gen5d_flux_supplement.py", "3d-unfolding/genie/run_gen5d_supplement.sh",
             "3d-unfolding/genie/nuwro_to_flat_5d.C", "3d-unfolding/genie/setup_nuwro.sh",
             "3d-unfolding/genie/work_gibuu/gibuu_mefhc_numu.job", "nd-unfolding/s5p_mc_truth_pred.py"]
STAGE_FILES = [f"{B}/eav139_order3_stage.sh", f"{B}/stage-members.txt", f"{B}/stage-hpss.sha256",
               f"{B}/stage-scratch.tsv", f"{B}/inputs.json"]


class Refused(Exception):
    pass


def sha256(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def gen_to_xsec5d_imports():
    """The local modules gen_to_xsec5d.py imports (its g5.u3d, g3d, gew, ... in gen5d_flux_reweight.code_files_of):
    their files must be at M too. Read from the import lines, not typed."""
    src = (REPO / "3d-unfolding/genie/gen_to_xsec5d.py").read_text()
    mods = set(re.findall(r"^\s*import (\w+)(?: as \w+)?\s*(?:#.*)?$", src, re.M))
    mods |= set(re.findall(r"^\s*from (\w+) import", src, re.M))
    out = []
    for m in sorted(mods):
        for d in ("3d-unfolding/genie", "3d-unfolding", "2d-unfolding"):
            if (REPO / d / f"{m}.py").is_file():
                out.append(f"{d}/{m}.py")
                break
    return out


def files_sha(files):
    missing = [f for f in files if not (REPO / f).is_file()]
    if missing:
        raise Refused(f"missing files: {missing}")
    return "\n".join(f"{sha256(REPO / f)} {f}" for f in files)


def deploy_bytes():
    kv = {}
    for line in DEPLOY_SIZE.read_text().splitlines():
        if line and not line.startswith("#"):
            k, v = line.replace(":", " ").split()[:2]
            kv[k] = int(v)
    return (kv["size-pack"] + kv["size"]) * 1024 + kv["tree_bytes"]


def atime_bytes(root):
    d = json.loads(ATIME.read_text())
    return d["roots"][root]["bytes_reg"]


def tar_bytes():
    text = HPSS.read_text()
    sec = text.split("\n===== hsi-ls-after.txt\n", 1)[1].split("\n=====", 1)[0]
    rows = [l.split() for l in sec.splitlines() if l.rstrip().endswith(" eav139-a9-raw-20261206d.tar")]
    if len(rows) != 1:
        raise Refused("hsi-ls-after.txt does not list the archive once")
    m = re.search(r"\nfiles: (\d+); bytes: (\d+)\n", text)
    return int(rows[0][4]), int(m[2])


def need_job():
    """A DERIVED BOUND: twice the 135 products' directories (s5p gen5d + gen5d_fluxfix, the 12-06 stat listing), for
    the job's gen5d/ + gen5d_fluxfix/ + cnull/, plus the deploy clone (deploy-size.txt)."""
    s5p = "/pscratch/sd/j/josephrb/s5p-20260926"
    return 2 * (atime_bytes(f"{s5p}/gen5d") + atime_bytes(f"{s5p}/gen5d_fluxfix")) + deploy_bytes()


def need_stage():
    """A DERIVED BOUND: the fetched tar (hsi ls) + every byte the tar holds (an upper bound on the extracted members)
    + 1 MiB for the 8 validation references and the stage's records."""
    tb, members = tar_bytes()
    return tb + members + 2 ** 20


def template_block(first, last):
    tmpl = TEMPLATE.read_text().split("\n")
    hits = [i for i, l in enumerate(tmpl) if l == first]
    if len(hits) != 1:
        raise Refused(f"anchor found {len(hits)} times: {first!r}")
    j = next(k for k in range(hits[0], len(tmpl)) if tmpl[k] == last)
    return "\n".join(tmpl[hits[0]:j + 1])


# order3 portability (the director's ruling, 2026-12-14): the template's caffeinate block (D1) becomes an OS dispatch.
# Darwin keeps the template's lines byte for byte. Linux has no sleep assertion to hold and needs none on a fleet host:
# it is reached only after the rendered fleet power predicate PASSed (POWER is "power: fleet <host>"), and CAF is this
# script's own pid, so ssh_live's and the later kill -0 "$CAF" checks hold while the script runs. Any other OS refuses.
AWAKE_FIRST = "# D1: every connect below runs while /usr/bin/caffeinate -dims holds its assertions; -w ties it to this script's pid."
AWAKE_LAST = '{ echo "$POWER"; echo "caffeinate pid $CAF: $c"; } > "$OUT/awake.txt" || refuse 3 "awake.txt"'
AWAKE = r"""# D1 (order3 portability, the director's ruling 2026-12-14): every connect below runs while the machine stays awake.
# Darwin: /usr/bin/caffeinate -dims holds its assertions; -w ties it to this script's pid. Linux: a fleet host has no
# sleep to prevent; only after the fleet power predicate PASSed, CAF is this script's own pid. Any other OS: refused.
aw_os=$(/usr/bin/uname -s) || refuse 3 "awake: uname -s failed"
case "$aw_os" in
Darwin)
/usr/bin/caffeinate -dims -w $$ < /dev/null > /dev/null 2>&1 &
CAF=$!
for _ in 1 2 3 4 5 6 7 8 9 10; do
  c=$(ps -o command= -p "$CAF") && [ "$c" = "/usr/bin/caffeinate -dims -w $$" ] && break
  c=; sleep 0.2
done
[ -n "$c" ] || refuse 3 "caffeinate -dims did not start"
;;
Linux)
[[ ${POWER-} =~ ^power:\ fleet\ [^[:space:]]+$ ]] || refuse 3 "awake: Linux without a fleet power predicate PASS (${POWER-})"
CAF=$$
c="none: Linux fleet host, no sleep assertion (fleet power predicate PASS)"
;;
*) refuse 3 "awake: unsupported OS '$aw_os'" ;;
esac
aw_rec() { echo "$POWER" && echo "caffeinate pid $CAF: $c"; }    # KI 123 (read 1): both lines or no record
rec "$OUT/awake.txt" aw_rec || refuse 3 "awake.txt""" + '"'

# KI 123 (OPEN 2026-12-14, owner LR, director 2026-12-16): every record write goes through rec (a self-contained
# function, for the launcher lib's Phase 2). Before any remote work a failed record refuses at once (3). After remote
# work began, a failed record is named in RECFAIL and printed, the steps the run still owes (the job's registration)
# run, and the run ends in exit 7 instead of OK.
START_LINE = 'date -u +%FT%TZ > "$OUT/start_utc.txt"'
START = r"""# KI 123: rec FILE CMD...: CMD's stdout goes to a temp beside FILE, which is linked into place only when CMD and the
# write both succeeded; otherwise rec returns 1 and FILE does not exist (fail closed). FILE must not exist yet. A
# record of several lines is one function whose commands are chained with &&, so a middle failure is not lost.
# The temp is made by mktemp (exclusive, unique; read 1): rec removes only its own temp. ln never replaces a file, and
# the -ef check refuses a link that landed inside a directory that appeared at FILE; that link (its name is the temp's
# own unique name) is removed again (delta read).
rec() {
  local f=${1-} t rc; shift
  [ -n "$f" ] && [ "$#" -gt 0 ] || { echo "rec: usage: rec FILE CMD..." >&2; return 1; }
  [ ! -e "$f" ] && [ ! -L "$f" ] || { echo "rec: $f exists" >&2; return 1; }
  t=$(mktemp "$f.rec-XXXXXX") || { echo "rec: no temp for $f" >&2; return 1; }
  ( "$@" ) >| "$t"; rc=$?
  if [ "$rc" -eq 0 ] && ln -- "$t" "$f"; then
    [ "$t" -ef "$f" ] && { rm -f -- "$t"; return 0; }
    rm -f -- "$f/${t##*/}"
  fi
  rm -f -- "$t"; echo "rec: $f not written (rc $rc)" >&2; return 1
}
rec "$OUT/start_utc.txt" date -u +%FT%TZ || refuse 3 "start_utc.txt"
RECFAIL=                      # KI 123: the records that failed after remote work began (exit 7 at the end)"""
END_LINE = 'date -u +%FT%TZ > "$OUT/end_utc.txt"'
END = r"""rec "$OUT/end_utc.txt" date -u +%FT%TZ || RECFAIL="$RECFAIL end_utc.txt"
[ -z "$RECFAIL" ] || refuse 7 "record(s) not written:$RECFAIL. The remote work above is done: report this, do not re-run""" + '"'
JOBID_LINE = '  echo "$jid" > "$OUT/jobid.txt"'
JOBID = r"""  rec "$OUT/jobid.txt" echo "$jid" \
      || { RECFAIL="$RECFAIL jobid.txt"; echo "RECORD FAILED: jobid.txt (job $jid is submitted and logged; its registration still runs)"; }"""
# KI 129 (2k read 2): a [STOP] line on the job's stderr is a STOP too (exit 8, saved and printed), not a later exit 7
STOPGREP_LINE = r"""  grep '^\[STOP\]' "$OUT/job.out" > "$OUT/STOP-LINES.txt""" + '"'
STOPGREP_LAST = "  fi"
STOPGREP = r"""  # KI 123/129 (read 1): the STOP decision is the scan, not its receipt. grep -a reads a log with binary bytes as text (a
  # NUL must not hide a [STOP] line); grep 1 = no [STOP] line; grep 2 (a log not readable) cannot rule a STOP out and
  # counts as one. A STOP-LINES.txt that cannot be written is named in RECFAIL; the STOP still stands.
  STOPS=$(grep -a -h '^\[STOP\]' "$OUT/job.out" "$OUT/job.err") && sgrc=0 || sgrc=$?   # && || : safe under errexit
  [ "$sgrc" -le 1 ] || STOPS="${STOPS:+$STOPS
}[STOP-UNKNOWN] grep rc $sgrc: job.out or job.err could not be scanned for [STOP] lines"
  stop_rec() { [ -z "$STOPS" ] || printf '%s\n' "$STOPS"; }
  rec "$OUT/STOP-LINES.txt" stop_rec || { RECFAIL="$RECFAIL STOP-LINES.txt"; echo "RECORD FAILED: STOP-LINES.txt"; }
  if [ -n "$STOPS" ]; then
    echo "=== [STOP] lines for cov2d and the director, verbatim ==="; printf '%s\n' "$STOPS"
    # a STOP outranks every later refusal of this fetch (read 1): each still prints its reason, and the run exits 8
    refuse() { echo "REFUSED: $2"; [ "$1" = 8 ] || echo "REFUSED: exit 8, not $1: the job STOPped (its [STOP] lines are above)"; exit 8; }
  fi"""
ENDSTOP_LINE = '    date -u +%FT%TZ > "$OUT/end_utc.txt"'
ENDSTOP_LAST = "  fi"
ENDSTOP = r"""  if [ -n "$STOPS" ]; then
    rec "$OUT/end_utc.txt" date -u +%FT%TZ || RECFAIL="$RECFAIL end_utc.txt"
    refuse 8 "the job STOPped; send the [STOP] lines printed above (OUT/STOP-LINES.txt) and any STOP-COV2D.txt or NS-LISTING.json to cov2d and the director now, verbatim, and touch nothing on NERSC${RECFAIL:+. Records not written:$RECFAIL}"
  fi"""
SUBMIT_FIRST = """  raw=$(ssh_live "$HOST" "${RB[*]} \\"sbatch --parsable $ROOT/$NAME.sbatch\\"" < /dev/null 2> "$OUT/submit.err") \\"""
SUBMIT_LAST = '      || refuse 6 "the submission failed; see submit.err"'
SUBMIT = r"""  raw=$(ssh_live "$HOST" "${RB[*]} \"sbatch --parsable $ROOT/$NAME.sbatch\"" < /dev/null 2> "$OUT/submit.err") && s=0 || s=$?
  if [ "$s" -ne 0 ]; then
    # KI 122 (read 1): a call that failed after sbatch printed an id (a caffeinate lost mid-call refuses 3 inside the
    # substitution) still submitted that job: it is logged before the refusal, so the next fence counts it. The status
    # is taken with && || (delta read: under an inherited errexit, `x=$(...); s=$?` exits at the assignment)
    [[ "$raw" =~ ^([0-9]+)(;[A-Za-z0-9_-]+)?$ ]] || refuse 6 "the submission failed; see submit.err"
    echo "${BASH_REMATCH[1]} $LIMIT_S $NAME" >> "$LOG" \
        || refuse 7 "sbatch printed job ${BASH_REMATCH[1]} but the call failed (rc $s) and the log append failed: log it before any connect"
    refuse 6 "sbatch printed job ${BASH_REMATCH[1]} but the call failed (rc $s): the job IS submitted and logged, NOT registered: report it to cov2d and the director now"
  fi"""
# KI 122 (OPEN 2026-12-14, owner LR, director 2026-12-16): ssh_live SUPERVISES its ssh child instead of starting it
# after a one-time check.
SSH_LIVE_FIRST = 'ssh_live() { kill -0 "$CAF" 2>/dev/null || { echo "REFUSED: caffeinate (pid $CAF) is no longer running" >&7; exit 3; }'
SSH_LIVE_LAST = '             "${SSH[@]}" "$@"; }'
SSH_LIVE = r"""# KI 122: the ssh child is supervised. A watcher polls every 0.5 s while the child runs and TERMs it as soon as the
# checked process (CAF; on Linux this launcher itself) or this launcher is gone, so a launcher or caffeinate that dies
# mid-call leaves no ssh that completes later. After the child ends CAF is checked again: a CAF that died during the
# call refuses (3), whatever the call returned. Killing the local ssh does not recall a remote command it had already
# started (an sbatch): the fence and the census containment still cover that.
# alive PID: kill -0 also succeeds on a zombie (exited, not yet reaped; read 1), so ps must show the pid in a state
# other than Z. A pid ps cannot show is gone. The watcher sends TERM, then CONT (a stopped ssh keeps TERM pending and
# takes it on resuming); no KILL follows (delta read: a KILL after a grace could reach a recycled pid).
alive() {
  local s
  kill -0 "$1" 2>/dev/null && s=$(ps -o stat= -p "$1" 2>/dev/null) || return 1
  case $s in *Z*|"") return 1 ;; esac
}
ssh_live() {
  alive "$CAF" || { echo "REFUSED: caffeinate (pid $CAF) is no longer running" >&7; exit 3; }
  local sp wp rc me=$$
  { "${SSH[@]}" "$@" <&8 8<&- & } 8<&0      # an async child's stdin is /dev/null without job control: pass the call's
  sp=$!
  ( trap 'exit 0' TERM
    while kill -0 "$sp" 2>/dev/null; do
      { alive "$CAF" && alive "$me"; } || { kill -TERM "$sp"; kill -CONT "$sp"; exit 0; } 2>/dev/null
      sleep 0.5
    done ) < /dev/null > /dev/null 2>&1 &
  wp=$!
  wait "$sp"; rc=$?
  kill -TERM "$wp" 2>/dev/null; wait "$wp" 2>/dev/null
  alive "$CAF" || { echo "REFUSED: caffeinate (pid $CAF) stopped during an ssh call (rc $rc)" >&7; exit 3; }
  return "$rc"
}"""
# KI 123 (read 1): code.txt through rec, its lines chained so a middle failure is not lost
CODE_FIRST = 'W=$(shasum -a 256 "$0") || refuse 3 "the wrapper\'s sha256"'
CODE_LAST = '    > "$OUT/code.txt" || refuse 3 "code.txt"'
CODE_REC = CODE_FIRST + r"""
code_rec() { printf '%s\n' "$FILES_SHA" && echo "M $M" && echo "wrapper ${W%% *}" && echo "cov2d-ack $ACK" && echo "director-go $GO" && echo "exempt $EXEMPT"; }
rec "$OUT/code.txt" code_rec || refuse 3 "code.txt""" + '"'


# ---------------------------------------------------------------------------------------------------------------
# the blocks both connects replace in the same way
COMMON = [
    ("B=docs/orchestration/state/v2-20261130/eavail139/binding3", "B=docs/orchestration/state/v2-20261130/eavail139/binding3",
     f"B={B}"),
    ("ROOT=/pscratch/sd/j/josephrb/eav139-b3-p3", "ROOT=/pscratch/sd/j/josephrb/eav139-b3-p3", f"ROOT={ROOT}"),
    ('CONFIGS="__CONFIGS__"', 'CONFIGS="__CONFIGS__"', "INPUTS=$B/inputs.json"),
    ("# every binding file the job reads, with its sha256 (filled by fill_connect_b2.py from the committed files)",
     "# every binding file the job reads, with its sha256 (filled by fill_connect_b2.py from the committed files)",
     "# every file this connect pins, with its sha256 (filled by make_connect_order3.py from the committed files)"),
    (START_LINE, START_LINE, START),                      # KI 123
    (AWAKE_FIRST, AWAKE_LAST, AWAKE),
    (SSH_LIVE_FIRST, SSH_LIVE_LAST, SSH_LIVE),            # KI 122
    (CODE_FIRST, CODE_LAST, CODE_REC),                    # KI 123 (read 1)
    (END_LINE, END_LINE, END),                            # KI 123
]

JOB_HEADER = r"""#!/bin/bash
# EAVAIL139 order 3: the job's connects (ORDER3-BINDING.md). One compute job, on one debug node for at most 30 min:
# the declared deviation from the declaration's "login, 0 node-h". GENERATED by make_connect_order3.py from binding 3's
# reviewed connect template (../binding3/eavail139_b3p_connect.template.sh), by counted block replacements; every other
# line is the template's. The inputs were STAGED first, by eav139_order3_stage_connect.sh under its own GO (the
# director, 2026-12-12). This connect needs the job root that the stage made, holding STAGE-PASS.txt and staged/.
#   submit OUT M   local gates; the cert; the fence (no job of ours pending or running; no unlogged eav139_ job);
#                  showquota (used + NEED_BYTES + one display unit must stay <= 90%); the job root, its STAGE-PASS.txt,
#                  staged/ and A1 refused if any path component is a symlink; the PURGE-AGE listing (stat-only atimes
#                  of A1 and of every staged copy; any within 7 days of the 56-day purge window refuses); sbatch
#                  --test-only; the deploy clone at M in the existing job root; inputs.json copied in; every pinned file
#                  checked by sha256 on the remote; the m3246_g gate; one gpu debug job, logged in EAV139_LOG, and its squeue row.
#   fetch JID OUT M  the job's sacct row (QOS gpu_debug, account m3246_g) and its step rows; stdout and stderr; a tar of the job root's small
#                  files (no *.npz, *.root or *.tar payload; never staged/ or deploy/); every [STOP] line printed
#                  verbatim; the evidence: each PASS line once, both verify records clean over every input, and every
#                  planned product in the receipt with a digest, the phi_t copy at its recorded one.
# Nothing outside the job root is written on NERSC. No CFS path is touched.
# Exit codes: 0 OK; 2 usage; 3 a local gate (incl. power, D1); 4 the cert; 5 the fence; 6 a connect; 7 a remote or local check;
#             8 fetch: the job STOPped (its lines are printed and saved in OUT/STOP-LINES.txt)."""

STAGE_HEADER = r"""#!/bin/bash
# EAVAIL139 order 3: the STAGE connect (the director, 2026-12-12, conditions (1)-(3)). It submits no job. GENERATED by
# make_connect_order3.py from binding 3's reviewed connect template (../binding3/eavail139_b3p_connect.template.sh), by
# counted block replacements; every other line is the template's.
#   stage OUT M   local gates (every pinned file at its sha, M on origin/main, a clean checkout, the cov2d ack, the
#                 director's GO, power; no EAV139_EXEMPT_JOBS); the cert; caffeinate; a preflight script that writes
#                 nothing and prints one tagged line per fact, parsed exactly: hostname rc 0 and a loginNN host; hsi at
#                 /usr/bin/hsi, /usr/bin/python3, and tar, sha256sum, stat, find, readlink at file paths; tar --version rc 0
#                 and GNU tar; hsi ls rc 0, listing the archive once as a regular file of its recorded size in its
#                 recorded directory; no component of the job root a symlink; the job root absent; showquota (used +
#                 NEED_BYTES + one display unit must stay <= 90%); the NEW job root (mkdir, never -p, umask 077) and
#                 stage-in/ with the three committed lists; then eav139_order3_stage.sh by `bash -s`, in the login
#                 environment (hsi reads its token from ~/.netrc). On a PASS: refs.json and stage.log must both be fetched;
#                 exactly one STAGE PASS line, for 111 members, 8 references and this tar's sha; STAGE-PASS.txt exactly
#                 "STAGE PASS\n"; refs.json records each of stage-scratch.tsv's 8 references once, copied once, at its
#                 committed sha256, from one of its listed sources.
# The host is a login node through saul.nersc.gov, not dtn01: the RSN kit's DTN probe (2026-11-12) found no hsi there.
# Nothing outside the new job root is written on NERSC. No CFS path is touched.
# Exit codes: 0 OK; 2 usage; 3 a local gate (incl. power, D1); 4 the cert; 6 a connect; 7 a remote or local check;
#             8 the stage STOPped (its [STOP] lines are printed and saved in OUT/STOP-LINES.txt)."""

JOB_PATHS = r"""  # pscratch inputs only (no CFS path anywhere): the job root, its stage marker and staged/, and A1 (read in place)
  PATHS=$(cd "$R" && python3 -I -B -c '
import json, sys
d, root = json.load(open(sys.argv[1])), sys.argv[2]
ps = {"/pscratch/sd/j/josephrb", root, root + "/STAGE-PASS.txt", root + "/staged"}
ps |= {x["at"] for x in d["inputs"] if x["stage"] == "in-place" and x["at"].startswith("/pscratch/")}
bad = [p for p in ps if not p.startswith("/pscratch/") or any(c in ("", ".", "..") for c in p[1:].split("/"))]
sys.exit("non-pscratch or non-canonical path %r" % bad[0]) if bad else print(" ".join(sorted(ps)))' "$INPUTS" "$ROOT") \
      || refuse 3 "the path list"
"""[:-1]

JOB_REUSED = r"""  # the purge-age listing: stat-only atimes (stat does not move atime) of A1, read in place, and of every staged copy
  REUSED=$(cd "$R" && python3 -I -B -c '
import json, sys
d, root = json.load(open(sys.argv[1])), sys.argv[2]
ps = {x["at"] for x in d["inputs"] if x["stage"] == "in-place" and x["at"].startswith("/pscratch/")}
ps |= {root + "/" + x["at"] for x in d["inputs"] + list(d["cnull"].values()) if x["stage"] in ("hpss", "scratch")}
print(" ".join(sorted(ps)))' "$INPUTS" "$ROOT") || refuse 3 "the reused list"
"""[:-1]

JOB_SED = r"""  # the job script carries M and inputs.json's digest, and checks both on compute before reading anything (read 1)
  IN_SHA=$(shasum -a 256 < "$R/$INPUTS") || refuse 3 "inputs.json's sha256"; IN_SHA=${IN_SHA%% *}
  sed -e "s|__ROOT__|$ROOT|g" -e "s|__M__|$M|g" -e "s|__INPUTS_SHA__|$IN_SHA|g" "$SBT" > "$OUT/$NAME.sbatch" || refuse 3 "the job script"
"""[:-1]

JOB_DEPLOY = r"""  # the job root was made by the stage connect: it must hold STAGE-PASS.txt and staged/, and no deploy/, inputs.json,
  # job script or job output yet. Read 2: `test A && test B` does not trip `set -e` when A fails, so each compound
  # test carries its own `|| exit 9`; the marker is compared byte for byte with cmp, not through $(...)
  ssh_live "$HOST" "${RB[*]} \"set -eC; test -d $ROOT && test ! -L $ROOT || exit 9; \
      test -d $ROOT/staged && test ! -L $ROOT/staged || exit 9; printf 'STAGE PASS\\\\n' | cmp -s - $ROOT/STAGE-PASS.txt || exit 9; \
      for x in deploy inputs.json gen5d gen5d_fluxfix code env tmp cnull verify-before.json verify-after.json order3-receipt.json $NAME.sbatch; do test ! -e $ROOT/\\\$x && test ! -L $ROOT/\\\$x || exit 9; done; \
      git clone -q https://github.com/josephbaileyy/MINERvA-OmniFold.git $ROOT/deploy; \
      git -C $ROOT/deploy -c advice.detachedHead=false checkout -q $M; \
      test \\\"\\\$(git -C $ROOT/deploy rev-parse HEAD)\\\" = $M; st=\\\$(git -C $ROOT/deploy status --porcelain); test -z \\\"\\\$st\\\"\"" \
      < /dev/null > "$OUT/deploy.txt" 2>&1 || refuse 6 "the job root check or the deploy clone failed; see deploy.txt"
"""[:-1]

JOB_CODE = r"""  ssh_live "$HOST" "${RB[*]} \"set -eC; test -d $ROOT && test ! -L $ROOT || exit 9; test ! -e $ROOT/inputs.json; test ! -L $ROOT/inputs.json; cat > $ROOT/inputs.json\"" \
      < "$R/$INPUTS" > "$OUT/put-inputs.txt" 2>&1 || refuse 6 "writing inputs.json failed; see put-inputs.txt"
  CODE="""

JOB_REMOTE_SHA = r"""  ssh_live "$HOST" "${RB[*]} \"set -e; cd $ROOT/deploy; sha256sum $(printf '%s\n' "$FILES_SHA" | awk 'NF == 2 { printf "%s ", $2 }') $CODE $ROOT/$NAME.sbatch $ROOT/inputs.json\"" \
"""[:-1]

JOB_REMOTE_CHECK = r"""  (cd "$R" && python3 -I -B -c '
import sys
files, out, sb, sbsha, inp, insha = sys.argv[1:7]
want = {rel: sha for sha, rel in (l.split() for l in files.splitlines() if l.strip())}
want[sb] = sbsha
want[inp] = insha
got = dict(reversed(l.split("  ", 1)) for l in open(out).read().splitlines())
sys.exit(0 if got == want else "remote digests differ: %s" % sorted(set(got.items()) ^ set(want.items()))[:4])' \
      "$FILES_SHA" "$OUT/remote-sha.txt" "$ROOT/$NAME.sbatch" "$SB_SHA" "$ROOT/inputs.json" "$IN_SHA") \
      > "$OUT/remote-sha-check.txt" 2>&1 || refuse 7 "$(tail -1 "$OUT/remote-sha-check.txt")"
"""[:-1]

JOB_FETCH_TAR = r"""  # small files only, from the job root: the verify and receipt records, the stage marker, and the regular files of
  # stage/, cnull/, env/, gen5d/ and gen5d_fluxfix/ except *.npz/*.root/*.tar payloads; staged/ and deploy/ are never
  # listed. Every level checked not a link; every collection step's status kept (exit 9)
  ssh_live "$HOST" "${RB[*]} \"test -d $ROOT && test ! -L $ROOT || exit 1; cd $ROOT || exit 1; FL=\\\$(mktemp $ROOT/fetch-list.XXXXXX) || exit 9; \
      for f in verify-before.json verify-after.json order3-receipt.json STAGE-PASS.txt; do test ! -L \\\$f || exit 9; test -e \\\$f || continue; test -f \\\$f || exit 9; printf '%s\\\\0' ./\\\$f >> \\\$FL || exit 9; done; \
      for d in stage cnull env gen5d gen5d_fluxfix; do test ! -L \\\$d || exit 9; test -e \\\$d || continue; test -d \\\$d || exit 9; \
        find ./\\\$d -maxdepth 4 -type f ! -name '*.npz' ! -name '*.root' ! -name '*.tar' -size -64M -print0 >> \\\$FL || exit 9; done; \
      tar --null --no-recursion -T \\\$FL -cf -; trc=\\\$?; rm -f -- \\\$FL; exit \\\$trc\"" \
      < /dev/null > "$OUT/out.tar" 2> "$OUT/tar.err" || refuse 6 "the tar failed; see tar.err"
  mkdir -m 700 "$OUT/out" || refuse 3 "OUT/out"
  python3 -I -B -c '
import os, sys, tarfile
dest = sys.argv[2]
TOP = {"verify-before.json", "verify-after.json", "order3-receipt.json", "STAGE-PASS.txt"}
DIRS = {"stage", "cnull", "env", "gen5d", "gen5d_fluxfix"}
with tarfile.open(sys.argv[1]) as t:
    for m in t.getmembers():
        # "./" + plain relative components that resolve under OUT/out (binding 3 M11, ported)
        n = m.name[2:] if m.name.startswith("./") else None
        if n is None or not m.isreg() or not n or os.path.isabs(n) or n.startswith(".") \
                or any(c in ("", ".", "..") for c in n.split("/")) or n.count("/") > 4 \
                or n.endswith(".npz") or n.endswith(".root") or n.endswith(".tar") \
                or not (n in TOP if "/" not in n else n.split("/")[0] in DIRS) \
                or not os.path.realpath(os.path.join(dest, n)).startswith(os.path.realpath(dest) + os.sep):
            sys.exit("REFUSED: tar member %r" % m.name)
        if "/" in n:
            os.makedirs(os.path.join(dest, os.path.dirname(n)), mode=0o700, exist_ok=True)
        src = t.extractfile(m)
        fd = os.open(os.path.join(dest, n), os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o444)
        with os.fdopen(fd, "wb") as f:
            while True:
                b = src.read(1 << 22)
                if not b:
                    break
                f.write(b)' "$OUT/out.tar" "$OUT/out" > "$OUT/extract.txt" 2>&1 || refuse 7 "extract: $(tail -1 "$OUT/extract.txt")"
"""[:-1]

JOB_QOS = r"""    and rows[0][2] == "COMPLETED" and rows[0][3] == "0:0" and rows[0][6] == "gpu_debug" and rows[0][7] == "m3246_g"
sys.exit(0 if ok else 1)' "$OUT/sacct-job.txt" "$JID" "$NAME" || refuse 7 "job $JID is not one COMPLETED 0:0 gpu_debug m3246_g $NAME row: $(head -3 "$OUT/sacct-job.txt")"
"""[:-1]

JOB_EVIDENCE = r"""  # the evidence (read 1, made strict): each PASS line once and with its exact fields; both verify records row-for-row
  # equal to the LAPTOP's inputs.json (path and digest, got == want); the receipt's schema, tree and every planned .npz;
  # phi_t.npz's receipt row at its pin; the stage marker; then every receipt product and the phi_t.json copy
  # re-hashed ON THE REMOTE against the receipt and inputs.json
  for l in "^VERIFY before OK n=" "^C-NULL PASS " "^FLATTEN 139 OK " "^BUILD OK products=" "^VERIFY after OK n=" "^ORDER3 PASS "; do
    [ "$(grep -c "$l" "$OUT/job.out")" = 1 ] || refuse 7 "job.out does not hold exactly one line matching $l"
  done
  (cd "$R" && python3 -I -B -c '
import importlib.util, json, os, re, sys
d = json.load(open(sys.argv[1])); out, root, drv, jout, plist = sys.argv[2:7]
s = importlib.util.spec_from_file_location("drv", drv); b = importlib.util.module_from_spec(s); s.loader.exec_module(b)
bad, H = [], re.compile(r"[0-9a-f]{64}")
ents = d["inputs"] + list(d["cnull"].values())
exp = [(b.at(root, x), x["sha256"]) for x in ents]
for tag in ("before", "after"):
    try:
        v = json.load(open(os.path.join(out, "verify-%s.json" % tag)))
    except (OSError, ValueError):
        bad.append("verify-%s.json missing or unreadable" % tag)
        continue
    rows = v.get("rows") if isinstance(v, dict) else None
    if not isinstance(rows, list) or v.get("tag") != tag or v.get("bad") != [] or v.get("n") != len(exp) \
            or [(r.get("at"), r.get("want")) for r in rows if isinstance(r, dict)] != exp \
            or any(r.get("got") != r.get("want") for r in rows):
        bad.append("verify-%s.json is not row-for-row clean against inputs.json (%d rows)" % (tag, len(exp)))
lines = open(jout).read().splitlines()
c = d["cnull"]
def one(rx):
    m = [l for l in lines if re.fullmatch(rx, l)]
    return len(m) == 1
for tag in ("before", "after"):
    if not one(r"VERIFY %s OK n=%d" % (tag, len(exp))):
        bad.append("no exact VERIFY %s OK n=%d line" % (tag, len(exp)))
U = r"20\d\d-[01]\d-[0-3]\dT[0-2]\d:[0-5]\d:[0-5]\dZ"
if not one(r"C-NULL PASS p1 %s supp %s %s" % (c["p1"]["sha256"], c["supp"]["sha256"], U)):
    bad.append("the C-NULL PASS line does not name the inputs.json references")
for rx in (r"FLATTEN 139 OK " + U, r"ORDER3 PASS end " + U):      # read 2: the whole line, not its prefix
    if not one(rx):
        bad.append("no exact line %s" % rx.split(" 20")[0])
try:
    rec = json.load(open(os.path.join(out, "order3-receipt.json")))
except (OSError, ValueError):
    rec = {}
ps = rec.get("products") if isinstance(rec.get("products"), list) else []
prods, sizes = {}, {}
for p in ps:
    ok = isinstance(p, dict) and isinstance(p.get("path"), str) and H.fullmatch(str(p.get("sha256"))) \
        and isinstance(p.get("bytes"), int) and p["bytes"] > 0 and p["path"].endswith(".npz") \
        and (p["path"].startswith(root + "/gen5d/") or p["path"].startswith(root + "/gen5d_fluxfix/")) \
        and re.fullmatch(r"[A-Za-z0-9._/-]+", p["path"]) is not None and "/../" not in p["path"] \
        and "/./" not in p["path"] and "//" not in p["path"]      # read 2: plain, before any path reaches a shell
    if not ok or p["path"] in prods:
        bad.append("a malformed or repeated receipt row: %r" % (p,))
        break
    prods[p["path"]] = p["sha256"]
    sizes[p["path"]] = p["bytes"]
if rec.get("schema") != "eav139-order3-receipt/2" or rec.get("tree") != root + "/deploy":
    bad.append("the receipt schema or tree is wrong")
if not one(r"BUILD OK products=%d" % len(prods)):
    bad.append("the BUILD OK line does not count the receipt products (%d)" % len(prods))
want = sorted(o for _n, _k, _p, outs in b.plan(d, root, root + "/deploy") for o in outs if o.endswith(".npz"))
miss = [w for w in want if w not in prods]
if miss:
    bad.append("the receipt lacks %d planned product(s), first %s" % (len(miss), miss[0]))
if prods.get(root + "/gen5d_fluxfix/phi_t.npz") != b.entry(d, "phi_t (recorded; copied, never rebuilt)")["sha256"]:
    bad.append("the phi_t.npz copy is not at the recorded digest")
sp = os.path.join(out, "STAGE-PASS.txt")
if not os.path.isfile(sp) or open(sp, "rb").read() != b"STAGE PASS\n":      # bytes: no newline translation
    bad.append("STAGE-PASS.txt is missing or not exactly STAGE PASS")
# the remote re-hash list: every receipt product, and the phi_t.json copy at its inputs.json pin (no product row)
remote = dict(prods)
remote[root + "/gen5d_fluxfix/phi_t.json"] = b.entry(d, "phi_t record (copied)")["sha256"]
with open(plist, "w") as f:
    f.write("".join("%s  %s\n" % (remote[k], k) for k in sorted(remote)))
with open(plist + ".size", "w") as f:              # the receipt size of each product; phi_t.json has none (-)
    f.write("".join("%s %s\n" % (sizes.get(k, "-"), k) for k in sorted(remote)))
extra = sorted(set(prods) - set(want))
print("\n".join(bad) or "EVIDENCE OK: %d products, %d planned%s" % (len(prods), len(want), ("; extra: " + " ".join(extra)) if extra else ""))
sys.exit(1 if bad else 0)' "$INPUTS" "$OUT/out" "$ROOT" "$B/eav139_order3_build.py" "$OUT/job.out" "$OUT/products.sha256") \
      > "$OUT/evidence.txt" 2>&1 || refuse 7 "the evidence: $(head -3 "$OUT/evidence.txt")"
  # every receipt product, and the phi_t.json copy, on the remote now (read 2): each a regular single-link file, not a
  # link, of the receipt's size (stat -c, no -L), then re-hashed; the paths were checked plain above
  ssh_live "$HOST" "${RB[*]} \"cd $ROOT && stat -c '%F|%h|%s|%n' -- $(awk '{ printf "%s ", $2 }' "$OUT/products.sha256")\"" \
      < /dev/null > "$OUT/products-remote.stat" 2> "$OUT/products-remote-stat.err" || refuse 6 "the remote product stat failed"
  python3 -I -B -c '
import sys
want = [l.split(" ", 1) for l in open(sys.argv[1]).read().splitlines()]
got = [l.split("|", 3) for l in open(sys.argv[2]).read().splitlines()]
ok = len(want) > 0 and len(got) == len(want) and all(len(g) == 4 and g[3] == p and g[0] == "regular file" and g[1] == "1"
                                   and (n == "-" or g[2] == n) for (n, p), g in zip(want, got))
sys.exit(0 if ok else "a remote product is not a regular single-link file of the receipt size")' \
      "$OUT/products.sha256.size" "$OUT/products-remote.stat" > "$OUT/products-stat-check.txt" 2>&1 \
      || refuse 7 "$(tail -1 "$OUT/products-stat-check.txt")"
  ssh_live "$HOST" "${RB[*]} \"cd $ROOT && sha256sum -- $(awk '{ printf "%s ", $2 }' "$OUT/products.sha256")\"" \
      < /dev/null > "$OUT/products-remote.sha256" 2> "$OUT/products-remote.err" || refuse 6 "the remote product sha256 failed"
  cmp -s "$OUT/products.sha256" "$OUT/products-remote.sha256" || refuse 7 "the remote products or phi_t.json differ from the pins"
  echo "$(cat "$OUT/evidence.txt"); remote re-hash of $(grep -c . "$OUT/products.sha256") files (products + phi_t.json) OK"
"""[:-1]


SQUEUE_FENCE_LINE = ("""    ssh_live "$HOST" "${RB[*]} \\"squeue -h -u josephrb -o '%i|%j|%T'\\"" < /dev/null > "$OUT/squeue$1.txt" \\
"""[:-1])


# KI 120 (cov2d + the director, 2026-12-13): the exemption list names whole jobs by their BASE id, the way cov2d's
# registry records them, so that a pending array (squeue prints one row, `ID_[0-4%5]`) can be exempted at all. The
# grammar accepts BASE:name only; the fence maps a row's `BASE`, `BASE_N` or `BASE_[...]` id to BASE and requires the
# name to match exactly. A row whose id has any other form is never exempt.
D2_FIRST = ("# D2 (the director's read of 863fc6ab, choice (b)): foreign jobs the submit fence may ignore, as exact id:name "
            "pairs")
D2_LAST = '  [[ "${x#*:}" != eav139_* ]] || refuse 3 "EAV139_EXEMPT_JOBS may not exempt our own job \'$x\'"'
D2_BASE = r"""# D2 (the director's read of 863fc6ab, choice (b); KI 120, 2026-12-13): foreign jobs the submit fence may ignore, as
# BASE:name pairs copied from cov2d's ack for THIS connect (BASE = the job id, or an array's base id, which covers
# every task row of that array); empty or unset = none. No eav139_ job is ever exempt.
EXEMPT=${EAV139_EXEMPT_JOBS-}
[[ "$EXEMPT" != *$'\n'* && "$EXEMPT" != *$'\t'* && "$EXEMPT" != *$'\r'* ]] \
    || refuse 3 "EAV139_EXEMPT_JOBS holds a newline or tab: single-space-separated id:name pairs only"
read -r -a XS <<< "$EXEMPT"                  # no glob expansion of the entries
for x in "${XS[@]}"; do
  [[ "$x" =~ ^[0-9]+:[A-Za-z0-9_.-]+$ ]] || refuse 3 "EAV139_EXEMPT_JOBS entry '$x' is not BASE:name (a job or array base id)"
  [[ "${x#*:}" != eav139_* ]] || refuse 3 "EAV139_EXEMPT_JOBS may not exempt our own job '$x'""" + '"'
FENCE_FIRST = 'ex = {tuple(x.split(":", 1)) for x in sys.argv[2].split()}'
FENCE_LAST = ("""sys.exit("a job of ours is pending or running: %s" % left[:3] if left else 0)' "$OUT/squeue$1.txt" "$EXEMPT" \\""")
FENCE_BASE = r"""import re
ex = {tuple(x.split(":", 1)) for x in sys.argv[2].split()}
rows = [l for l in open(sys.argv[1]).read().splitlines() if l.strip()]
def key(l):                  # KI 120: (BASE, name) for an id BASE, BASE_N or BASE_[...]; None for any other id form
    f = l.split("|")
    m = re.fullmatch(r"([0-9]+)(?:_[0-9]+|_\[[0-9,%-]+\])?", f[0])
    return (m.group(1), f[1]) if m and len(f) >= 2 else None
for l in rows:
    if key(l) in ex:
        print("exempt by the cov2d ack:", l, flush=True)   # before the refusal reason, which tail -1 reports
left = [l for l in rows if key(l) not in ex]
""" + FENCE_LAST



# the director, 2026-12-15 (Joseph asked why the CPU-blocked items cannot run on GPU nodes): the job moves to one m3246_g
# gpu debug node, and binding 3's CPU-balance gate becomes the m3246_g gate every pilot login carries (login_refree.sh:
# "this submit's reservation ... is at most half the m3246_g balance"). The job script must carry the GPU binding.
GATE_OLD_FIRST = "  # the CPU-balance gate (the director, 2026-12-05): iris in this submit's own session, right before sbatch (the 11-24"
GATE_OLD_LAST = '  echo "$(cat "$OUT/cpu-balance.txt")"'
GPU_GATE = r"""  # the m3246_g balance gate (the director, 2026-12-15; the pilot logins' rule): iris in this submit's own session, right
  # before sbatch; the job script must bind -A m3246_g and -C gpu, and its HELD node-h (LIMIT_S / 3600 x its #SBATCH -N)
  # must be at most HALF of m3246_g's (Allocated - Charged). A missing, duplicated or unparseable row refuses.
  ssh_live "$HOST" 'timeout 120 iris' < /dev/null > "$OUT/iris.txt" 2> "$OUT/iris.err" || refuse 6 "iris failed; see iris.err"
  python3 -I -B -c '
import re, sys
lines = open(sys.argv[1]).read().splitlines()
hdr = [l.split() for l in lines if l.split()[:1] == ["Project"]]
if hdr != [["Project", "Charged(user)", "Allocated(user)", "Charged", "Allocated"]]:
    sys.exit("iris has no single header Project Charged(user) Allocated(user) Charged Allocated")
rows = [l.split() for l in lines if l.split()[:1] == ["m3246_g"]]
num = r"\d+(\.\d+)?"
if len(rows) != 1 or len(rows[0]) != 5 or not all(re.fullmatch(num, x) for x in rows[0][1:]):
    sys.exit("iris has no single parseable m3246_g row: %r" % rows)
charged, allocated = float(rows[0][3]), float(rows[0][4])
sb = open(sys.argv[3]).read().splitlines()
for want in ("#SBATCH -A m3246_g", "#SBATCH -C gpu"):
    if sb.count(want) != 1 or any(l.startswith(want.rsplit(" ", 1)[0] + " ") and l != want for l in sb):
        sys.exit("the job script does not bind exactly %r" % want)
nodes = [l.split()[2] for l in sb if l.startswith("#SBATCH -N ") and len(l.split()) == 3]
if len(nodes) != 1 or not nodes[0].isdigit():
    sys.exit("the job script has no single #SBATCH -N <n> line")
held = int(sys.argv[2]) / 3600 * int(nodes[0])
left = allocated - charged
print("m3246_g GPU: allocated %.1f, charged %.1f, remaining %.1f node-h; this job holds %.2f (limit x %s node(s)); at most half" % (allocated, charged, left, held, nodes[0]), flush=True)
sys.exit(0 if held <= left / 2 else "the job holds %.2f node-h > half the m3246_g balance %.1f: STOP and report, no override" % (held, left))' \
      "$OUT/iris.txt" "$LIMIT_S" "$OUT/$NAME.sbatch" > "$OUT/gpu-balance.txt" 2>&1 || refuse 7 "gpu balance: $(tail -1 "$OUT/gpu-balance.txt")"
  echo "$(cat "$OUT/gpu-balance.txt")"
"""[:-1]


def job_blocks():
    files = JOB_FILES + [f for f in gen_to_xsec5d_imports() if f not in JOB_FILES]
    return [
        ("#!/bin/bash", "#             8 fetch: the job STOPped (its lines are printed and saved in OUT/STOP-LINES.txt).", JOB_HEADER),
        *COMMON,
        ("NAME=__NAME__", "NEED_BYTES=__NEED_BYTES__",
         f"NAME={JOB_NAME}\nLIMIT={LIMIT}\nLIMIT_S={LIMIT_S}\nNEED_BYTES={need_job()}"),
        ('FILES_SHA="__FILES_SHA__"', 'FILES_SHA="__FILES_SHA__"', f'FILES_SHA="{files_sha(files)}"'),
        # rev 6 (the acting director's D01, 12-12): the fence's squeue sees hidden partitions (the cron xfer partition)
        (SQUEUE_FENCE_LINE, SQUEUE_FENCE_LINE, SQUEUE_FENCE_LINE.replace("squeue -h -u josephrb", "squeue --all -h -u josephrb")),
        # KI 120: exemptions by job or array BASE id (the grammar, then the fence's matcher)
        (D2_FIRST, D2_LAST, D2_BASE),
        (FENCE_FIRST, FENCE_LAST, FENCE_BASE),
        ("SBT=$R/$B/eavail139_b3p.sbatch.template", "SBT=$R/$B/eavail139_b3p.sbatch.template", "SBT=$R/$B/eav139_order3.sbatch"),
        ("""echo "local gates passed: P job, $(printf '%s\\n' "$FILES_SHA" | grep -c .) binding files at their shas, M $M, ack $ACK, GO $GO"
"""[:-1],
         """echo "local gates passed: P job, $(printf '%s\\n' "$FILES_SHA" | grep -c .) binding files at their shas, M $M, ack $ACK, GO $GO"
"""[:-1],
         """echo "local gates passed: order 3 job, $(printf '%s\\n' "$FILES_SHA" | grep -c .) pinned files at their shas, M $M, ack $ACK, GO $GO"
"""[:-1]),
        ("  # pscratch inputs only: every CFS source is excluded here and opened by literal path on compute (AMENDMENT 1)",
         '      || refuse 3 "the path list"', JOB_PATHS),
        ("  # the purge-age listing (binding 3 condition (b)): stat-only atimes of every REUSED input (stat does not move atime)",
         """print(" ".join(sorted(ps)))' $(for c in $CONFIGS; do echo "$B/$c"; done)) || refuse 3 "the reused list"
"""[:-1], JOB_REUSED),
        ('  sed -e "s|__FILES_LIST_SHA__|$FL_SHA|g" -e "s|__NAME__|$NAME|g" -e "s|__LIMIT__|$LIMIT|g" -e "s|__ROOT__|$ROOT|g" -e "s|__M__|$M|g" \\',
         '      -e "s|__PYTHON__|$PYTHON|g" "$SBT" > "$OUT/$NAME.sbatch" || refuse 3 "the job script"', JOB_SED),
        ("""  EPS=$(cd "$R" && python3 -I -B -c '""",
         '      < /dev/null > "$OUT/deploy.txt" 2>&1 || refuse 6 "the job root or a deploy clone failed; see deploy.txt"', JOB_DEPLOY),
        ("""  CODE=$(cd "$R" && python3 -I -B -c '""",
         """print(" ".join(sorted(code)))' $(for c in $CONFIGS; do echo "$B/$c"; done)) || refuse 3 "the code list"
"""[:-1], JOB_CODE),
        ("""  ssh_live "$HOST" "${RB[*]} \\"set -e; cd $ROOT/deploy; sha256sum $(printf '%s\\n' "$FILES_SHA" | awk 'NF == 2 { printf "%s ", $2 }') $CODE $ROOT/$NAME.sbatch\\"" \\""",
         """  ssh_live "$HOST" "${RB[*]} \\"set -e; cd $ROOT/deploy; sha256sum $(printf '%s\\n' "$FILES_SHA" | awk 'NF == 2 { printf "%s ", $2 }') $CODE $ROOT/$NAME.sbatch\\"" \\""",
         JOB_REMOTE_SHA),
        (("files, out, sb, sbsha = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4]", -2),
         '      > "$OUT/remote-sha-check.txt" 2>&1 || refuse 7 "$(tail -1 "$OUT/remote-sha-check.txt")"', JOB_REMOTE_CHECK),
        ("  # small files only: each family's out/ and stage/ regular files except *.npz/*.root, and the driver logs.",
         """                f.write(b)' "$OUT/out.tar" "$OUT/out" "$FAMS" > "$OUT/extract.txt" 2>&1 || refuse 7 "extract: $(tail -1 "$OUT/extract.txt")"
"""[:-1],
         JOB_FETCH_TAR),
        ('    and rows[0][2] == "COMPLETED" and rows[0][3] == "0:0" and rows[0][6] in ("regular", "regular_1") and rows[0][7] == "m3246"',
         """sys.exit(0 if ok else 1)' "$OUT/sacct-job.txt" "$JID" "$NAME" || refuse 7 "job $JID is not one COMPLETED 0:0 regular m3246 $NAME row: $(head -3 "$OUT/sacct-job.txt")"
"""[:-1],
         JOB_QOS),
        ("  for c in $CONFIGS; do", "  done", JOB_EVIDENCE),
        (GATE_OLD_FIRST, GATE_OLD_LAST, GPU_GATE),
        (JOBID_LINE, JOBID_LINE, JOBID),                  # KI 123
        (SUBMIT_FIRST, SUBMIT_LAST, SUBMIT),              # KI 122 (read 1): an id printed by a failed call is logged
        (STOPGREP_LINE, STOPGREP_LAST, STOPGREP),         # KI 123 + KI 129 (stderr [STOP]; read 1: binary, grep 2)
        ((ENDSTOP_LINE, -1), ENDSTOP_LAST, ENDSTOP),      # KI 123 (the STOP refusal: $STOPS, RECFAIL named)
    ]


STAGE_ARGS = r"""case "$MODE" in
stage) [ "$#" -eq 3 ] || [ "$#" -eq 4 ] || { echo "REFUSED: usage: stage OUT M [--check-only]"; exit 2; }
       JID=; OUT=$2; M=$3; FLAG=${4:-} ;;
*) echo "REFUSED: unknown mode '$MODE'"; exit 2 ;;
esac"""


def stage_body():
    quota = template_block("""  ssh_live "$HOST" 'showquota' < /dev/null > "$OUT/showquota.txt" 2>&1 || refuse 6 "showquota failed"
"""[:-1],
                           '  echo "$(cat "$OUT/quota.txt")"')
    return r"""# --- the stage: the tar record from inputs.json; the preflight (writes nothing); showquota; the new job root and its three
# lists; the stage script by bash -s in the login environment; its STAGE PASS line and records
TR=$(cd "$R" && python3 -I -B -c 'import json,sys; t=json.load(open(sys.argv[1]))["tar"]; print(t["sha256"], t["hpss_path"])' "$INPUTS") \
    || refuse 3 "the tar record in inputs.json"
read -r TAR_SHA HTAR <<< "$TR"
[[ "$TAR_SHA" =~ ^[0-9a-f]{64}$ ]] && [[ "$HTAR" =~ ^/home/j/josephrb/[A-Za-z0-9._-]+/[A-Za-z0-9._-]+\.tar$ ]] \
    || refuse 3 "the tar record '$TR'"
fsha() { local s; s=$(shasum -a 256 < "$R/$B/$1") || refuse 3 "sha256 of $1"; echo "${s%% *}"; }
MEM_SHA=$(fsha stage-members.txt); SUMS_SHA=$(fsha stage-hpss.sha256); SCR_SHA=$(fsha stage-scratch.tsv)
# the preflight (read 1): a script by `bash -s` that writes nothing; one tagged line per fact, each command's status
# on its own line; parsed exactly below (a line of any other form refuses)
ssh_live "$HOST" "env -u BASH_ENV -u ENV bash -s -- preflight $HTAR $ROOT" > "$OUT/preflight.txt" 2> "$OUT/preflight.err" <<'PRE' || refuse 6 "the preflight failed; see preflight.txt"
h=$(hostname -s); echo "HOST-RC $?"; echo "HOST $h"
for t in hsi tar sha256sum stat find readlink /usr/bin/python3; do p=$(command -v "$t"); echo "TOOL $t ${p:-NONE}"; done
v=$(tar --version < /dev/null); echo "TARV-RC $?"; echo "TARV ${v%%$'\n'*}"
o=$(hsi -q "ls -l $2" < /dev/null 2>&1); echo "HSI-RC $?"; printf '%s\n' "$o" | sed 's/^/HSI /'
d=$3; a=OK; while d=${d%/*}; [ -n "$d" ]; do [ -L "$d" ] && a="LINK $d"; done; echo "ANCESTOR $a"
if [ -e "$3" ] || [ -L "$3" ]; then echo "ROOT EXISTS"; else echo "ROOT ABSENT"; fi
echo "PREFLIGHT-END"
PRE
python3 -I -B -c '
import re, sys
t = open(sys.argv[1]).read().splitlines()
htar, size = sys.argv[2], sys.argv[3]
want = {"hsi": "/usr/bin/hsi", "/usr/bin/python3": "/usr/bin/python3"}
k = {}
hsi = []
for l in t:
    tag, _, v = l.partition(" ")
    if tag == "HSI":
        hsi.append(v)
    elif tag == "TOOL":
        n, _, q = v.partition(" ")
        if n in k.setdefault("TOOL", {}):
            sys.exit("the preflight names tool %s twice" % n)
        k["TOOL"][n] = q
    elif tag in ("HOST-RC", "HOST", "TARV-RC", "TARV", "HSI-RC", "ANCESTOR", "ROOT", "PREFLIGHT-END") and tag not in k:
        k[tag] = v
    else:
        sys.exit("the preflight holds an unexpected line: %r" % l[:120])
tools = k.get("TOOL", {})
bad = [m for m, ok in (
    ("it did not reach its end", "PREFLIGHT-END" in k and t[-1] == "PREFLIGHT-END"),
    ("hostname failed", k.get("HOST-RC") == "0"),
    ("the host is not a login node", re.fullmatch(r"login\d\d", k.get("HOST", "")) is not None),
    ("a tool is missing or not a file path", set(tools) == {"hsi", "tar", "sha256sum", "stat", "find", "readlink", "/usr/bin/python3"}
     and all(q.startswith("/") for q in tools.values())),
    ("hsi or python3 is not at its recorded path", all(tools.get(n) == q for n, q in want.items())),
    ("tar --version failed or is not GNU tar", k.get("TARV-RC") == "0" and k.get("TARV", "").startswith("tar (GNU tar) ")),
    ("hsi ls failed", k.get("HSI-RC") == "0"),
    ("a component of the job root is a symlink", k.get("ANCESTOR") == "OK"),
    ("the job root exists", k.get("ROOT") == "ABSENT")) if not ok]
if bad:
    sys.exit("preflight: " + "; ".join(bad))
d, name = htar.rsplit("/", 1)
row = [l.split() for l in hsi if len(l.split()) >= 9 and l.split()[-1] == name]
dirs = [i for i, l in enumerate(hsi) if l == d + ":"]
under = len(dirs) == 1 and len(row) == 1 and dirs[0] + 1 < len(hsi) and hsi[dirs[0] + 1].split() == row[0]   # read 2/3: THE row, first in its section
if len(row) != 1 or not row[0][0].startswith("-") or row[0][4] != size or not under:
    sys.exit("hsi ls does not list %s once, as a regular file of %s bytes, in %s: %r" % (name, size, d, row))
print("preflight: %s; tar %s; hsi %s; the archive lists at %s bytes; the job root and its parents are no links; it does not exist"
      % (k["HOST"], k["TARV"].split()[-1], tools["hsi"], size))' \
    "$OUT/preflight.txt" "$HTAR" "$TAR_BYTES" > "$OUT/preflight-check.txt" 2>&1 \
    || refuse 7 "$(tail -1 "$OUT/preflight-check.txt")"
echo "$(cat "$OUT/preflight-check.txt")"
# binding 3's showquota block, verbatim (its "P job" is this stage; NEED_BYTES is the stage's bound)
""" + quota + r"""
ssh_live "$HOST" "${RB[*]} \"set -eC; umask 077; test ! -e $ROOT; mkdir -m 700 $ROOT; test ! -L $ROOT; mkdir -m 700 $ROOT/stage-in\"" \
    < /dev/null > "$OUT/mkroot.txt" 2>&1 || refuse 6 "making the job root failed; see mkroot.txt"
for f in members.txt:stage-members.txt sums.sha256:stage-hpss.sha256 scratch.tsv:stage-scratch.tsv; do
  ssh_live "$HOST" "${RB[*]} \"set -eC; umask 077; test -d $ROOT/stage-in && test ! -L $ROOT/stage-in || exit 9; cat > $ROOT/stage-in/${f%%:*}\"" \
      < "$R/$B/${f#*:}" > "$OUT/put-${f%%:*}.txt" 2>&1 || refuse 6 "writing stage-in/${f%%:*} failed"
done
kill -0 "$CAF" 2>/dev/null || refuse 3 "caffeinate (pid $CAF) is no longer running"
echo "stage start $(date -u +%T)Z"
ssh_live "$HOST" "env -u BASH_ENV -u ENV bash -s -- $ROOT $MEM_SHA $SUMS_SHA $SCR_SHA $TAR_SHA $HTAR" < "$STAGE" > "$OUT/stage.out" 2> "$OUT/stage.err"
src=$?
echo "stage rc=$src $(date -u +%T)Z"
# KI 123 (read 1): the STOP decision is the scan, not its receipt (grep -a: binary bytes read as text; grep 2 counts
# as a STOP); a receipt that cannot be written is named in RECFAIL. Each download's status is kept in GRC, so a
# failed .rc receipt does not stop the PASS checks.
STOPS=$(grep -a '^\[STOP\]' "$OUT/stage.out") && sgrc=0 || sgrc=$?   # && || : safe under errexit
[ "$sgrc" -le 1 ] || STOPS="${STOPS:+$STOPS
}[STOP-UNKNOWN] grep rc $sgrc: stage.out could not be scanned for [STOP] lines"
stop_rec() { [ -z "$STOPS" ] || printf '%s\n' "$STOPS"; }
rec "$OUT/STOP-LINES.txt" stop_rec || { RECFAIL="$RECFAIL STOP-LINES.txt"; echo "RECORD FAILED: STOP-LINES.txt"; }
# printed now (delta read): a caffeinate lost during a download below exits 3 at once, and the STOP must already show
[ -z "$STOPS" ] || { echo "=== [STOP] lines for cov2d and the director, verbatim ==="; printf '%s\n' "$STOPS"; }
GRC=
for f in refs.json stage.log; do
  ssh_live "$HOST" "${RB[*]} \"test -f $ROOT/stage/$f && test ! -L $ROOT/stage/$f || exit 1; cat $ROOT/stage/$f\"" \
      < /dev/null > "$OUT/$f" 2> "$OUT/get-$f.err"
  grc=$?; GRC="$GRC $f:$grc"
  rec "$OUT/get-$f.rc" echo "$grc" || { RECFAIL="$RECFAIL get-$f.rc"; echo "RECORD FAILED: get-$f.rc"; }
done
if [ -n "$STOPS" ] || [ "$src" != 0 ]; then
  rec "$OUT/end_utc.txt" date -u +%FT%TZ || RECFAIL="$RECFAIL end_utc.txt"
  refuse 8 "the stage STOPped (rc $src); send the [STOP] lines printed above (OUT/STOP-LINES.txt) to cov2d and the director now, verbatim, and touch nothing on NERSC${RECFAIL:+. Records not written:$RECFAIL}"
fi
# a PASS needs both records (read 1): a missing refs.json or stage.log refuses
for f in refs.json stage.log; do
  case "$GRC " in *" $f:0 "*) ;; *) false ;; esac && [ -s "$OUT/$f" ] || refuse 7 "the stage passed but $ROOT/stage/$f could not be read (get-$f.err)"
done
PASSL=$(grep '^STAGE PASS ' "$OUT/stage.out")
[[ "$PASSL" =~ ^STAGE\ PASS\ 20[0-9]{2}-[01][0-9]-[0-3][0-9]T[0-2][0-9]:[0-5][0-9]:[0-5][0-9]Z\ members=111\ refs=8\ tar=$TAR_SHA$ ]] \
    || refuse 7 "stage.out does not hold exactly one STAGE PASS line for 111 members, 8 references and tar $TAR_SHA"
ssh_live "$HOST" "${RB[*]} \"test -f $ROOT/STAGE-PASS.txt && test ! -L $ROOT/STAGE-PASS.txt || exit 1; cat $ROOT/STAGE-PASS.txt\"" \
    < /dev/null > "$OUT/STAGE-PASS.txt" 2> "$OUT/pass-check.err" || refuse 7 "STAGE-PASS.txt could not be read"
printf 'STAGE PASS\n' | cmp -s - "$OUT/STAGE-PASS.txt" || refuse 7 "STAGE-PASS.txt is not exactly the line STAGE PASS"
python3 -I -B -c '
import json, sys
r = json.load(open(sys.argv[1]))
tsv = [l.split("\t") for l in open(sys.argv[2]).read().splitlines()]
want = {x[1]: x[0] for x in tsv}
rows = r.get("refs") if r.get("schema") == "eav139-order3-refs/1" else None
if not isinstance(rows, list) or len(rows) != 8 or len(want) != 8 or sorted(x.get("at") for x in rows) != sorted(want):
    sys.exit("refs.json does not record the 8 references of stage-scratch.tsv, once each")
bad = []
for x in rows:
    c = [y for y in x.get("tried", []) if y.get("result") == "copied"]
    src = [y[2:] for y in tsv if y[1] == x["at"]][0]
    if x.get("want") != want[x["at"]] or len(c) != 1 or c[0].get("src") != x.get("copied_from") \
            or c[0].get("sha256") != want[x["at"]] or x.get("copied_from") not in src:
        bad.append(x["at"])
    else:
        print("%s  from %s  atime age %s d" % (x["at"].rsplit("/", 1)[1], x["copied_from"], c[0].get("atime_age_days")))
sys.exit("refs.json: not one copy at the committed sha256 from a listed source: %s" % bad if bad else 0)' \
    "$OUT/refs.json" "$R/$B/stage-scratch.tsv" > "$OUT/refs-check.txt" 2>&1 || refuse 7 "refs: $(tail -1 "$OUT/refs-check.txt")"
cat "$OUT/refs-check.txt"
echo "$PASSL"
"""[:-1]


def stage_blocks():
    tb, _ = tar_bytes()
    return [
        ("#!/bin/bash", "#             8 fetch: the job STOPped (its lines are printed and saved in OUT/STOP-LINES.txt).", STAGE_HEADER),
        ('case "$MODE" in', "esac", STAGE_ARGS),
        *COMMON,
        ("NAME=__NAME__", "NEED_BYTES=__NEED_BYTES__", f"NAME={STAGE_NAME}\nNEED_BYTES={need_stage()}\nTAR_BYTES={tb}"),
        ('FILES_SHA="__FILES_SHA__"', 'FILES_SHA="__FILES_SHA__"', f'FILES_SHA="{files_sha(STAGE_FILES)}"'),
        ("SBT=$R/$B/eavail139_b3p.sbatch.template", "SBT=$R/$B/eavail139_b3p.sbatch.template", "STAGE=$R/$B/eav139_order3_stage.sh"),
        ("LOG=${EAV139_LOG:?EAV139_LOG (the submission log) is required}",
         "LOG=${EAV139_LOG:?EAV139_LOG (the submission log) is required}",
         "# no submission log: the stage submits no job"),
        ('[ ! -L "$LOG" ] || refuse 3 "the submission log is a symlink"', "fi", ""),
        # read 1: the stage submits no job and runs no fence, so it takes no exemption list; a set one refuses
        ("# D2 (the director's read of 863fc6ab, choice (b)): foreign jobs the submit fence may ignore, as exact id:name pairs",
         "done",
         '[ -z "${EAV139_EXEMPT_JOBS-}" ] || refuse 3 "EAV139_EXEMPT_JOBS is set: the stage submits no job and takes no exemptions"\n'
         "EXEMPT="),
        ("""echo "local gates passed: P job, $(printf '%s\\n' "$FILES_SHA" | grep -c .) binding files at their shas, M $M, ack $ACK, GO $GO"
"""[:-1],
         """echo "local gates passed: P job, $(printf '%s\\n' "$FILES_SHA" | grep -c .) binding files at their shas, M $M, ack $ACK, GO $GO"
"""[:-1],
         """echo "local gates passed: order 3 stage, $(printf '%s\\n' "$FILES_SHA" | grep -c .) pinned files at their shas, M $M, ack $ACK, GO $GO"
"""[:-1]),
        ('NEED=1800; [ "$MODE" = submit ] && NEED=7200', 'NEED=1800; [ "$MODE" = submit ] && NEED=7200',
         'NEED=7200                     # the stage fetches and checks a 7.5 GB archive: two hours of cert'),
        ("submit)", "esac", stage_body()),     # the body's case: resolved by build_one() from its unique submit) line
    ]


def build_one(blocks):
    tmpl = TEMPLATE.read_text().split("\n")
    # the template has two `case "$MODE" in` lines (argument parsing and the body): resolve the body's by its next line
    fixed = []
    for first, last, new in blocks:
        if isinstance(first, tuple):            # (a unique line, an offset): the block starts that many lines from it
            hits = [k for k, l in enumerate(tmpl) if l == first[0]]
            if len(hits) != 1:
                raise Refused(f"offset anchor found {len(hits)} times: {first[0]!r}")
            fixed.append((tmpl[hits[0] + first[1]], last, new, hits[0] + first[1]))
            continue
        if first == "submit)":
            i = [k for k, l in enumerate(tmpl) if l == "submit)"]
            if len(i) != 1:
                raise Refused("the body's submit) line is not unique")
            fixed.append(("case \"$MODE\" in#BODY", last, new, i[0] - 1))
        else:
            fixed.append((first, last, new, None))
    spans = []
    for first, last, new, at in fixed:
        if at is None:
            hits = [k for k, l in enumerate(tmpl) if l == first]
            if len(hits) != 1:
                if first == 'case "$MODE" in':
                    hits = hits[:1]          # argument parsing: the FIRST of the two (the body's is replaced as #BODY)
                else:
                    raise Refused(f"first anchor found {len(hits)} times: {first!r}")
            i = hits[0]
        else:
            i = at
            if first.endswith("#BODY") and tmpl[i] != 'case "$MODE" in':
                raise Refused("the line before submit) is not the body's case")
        j = next((k for k in range(i, len(tmpl)) if tmpl[k] == last), None)
        if j is None:
            raise Refused(f"last anchor not found after {first!r}: {last!r}")
        spans.append((i, j, new))
    spans.sort()
    for (a, b, _), (c, d, _) in zip(spans, spans[1:]):
        if c <= b:
            raise Refused(f"two blocks overlap at template lines {a + 1}-{b + 1} and {c + 1}-{d + 1}")
    out = list(tmpl)
    for i, j, new in reversed(spans):
        out[i:j + 1] = new.split("\n") if new != "" else []
    text = "\n".join(out)
    if re.search(r"__[A-Z_]+__", "\n".join(l for l in text.split("\n") if "s|__ROOT__|" not in l)):
        raise Refused("a placeholder is left")
    if re.search(r"\$CONFIGS|\$FAMS|\$EPS|\$PAR\b|eav139-b3-p[0-9]|binding3", text.replace("../binding3/eavail139_b3p_connect.template.sh", "")):
        raise Refused("a binding-3-only name is left: " + re.search(r"\$CONFIGS|\$FAMS|\$EPS|\$PAR\b|eav139-b3-p[0-9]|binding3",
                      text.replace("../binding3/eavail139_b3p_connect.template.sh", ""))[0])
    return text, [(i, j) for i, j, _ in spans]


# every replaced template span (1-based first and last line) and the sha256 of the template lines it replaces; main()
# refuses any other (read 2: a gate inserted inside a span would otherwise be dropped silently). The harness holds
# its own copy of this table (test_connect_order3.PINNED_SPANS).
SPAN_PINS = {
    "eav139_order3_connect.sh": [
        (1, 17, '5cad79efce146b52c53509216a486bde4793a3fe09ac719afff627855ece4c8e'),
        (35, 35, '20b26af4633b930f2a68b1f0876ec3c192fa00523478675e751686a3b8ad7a6d'),
        (36, 36, 'd17638e9df4d1432aa010599bf09e4b7065559aedfea98ef80b153ebd4d44578'),
        (37, 41, '968e623c94507a7e9a98ccdfecc72822156c275882f761f7f860b1b27703f495'),
        (44, 44, '479cdefb241889ab55d782bb90cde978a9f8a5194611a57b3f0905ea523367dc'),
        (45, 45, 'e0066e669fa0a8adb8eb6d50249cb2ca512111a0855e6fcd8a551522213a18c9'),
        (46, 46, 'f22e24551f828e0f56030065fc24dbfbacf734e4fffea42405c8de7fc99fd69f'),
        (51, 51, '611e943b3e7af3f04503210677c31fecb1a9c2b9839c50fa6c19302cf6b0d853'),
        (71, 79, 'be0794dd8c67796ff025d1cb39108aeb92e96780e818ca59839e8c708e62a7d3'),
        (87, 87, '379e505481ff90b91c2f7d6f0e23cbe7e09f9b3890a5caefc1a52b5f3f12cd30'),
        (128, 128, '2544a5e6f8abc90fbe2a236471b2c4d756a30ac2258cf4787e9ae052e83983a1'),   # KI 122/123 (2026-12-16)
        (129, 137, '6118459de54d82a757dc7c06dde7e8b66cfea1e4af2fd6e890d6fc24704808b7'),
        (141, 142, '16959e39f467838749fe757c289b246a2be7987a0ed8484e5bebe4ec64ec59bc'),   # KI 122/123 (2026-12-16)
        (143, 145, '727f2ad2a90934cd6e4551e94ec217ccd55b99f05e5e51b9849b97929c733724'),   # KI 122/123 read 1 (2026-12-16)
        (152, 152, '5accf95e9beb58c54cfdae3c3a7bc7adbe2ecb62f4f526331e3639d693e274d9'),
        (156, 162, 'daac179290877fd921b65a0a0cc2ec5ec8c6d5bf015bf9e23d45cb6c58b648aa'),
        (202, 212, '2bbe068ee3937fc4873cf30bf9856808f8cf83c218a575eaa584a98fee5b43eb'),
        (215, 221, '08ea6dce3843108fbcd0825f37db17318b4847603fe43169f16c01cf42ca89c3'),
        (244, 246, 'f91fd45a839acee0a3f0a53d21999e1f6d7af5fac1923332b33952a6ad95c9b4'),
        (251, 260, '0d81282af0d6bf376fc0e74a667688b9f9a53fc1bef09de7084b13a4751bf97c'),
        (265, 270, '21774197566f9c28b1e2c5ca8d3facf2dfaf04f43afe7283300c1d65d2c200b0'),
        (271, 271, '13be4359cd2dfa3a1ce8c3dd6cc477b7fe56edde1d1693c06c17db64106940c6'),
        (273, 283, '625de1317dae09409c970b307112a911d22a21d224d6e011f669389be82ff4d4'),
        (285, 309, '46074ec726190bedaa835766988642428601d7841320d627978de85c7a75cf4c'),   # the CPU gate -> the m3246_g gate (12-15)
        (311, 312, '7a69f33975048876ead80d8a02798be74a4f60695c25c58a21658a8b64587a67'),   # KI 122/123 read 1 (2026-12-16)
        (317, 317, '6d9800957fa4be534e97ebfe6da480a735d712cf60b44db52a525ffed2d9e75a'),   # KI 122/123 (2026-12-16)
        (341, 344, 'c4c87e113be64c3e0931f4ce5cf275207c154371b5235d9e8575b38b88c7c58f'),   # KI 122/123 read 1 (2026-12-16)
        (345, 383, '3a7a4dd91ddf12dee38b0370c6c4ef25b4522e2f5216c8b6c8b3613d8e6bd20e'),
        (384, 387, 'f7382a758665c23e7305764e832e05e981a93c46a9ec7b59c36db28c92ed6e85'),   # KI 122/123 read 1 (2026-12-16)
        (392, 393, '54740e10799a5ebba939a5d92ece22e8485d76a1a3cd73977360ef1ec1ee5247'),
        (394, 490, 'e5048f90696860735c96f2489b02d17cc766281dba2a602c0abcaacc1b79f77c'),
        (493, 493, '1e2ec7e076cd9d84010c5019c9cceafa761bcd17787fb248ad4f6900bf93cb34'),   # KI 122/123 (2026-12-16)
    ],
    "eav139_order3_stage_connect.sh": [
        (1, 17, '5cad79efce146b52c53509216a486bde4793a3fe09ac719afff627855ece4c8e'),
        (21, 28, '288e56f59c931af64de33f860cdb346a144fa460a4a94735e32e2e0918986991'),
        (35, 35, '20b26af4633b930f2a68b1f0876ec3c192fa00523478675e751686a3b8ad7a6d'),
        (36, 36, 'd17638e9df4d1432aa010599bf09e4b7065559aedfea98ef80b153ebd4d44578'),
        (37, 41, '968e623c94507a7e9a98ccdfecc72822156c275882f761f7f860b1b27703f495'),
        (44, 44, '479cdefb241889ab55d782bb90cde978a9f8a5194611a57b3f0905ea523367dc'),
        (45, 45, 'e0066e669fa0a8adb8eb6d50249cb2ca512111a0855e6fcd8a551522213a18c9'),
        (46, 46, 'f22e24551f828e0f56030065fc24dbfbacf734e4fffea42405c8de7fc99fd69f'),
        (51, 51, '611e943b3e7af3f04503210677c31fecb1a9c2b9839c50fa6c19302cf6b0d853'),
        (65, 65, '878a80153578f094c94a182bc47753641cad44cfe9a0457e6d89794f4c62a2b8'),
        (71, 80, '51595ad1e4e171edc984bd85ec2ffc6d9cebc1ea54336636aef75bdc8e52d88e'),
        (81, 86, 'cc9106d2ac13a3e07cda12c766a42761a0817df937744ffe2daf78ef1cc9696c'),
        (87, 87, '379e505481ff90b91c2f7d6f0e23cbe7e09f9b3890a5caefc1a52b5f3f12cd30'),
        (122, 122, 'c2c8b9f988079ad390f9ef2b9fbabd83a4e41ae200e92251244ab0579ca10f9d'),
        (128, 128, '2544a5e6f8abc90fbe2a236471b2c4d756a30ac2258cf4787e9ae052e83983a1'),   # KI 122/123 (2026-12-16)
        (129, 137, '6118459de54d82a757dc7c06dde7e8b66cfea1e4af2fd6e890d6fc24704808b7'),
        (141, 142, '16959e39f467838749fe757c289b246a2be7987a0ed8484e5bebe4ec64ec59bc'),   # KI 122/123 (2026-12-16)
        (143, 145, '727f2ad2a90934cd6e4551e94ec217ccd55b99f05e5e51b9849b97929c733724'),   # KI 122/123 read 1 (2026-12-16)
        (147, 492, 'e449bb254a40aa645ca5c47a50ad60c7231b638d1ac8c3d05bbebf5b70a96fe7'),
        (493, 493, '1e2ec7e076cd9d84010c5019c9cceafa761bcd17787fb248ad4f6900bf93cb34'),   # KI 122/123 (2026-12-16)
    ],
}

# RETIRED (the director, STOP-FILE-1223, 2026-12-23): order 3 is closed, and these connects take any text as a token or
# a GO. Line 2 of both, right after the shebang, refuses before anything else runs. The span pins above hold the text
# without it. make_connect_2k.py takes this line out of its parent again and puts it into its own output.
RETIRED = 'echo "REFUSED: retired 2026-12-23, its work is done and nobody starts it again (the director, STOP-FILE-1223)"; exit 2\n'


def retire(text):
    if not text.startswith("#!/bin/bash\n") or RETIRED in text:
        raise Refused("no bash shebang on line 1, or already retired")
    return text.replace("#!/bin/bash\n", "#!/bin/bash\n" + RETIRED, 1)


OUTPUTS = {"eav139_order3_connect.sh": job_blocks, "eav139_order3_stage_connect.sh": stage_blocks}


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    check = argv == ["--check"]
    if argv not in ([], ["--check"]):
        print(__doc__)
        return 2
    bad, texts = [], {}
    for name, blocks in OUTPUTS.items():          # read 3: both outputs are built and checked before either is written
        try:
            text, spans = build_one(blocks())
            tmpl = TEMPLATE.read_text().split("\n")
            got = [(i + 1, j + 1, hashlib.sha256("\n".join(tmpl[i:j + 1]).encode()).hexdigest()) for i, j in sorted(spans)]
            if got != SPAN_PINS[name]:
                raise Refused("the replaced spans or their template lines differ from SPAN_PINS: %s"
                              % sorted(set(got) ^ set(SPAN_PINS[name]))[:2])
        except Refused as e:
            print(f"REFUSED {name}: {e}")
            return 2
        texts[name] = retire(render_power.apply(text))
    for name, text in texts.items():
        dst = HERE / name
        if check:
            if not dst.is_file() or dst.read_text() != text:
                bad.append(name)
            continue
        dst.write_text(text)
        os.chmod(dst, 0o755)
        print(f"{hashlib.sha256(text.encode()).hexdigest()}  {name}")
    if check:
        print("connects: " + ("OK" if not bad else "DRIFT " + " ".join(bad)))
        return 1 if bad else 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
