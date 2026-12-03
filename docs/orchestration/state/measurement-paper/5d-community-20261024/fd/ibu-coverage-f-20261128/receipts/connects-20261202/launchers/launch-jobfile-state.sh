#!/bin/bash
# IBUCOV-F, read-only: the state of run2/jobs/ibucovf_pilot.sbatch after the 2026-12-02 22:44Z submit hang (absent,
# link, other, or regular with its sha256). One ssh on saul running jobfile_state.py (sha-gated) under a remote
# `timeout -k 10 120` and a LOCAL wall of 180 s (TERM, then KILL 10 s later; rc 6 "local wall"); nothing written
# remotely, nothing listed. No arguments; AC power (caffeinate -w holds the Mac awake while the ssh runs).
[ "$#" -eq 0 ] || { echo "REFUSED: launch-jobfile-state.sh takes no arguments"; exit 2; }
[ "$(command -v ssh)" = /usr/bin/ssh ] || { echo "REFUSED: ssh is not /usr/bin/ssh"; exit 2; }
batt=$(pmset -g batt) || { echo "REFUSED: pmset failed"; exit 2; }
case "$batt" in "Now drawing from 'AC Power'"*) ;; *) echo "REFUSED: not on AC power"; exit 2 ;; esac
H=/private/tmp/claude-501/-Users-josephbailey-local-research-MINERvA-OmniFold/a2dcbe62-b017-4025-a124-a6659ca362f5/scratchpad/jobstate/jobfile_state.py
HSHA=8f9153ddd9636e81e2010f3b1fe651d730f53d04e14d954d15f9faddad10895c
s=$(shasum -a 256 "$H") || { echo "REFUSED: cannot hash the helper"; exit 3; }
[ "${s%% *}" = "$HSHA" ] || { echo "REFUSED: the helper is not $HSHA"; exit 3; }
F=/pscratch/sd/j/josephrb/ibucov-f-run2/jobs/ibucovf_pilot.sbatch
TS=$(date -u +%Y%m%dT%H%M%SZ); OUT=/Users/josephbailey/ibucov-data/connects/jobfile-state-$TS
mkdir "$OUT" || { echo "REFUSED: cannot claim $OUT"; exit 3; }
echo "OUT=$OUT"; date -u +%FT%TZ > "$OUT/start_utc.txt"
cd /tmp || exit 3
WALL=180
ssh -o ControlPath=none -o ConnectTimeout=20 -o BatchMode=yes -o LogLevel=ERROR saul.nersc.gov \
  "timeout -k 10 120 /usr/bin/python3 -I -B - '$F'" < "$H" > "$OUT/state.txt" 2> "$OUT/state.err" &
pid=$!
caffeinate -i -w "$pid" &
end=$((SECONDS + WALL))
while kill -0 "$pid" 2>/dev/null && [ "$SECONDS" -lt "$end" ]; do sleep 1; done
if kill -0 "$pid" 2>/dev/null; then
  echo "local wall ${WALL} s: TERM ssh $pid at $(date -u +%FT%TZ)" > "$OUT/local-wall.txt"
  kill -TERM "$pid" 2>/dev/null; sleep 10
  if kill -0 "$pid" 2>/dev/null; then echo "KILL ssh $pid at $(date -u +%FT%TZ)" >> "$OUT/local-wall.txt"; kill -KILL "$pid" 2>/dev/null; fi
  wait "$pid" 2>/dev/null; date -u +%FT%TZ > "$OUT/end_utc.txt"
  echo "REFUSED: local wall (${WALL} s): the ssh did not return; see local-wall.txt"; exit 6
fi
wait "$pid"; rc=$?; echo "$rc" > "$OUT/ssh-rc.txt"; date -u +%FT%TZ > "$OUT/end_utc.txt"
[ "$rc" -eq 0 ] || { echo "REFUSED: the state step failed (rc $rc; 124 = remote timeout); see state.err"; exit 6; }
line=$(cat "$OUT/state.txt")
case "$line" in
  ABSENT|LINK|"OTHER "[0-7]*) ;;
  "REGULAR "*" atime_same="True|"REGULAR "*" atime_same="False) ;;
  *) echo "REFUSED: unexpected state output: $line"; exit 7 ;;
esac
echo "IBUCOV-F jobfile-state OK: $(cat "$OUT/start_utc.txt") to $(cat "$OUT/end_utc.txt"); $F: $line"
