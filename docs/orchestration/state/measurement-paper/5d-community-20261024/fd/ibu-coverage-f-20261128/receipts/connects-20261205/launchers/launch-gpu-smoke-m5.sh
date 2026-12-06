#!/bin/bash
# IBUCOV-F GPU smoke connect (gpu-bulk/ibucovf_bulk_connect.sh smoke, IBUCOVF_ROUTE=gpu) under BINDING-3 amendment 5,
# from ~/ibucovf-M5 at M5 (025b0f69), under caffeinate (AC power).
# usage: launch-gpu-smoke-m5.sh [--check-only]   (--check-only runs the driver's local gates only: no OUT, no connect)
# Derived from launch-redeploy-m5.sh (1eb9e545): the driver is gpu-bulk/ibucovf_bulk_connect.sh, MODE fixed to smoke,
# IBUCOVF_ROUTE=gpu added, and the optional --check-only of launch-gpu-repro-m3.sh. stdout and rc land beside OUT.
[ "$#" -eq 0 ] || { [ "$#" -eq 1 ] && [ "$1" = --check-only ]; } || { echo "REFUSED: usage: launch-gpu-smoke-m5.sh [--check-only]"; exit 2; }
[ "$(command -v ssh)" = /usr/bin/ssh ] || { echo "REFUSED: ssh is not /usr/bin/ssh"; exit 2; }
batt=$(pmset -g batt) || { echo "REFUSED: pmset failed"; exit 2; }
case "$batt" in "Now drawing from 'AC Power'"*) ;; *) echo "REFUSED: not on AC power"; exit 2 ;; esac
FLAG=${1:-}
LOG=/Users/josephbailey/ibucov-data/ibucovf-submissions.log
DRV=/Users/josephbailey/ibucovf-M5/docs/orchestration/state/measurement-paper/5d-community-20261024/fd/ibu-coverage-f-20261128/gpu-bulk/ibucovf_bulk_connect.sh
M=025b0f6936a5dc35421409d3f7abe461cbd0f426
cd /tmp || exit 3
if [ "$FLAG" = --check-only ]; then
  env IBUCOVF_ROUTE=gpu IBUCOVF_LOG="$LOG" /bin/bash "$DRV" smoke /Users/josephbailey/ibucov-data/connects/smoke-check-only "$M" --check-only
  rc=$?; echo "driver_rc=$rc"; exit "$rc"
fi
TS=$(date -u +%Y%m%dT%H%M%SZ); OUT=/Users/josephbailey/ibucov-data/connects/smoke-$TS
echo "OUT=$OUT"
env IBUCOVF_ROUTE=gpu IBUCOVF_LOG="$LOG" \
  caffeinate -i /bin/bash "$DRV" smoke "$OUT" "$M" > "$OUT.driver.txt" 2>&1
rc=$?; echo "$rc" > "$OUT.rc"; echo "driver_rc=$rc"; date -u +%FT%TZ; cat "$OUT.driver.txt"
