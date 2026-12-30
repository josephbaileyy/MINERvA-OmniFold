#!/bin/bash
# Resamplings of parts of two nominal pseudo-experiments at 139.57 MeV (parts139-20261229): job.sh <PW>, one exclusive CPU node on m5425. It runs
# the 65 lines of tasks-139.tsv, eight at a time, 32 CPUs and 56 GB each, as the 135 MeV runs did (nd-unfolding/s5c_steps.sh).
# Each line is one step: `job.sh <PW> <line>`. It writes only under <PW>, and prints no measured value.
umask 077
PW=$1; I=${2:-}
ENVP=/global/homes/j/josephrb/.conda/envs/root_6_28
CONDA=/global/common/software/nersc/pe/conda/24.10.0/Miniforge3-24.7.1-0/bin/conda
C=1a08792570e688c0ff428a5d0c57848559b49531        # the producer commit (README, "Producer")
X=nd-unfolding      # where the four programs are that this commit lacks
NTASK=65; LANES=8
ENV_WANT="python 3.11.14 numpy 1.26.4 lightgbm 4.6.0"  # what v2's central ran with (README, "Environment")
[[ $PW =~ ^/pscratch/sd/j/josephrb/parts139-[0-9]{8}T[0-9]{6}Z$ ]] && [ -d "$PW" ] || { echo "STOP bad PW [$PW]"; exit 2; }
W=$PW/code
if [ -n "$I" ]; then                               # one step: line I (from 0) of the list
  [[ $I =~ ^[0-9]+$ ]] && [ "$I" -lt "$NTASK" ] || { echo "STOP bad line [$I]"; exit 2; }
  line=$(sed -n "$((I + 1))p" "$PW/tasks-139.tsv"); line=${line//@PW@/$PW}
  IFS=$'\t' read -r -a a <<< "$line"
  name=${a[0]}; entry=${a[1]}
  [[ $name =~ ^[A-Za-z0-9_]+$ ]] && [ "$entry" = entry_parts.py ] || { echo "STOP line $I is not a task"; exit 2; }
  t0=$(date +%s)
  cd "$W" && python3 -B "$W/nd-unfolding/mnv_guarded_run.py" --expect-root "$W" --inventory "$PW/inventory/$name.jsonl" \
    --label "parts139:$name" -- "$W/$X/$entry" "${a[@]:2}" > "$PW/logs/task-$name.out" 2> "$PW/logs/task-$name.err"
  rc=$?
  echo "$name rc=$rc seconds=$(( $(date +%s) - t0 ))" > "$PW/status/$name"
  exit "$rc"
fi
export HOME=/global/homes/j/josephrb
cd "$PW" && mkdir tmp status inventory out || { echo "STOP mkdir under $PW"; exit 2; }
echo "host=$(hostname) job=${SLURM_JOB_ID:-none} start=$(date -u +%FT%TZ)"
same() {   # the sent files, the code copy and its commit are still what the login step checked
  local st h
  sha256sum -c --quiet --strict sent.sha256 || { echo "STOP a sent file changed"; return 1; }
  h=$(git -C "$W" rev-parse HEAD) && st=$(git -C "$W" status --porcelain --untracked-files=all) && [ "$h" = "$C" ] && [ "$st" = "$(cat added.txt)" ] \
    || { echo "STOP the code copy is not clean at $C"; return 1; }
  ( cd "$W" && sha256sum -c --quiet --strict "$PW/code.sha256" ) || { echo "STOP a code file changed"; return 1; }
}
same || exit 2
grep -E '  (entry_parts|boot_parts|noatime139|part_replica)\.py$' sent.sha256
hook=$("$CONDA" shell.bash hook) && eval "$hook" && conda activate "$ENVP" || { echo "STOP conda"; exit 2; }
unset PYTHONPATH PYTHONHOME PYTHONSTARTUP PYTHONUSERBASE PYTHONINSPECT PYTHONEXECUTABLE
export PYTHONDONTWRITEBYTECODE=1 PYTHONNOUSERSITE=1 PYTHONUNBUFFERED=1 TMPDIR=$PW/tmp
[ "$(python3 -I -c 'import sys; print(sys.prefix)')" = "$ENVP" ] || { echo "STOP python3 is not $ENVP's"; exit 2; }
env=$(python3 -I -c 'import sys, numpy, lightgbm, ROOT; print("python", sys.version.split()[0], "numpy", numpy.__version__, "lightgbm", lightgbm.__version__)') \
  || { echo "STOP numpy, lightgbm or ROOT does not import"; exit 2; }
echo "$env"
[ "$env" = "$ENV_WANT" ] || { echo "STOP the environment is not v2's central's: $ENV_WANT"; exit 2; }
for ((i = 0; i < NTASK; i++)); do
  while [ "$(jobs -rp | wc -l)" -ge "$LANES" ]; do sleep 5; done
  srun --exact --nodes=1 --ntasks=1 --cpus-per-task=32 --mem=56G bash "$PW/job.sh" "$PW" "$i" &
done
wait
rc=0
for ((i = 1; i <= NTASK; i++)); do
  name=$(sed -n "${i}p" tasks-139.tsv | cut -f1)
  s=$(cat "status/$name" 2>/dev/null) || s="$name rc=none seconds=none"
  echo "TASK $s"; [[ $s == *" rc=0 "* ]] || rc=1
done
same || rc=9
python3 -I -B check139.py "$PW"; c=$?
if [ "$c" -eq 0 ]; then                             # all passed: one archive with their list. The single files stay
  ( set -C; tar --create --file=- --format=ustar --no-recursion products.sha256 $(cut -c67- products.sha256) > products.tar && sha256sum products.tar > products.tar.sha256 ) \
    && echo "PACKED" || { echo "BAD the archive could not be written"; c=4; }
fi
[ "$c" -eq 0 ] || [ "$rc" -ne 0 ] || rc=$c
echo "PARTS139 rc=$rc end=$(date -u +%FT%TZ)"
exit "$rc"
