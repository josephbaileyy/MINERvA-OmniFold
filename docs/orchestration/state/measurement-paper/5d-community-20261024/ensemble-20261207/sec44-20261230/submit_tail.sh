# The two jobs, each held, read back, and only then released. If anything fails, both are cancelled.
SENT=1
for t in res eav; do
  J1=${J}_$t; tl=TL_$t; tl=${!tl}
  JOB=$(sbatch --parsable --hold -A "$ACC" -C cpu -N 1 --exclusive --no-requeue --licenses=scratch -q regular -t "$tl" -J "$J1" --chdir "$PW" \
        -o "$PW/logs/job-%j.out" -e "$PW/logs/job-%j.err" "$PW/job.sh" "$PW" "$t") || stop "sbatch $t"
  JOB=${JOB%%;*}; [[ $JOB =~ ^[0-9]+$ ]] || stop "sbatch printed [$JOB] for $t"
  JOBS+=("$JOB")
  echo "$JOB" > "$PW/job-$t.jobid" || stop "job-$t.jobid"
  kv=$(scontrol show job "$JOB") || stop "scontrol $t"; kv=" $(tr '\n' ' ' <<< "$kv") "
  for w in "JobId=$JOB" "JobName=$J1" "Account=$ACC" "TimeLimit=$tl" "JobState=PENDING"; do [[ $kv == *" $w "* ]] || stop "job $JOB does not show $w"; done
  [[ $kv =~ \ QOS=regular(_[01])?\  ]] && [[ $kv =~ \ NumNodes=1(-1)?\  ]] && [[ $kv =~ \ Reason=JobHeld(User)?\  ]] && [[ $kv != *" ArrayJobId="* ]] \
    || stop "job $JOB is not one held regular CPU node"
done
for JOB in "${JOBS[@]}"; do scontrol release "$JOB" || stop "release $JOB"; done
trap '' PIPE TERM INT HUP
echo "${JOBS[0]}|${J}_res|PENDING"                 # sacct's form, for cov2d's register step
echo "${JOBS[1]}|${J}_eav|PENDING"
echo "SUBMITTED jobs=${JOBS[0]},${JOBS[1]} PW=$PW"
echo "end=$(date -u +%FT%TZ) rc=0"
exit 0
