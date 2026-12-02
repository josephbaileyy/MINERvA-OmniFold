#!/bin/bash
# IBUCOV-F connect under BINDING-3, from ~/ibucovf-M3 at M, under caffeinate (AC power): MODE purge|stage.
# usage: launch-stage3.sh purge | launch-stage3.sh stage STAT_TSV      stdout and rc land beside OUT.
MODE=${1:-}; STAT=${2:-}
case "$MODE" in purge) [ -z "$STAT" ] || { echo "REFUSED: purge takes no STAT"; exit 2; } ;;
  stage) [ -f "$STAT" ] || { echo "REFUSED: stage needs an existing STAT_TSV"; exit 2; } ;;
  *) echo "REFUSED: usage: purge | stage STAT_TSV"; exit 2 ;; esac
[ "$(command -v ssh)" = /usr/bin/ssh ] || { echo "REFUSED: ssh is not /usr/bin/ssh"; exit 2; }
TS=$(date -u +%Y%m%dT%H%M%SZ); OUT=/Users/josephbailey/ibucov-data/connects/$MODE-$TS
echo "OUT=$OUT"
cd /tmp || exit 3
env IBUCOVF_LOG=/Users/josephbailey/ibucov-data/ibucovf-submissions.log ${STAT:+IBUCOVF_STAT=$STAT} \
  caffeinate -i /bin/bash /Users/josephbailey/ibucovf-M3/docs/orchestration/state/measurement-paper/5d-community-20261024/fd/ibu-coverage-f-20261128/ibucov_f_connect.sh \
  "$MODE" "$OUT" 558d9543949906d7e0444f15b546be2e8dcef566 > "$OUT.driver.txt" 2>&1
rc=$?; echo "$rc" > "$OUT.rc"; echo "driver_rc=$rc"; date -u +%FT%TZ; cat "$OUT.driver.txt"
