#!/bin/bash
# The injected W shape at 139.57 MeV (winj139-20261223): job.sh <PW>, 52 CPUs of one shared CPU node on m5425. It runs
# nd-unfolding/winj139/w_injection_139.py once: the control at 135 MeV, and only if that passes, five unfoldings at 139.57 MeV.
# It writes only under <PW>. Its log holds results.
umask 077
PW=$1
ENVP=/global/homes/j/josephrb/.conda/envs/root_6_28
CONDA=/global/common/software/nersc/pe/conda/24.10.0/Miniforge3-24.7.1-0/bin/conda
C=@C@
ENV_WANT="python 3.11.14 numpy 1.26.4 lightgbm 4.6.0"  # what version 2's central ran with
[[ $PW =~ ^/pscratch/sd/j/josephrb/winj139-[0-9]{8}T[0-9]{6}Z$ ]] && [ -d "$PW" ] || { echo "STOP bad PW [$PW]"; exit 2; }
W=$PW/code
export HOME=/global/homes/j/josephrb
cd "$PW" && mkdir tmp || { echo "STOP mkdir under $PW"; exit 2; }
echo "host=$(hostname) job=${SLURM_JOB_ID:-none} start=$(date -u +%FT%TZ)"
same() {   # the sent files and the code copy are still what the login step checked
  local st h
  sha256sum -c --quiet --strict sent.sha256 || { echo "STOP a sent file changed"; return 1; }
  h=$(git -C "$W" rev-parse HEAD) && st=$(git -C "$W" status --porcelain) && [ "$h" = "$C" ] && [ -z "$st" ] \
    || { echo "STOP the code copy is not clean at $C"; return 1; }
}
same || exit 2
hook=$("$CONDA" shell.bash hook) && eval "$hook" && conda activate "$ENVP" || { echo "STOP conda"; exit 2; }
unset PYTHONPATH PYTHONHOME PYTHONSTARTUP PYTHONUSERBASE PYTHONINSPECT PYTHONEXECUTABLE
export PYTHONDONTWRITEBYTECODE=1 PYTHONNOUSERSITE=1 PYTHONUNBUFFERED=1 TMPDIR=$PW/tmp OMP_NUM_THREADS=52 OPENBLAS_NUM_THREADS=4
[ "$(python3 -I -c 'import sys; print(sys.prefix)')" = "$ENVP" ] || { echo "STOP python3 is not $ENVP's"; exit 2; }
env=$(python3 -I -c 'import sys, numpy, lightgbm; print("python", sys.version.split()[0], "numpy", numpy.__version__, "lightgbm", lightgbm.__version__)') \
  || { echo "STOP numpy or lightgbm does not import"; exit 2; }
echo "$env"
[ "$env" = "$ENV_WANT" ] || { echo "STOP the environment is not version 2's: $ENV_WANT"; exit 2; }
{ read -r _ a; read -r _ b; } < inputs.sha256
python3 -B "$W/nd-unfolding/winj139/w_injection_139.py" --npz135 "$a" --npz139 "$b" --out "$PW/out"
rc=$?
same || rc=9
[ ! -d out ] || (cd out && sha256sum -- *.json) > products.sha256 || rc=9
echo "WINJ139 rc=$rc end=$(date -u +%FT%TZ)"
exit "$rc"
