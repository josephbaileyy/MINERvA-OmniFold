python3 - "$LD/DONE" "$LD/controls.json" "$LD/pair.json" <<'PY' || stop "the dry job's receipts don't say that every run ended, the controls passed and the two repeated products are the stored ones"
import json, sys
d, c, p = (json.load(open(f)) for f in sys.argv[1:])
sys.exit(not (d.get("mode") == "dry" and d.get("tasks") == d.get("ended") == 8 and d.get("rc") == 0 and c.get("pass") is True and p.get("pass") is True))
PY
[ ! -e "$LD/STOP" ] && [ ! -e "$LD/FAILED" ] && [ -s "$OUT/stage.json" ] || stop "the dry job left a STOP or FAILED, or no stage record"
# Nine files were sent. The four ratio files were moved to their own folder; the dry job's stage copies of them are checked by the job's own first check.
( set -o pipefail; cd "$PW" && [ "$(wc -l < sent.sha256)" -eq 9 ] && awk 'NR == FNR { moved[$2]; next } !($2 in moved)' ratios.sha256 sent.sha256 > tmp/kept.sha256 \
  && [ "$(wc -l < tmp/kept.sha256)" -eq 5 ] && sha256sum -c --quiet --strict tmp/kept.sha256 ) || stop "a file that the dry job's step sent has changed"
export SCRATCH=$PW   # setup_salloc_env.sh sets TMPDIR to $SCRATCH/tmp, here and in the job (--export=ALL): so no temporary file outside PW
export GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null
clean() {   # clean <when>: the clone is at C, holds exactly the pinned files, and nothing else was written into it
  local h st n
  h=$(git -C "$W" rev-parse HEAD) && st=$(git -C "$W" status --porcelain --ignored --untracked-files=all) || stop "could not read the clone"
  [ "$h" = "$C" ] && [ -z "$st" ] || stop "$1: the clone is not clean at $C: $st"
  ( cd "$W" && sha256sum -c --quiet --strict "$PW/code.sha256" ) || stop "$1: a code file is not the pinned one"
  n=$(cd "$W" && find . -path ./.git -prune -o -type f -print | wc -l) && [ "$n" -eq "$(wc -l < "$PW/code.sha256")" ] || stop "$1: the clone holds [$n] files"
}
clean "before anything is written"
job_env() { source "$W/setup_salloc_env.sh" > "$PW/logs/env-$1.log" 2>&1; [ "$(python3 -c 'import sys; print(sys.prefix)')" = "$ENVP" ]; }
env=$(job_env versions-main && python3 -c 'import sys, numpy, scipy, lightgbm; print("python", sys.version.split()[0], "numpy", numpy.__version__, "lightgbm", lightgbm.__version__)') \
  || stop "the job's Python is not $ENVP's, or lacks numpy, scipy or lightgbm"
echo "$env"
[ "$env" = "$ENV_WANT" ] || stop "the environment is not version 2's central's: $ENV_WANT"
mt() { ( job_env "mt2-$1-main" && cd "$W" && python3 -B nd-unfolding/missed_event_2/mt2_probe.py "$@" ); }
[ "$(grep -vc '^#' "$OUT/queues/main.tsv")" = 206 ] || stop "the main queue is not 206 runs"
mt preflight --run-dir "$OUT" --job main || stop "the job's own first check: the pins, the stage record, the ratio files or the queue"
( cd "$OUT" && sha256sum manifest.json queues/main.tsv ) || stop "the run folder's files"
lim=$(mt limit main) && [ "0$lim" = "$TL" ] || stop "mt2_probe.py's limit is [$lim], not $TL"
clean "before the submission"
sq=$(squeue --me -h -o '%i %j %T') || stop "squeue failed"
fenced
SENT=1
b=$(sbatch --parsable --hold -A "$ACC" -C cpu -N 1 --exclusive --no-requeue --licenses=scratch -q regular -t "$TL" -J "$J" --chdir "$PW" \
      -o "$PW/logs/job-%j.out" -e "$PW/logs/job-%j.err" "$W/nd-unfolding/missed_event_2/sbatch_mt2.sh" main "$W" "$C" "$OUT") \
  || stop "sbatch failed and printed [$b]"         # JOB is still empty here and on the next line, so stop cancels by name
b=${b%%;*}; [[ $b =~ ^[0-9]+$ ]] || stop "sbatch printed [$b]"
JOB=$b
echo "$JOB" > "$PW/main.jobid" || stop "main.jobid"
kv=$(scontrol show job "$JOB") || stop "scontrol"; kv=" $(tr '\n' ' ' <<< "$kv") "
for w in "JobId=$JOB" "JobName=$J" "Account=$ACC" "TimeLimit=$TL" "JobState=PENDING"; do [[ $kv == *" $w "* ]] || stop "job $JOB does not show $w"; done
[[ $kv =~ \ QOS=regular(_[01])?\  ]] && [[ $kv =~ \ NumNodes=1(-1)?\  ]] && [[ $kv =~ \ Reason=JobHeld(User)?\  ]] && [[ $kv != *" ArrayJobId="* ]] \
  || stop "job $JOB is not one held regular CPU node"
scontrol release "$JOB" || stop "release $JOB"
trap '' PIPE TERM INT HUP
echo "$JOB|$J|PENDING"                             # sacct's form, for cov2d's register step
echo "SUBMITTED job=$JOB PW=$PW"
echo "end=$(date -u +%FT%TZ) rc=0"
exit 0
