python3 - "$OUT/log-dry2/DONE" <<'EOF' || stop "the dry job's receipt doesn't say that every run ended and the controls passed"
import json, sys
d = json.load(open(sys.argv[1]))
sys.exit(not (d.get("job") == "dry2" and d.get("tasks") == d.get("ended") == 14 and d.get("controls_pass") is True))
EOF
[ -s "$OUT/rates.json" ] && [ -s "$OUT/stage.json" ] || stop "the dry job's times or stage record is missing"
( cd "$PW" && sha256sum -c --quiet --strict sent.sha256 ) || stop "a file that the dry job's step sent has changed"
export SCRATCH=$PW   # setup_salloc_env.sh sets TMPDIR to $SCRATCH/tmp, here and in the jobs (--export=ALL): so no temporary file outside PW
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
# The check's tests, with their folder in memory. A failure is printed whole: the folder is deleted.
TT=$(mktemp -d "$SHM/lt139-test.XXXXXX") || { TT=; stop "mktemp"; }
t=test_rule_probe; n=23; log=$PW/logs/$t.log; t0=$SECONDS
( job_env "$t" || { echo "the job's Python did not start; its setup said:"; cat "$PW/logs/env-$t.log"; exit 97; }
  export TMPDIR=$TT OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
  cd "$W/nd-unfolding/larger_trees" && timeout 400 python3 -B "$PW/run_tests.py" "$t" ) > "$log" 2>&1
rc=$?; last=$(tail -n 1 "$log")
echo "TEST $t rc=$rc seconds=$((SECONDS - t0)): $(sed -n '/^Ran /p' "$log") $last"
if ! { [ "$rc" -eq 0 ] && grep -q "^Ran $n tests " "$log" && [ "$last" = OK ]; }; then
  echo "== $t: the end of its log (rc=$rc; 124: over 400 s)"; tail -n 300 "$log"; stop "not passed: $t; nothing was submitted"; fi
rm -rf -- "$TT"; TT=
clean "after the tests"
py() { local p=$1; shift; ( job_env "$p-$1" && cd "$W" && python3 -B "nd-unfolding/larger_trees/$p.py" "$@" ); }
mkdir "$OR" && MADE=1 && cp "$PW/fence.txt" "$OUT/rates.json" "$OR/" || stop "the check's run folder"
py rule_probe manifest --run-dir "$OR" && py rule_probe tasks --run-dir "$OR" || stop "the check's manifest or queue"
[ "$(grep -vc '^#' "$OR/queues/check.tsv")" = 80 ] && [ "$(grep -vc '^#' "$OUT/queues/mainA.tsv")" = 32 ] || stop "a queue is not 80 or 32 runs"
( cd "$PW" && sha256sum run/manifest.json run/queues/mainA.tsv rule/fence.txt rule/rates.json rule/manifest.json rule/queues/check.tsv ) || stop "the run folders' files"
lim=$(py lt_probe limit mainA) && [ "0$lim" = "$TLA" ] || stop "lt_probe.py's limit is [$lim], not $TLA"
lim=$(py rule_probe limit) && [ "0$lim" = "$TLR" ] || stop "rule_probe.py's limit is [$lim], not $TLR"
clean "before the submission"
sq=$(squeue --me -h -o '%i %j %T') || stop "squeue failed"
fenced
SENT=1; IDS=
submit() {   # submit <name> <limit> <job script and its arguments>: one held job, read back; its number is added to IDS
  local j=$1 tl=$2 b kv w; shift 2
  b=$(sbatch --parsable --hold -A "$ACC" -C cpu -N 1 --exclusive --no-requeue --licenses=scratch -q regular -t "$tl" -J "$j" --chdir "$PW" \
        -o "$PW/logs/job-%j.out" -e "$PW/logs/job-%j.err" "$@") || stop "sbatch failed for $j and printed [$b]"
  b=${b%%;*}; [[ $b =~ ^[0-9]+$ ]] || stop "sbatch printed [$b] for $j"
  kv=$(scontrol show job "$b") || stop "scontrol"; kv=" $(tr '\n' ' ' <<< "$kv") "
  for w in "JobId=$b" "JobName=$j" "Account=$ACC" "TimeLimit=$tl" "JobState=PENDING"; do [[ $kv == *" $w "* ]] || stop "job $b does not show $w"; done
  [[ $kv =~ \ QOS=regular(_[01])?\  ]] && [[ $kv =~ \ NumNodes=1(-1)?\  ]] && [[ $kv =~ \ Reason=JobHeld(User)?\  ]] && [[ $kv != *" ArrayJobId="* ]] \
    || stop "job $b is not one held regular CPU node"
  IDS="$IDS $b"
}
submit "$JA" "$TLA" "$W/nd-unfolding/larger_trees/sbatch_lt.sh" mainA "$W" "$C" "$OUT"
submit "$JR" "$TLR" "$W/nd-unfolding/larger_trees/sbatch_rule.sh" "$W" "$C" "$OR"
read -r a r <<< "$IDS"
printf '%s %s\n%s %s\n' "$JA" "$a" "$JR" "$r" > "$PW/main.jobid" || stop "main.jobid"
scontrol release "$a" && scontrol release "$r" || stop "release $a $r"
trap '' PIPE TERM INT HUP
printf '%s|%s|PENDING\n' "$a" "$JA" "$r" "$JR"      # sacct's form, for cov2d's register step
echo "SUBMITTED jobs=$a,$r PW=$PW"
echo "end=$(date -u +%FT%TZ) rc=0"
exit 0
