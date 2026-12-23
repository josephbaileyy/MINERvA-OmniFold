#!/bin/bash
# The freeze gate of smooth_candidate.py and fs4_sm_entry.py (freeze-gate-20261223): job.sh <PW>, one exclusive CPU node on m5425.
# The cheap check; then the runs G1 to G7 of runs.tsv at once, each a Slurm step with 32 CPUs and 64 GB (G6: 96 GB); then the two runs that must
# be refused; then freeze_gate_check.py. It writes only under <PW>. A run's own output holds refinement numbers of its candidate, so
# it stays in runs/<run>/stdout and is never printed (settings are fixed before any result is seen).
# One run is `job.sh <PW> <run>`.
umask 077; ulimit -c 0
PW=$1; ONE=${2:-}
ENVP=/global/homes/j/josephrb/.conda/envs/root_6_28
CONDA=/global/common/software/nersc/pe/conda/24.10.0/Miniforge3-24.7.1-0/bin/conda
ENV_WANT="python 3.11.14 numpy 1.26.4 lightgbm 4.6.0"
[[ $PW =~ ^/pscratch/sd/j/josephrb/freezegate-[0-9]{8}T[0-9]{6}Z$ ]] && [ -d "$PW" ] || { echo "STOP bad PW [$PW]"; exit 2; }
if [ -n "$ONE" ]; then
  line=$(awk -F'\t' -v n="$ONE" '$1 == n' "$PW/runs.tsv"); line=${line//@PW@/$PW}
  IFS=$'\t' read -r -a a <<< "$line"               # run, limit in seconds, a variable to set or -, program, its arguments
  [ "${#a[@]}" -gt 6 ] && [ "${a[0]}" = "$ONE" ] && [[ ${a[1]} =~ ^[0-9]+$ ]] && [[ ${a[3]} =~ ^(fs4_sm_entry|smooth_candidate)\.py$ ]] \
    || { echo "STOP [$ONE] is not a run"; exit 2; }
  [ "${a[2]}" = - ] || export "${a[2]}"
  r=$PW/runs/$ONE; cd "$PW/repo" || exit 2
  env -u OMP_NUM_THREADS -u OMP_THREAD_LIMIT nproc > "$r/cpus"     # nproc answers OMP_NUM_THREADS if that is set
  FS4_TASK_ID=gate_$ONE /usr/bin/time -v -o "$r/time" timeout -k 30 "${a[1]}" python3 -B "nd-unfolding/${a[3]}" "${a[@]:4}" > "$r/stdout" 2> "$r/stderr"
  echo $? > "$r/rc"
  exit 0
fi
export HOME=/global/homes/j/josephrb
cd "$PW" && mkdir tmp runs || { echo "STOP mkdir under $PW"; exit 2; }
echo "host=$(hostname) job=${SLURM_JOB_ID:-none} start=$(date -u +%FT%TZ)"
sha256sum -c --quiet --strict sent.sha256 || { echo "STOP a sent file changed"; exit 2; }
hook=$("$CONDA" shell.bash hook) && eval "$hook" && conda activate "$ENVP" || { echo "STOP conda"; exit 2; }
unset PYTHONPATH PYTHONHOME PYTHONSTARTUP PYTHONUSERBASE PYTHONINSPECT PYTHONEXECUTABLE
export PYTHONDONTWRITEBYTECODE=1 PYTHONNOUSERSITE=1 PYTHONUNBUFFERED=1 TMPDIR=$PW/tmp OMP_NUM_THREADS=32 OPENBLAS_NUM_THREADS=32 MKL_NUM_THREADS=32
[ "$(python3 -I -c 'import sys; print(sys.prefix)')" = "$ENVP" ] || { echo "STOP python3 is not $ENVP's"; exit 2; }
env=$(python3 -I -c 'import sys, numpy, scipy, lightgbm; print("python", sys.version.split()[0], "numpy", numpy.__version__, "lightgbm", lightgbm.__version__)') \
  || { echo "STOP numpy, scipy or lightgbm does not import"; exit 2; }
echo "$env"; [ "$env" = "$ENV_WANT" ] || { echo "STOP the environment is not $ENV_WANT"; exit 2; }
python3 -I -c 'import scipy; print("scipy", scipy.__version__)'
if grep -q '^G7' runs.tsv; then for v in TRUE FALSE; do   # C4-THREADS-1222 asks for the first; G7 runs with the second
  MKL_DYNAMIC=$v python3 -I -c 'import torch; print("torch", torch.__version__, "threads", torch.get_num_threads())' 2>&1 | tail -n 1 | sed "s/^/MKL_DYNAMIC=$v /"; done; fi
timeout -k 30 240 python3 -I -B gate/cheap_check.py "$PW"; rc=$?
echo "CHEAP-CHECK rc=$rc end=$(date -u +%FT%TZ)"
[ "$rc" -eq 0 ] || { echo "FREEZE-GATE rc=2: the cheap check failed, nothing ran"; exit 2; }
names=$(cut -f1 runs.tsv); mkdir $(sed 's/^/runs\//' <<< "$names") || { echo "STOP mkdir runs"; exit 2; }
launch() {
  local mem=64G; [ "$1" != G6 ] || mem=96G                      # C3' on 10.8 million rows (README, "Time, memory and room")
  srun --exact --nodes=1 --ntasks=1 --cpus-per-task=32 --mem="$mem" bash "$PW/job.sh" "$PW" "$1"
}
for n in $(grep '^G' <<< "$names"); do launch "$n" & done; wait
echo "runs ended $(date -u +%FT%TZ)"
for n in $(grep '^R' <<< "$names"); do launch "$n" & done; wait
for n in $names; do echo "$n: $(cat "runs/$n/cpus") CPUs allowed"; done
sha256sum -c --quiet --strict sent.sha256 || { echo "STOP a sent file changed during the job"; exit 2; }
find runs -type f -name '*.npz' -print0 | sort -z | xargs -0 -r sha256sum > products.sha256
IFS=$'\t' read -r -a c < configs.tsv
python3 -I -B gate/freeze_gate_check.py --root "$PW/runs" --runs runs.tsv --code CODE.json --out verdict.json "${c[@]//@PW@/$PW}"; rc=$?
echo "FREEZE-GATE rc=$rc end=$(date -u +%FT%TZ)"
exit "$rc"
