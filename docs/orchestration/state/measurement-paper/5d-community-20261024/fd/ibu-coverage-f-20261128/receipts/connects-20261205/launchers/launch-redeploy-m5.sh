#!/bin/bash
# IBUCOV-F redeploy connect under BINDING-3 amendment 5, from ~/ibucovf-M5 at M5 (025b0f69), under caffeinate (AC power). Takes no arguments.
# Derived from launch-redeploy-m3.sh: M changed to M5 (the amendment-5 merge). MODE fixed to redeploy. stdout and rc land beside OUT.
[ "$#" -eq 0 ] || { echo "REFUSED: launch-redeploy-m5.sh takes no arguments"; exit 2; }
[ "$(command -v ssh)" = /usr/bin/ssh ] || { echo "REFUSED: ssh is not /usr/bin/ssh"; exit 2; }
batt=$(pmset -g batt) || { echo "REFUSED: pmset failed"; exit 2; }
case "$batt" in "Now drawing from 'AC Power'"*) ;; *) echo "REFUSED: not on AC power"; exit 2 ;; esac
TS=$(date -u +%Y%m%dT%H%M%SZ); OUT=/Users/josephbailey/ibucov-data/connects/redeploy-$TS
echo "OUT=$OUT"
cd /tmp || exit 3
env IBUCOVF_LOG=/Users/josephbailey/ibucov-data/ibucovf-submissions.log \
  caffeinate -i /bin/bash /Users/josephbailey/ibucovf-M5/docs/orchestration/state/measurement-paper/5d-community-20261024/fd/ibu-coverage-f-20261128/ibucov_f_connect.sh \
  redeploy "$OUT" 025b0f6936a5dc35421409d3f7abe461cbd0f426 > "$OUT.driver.txt" 2>&1
rc=$?; echo "$rc" > "$OUT.rc"; echo "driver_rc=$rc"; date -u +%FT%TZ; cat "$OUT.driver.txt"
