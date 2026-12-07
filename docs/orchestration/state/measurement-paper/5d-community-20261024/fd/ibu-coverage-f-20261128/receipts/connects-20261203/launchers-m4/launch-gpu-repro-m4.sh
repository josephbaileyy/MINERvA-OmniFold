#!/bin/bash
# Derived from launch-gpu-repro-m3.sh (28ffeb63) for amendment 3: only M, the checkout, the amendment and the names change.
# IBUCOV-F GPU reproduction connect (gpu-bulk/ibucovf_gpu_connect.sh repro) under BINDING-3 amendment 3, from ~/ibucovf-M4
# at M‴ (523a7d18), under caffeinate (AC power).
# usage: launch-gpu-repro-m4.sh PILOT_JOB [--check-only]   (PILOT_JOB: the CPU pilot to reproduce, 62468058)
# Derived from launch-fetch-pilot-m2.sh (ebd5b94e): the job id is an argument, checked against the log (exactly one row,
# named ibucovf_pilot) and passed as IBUCOVF_PILOT_JOB; no sacct pre-step (the driver's repro gate runs the pilot's sacct
# and every other logged pilot's). --check-only runs the driver's local gates only (no OUT, no connect).
# stdout and rc land beside OUT.
[ "$#" -eq 1 ] || { [ "$#" -eq 2 ] && [ "$2" = --check-only ]; } || { echo "REFUSED: usage: launch-gpu-repro-m4.sh PILOT_JOB [--check-only]"; exit 2; }
[ "$(command -v ssh)" = /usr/bin/ssh ] || { echo "REFUSED: ssh is not /usr/bin/ssh"; exit 2; }
batt=$(pmset -g batt) || { echo "REFUSED: pmset failed"; exit 2; }
case "$batt" in "Now drawing from 'AC Power'"*) ;; *) echo "REFUSED: not on AC power"; exit 2 ;; esac
JID=$1; FLAG=${2:-}
[[ "$JID" =~ ^[0-9]+$ ]] || { echo "REFUSED: PILOT_JOB '$JID' is not a number"; exit 2; }
[ "$JID" != 62426583 ] || { echo "REFUSED: 62426583 is the failed first pilot (M 558d9543), not the re-pilot"; exit 2; }
LOG=/Users/josephbailey/ibucov-data/ibucovf-submissions.log
n=$(awk -v j="$JID" '$1 == j && $3 == "ibucovf_pilot"' "$LOG" | wc -l) || { echo "REFUSED: cannot read the submission log"; exit 2; }
[ "$(echo $n)" = 1 ] || { echo "REFUSED: job $JID is not exactly one logged ibucovf_pilot row ($n)"; exit 2; }
[ "$(awk -v j="$JID" '$1 == j' "$LOG" | wc -l | tr -d ' ')" = 1 ] || { echo "REFUSED: job $JID appears in more than one log row"; exit 2; }
DRV=/Users/josephbailey/ibucovf-M4/docs/orchestration/state/measurement-paper/5d-community-20261024/fd/ibu-coverage-f-20261128/gpu-bulk/ibucovf_gpu_connect.sh
M=523a7d185e1aa8bfe8e121675a1766df25afd4cd
cd /tmp || exit 3
if [ "$FLAG" = --check-only ]; then
  env IBUCOVF_LOG="$LOG" IBUCOVF_PILOT_JOB="$JID" /bin/bash "$DRV" repro /Users/josephbailey/ibucov-data/connects/gpurepro-check-only "$M" --check-only
  rc=$?; echo "driver_rc=$rc"; exit "$rc"
fi
TS=$(date -u +%Y%m%dT%H%M%SZ); OUT=/Users/josephbailey/ibucov-data/connects/gpurepro-$TS
echo "OUT=$OUT"
env IBUCOVF_LOG="$LOG" IBUCOVF_PILOT_JOB="$JID" \
  caffeinate -i /bin/bash "$DRV" repro "$OUT" "$M" > "$OUT.driver.txt" 2>&1
rc=$?; echo "$rc" > "$OUT.rc"; echo "driver_rc=$rc"; date -u +%FT%TZ; cat "$OUT.driver.txt"
