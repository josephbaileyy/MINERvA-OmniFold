#!/bin/bash
# cov2d_census.sh: the fleet cov2d lane's READ-ONLY route-A census of josephrb's jobs (director GO needed per run;
# plan ~/director-tools/hub/nersc-lane-move-plan-20261214.md b.2). Ported to Linux from the committed status tool
# docs/orchestration/state/2d-closeout/cov2d-condb-guard-20261128/status/cov2d_status.sh (fe885dbd). It needs no window:
# it runs BEFORE any fleet window and refuses if a fleet window lock exists.
#
# Usage: cov2d_census.sh OUTDIR
#   OUTDIR  absolute path of a directory that must not exist yet; it is created and holds census.txt
# The remote side (saul.nersc.gov login node) runs exactly, in order: a header line (hostname, NERSC `date -u`, id -un),
#   squeue -u josephrb -r (array tasks expanded, WITH its header line), sacct -u josephrb -X -P -S 2026-12-12T00:00:00
#   -E now (one field list), each followed by its exit status, then an end marker. It reads no file, touches no CFS,
#   submits and cancels nothing.
# Exit: 0 = census read OK AND no live job (squeue has zero job rows; every sacct row is in a terminal state);
#       4 = census read OK but at least one live / unknown-state job (listed; unknown counts as live: fail closed);
#       3 = the read failed (ssh rc != 0, empty output, missing/duplicated header or section, a query rc != 0, a squeue or
#           sacct header line not exactly the expected one, a malformed sacct row, local wall hit): NEVER read as "no jobs";
#       2 = refused before the connect.
# Test mode: COV2D_TEST=1 with COV2D_TEST_HOME (in place of ~) and COV2D_TEST_REMOTE (a script run by bash in place of the
# ssh, with the same stdin and arguments); COV2D_TEST_WALL optional.
set -u
export LC_ALL=C
die() { echo "CENSUS REFUSED: $*"; exit 2; }
[ $# -eq 1 ] || die "usage: cov2d_census.sh OUTDIR"
OUTDIR=$1
TEST=${COV2D_TEST:-0}
if [ "$TEST" = 1 ]; then
  HOMED=${COV2D_TEST_HOME:?}; REMOTE=${COV2D_TEST_REMOTE:?}; WALL=${COV2D_TEST_WALL:-120}
else
  { [ -n "${COV2D_TEST_HOME:-}" ] || [ -n "${COV2D_TEST_REMOTE:-}" ] || [ -n "${COV2D_TEST_WALL:-}" ]; } && die "test variables set without COV2D_TEST=1"
  [ "$TEST" = 0 ] || die "COV2D_TEST must be 0 or 1"
  HOMED=$HOME; WALL=120
fi
[[ $WALL =~ ^[0-9]+$ ]] || die "wall '$WALL' malformed"
LOCK=$HOMED/.cov2d/window.lock
{ [ -e "$LOCK" ] || [ -L "$LOCK" ]; } && die "a window lock exists ($LOCK): the census runs only with no window"
case $OUTDIR in /*) ;; *) die "OUTDIR '$OUTDIR' is not absolute" ;; esac
[[ $OUTDIR =~ ^[A-Za-z0-9._/@+-]+$ ]] || die "OUTDIR '$OUTDIR' has characters outside [A-Za-z0-9._/@+-]"
case "/$OUTDIR/" in */./*|*/../*) die "OUTDIR '$OUTDIR' has a . or .. component" ;; esac
{ [ -e "$OUTDIR" ] || [ -L "$OUTDIR" ]; } && die "OUTDIR $OUTDIR exists"
mkdir "$OUTDIR" || die "cannot create $OUTDIR"
OUT=$OUTDIR/census.txt
set -o noclobber
: > "$OUT" || die "cannot create $OUT"
REMOTE_SCRIPT='set -u
echo "census host=$(hostname) nersc_utc=$(date -u +%FT%TZ) user=$(id -un)"
echo "== squeue"; squeue -u josephrb -r -o "%i|%j|%P|%q|%T|%r|%S|%M|%l" 2>&1; echo "== rc $?"
echo "== sacct"; sacct -u josephrb -X -P -S 2026-12-12T00:00:00 -E now -o JobID,JobName,Partition,QOS,State,ExitCode,Submit,Start,End,Elapsed 2>&1; echo "== rc $?"
echo "== end"'
echo "local start $(date -u +%FT%TZ) host=$(hostname) test=$TEST" >> "$OUT"
if [ "$TEST" = 1 ]; then
  bash "$REMOTE" <<< "$REMOTE_SCRIPT" >> "$OUT" 2>&1 &
else
  /usr/bin/ssh -o ControlPath=none -o BatchMode=yes -o ConnectTimeout=20 -o ServerAliveInterval=10 \
    -o ServerAliveCountMax=3 saul.nersc.gov bash -s <<< "$REMOTE_SCRIPT" >> "$OUT" 2>&1 &
fi
pid=$!
( sleep "$WALL" & sp=$!; trap 'kill $sp 2>/dev/null; exit 0' TERM
  wait $sp; kill -0 "$pid" 2>/dev/null && { echo "LOCAL WALL: killed the connect after $WALL s" >> "$OUT"; kill "$pid"; } ) >/dev/null 2>&1 &
wd=$!
wait "$pid"; rc=$?
kill "$wd" 2>/dev/null; wait "$wd" 2>/dev/null
echo "connect rc $rc; local end $(date -u +%FT%TZ)" >> "$OUT"
cat "$OUT"
fail() { echo "CENSUS FAILED (connect rc $rc): $*: $OUT"; exit 3; }
# --- read gates (each failure = exit 3, never "no jobs")
[ "$rc" = 0 ] || fail "connect rc $rc"
/usr/bin/grep -q '^LOCAL WALL' "$OUT" && fail "local wall"
[ "$(/usr/bin/grep -c '^census host=[^ ][^ ]* nersc_utc=20[0-9][0-9]-[0-9][0-9]-[0-9][0-9]T[0-9][0-9]:[0-9][0-9]:[0-9][0-9]Z user=josephrb$' "$OUT")" = 1 ] \
  || fail "census header line missing, duplicated or malformed (needs user=josephrb and NERSC date -u)"
[ "$(/usr/bin/grep -c '^census ' "$OUT")" = 1 ] || fail "more than one census line"
secs=$(/usr/bin/grep -E '^== ' "$OUT" | paste -sd'|' -)
[[ $secs =~ ^==\ squeue\|==\ rc\ [0-9]+\|==\ sacct\|==\ rc\ [0-9]+\|==\ end$ ]] || fail "sections not exactly squeue,rc,sacct,rc,end (got '$secs')"
/usr/bin/grep '^== rc ' "$OUT" | /usr/bin/grep -qvx '== rc 0' && fail "a query exited non-zero"
# section bodies
sq=$(awk '/^== squeue$/{f=1;next} /^== rc /{if(f){exit}} f' "$OUT")
sa=$(awk '/^== sacct$/{f=1;next} /^== rc /{if(f){exit}} f' "$OUT")
SQ_HDR='JOBID|NAME|PARTITION|QOS|STATE|REASON|START_TIME|TIME|TIME_LIMIT'
SA_HDR='JobID|JobName|Partition|QOS|State|ExitCode|Submit|Start|End|Elapsed'
[ -n "$sq" ] || fail "squeue section empty (no header line)"
[ -n "$sa" ] || fail "sacct section empty (no header line)"
[ "$(printf '%s\n' "$sq" | head -n 1)" = "$SQ_HDR" ] || fail "squeue header line is not exactly '$SQ_HDR'"
[ "$(printf '%s\n' "$sa" | head -n 1)" = "$SA_HDR" ] || fail "sacct header line is not exactly '$SA_HDR'"
sq_rows=$(printf '%s\n' "$sq" | tail -n +2)
sa_rows=$(printf '%s\n' "$sa" | tail -n +2)
# every sacct row: exactly 10 fields, a job id first
if [ -n "$sa_rows" ]; then
  bad=$(printf '%s\n' "$sa_rows" | awk -F'|' 'NF != 10 || $1 !~ /^[0-9]+(_[0-9]+|_\[[0-9,%-]+\])?(\+[0-9]+)?$/' | head -n 3)
  [ -z "$bad" ] || fail "malformed sacct row(s): $bad"
fi
# --- census ruling
n_sq=0; [ -n "$sq_rows" ] && n_sq=$(printf '%s\n' "$sq_rows" | /usr/bin/grep -c '')
n_sa=0; [ -n "$sa_rows" ] && n_sa=$(printf '%s\n' "$sa_rows" | /usr/bin/grep -c '')
TERMINAL='^(COMPLETED|FAILED|CANCELLED|TIMEOUT|OUT_OF_MEMORY|NODE_FAIL|PREEMPTED|BOOT_FAIL|DEADLINE|REVOKED)( by [0-9]+)?$'
live_sa=""
[ -n "$sa_rows" ] && live_sa=$(printf '%s\n' "$sa_rows" | awk -F'|' -v re="$TERMINAL" '$5 !~ re')
n_live_sa=0; [ -n "$live_sa" ] && n_live_sa=$(printf '%s\n' "$live_sa" | /usr/bin/grep -c '')
echo "CENSUS COUNTS: squeue_rows=$n_sq sacct_rows=$n_sa sacct_nonterminal=$n_live_sa"
if [ "$n_sq" = 0 ] && [ "$n_live_sa" = 0 ]; then
  echo "CENSUS EMPTY: no live job of josephrb (squeue 0 rows; all $n_sa sacct rows since 2026-12-12 terminal): $OUT"; exit 0
fi
echo "CENSUS LIVE JOBS:"
[ -n "$sq_rows" ] && printf 'squeue: %s\n' "$sq_rows"
[ -n "$live_sa" ] && printf 'sacct-nonterminal: %s\n' "$live_sa"
echo "CENSUS NOT EMPTY: $OUT"; exit 4
