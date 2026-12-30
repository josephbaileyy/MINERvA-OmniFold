#!/bin/bash
# Two further tests for Sec. 4.4 (sec44-20261230): job.sh <PW> <res|eav>, one whole CPU node on m5425 for each. It runs one program once:
#   res  nd-unfolding/resolution139/resolution_139.py       a wrong muon resolution in the simulated data
#   eav  nd-unfolding/eavail_feature139/eavail_feature_139.py  what loses the added E_avail feature
# It writes only under <PW>: out-<test>, tmp-<test>, products-<test>.sha256. The other job may run at the same time. The fetch publishes only log lines of known form.
umask 077
PW=$1; T=$2
ENVP=/global/homes/j/josephrb/.conda/envs/root_6_28
CONDA=/global/common/software/nersc/pe/conda/24.10.0/Miniforge3-24.7.1-0/bin/conda
C=@C@
ENV_WANT="python 3.11.14 numpy 1.26.4 lightgbm 4.6.0"  # what version 2's central ran with
[[ $PW =~ ^/pscratch/sd/j/josephrb/sec44-[0-9]{8}T[0-9]{6}Z$ ]] && [ -d "$PW" ] || { echo "STOP bad PW [$PW]"; exit 2; }
W=$PW/code
{ read -r _ npz; read -r _ record; read -r _ control; } < "$PW/inputs.sha256"
case "$T" in
  res) run=("$W/nd-unfolding/resolution139/resolution_139.py" run --npz "$npz" --control "$control") ;;
  eav) run=("$W/nd-unfolding/eavail_feature139/eavail_feature_139.py" run --npz "$npz" --record "$record") ;;
  *) echo "STOP bad test [$T]"; exit 2 ;;
esac
export HOME=/global/homes/j/josephrb
cd "$PW" && mkdir "tmp-$T" || { echo "STOP mkdir under $PW"; exit 2; }
echo "host=$(hostname) job=${SLURM_JOB_ID:-none} cpus=$(nproc) start=$(date -u +%FT%TZ)"
same() {   # the sent files and the code copy are still what the login step checked
  local st h
  sha256sum -c --quiet --strict sent.sha256 || { echo "STOP a sent file changed"; return 1; }
  h=$(git -C "$W" rev-parse HEAD) && st=$(git --no-optional-locks -C "$W" status --porcelain) && [ "$h" = "$C" ] && [ -z "$st" ] \
    || { echo "STOP the code copy is not clean at $C"; return 1; }
}
same || exit 2
hook=$("$CONDA" shell.bash hook) && eval "$hook" && conda activate "$ENVP" || { echo "STOP conda"; exit 2; }
unset PYTHONPATH PYTHONHOME PYTHONSTARTUP PYTHONUSERBASE PYTHONINSPECT PYTHONEXECUTABLE
export PYTHONDONTWRITEBYTECODE=1 PYTHONNOUSERSITE=1 PYTHONUNBUFFERED=1 TMPDIR=$PW/tmp-$T OMP_NUM_THREADS=32 OPENBLAS_NUM_THREADS=4
[ "$(python3 -I -c 'import sys; print(sys.prefix)')" = "$ENVP" ] || { echo "STOP python3 is not $ENVP's"; exit 2; }
env=$(python3 -I -c 'import sys, numpy, lightgbm; print("python", sys.version.split()[0], "numpy", numpy.__version__, "lightgbm", lightgbm.__version__)') \
  || { echo "STOP numpy or lightgbm does not import"; exit 2; }
echo "$env"
[ "$env" = "$ENV_WANT" ] || { echo "STOP the environment is not version 2's: $ENV_WANT"; exit 2; }
python3 -B "${run[@]}" --out "$PW/out-$T"
rc=$?
same || rc=9
[ ! -d "out-$T" ] || (LC_ALL=C; export LC_ALL; sha256sum -- "out-$T"/*) > "products-$T.sha256" || rc=9
echo "SEC44 $T rc=$rc end=$(date -u +%FT%TZ)"
exit "$rc"
