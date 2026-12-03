#!/bin/bash
# IBUCOV-F redeploy connect under BINDING-3 amendment 1, from ~/ibucovf-M3 at M' (d73a9c0a), under caffeinate (AC power). Takes no arguments.
# Derived from launch-pilot.sh (4b273954): MODE fixed to redeploy. stdout and rc land beside OUT.
[ "$#" -eq 0 ] || { echo "REFUSED: launch-redeploy-m2.sh takes no arguments"; exit 2; }
[ "$(command -v ssh)" = /usr/bin/ssh ] || { echo "REFUSED: ssh is not /usr/bin/ssh"; exit 2; }
batt=$(pmset -g batt) || { echo "REFUSED: pmset failed"; exit 2; }
case "$batt" in "Now drawing from 'AC Power'"*) ;; *) echo "REFUSED: not on AC power"; exit 2 ;; esac
TS=$(date -u +%Y%m%dT%H%M%SZ); OUT=/Users/josephbailey/ibucov-data/connects/redeploy-$TS
echo "OUT=$OUT"
cd /tmp || exit 3
env IBUCOVF_LOG=/Users/josephbailey/ibucov-data/ibucovf-submissions.log \
  caffeinate -i /bin/bash /Users/josephbailey/ibucovf-M3/docs/orchestration/state/measurement-paper/5d-community-20261024/fd/ibu-coverage-f-20261128/ibucov_f_connect.sh \
  redeploy "$OUT" d73a9c0aedf6092cb469eec4b295a212fb06f2d0 > "$OUT.driver.txt" 2>&1
rc=$?; echo "$rc" > "$OUT.rc"; echo "driver_rc=$rc"; date -u +%FT%TZ; cat "$OUT.driver.txt"
