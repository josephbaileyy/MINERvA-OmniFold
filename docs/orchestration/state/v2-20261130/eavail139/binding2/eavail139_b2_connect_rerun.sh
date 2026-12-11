#!/bin/bash
# EAVAIL139 binding 2: the connects for one phase (rerun: pilot = BeamAngleX_1; prod = the other nine), per
# EAVAIL139-BINDING-2.md. Each runs on its own GO, after a separate, unpiped cert check and a fresh cov2d ack, and is
# submitted LAST in its ON block (the director, 2026-12-04).
#   submit OUT M   local gates; the cert; the fence (no job of ours pending or running; no unlogged eav139_ job);
#                  showquota; every configured pscratch input canonical on login, the ENSEMBLE section 8 dumps among
#                  them (the CFS sources are NOT touched from login: the job reads them IN PLACE by literal path on
#                  compute, binding 2 AMENDMENT 1); sbatch --test-only; a NEW job root (mkdir, never -p) with one
#                  namespace per endpoint; the deploy clone at M; every binding and code file checked by sha256 on the
#                  remote; one compute job, logged in EAV139_LOG.
#   fetch JID OUT M  the job's sacct row; its stdout and stderr; per endpoint, a tar of out/'s small files (no *.npz
#                  payloads, no symlinks); every [STOP] line printed verbatim.
# Nothing outside the new job root is written on NERSC.
# Exit codes: 0 OK; 2 usage; 3 a local gate (incl. power, D1); 4 the cert; 5 the fence; 6 a connect; 7 a remote or local check;
#             8 fetch: the job STOPped (its lines are printed and saved in OUT/STOP-LINES.txt).
umask 077
set -C
MODE=${1:-}
case "$MODE" in
submit) [ "$#" -eq 3 ] || [ "$#" -eq 4 ] || { echo "REFUSED: usage: submit OUT M [--check-only]"; exit 2; }
        JID=; OUT=$2; M=$3; FLAG=${4:-} ;;
fetch)  [ "$#" -eq 4 ] || [ "$#" -eq 5 ] || { echo "REFUSED: usage: fetch JOBID OUT M [--check-only]"; exit 2; }
        JID=$2; OUT=$3; M=$4; FLAG=${5:-}
        [[ "$JID" =~ ^[0-9]+$ ]] || { echo "REFUSED: job id '$JID'"; exit 2; } ;;
*) echo "REFUSED: unknown mode '$MODE'"; exit 2 ;;
esac
[ -n "$OUT" ] && [[ "$M" =~ ^[0-9a-f]{40}$ ]] || { echo "REFUSED: usage: OUT and a 40-hex M"; exit 2; }
[[ "$OUT" == /* ]] || { echo "REFUSED: OUT must be an absolute path (later steps change directory)"; exit 2; }  # read b2-r4
case "$FLAG" in ""|--check-only) ;; *) echo "REFUSED: unknown flag '$FLAG'"; exit 2 ;; esac

D=$(cd "$(dirname "$0")" && pwd -P) || { echo "REFUSED: cannot resolve the script directory"; exit 3; }
R=$(git -C "$D" rev-parse --show-toplevel) || { echo "REFUSED: the script is not in a git checkout"; exit 3; }
B=docs/orchestration/state/v2-20261130/eavail139/binding2
PHASE=rerun
ROOT=/pscratch/sd/j/josephrb/eav139-b2-rr0
NAME=eav139_b2r0
LIMIT=00:50:00
LIMIT_S=3000
PAR=1
# M15: the conda package set the job must have ('none' for the pilot, which records it; the pilot's sha for prod)
ENV_SHA=b98508218de7c50286fa1c08b8d467cb47a0996596ecb4fa235f03c965a375ea
KEEP_BYTES=153600
# read b3-p-r1 (ported): the deploy clone the submission writes (at M); AMENDMENT 1 has no dump tree to clone
DEPLOY_BYTES=2001541374
CONFIGS="config-rerun-Muon_Energy_MINOS_0.json"
# every binding file the job reads, with its sha256 (filled by fill_connect_b2.py from the committed files)
FILES_SHA="a5fb37d45ebee8004c216c0634f730cf6a84b5828cc62aaf4bc7c22d1bc902b5 docs/orchestration/state/v2-20261130/eavail139/binding2/eavail139_b2_job.py
4fa708ad4ad82f167d21b8dcec3106b0a17139c1bf16e78f80ee1786b64cddc1 docs/orchestration/state/v2-20261130/eavail139/binding2/eavail139_cexact.py
fb793f1a6b4f5544f278ae9a902751ce8ea1235a6f82ac0f58bcb9f6bbcda79c docs/orchestration/state/v2-20261130/eavail139/binding2/eavail139_b2.sbatch.template
8573f1f70b4c88a7bb4e5cc1dc10d6156cbaa38c8d77b6cdf175c29b2f9bee79 docs/orchestration/state/v2-20261130/eavail139/binding2/protected-list.txt
ea4d382ee9a7dfe069c84b2e51f47f722cbdc2b08efcb094355e72197a607e2e docs/orchestration/state/v2-20261130/eavail139/binding2/eavail139_release_ratio.py
745b08024f7cee031db7006074693f78fc960e7d4c9cd6ae7f14879ef9131004 docs/orchestration/state/v2-20261130/eavail139/binding2/eavail139_lstat.py
facb862f139d7c265e9da83a1ab9e2f44a48aa3b8621bed772b8a2dbe02cd5ce docs/orchestration/state/v2-20261130/eavail139/binding2/config-rerun-Muon_Energy_MINOS_0.json
b3d5585ba330360df9d74f14f4332a07765fc813f820c09a52f1cba988e4fa3c docs/orchestration/state/v2-20261130/eavail139/binding2/receipts/diag-fetch-20261211T044301Z/sacct-job.txt
62cc6405f9991bfc5ccee0a5d4e89cd0d97eb685e3ab46aeb9814e08537da151 docs/orchestration/state/v2-20261130/eavail139/binding2/receipts/diag-fetch-20261211T044301Z/sacct-steps.txt
4fc1a639c1198943052f2a7d9affee63b2a1f780f2de64e7e40c9f181d0a220b docs/orchestration/state/v2-20261130/eavail139/binding2/receipts/pilot-fetch-20261210T080522Z/sacct-job.txt
e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855 docs/orchestration/state/v2-20261130/eavail139/binding2/receipts/pilot2-fetch-20261210T161657Z/STOP-LINES.txt
0e7c3384eab6c3f6176af316ae146317c399dd50e10fff1716de8ea9cfefb0dd docs/orchestration/state/v2-20261130/eavail139/binding2/receipts/pilot2-fetch-20261210T161657Z/job.out
3336bc0d660e8178e42b21f5940e185d3c2100a922a13434d3bd7a49a86e84dd docs/orchestration/state/v2-20261130/eavail139/binding2/receipts/pilot2-fetch-20261210T161657Z/out/BeamAngleX_1/out/SHA256SUMS
f583adf8a01b21fa8e2c95560569b30361a6e5b7a3b3d94c761b08f4673e89c7 docs/orchestration/state/v2-20261130/eavail139/binding2/receipts/pilot2-fetch-20261210T161657Z/out/BeamAngleX_1/out/preflight.json
76df81c27bf574f2aa029c684b65d1d58f2ad33430d62d9a76ade109df05684d docs/orchestration/state/v2-20261130/eavail139/binding2/receipts/pilot2-fetch-20261210T161657Z/out/BeamAngleX_1/out/protected-end.json
f24789d8f188144f4d3013bf78e58b0ba89bf5a23a46ffd07e02d23d8e726646 docs/orchestration/state/v2-20261130/eavail139/binding2/receipts/pilot2-fetch-20261210T161657Z/out/BeamAngleX_1/out/steps.json
2dbc350500ff15c868647ffa0b9d593b48c50b7b090c1c6a2f6208ae0c3858c8 docs/orchestration/state/v2-20261130/eavail139/binding2/receipts/pilot2-fetch-20261210T161657Z/out/driver-config-pilot-BeamAngleX_1.log
cc6f20e6348879cc2e99685338b099439c8f6bd1f2246830e7c96fe10aea1148 docs/orchestration/state/v2-20261130/eavail139/binding2/receipts/pilot2-fetch-20261210T161657Z/sacct-job.txt
d960987ac2399d020bf43cd973bbc374009a67fbb278c9735d30387b8f856b3e docs/orchestration/state/v2-20261130/eavail139/binding2/receipts/pilot2-fetch-20261210T161657Z/sacct-steps.txt
0756fcd5e54568f35fbc3241d96fd291b4e43f4d3a8403767bf3d21fe5d51571 docs/orchestration/state/v2-20261130/eavail139/binding2/receipts/prod-fetchend-20261210T235317Z/sacct-job.txt
25991123adc94b1164d7afec27f88ca7981be46b287bac014a9026ef26ea5cc9 docs/orchestration/state/v2-20261130/eavail139/binding2/receipts/release-fetch-20261211T102940Z/sacct-job.txt"
HOST=saul.nersc.gov
SSH=(ssh -o ControlPath=none -o ConnectTimeout=20 -o BatchMode=yes -o LogLevel=ERROR)
PYTHON=/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3
RB=(/usr/bin/env -i PATH=/usr/bin:/bin HOME=/tmp /bin/bash --noprofile --norc -c)
SBT=$R/$B/eavail139_b2.sbatch.template

refuse() { echo "REFUSED: $2"; exit "$1"; }
case "$PHASE:$ENV_SHA" in
  pilot:none) ;;
  rerun:*) [[ "$ENV_SHA" =~ ^[0-9a-f]{64}$ ]] || refuse 3 "rerun's ENV_SHA '$ENV_SHA' is not the pilot's sha256" ;;
  *) refuse 3 "phase $PHASE with ENV_SHA '$ENV_SHA'" ;;
esac

# --- local gates: every binding file at its filled sha
while read -r want rel; do
  [ -n "$rel" ] || continue
  s=$(shasum -a 256 "$R/$rel") && [ "${s%% *}" = "$want" ] || refuse 3 "$rel is not $want (${s%% *})"
done <<< "$FILES_SHA"
[ "$(git -C "$D" rev-parse HEAD)" = "$M" ] || refuse 3 "the local checkout is not at M"
st=$(git -C "$D" status --porcelain) || refuse 3 "git status failed"
[ -z "$st" ] || refuse 3 "the local checkout is dirty: ${st:0:200}"
git -C "$D" fetch -q origin || refuse 3 "git fetch origin"
git -C "$D" merge-base --is-ancestor "$M" origin/main || refuse 3 "M is not on origin/main"
LOG=${EAV139_LOG:?EAV139_LOG (the submission log) is required}
ACK=${EAV139_COV2D_ACK-}
[[ "$ACK" =~ ^[^[:space:]]+$ ]] || refuse 3 "EAV139_COV2D_ACK (the cov2d ack id for this connect) is required"
# B4 (the director, 2026-12-04): the director's GO id for THIS connect, recorded in code.txt beside the cov2d ack
GO=${EAV139_DIRECTOR_GO-}
[[ "$GO" =~ ^[^[:space:]]+$ ]] || refuse 3 "EAV139_DIRECTOR_GO (the director's GO id for this connect) is required"
# D2 (the director's read of 863fc6ab, choice (b)): foreign jobs the submit fence may ignore, as exact id:name pairs
# copied from cov2d's ack for THIS connect; empty or unset = none. No eav139_ job is ever exempt.
EXEMPT=${EAV139_EXEMPT_JOBS-}
[[ "$EXEMPT" != *$'\n'* && "$EXEMPT" != *$'\t'* && "$EXEMPT" != *$'\r'* ]] \
    || refuse 3 "EAV139_EXEMPT_JOBS holds a newline or tab: single-space-separated id:name pairs only"
read -r -a XS <<< "$EXEMPT"                  # no glob expansion of the entries
for x in "${XS[@]}"; do
  [[ "$x" =~ ^[0-9]+(_[0-9]+)?:[A-Za-z0-9_.-]+$ ]] || refuse 3 "EAV139_EXEMPT_JOBS entry '$x' is not id:name"
  [[ "${x#*:}" != eav139_* ]] || refuse 3 "EAV139_EXEMPT_JOBS may not exempt our own job '$x'"
done
[ ! -L "$LOG" ] || refuse 3 "the submission log is a symlink"
if [ "$MODE" = fetch ]; then
  [ -f "$LOG" ] || refuse 3 "no submission log"
  awk -v j="$JID" -v n="$NAME" '($1 "") == (j "") && $3 == n { f = 1 } END { exit !f }' "$LOG" \
      || refuse 3 "job $JID is not a logged $NAME submission"
fi
echo "local gates passed: phase $PHASE, $(printf '%s\n' "$FILES_SHA" | grep -c .) binding files at their shas, M $M, ack $ACK, GO $GO"

# --- power (D1; the director's rule for new connects, 2026-12-03): AC power, OR battery >= 40% with the lid open
# (ioreg AppleClamshellState = No); anything else, or any text this cannot read, is a local-gate refusal.
PM=$(pmset -g batt) || refuse 3 "pmset -g batt failed"
IO=$(ioreg -r -k AppleClamshellState -d 1) || refuse 3 "ioreg failed"
POWER=$(python3 -I -B -c '
import re, sys
pm, io = sys.argv[1], sys.argv[2]
src = re.findall(r"^Now drawing from \x27([^\x27]+)\x27$", pm, re.M)
if len(src) != 1:
    sys.exit("pmset -g batt names no single power source")
if src[0] == "AC Power":
    print("power: AC"); sys.exit(0)
if src[0] != "Battery Power":
    sys.exit("unknown power source %r" % src[0])
pct = re.findall(r"^ -InternalBattery-0 \(id=\d+\)\t(\d+)%;", pm, re.M)
lid = re.findall(r"^\s*\"AppleClamshellState\" = (Yes|No)$", io, re.M)
if len(pct) != 1 or len(lid) != 1:
    sys.exit("cannot read one battery percentage (%d) and one AppleClamshellState (%d)" % (len(pct), len(lid)))
if int(pct[0]) > 100:
    sys.exit("pmset -g batt reports %s%%, not a percentage" % pct[0])
if int(pct[0]) < 40 or lid[0] != "No":
    sys.exit("on battery at %s%% with AppleClamshellState = %s: needs AC, or >= 40%% with the lid open" % (pct[0], lid[0]))
print("power: battery %s%%, lid open" % pct[0])' "$PM" "$IO" 2>&1) || refuse 3 "power: $POWER"
echo "$POWER"

left=$(set -o pipefail; TZ=UTC ssh-keygen -L -f "$HOME/.ssh/nersc-cert.pub" | python3 -I -B -c '
import re, sys, calendar, time
m = re.search(r"Valid: from (\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d) to (\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d)", sys.stdin.read())
t = lambda x: calendar.timegm(time.strptime(x, "%Y-%m-%dT%H:%M:%S"))
if t(m.group(1)) > time.time():                  # read b3-p-r1 (ported): a cert not yet valid
    sys.exit("the cert is not valid until " + m.group(1))
print(int(t(m.group(2)) - time.time()))') \
    || refuse 4 "the NERSC cert could not be read"
NEED=1800; [ "$MODE" = submit ] && NEED=7200
[ "$left" -gt "$NEED" ] 2>/dev/null || refuse 4 "the NERSC cert has under $NEED s left ($left)"
echo "cert: ${left} s left"
[ "$FLAG" = --check-only ] && { echo "check-only: every local gate passed; no connect made"; exit 0; }

mkdir "$OUT" || refuse 3 "OUT $OUT exists or cannot be created"
date -u +%FT%TZ > "$OUT/start_utc.txt"
# D1: every connect below runs while /usr/bin/caffeinate -dims holds its assertions; -w ties it to this script's pid.
/usr/bin/caffeinate -dims -w $$ < /dev/null > /dev/null 2>&1 &
CAF=$!
for _ in 1 2 3 4 5 6 7 8 9 10; do
  c=$(ps -o command= -p "$CAF") && [ "$c" = "/usr/bin/caffeinate -dims -w $$" ] && break
  c=; sleep 0.2
done
[ -n "$c" ] || refuse 3 "caffeinate -dims did not start"
{ echo "$POWER"; echo "caffeinate pid $CAF: $c"; } > "$OUT/awake.txt" || refuse 3 "awake.txt"
W=$(shasum -a 256 "$0") || refuse 3 "the wrapper's sha256"
{ printf '%s\n' "$FILES_SHA"; echo "M $M"; echo "wrapper ${W%% *}"; echo "cov2d-ack $ACK"; echo "director-go $GO"; echo "exempt $EXEMPT"; } \
    > "$OUT/code.txt" || refuse 3 "code.txt"

EPS=$(cd "$R" && python3 -I -B -c '
import json, re, sys
e = [json.load(open(f))["endpoint"] for f in sys.argv[1:]]
bad = [x for x in e if not re.fullmatch(r"[A-Za-z_]+_[01]", x)]
sys.exit("endpoint names %r" % bad) if bad or len(set(e)) != len(e) else print(" ".join(e))' $(for c in $CONFIGS; do echo "$B/$c"; done)) \
    || refuse 3 "the endpoint list"

case "$MODE" in
submit)
  [ -e "$LOG" ] || { : > "$LOG" || refuse 3 "cannot create the submission log"; }
  [ -f "$LOG" ] && [ ! -L "$LOG" ] && [ -w "$LOG" ] || refuse 3 "the submission log is not a writable regular file"
  squeue_fence() {   # $1: a file suffix (the first snapshot, then the re-check before the submission)
    "${SSH[@]}" "$HOST" "${RB[*]} \"squeue -h -u josephrb -o '%i|%j|%T'\"" < /dev/null > "$OUT/squeue$1.txt" \
        2> "$OUT/squeue$1.err" || refuse 6 "squeue failed; see squeue$1.err"
    python3 -I -B -c '
import sys
ex = {tuple(x.split(":", 1)) for x in sys.argv[2].split()}
rows = [l for l in open(sys.argv[1]).read().splitlines() if l.strip()]
for l in rows:
    if tuple(l.split("|")[:2]) in ex:
        print("exempt by the cov2d ack:", l, flush=True)   # before the refusal reason, which tail -1 reports
left = [l for l in rows if tuple(l.split("|")[:2]) not in ex]
sys.exit("a job of ours is pending or running: %s" % left[:3] if left else 0)' "$OUT/squeue$1.txt" "$EXEMPT" \
        > "$OUT/squeue-fence$1.txt" 2>&1 || refuse 5 "the fence: $(tail -1 "$OUT/squeue-fence$1.txt")"
  }
  squeue_fence ''

  "${SSH[@]}" "$HOST" "${RB[*]} \"sacct -X -n -P -u josephrb -S now-14days -o JobID,JobName,State\"" \
      < /dev/null > "$OUT/sacct.txt" 2> "$OUT/sacct.err" || refuse 6 "sacct failed; see sacct.err"
  python3 -I -B -c '
import sys
logged = {l.split()[0] for l in open(sys.argv[2]).read().splitlines() if l.strip()}
bad = [r for r in (l.split("|") for l in open(sys.argv[1]).read().splitlines() if l.strip())
       if len(r) >= 2 and r[1].startswith("eav139_") and r[0].split(".")[0] not in logged]
sys.exit("unlogged eav139_ jobs: %s" % bad[:3] if bad else 0)' "$OUT/sacct.txt" "$LOG" > "$OUT/fence.txt" 2>&1 \
      || refuse 5 "the fence: $(tail -1 "$OUT/fence.txt")"
  echo "fence clear at $(date -u +%T)Z"
  "${SSH[@]}" "$HOST" 'showquota' < /dev/null > "$OUT/showquota.txt" 2>&1 || refuse 6 "showquota failed"; "${SSH[@]}" "$HOST" 'du -sb /pscratch/sd/j/josephrb/eav139-b2-diag' < /dev/null > "$OUT/du-diag.txt" 2>&1 || echo "du rc $? (recorded, not a gate)" >> "$OUT/du-diag.txt"
  # the pscratch rule (the director, 2026-12-04): total usage stays <= 90% of quota. G2 (read b2-r1, Grok): every
  # endpoint KEEPS its consumed dumps and outputs after it finishes (KEEP_BYTES each, all N of them). AMENDMENT 1
  # stages nothing (the CFS omnifiles are read in place), so PAR is NOT capped by the quota: the whole job must fit,
  #   ROOM = 0.90 * quota - used - pad - N * KEEP_BYTES - DEPLOY_BYTES >= 0,
  # else STOP and report, no override. quota is taken one printed unit LOWER than shown (read b3-p-r2, ported).
  python3 -I -B -c '
import re, sys
U = {"KiB": 2**10, "MiB": 2**20, "GiB": 2**30, "TiB": 2**40, "PiB": 2**50}
row = [l for l in open(sys.argv[1]).read().splitlines() if re.match(r"^\|\s*pscratch\s*\|", l)]
if len(row) != 1:
    sys.exit("showquota has no single pscratch row")
c = [x.strip() for x in row[0].strip("|").split("|")]
mu, mq = re.fullmatch(r"([\d.]+)\s*(\w+)", c[1]), re.fullmatch(r"([\d.]+)\s*(\w+)", c[2])
if not (mu and mq and mu[2] in U and mq[2] in U):
    sys.exit("cannot read the pscratch row %r" % row[0])
used, quota, par = float(mu[1]) * U[mu[2]], float(mq[1]) * U[mq[2]], int(sys.argv[2])
qdec = len(mq[1].split(".")[1]) if "." in mq[1] else 0  # read b3-p-r2 (ported): the printed quota may have rounded UP
quota -= 10 ** -qdec * U[mq[2]]
keep, n, deploy = int(sys.argv[4]), int(sys.argv[5]), int(sys.argv[6])
dec = len(mu[1].split(".")[1]) if "." in mu[1] else 0     # read b3-p-r1 (ported): one unit of the PRINTED precision
pad = 10 ** -dec * U[mu[2]]      # B5 (read b2-r1): one display unit of the showquota rounding, and growth before the job runs
room = 0.90 * quota - used - pad - n * keep - deploy
print("pscratch used %.1f%%; %d endpoint(s) keep %d bytes each, deploy %d; room left under 90%%: %d bytes; PAR %d (no stage)" % (100 * used / quota, n, keep, deploy, room, par), flush=True)
if room < 0:
    sys.exit("the job does not fit under 90%% of the quota (%.1f%% used): STOP and report, no override" % (100 * used / quota))
open(sys.argv[3], "w").write(str(par) + "\n")' "$OUT/showquota.txt" "$PAR" "$OUT/par.txt" "$KEEP_BYTES" "$(echo $CONFIGS | wc -w)" "$DEPLOY_BYTES" \
      > "$OUT/quota.txt" 2>&1 || refuse 7 "quota: $(tail -1 "$OUT/quota.txt")"
  PAR=$(cat "$OUT/par.txt") && [[ "$PAR" =~ ^[1-9]$ ]] || refuse 7 "the capped PAR '$PAR'"
  echo "$(cat "$OUT/quota.txt")"
  # pscratch inputs only: every CFS source is excluded here and read in place by literal path on compute; the
  # section 8 dumps (consume steps' src) are pscratch inputs and are checked here (binding 2 AMENDMENT 1)
  PATHS=$(cd "$R" && python3 -I -B -c '
import json, sys
ps = {"/pscratch/sd/j/josephrb"}
for f in sys.argv[1:]:
    c = json.load(open(f))
    ps |= {p for s in c["steps"] for p in s.get("inputs", []) + ([s["src"]] if s.get("kind") == "consume" else [])
           if p.startswith("/pscratch/") and not p.startswith(c["ns"] + "/")}
bad = [p for p in ps if not p.startswith("/pscratch/") or any(c in ("", ".", "..") for c in p[1:].split("/"))]
sys.exit("non-pscratch or non-canonical path %r" % bad[0]) if bad else print(" ".join(sorted(ps)))' $(for c in $CONFIGS; do echo "$B/$c"; done)) \
      || refuse 3 "the path list"
  "${SSH[@]}" "$HOST" "${RB[*]} \"for p in $PATHS; do q=; for c in \\\$(echo \\\$p | tr / ' '); do q=\\\$q/\\\$c; test -L \\\$q && { echo SYMLINK-COMPONENT \\\$q; exit 1; }; done; test -e \\\$p || { echo MISSING \\\$p; exit 1; }; done\"" \
      < /dev/null > "$OUT/canonical.txt" 2>&1 || refuse 7 "an input is missing or not canonical; see canonical.txt"
  printf '%s\n' "$FILES_SHA" | awk 'NF == 2 { print $1 "  " $2 }' > "$OUT/binding-files.sha256" || refuse 3 "binding-files.sha256"
  FL_SHA=$(shasum -a 256 < "$OUT/binding-files.sha256") || refuse 3 "the list's sha256"; FL_SHA=${FL_SHA%% *}
  sed -e "s|__FILES_LIST_SHA__|$FL_SHA|g" -e "s|__NAME__|$NAME|g" -e "s|__LIMIT__|$LIMIT|g" -e "s|__ROOT__|$ROOT|g" -e "s|__M__|$M|g" \
      -e "s|__B__|$B|g" -e "s|__PAR__|$PAR|g" -e "s|__CONFIGS__|$CONFIGS|g" \
      -e "s|__PYTHON__|$PYTHON|g" -e "s|__ENV_SHA__|$ENV_SHA|g" "$SBT" > "$OUT/$NAME.sbatch" || refuse 3 "the job script"
  ! grep -q '__[A-Z_]*__' "$OUT/$NAME.sbatch" || refuse 3 "an unfilled placeholder in the job script"
  SB_SHA=$(shasum -a 256 "$OUT/$NAME.sbatch") || refuse 3 "the job script's sha256"; SB_SHA=${SB_SHA%% *}
  "${SSH[@]}" "$HOST" "${RB[*]} \"sbatch --test-only\"" < "$OUT/$NAME.sbatch" > "$OUT/test-only.txt" 2>&1 \
      || refuse 6 "sbatch --test-only refused the job script; see test-only.txt"
  "${SSH[@]}" "$HOST" "${RB[*]} \"set -eC; test ! -e $ROOT; mkdir -m 700 $ROOT; test ! -L $ROOT; \
      for e in $EPS; do mkdir -m 700 $ROOT/\\\$e $ROOT/\\\$e/out; done; \
      git clone -q https://github.com/josephbaileyy/MINERvA-OmniFold.git $ROOT/deploy; \
      git -C $ROOT/deploy -c advice.detachedHead=false checkout -q $M; \
      test \\\"\\\$(git -C $ROOT/deploy rev-parse HEAD)\\\" = $M; st=\\\$(git -C $ROOT/deploy status --porcelain); test -z \\\"\\\$st\\\"\"" \
      < /dev/null > "$OUT/deploy.txt" 2>&1 || refuse 6 "the job root or the deploy clone failed; see deploy.txt"
  "${SSH[@]}" "$HOST" "${RB[*]} \"set -eC; test -d $ROOT && test ! -L $ROOT; cat > $ROOT/$NAME.sbatch\"" \
      < "$OUT/$NAME.sbatch" > "$OUT/put-sbatch.txt" 2>&1 || refuse 6 "writing the job script failed; see put-sbatch.txt"
  "${SSH[@]}" "$HOST" "${RB[*]} \"set -eC; cat > $ROOT/binding-files.sha256\"" \
      < "$OUT/binding-files.sha256" > "$OUT/put-files.txt" 2>&1 || refuse 6 "writing binding-files.sha256 failed"
  # read b2-a1-r2 (B1 PARTLY): the login sha256sum below reads every code path, so each must be a literal file under
  # ROOT/deploy (our fresh clone) and unrelated to every protected path, checked here on the laptop first.
  # cov2d (fence review of the read-2 delta, 2026-12-09): sha256sum follows a symlink at any component, and git tracks
  # symlinks, so every path it reads in the clone (the binding files and the code list) must be a regular blob in M
  # (mode 100644 or 100755) in the laptop checkout at M; a path below a symlinked directory is not in the tree at all
  CODE=$(cd "$R" && python3 -I -B -c '
import json, subprocess, sys
root, pl, repo, m, files = sys.argv[1:6]
prot = [x.split("#", 1)[0].strip() for x in open(pl)]
prot = [x for x in prot if x]
code = {}
for f in sys.argv[6:]:
    c = json.load(open(f)); code.update(c["code"])
dep = root + "/deploy/"
rel = lambda p, q: p == q or p.startswith(q.rstrip("/") + "/") or q.startswith(p.rstrip("/") + "/")
bad = [p for p in code if not p.startswith(dep) or any(x in ("", ".", "..") for x in p[len(dep):].split("/"))
       or any(ch in p for ch in "*?[ \t\n;|&$`\x22\x27\x5c") or any(rel(p, q) for q in prot)]
if bad or not code:
    sys.exit("code path(s) not literal files under ROOT/deploy, or related to a protected path: %r" % bad)
bind = [l.split(" ", 1)[1] if " " in l else l for l in files.splitlines() if l.strip()]     # every line is checked
unsafe = [p for p in bind if any(ch in p for ch in "*?[ \t\n;|&$`\x22\x27\x5c") or any(x in ("", ".", "..") for x in p.split("/"))]
if unsafe:
    sys.exit("binding path(s) the login sha256sum reads hold a shell or glob character or an empty, . or .. part: %r" % unsafe)
reads = bind + [p[len(dep):] for p in code]
notreg = []
for p in reads:
    got = subprocess.run(["git", "--literal-pathspecs", "-C", repo, "ls-tree", "--full-tree", "-r", "-z", m, "--", p],
                         capture_output=True, check=True).stdout.split(b"\0")
    got = [x for x in got if x]
    meta, _, name = got[0].partition(b"\t") if len(got) == 1 else (b"", b"", b"")
    if name != p.encode() or meta.split(b" ")[:2] not in ([b"100644", b"blob"], [b"100755", b"blob"]):
        notreg.append(p)
if notreg or not reads:
    sys.exit("path(s) the login sha256sum reads are not regular files in M (a symlink at or above them?): %r" % notreg)
print(" ".join(sorted(code)))' "$ROOT" "$B/protected-list.txt" "$R" "$M" "$FILES_SHA" \
      $(for c in $CONFIGS; do echo "$B/$c"; done)) || refuse 3 "the code list"
  "${SSH[@]}" "$HOST" "${RB[*]} \"set -e; cd $ROOT/deploy; sha256sum $(printf '%s\n' "$FILES_SHA" | awk 'NF == 2 { printf "%s ", $2 }') $CODE $ROOT/$NAME.sbatch\"" \
      < /dev/null > "$OUT/remote-sha.txt" 2>&1 || refuse 6 "the remote sha256 failed; see remote-sha.txt"
  (cd "$R" && python3 -I -B -c '
import json, sys
files, out, sb, sbsha = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4]
want = {rel: sha for sha, rel in (l.split() for l in files.splitlines() if l.strip())}
for f in sys.argv[5:]:
    want.update(json.load(open(f))["code"])
want[sb] = sbsha
got = dict(reversed(l.split("  ", 1)) for l in open(out).read().splitlines())
sys.exit(0 if got == want else "remote digests differ: %s" % sorted(set(got.items()) ^ set(want.items()))[:4])' \
      "$FILES_SHA" "$OUT/remote-sha.txt" "$ROOT/$NAME.sbatch" "$SB_SHA" $(for c in $CONFIGS; do echo "$B/$c"; done)) \
      > "$OUT/remote-sha-check.txt" 2>&1 || refuse 7 "$(tail -1 "$OUT/remote-sha-check.txt")"
  kill -0 "$CAF" 2>/dev/null || refuse 3 "caffeinate (pid $CAF) is no longer running"
  # the CPU-balance gate (the director, 2026-12-05): iris in this submit's own session, right before sbatch (the 11-24
  # remote line, run as showquota is); the job's HELD node-h (LIMIT_S / 3600 x its #SBATCH -N) must fit within
  # m3246's (Allocated - Charged) less a 20 node-h reserve. A missing, duplicated or unparseable row refuses.
  "${SSH[@]}" "$HOST" 'timeout 120 iris' < /dev/null > "$OUT/iris.txt" 2> "$OUT/iris.err" || refuse 6 "iris failed; see iris.err"
  python3 -I -B -c '
import re, sys
lines = open(sys.argv[1]).read().splitlines()
hdr = [l.split() for l in lines if l.split()[:1] == ["Project"]]
if hdr != [["Project", "Charged(user)", "Allocated(user)", "Charged", "Allocated"]]:
    sys.exit("iris has no single header Project Charged(user) Allocated(user) Charged Allocated")
rows = [l.split() for l in lines if l.split()[:1] == ["m3246"]]
num = r"\d+(\.\d+)?"
if len(rows) != 1 or len(rows[0]) != 5 or not all(re.fullmatch(num, x) for x in rows[0][1:]):
    sys.exit("iris has no single parseable m3246 row: %r" % rows)
charged, allocated = float(rows[0][3]), float(rows[0][4])
sb = open(sys.argv[3]).read().splitlines()
nodes = [l.split()[2] for l in sb if l.startswith("#SBATCH -N ") and len(l.split()) == 3]
if len(nodes) != 1 or not nodes[0].isdigit():
    sys.exit("the job script has no single #SBATCH -N <n> line")
held = int(sys.argv[2]) / 3600 * int(nodes[0])
left = allocated - charged
print("m3246 CPU: allocated %.1f, charged %.1f, remaining %.1f node-h; this job holds %.2f (limit x %s node(s)); reserve 20" % (allocated, charged, left, held, nodes[0]), flush=True)
sys.exit(0 if held <= left - 20 else "the job holds %.2f node-h > remaining %.1f - 20: STOP and report, no override" % (held, left))' \
      "$OUT/iris.txt" "$LIMIT_S" "$OUT/$NAME.sbatch" > "$OUT/cpu-balance.txt" 2>&1 || refuse 7 "cpu balance: $(tail -1 "$OUT/cpu-balance.txt")"
  echo "$(cat "$OUT/cpu-balance.txt")"
  squeue_fence -2                       # read b3-p-r1: the fence again, immediately before the submission
  raw=$("${SSH[@]}" "$HOST" "${RB[*]} \"sbatch --parsable $ROOT/$NAME.sbatch\"" < /dev/null 2> "$OUT/submit.err") \
      || refuse 6 "the submission failed; see submit.err"
  [[ "$raw" =~ ^([0-9]+)(;[A-Za-z0-9_-]+)?$ ]] || refuse 6 "sbatch returned '$raw' (an unlogged eav139_ job refuses the next fence)"
  jid=${BASH_REMATCH[1]}
  echo "submitted job $jid"
  echo "$jid $LIMIT_S $NAME" >> "$LOG" || refuse 7 "job $jid is submitted but the log append failed: log it before any connect"
  echo "$jid" > "$OUT/jobid.txt"
  # >>> log-line receipt (cov2d's release, 2026-12-10: one committed line naming the job id AND name, copied from the
  # log, with its source and command): exactly one whole-line match, or refuse; the job is already logged above.
  # ONE read of the log (read b2-a2-r1): the line written is the match that was counted; the printed command replays.
  ll="$jid $LIMIT_S $NAME"
  hit=$(grep -x -F -- "$ll" "$LOG") || refuse 7 "job $jid is logged, but '$ll' is not in the log"
  [ "$hit" = "$ll" ] || refuse 7 "job $jid is logged, but '$ll' is in the log more than once"
  { printf 'source: %s\n' "$LOG"; printf "command: grep -x -F -- '%s' %q\n" "$ll" "$LOG"; printf '%s\n' "$hit"; } \
      > "$OUT/eav139-log-line.txt" || refuse 7 "job $jid is logged, but eav139-log-line.txt could not be written"
  # <<< log-line receipt
  ;;
fetch)
  "${SSH[@]}" "$HOST" "${RB[*]} \"sacct -X -n -P -j $JID -o JobID,JobName,State,ExitCode,ElapsedRaw,AllocTRES,QOS,Account,MaxRSS\"" \
      < /dev/null > "$OUT/sacct-job.txt" 2> "$OUT/sacct-job.err" || refuse 6 "sacct failed; see sacct-job.err"
  "${SSH[@]}" "$HOST" "${RB[*]} \"sacct -n -P -j $JID -o JobID,MaxRSS,MaxVMSize,ElapsedRaw\"" \
      < /dev/null > "$OUT/sacct-steps.txt" 2> "$OUT/sacct-steps.err" || refuse 6 "sacct (steps) failed; see sacct-steps.err"
  for x in out err; do
    "${SSH[@]}" "$HOST" "${RB[*]} \"test -d $ROOT && test ! -L $ROOT || exit 1; test -f $ROOT/job-$JID.$x && test ! -L $ROOT/job-$JID.$x || exit 1; cat $ROOT/job-$JID.$x\"" \
        < /dev/null > "$OUT/job.$x" 2> "$OUT/job-$x.err" || refuse 6 "the job's std$x could not be read; see job-$x.err"
  done
  grep '^\[STOP\]' "$OUT/job.out" > "$OUT/STOP-LINES.txt"
  if [ -s "$OUT/STOP-LINES.txt" ]; then
    echo "=== [STOP] lines for cov2d and the director, verbatim ==="; cat "$OUT/STOP-LINES.txt"
  fi
  # small files only: each endpoint's out/ regular files except *.npz, and the driver logs
  # M8/M11 (read b2-r2): only the roster's endpoints, each level checked not a link; every collection step's status
  # kept (exit 9). A driver log that exists must be a regular file; one that a STOP kept from starting may be absent
  # (read b2-r4 BLOCKER: the incident receipts must stay fetchable); a clean fetch requires every log below.
  "${SSH[@]}" "$HOST" "${RB[*]} \"test -d $ROOT && test ! -L $ROOT || exit 1; cd $ROOT || exit 1; : > $ROOT/fetch-list-$JID || exit 9; \
      for c in $CONFIGS; do f=driver-\\\${c%.json}.log; test ! -L \\\$f || exit 9; test -e \\\$f || continue; test -f \\\$f || exit 9; printf '%s\\\\0' ./\\\$f >> $ROOT/fetch-list-$JID || exit 9; done; \
      for e in $EPS; do test -d \\\$e && test ! -L \\\$e || exit 9; for d in \\\$e/out; do test -d \\\$d && test ! -L \\\$d || exit 9; \
        find ./\\\$d -maxdepth 1 -type f ! -name '*.npz' ! -name '*.root' ! -name '*-partial' -print0 >> $ROOT/fetch-list-$JID || exit 9; done; done; \
      tar --null -T $ROOT/fetch-list-$JID -cf -; trc=\\\$?; rm -f $ROOT/fetch-list-$JID; exit \\\$trc\"" \
      < /dev/null > "$OUT/out.tar" 2> "$OUT/tar.err" || refuse 6 "the tar failed; see tar.err"
  mkdir -m 700 "$OUT/out" || refuse 3 "OUT/out"
  python3 -I -B -c '
import os, sys, tarfile
dest = sys.argv[2]
with tarfile.open(sys.argv[1]) as t:
    for m in t.getmembers():
        # M11 (read b2-r2): every member is "./" + a relative name of plain components; an absolute name would
        # escape OUT/out through os.path.join
        n = m.name[2:] if m.name.startswith("./") else None
        if n is None or not m.isreg() or not n or os.path.isabs(n) or n.startswith(".") \
                or any(c in ("", ".", "..") for c in n.split("/")) or n.count("/") > 2 \
                or n.endswith(".npz") or n.endswith(".root") or n.endswith("-partial") \
                or not (n.split("/")[0] in sys.argv[3].split() or (n.startswith("driver-") and n.endswith(".log") and "/" not in n)) \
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
                f.write(b)' "$OUT/out.tar" "$OUT/out" "$EPS" > "$OUT/extract.txt" 2>&1 || refuse 7 "extract: $(tail -1 "$OUT/extract.txt")"
  if [ -s "$OUT/STOP-LINES.txt" ]; then
    date -u +%FT%TZ > "$OUT/end_utc.txt"
    refuse 8 "the job STOPped; send OUT/STOP-LINES.txt (and any STOP-COV2D.txt or NS-LISTING.json) to cov2d and the director now, verbatim, and touch nothing on NERSC"
  fi
  python3 -I -B -c '
import sys
rows = [l.split("|") for l in open(sys.argv[1]).read().splitlines() if l.strip()]
ok = len(rows) == 1 and len(rows[0]) == 9 and rows[0][0] == sys.argv[2] and rows[0][1] == sys.argv[3] \
    and rows[0][2] == "COMPLETED" and rows[0][3] == "0:0" and rows[0][6] in ("regular", "regular_1") and rows[0][7] == "m3246"
sys.exit(0 if ok else 1)' "$OUT/sacct-job.txt" "$JID" "$NAME" || refuse 7 "job $JID is not one COMPLETED 0:0 regular m3246 $NAME row: $(head -3 "$OUT/sacct-job.txt")"
  for c in $CONFIGS; do
    e=$(cd "$R" && python3 -I -B -c 'import json,sys; print(json.load(open(sys.argv[1]))["endpoint"])' "$B/$c") || refuse 3 "endpoint of $c"
    [ "$(grep -c "^RESULT ok .*  <${c%.json}>\$" "$OUT/job.out")" = 1 ] || refuse 7 "no single RESULT ok line for $c"
    [ -f "$OUT/out/driver-${c%.json}.log" ] || refuse 7 "the fetch lacks driver-${c%.json}.log"
    for f in SHA256SUMS steps.json preflight.json protected-end.json "ratio-$e.json" pins-check.json "lstat-before-$e.json" "lstat-after-$e.json" "lstat-before-$e.stdout.txt" "lstat-after-$e.stdout.txt" "lstat-before-$e.stderr.txt" "lstat-after-$e.stderr.txt"; do
      [ -f "$OUT/out/$e/out/$f" ] || refuse 7 "the fetch lacks $e/out/$f"
    done
    # G9 (read b2-r1, Grok): only the omitted payloads (*.npz, *.root) may be missing; every other listed file must
    # be present and verify
    (cd "$OUT/out/$e/out" && python3 -I -B -c '
import hashlib, os, sys
bad, ok = [], set()
for line in open("SHA256SUMS").read().splitlines():
    want, name = line.split("  ", 1)
    if "/" in name or name in ("", ".", ".."):        # read b3-p-r1 (ported): a plain name, refused before any read
        bad.append("SHA256SUMS row " + name)
        continue
    if not os.path.isfile(name):
        if not (name.endswith(".npz") or name.endswith(".root")):
            bad.append("missing " + name)
        continue
    if hashlib.sha256(open(name, "rb").read()).hexdigest() != want:
        bad.append("differs " + name)
    else:
        ok.add(name)
# N2 (read b2-r2): "SUMS OK" needs every required receipt listed AND verified (so never on an empty manifest)
bad += ["unverified " + n for n in sys.argv[1:] if n not in ok]
print("\n".join(bad) or "SUMS OK (%d verified)" % len(ok))
sys.exit(1 if bad else 0)' steps.json preflight.json protected-end.json "ratio-$e.json" pins-check.json "lstat-before-$e.json" "lstat-after-$e.json" "lstat-before-$e.stdout.txt" "lstat-after-$e.stdout.txt" "lstat-before-$e.stderr.txt" "lstat-after-$e.stderr.txt" \
        > "../../../sums-check-$e.txt" 2>&1) \
        || refuse 7 "SHA256SUMS of $e does not verify locally"; (cd "$OUT/out/$e/out" && python3 -I -B -c '
import json, os, sys
I = ("ino", "dev", "size", "mtime_ns", "ctime_ns", "mode", "nlink")
bad, L = [], {}
try:
    c = json.load(open(sys.argv[3]))
    ls = [s for s in c["steps"] if s["name"].startswith("lstat-")]
    st = {s["name"].split("-")[1]: s for s in ls}
    if sorted(st) != ["after", "before"] or len(ls) != 2:
        raise ValueError("the config has not exactly one before and one after lstat step")
    def arg(s, k):
        a = s["argv"]
        return a[a.index(k) + 1] if k in a else None
    for w, fn in (("before", sys.argv[1]), ("after", sys.argv[2])):
        s = st[w]
        r = json.load(open(fn))
        lst = r["lstat"]
        rows = r["reads"]
        if not (r["mode"] == "lstat" and r["path"] == arg(s, "--path") and r["before_receipt"] == arg(s, "--before")
                and arg(s, "--out") == s["receipt"] and os.path.basename(s["receipt"]) == fn):
            bad.append("%s: mode, path, before_receipt or name is not its config step" % w)
        if not (r["differ"] == [] and r["atime_changed"] == []):
            bad.append("%s: reports a difference" % w)
        if not (isinstance(lst, dict) and lst.get("regular") is True and all(k in lst for k in I)):
            bad.append("%s: lstat is not a regular file with every identity field" % w)
        elif rows != [{"path": r["path"], "before": lst, "after": lst, "atime_changed": False,
                       "opener": "lstat only, never opened"}]:
            bad.append("%s: its sample row is not two samples equal to its lstat" % w)
        out = open(s["name"] + ".stdout.txt").read().splitlines()
        if not (len(out) == 1 and json.loads(out[0]) == {"out": s["receipt"], "atime_changed": [], "lstat": lst,
                                                         "differ": []}):
            bad.append("%s: is not what the tool printed (%s.stdout.txt)" % (w, s["name"]))
        L[w] = lst
    if not bad and any(L["before"][k] != L["after"][k] for k in I):
        bad.append("before and after differ on %s" % [k for k in I if L["before"][k] != L["after"][k]])
except (OSError, ValueError, KeyError, TypeError, AttributeError, IndexError) as e:
    bad.append("malformed: %r" % (e,))
print("LSTAT REFUSED %s" % bad if bad else "LSTAT OK (before == after on %d fields)" % len(I))
sys.exit(1 if bad else 0)
' "lstat-before-$e.json" "lstat-after-$e.json" "$R/$B/$c" > "../../../lstat-check-$e.txt" 2>&1) || refuse 7 "the lstat receipts of $e disagree; see lstat-check-$e.txt"
    # read b3-p-r1: the endpoint's evidence (ported from binding 3) agrees with itself and with this job
    (cd "$R" && python3 -I -B -c '
import json, os, re, sys
c = json.load(open(sys.argv[1])); d, jid, jobout = sys.argv[2], sys.argv[3], sys.argv[4]
bad, sums = [], {}
for line in open(os.path.join(d, "SHA256SUMS")).read().splitlines():
    want, name = line.split("  ", 1)
    if "/" in name or name in ("", ".", "..") or not re.fullmatch(r"[0-9a-f]{64}", want):
        bad.append("SHA256SUMS row %r" % line)
    sums[name] = want
pf = json.load(open(os.path.join(d, "preflight.json")))
if not isinstance(pf, dict) or pf.get("job") != jid:
    bad.append("preflight.json job %r is not %s" % (pf.get("job") if isinstance(pf, dict) else pf, jid))
# cov2d re-check (i): the end-of-job lstat of every protected path by the driver is a record; its absence, or any
# change, refuses (exit 15 already covers a change the driver saw; this covers a record that says nothing)
pe = json.load(open(os.path.join(d, "protected-end.json")))
if not (isinstance(pe, dict) and pe.get("complete") is True and pe.get("changed") == []
        and [x.get("path") for x in pe.get("before") or []] == c["protected"]
        and pe.get("after") == pe.get("before")):          # read b2-a1-r2: the rows themselves, not only the paths
    bad.append("protected-end.json is not a complete, unchanged record of the protected paths of the config")
for st in c["steps"]:
    if not st.get("receipt") or os.path.dirname(st["receipt"]) != c["out"]:
        continue
    rec = json.load(open(os.path.join(d, os.path.basename(st["receipt"]))))
    if not isinstance(rec, dict):
        bad.append("%s: its receipt is not an object" % st["name"]); continue
    f = st.get("out_field")
    if f:
        prod = rec.get("out") or rec.get("dst")
        want = rec.get(f)                                     # read b2-r4: a missing digest is never a match
        if not (isinstance(prod, str) and re.fullmatch(r"[0-9a-f]{64}", str(want))
                and sums.get(os.path.basename(prod)) == want):
            bad.append("%s: its product is not in SHA256SUMS at the receipt %s" % (st["name"], f))
    if st.get("require_verdict") and rec.get("verdict") != st["require_verdict"]:
        bad.append("%s: verdict %r" % (st["name"], rec.get("verdict")))
tag = "  <%s>" % os.path.basename(sys.argv[1])[:-5]
res = [l for l in open(jobout).read().splitlines() if l.startswith("RESULT ok ") and l.endswith(tag)]
if len(res) != 1 or res[0][len("RESULT ok "):-len(tag)].split() != [x["name"] for x in c["steps"]]:
    bad.append("the RESULT ok line does not list exactly the config steps")
print("\n".join(bad) or "EVIDENCE OK")
sys.exit(1 if bad else 0)' "$B/$c" "$OUT/out/$e/out" "$JID" "$OUT/job.out" > "$OUT/evidence-$e.txt" 2>&1) \
        || refuse 7 "the evidence of $e: $(head -3 "$OUT/evidence-$e.txt")"
  done
  ;;
esac
date -u +%FT%TZ > "$OUT/end_utc.txt"
echo "$NAME $MODE OK: $(cat "$OUT/start_utc.txt") to $(cat "$OUT/end_utc.txt")"
exit 0
