#!/bin/bash
# IBUCOV-F GPU smoke connect (gpu-bulk/ibucovf_bulk_connect.sh smoke, IBUCOVF_ROUTE=gpu) under BINDING-3 amendment 5,
# from ~/ibucovf-M6 at M6 (6eff18d0, the rev 4.3 merge #1752), under caffeinate (AC power).
# usage: launch-gpu-smoke-m6.sh [--check-only]   (--check-only runs the driver's local gates only: no OUT, no connect)
# Derived from launch-gpu-smoke-m5.sh (be91d26b), itself from launch-redeploy-m5.sh (1eb9e545): the driver is gpu-bulk/ibucovf_bulk_connect.sh, MODE fixed to smoke,
# IBUCOVF_ROUTE=gpu added, and the optional --check-only of launch-gpu-repro-m3.sh. stdout and rc land beside OUT.
[ "$#" -eq 0 ] || { [ "$#" -eq 1 ] && [ "$1" = --check-only ]; } || { echo "REFUSED: usage: launch-gpu-smoke-m6.sh [--check-only]"; exit 2; }
[ "$(command -v ssh)" = /usr/bin/ssh ] || { echo "REFUSED: ssh is not /usr/bin/ssh"; exit 2; }
batt=$(pmset -g batt) || { echo "REFUSED: pmset failed"; exit 2; }
case "$batt" in "Now drawing from 'AC Power'"*) ;; *) echo "REFUSED: not on AC power"; exit 2 ;; esac
FLAG=${1:-}
LOG=/Users/josephbailey/ibucov-data/ibucovf-submissions.log
DRV=/Users/josephbailey/ibucovf-M6/docs/orchestration/state/measurement-paper/5d-community-20261024/fd/ibu-coverage-f-20261128/gpu-bulk/ibucovf_bulk_connect.sh
M=6eff18d03b2749779cb8c8da7e7108c4598f3003
cd /tmp || exit 3
if [ "$FLAG" = --check-only ]; then
  env IBUCOVF_ROUTE=gpu IBUCOVF_LOG="$LOG" /bin/bash "$DRV" smoke /Users/josephbailey/ibucov-data/connects/smoke-check-only-m6 "$M" --check-only
  rc=$?; echo "driver_rc=$rc"; exit "$rc"
fi
TS=$(date -u +%Y%m%dT%H%M%SZ); OUT=/Users/josephbailey/ibucov-data/connects/smoke-$TS
echo "OUT=$OUT"
env IBUCOVF_ROUTE=gpu IBUCOVF_LOG="$LOG" \
  caffeinate -i /bin/bash "$DRV" smoke "$OUT" "$M" > "$OUT.driver.txt" 2>&1
rc=$?; echo "$rc" > "$OUT.rc"; echo "driver_rc=$rc"; date -u +%FT%TZ; cat "$OUT.driver.txt"
