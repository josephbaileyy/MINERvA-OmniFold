#!/bin/bash
# cov2d_status.sh: a STATUS-ONLY connect (guard rev 11, director 2026-12-09). It runs one fixed list of read-only scheduler
# queries on a saul login node and writes their output to a new local directory. It reads no file on NERSC, touches no
# CFS and submits nothing. It is the "expected start + 10 min" check after every submit.
#
# Usage: cov2d_status.sh TOKEN OUTDIR JOBIDS [--qos]
#   TOKEN   a HELD rev 11 window whose block has reserve=cpu=0 gpu=0 pscratch=0 cfs=0 (a status-only window), issued
#           under the director's status GO
#   OUTDIR  absolute path of a directory that must not exist yet; it is created and holds status.txt
#   JOBIDS  1 to 20 job ids, comma separated (digits only): the ids sacct is asked about
#   --qos   also run `sacctmgr -P show qos` (read-only)
# The remote side runs exactly, in order: sacct -X -P -j JOBIDS (one field list), squeue --me, squeue --start --me, and
# with --qos sacctmgr -P show qos. Each is followed by its exit status.
# Exit: 0 iff the connect and every query exit 0 and the output has the expected sections; 2 = refused before the
# connect (arguments, token, OUTDIR); 3 = the connect or a query failed (OUTDIR kept, for the record).
# Test mode: COV2D_TEST=1 with COV2D_TEST_HOME (in place of ~) and COV2D_TEST_REMOTE (a script run by bash in place of
# the ssh, with the same stdin and arguments).
set -u
export LC_ALL=C
die() { echo "STATUS REFUSED: $*"; exit 2; }
[ $# -eq 3 ] || [ $# -eq 4 ] || die "usage: cov2d_status.sh TOKEN OUTDIR JOBIDS [--qos]"
TOKEN=$1; OUTDIR=$2; IDS=$3; QOS=0
if [ $# -eq 4 ]; then [ "$4" = --qos ] || die "the 4th argument must be --qos"; QOS=1; fi
[[ $TOKEN =~ ^ACK-COV2D-[A-Z0-9-]+$ ]] || die "token '$TOKEN' malformed"
[[ $IDS =~ ^[0-9]{1,12}(,[0-9]{1,12}){0,19}$ ]] || die "job ids '$IDS' malformed (1 to 20 comma-separated ids)"
TEST=${COV2D_TEST:-0}
if [ "$TEST" = 1 ]; then
  HOMED=${COV2D_TEST_HOME:?}; REMOTE=${COV2D_TEST_REMOTE:?}; WALL=${COV2D_TEST_WALL:-120}
else
  { [ -n "${COV2D_TEST_HOME:-}" ] || [ -n "${COV2D_TEST_REMOTE:-}" ] || [ -n "${COV2D_TEST_WALL:-}" ]; } && die "test variables set without COV2D_TEST=1"
  HOMED=$HOME; WALL=120
fi
[[ $WALL =~ ^[0-9]+$ ]] || die "wall '$WALL' malformed"
LOCK=$HOMED/.cov2d/window.lock
[ -f "$LOCK" ] && [ ! -L "$LOCK" ] || die "no window lock"
# The token's block: HELD (token=TOKEN exactly) and a zero reserve, on the block's own lines
blk=$(awk -v t="token=$TOKEN" 'BEGIN { RS = "" } { n = split($0, l, "\n"); if (l[1] == t) { print; c++ } } END { exit c != 1 }' "$LOCK") \
  || die "token $TOKEN is not exactly one HELD block in $LOCK"
[ "$(printf '%s\n' "$blk" | /usr/bin/grep -cx 'reserve=cpu=0 gpu=0 pscratch=0 cfs=0')" = 1 ] \
  || die "token $TOKEN is not a status-only window (its reserve is not all zero)"
case $OUTDIR in /*) ;; *) die "OUTDIR '$OUTDIR' is not absolute" ;; esac
[[ $OUTDIR =~ ^[A-Za-z0-9._/@+-]+$ ]] || die "OUTDIR '$OUTDIR' has characters outside [A-Za-z0-9._/@+-]"
case "/$OUTDIR/" in */./*|*/../*) die "OUTDIR '$OUTDIR' has a . or .. component" ;; esac
[ -e "$OUTDIR" ] || [ -L "$OUTDIR" ] && die "OUTDIR $OUTDIR exists"
mkdir "$OUTDIR" || die "cannot create $OUTDIR"
OUT=$OUTDIR/status.txt
set -o noclobber
: > "$OUT" || die "cannot create $OUT"
REMOTE_SCRIPT='set -u
echo "status host=$(hostname) utc=$(date -u +%FT%TZ) ids=$1 qos=$2"
echo "== sacct"; sacct -X -P -j "$1" -o JobID,JobName,Partition,QOS,State,ExitCode,Submit,Start,End,Elapsed,Timelimit,Reason 2>&1; echo "== rc $?"
echo "== squeue --me"; squeue --me -o "%i|%j|%P|%q|%T|%r|%S|%M|%l" 2>&1; echo "== rc $?"
echo "== squeue --start --me"; squeue --start --me -o "%i|%j|%T|%r|%S" 2>&1; echo "== rc $?"
if [ "$2" = 1 ]; then echo "== sacctmgr show qos"; sacctmgr -P show qos 2>&1; echo "== rc $?"; fi
echo "== end"'
echo "local start $(date -u +%FT%TZ) token=$TOKEN ids=$IDS qos=$QOS" >> "$OUT"
if [ "$TEST" = 1 ]; then
  bash "$REMOTE" "$IDS" "$QOS" <<< "$REMOTE_SCRIPT" >> "$OUT" 2>&1 &
else
  /usr/bin/ssh -o ControlPath=none -o BatchMode=yes -o ConnectTimeout=20 -o ServerAliveInterval=10 \
    -o ServerAliveCountMax=3 saul.nersc.gov bash -s "$IDS" "$QOS" <<< "$REMOTE_SCRIPT" >> "$OUT" 2>&1 &
fi
pid=$!
( sleep "$WALL" & sp=$!; trap 'kill $sp 2>/dev/null; exit 0' TERM
  wait $sp; kill -0 "$pid" 2>/dev/null && { echo "LOCAL WALL: killed the connect after $WALL s" >> "$OUT"; kill "$pid"; } ) >/dev/null 2>&1 &
wd=$!
wait "$pid"; rc=$?
kill "$wd" 2>/dev/null; wait "$wd" 2>/dev/null
echo "connect rc $rc; local end $(date -u +%FT%TZ)" >> "$OUT"
cat "$OUT"
# rc gates: the connect, one header, each query's section with rc 0, the end marker, no local wall
want="sacct|squeue --me|squeue --start --me"; [ "$QOS" = 1 ] && want="$want|sacctmgr show qos"
ok=1
[ "$rc" = 0 ] || ok=0
[ "$(/usr/bin/grep -c '^status host=[^ ]* utc=[0-9TZ:-]* ids='"$IDS"' qos='"$QOS"'$' "$OUT")" = 1 ] || ok=0
/usr/bin/grep -q '^LOCAL WALL' "$OUT" && ok=0
[ "$(/usr/bin/grep -cx '== end' "$OUT")" = 1 ] || ok=0
secs=$(/usr/bin/grep -E '^== (sacct|squeue --me|squeue --start --me|sacctmgr show qos)$' "$OUT" | sed 's/^== //' | paste -sd'|' -)
[ "$secs" = "$want" ] || ok=0
[ "$(/usr/bin/grep -c '^== rc ' "$OUT")" = "$(printf '%s\n' "$want" | tr '|' '\n' | /usr/bin/grep -c .)" ] || ok=0
/usr/bin/grep '^== rc ' "$OUT" | /usr/bin/grep -qvx '== rc 0' && ok=0
if [ "$ok" = 1 ]; then echo "STATUS OK: $OUT"; exit 0; fi
echo "STATUS FAILED (connect rc $rc): $OUT"; exit 3
