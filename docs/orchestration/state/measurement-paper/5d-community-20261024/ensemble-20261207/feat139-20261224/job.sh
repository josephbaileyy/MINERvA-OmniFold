#!/bin/bash
# Added features and a changed resolution at 139.57 MeV (feat139-20261224): job.sh <PW>, one whole CPU node on m5425. It runs
# nd-unfolding/features139/features_139.py once: both controls, the checks without training, then eight unfoldings, four side by side.
# It writes only under <PW>. <PW>/out holds the results. This log names the unfoldings that run and why a run stopped, so the fetch publishes only lines of known form.
umask 077
PW=$1
ENVP=/global/homes/j/josephrb/.conda/envs/root_6_28
CONDA=/global/common/software/nersc/pe/conda/24.10.0/Miniforge3-24.7.1-0/bin/conda
C=@C@
ENV_WANT="python 3.11.14 numpy 1.26.4 lightgbm 4.6.0"  # what version 2's central ran with
[[ $PW =~ ^/pscratch/sd/j/josephrb/feat139-[0-9]{8}T[0-9]{6}Z$ ]] && [ -d "$PW" ] || { echo "STOP bad PW [$PW]"; exit 2; }
W=$PW/code
export HOME=/global/homes/j/josephrb
cd "$PW" && mkdir tmp || { echo "STOP mkdir under $PW"; exit 2; }
echo "host=$(hostname) job=${SLURM_JOB_ID:-none} cpus=$(nproc) start=$(date -u +%FT%TZ)"
same() {   # the sent files and the code copy are still what the login step checked
  local st h
  sha256sum -c --quiet --strict sent.sha256 || { echo "STOP a sent file changed"; return 1; }
  h=$(git -C "$W" rev-parse HEAD) && st=$(git -C "$W" status --porcelain) && [ "$h" = "$C" ] && [ -z "$st" ] \
    || { echo "STOP the code copy is not clean at $C"; return 1; }
}
same || exit 2
hook=$("$CONDA" shell.bash hook) && eval "$hook" && conda activate "$ENVP" || { echo "STOP conda"; exit 2; }
unset PYTHONPATH PYTHONHOME PYTHONSTARTUP PYTHONUSERBASE PYTHONINSPECT PYTHONEXECUTABLE
export PYTHONDONTWRITEBYTECODE=1 PYTHONNOUSERSITE=1 PYTHONUNBUFFERED=1 TMPDIR=$PW/tmp OMP_NUM_THREADS=32 OPENBLAS_NUM_THREADS=4
[ "$(python3 -I -c 'import sys; print(sys.prefix)')" = "$ENVP" ] || { echo "STOP python3 is not $ENVP's"; exit 2; }
env=$(python3 -I -c 'import sys, numpy, lightgbm; print("python", sys.version.split()[0], "numpy", numpy.__version__, "lightgbm", lightgbm.__version__)') \
  || { echo "STOP numpy or lightgbm does not import"; exit 2; }
echo "$env"
[ "$env" = "$ENV_WANT" ] || { echo "STOP the environment is not version 2's: $ENV_WANT"; exit 2; }
{ read -r _ npz; read -r _ bkg; read -r _ ratio; } < inputs.sha256
python3 -B "$W/nd-unfolding/features139/features_139.py" run --npz "$npz" --bkg "$bkg" --ratio "$ratio" --out "$PW/out"
rc=$?
same || rc=9
[ ! -d out ] || (cd out && LC_ALL=C && sha256sum -- *) > products.sha256 || rc=9
echo "FEAT139 rc=$rc end=$(date -u +%FT%TZ)"
exit "$rc"
