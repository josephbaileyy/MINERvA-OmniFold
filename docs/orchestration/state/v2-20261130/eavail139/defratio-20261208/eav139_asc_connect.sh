#!/bin/bash
# EAVAIL139: the connects of the E_avail definition-ratio job (README.md). The gates are binding U1's connect
# (binding-u1/eavail139_u1_connect.template.sh at the M named in README.md section 4), copied, with only what this job
# needs changed: no deploy clone (the job runs two files, uploaded on stdin and checked by sha256); the inputs are MP-2's
# twelve S1 dumps; the fetch is one JSON. Each connect runs on its own GO, after a separate, unpiped cert check and a
# fresh cov2d ack.
#   submit OUT M   local gates; the cert; the fence (no job of ours pending or running but those cov2d's ack exempts;
#                  no unlogged eav139_ job); showquota (used + NEED_BYTES + one display unit <= 90%); the S1 inputs refused
#                  if any path component is a symlink; the PURGE-AGE listing (stat-only atimes; an input within 7 days
#                  of the 56-day purge window refuses); sbatch --test-only; a NEW job root (mkdir, never -p); both files
#                  checked by sha256 on the remote; the CPU balance; one debug job, logged in EAV139_LOG.
#   fetch JID OUT M  the job's sacct rows; stdout and stderr; the out/ listing (exactly defratio.json); the JSON, its
#                  sha256 against the job's own line, and its code and input digests against M and the pins.
# Nothing outside the new job root is written on NERSC. No CFS path is touched.
# Exit codes: 0 OK; 2 usage; 3 a local gate (incl. power); 4 the cert; 5 the fence; 6 a connect; 7 a remote or local check.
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
[[ "$OUT" == /* ]] || { echo "REFUSED: OUT must be an absolute path"; exit 2; }
case "$FLAG" in ""|--check-only) ;; *) echo "REFUSED: unknown flag '$FLAG'"; exit 2 ;; esac

D=$(cd "$(dirname "$0")" && pwd -P) || { echo "REFUSED: cannot resolve the script directory"; exit 3; }
R=$(git -C "$D" rev-parse --show-toplevel) || { echo "REFUSED: the script is not in a git checkout"; exit 3; }
B=docs/orchestration/state/v2-20261130/eavail139/defratio-20261208
ROOT=/pscratch/sd/j/josephrb/eav139-asc-20261208
S1=/pscratch/sd/j/josephrb/measurement-paper/phase1/mp2/s1
PLAYLISTS="1A 1B 1C 1D 1E 1F 1G 1L 1M 1N 1O 1P"
NAME=eav139_asc
LIMIT_S=1200
NEED_BYTES=10000000
PURGE_DAYS=56
PURGE_MARGIN_DAYS=7
JOBFILES="asc_defratio.py $NAME.sbatch"
HOST=saul.nersc.gov
SSH=(ssh -o ControlPath=none -o ConnectTimeout=20 -o BatchMode=yes -o LogLevel=ERROR)
RB=(/usr/bin/env -i PATH=/usr/bin:/bin HOME=/tmp /bin/bash --noprofile --norc -c)

refuse() { echo "REFUSED: $2"; exit "$1"; }

# --- local gates: the checkout is M, clean, and on origin/main; the job files are M's
[ "$(git -C "$D" rev-parse HEAD)" = "$M" ] || refuse 3 "the local checkout is not at M"
st=$(git -C "$D" status --porcelain) || refuse 3 "git status failed"
[ -z "$st" ] || refuse 3 "the local checkout is dirty: ${st:0:200}"
git -C "$D" fetch -q origin || refuse 3 "git fetch origin"
git -C "$D" merge-base --is-ancestor "$M" origin/main || refuse 3 "M is not on origin/main"
FILES_SHA=
for f in $JOBFILES; do
  s=$(set -o pipefail; git -C "$R" show "$M:$B/$f" | shasum -a 256) || refuse 3 "$f at M"
  l=$(shasum -a 256 "$R/$B/$f") || refuse 3 "$f's sha256"
  [ "${s%% *}" = "${l%% *}" ] || refuse 3 "$f is not M's"
  FILES_SHA="$FILES_SHA${s%% *} $f"$'\n'
done
grep -q -- '--allow-atime' "$R/$B/$NAME.sbatch" && refuse 3 "the job script carries --allow-atime"
LOG=${EAV139_LOG:?EAV139_LOG (the submission log) is required}
ACK=${EAV139_COV2D_ACK-}
[[ "$ACK" =~ ^[^[:space:]]+$ ]] || refuse 3 "EAV139_COV2D_ACK (the cov2d ack id for this connect) is required"
GO=${EAV139_DIRECTOR_GO-}
[[ "$GO" =~ ^[^[:space:]]+$ ]] || refuse 3 "EAV139_DIRECTOR_GO (the director's GO id for this connect) is required"
# Jobs the submit fence may ignore, as exact id:name pairs copied from cov2d's ack for THIS connect; empty or unset =
# none. Any pair needs cov2d's ack text (EAV139_COV2D_ACK_FILE) naming both the ack id and the pair. Of our own eav139_
# jobs only U-C's may be exempt (it is queued for 12:00:00 and reads none of this job's inputs): at most ONE eav139_
# pair, its name exactly eav139_u1c, its id the submission log's single eav139_u1c row (read from the log, never typed).
EXEMPT=${EAV139_EXEMPT_JOBS-}
[[ "$EXEMPT" != *$'\n'* && "$EXEMPT" != *$'\t'* && "$EXEMPT" != *$'\r'* ]] \
    || refuse 3 "EAV139_EXEMPT_JOBS holds a newline or tab: single-space-separated id:name pairs only"
read -r -a XS <<< "$EXEMPT"
OWN=()
for x in "${XS[@]}"; do
  [[ "$x" =~ ^[0-9]+(_[0-9]+)?:[A-Za-z0-9_.-]+$ ]] || refuse 3 "EAV139_EXEMPT_JOBS entry '$x' is not id:name"
  if [[ "${x#*:}" == eav139_* ]]; then
    [ "${x#*:}" = eav139_u1c ] || refuse 3 "EAV139_EXEMPT_JOBS may exempt no eav139_ job but U-C's (eav139_u1c): '$x'"
    OWN+=("$x")
  fi
done
[ "${#OWN[@]}" -le 1 ] || refuse 3 "EAV139_EXEMPT_JOBS holds more than one eav139_ pair: ${OWN[*]}"
[ ! -L "$LOG" ] || refuse 3 "the submission log is a symlink"
uc_pair_logged() {   # the U-C pair's id is the submission log's single eav139_u1c row (no-op without one)
  [ "${#OWN[@]}" -eq 1 ] || return 0
  PJ=${OWN[0]%%:*}
  LP=$(awk '$3 == "eav139_u1c" { print $1 }' "$LOG") || refuse 3 "the submission log could not be read"
  [ "$LP" = "$PJ" ] || refuse 3 "the U-C pair's id $PJ is not the submission log's single eav139_u1c row (${LP:-none})"
}
ACKF_SHA=none
if [ "${#XS[@]}" -gt 0 ]; then
  uc_pair_logged
  ACKF=${EAV139_COV2D_ACK_FILE-}
  [ -n "$ACKF" ] && [ -f "$ACKF" ] && [ ! -L "$ACKF" ] \
      || refuse 3 "EAV139_COV2D_ACK_FILE (cov2d's ack text, a regular file) is required to exempt a job"
  # the ack id and each pair as whole fields (read defratio-r1 MAJOR 4): grep -w took "A1" inside "A1-old"
  msg=$(python3 -I -B -c '
import re, sys
# fields are split at whitespace and at the punctuation an ack text puts around a token (, ; = ( ) quotes < >), so
# "token=ID," and "exempt=PAIR" give ID and PAIR; any other character stays in its field, so "ID-old", "old/ID/new",
# "PAIR.x" and "1PAIR" differ. A field matches exactly, or with ONE final "." or ":" dropped ("ID:", "PAIR."), never
# more ("ID..." does not match). (U-C token read r1: "/" as a delimiter and rstrip both failed open.)
fields = [f for f in re.split(r"[\s,;=()\x22\x27<>]+", open(sys.argv[1]).read()) if f]
tok = set(fields) | {f[:-1] for f in fields if f[-1] in ".:"}
miss = [t for t in sys.argv[2:] if t not in tok]
sys.exit("the ack file does not carry, as whole fields: %s" % " ".join(miss) if miss else 0)' "$ACKF" "$ACK" "${XS[@]}" 2>&1) \
      || refuse 3 "${msg:-the ack token check failed}"
  ACKF_SHA=$(shasum -a 256 "$ACKF") || refuse 3 "the ack file's sha256"
  ACKF_SHA=${ACKF_SHA%% *}
  echo "exempt ${XS[*]}: in the ack file ($ACKF_SHA)"
fi
if [ "$MODE" = fetch ]; then
  [ -f "$LOG" ] || refuse 3 "no submission log"
  awk -v j="$JID" -v n="$NAME" '($1 "") == (j "") && $3 == n { f = 1 } END { exit !f }' "$LOG" \
      || refuse 3 "job $JID is not a logged $NAME submission"
fi
echo "local gates passed: M $M, $(printf '%s' "$FILES_SHA" | grep -c .) job files at M, ack $ACK, GO $GO"

# --- power (binding U1's rule): AC power, OR battery >= 40% with the lid open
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
if t(m.group(1)) > time.time():
    sys.exit("the cert is not valid until " + m.group(1))
print(int(t(m.group(2)) - time.time()))') \
    || refuse 4 "the NERSC cert could not be read"
NEED=1800; [ "$MODE" = submit ] && NEED=7200
[ "$left" -gt "$NEED" ] 2>/dev/null || refuse 4 "the NERSC cert has under $NEED s left ($left)"
echo "cert: ${left} s left"
[ "$FLAG" = --check-only ] && { echo "check-only: every local gate passed; no connect made"; exit 0; }

mkdir "$OUT" || refuse 3 "OUT $OUT exists or cannot be created"
date -u +%FT%TZ > "$OUT/start_utc.txt"
/usr/bin/caffeinate -dims -w $$ < /dev/null > /dev/null 2>&1 &
CAF=$!
for _ in 1 2 3 4 5 6 7 8 9 10; do
  c=$(ps -o command= -p "$CAF") && [ "$c" = "/usr/bin/caffeinate -dims -w $$" ] && break
  c=; sleep 0.2
done
[ -n "$c" ] || refuse 3 "caffeinate -dims did not start"
{ echo "$POWER"; echo "caffeinate pid $CAF: $c"; } > "$OUT/awake.txt" || refuse 3 "awake.txt"
exec 7>&1
ssh_live() { kill -0 "$CAF" 2>/dev/null || { echo "REFUSED: caffeinate (pid $CAF) is no longer running" >&7; exit 3; }
             "${SSH[@]}" "$@"; }
# INCIDENT 2's rule (binding U1 section 10): a path list goes on stdin, one path per line, and the remote proves what
# it received (RECEIVED <newline count> <sha256>) before checking anything; rc 255 is TRANSPORT.
LIST_HEAD='set -f; IFS= read -r -d "" L; n=$(printf "%s" "$L" | wc -l); h=$(printf "%s" "$L" | sha256sum); echo RECEIVED $n ${h%% *}'
CANON_SH="$LIST_HEAD"'; k=0; while IFS= read -r p; do q=; for c in ${p//\// }; do q=$q/$c; test -L "$q" </dev/null && { echo SYMLINK-COMPONENT $q; exit 1; }; done; test -e "$p" </dev/null || { echo MISSING $p; exit 1; }; k=$((k + 1)); done < <(printf "%s" "$L"); echo CHECKED $k'
ATIME_SH="$LIST_HEAD"'; date +%s </dev/null; while IFS= read -r p; do stat -c "%X %s %n" "$p" </dev/null || exit 1; done < <(printf "%s" "$L")'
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
{ printf '%s' "$FILES_SHA"; echo "M $M"; echo "wrapper ${W%% *}"; echo "cov2d-ack $ACK"; echo "director-go $GO"; echo "exempt $EXEMPT"; echo "ack-file-sha256 $ACKF_SHA"; } \
    > "$OUT/code.txt" || refuse 3 "code.txt"
if [ "$ACKF_SHA" != none ]; then cp -p "$ACKF" "$OUT/cov2d-ack.txt" || refuse 3 "copy of the ack file"; fi

case "$MODE" in
submit)
  [ -e "$LOG" ] || { : > "$LOG" || refuse 3 "cannot create the submission log"; }
  [ -f "$LOG" ] && [ ! -L "$LOG" ] && [ -w "$LOG" ] || refuse 3 "the submission log is not a writable regular file"
  ! grep -q " $NAME\$" "$LOG" || refuse 3 "$NAME is already in the submission log: one submission per job name"
  squeue_fence() {   # $1: a file suffix (the first snapshot, then the re-check before the submission)
    ssh_live "$HOST" "${RB[*]} \"squeue -h -u josephrb -o '%i|%j|%T'\"" < /dev/null > "$OUT/squeue$1.txt" \
        2> "$OUT/squeue$1.err" || refuse 6 "squeue failed; see squeue$1.err"
    python3 -I -B -c '
import sys
ex = {tuple(x.split(":", 1)) for x in sys.argv[2].split()}
rows = [l for l in open(sys.argv[1]).read().splitlines() if l.strip()]
for l in rows:
    if tuple(l.split("|")[:2]) in ex:
        print("exempt by the cov2d ack:", l, flush=True)
left = [l for l in rows if tuple(l.split("|")[:2]) not in ex]
sys.exit("a job of ours is pending or running: %s" % left[:3] if left else 0)' "$OUT/squeue$1.txt" "$EXEMPT" \
        > "$OUT/squeue-fence$1.txt" 2>&1 || refuse 5 "the fence: $(tail -1 "$OUT/squeue-fence$1.txt")"
  }
  squeue_fence ''
  ssh_live "$HOST" "${RB[*]} \"sacct -X -n -P -u josephrb -S now-14days -o JobID,JobName,State\"" \
      < /dev/null > "$OUT/sacct.txt" 2> "$OUT/sacct.err" || refuse 6 "sacct failed; see sacct.err"
  python3 -I -B -c '
import re, sys
ID, NM = re.compile(r"[0-9]+(_[0-9]+)?"), re.compile(r"[A-Za-z0-9_.-]+")
logged = set()
for l in open(sys.argv[2]).read().splitlines():
    if l.strip():
        f = l.split()
        if len(f) != 3 or not ID.fullmatch(f[0]) or not f[1].isdigit() or not NM.fullmatch(f[2]):
            sys.exit("a submission-log line is not \x27id limit name\x27: %r" % l)
        logged.add((f[0], f[2]))
rows = [l.split("|") for l in open(sys.argv[1]).read().splitlines() if l.strip()]
# every row has three fields; a row whose name starts "eav139_" (padding stripped) must be well-formed; other lanes\x27
# rows may carry any id, name or State ("CANCELLED by 1001", read defratio-r3 MAJOR 1; "other_eav139_notes", U-C token
# read r1). Log lines are "id limit name", split at any whitespace.
own = lambda r: r[1].strip().startswith("eav139_")
odd = [r for r in rows if len(r) != 3 or (own(r) and (not ID.fullmatch(r[0]) or not NM.fullmatch(r[1])))]
if odd:
    sys.exit("sacct rows not JobID|JobName|State: %s" % odd[:3])
bad = [r for r in rows if own(r) and (r[0], r[1]) not in logged]
sys.exit("unlogged eav139_ jobs: %s" % bad[:3] if bad else 0)' "$OUT/sacct.txt" "$LOG" > "$OUT/fence.txt" 2>&1 \
      || refuse 5 "the fence: $(tail -1 "$OUT/fence.txt")"
  echo "fence clear at $(date -u +%T)Z"
  ssh_live "$HOST" 'showquota' < /dev/null > "$OUT/showquota.txt" 2>&1 || refuse 6 "showquota failed"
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
qdec = len(mq[1].split(".")[1]) if "." in mq[1] else 0
quota -= 10 ** -qdec * U[mq[2]]
if quota <= 0:
    sys.exit("the printed quota %r is not above one display unit: STOP and report, no override" % c[2])
dec = len(mu[1].split(".")[1]) if "." in mu[1] else 0
after = used + need + 10 ** -dec * U[mu[2]]
print("pscratch used %.1f%%; after the job (+%d bytes and one display unit): %.1f%%" % (100 * used / quota, need, 100 * after / quota), flush=True)
sys.exit(0 if after <= 0.90 * quota else "after the job %.1f%% > 90%%: STOP and report, no override" % (100 * after / quota))' \
      "$OUT/showquota.txt" "$NEED_BYTES" > "$OUT/quota.txt" 2>&1 || refuse 7 "quota: $(tail -1 "$OUT/quota.txt")"
  echo "$(cat "$OUT/quota.txt")"
  # the inputs: the S1 directory and its twelve dumps (the job root is new, and checked absent below)
  { echo "$S1"; for p in $PLAYLISTS; do echo "$S1/s1_$p.npz"; done; } > "$OUT/canonical-list.txt" || refuse 3 "canonical-list.txt"
  remote_list "canonical check" "$OUT/canonical-list.txt" "$CANON_SH" "$OUT/canonical.txt" "$OUT/canonical.err" \
      || refuse 7 "an input is missing or not canonical; see canonical.txt"
  [ "$(grep -c '' "$OUT/canonical.txt")" -eq 2 ] && [ "$(tail -n 1 "$OUT/canonical.txt")" = "CHECKED $(grep -c '' "$OUT/canonical-list.txt")" ] \
      || refuse 7 "the canonical check did not check every path sent; see canonical.txt"
  for p in $PLAYLISTS; do echo "$S1/s1_$p.npz"; done > "$OUT/atime-list.txt" || refuse 3 "atime-list.txt"
  remote_list "atime listing" "$OUT/atime-list.txt" "$ATIME_SH" "$OUT/atime-received.txt" "$OUT/atime.err" \
      || refuse 6 "the atime listing failed; see atime.err"
  tail -n +2 "$OUT/atime-received.txt" > "$OUT/atime.txt" || refuse 3 "atime.txt"
  python3 -I -B -c '
import sys
lines = open(sys.argv[1]).read().splitlines()
now = int(lines[0]); limit = (int(sys.argv[2]) - int(sys.argv[3])) * 86400
want = set(open(sys.argv[4]).read().split())
seen, near = set(), []
for l in lines[1:]:
    f = l.split(" ", 2)
    if len(f) != 3 or not f[0].isdigit() or not f[1].isdigit():
        sys.exit("an atime line is not \x27atime size path\x27: %r" % l)
    at, size, path = f
    if path in seen:
        sys.exit("the atime listing names %s twice" % path)
    if int(at) > now + 600:              # now is read before the stats: 10 min of slack for a concurrent read
        sys.exit("an atime in the future: %s (%s > %d + 600)" % (path, at, now))
    seen.add(path)
    if now - int(at) >= limit:
        near.append("%s (atime %.1f days old)" % (path, (now - int(at)) / 86400))
if seen != want:
    sys.exit("the atime listing does not name exactly the S1 dumps")
print("purge-age: %d inputs, %d within %s days of the purge window" % (len(seen), len(near), sys.argv[3]), flush=True)
sys.exit("STAGE FIRST (within the purge margin): " + "; ".join(near) if near else 0)' \
      "$OUT/atime.txt" "$PURGE_DAYS" "$PURGE_MARGIN_DAYS" "$OUT/atime-list.txt" > "$OUT/purge-age.txt" 2>&1 \
      || refuse 7 "purge-age: $(tail -1 "$OUT/purge-age.txt")"
  echo "$(cat "$OUT/purge-age.txt")"
  ssh_live "$HOST" "${RB[*]} \"sbatch --test-only\"" < "$R/$B/$NAME.sbatch" > "$OUT/test-only.txt" 2>&1 \
      || refuse 6 "sbatch --test-only refused the job script; see test-only.txt"
  ssh_live "$HOST" "${RB[*]} \"set -eC; test ! -e $ROOT; mkdir -m 700 $ROOT; test ! -L $ROOT; mkdir -m 700 $ROOT/out $ROOT/tmp\"" \
      < /dev/null > "$OUT/deploy.txt" 2>&1 || refuse 6 "the job root failed; see deploy.txt"
  for f in $JOBFILES; do
    ssh_live "$HOST" "${RB[*]} \"set -eC; test -d $ROOT && test ! -L $ROOT; cat > $ROOT/$f\"" \
        < "$R/$B/$f" > "$OUT/put-$f.txt" 2>&1 || refuse 6 "writing $f failed; see put-$f.txt"
  done
  ssh_live "$HOST" "${RB[*]} \"set -e; sha256sum $(for f in $JOBFILES; do printf '%s ' "$ROOT/$f"; done)\"" \
      < /dev/null > "$OUT/remote-sha.txt" 2>&1 || refuse 6 "the remote sha256 failed; see remote-sha.txt"
  python3 -I -B -c '
import sys
want = {sys.argv[3] + "/" + rel: sha for sha, rel in (l.split() for l in sys.argv[1].splitlines() if l.strip())}
got = dict(reversed(l.split("  ", 1)) for l in open(sys.argv[2]).read().splitlines())
sys.exit(0 if got == want else "remote digests differ: %s" % sorted(set(got.items()) ^ set(want.items()))[:4])' \
      "$FILES_SHA" "$OUT/remote-sha.txt" "$ROOT" > "$OUT/remote-sha-check.txt" 2>&1 \
      || refuse 7 "$(tail -1 "$OUT/remote-sha-check.txt")"
  kill -0 "$CAF" 2>/dev/null || refuse 3 "caffeinate (pid $CAF) is no longer running"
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
      "$OUT/iris.txt" "$LIMIT_S" "$R/$B/$NAME.sbatch" > "$OUT/cpu-balance.txt" 2>&1 || refuse 7 "cpu balance: $(tail -1 "$OUT/cpu-balance.txt")"
  echo "$(cat "$OUT/cpu-balance.txt")"
  uc_pair_logged
  squeue_fence -2
  raw=$(ssh_live "$HOST" "${RB[*]} \"sbatch --parsable $ROOT/$NAME.sbatch\"" < /dev/null 2> "$OUT/submit.err") \
      || refuse 6 "the submission failed; see submit.err"
  [[ "$raw" =~ ^([0-9]+)(;[A-Za-z0-9_-]+)?$ ]] || refuse 6 "sbatch returned '$raw' (an unlogged eav139_ job refuses the next fence)"
  jid=${BASH_REMATCH[1]}
  echo "submitted job $jid"
  echo "$jid $LIMIT_S $NAME" >> "$LOG" || refuse 7 "job $jid is submitted but the log append failed: log it before any connect"
  echo "$jid" > "$OUT/jobid.txt"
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
  python3 -I -B -c '
import sys
rows = [l.split("|") for l in open(sys.argv[1]).read().splitlines() if l.strip()]
ok = len(rows) == 1 and len(rows[0]) == 9 and rows[0][0] == sys.argv[2] and rows[0][1] == sys.argv[3] \
    and rows[0][2] == "COMPLETED" and rows[0][3] == "0:0" and rows[0][6] == "debug" and rows[0][7] == "m3246" \
    and rows[0][4].isdigit() and int(rows[0][4]) <= int(sys.argv[4]) and "node=1" in rows[0][5].split(",")
sys.exit(0 if ok else 1)' "$OUT/sacct-job.txt" "$JID" "$NAME" "$LIMIT_S" \
      || refuse 7 "job $JID is not one COMPLETED 0:0 debug m3246 $NAME row within $LIMIT_S s on one node: $(head -3 "$OUT/sacct-job.txt")"
  ssh_live "$HOST" "${RB[*]} \"test -d $ROOT/out && test ! -L $ROOT/out || exit 1; cd $ROOT/out && find . -mindepth 1 -printf '%y %p\\\\n'\"" \
      < /dev/null > "$OUT/out-listing.txt" 2> "$OUT/out-listing.err" || refuse 6 "the out/ listing failed; see out-listing.err"
  [ "$(cat "$OUT/out-listing.txt")" = "f ./defratio.json" ] || refuse 7 "out/ is not exactly defratio.json: $(head -3 "$OUT/out-listing.txt")"
  ssh_live "$HOST" "${RB[*]} \"test -f $ROOT/out/defratio.json && test ! -L $ROOT/out/defratio.json || exit 1; cat $ROOT/out/defratio.json\"" \
      < /dev/null > "$OUT/defratio.unverified.json" 2> "$OUT/defratio.err" || refuse 6 "the JSON could not be read; see defratio.err"
  (cd "$R" && python3 -I -B -c '
import hashlib, json, re, sys
job, js, root, files = open(sys.argv[1]).read(), sys.argv[2], sys.argv[3], sys.argv[4]
want = {rel: sha for sha, rel in (l.split() for l in files.splitlines() if l.strip())}
res = re.findall(r"^RESULT rc=(\d+) ", job, re.M)
if res != ["0"]:
    sys.exit("the job printed no single RESULT rc=0 line: %r" % res)
got = hashlib.sha256(open(js, "rb").read()).hexdigest()
line = re.findall(r"^([0-9a-f]{64})  " + re.escape(root + "/out/defratio.json") + "$", job, re.M)
if line != [got]:
    sys.exit("the fetched JSON is %s, not the job\x27s own sha256 line %r" % (got, line))
ran = dict(reversed(l.split("  ", 1)) for l in re.findall(r"^[0-9a-f]{64}  " + re.escape(root) + r"/[^/\n]+$", job, re.M))
for rel, sha in want.items():
    if ran.get(root + "/" + rel) != sha:
        sys.exit("the job ran %s at %r, not M\x27s %s" % (rel, ran.get(root + "/" + rel), sha))
def no_nan(c):
    raise ValueError("non-finite constant %s" % c)
try:
    d = json.load(open(js), parse_constant=no_nan)
except ValueError as e:
    sys.exit("the JSON does not parse strictly: %s" % e)
import ast
tree = ast.parse(open(sys.argv[5] + "/asc_defratio.py").read())
const = {t.targets[0].id: ast.literal_eval(t.value) for t in tree.body if isinstance(t, ast.Assign)
         and isinstance(t.targets[0], ast.Name) and t.targets[0].id in ("SCHEMA", "PINS", "BASE_PAIRS", "CLASSES", "CELLS", "GATE_DEFS")}
if d.get("schema") != const["SCHEMA"] or d.get("code_sha256") != want["asc_defratio.py"]:
    sys.exit("the JSON is not this script\x27s output (schema %r, code %r)" % (d.get("schema"), d.get("code_sha256")))
pins = {p: v[0] for p, v in const["PINS"].items()}
if {p: v["sha256"] for p, v in d["inputs"].items()} != pins:
    sys.exit("the JSON\x27s input digests are not the pins")
c = d["controls"]
flags = [c.get("K3_pass"), c.get("K5_step0", {}).get("pass"), c.get("K6_pass"), c.get("K7_pass")]
if not all(f is True for f in flags):
    sys.exit("a control is not literally true: K3 K5 K6 K7 = %r" % flags)
import math
def reading(q):
    """A quotient as quotient() writes it: finite S_a >= 0 and S_b >= 0; if S_b > 0, a finite ratio equal to S_a / S_b,
    pct = 100 (ratio - 1) and an error >= 0; if S_b == 0, all three null. An empty cell is a valid output: the readout
    reports it (read defratio-r2 MAJOR 3, r3 MAJOR 2 and MINOR)."""
    fin = lambda x: isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)
    if not isinstance(q, dict) or not all(fin(q.get(k)) and q[k] >= 0 for k in ("S_a", "S_b")):
        return False
    if q["S_b"] > 0:
        if not all(fin(q.get(k)) for k in ("ratio", "pct", "mc_stat_pct")) or q["mc_stat_pct"] < 0:
            return False
        r = q["S_a"] / q["S_b"]
        return abs(q["ratio"] - r) <= 1e-12 * max(1.0, abs(r)) and abs(q["pct"] - 100.0 * (q["ratio"] - 1.0)) <= 1e-9
    return q["S_b"] == 0 and all(k in q and q[k] is None for k in ("ratio", "pct", "mc_stat_pct"))
pairs = ["%s/%s" % ab for ab in const["BASE_PAIRS"]] + ["v1/v2+" + k for k in const["CLASSES"]]
for g in ("pz_lt_20", "pmu_lt_20"):
    for cell in const["CELLS"]:
        got_p = d["ratios"][g][cell]
        if sorted(got_p) != sorted(pairs) or not all(reading(got_p[k]) for k in pairs):
            sys.exit("ratios[%s][%s] lacks a pair or a well-formed reading" % (g, cell))
for cell in const["CELLS"]:
    gq = d["gate"][cell]
    if sorted(gq) != sorted(const["GATE_DEFS"]) or not all(reading(gq[k]) for k in gq):
        sys.exit("gate[%s] lacks a definition or a well-formed reading" % cell)
print("fetched: JSON %s, the job\x27s own line; code and inputs are M\x27s and the pins; controls K3 K5 K6 K7 true; every ratio present" % got)' \
      "$OUT/job.out" "$OUT/defratio.unverified.json" "$ROOT" "$FILES_SHA" "$R/$B") > "$OUT/verify.txt" 2>&1 \
      || refuse 7 "verify: $(tail -1 "$OUT/verify.txt")"
  mv -n "$OUT/defratio.unverified.json" "$OUT/defratio.json" && [ ! -e "$OUT/defratio.unverified.json" ] \
      || refuse 7 "the verified JSON could not be renamed"
  echo "$(cat "$OUT/verify.txt")"
  ;;
esac
date -u +%FT%TZ > "$OUT/end_utc.txt"
echo "$NAME $MODE OK: $(cat "$OUT/start_utc.txt") to $(cat "$OUT/end_utc.txt")"
