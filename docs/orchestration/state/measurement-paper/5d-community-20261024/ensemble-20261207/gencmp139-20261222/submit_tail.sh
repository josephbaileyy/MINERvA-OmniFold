n=0; miss=0
while read -r _ p; do
  case "$p" in "@PW@/"*) p=$PW/${p#"@PW@/"} ;; esac
  n=$((n + 1)); [ -f "$p" ] && [ -r "$p" ] || { echo "MISSING $p"; miss=$((miss + 1)); }
done < <(grep -E '^[0-9a-f]{64}  ' "$PW/INPUTS-139.sha256")
echo "pinned inputs: $n listed, $miss missing"
[ "$n" -eq @NPINS@ ] && [ "$miss" -eq 0 ] || stop "pinned inputs are missing"
JOB=$(sbatch --parsable -A m3246_g -C gpu --gpus-per-node=4 -N 1 --exclusive --no-requeue --licenses=scratch -q debug -t "$TL" -J "$J" \
      -o "$PW/logs/job-%j.out" -e "$PW/logs/job-%j.err" "$PW/job.sh" "$PW") || stop "sbatch"
JOB=${JOB%%;*}; [[ $JOB =~ ^[0-9]+$ ]] || { b=$JOB; JOB=; timeout 20 scancel -u josephrb -n "$J"; stop "sbatch printed [$b]"; }
echo "$JOB" > "$PW/job.jobid" || stop "job.jobid"
kv=" $(scontrol show job "$JOB" | tr '\n' ' ') " || stop "scontrol"
for w in "JobName=$J" "Account=m3246_g" "TimeLimit=$TL"; do [[ $kv == *" $w "* ]] || stop "job $JOB does not show $w"; done
[[ $kv == *" QOS=debug "* || $kv == *" QOS=gpu_debug "* ]] && [[ $kv =~ \ NumNodes=1(-1)?\  ]] || stop "job $JOB is not one debug node"
trap '' PIPE
echo "SUBMITTED job=$JOB PW=$PW"
echo "end=$(date -u +%FT%TZ) rc=0"
exit 0
