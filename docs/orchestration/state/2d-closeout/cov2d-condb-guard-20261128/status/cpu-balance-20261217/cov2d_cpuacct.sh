#!/bin/bash
# cov2d_cpuacct.sh: a STATUS-CLASS, read-only CPU accounting connect (cov2d 2026-12-17, for the director's 18T02:00Z
# m3246 CPU balance question; modelled on status/cov2d_status.sh rev 11). It runs ONE ssh to a saul login node with two
# read-only queries, sacct and iris. It reads no file on NERSC, writes nothing there, touches no CFS, submits nothing.
#
# Usage: cov2d_cpuacct.sh TOKEN OUTDIR START_UTC
#   TOKEN      a HELD rev 11 window whose block has reserve=cpu=0 gpu=0 pscratch=0 cfs=0 (status-only), under the GO
#   OUTDIR     absolute path of a directory that must not exist yet; it is created and holds cpuacct.txt
#   START_UTC  YYYY-MM-DDTHH:MM:SSZ, the sacct window start (converted on the login node to its local time for -S)
# Remote, in order:
#   1. sacct -X -n -P -a -A m3246 -S <start local> -E now -o User,JobID,JobName,QOS,Start,End,ElapsedRaw,NNodes,State
#      piped into awk ON THE LOGIN NODE: rows whose User is josephrb are printed whole (prefix OURS|) with their
#      node-h = ElapsedRaw*NNodes/3600; every other user's row is only ADDED to an aggregate (jobs, node-h, distinct-user
#      count, per-QOS node-h). No other username or job name ever leaves the login node. Malformed lines: count only.
#   2. iris piped into awk ON THE LOGIN NODE: header lines (first 5 lines that contain "Project" or no digit) and the
#      rows whose first field is m3246, m3246_g or m5425, plus a SIDE line per 5-field row with the remainders of the
#      two column pairs (c3-c2 and c5-c4) side by side; the header says which pair is user and which is project. Any
#      other iris line: count only.
# Local gate (fail closed): every line of cpuacct.txt must match the allowlist below, else CPUACCT FAILED rc 4 and the
# output must NOT be committed (report counts only).
# Exit: 0 iff the connect and both queries exit 0, sections and end marker present, no wall, allowlist clean;
# 2 = refused before the connect; 3 = connect or query failed; 4 = allowlist violation.
# Test mode: COV2D_TEST=1 with COV2D_TEST_HOME and COV2D_TEST_REMOTE (a script run by bash in place of the ssh).
set -u
export LC_ALL=C
die() { echo "CPUACCT REFUSED: $*"; exit 2; }
[ $# -eq 3 ] || die "usage: cov2d_cpuacct.sh TOKEN OUTDIR START_UTC"
TOKEN=$1; OUTDIR=$2; START=$3
[[ $TOKEN =~ ^ACK-COV2D-[A-Z0-9-]+$ ]] || die "token '$TOKEN' malformed"
[[ $START =~ ^20[0-9]{2}-[01][0-9]-[0-3][0-9]T[0-2][0-9]:[0-5][0-9]:[0-5][0-9]Z$ ]] || die "START_UTC '$START' malformed"
TEST=${COV2D_TEST:-0}
if [ "$TEST" = 1 ]; then
  HOMED=${COV2D_TEST_HOME:?}; REMOTE=${COV2D_TEST_REMOTE:?}; WALL=${COV2D_TEST_WALL:-120}
else
  { [ -n "${COV2D_TEST_HOME:-}" ] || [ -n "${COV2D_TEST_REMOTE:-}" ] || [ -n "${COV2D_TEST_WALL:-}" ]; } && die "test variables set without COV2D_TEST=1"
  HOMED=$HOME; WALL=180
fi
[[ $WALL =~ ^[0-9]+$ ]] || die "wall '$WALL' malformed"
LOCK=$HOMED/.cov2d/window.lock
[ -f "$LOCK" ] && [ ! -L "$LOCK" ] || die "no window lock"
blk=$(awk -v t="token=$TOKEN" 'BEGIN { RS = "" } { n = split($0, l, "\n"); if (l[1] == t) { print; c++ } } END { exit c != 1 }' "$LOCK") \
  || die "token $TOKEN is not exactly one HELD block in $LOCK"
[ "$(printf '%s\n' "$blk" | /usr/bin/grep -cx 'reserve=cpu=0 gpu=0 pscratch=0 cfs=0')" = 1 ] \
  || die "token $TOKEN is not a status-only window (its reserve is not all zero)"
case $OUTDIR in /*) ;; *) die "OUTDIR '$OUTDIR' is not absolute" ;; esac
[[ $OUTDIR =~ ^[A-Za-z0-9._/@+-]+$ ]] || die "OUTDIR '$OUTDIR' has characters outside [A-Za-z0-9._/@+-]"
case "/$OUTDIR/" in */./*|*/../*) die "OUTDIR '$OUTDIR' has a . or .. component" ;; esac
[ -e "$OUTDIR" ] || [ -L "$OUTDIR" ] && die "OUTDIR $OUTDIR exists"
mkdir "$OUTDIR" || die "cannot create $OUTDIR"
OUT=$OUTDIR/cpuacct.txt
set -o noclobber
: > "$OUT" || die "cannot create $OUT"
REMOTE_SCRIPT='set -u
echo "cpuacct host=$(hostname) utc=$(date -u +%FT%TZ) start_utc=$1"
s=$(date -d "$1" +%s) && SL=$(date -d "@$s" +%FT%T) || { echo "== start parse failed"; echo "== end"; exit 9; }
echo "start_local=$SL tz=$(date +%Z)"
echo "== sacct m3246"
sacct -X -n -P -a -A m3246 -S "$SL" -E now -o User,JobID,JobName,QOS,Start,End,ElapsedRaw,NNodes,State 2>&1 | awk -F"|" -v me=josephrb "
  NF != 9 || \$7 !~ /^[0-9]+\$/ || \$8 !~ /^[0-9]+\$/ { bad++; next }
  { nh = \$7 * \$8 / 3600 }
  \$1 == me { printf \"OURS|%s|nodeh=%.4f\n\", \$0, nh; our += nh; nour++; oq[\$4] += nh; next }
  { oth += nh; noth++; u[\$1] = 1; xq[\$4] += nh }
  END { n = 0; for (k in u) n++
        printf \"SUM|josephrb|jobs=%d|nodeh=%.4f\n\", nour, our
        printf \"SUM|others|users=%d|jobs=%d|nodeh=%.4f\n\", n, noth, oth
        for (q in oq) printf \"SUMQ|josephrb|qos=%s|nodeh=%.4f\n\", q, oq[q]
        for (q in xq) printf \"SUMQ|others|qos=%s|nodeh=%.4f\n\", q, xq[q]
        printf \"BAD|sacct|lines=%d\n\", bad }"
echo "== rc ${PIPESTATUS[0]} awk ${PIPESTATUS[1]}"
echo "== iris"
iris 2>&1 | awk "
  \$1 ~ /^(m3246|m3246_g|m5425)\$/ { print \"ROW|\" \$0
      if (NF == 5) printf \"SIDE|%s|c2c3 used=%s alloc=%s rem=%.1f|c4c5 used=%s alloc=%s rem=%.1f\n\", \$1, \$2, \$3, \$3 - \$2, \$4, \$5, \$5 - \$4
      seen[\$1] = 1; next }
  NR <= 5 && (\$0 ~ /Project/ || \$0 !~ /[0-9]/) && \$0 !~ /@/ { print \"HDR|\" \$0; next }
  { other++ }
  END { printf \"LISTED|m3246=%d|m3246_g=%d|m5425=%d\n\", (\"m3246\" in seen), (\"m3246_g\" in seen), (\"m5425\" in seen)
        printf \"BAD|iris|other_lines=%d\n\", other }"
echo "== rc ${PIPESTATUS[0]} awk ${PIPESTATUS[1]}"
echo "== end"'
echo "local start $(date -u +%FT%TZ) token=$TOKEN start_utc=$START" >> "$OUT"
if [ "$TEST" = 1 ]; then
  bash "$REMOTE" "$START" <<< "$REMOTE_SCRIPT" >> "$OUT" 2>&1 &
else
  /usr/bin/ssh -o ControlPath=none -o BatchMode=yes -o ConnectTimeout=20 -o ServerAliveInterval=10 \
    -o ServerAliveCountMax=3 saul.nersc.gov bash -s "$START" <<< "$REMOTE_SCRIPT" >> "$OUT" 2>&1 &
fi
pid=$!
( sleep "$WALL" & sp=$!; trap 'kill $sp 2>/dev/null; exit 0' TERM
  wait $sp; kill -0 "$pid" 2>/dev/null && { echo "LOCAL WALL: killed the connect after $WALL s" >> "$OUT"; kill "$pid"; } ) >/dev/null 2>&1 &
wd=$!
wait "$pid"; rc=$?
kill "$wd" 2>/dev/null; wait "$wd" 2>/dev/null
echo "connect rc $rc; local end $(date -u +%FT%TZ)" >> "$OUT"
# Allowlist gate first (fail closed): no line outside these forms; nothing is printed if it fails.
ALLOW='^(local start [0-9TZ:-]+ token=ACK-COV2D-[A-Z0-9-]+ start_utc=[0-9TZ:-]+|cpuacct host=[A-Za-z0-9.-]+ utc=[0-9TZ:-]+ start_utc=[0-9TZ:-]+|start_local=[0-9T:-]+ tz=[A-Z]+|== (sacct m3246|iris|end|start parse failed)|== rc [0-9]+ awk [0-9]+|OURS\|josephrb\|[^|]*\|[^|]*\|[^|]*\|[^|]*\|[^|]*\|[0-9]+\|[0-9]+\|[^|]*\|nodeh=[0-9.]+|SUM\|josephrb\|jobs=[0-9]+\|nodeh=[0-9.]+|SUM\|others\|users=[0-9]+\|jobs=[0-9]+\|nodeh=[0-9.]+|SUMQ\|(josephrb|others)\|qos=[A-Za-z0-9_]*\|nodeh=[0-9.]+|BAD\|sacct\|lines=[0-9]+|BAD\|iris\|other_lines=[0-9]+|HDR\|[^@]*|ROW\|m3246(_g)? .*|ROW\|m5425 .*|SIDE\|(m3246|m3246_g|m5425)\|c2c3 used=[^|]* alloc=[^|]* rem=-?[0-9.]+\|c4c5 used=[^|]* alloc=[^|]* rem=-?[0-9.]+|LISTED\|m3246=[01]\|m3246_g=[01]\|m5425=[01]|connect rc [0-9]+; local end [0-9TZ:-]+|LOCAL WALL: killed the connect after [0-9]+ s)$'
nbad=$(/usr/bin/grep -cvE "$ALLOW" "$OUT")
if [ "$nbad" != 0 ]; then echo "CPUACCT FAILED (allowlist): $nbad line(s) outside the allowlist in $OUT; DO NOT COMMIT; counts only"; exit 4; fi
ok=1
[ "$rc" = 0 ] || ok=0
[ "$(/usr/bin/grep -c '^cpuacct host=' "$OUT")" = 1 ] || ok=0
/usr/bin/grep -q '^LOCAL WALL' "$OUT" && ok=0
[ "$(/usr/bin/grep -cx '== end' "$OUT")" = 1 ] || ok=0
[ "$(/usr/bin/grep -E '^== (sacct m3246|iris)$' "$OUT" | paste -sd'|' -)" = "== sacct m3246|== iris" ] || ok=0
[ "$(/usr/bin/grep -cx '== rc 0 awk 0' "$OUT")" = 2 ] || ok=0
[ "$(/usr/bin/grep -c '^SUM|' "$OUT")" = 2 ] || ok=0
[ "$(/usr/bin/grep -c '^LISTED|m3246=1|m3246_g=1|m5425=[01]$' "$OUT")" = 1 ] || ok=0   # iris must list both m3246 rows
if [ "$ok" = 1 ]; then echo "CPUACCT OK: $OUT ($(wc -l < "$OUT") lines; not printed: commit unread first)"; exit 0; fi
echo "CPUACCT FAILED (connect rc $rc): $OUT (not printed)"; exit 3
