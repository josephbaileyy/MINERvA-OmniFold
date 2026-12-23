#!/bin/bash
# ll5d_throttle.sh: the remote half of DIR-GO-LL5D-THROTTLE-128-20261215 (the director, 2026-12-15). It is sent on
# stdin by connect_throttle.sh (beside it, which pins this file's sha256) as
#   bash -s 63256802 <N>
# Why: the LL5D rerun main array 63256802 sits PENDING Reason=JobArrayTaskLimit with ArrayTaskThrottle=64 and 0 main
# tasks RUNNING (cov2d --attr read, 2026-12-15T21:47Z). The inference (KI 132), which no field shows directly, is that
# slurmctld's running-task count for this throttle is stuck. If it is stuck at 64, only N-64 tasks can run, so N=128
# restores the designed 64-wide concurrency.
# What it does: ONE `scontrol update JobId=63256802 ArrayTaskThrottle=<N>`, with read-backs before and after
# (ArrayTaskThrottle per record, and squeue -r of the main array). N is 128 (the GO) or 64 (the revert, only on the
# director's word). It touches nothing else: no cancel, no requeue, nothing on the repeat array 63256804.
# Refusals, before any scontrol call: any job id other than 63256802; any N other than 128 or 64; a wrong argument
# count. Before the update it STOPs (exit 3, no update) unless every record of the job reads JobName=ensll5d_rerun_main
# and UserId=josephrb(...), so it can only ever change our own main array.
# Exit: 0 when the update returned 0 and the array's pending record then reads ArrayTaskThrottle=<N>; 2 on a refusal;
# 3 on any STOP.
set -u
[ "$#" -eq 2 ] || { echo "REFUSED: usage: bash -s 63256802 <128|64>"; exit 2; }
JOB=$1; N=$2
[ "$JOB" = 63256802 ] || { echo "REFUSED: job id $JOB is not 63256802"; exit 2; }
case "$N" in 128|64) ;; *) echo "REFUSED: N=$N is not 128 or 64"; exit 2 ;; esac
unset PYTHONPATH
echo "host $(hostname) user $(id -un) utc $(date -u +%FT%TZ) job $JOB N $N"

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
nown=$(printf '%s\n' "$REC" | grep '^JobId=' | grep ' JobName=ensll5d_rerun_main ' | grep -c ' UserId=josephrb(')
[ "$nrec" -ge 1 ] && [ "$nown" -eq "$nrec" ] \
  || { echo "STOP: $nown of $nrec records are JobName=ensll5d_rerun_main UserId=josephrb; no update made"; exit 3; }
echo "owner check: $nown of $nrec records are ensll5d_rerun_main, user josephrb"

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
