#!/bin/bash
# ll5d_throttle_setnew.sh: the remote half of the set-new throttle one-off (ens-build, 2026-12-18; the director asked
# for a job-id parameter checked against the committed set-new submit OUT, 2026-12-18). Derived from
# ll5d-launch-run-20261215/throttle-20261215/ll5d_throttle.sh (DIR-GO-LL5D-THROTTLE-128-20261215). It is sent on stdin
# by connect_throttle_setnew.sh (beside it, which pins this file's sha256) as
#   bash -s <JOB> <N> <main|repeat>
# The launcher takes JOB only when the committed set-new submit OUT's SUBMITTED line names it as that ROLE's array.
# Why (KI 132 residual (b)): on 2026-12-15 the rerun main array sat PENDING Reason=JobArrayTaskLimit with
# ArrayTaskThrottle=64 and 0 tasks RUNNING; ArrayTaskThrottle=128 restored it. Set new runs with the same %64.
# What it does: ONE `scontrol update JobId=<JOB> ArrayTaskThrottle=<N>`, with read-backs before and after
# (ArrayTaskThrottle per record, and squeue -r of the array). N is 128 or 64 (the revert, only on the director's
# word). It touches nothing else: no cancel, no requeue, no other job.
# Refusals, before any scontrol call: a JOB that is not 8 or 9 digits; any N other than 128 or 64; a ROLE other than
# main or repeat; a wrong argument count. Before the update it STOPs (exit 3, no update) unless every record of the job
# reads JobName=ensll5d_new_<ROLE> and UserId=josephrb(...), so it can only ever change our own set-new array.
# Exit: 0 when the update returned 0 and the array's pending record then reads ArrayTaskThrottle=<N>; 2 on a refusal;
# 3 on any STOP.
set -u
[ "$#" -eq 3 ] || { echo "REFUSED: usage: bash -s <job id> <128|64> <main|repeat>"; exit 2; }
JOB=$1; N=$2; ROLE=$3
[[ "$JOB" =~ ^[0-9]{8,9}$ ]] || { echo "REFUSED: job id $JOB is not 8 or 9 digits"; exit 2; }
case "$N" in 128|64) ;; *) echo "REFUSED: N=$N is not 128 or 64"; exit 2 ;; esac
case "$ROLE" in main|repeat) ;; *) echo "REFUSED: role $ROLE is not main or repeat"; exit 2 ;; esac
NAME=ensll5d_new_$ROLE
unset PYTHONPATH
echo "host $(hostname) user $(id -un) utc $(date -u +%FT%TZ) job $JOB N $N role $ROLE name $NAME"

readback() {   # readback <label>: sets REC (the scontrol records); prints throttle counts and squeue -r counts
  local label=$1 rc q qrc
  REC=$(scontrol show job -o "$JOB" 2>&1); rc=$?
  echo "== $label: scontrol show job -o $JOB rc=$rc records=$(printf '%s\n' "$REC" | grep -c '^JobId=')"
  [ "$rc" -eq 0 ] || { printf '%s\n' "$REC" | head -5; return 3; }
  echo "-- ArrayTaskThrottle per record (count value):"
  printf '%s\n' "$REC" | grep -o 'ArrayTaskThrottle=[0-9]*' | sort | uniq -c
  echo "-- pending record(s):"
  printf '%s\n' "$REC" | grep 'JobState=PENDING' | grep -oE '(JobId|ArrayTaskId|ArrayTaskThrottle|JobState|Reason|Dependency)=[^ ]*' | paste -sd' ' -
  q=$(squeue --me -r -j "$JOB" -h -o '%i|%T|%r|%S' 2>&1); qrc=$?
  echo "-- squeue --me -r -j $JOB rc=$qrc rows=$(printf '%s\n' "$q" | grep -c '|'); per STATE|REASON:"
  printf '%s\n' "$q" | grep '|' | cut -d'|' -f2,3 | sort | uniq -c
  echo "-- first rows:"
  printf '%s\n' "$q" | head -3
  return 0
}

readback before || { echo "STOP: cannot read job $JOB before the update; no update made"; exit 3; }
nrec=$(printf '%s\n' "$REC" | grep -c '^JobId=')
nown=$(printf '%s\n' "$REC" | grep '^JobId=' | grep " JobName=$NAME " | grep -c ' UserId=josephrb(')
[ "$nrec" -ge 1 ] && [ "$nown" -eq "$nrec" ] \
  || { echo "STOP: $nown of $nrec records are JobName=$NAME UserId=josephrb; no update made"; exit 3; }
echo "owner check: $nown of $nrec records are $NAME, user josephrb"

echo "== update: scontrol update JobId=$JOB ArrayTaskThrottle=$N at $(date -u +%FT%TZ)"
scontrol update JobId="$JOB" ArrayTaskThrottle="$N"; urc=$?
echo "update rc=$urc"

readback after || { echo "STOP: cannot read job $JOB after the update (update rc=$urc)"; exit 3; }
sleep 30
readback "after+30s" || { echo "STOP: cannot read job $JOB 30 s after the update (update rc=$urc)"; exit 3; }
[ "$urc" -eq 0 ] || { echo "STOP: the update returned $urc"; exit 3; }
printf '%s\n' "$REC" | grep 'JobState=PENDING' | grep -q "ArrayTaskThrottle=$N\b" \
  || { echo "STOP: no pending record reads ArrayTaskThrottle=$N after the update"; exit 3; }
echo "THROTTLE SET: JobId=$JOB ArrayTaskThrottle=$N"
exit 0
