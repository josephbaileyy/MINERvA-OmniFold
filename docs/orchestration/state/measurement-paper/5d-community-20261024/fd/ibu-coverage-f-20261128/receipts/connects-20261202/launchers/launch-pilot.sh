#!/bin/bash
# IBUCOV-F pilot connect under BINDING-3, from ~/ibucovf-M3 at M, under caffeinate (AC power). Takes no arguments.
# Derived from launch-stage3.sh (8c15cb5d): MODE fixed to pilot, no STAT. stdout and rc land beside OUT.
[ "$#" -eq 0 ] || { echo "REFUSED: launch-pilot.sh takes no arguments"; exit 2; }
[ "$(command -v ssh)" = /usr/bin/ssh ] || { echo "REFUSED: ssh is not /usr/bin/ssh"; exit 2; }
batt=$(pmset -g batt) || { echo "REFUSED: pmset failed"; exit 2; }
case "$batt" in "Now drawing from 'AC Power'"*) ;; *) echo "REFUSED: not on AC power"; exit 2 ;; esac
TS=$(date -u +%Y%m%dT%H%M%SZ); OUT=/Users/josephbailey/ibucov-data/connects/pilot-$TS
echo "OUT=$OUT"
cd /tmp || exit 3
env IBUCOVF_LOG=/Users/josephbailey/ibucov-data/ibucovf-submissions.log \
  caffeinate -i /bin/bash /Users/josephbailey/ibucovf-M3/docs/orchestration/state/measurement-paper/5d-community-20261024/fd/ibu-coverage-f-20261128/ibucov_f_connect.sh \
  pilot "$OUT" 558d9543949906d7e0444f15b546be2e8dcef566 > "$OUT.driver.txt" 2>&1
rc=$?; echo "$rc" > "$OUT.rc"; echo "driver_rc=$rc"; date -u +%FT%TZ; cat "$OUT.driver.txt"
