#!/bin/bash
# ENSEMBLE staging: three attached connects, in order, each stopping the sequence on a nonzero exit:
#   A  dtn01.nersc.gov  stage_bank_dtn.py      the 701 bank files, CFS set 3 -> $S/bank        (local wall 5700 s)
#   B  saul.nersc.gov   stage_tape_login.py    49 tape members + the flux text -> $S/...     (local wall 5700 s)
#   C  saul.nersc.gov   stage_receipt_login.py the receipt over the 751 staged files          (local wall 3900 s)
# Each script goes on stdin to the remote python; nothing else is sent. A rerun of the same launcher resumes (finals
# that re-hash to the table are skipped; nothing is replaced or deleted). Runs only on the director's GO for THIS
# file's sha, inside cov2d's held window.
# usage: connect_ensemble_stage.sh <sha256 of this file named in the GO> <cov2d window token> [--check-only]
# OUT=/Users/josephbailey/lr-data/ensemble-stage/run-<UTC>/ gets, per step X in a b c: X.out (stdout), X.err,
# X-rc.txt; and script-sha256.txt, launcher-sha256.txt, remote-commands.txt, window.txt, utc.txt.
# The OUT is committed before it is read.
set -u
set -o noclobber
HERE=$(cd "$(dirname "$0")" && pwd -P) || { echo "REFUSED: script dir"; exit 2; }
SELF=$HERE/$(basename "$0")
# --- environment-bound constants (the test rewrites only this block)
SSH=/usr/bin/ssh
PMSET=pmset
LOCK=/Users/josephbailey/.cov2d/window.lock
CERT=/Users/josephbailey/.ssh/nersc-cert.pub
OUTROOT=/Users/josephbailey/lr-data/ensemble-stage
CAFF="caffeinate -is"
HOST_A=dtn01.nersc.gov
HOST_L=saul.nersc.gov
# --- end of the block
SA=$HERE/stage_bank_dtn.py
SB=$HERE/stage_tape_login.py
SC=$HERE/stage_receipt_login.py
SA_SHA=cc57c1bc7613ea9e88879add0dfadb2e283770a8ea32dee0df6dd2072810285f
SB_SHA=b7d47cb8378147cca5b9dd2869524811dced45e0d66a0bc63de677ae4805e2aa
SC_SHA=bdd3d1ccd64236a9b3e7d9b2fd724e33e1d4355c83f5241b760361ef9fcd3f2f
PY_L=/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3
RCMD_A='exec timeout -k 10 5400 env -i PATH=/usr/bin:/bin LC_ALL=C nice -n 19 /usr/bin/python3 -I -B -S -'
RCMD_B="exec timeout -k 10 5400 nice -n 19 $PY_L -I -B -S -"
RCMD_C="exec timeout -k 10 3600 env -i PATH=/usr/bin:/bin LC_ALL=C nice -n 19 $PY_L -I -B -S -"
[ "$#" -eq 2 ] || { [ "$#" -eq 3 ] && [ "$3" = --check-only ]; } || { echo "REFUSED: usage: <sha> <token> [--check-only]"; exit 2; }
GOSHA=$1; TOKEN=$2; FLAG=${3:-}
[[ "$GOSHA" =~ ^[0-9a-f]{64}$ ]] || { echo "REFUSED: the GO sha is not 64 hex"; exit 2; }
[[ "$TOKEN" =~ ^ACK-COV2D-[A-Z0-9-]+$ ]] || { echo "REFUSED: the token is not a cov2d ack token"; exit 2; }
l=$(shasum -a 256 "$SELF") || { echo "REFUSED: cannot hash the launcher"; exit 3; }
[ "${l%% *}" = "$GOSHA" ] || { echo "REFUSED: the launcher is ${l%% *}, not the GO's $GOSHA"; exit 3; }
for p in "$SA:$SA_SHA" "$SB:$SB_SHA" "$SC:$SC_SHA"; do
  f=${p%%:*}; want=${p##*:}
  s=$(shasum -a 256 "$f") || { echo "REFUSED: cannot hash $f"; exit 3; }
  [ "${s%% *}" = "$want" ] || { echo "REFUSED: $f is ${s%% *}, not the pinned $want"; exit 3; }
done
[ -x "$SSH" ] || { echo "REFUSED: no $SSH"; exit 3; }
batt=$("$PMSET" -g batt) || { echo "REFUSED: pmset failed"; exit 3; }
case "$batt" in "Now drawing from 'AC Power'"*) ;; *) echo "REFUSED: not on AC power"; exit 3 ;; esac
[ -f "$LOCK" ] && /usr/bin/grep -qx "token=$TOKEN" "$LOCK" || { echo "REFUSED: no held cov2d window with token $TOKEN"; exit 3; }
certleft() {
  local end
  end=$(TZ=UTC ssh-keygen -L -f "$CERT" 2>/dev/null | sed -n 's/^ *Valid: from [^ ]* to \([0-9T:-]*\)$/\1/p')
  [[ "$end" =~ ^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}$ ]] || { echo -1; return; }
  echo $(( $(TZ=UTC date -j -f %Y-%m-%dT%H:%M:%S "$end" +%s) - $(date -u +%s) ))
}
left=$(certleft)
[ "$left" -ge 15600 ] || { echo "REFUSED: the NERSC cert has $left s left, under 15600 (the three walls plus margin)"; exit 4; }
echo "gates passed: launcher $GOSHA, scripts $SA_SHA $SB_SHA $SC_SHA, token $TOKEN, AC, cert ${left}s"
[ "$FLAG" = --check-only ] && { echo "check-only: no connect made"; exit 0; }
TS=$(date -u +%Y%m%dT%H%M%SZ); OUT=$OUTROOT/run-$TS
mkdir -p "$OUTROOT" && mkdir "$OUT" || { echo "REFUSED: could not create $OUT"; exit 3; }
echo "OUT=$OUT"
printf 'A %s %s\nB %s %s\nC %s %s\n' "$HOST_A" "$RCMD_A" "$HOST_L" "$RCMD_B" "$HOST_L" "$RCMD_C" > "$OUT/remote-commands.txt"
shasum -a 256 "$SA" "$SB" "$SC" > "$OUT/script-sha256.txt"
printf '%s\n' "$l" > "$OUT/launcher-sha256.txt"
echo "token $TOKEN" > "$OUT/window.txt"
echo "start $(date -u +%FT%TZ)" > "$OUT/utc.txt"
step() {   # step <x> <host> <remote command> <script> <local wall s>
  local x=$1 host=$2 rcmd=$3 script=$4 wall=$5 rc lft
  lft=$(certleft)
  if [ "$lft" -lt $(( wall + 300 )) ]; then
    echo 4 > "$OUT/$x-rc.txt"; echo "cert $lft s < $(( wall + 300 ))" > "$OUT/$x-stop.txt"; echo "STOP before step $x: cert ${lft}s"; return 4
  fi
  echo "$x start $(date -u +%FT%TZ)" >> "$OUT/utc.txt"
  $CAFF perl -e 'alarm shift; exec @ARGV or exit 127' "$wall" "$SSH" -T -o ControlPath=none -o BatchMode=yes \
    -o ConnectTimeout=20 -o ServerAliveInterval=15 -o ServerAliveCountMax=40 -o LogLevel=ERROR "$host" "$rcmd" \
    < "$script" > "$OUT/$x.out" 2> "$OUT/$x.err"
  rc=$?
  echo "$rc" > "$OUT/$x-rc.txt"
  echo "$x end $(date -u +%FT%TZ) rc=$rc" >> "$OUT/utc.txt"
  echo "step $x ssh_rc=$rc (output not shown: commit OUT first)"
  return "$rc"
}
step a "$HOST_A" "$RCMD_A" "$SA" 5700 || exit $?
step b "$HOST_L" "$RCMD_B" "$SB" 5700 || exit $?
step c "$HOST_L" "$RCMD_C" "$SC" 3900 || exit $?
echo "end $(date -u +%FT%TZ)" >> "$OUT/utc.txt"
exit 0
