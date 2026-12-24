cp "$PW/fence.txt" "$OUT/fence.txt" || stop "fence.txt"   # sbatch_cause.sh reads it before it writes or runs anything
if [ "$TRUTH" = none ]; then [ ! -e "$PW/truth.b64" ] || stop "a truth table was sent, but none is declared"
else base64 -d "$PW/truth.b64" > "$OUT/truth.json" && [ "$(sha256sum < "$OUT/truth.json")" = "$TRUTH  -" ] || stop "the truth table"; fi
# The code copy: one sparse clone of exactly the files in code.sha256, no user or system git config, no hooks.
export GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null
gv=$(git --version) || stop "git --version"
[[ $gv =~ ^git\ version\ ([0-9]+)\.([0-9]+) ]] && [ $(( BASH_REMATCH[1] * 1000 + BASH_REMATCH[2] )) -ge 2036 ] || stop "git [$gv] is not 2.36 or later"
git -c core.hooksPath=/dev/null clone --quiet --no-checkout "$URL" "$W" || stop "clone"
sed 's,^[0-9a-f]\{64\}  ,/,' "$PW/code.sha256" | git -C "$W" -c core.hooksPath=/dev/null sparse-checkout set --no-cone --no-sparse-index --stdin \
  && git -C "$W" -c core.hooksPath=/dev/null checkout --quiet --detach "$C" || stop "checkout"
clean() {   # clean <when>: the clone is at C, holds exactly the pinned files, and nothing else was written into it
  local h st n
  h=$(git -C "$W" rev-parse HEAD) && st=$(git -C "$W" status --porcelain --ignored --untracked-files=all) || stop "could not read the clone"
  [ "$h" = "$C" ] && [ -z "$st" ] || stop "$1: the clone is not clean at $C: $st"
  ( cd "$W" && sha256sum -c --quiet --strict "$PW/code.sha256" ) || stop "$1: a code file is not the pinned one"
  n=$(cd "$W" && find . -path ./.git -prune -o -type f -print | wc -l) && [ "$n" -eq "$(wc -l < "$PW/code.sha256")" ] || stop "$1: the clone holds [$n] files"
}
clean "after the checkout"
ni=$(set -o pipefail; find "$W" -xdev | wc -l) || stop "count the clone's files"
echo "clone head=$C clean, files and folders=$ni cap=$INODE_CAP"
[ "$ni" -le "$INODE_CAP" ] || stop "the clone holds $ni files, over $INODE_CAP"
# Size only: nothing here opens an input, and nothing here looks at CFS. The job checks every sha256 when it stages. The recoil pair may be gone
# from pscratch: then the job takes the preserved copy.
while read -r need f; do
  if [ -f "$f" ]; then stat -L -c 'input bytes=%s %n' "$f" || stop "stat $f"
  elif [ "$need" = optional ]; then echo "input ABSENT $f: the job tries its second place"
  else stop "no input $f"; fi
done < "$PW/inputs.txt"
# The job's own Python, set up as sbatch_cause.sh sets it up; then the test file, with its folder in memory.
TT=$(mktemp -d "$SHM/cause-test.XXXXXX") || { TT=; stop "mktemp"; }
job_env() { source "$W/setup_salloc_env.sh" > "$PW/logs/env-$1.log" 2>&1; [ "$(python3 -c 'import sys; print(sys.prefix)')" = "$ENVP" ]; }
env=$(job_env versions && python3 -c 'import sys, numpy, lightgbm; print("python", sys.version.split()[0], "numpy", numpy.__version__, "lightgbm", lightgbm.__version__)') \
  || stop "the job's Python is not $ENVP's, or lacks numpy or lightgbm"
echo "$env"
[ "$env" = "$ENV_WANT" ] || stop "the environment is not version 2's central's: $ENV_WANT"
log=$PW/logs/test_cause_run.log; t0=$SECONDS
( job_env tests || { echo "the job's Python did not start; its setup said:"; cat "$PW/logs/env-tests.log"; exit 97; }
  export TMPDIR=$TT OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
  cd "$W/nd-unfolding/cause_run" \
    && timeout 300 python3 -B "$W/docs/orchestration/state/measurement-paper/5d-community-20261024/missed-event-20261222/launch/run_tests.py" test_cause_run ) > "$log" 2>&1
rc=$?; last=$(tail -n 1 "$log")
echo "TEST rc=$rc seconds=$((SECONDS - t0)): $(sed -n '/^Ran /p' "$log") $last"
if ! { [ "$rc" -eq 0 ] && grep -q "^Ran $NTEST tests " "$log" && [ "$last" = OK ]; }; then
  grep -E '^(FAIL|ERROR|UNEXPECTED SUCCESS): ' "$log" || echo "no failed test is named: rc=$rc (124: over 300 s)"
  if grep -q '^======' "$log"; then sed -n '/^======/,$p' "$log" | head -n 3000; else tail -n 150 "$log"; fi
  stop "the tests did not pass; nothing was submitted"
fi
rm -rf -- "$TT"; TT=
clean "after the tests"
lim=$(job_env limit && python3 -B "$W/nd-unfolding/cause_run/cause_run.py" limit --form "$FORM") && [ "$lim" = "$TL" ] || stop "cause_run.py's limit is [$lim], not $TL"
clean "before the submission"
sq=$(squeue --me -h -o '%i %j %T') || stop "squeue failed"
fenced "$FENCE"
SENT=1
b=$(sbatch --parsable --hold -A "$ACC" -C cpu -N 1 --exclusive --no-requeue --licenses=scratch,cfs -q regular -t "$TL" -J "$J" --chdir "$PW" \
      -o "$PW/logs/job-%j.out" -e "$PW/logs/job-%j.err" "$W/nd-unfolding/cause_run/sbatch_cause.sh" "$W" "$C" "$OUT" "$FORM" "$TRUTH") \
  || stop "sbatch failed and printed [$b]"         # JOB is still empty here and on the next line, so stop cancels by name
b=${b%%;*}; [[ $b =~ ^[0-9]+$ ]] || stop "sbatch printed [$b]"
JOB=$b
echo "$JOB" > "$PW/job.jobid" || stop "job.jobid"
kv=$(scontrol show job "$JOB") || stop "scontrol"; kv=" $(tr '\n' ' ' <<< "$kv") "
for w in "JobId=$JOB" "JobName=$J" "Account=$ACC" "TimeLimit=$TL" "JobState=PENDING"; do [[ $kv == *" $w "* ]] || stop "job $JOB does not show $w"; done
[[ $kv =~ \ QOS=regular(_[01])?\  ]] && [[ $kv =~ \ NumNodes=1(-1)?\  ]] && [[ $kv =~ \ Reason=JobHeld(User)?\  ]] && [[ $kv != *" ArrayJobId="* ]] \
  || stop "job $JOB is not one held regular CPU node"
scontrol release "$JOB" || stop "release $JOB"
trap '' PIPE TERM INT HUP
echo "$JOB|$J|PENDING"                             # sacct's form, for cov2d's register step
echo "SUBMITTED job=$JOB PW=$PW form=$FORM truth=$TRUTH"
echo "end=$(date -u +%FT%TZ) rc=0"
exit 0
