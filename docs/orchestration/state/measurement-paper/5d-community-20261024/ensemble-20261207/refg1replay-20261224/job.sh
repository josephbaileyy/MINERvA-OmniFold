#!/bin/bash
# REF-G1-139's replay on the 135 MeV inputs (refg1replay-20261224): job.sh <PW>, 12 CPUs of one shared CPU node on m5425. It runs
# nd-unfolding/ref_g1_139/ref_g1_139.py once with the replay's configuration: the units gibu1 and central, in one step with two CPUs and one thread, as
# REF-G1's addendum A1 ran gibu1 (job 60884877). The program refuses any other Python, thread setting or number of CPUs. It writes only under <PW>.
umask 077
PW=$1
ENVP=/global/homes/j/josephrb/.conda/envs/root_6_28
CONDA=/global/common/software/nersc/pe/conda/24.10.0/Miniforge3-24.7.1-0/bin/conda
C=@C@
ENV_WANT="python 3.11.14 numpy 1.26.4 scipy 1.16.3"   # what A1's gibu1 ran with
[[ $PW =~ ^/pscratch/sd/j/josephrb/refg1r-[0-9]{8}T[0-9]{6}Z$ ]] && [ -d "$PW" ] || { echo "STOP bad PW [$PW]"; exit 2; }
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
unset PYTHONPATH PYTHONHOME PYTHONSTARTUP PYTHONUSERBASE PYTHONINSPECT PYTHONEXECUTABLE NUMEXPR_NUM_THREADS
export PYTHONDONTWRITEBYTECODE=1 PYTHONNOUSERSITE=1 PYTHONUNBUFFERED=1 TMPDIR=$PW/tmp OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
env=$("$ENVP/bin/python3" -I -c 'import sys, numpy, scipy; print("python", sys.version.split()[0], "numpy", numpy.__version__, "scipy", scipy.__version__)') \
  || { echo "STOP numpy or scipy does not import"; exit 2; }
echo "$env"
[ "$env" = "$ENV_WANT" ] || { echo "STOP the environment is not A1's: $ENV_WANT"; exit 2; }
unset SLURM_CPUS_PER_TASK SLURM_TRES_PER_TASK           # the job's own 12 CPUs; the step asks for two
srun --exclusive -n1 -c 2 --mem=20G "$ENVP/bin/python3" -B "$W/nd-unfolding/ref_g1_139/ref_g1_139.py" \
  --config replay135 --unit gibu1 --unit central --out "$PW/out" --threads 1
rc=$?
same || rc=9
[ ! -d out ] || (cd out && LC_ALL=C && sha256sum -- *) > products.sha256 || rc=9
echo "REFG1R rc=$rc end=$(date -u +%FT%TZ)"
exit "$rc"
