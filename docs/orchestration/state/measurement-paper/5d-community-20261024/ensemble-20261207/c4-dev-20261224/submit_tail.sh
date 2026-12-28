n=0; miss=0
while read -r _ p; do n=$((n + 1)); [ -f "$p" ] && [ -r "$p" ] || { echo "MISSING $p"; miss=$((miss + 1)); }; done < "$PW/INPUTS.sha256"
echo "pinned inputs: $n listed, $miss missing"
[ "$n" -eq 2 ] && [ "$miss" -eq 0 ] || stop "pinned inputs are missing"
SENT=1
JOB=$(sbatch --parsable --hold -A "$ACC" -C gpu --gpus-per-node=4 -N "$NODES" --exclusive --no-requeue --licenses=scratch -q "$Q" -t "$TL" -J "$J" --chdir "$PW" \
      -o "$PW/logs/$STAGE-%j.out" -e "$PW/logs/$STAGE-%j.err" "$PW/job.sh" "$PW" "$STAGE" job "$LANES" "$NODES" "$RESERVE") || stop "sbatch"
JOB=${JOB%%;*}; [[ $JOB =~ ^[0-9]+$ ]] || { b=$JOB; JOB=; stop "sbatch printed [$b]"; }
echo "$JOB" > "$PW/$STAGE.jobid" || stop "$STAGE.jobid"
kv=$(scontrol show job "$JOB") || stop "scontrol"; kv=" $(tr '\n' ' ' <<< "$kv") "
for w in "JobId=$JOB" "JobName=$J" "Account=$ACC" "TimeLimit=$TL" "JobState=PENDING"; do [[ $kv == *" $w "* ]] || stop "job $JOB does not show $w"; done
[[ $kv =~ \ QOS=(gpu_)?$Q\  ]] && [[ $kv =~ \ NumNodes=$NODES(-$NODES)?\  ]] && [[ $kv =~ \ Features=gpu(\&a100)?\  ]] && [[ $kv =~ \ Reason=JobHeld(User)?\  ]] \
  && [[ $kv != *" ArrayJobId="* ]] || stop "job $JOB is not one held job on $NODES GPU nodes in $Q"
scontrol release "$JOB" || stop "release $JOB"
trap '' PIPE TERM INT HUP
echo "$JOB|$J|PENDING"                             # sacct's form, for cov2d's register step
echo "SUBMITTED job=$JOB PW=$PW stage=$STAGE"
echo "end=$(date -u +%FT%TZ) rc=0"
exit 0
