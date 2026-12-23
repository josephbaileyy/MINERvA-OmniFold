#!/bin/bash
# EAVAIL139 binding U1: the U jobs' connects (EAVAIL139-BINDING-U1.md), binding 3's P connect with only what U needs
# changed: the job root (__ROOT__, one per phase), the U driver and job script, the historical-pin worktrees beside the
# deploy, lanes in place of families, and the fetch of the U products (out/<step>/*.npz, verified against steps.json).
# Each connect runs on its own GO, after a separate, unpiped cert check and a fresh cov2d ack.
#   submit OUT M   local gates; the cert; the fence (no job of ours pending or running; no unlogged eav139_ job);
#                  showquota (used + NEED_BYTES + one display unit must stay <= 90%); every pscratch input refused if any
#                  path component is a symlink; the PURGE-AGE listing (stat-only atimes of every reused input; any input
#                  within 7 days of the 56-day purge window refuses: stage it first); sbatch --test-only; a NEW job root
#                  (mkdir, never -p) with one namespace per family; the deploy clone at M; every binding and code file
#                  checked by sha256 on the remote; one compute job, logged in EAV139_LOG.
#   fetch JID OUT M  the job's sacct row and its step rows (MaxRSS); stdout and stderr; per family, a tar of out/'s and
#                  stage/'s small files (no *.npz or *.root payloads, no symlinks); every [STOP] line printed verbatim;
#                  every receipt the configs name must be present.
# Nothing outside the new job root is written on NERSC. No CFS path is touched.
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
B=docs/orchestration/state/v2-20261130/eavail139/binding-u1
ROOT=/pscratch/sd/j/josephrb/eav139-u1b
NAME=eav139_u1b
LIMIT=01:30:00
LIMIT_S=5400
PAR=8
NEED_BYTES=3431094435
PURGE_DAYS=56
PURGE_MARGIN_DAYS=7
CONFIGS="config-ub-lane0.json config-ub-lane1.json config-ub-lane2.json config-ub-lane3.json config-ub-lane4.json config-ub-lane5.json config-ub-lane6.json config-ub-lane7.json"
# every binding file the job reads, with its sha256 (filled by fill_connect_b2.py from the committed files)
FILES_SHA="9e1a15fa87f3d710c6f3d508d278bf5e8cced693e1adcc3a1c32adfc21c93bd2 docs/orchestration/state/v2-20261130/eavail139/binding-u1/eavail139_u1_job.py
328852492c852b9f1a7916d7e6c77f7512b1b2e945a523c2c89600a72d647dab docs/orchestration/state/v2-20261130/eavail139/binding3/eavail139_b3_job.py
4a679cb7f25fe45c1557e2caf30d0dbf6dfc5fa16dd3933e41574ec0432a8d6f docs/orchestration/state/v2-20261130/eavail139/binding-u1/eavail139_u1.sbatch.template
8573f1f70b4c88a7bb4e5cc1dc10d6156cbaa38c8d77b6cdf175c29b2f9bee79 docs/orchestration/state/v2-20261130/eavail139/binding-u1/protected-list.txt
9dd7d5cab1d057ce19c7f960af8567eda0c0f086e3dabef114c070f8a89507bf docs/orchestration/state/v2-20261130/eavail139/binding-u1/config-ub-lane0.json
da553e8cd7fe1dadd6ee5463349dd620a30ddc443eca395e12df4146be91b5cb docs/orchestration/state/v2-20261130/eavail139/binding-u1/config-ub-lane1.json
827742f238ef9e6368c9ac980cda614e21d2cf640369ecdb6b46e0d16d48896c docs/orchestration/state/v2-20261130/eavail139/binding-u1/config-ub-lane2.json
9e89b0111d56982bb471ed08e4670cd2f30aeeef8ee6a19ecec9477fbba90867 docs/orchestration/state/v2-20261130/eavail139/binding-u1/config-ub-lane3.json
73651175c460cc6c714040c6ac39961859d799d01b6a6f31465fd54d092b9e0b docs/orchestration/state/v2-20261130/eavail139/binding-u1/config-ub-lane4.json
76957953cab310552aa407b9953168491e8fc853d133ec9d68a99a290398a21f docs/orchestration/state/v2-20261130/eavail139/binding-u1/config-ub-lane5.json
e75ae17f59254c1bd53bdef9bfd2e895028b6f5d9fe907029973ebd116895ce0 docs/orchestration/state/v2-20261130/eavail139/binding-u1/config-ub-lane6.json
fa303a84aaf4454d4043262b8ecb87e0a44639eb0a8a4a094b915963df34e2ec docs/orchestration/state/v2-20261130/eavail139/binding-u1/config-ub-lane7.json"
HOST=saul.nersc.gov
SSH=(ssh -o ControlPath=none -o ConnectTimeout=20 -o BatchMode=yes -o LogLevel=ERROR)
PYTHON=/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3
RB=(/usr/bin/env -i PATH=/usr/bin:/bin HOME=/tmp /bin/bash --noprofile --norc -c)
SBT=$R/$B/eavail139_u1.sbatch.template

refuse() { echo "REFUSED: $2"; exit "$1"; }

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
# copied from cov2d's ack for THIS connect; empty or unset = none.
# U1 amendment (the director's ruling (b), 2026-12-06): of our own eav139_ jobs, only binding 3's P job may be exempt,
# so that U-A can queue while P is queued (binding U1 found their reads disjoint and concurrent running safe). At most
# ONE eav139_ pair; its name exactly eav139_b3p; its id the submission log's single eav139_b3p row (read from the log,
# never typed); the pair and the ack id both in cov2d's ack text (EAV139_COV2D_ACK_FILE). Any other eav139_ name (this
# connect's own included), a second eav139_ pair, a wrong id or an unlogged id refuses. Both squeue fences use EXEMPT.
EXEMPT=${EAV139_EXEMPT_JOBS-}
[[ "$EXEMPT" != *$'\n'* && "$EXEMPT" != *$'\t'* && "$EXEMPT" != *$'\r'* ]] \
    || refuse 3 "EAV139_EXEMPT_JOBS holds a newline or tab: single-space-separated id:name pairs only"
read -r -a XS <<< "$EXEMPT"                  # no glob expansion of the entries
OWN=()
for x in "${XS[@]}"; do
  [[ "$x" =~ ^[0-9]+(_[0-9]+)?:[A-Za-z0-9_.-]+$ ]] || refuse 3 "EAV139_EXEMPT_JOBS entry '$x' is not id:name"
  if [[ "${x#*:}" == eav139_* ]]; then
    [ "${x#*:}" = eav139_b3p ] || refuse 3 "EAV139_EXEMPT_JOBS may exempt no eav139_ job but binding 3's P (eav139_b3p): '$x'"
    OWN+=("$x")
  fi
done
[ "${#OWN[@]}" -le 1 ] || refuse 3 "EAV139_EXEMPT_JOBS holds more than one eav139_ pair: ${OWN[*]}"
[ ! -L "$LOG" ] || refuse 3 "the submission log is a symlink"
p_pair_logged() {   # the P pair's id is the submission log's single eav139_b3p row (no-op without a P pair)
  [ "${#OWN[@]}" -eq 1 ] || return 0
  PJ=${OWN[0]%%:*}            # no log, an empty log or an array id (NNN_k) can never equal the log's single row
  LP=$(awk '$3 == "eav139_b3p" { print $1 }' "$LOG") || refuse 3 "the submission log could not be read"
  [ "$LP" = "$PJ" ] || refuse 3 "the P pair's id $PJ is not the submission log's single eav139_b3p row (${LP:-none})"
}
ACKF_SHA=none
if [ "${#OWN[@]}" -eq 1 ]; then
  p_pair_logged
  ACKF=${EAV139_COV2D_ACK_FILE-}
  [ -n "$ACKF" ] && [ -f "$ACKF" ] && [ ! -L "$ACKF" ] \
      || refuse 3 "EAV139_COV2D_ACK_FILE (cov2d's ack text, a regular file) is required to exempt the P pair"
  # the ack id and the pair as WHOLE fields (the director, 2026-12-08): grep -qwF took "A1" inside "A1-old" and a pair
  # inside "PAIR.x", failing open (found by eav139's defratio read r1, MAJOR 4)
  msg=$(python3 -I -B -c '
import re, sys
# fields are split at whitespace and at the punctuation an ack text puts around a token (, ; = ( ) quotes < >), so
# "token=ID," and "exempt=PAIR" give ID and PAIR; any other character stays in its field, so "ID-old", "old/ID/new",
# "PAIR.x" and "1PAIR" differ. A field matches exactly, or with ONE final "." or ":" dropped ("ID:", "PAIR."), never
# more ("ID..." does not match). (U-C token read r1: "/" as a delimiter and rstrip both failed open.)
fields = [f for f in re.split(r"[\s,;=()\x22\x27<>]+", open(sys.argv[1]).read()) if f]
tok = set(fields) | {f[:-1] for f in fields if f[-1] in ".:"}
miss = [t for t in sys.argv[2:] if t not in tok]
sys.exit("the ack file does not carry, as whole fields: %s" % " ".join(miss) if miss else 0)' "$ACKF" "$ACK" "${OWN[0]}" 2>&1) \
      || refuse 3 "${msg:-the ack field check failed}"
  ACKF_SHA=$(shasum -a 256 "$ACKF") || refuse 3 "the ack file's sha256"
  ACKF_SHA=${ACKF_SHA%% *}
  echo "P pair ${OWN[0]}: the log's single eav139_b3p row, and in the ack file ($ACKF_SHA)"
fi
if [ "$MODE" = fetch ]; then
  [ -f "$LOG" ] || refuse 3 "no submission log"
  awk -v j="$JID" -v n="$NAME" '($1 "") == (j "") && $3 == n { f = 1 } END { exit !f }' "$LOG" \
      || refuse 3 "job $JID is not a logged $NAME submission"
fi
echo "local gates passed: P job, $(printf '%s\n' "$FILES_SHA" | grep -c .) binding files at their shas, M $M, ack $ACK, GO $GO"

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
if t(m.group(1)) > time.time():                  # read b3-p-r1: a cert not yet valid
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
# read b3-p-r3: every SSH call re-checks that caffeinate still holds its assertions (inside $(...) the refusal exits
# the subshell with 3, and that call site's own || refuse then stops the script)
exec 7>&1                     # the script's own stdout: a call site's redirection must not swallow this refusal
ssh_live() { kill -0 "$CAF" 2>/dev/null || { echo "REFUSED: caffeinate (pid $CAF) is no longer running" >&7; exit 3; }
             "${SSH[@]}" "$@"; }
# INCIDENT 2 (2026-12-08; the director's ruling): a path list goes on stdin, one path per line, never in argv. U-C's
# 677 paths (46,282 bytes in one ssh argv) were reset twice at the canonical check. The remote script reads stdin
# once, byte for byte (read -d "": trailing newlines kept; a NUL ends the read, so its hash then differs), and prints
# RECEIVED <newline count> <sha256 of the bytes read> before it checks anything. It then walks its own copy of the
# list from a pipe (process substitution: no temporary file on NERSC, where a bash < 5.1 here-string would write
# one in /tmp), with every inner command on </dev/null, so no command in the loop can take a path meant for the loop. The connect refuses unless RECEIVED is the list it sent: a truncated stdin refuses, never passes.
# ssh's rc 255 is TRANSPORT (no remote verdict), reported apart from the remote's MISSING / SYMLINK-COMPONENT.
LIST_HEAD='set -f; IFS= read -r -d "" L; n=$(printf "%s" "$L" | wc -l); h=$(printf "%s" "$L" | sha256sum); echo RECEIVED $n ${h%% *}'
CANON_SH="$LIST_HEAD"'; k=0; while IFS= read -r p; do q=; for c in ${p//\// }; do q=$q/$c; test -L "$q" </dev/null && { echo SYMLINK-COMPONENT $q; exit 1; }; done; test -e "$p" </dev/null || { echo MISSING $p; exit 1; }; k=$((k + 1)); done < <(printf "%s" "$L"); echo CHECKED $k'
ATIME_SH="$LIST_HEAD"'; date +%s </dev/null; while IFS= read -r p; do stat -c "%X %s %n" "$p" </dev/null || exit 1; done < <(printf "%s" "$L")'
# remote_list WHAT LIST SCRIPT STDOUT STDERR: SCRIPT runs remotely with LIST on stdin. Returns the remote's rc after
# refusing on TRANSPORT (rc 255), on any rc the remote scripts never give (they exit 0 or 1 only), or on a RECEIVED
# line that is not LIST's newline count and sha256.
remote_list() {
  local n h rc
  n=$(wc -l < "$2") && n=$((n + 0)) || refuse 3 "the $1 list: count"
  h=$(shasum -a 256 < "$2") || refuse 3 "the $1 list: sha256"
  ssh_live "$HOST" "${RB[*]} $(printf %q "$3")" < "$2" > "$4" 2> "$5"; rc=$?
  [ "$rc" -ne 255 ] || refuse 6 "TRANSPORT: ssh rc 255 during the $1 (no remote verdict); see $(basename "$5")"
  [ "$rc" -le 1 ] || refuse 6 "no remote verdict: rc $rc during the $1; see $(basename "$5")"
  [ "$(head -n 1 "$4")" = "RECEIVED $n ${h%% *}" ] \
      || refuse 7 "the $1: the remote did not receive the list sent ($n paths, ${h%% *}); see $(basename "$4")"
  return "$rc"
}
W=$(shasum -a 256 "$0") || refuse 3 "the wrapper's sha256"
{ printf '%s\n' "$FILES_SHA"; echo "M $M"; echo "wrapper ${W%% *}"; echo "cov2d-ack $ACK"; echo "director-go $GO"; echo "exempt $EXEMPT"; echo "ack-file-sha256 $ACKF_SHA"; } \
    > "$OUT/code.txt" || refuse 3 "code.txt"
if [ "$ACKF_SHA" != none ]; then cp -p "$ACKF" "$OUT/cov2d-ack.txt" || refuse 3 "copy of the ack file"; fi

case "$MODE" in
submit)
  [ -e "$LOG" ] || { : > "$LOG" || refuse 3 "cannot create the submission log"; }
  [ -f "$LOG" ] && [ ! -L "$LOG" ] && [ -w "$LOG" ] || refuse 3 "the submission log is not a writable regular file"
  # read u1-r1: one submission per job name; a logged NAME refuses a second submit (a rerun needs a new name and binding)
  ! grep -q " $NAME\$" "$LOG" || refuse 3 "$NAME is already in the submission log: one submission per job name"
  squeue_fence() {   # $1: a file suffix (the first snapshot, then the re-check before the submission)
    # director-bailey D01 (2026-12-12): --all, since squeue without it hides jobs in hidden partitions
    ssh_live "$HOST" "${RB[*]} \"squeue -h -u josephrb --all -o '%i|%j|%T'\"" < /dev/null > "$OUT/squeue$1.txt" \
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

  ssh_live "$HOST" "${RB[*]} \"sacct -X -n -P -u josephrb -S now-14days -o JobID,JobName,State\"" \
      < /dev/null > "$OUT/sacct.txt" 2> "$OUT/sacct.err" || refuse 6 "sacct failed; see sacct.err"
  python3 -I -B -c '
import re, sys
# the log pairs (id, name) exactly, and the id is compared as sacct prints it, suffix kept (the director, 2026-12-08):
# the id-only match let a logged id under another eav139_ name, or "ID.anything", pass (eav139 defratio read r1,
# MAJOR 4). Every row has three fields; a row whose name starts "eav139_" (padding stripped) must be well-formed;
# other lanes\x27 rows may carry any id, name or State ("CANCELLED by 1001", defratio read r3 MAJOR 1;
# "other_eav139_notes", U-C token read r1). Log lines are "id limit name", split at any whitespace.
ID, NM = re.compile(r"[0-9]+(_[0-9]+)?"), re.compile(r"[A-Za-z0-9_.-]+")
logged = set()
for l in open(sys.argv[2]).read().splitlines():
    if l.strip():
        f = l.split()
        if len(f) != 3 or not ID.fullmatch(f[0]) or not f[1].isdigit() or not NM.fullmatch(f[2]):
            sys.exit("a submission-log line is not \x27id limit name\x27: %r" % l)
        logged.add((f[0], f[2]))
rows = [l.split("|") for l in open(sys.argv[1]).read().splitlines() if l.strip()]
own = lambda r: r[1].strip().startswith("eav139_")      # our names; "other_eav139_notes" is another lane\x27s
odd = [r for r in rows if len(r) != 3 or (own(r) and (not ID.fullmatch(r[0]) or not NM.fullmatch(r[1])))]
if odd:
    sys.exit("sacct rows not JobID|JobName|State: %s" % odd[:3])
bad = [r for r in rows if own(r) and (r[0], r[1]) not in logged]
sys.exit("unlogged eav139_ jobs: %s" % bad[:3] if bad else 0)' "$OUT/sacct.txt" "$LOG" > "$OUT/fence.txt" 2>&1 \
      || refuse 5 "the fence: $(tail -1 "$OUT/fence.txt")"
  echo "fence clear at $(date -u +%T)Z"
  ssh_live "$HOST" 'showquota' < /dev/null > "$OUT/showquota.txt" 2>&1 || refuse 6 "showquota failed"
  # the pscratch rule (the director, 2026-12-04): total usage stays <= 90% of quota. The P job adds at most NEED_BYTES
  # (measured sizes, fill_connect_b3.py), so used + NEED_BYTES + one showquota display unit must be <= 0.90 * quota,
  # with quota taken one display unit LOWER than printed (read b3-p-r2).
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
used, quota, need = float(mu[1]) * U[mu[2]], float(mq[1]) * U[mq[2]], int(sys.argv[2])
qdec = len(mq[1].split(".")[1]) if "." in mq[1] else 0  # read b3-p-r2: the printed quota may have rounded UP
quota -= 10 ** -qdec * U[mq[2]]
if quota <= 0:                                            # read b3-p-r3: never a division by zero
    sys.exit("the printed quota %r is not above one display unit: STOP and report, no override" % c[2])
dec = len(mu[1].split(".")[1]) if "." in mu[1] else 0     # read b3-p-r1: one unit of the printed precision
after = used + need + 10 ** -dec * U[mu[2]]
print("pscratch used %.1f%%; after the P job (+%d bytes and one display unit): %.1f%%" % (100 * used / quota, need, 100 * after / quota), flush=True)
sys.exit(0 if after <= 0.90 * quota else "after the P job %.1f%% > 90%%: STOP and report, no override" % (100 * after / quota))' \
      "$OUT/showquota.txt" "$NEED_BYTES" > "$OUT/quota.txt" 2>&1 || refuse 7 "quota: $(tail -1 "$OUT/quota.txt")"
  echo "$(cat "$OUT/quota.txt")"
  # pscratch inputs only: every CFS source is excluded here and opened by literal path on compute (AMENDMENT 1)
  PATHS=$(cd "$R" && python3 -I -B -c '
import json, sys
ps = {"/pscratch/sd/j/josephrb"}
for f in sys.argv[1:]:
    c = json.load(open(f))
    ps |= {p for s in c["steps"] for p in s.get("inputs", []) if p.startswith("/pscratch/") and not p.startswith(c["ns"] + "/")}
    ps |= set(c.get("reused_unprotected", []))          # read b3-p-r1: the verify paths too (a symlink there refuses)
bad = [p for p in ps if not p.startswith("/pscratch/") or any(c in ("", ".", "..") for c in p[1:].split("/"))
       or any(ch.isspace() or not ch.isprintable() for ch in p)]   # INCIDENT 2: whitespace, a newline or a NUL refuses
sys.exit("non-pscratch or non-canonical path %r" % bad[0]) if bad else print("\n".join(sorted(ps)))' $(for c in $CONFIGS; do echo "$B/$c"; done)) \
      || refuse 3 "the path list"
  printf '%s\n' "$PATHS" > "$OUT/canonical-list.txt" || refuse 3 "canonical-list.txt"
  remote_list "canonical check" "$OUT/canonical-list.txt" "$CANON_SH" "$OUT/canonical.txt" "$OUT/canonical.err" \
      || refuse 7 "an input is missing or not canonical; see canonical.txt"
  [ "$(grep -c '' "$OUT/canonical.txt")" -eq 2 ] && [ "$(tail -n 1 "$OUT/canonical.txt")" = "CHECKED $(grep -c '' "$OUT/canonical-list.txt")" ] \
      || refuse 7 "the canonical check did not check every path sent; see canonical.txt"
  # the purge-age listing (binding 3 condition (b)): stat-only atimes of every REUSED input (stat does not move atime)
  REUSED=$(cd "$R" && python3 -I -B -c '
import json, sys
ps = set()
for f in sys.argv[1:]:
    ps |= set(json.load(open(f))["reused_unprotected"])
sys.exit("whitespace or a non-printable character in a reused path") if any(ch.isspace() or not ch.isprintable() for p in ps for ch in p) else print("\n".join(sorted(ps)))' \
      $(for c in $CONFIGS; do echo "$B/$c"; done)) || refuse 3 "the reused list"
  printf '%s\n' "$REUSED" > "$OUT/atime-list.txt" || refuse 3 "atime-list.txt"
  remote_list "atime listing" "$OUT/atime-list.txt" "$ATIME_SH" "$OUT/atime-received.txt" "$OUT/atime.err" \
      || refuse 6 "the atime listing failed; see atime.err"
  tail -n +2 "$OUT/atime-received.txt" > "$OUT/atime.txt" || refuse 3 "atime.txt"
  python3 -I -B -c '
import sys
lines = open(sys.argv[1]).read().splitlines()
now = int(lines[0]); limit = (int(sys.argv[2]) - int(sys.argv[3])) * 86400
want = set(sys.argv[4].split())
seen, near = set(), []
for l in lines[1:]:
    at, size, path = l.split(" ", 2)
    seen.add(path)
    if now - int(at) >= limit:                 # read b3-p-r1: AT the margin is within it
        near.append("%s (atime %.1f days old)" % (path, (now - int(at)) / 86400))
if seen != want:
    sys.exit("the atime listing does not name exactly the reused inputs")
print("purge-age: %d reused inputs, %d within %s days of the purge window" % (len(seen), len(near), sys.argv[3]),
      flush=True)                      # before the refusal reason, which tail -1 reports
sys.exit("STAGE FIRST (within the purge margin): " + "; ".join(near) if near else 0)' \
      "$OUT/atime.txt" "$PURGE_DAYS" "$PURGE_MARGIN_DAYS" "$REUSED" > "$OUT/purge-age.txt" 2>&1 \
      || refuse 7 "purge-age: $(tail -1 "$OUT/purge-age.txt")"
  # the historical-pin worktrees (binding U1 section 2): "<dir>=<sha>" for each producer pin the configs name
  HISTS=$(cd "$R" && python3 -I -B -c '
import json, re, sys
h = {}
for f in sys.argv[2:]:
    h.update(json.load(open(f)).get("hist_pins", {}))
bad = [d for d, v in h.items() if not (re.fullmatch(r"[0-9a-f]{40}", v) and d == sys.argv[1] + "/deploy-" + v[:8])]
sys.exit("hist pins %r" % bad) if bad else print(" ".join(d.rsplit("/", 1)[1] + "=" + v for d, v in sorted(h.items())))' \
      "$ROOT" $(for c in $CONFIGS; do echo "$B/$c"; done)) || refuse 3 "the historical pins"
  printf '%s\n' "$FILES_SHA" | awk 'NF == 2 { print $1 "  " $2 }' > "$OUT/binding-files.sha256" || refuse 3 "binding-files.sha256"
  FL_SHA=$(shasum -a 256 < "$OUT/binding-files.sha256") || refuse 3 "the list's sha256"; FL_SHA=${FL_SHA%% *}
  sed -e "s|__FILES_LIST_SHA__|$FL_SHA|g" -e "s|__NAME__|$NAME|g" -e "s|__LIMIT__|$LIMIT|g" -e "s|__ROOT__|$ROOT|g" -e "s|__M__|$M|g" \
      -e "s|__B__|$B|g" -e "s|__PAR__|$PAR|g" -e "s|__CONFIGS__|$CONFIGS|g" \
      -e "s|__PYTHON__|$PYTHON|g" -e "s|__HISTS__|$HISTS|g" "$SBT" > "$OUT/$NAME.sbatch" || refuse 3 "the job script"
  ! grep -q '__[A-Z_]*__' "$OUT/$NAME.sbatch" || refuse 3 "an unfilled placeholder in the job script"
  SB_SHA=$(shasum -a 256 "$OUT/$NAME.sbatch") || refuse 3 "the job script's sha256"; SB_SHA=${SB_SHA%% *}
  ssh_live "$HOST" "${RB[*]} \"sbatch --test-only\"" < "$OUT/$NAME.sbatch" > "$OUT/test-only.txt" 2>&1 \
      || refuse 6 "sbatch --test-only refused the job script; see test-only.txt"
  EPS=$(cd "$R" && python3 -I -B -c '
import json, sys
print(" ".join(json.load(open(f))["family"] for f in sys.argv[1:]))' $(for c in $CONFIGS; do echo "$B/$c"; done)) \
      || refuse 3 "the endpoint list"
  ssh_live "$HOST" "${RB[*]} \"set -eC; test ! -e $ROOT; mkdir -m 700 $ROOT; test ! -L $ROOT; \
      for e in $EPS; do mkdir -m 700 $ROOT/\\\$e $ROOT/\\\$e/out $ROOT/\\\$e/stage; done; \
      git clone -q https://github.com/josephbaileyy/MINERvA-OmniFold.git $ROOT/deploy; \
      git -C $ROOT/deploy -c advice.detachedHead=false checkout -q $M; \
      test \\\"\\\$(git -C $ROOT/deploy rev-parse HEAD)\\\" = $M; st=\\\$(git -C $ROOT/deploy status --porcelain); test -z \\\"\\\$st\\\"; \
      for h in $HISTS; do d=\\\${h%%=*}; v=\\\${h#*=}; git -C $ROOT/deploy worktree add -q --detach $ROOT/\\\$d \\\$v; \
        test \\\"\\\$(git -C $ROOT/\\\$d rev-parse HEAD)\\\" = \\\$v; st=\\\$(git -C $ROOT/\\\$d status --porcelain); test -z \\\"\\\$st\\\"; done\"" \
      < /dev/null > "$OUT/deploy.txt" 2>&1 || refuse 6 "the job root or a deploy clone failed; see deploy.txt"
  ssh_live "$HOST" "${RB[*]} \"set -eC; test -d $ROOT && test ! -L $ROOT; cat > $ROOT/$NAME.sbatch\"" \
      < "$OUT/$NAME.sbatch" > "$OUT/put-sbatch.txt" 2>&1 || refuse 6 "writing the job script failed; see put-sbatch.txt"
  ssh_live "$HOST" "${RB[*]} \"set -eC; cat > $ROOT/binding-files.sha256\"" \
      < "$OUT/binding-files.sha256" > "$OUT/put-files.txt" 2>&1 || refuse 6 "writing binding-files.sha256 failed"
  # U-B (the director, 2026-12-12): INCIDENT 2's ruling applied to this check. Its paths (the binding files, every
  # config's code, the job script) go on stdin through remote_list, never in argv: U-B's argv was 6,341 B, over the
  # 5,691 B NERSC has taken from this template. One line is one path: a path outside [A-Za-z0-9._/+=-], one that
  # starts with "-" (sha256sum -- - would hash stdin), or a path listed twice refuses (read ub-r1). A path is relative
  # to $ROOT/deploy or under $ROOT, with no empty, . or .. component, so it never names /dev/stdin (read ub-r2).
  (cd "$R" && python3 -I -B -c '
import json, re, sys
paths = [l.split()[1] for l in sys.argv[1].splitlines() if len(l.split()) == 2]
code = {}
for f in sys.argv[3:]:
    code.update(json.load(open(f))["code"])
paths += sorted(code) + [sys.argv[2]]
bad = [p for p in paths if not re.fullmatch(r"[A-Za-z0-9._/+=][A-Za-z0-9._/+=-]*", p)]
if bad:
    sys.exit("a sha-list path holds a character outside [A-Za-z0-9._/+=-] or starts with -: %r" % bad[0])
root = sys.argv[2].rsplit("/", 1)[0]
def shaped(p):
    rest = p[len(root) + 1:] if p.startswith(root + "/") else p
    return not rest.startswith("/") and all(c not in ("", ".", "..") for c in rest.split("/"))
odd = [p for p in paths if not shaped(p)]
if odd:
    sys.exit("a sha-list path is not relative or under the job root, or has an empty, . or .. component: %r" % odd[0])
if len(set(paths)) != len(paths):
    sys.exit("a sha-list path is listed twice: %r" % sorted(p for p in set(paths) if paths.count(p) > 1)[:1])
print("\n".join(paths))' "$FILES_SHA" "$ROOT/$NAME.sbatch" $(for c in $CONFIGS; do echo "$B/$c"; done)) \
      > "$OUT/sha-list.txt" 2> "$OUT/sha-list.err" || refuse 3 "the sha list: $(tail -1 "$OUT/sha-list.err")"
  SHA_SH="$LIST_HEAD; cd $ROOT/deploy || exit 1"'; while IFS= read -r p; do sha256sum -- "$p" </dev/null || exit 1; done < <(printf "%s" "$L")'
  remote_list "remote sha256" "$OUT/sha-list.txt" "$SHA_SH" "$OUT/remote-sha.txt" "$OUT/remote-sha.err" \
      || refuse 6 "the remote sha256 failed; see remote-sha.txt, remote-sha.err"
  (cd "$R" && python3 -I -B -c '
import hashlib, json, sys
files, out, sb, sbsha, sent = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4], sys.argv[5]
want = {rel: sha for sha, rel in (l.split() for l in files.splitlines() if l.strip())}
for f in sys.argv[6:]:
    want.update(json.load(open(f))["code"])
want[sb] = sbsha
txt, sent_b = open(out, newline="").read(), open(sent, "rb").read()
# read ub-r2: LF-framed rows only (no CR, a final LF), and the list read here is the one RECEIVED proved
if "\r" in txt or not txt.endswith("\n"):
    sys.exit("the remote digest reply is not LF-framed rows")
lines = txt[:-1].split("\n")
if lines[0].split()[2:] != [hashlib.sha256(sent_b).hexdigest()]:
    sys.exit("the sha list changed after the remote received it")
rows = [l.split("  ", 1) for l in lines[1:]]   # line 1: RECEIVED
# read ub-r1: one row per path sent, in the order sent (a duplicated, extra or reordered row refuses)
if [r[1] if len(r) == 2 else None for r in rows] != sent_b.decode().splitlines():
    sys.exit("the remote digest rows are not the list sent, one row per path, in order")
got = {p: h for h, p in rows}
sys.exit(0 if got == want else "remote digests differ: %s" % sorted(set(got.items()) ^ set(want.items()))[:4])' \
      "$FILES_SHA" "$OUT/remote-sha.txt" "$ROOT/$NAME.sbatch" "$SB_SHA" "$OUT/sha-list.txt" \
      $(for c in $CONFIGS; do echo "$B/$c"; done)) \
      > "$OUT/remote-sha-check.txt" 2>&1 || refuse 7 "$(tail -1 "$OUT/remote-sha-check.txt")"
  kill -0 "$CAF" 2>/dev/null || refuse 3 "caffeinate (pid $CAF) is no longer running"
  # the CPU-balance gate (the director, 2026-12-05): iris in this submit's own session, right before sbatch (the 11-24
  # remote line, run as showquota is); the job's HELD node-h (LIMIT_S / 3600 x its #SBATCH -N) must fit within
  # m3246's (Allocated - Charged) less a 20 node-h reserve. A missing, duplicated or unparseable row refuses.
  ssh_live "$HOST" 'timeout 120 iris' < /dev/null > "$OUT/iris.txt" 2> "$OUT/iris.err" || refuse 6 "iris failed; see iris.err"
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
  p_pair_logged                         # U1 amendment: the P pair is re-checked against the log before the second fence
  squeue_fence -2                       # read b3-p-r1: the fence again, immediately before the submission
  raw=$(ssh_live "$HOST" "${RB[*]} \"sbatch --parsable $ROOT/$NAME.sbatch\"" < /dev/null 2> "$OUT/submit.err") \
      || refuse 6 "the submission failed; see submit.err"
  [[ "$raw" =~ ^([0-9]+)(;[A-Za-z0-9_-]+)?$ ]] || refuse 6 "sbatch returned '$raw' (an unlogged eav139_ job refuses the next fence)"
  jid=${BASH_REMATCH[1]}
  echo "submitted job $jid"
  echo "$jid $LIMIT_S $NAME" >> "$LOG" || refuse 7 "job $jid is submitted but the log append failed: log it before any connect"
  echo "$jid" > "$OUT/jobid.txt"
  # cov2d's release (guard rev 13, 2026-12-11) registers a job only from a NERSC line naming BOTH its id and its name;
  # sbatch --parsable prints the id alone. One sacct row read, a second after 10 s if the first has no such row. A miss
  # is reported, never retried further: the job is already submitted and logged.
  reg_row() {
    ssh_live "$HOST" "${RB[*]} \"sacct -X -n -P -j $jid -o JobID,JobName,State\"" < /dev/null > "$OUT/submitted$1.txt" \
        2> "$OUT/submitted$1.err" || return 1
    # read p3-r1: exactly ONE non-empty row, and its state non-empty (an empty state or two rows never register).
    # read ub-r1: sacct prints a cancellation as "CANCELLED by <uid>", a state too; read ub-r2: only CANCELLED has it.
    [ "$(grep -c . "$OUT/submitted$1.txt")" = 1 ] || return 1
    grep -E -x "$jid[|]$NAME[|](CANCELLED by [0-9]+|[A-Z_]+)" "$OUT/submitted$1.txt"
  }
  row=$(reg_row "") || { sleep 10; row=$(reg_row -2); } \
      || refuse 6 "job $jid IS submitted and logged, but no sacct row names $jid|$NAME (see submitted*.txt, submitted*.err)"
  echo "registered row: $row"
  ;;
fetch)
  ssh_live "$HOST" "${RB[*]} \"sacct -X -n -P -j $JID -o JobID,JobName,State,ExitCode,ElapsedRaw,AllocTRES,QOS,Account,MaxRSS\"" \
      < /dev/null > "$OUT/sacct-job.txt" 2> "$OUT/sacct-job.err" || refuse 6 "sacct failed; see sacct-job.err"
  ssh_live "$HOST" "${RB[*]} \"sacct -n -P -j $JID -o JobID,MaxRSS,MaxVMSize,ElapsedRaw\"" \
      < /dev/null > "$OUT/sacct-steps.txt" 2> "$OUT/sacct-steps.err" || refuse 6 "sacct (steps) failed; see sacct-steps.err"
  for x in out err; do
    ssh_live "$HOST" "${RB[*]} \"test -d $ROOT && test ! -L $ROOT || exit 1; test -f $ROOT/job-$JID.$x && test ! -L $ROOT/job-$JID.$x || exit 1; cat $ROOT/job-$JID.$x\"" \
        < /dev/null > "$OUT/job.$x" 2> "$OUT/job-$x.err" || refuse 6 "the job's std$x could not be read; see job-$x.err"
  done
  grep '^\[STOP\]' "$OUT/job.out" > "$OUT/STOP-LINES.txt"
  if [ -s "$OUT/STOP-LINES.txt" ]; then
    echo "=== [STOP] lines for cov2d and the director, verbatim ==="; cat "$OUT/STOP-LINES.txt"
  fi
  # small files only: each family's out/ and stage/ regular files except *.npz/*.root, and the driver logs.
  # M8/M11 (binding 2 read b2-r2, ported): only the configs' families, each level checked not a link; every
  # collection step's status kept (exit 9); every driver log required
  FAMS=$(cd "$R" && python3 -I -B -c '
import json, re, sys
f = [json.load(open(x))["family"] for x in sys.argv[1:]]
sys.exit("families %r" % f) if any(not re.fullmatch(r"[a-z0-9]+", x) for x in f) or len(set(f)) != len(f) else print(" ".join(f))' \
      $(for c in $CONFIGS; do echo "$B/$c"; done)) || refuse 3 "the family list"
  ssh_live "$HOST" "${RB[*]} \"test -d $ROOT && test ! -L $ROOT || exit 1; cd $ROOT || exit 1; : > $ROOT/fetch-list-$JID || exit 9; \
      for c in $CONFIGS; do f=driver-\\\${c%.json}.log; test ! -L \\\$f || exit 9; test -e \\\$f || continue; test -f \\\$f || exit 9; printf '%s\\\\0' ./\\\$f >> $ROOT/fetch-list-$JID || exit 9; done; \
      for e in $FAMS; do test -d \\\$e && test ! -L \\\$e || exit 9; for d in \\\$e/out \\\$e/stage; do test -d \\\$d && test ! -L \\\$d || exit 9; \
        find ./\\\$d -maxdepth 1 -type f -links 1 ! -name '*.npz' ! -name '*.root' ! -name '*-partial' -print0 >> $ROOT/fetch-list-$JID || exit 9; done; \
        find ./\\\$e/out -mindepth 2 -maxdepth 2 -type f -links 1 \\( -name '*.npz' -o -name '*.json' \\) ! -name '*-partial' -print0 >> $ROOT/fetch-list-$JID || exit 9; done; \
      tar --null -T $ROOT/fetch-list-$JID -cf -; trc=\\\$?; rm -f $ROOT/fetch-list-$JID; exit \\\$trc\"" \
      < /dev/null > "$OUT/out.tar" 2> "$OUT/tar.err" || refuse 6 "the tar failed; see tar.err"
  mkdir -m 700 "$OUT/out" || refuse 3 "OUT/out"
  python3 -I -B -c '
import os, sys, tarfile
dest = sys.argv[2]
with tarfile.open(sys.argv[1]) as t:
    for m in t.getmembers():
        # M11 (binding 2 read b2-r2, ported): "./" + plain relative components that resolve under OUT/out
        n = m.name[2:] if m.name.startswith("./") else None
        if n is None or not m.isreg() or not n or os.path.isabs(n) or n.startswith(".") \
                or any(c in ("", ".", "..") for c in n.split("/")) or n.count("/") > 3 \
                or (n.count("/") == 3 and not (n.split("/")[1] == "out" and (n.endswith(".npz") or n.endswith(".json")))) \
                or (n.endswith(".npz") and n.count("/") != 3) \
                or n.endswith(".root") or n.endswith("-partial") \
                or not (n.split("/")[0] in sys.argv[3].split() or (n.startswith("driver-") and n.endswith(".log") and "/" not in n)) \
                or ("/" in n and n.split("/")[1] not in ("out", "stage")) \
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
                f.write(b)' "$OUT/out.tar" "$OUT/out" "$FAMS" > "$OUT/extract.txt" 2>&1 || refuse 7 "extract: $(tail -1 "$OUT/extract.txt")"
  if [ -s "$OUT/STOP-LINES.txt" ]; then
    date -u +%FT%TZ > "$OUT/end_utc.txt"
    refuse 8 "the job STOPped; send OUT/STOP-LINES.txt (and any STOP-COV2D.txt or NS-LISTING.json) to cov2d and the director now, verbatim, and touch nothing on NERSC"
  fi
  python3 -I -B -c '
import sys
rows = [l.split("|") for l in open(sys.argv[1]).read().splitlines() if l.strip()]
ok = len(rows) == 1 and len(rows[0]) == 9 and rows[0][0] == sys.argv[2] and rows[0][1] == sys.argv[3] \
    and rows[0][2] == "COMPLETED" and rows[0][3] == "0:0" and rows[0][6] in ("regular", "regular_1") and rows[0][7] == "m3246"
# read u1-r1: the charge stayed within the budgeted limit, on one node
ok = ok and rows[0][4].isdigit() and int(rows[0][4]) <= int(sys.argv[4]) and "node=1" in rows[0][5].split(",")
sys.exit(0 if ok else 1)' "$OUT/sacct-job.txt" "$JID" "$NAME" "$LIMIT_S" || refuse 7 "job $JID is not one COMPLETED 0:0 regular m3246 $NAME row within $LIMIT_S s on one node: $(head -3 "$OUT/sacct-job.txt")"
  for c in $CONFIGS; do
    e=$(cd "$R" && python3 -I -B -c 'import json,sys; print(json.load(open(sys.argv[1]))["family"])' "$B/$c") || refuse 3 "family of $c"
    [ "$(grep -c "^RESULT ok .*  <${c%.json}>\$" "$OUT/job.out")" = 1 ] || refuse 7 "no single RESULT ok line for $c"
    [ -f "$OUT/out/driver-${c%.json}.log" ] || refuse 7 "the fetch lacks driver-${c%.json}.log"
    for f in SHA256SUMS steps.json preflight.json; do
      [ -f "$OUT/out/$e/out/$f" ] || refuse 7 "the fetch lacks $e/out/$f"
    done
    # every receipt the family config names (patches, units, copies) must be present (M11)
    (cd "$R" && python3 -I -B -c '
import json, os, sys
c = json.load(open(sys.argv[1])); root, out = sys.argv[2], sys.argv[3]
miss = [s["receipt"] for s in c["steps"] if s.get("receipt")
        and not os.path.isfile(os.path.join(out, os.path.relpath(s["receipt"], root)))]
sys.exit("missing receipts: %s" % miss if miss else 0)' "$B/$c" "$ROOT" "$OUT/out") || refuse 7 "the fetch lacks a receipt of $c"
    NEEDS=$(cd "$R" && python3 -I -B -c '
import json, os, sys
c = json.load(open(sys.argv[1]))
print(" ".join(["preflight.json", "steps.json"] + sorted(os.path.basename(s["receipt"]) for s in c["steps"]
                                           if s.get("receipt") and os.path.dirname(s["receipt"]) == c["out"])))' "$B/$c") \
        || refuse 3 "the required receipts of $c"
    (cd "$OUT/out/$e/out" && python3 -I -B -c '
import hashlib, os, sys
bad, ok = [], set()
for line in open("SHA256SUMS").read().splitlines():
    want, name = line.split("  ", 1)
    if "/" in name or name in ("", ".", ".."):        # read b3-p-r1: a plain name, refused before any read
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
# N2 (binding 2 read b2-r2, ported): "SUMS OK" needs every required receipt listed AND verified
bad += ["unverified " + n for n in sys.argv[1:] if n not in ok]
print("\n".join(bad) or "SUMS OK (%d verified)" % len(ok))
sys.exit(1 if bad else 0)' $NEEDS > "../../../sums-check-$e.txt" 2>&1) \
        || refuse 7 "SHA256SUMS of $e does not verify locally"
    # read b3-p-r1: the family's evidence agrees with itself and with this job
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
try:                                     # read b3-p-r3: every config step ran to its end, in order (SUMS-verified)
    log = json.load(open(os.path.join(d, "steps.json")))
except ValueError:
    log = None
if not (isinstance(log, list) and all(isinstance(x, dict) and x.get("end") for x in log)
        and [x.get("step") for x in log] == [x["name"] for x in c["steps"]]):
    bad.append("steps.json does not record every config step ending, in order")
elif any("rc" in x and x["rc"] not in st.get("ok_rc", [0]) for x, st in zip(log, c["steps"])):   # read b3-p-r4 (rule a)
    bad.append("steps.json records an exit code its step does not allow")
else:                                    # binding U1: the products of each rerun, by the sha its steps.json entry records
    import hashlib
    lane = os.path.dirname(d)
    declared = set()
    for x, st in zip(log, c["steps"]):
        if st["kind"] != "rerun":
            continue
        declared |= {os.path.relpath(q, c["ns"]) for q in st["outputs"]}
        if x.get("rc") != 0:                 # read u1-r1: a rerun row carries its exit code, and it is 0
            bad.append("%s: steps.json records rc %r, not 0" % (st["name"], x.get("rc"))); continue
        outs = x.get("outputs")
        if not (isinstance(outs, dict) and sorted(outs) == sorted(st["outputs"])):
            bad.append("%s: steps.json does not record exactly its outputs" % st["name"]); continue
        for p, want in sorted(outs.items()):
            local = os.path.join(lane, os.path.relpath(p, c["ns"]))
            if not (os.path.isfile(local) and not os.path.islink(local) and re.fullmatch(r"[0-9a-f]{64}", str(want))
                    and hashlib.sha256(open(local, "rb").read()).hexdigest() == want):
                bad.append("%s: product %s is not fetched at its recorded sha" % (st["name"], os.path.basename(p)))
    outd = os.path.join(lane, "out")         # read u1-r1: nothing below out/<step>/ that no rerun declared
    for sub in sorted(os.listdir(outd)):
        if os.path.isdir(os.path.join(outd, sub)):
            for f in sorted(os.listdir(os.path.join(outd, sub))):
                if os.path.join("out", sub, f) not in declared:
                    bad.append("an undeclared product out/%s/%s was fetched" % (sub, f))
for st in c["steps"]:
    if not st.get("receipt") or os.path.dirname(st["receipt"]) not in (c["out"], c["stage_dir"]):
        continue
    rd = d if os.path.dirname(st["receipt"]) == c["out"] else os.path.join(os.path.dirname(d), "stage")
    try:
        rec = json.load(open(os.path.join(rd, os.path.basename(st["receipt"]))))
    except ValueError:
        rec = None
    if not isinstance(rec, dict):
        bad.append("%s: its receipt is not an object" % st["name"]); continue
    if rd != d:                              # read b3-p-r3: a stage receipt (not in SHA256SUMS) names its planned product
        f, a = st.get("out_field"), st.get("argv", [])
        pin = a[a.index("--sha256") + 1] if "--sha256" in a[:-1] else None
        src = a[a.index("--src") + 1] if "--src" in a[:-1] else None
        if not (f and re.fullmatch(r"[0-9a-f]{64}", str(rec.get(f))) and (pin is None or rec.get(f) == pin)
                and (rec.get("dst") or rec.get("out")) == (st.get("outputs") or [None])[0]
                and (src is None or (rec.get("mode") == "copy" and rec.get("src") == src
                                     # read u1-r2: the protected-read audit: no atime moved, every read O_NOATIME
                                     and rec.get("atime_changed") == [] and isinstance(rec.get("reads"), list)
                                     and rec["reads"] and all(isinstance(x, dict) and x.get("opener") == "O_NOATIME fd"
                                                              and x.get("atime_changed") is False for x in rec["reads"])
                                     # read u1-r3: the source read itself, with its identity before and after
                                     and any(x.get("path") == src and isinstance(x.get("before"), dict)
                                             and isinstance(x.get("after"), dict)
                                             and all(x["before"].get(k) == x["after"].get(k) for k in ("ino", "dev", "size", "mtime_ns", "ctime_ns"))
                                             and all(isinstance(x["before"].get(k), int) for k in ("ino", "dev", "size"))
                                             for x in rec["reads"])))):   # read u1-r1
            bad.append("%s: its stage receipt does not name its planned product at the pinned %s" % (st["name"], f))
        continue
    f = st.get("out_field")
    if f:
        prod = rec.get("out") or rec.get("dst")
        want = rec.get(f)                                     # read b2-r4 (ported): a missing digest is never a match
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
