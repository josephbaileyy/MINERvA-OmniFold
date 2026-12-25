#!/bin/bash
# The test with true weights at 139.57 MeV (truew139): job.sh <PW> <first|tilt|splits>, one exclusive CPU node on m5425. It runs that job's lines
# of tasks-truew139.tsv, eight at a time, 32 CPUs and 56 GB each, as small139's job.sh does. Each line is one step: `job.sh <PW> <job> <name>`.
# Then the controls: t3p139_probe.py compare. The first job makes status/first-passed only if every step and every control passed; the two others
# refuse to start without it. It writes only under <PW>, and prints names, times and the controls' answers, no measured value.
umask 077
PW=$1; JOB=${2:-}; I=${3:-}
ENVP=/global/homes/j/josephrb/.conda/envs/root_6_28
CONDA=/global/common/software/nersc/pe/conda/24.10.0/Miniforge3-24.7.1-0/bin/conda
C=d1bf1b40087ec468de7bde3d498d0d22eb55f648        # main with t3p139_probe.py (README, "Commit")
LANES=8
PAIRS=/pscratch/sd/j/josephrb/joint139setup-20261224T001458Z/run/pairs/gibuu_cv-half   # closed: only `compare` opens them
ENV_WANT="python 3.11.14 numpy 1.26.4 lightgbm 4.6.0"  # what v2's central ran with (README, "Environment")
[[ $PW =~ ^/pscratch/sd/j/josephrb/truew139-[0-9]{8}T[0-9]{6}Z$ ]] && [ -d "$PW" ] || { echo "STOP bad PW [$PW]"; exit 2; }
W=$PW/code; PROG=nd-unfolding/tier3/t3p139_probe.py
case "$JOB" in first) NTASK=8 ;; tilt) NTASK=8 ;; splits) NTASK=20 ;; *) echo "STOP bad job [$JOB]"; exit 2 ;; esac
if [ -n "$I" ]; then                               # one step: the line with this name
  line=$(awk -F'\t' -v j="$JOB" -v n="$I" '$1 == n && $2 == j' "$PW/tasks-truew139.tsv")
  IFS=$'\t' read -r -a a <<< "$line"
  name=${a[0]}
  [ "${#a[@]}" -eq 5 ] && [[ $line != *$'\n'* ]] && [[ $name =~ ^t3p_[A-Za-z0-9_]+$ ]] || { echo "STOP [$I] is not one step of $JOB"; exit 2; }
  t0=$(date +%s)
  cd "$W" && python3 -B "$PROG" run --run-dir "$PW/run" --arm "${a[2]}" --truth "${a[3]}" --split "${a[4]}" \
    > "$PW/logs/task-$name.out" 2> "$PW/logs/task-$name.err"
  rc=$?
  echo "$name rc=$rc seconds=$(( $(date +%s) - t0 ))" > "$PW/status/$name"
  exit "$rc"
fi
export HOME=/global/homes/j/josephrb
cd "$PW" || exit 2
if [ "$JOB" = first ]; then mkdir status || { echo "STOP $PW/status exists: this run has already started"; exit 2; }
else [ -f status/first-passed ] && sha256sum -c --quiet --strict products-first.sha256 || { echo "STOP the first job has not passed, or one of its products changed"; exit 2; }; fi
mkdir "tmp-$JOB" || { echo "STOP mkdir under $PW"; exit 2; }
echo "part=$JOB host=$(hostname) job=${SLURM_JOB_ID:-none} start=$(date -u +%FT%TZ)"
same() {   # the sent files, the code copy and its commit are still what the login step checked
  local st h
  sha256sum -c --quiet --strict sent.sha256 || { echo "STOP a sent file changed"; return 1; }
  h=$(git -C "$W" rev-parse HEAD) && st=$(git -C "$W" status --porcelain) && [ "$h" = "$C" ] && [ -z "$st" ] \
    || { echo "STOP the code copy is not clean at $C"; return 1; }
  ( cd "$W" && sha256sum -c --quiet --strict "$PW/code.sha256" ) || { echo "STOP a code file changed"; return 1; }
}
same || exit 2
hook=$("$CONDA" shell.bash hook) && eval "$hook" && conda activate "$ENVP" || { echo "STOP conda"; exit 2; }
unset PYTHONPATH PYTHONHOME PYTHONSTARTUP PYTHONUSERBASE PYTHONINSPECT PYTHONEXECUTABLE
export PYTHONDONTWRITEBYTECODE=1 PYTHONNOUSERSITE=1 PYTHONUNBUFFERED=1 TMPDIR=$PW/tmp-$JOB
export OMP_NUM_THREADS=32 OPENBLAS_NUM_THREADS=4      # as the joint test's jobs, which made the five comparison files (joint139/job139.sh)
[ "$(python3 -I -c 'import sys; print(sys.prefix)')" = "$ENVP" ] || { echo "STOP python3 is not $ENVP's"; exit 2; }
env=$(python3 -I -c 'import sys, numpy, lightgbm, ROOT; print("python", sys.version.split()[0], "numpy", numpy.__version__, "lightgbm", lightgbm.__version__)') \
  || { echo "STOP numpy, lightgbm or ROOT does not import"; exit 2; }
echo "$env"
[ "$env" = "$ENV_WANT" ] || { echo "STOP the environment is not v2's central's: $ENV_WANT"; exit 2; }
names=$(awk -F'\t' -v j="$JOB" '$2 == j {print $1}' tasks-truew139.tsv)
[ "$(wc -l <<< "$names")" -eq "$NTASK" ] || { echo "STOP $JOB does not have $NTASK lines"; exit 2; }
for name in $names; do
  while [ "$(jobs -rp | wc -l)" -ge "$LANES" ]; do sleep 5; done
  srun --exact --nodes=1 --ntasks=1 --cpus-per-task=32 --mem=56G bash "$PW/job.sh" "$PW" "$JOB" "$name" &
done
wait
rc=0
for name in $names; do
  s=$(cat "status/$name" 2>/dev/null) || s="$name rc=none seconds=none"
  echo "TASK $s"; [[ $s == *" rc=0 "* ]] || rc=1
done
same || rc=9
files=$(awk -F'\t' -v j="$JOB" '$2 == j {print "run/runs/" $3 "/" $4 "/" $1 ".npz"}' tasks-truew139.tsv)
if [ "$rc" -eq 0 ]; then                           # C-PAIR (the first job), C-X and C-ZERO: one line per file and control
  ( set -C; sha256sum $files > "products-$JOB.sha256" ) || rc=8
  p=(); [ "$JOB" != first ] || p=(--pairs "$PAIRS")
  ( cd "$W" && python3 -B "$PROG" compare --run-dir "$PW/run" --job "$JOB" "${p[@]}" ) || { rc=7; echo "STOP a control did not pass"; }
  sha256sum -c --quiet --strict products-first.sha256 || { rc=8; echo "STOP a product changed"; }
else echo "NOT COMPARED: a step failed or a file changed"; fi
[ "$rc" -ne 0 ] || echo "job=${SLURM_JOB_ID:-none} $(date -u +%FT%TZ)" > "status/$JOB-passed" || rc=9
echo "TRUEW139 part=$JOB rc=$rc end=$(date -u +%FT%TZ)"
exit "$rc"
