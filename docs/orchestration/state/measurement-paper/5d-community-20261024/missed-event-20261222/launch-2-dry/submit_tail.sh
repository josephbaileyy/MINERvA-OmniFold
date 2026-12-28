cp "$PW/fence.txt" "$OUT/fence.txt" || stop "fence.txt"   # sbatch_mt2.sh reads it before it copies, writes or runs anything
printf '%s\n' "$OLD" > "$OUT/old-runs.txt" || stop "old-runs.txt"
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
# The five inputs exist. Size only: nothing here opens them. The job checks their sha256 through O_NOATIME before it copies them.
while IFS= read -r f; do [ -f "$f" ] && stat -L -c 'input bytes=%s %n' "$f" || stop "no input $f"; done < "$PW/inputs.txt"
# The four ratio files that aren't in the public repository: into the folder that the program names. One that exists must hold exactly these four.
RT=$P/mt2-ratios-20261225
if [ ! -e "$RT" ] && [ ! -L "$RT" ]; then
  mkdir "$PW/ratios" && ( while read -r _ f; do mv -n -- "$PW/$f" "$PW/ratios/$f" || exit 1; done < "$PW/ratios.sha256" ) && mv -T -n -- "$PW/ratios" "$RT" || stop "the ratio files"
fi
[ -d "$RT" ] && [ ! -L "$RT" ] && ( cd "$RT" && sha256sum -c --quiet --strict "$PW/ratios.sha256" ) && [ "$(find "$RT" -mindepth 1 | wc -l)" -eq 4 ] || stop "$RT does not hold exactly the four ratio files"
echo "ratio files: 4 in $RT, each at its sum"
# The job's own Python, set up as sbatch_mt2.sh sets it up; then the program's tests, with their folder in memory.
TT=$(mktemp -d "$SHM/mt2139-test.XXXXXX") || { TT=; stop "mktemp"; }
job_env() { source "$W/setup_salloc_env.sh" > "$PW/logs/env-$1.log" 2>&1; [ "$(python3 -c 'import sys; print(sys.prefix)')" = "$ENVP" ]; }
env=$(job_env versions && python3 -c 'import sys, numpy, scipy, lightgbm; print("python", sys.version.split()[0], "numpy", numpy.__version__, "lightgbm", lightgbm.__version__)') \
  || stop "the job's Python is not $ENVP's, or lacks numpy, scipy or lightgbm"
echo "$env"
[ "$env" = "$ENV_WANT" ] || stop "the environment is not version 2's central's: $ENV_WANT"
# Each failure is printed whole, with the logs its folder held (run_tests.py): the folders are deleted.
bad=
for t in test_mt2_probe:28; do
  n=${t#*:}; t=${t%:*}; log=$PW/logs/$t.log; t0=$SECONDS
  ( job_env "$t" || { echo "the job's Python did not start; its setup said:"; cat "$PW/logs/env-$t.log"; exit 97; }
    export TMPDIR=$TT OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
    cd "$W/nd-unfolding/missed_event_2" && timeout 500 python3 -B "$PW/run_tests.py" "$t" ) > "$log" 2>&1
  rc=$?; last=$(tail -n 1 "$log")
  echo "TEST $t rc=$rc seconds=$((SECONDS - t0)): $(sed -n '/^Ran /p' "$log") $last"
  [ "$rc" -eq 0 ] && grep -q "^Ran $n tests " "$log" && [ "$last" = OK ] && continue
  bad="$bad $t"
  echo "== $t: the tests that failed"; grep -E '^(FAIL|ERROR|UNEXPECTED SUCCESS): ' "$log" || echo "none is named: rc=$rc (124: over 500 s; the last test named below was running)"
  echo "== $t: their errors, or the end of the log"
  if grep -q '^======' "$log"; then sed -n '/^======/,$p' "$log" | head -n 3000; else tail -n 150 "$log"; fi
  if [ "$rc" -eq 124 ]; then echo "== $t: the logs it left"; find "$TT" -type f \( -name '*.log' -o -name STOP -o -name FAILED \) -size +0 -exec tail -v -n 60 {} +; fi
  echo "== END $t"
done
[ -z "$bad" ] || stop "not passed:$bad; nothing was submitted"
rm -rf -- "$TT"; TT=
clean "after the tests"
mt() { ( job_env "mt2-$1" && cd "$W" && python3 -B nd-unfolding/missed_event_2/mt2_probe.py "$@" ); }
mt manifest --run-dir "$OUT" && mt tasks --run-dir "$OUT" || stop "the manifest or the queues"
for j in dry:8 main:206; do [ "$(grep -vc '^#' "$OUT/queues/${j%:*}.tsv")" = "${j#*:}" ] || stop "the ${j%:*} queue is not ${j#*:} tasks"; done
( cd "$OUT" && sha256sum fence.txt old-runs.txt manifest.json queues/*.tsv ) || stop "the run folder's files"
lim=$(mt limit dry) && [ "0$lim" = "$TL" ] || stop "mt2_probe.py's limit is [$lim], not $TL"
clean "before the submission"
sq=$(squeue --me -h -o '%i %j %T') || stop "squeue failed"
fenced
SENT=1
b=$(sbatch --parsable --hold -A "$ACC" -C cpu -N 1 --exclusive --no-requeue --licenses=scratch -q regular -t "$TL" -J "$J" --chdir "$PW" \
      -o "$PW/logs/job-%j.out" -e "$PW/logs/job-%j.err" "$W/nd-unfolding/missed_event_2/sbatch_mt2.sh" dry "$W" "$C" "$OUT") \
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
echo "SUBMITTED job=$JOB PW=$PW"
echo "end=$(date -u +%FT%TZ) rc=0"
exit 0
