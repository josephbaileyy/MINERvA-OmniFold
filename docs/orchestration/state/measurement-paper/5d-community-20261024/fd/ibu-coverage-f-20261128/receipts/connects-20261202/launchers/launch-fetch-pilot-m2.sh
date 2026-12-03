#!/bin/bash
# IBUCOV-F fetch-pilot connect under BINDING-3 amendment 1, from ~/ibucovf-M3 at M' (d73a9c0a), under caffeinate (AC power).
# usage: launch-fetch-pilot-m2.sh JOBID   (the re-pilot's job id, which must be the log's last ibucovf_pilot row)
# Derived from launch-fetch-pilot.sh (b9d07b9a): M changed, and the job id is an argument, not a literal. stdout and rc land beside OUT.
# First remote step (director 12-02): sacct -X of the pilot job; only State COMPLETED goes on to the connect.
[ "$#" -eq 1 ] || { echo "REFUSED: usage: launch-fetch-pilot-m2.sh JOBID"; exit 2; }
[ "$(command -v ssh)" = /usr/bin/ssh ] || { echo "REFUSED: ssh is not /usr/bin/ssh"; exit 2; }
batt=$(pmset -g batt) || { echo "REFUSED: pmset failed"; exit 2; }
case "$batt" in "Now drawing from 'AC Power'"*) ;; *) echo "REFUSED: not on AC power"; exit 2 ;; esac
JID=$1
[[ "$JID" =~ ^[0-9]+$ ]] || { echo "REFUSED: JOBID '$JID' is not a number"; exit 2; }
[ "$JID" != 62426583 ] || { echo "REFUSED: 62426583 is the failed first pilot (M 558d9543), not the re-pilot"; exit 2; }
LOG=/Users/josephbailey/ibucov-data/ibucovf-submissions.log
last=$(awk '$3 == "ibucovf_pilot" {print $1}' "$LOG") || { echo "REFUSED: cannot read the submission log"; exit 2; }
[ "${last##*$'\n'}" = "$JID" ] || { echo "REFUSED: the log's last ibucovf_pilot is '${last##*$'\n'}', not $JID"; exit 2; }
TS=$(date -u +%Y%m%dT%H%M%SZ); OUT=/Users/josephbailey/ibucov-data/connects/fetch-pilot-$TS
echo "OUT=$OUT"
cd /tmp || exit 3
ssh -o ControlPath=none -o ConnectTimeout=20 -o BatchMode=yes -o LogLevel=ERROR saul.nersc.gov \
  "sacct -X -n -P -j $JID -o JobID,JobName,State,ExitCode" < /dev/null > "$OUT.sacct-pre.txt" 2> "$OUT.sacct-pre.err"
rc=$?; echo "sacct_pre_rc=$rc"; echo "--- sacct -X -n -P -j $JID -o JobID,JobName,State,ExitCode"; cat "$OUT.sacct-pre.txt"
[ "$rc" -eq 0 ] || { echo "REFUSED: the sacct pre-step failed (rc $rc); see $OUT.sacct-pre.err"; exit 6; }
st=$(awk -F'|' -v j="$JID" '($1 "") == (j "") {print $3}' "$OUT.sacct-pre.txt")
case "$st" in
  COMPLETED) ;;
  PENDING|RUNNING|REQUEUED|RESIZING|SUSPENDED|CONFIGURING|COMPLETING) echo "REFUSED: job $JID is '$st', not terminal; wait for a later guard"; exit 5 ;;
  *) echo "REFUSED: job $JID is '$st', not COMPLETED; send the sacct line above to the director first"; exit 7 ;;
esac
env IBUCOVF_LOG="$LOG" \
  caffeinate -i /bin/bash /Users/josephbailey/ibucovf-M3/docs/orchestration/state/measurement-paper/5d-community-20261024/fd/ibu-coverage-f-20261128/ibucov_f_connect.sh \
  fetch-pilot "$OUT" d73a9c0aedf6092cb469eec4b295a212fb06f2d0 > "$OUT.driver.txt" 2>&1
rc=$?; echo "$rc" > "$OUT.rc"; echo "driver_rc=$rc"; date -u +%FT%TZ; cat "$OUT.driver.txt"
