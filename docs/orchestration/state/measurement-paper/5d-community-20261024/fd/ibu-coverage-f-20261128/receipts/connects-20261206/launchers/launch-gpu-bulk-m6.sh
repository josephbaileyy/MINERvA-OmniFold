#!/bin/bash
# IBUCOV-F GPU bulk connect (gpu-bulk/ibucovf_bulk_connect.sh bulk, IBUCOVF_ROUTE=gpu) under BINDING-3 amendment 5,
# from ~/ibucovf-M6 at M6 (6eff18d0, the rev 4.3 merge #1752), under caffeinate (AC power).
# usage: launch-gpu-bulk-m6.sh [--check-only]   (--check-only runs the driver's local gates only: no OUT, no connect)
# Derived from launch-gpu-fetch-smoke-m6.sh (b97f8a90): MODE fixed to bulk; IBUCOVF_SMOKE_SUBMIT_DIR replaced by IBUCOVF_SMOKE_VERDICT, the
# committed fetch-smoke verdict (fetch-smoke-20261206T035611Z/OUT/smoke-verdict.json, 440e60ce, in 15d91854; SMOKE PASS 62725464,
# qos path regular); OUT and check-only dir renamed. Before that: from launch-gpu-smoke-m6.sh (5b71b4d0), and before that from launch-gpu-smoke-m5.sh (be91d26b): the driver is gpu-bulk/ibucovf_bulk_connect.sh,
# IBUCOVF_ROUTE=gpu added, and the optional --check-only of launch-gpu-repro-m3.sh. stdout and rc land beside OUT.
[ "$#" -eq 0 ] || { [ "$#" -eq 1 ] && [ "$1" = --check-only ]; } || { echo "REFUSED: usage: launch-gpu-bulk-m6.sh [--check-only]"; exit 2; }
[ "$(command -v ssh)" = /usr/bin/ssh ] || { echo "REFUSED: ssh is not /usr/bin/ssh"; exit 2; }
batt=$(pmset -g batt) || { echo "REFUSED: pmset failed"; exit 2; }
case "$batt" in "Now drawing from 'AC Power'"*) ;; *) echo "REFUSED: not on AC power"; exit 2 ;; esac
FLAG=${1:-}
LOG=/Users/josephbailey/ibucov-data/ibucovf-submissions.log
V=/Users/josephbailey/ibucovf-rcpt-wt/docs/orchestration/state/measurement-paper/5d-community-20261024/fd/ibu-coverage-f-20261128/receipts/connects-20261206/fetch-smoke-20261206T035611Z/OUT/smoke-verdict.json
DRV=/Users/josephbailey/ibucovf-M6/docs/orchestration/state/measurement-paper/5d-community-20261024/fd/ibu-coverage-f-20261128/gpu-bulk/ibucovf_bulk_connect.sh
M=6eff18d03b2749779cb8c8da7e7108c4598f3003
cd /tmp || exit 3
if [ "$FLAG" = --check-only ]; then
  env IBUCOVF_ROUTE=gpu IBUCOVF_LOG="$LOG" IBUCOVF_SMOKE_VERDICT="$V" /bin/bash "$DRV" bulk /Users/josephbailey/ibucov-data/connects/bulk-check-only-m6 "$M" --check-only
  rc=$?; echo "driver_rc=$rc"; exit "$rc"
fi
TS=$(date -u +%Y%m%dT%H%M%SZ); OUT=/Users/josephbailey/ibucov-data/connects/bulk-$TS
echo "OUT=$OUT"
env IBUCOVF_ROUTE=gpu IBUCOVF_LOG="$LOG" IBUCOVF_SMOKE_VERDICT="$V" \
  caffeinate -i /bin/bash "$DRV" bulk "$OUT" "$M" > "$OUT.driver.txt" 2>&1
rc=$?; echo "$rc" > "$OUT.rc"; echo "driver_rc=$rc"; date -u +%FT%TZ; cat "$OUT.driver.txt"
