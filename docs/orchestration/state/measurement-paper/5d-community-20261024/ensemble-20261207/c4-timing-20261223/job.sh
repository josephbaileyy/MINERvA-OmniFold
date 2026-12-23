#!/bin/bash
# C4's timing fit (c4-timing-20261223): job.sh <ROOT>, on one exclusive GPU node in CPU mode, m3246_g.
# One fit of the largest network (3 layers of 128, 20 epochs) on the rows of one simulated experiment, by smooth_c4_timing.py. It reports seconds only:
# no loss, weight or product is written or printed. First the torch folder is compared with its pinned list, and torch's thread count is printed
# (ruling C4-THREADS-1222: if it isn't 32, MKL_DYNAMIC=FALSE is set; if it still isn't, the job stops).
umask 077; ulimit -c 0
ROOT=$1
ENVP=/global/homes/j/josephrb/.conda/envs/root_6_28
CONDA=/global/common/software/nersc/pe/conda/24.10.0/Miniforge3-24.7.1-0/bin/conda
ENV_WANT="python 3.11.14 numpy 1.26.4 scipy 1.16.3 lightgbm 4.6.0"
TORCH=/global/common/software/m5425/josephrb/torch-2.16.0-cpu-py311
TORCH_WANT="torch 2.16.0+cpu sympy 1.14.0 mpmath 1.3.0"
TORCH_LIST=75e17777f8d19b263b2b4644b849cdd00d9c098fda09d0e5e8499b4b5eaa5f45      # of FILES.sha256, the list of the 4,585 installed files
THREADS=32
[ "$#" -eq 1 ] && [[ $ROOT =~ ^/pscratch/sd/j/josephrb/c4timing-[0-9]{8}T[0-9]{6}Z$ ]] && [ -d "$ROOT" ] || { echo "STOP usage [$*]"; exit 2; }
export HOME=/global/homes/j/josephrb
NCPU=$(env -u OMP_NUM_THREADS -u OMP_THREAD_LIMIT nproc)
echo "host=$(hostname) job=${SLURM_JOB_ID:-none} cpus=$NCPU start=$(date -u +%FT%TZ)"
[[ ${SLURM_JOB_ID:-} =~ ^[0-9]+$ ]] || { echo "STOP not in a Slurm job"; exit 2; }
[ "$NCPU" -ge "$THREADS" ] || { echo "STOP the job may use $NCPU CPUs, not $THREADS"; exit 2; }
end=$(squeue -h -j "$SLURM_JOB_ID" -o %e) && end=$(date -d "$end" +%s) && [[ $end =~ ^[0-9]+$ ]] || { echo "STOP no end time from Slurm"; exit 2; }
cd "$ROOT" && mkdir timing timing/tmp || { echo "STOP mkdir timing: it runs once"; exit 2; }
sha256sum -c --quiet --strict sent.sha256 || { echo "STOP a sent file changed"; exit 2; }
hook=$("$CONDA" shell.bash hook) && eval "$hook" && conda activate "$ENVP" || { echo "STOP conda"; exit 2; }
unset PYTHONPATH PYTHONHOME PYTHONSTARTUP PYTHONUSERBASE PYTHONINSPECT PYTHONEXECUTABLE MKL_DYNAMIC OMP_DYNAMIC KMP_AFFINITY GOMP_CPU_AFFINITY OMP_PROC_BIND OMP_PLACES
export PYTHONDONTWRITEBYTECODE=1 PYTHONNOUSERSITE=1 PYTHONUNBUFFERED=1 TMPDIR=$ROOT/timing/tmp OMP_NUM_THREADS=$THREADS OPENBLAS_NUM_THREADS=$THREADS MKL_NUM_THREADS=$THREADS
[ "$(python3 -I -c 'import sys; print(sys.prefix)')" = "$ENVP" ] || { echo "STOP python3 is not $ENVP's"; exit 2; }
env=$(python3 -I -c 'import sys, numpy, scipy, lightgbm; print("python", sys.version.split()[0], "numpy", numpy.__version__, "scipy", scipy.__version__, "lightgbm", lightgbm.__version__)') \
  || { echo "STOP numpy, scipy or lightgbm does not import"; exit 2; }
echo "$env"; [ "$env" = "$ENV_WANT" ] || { echo "STOP the environment is not $ENV_WANT"; exit 2; }

[ -d "$TORCH" ] && [ ! -L "$TORCH" ] || { echo "STOP no $TORCH: torch is not installed"; exit 2; }
odd=$(find "$TORCH" ! -type f ! -type d) && [ -z "$odd" ] || { echo "STOP the torch folder holds something that is neither a file nor a folder"; exit 2; }     # the list sees files only
list=$(set -o pipefail; cd "$TORCH" && find . -type f -printf '%P\0' | LC_ALL=C sort -z | xargs -0 sha256sum | sha256sum) || { echo "STOP the torch folder can't be read"; exit 2; }
echo "torch folder: sha256 of its list of files ${list%% *}"
[ "${list%% *}" = "$TORCH_LIST" ] || { echo "STOP the torch folder is not the installed one"; exit 2; }
export PYTHONPATH=$TORCH
have=$(python3 -c 'import torch; from importlib.metadata import version as v; print("torch", torch.__version__, "sympy", v("sympy"), "mpmath", v("mpmath"))') || { echo "STOP torch does not import"; exit 2; }
echo "$have"; [ "$have" = "$TORCH_WANT" ] || { echo "STOP the torch folder does not have $TORCH_WANT"; exit 2; }
threads() { python3 -c 'import torch; print(torch.get_num_threads())'; }
n=$(threads); echo "torch.get_num_threads() = $n without MKL_DYNAMIC"
if [ "$n" != "$THREADS" ]; then
  export MKL_DYNAMIC=FALSE; n=$(threads); echo "torch.get_num_threads() = $n with MKL_DYNAMIC=FALSE"
  [ "$n" = "$THREADS" ] || { echo "STOP torch uses $n threads, not $THREADS: to the director"; exit 2; }
fi

IFS=$'\t' read -r -a a < timing.args
left=$((end - 60 - $(date +%s))); [ "$left" -gt 0 ] || { echo "STOP no time left"; exit 2; }
echo "the timing program starts $(date -u +%FT%TZ); it reads the inputs first"
timeout -k 20 "$left" python3 -B repo/nd-unfolding/smooth_c4_timing.py "${a[@]//@ROOT@/$ROOT}" --out "$ROOT/timing/timing.json"; rc=$?
sha256sum -c --quiet --strict sent.sha256 || { echo "STOP a sent file changed during the job"; rc=3; }
[ "$rc" -ne 124 ] && [ "$rc" -ne 137 ] || echo "cut off by the time limit $(date -u +%FT%TZ), while reading the inputs or in the fit"
[ "$rc" -ne 0 ] || [ -f timing/timing.json ] || { echo "STOP no timing.json"; rc=3; }
echo "C4-TIMING rc=$rc end=$(date -u +%FT%TZ)"
exit "$rc"
