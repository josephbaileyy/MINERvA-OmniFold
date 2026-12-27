#!/bin/bash
# The 2D run's input files (inputs2d-20261226): job.sh <PW>, one whole CPU node on m5425. It starts run_inputs.py once, which starts
# nd-unfolding/one_program/two_variable_inputs.py for each file. Everything it makes lies in <PW>/out; the central file's copy, made only as a check,
# lies in the node's memory (/tmp). run_inputs.py tries one file of each kind first and stops itself after 30 (trial) or 110 minutes (all).
umask 077
PW=$1
ENVP=/global/homes/j/josephrb/.conda/envs/root_6_28
CONDA=/global/common/software/nersc/pe/conda/24.10.0/Miniforge3-24.7.1-0/bin/conda
C=@C@
ENV_WANT="python 3.11.14 numpy 1.26.4 ROOT ok"
ROOM_KIB=10485760                                      # 10 GiB for the central file's copy
[[ $PW =~ ^/pscratch/sd/j/josephrb/inputs2d-[0-9]{8}T[0-9]{6}Z$ ]] && [ -d "$PW" ] || { echo "STOP bad PW [$PW]"; exit 2; }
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
export PYTHONDONTWRITEBYTECODE=1 PYTHONNOUSERSITE=1 PYTHONUNBUFFERED=1 OMP_NUM_THREADS=4 OPENBLAS_NUM_THREADS=4 MKL_NUM_THREADS=4 NUMEXPR_NUM_THREADS=4
env=$("$ENVP/bin/python3" -c 'import sys, numpy, ROOT; print("python", sys.version.split()[0], "numpy", numpy.__version__, "ROOT", "ok" if ROOT.TFile else "")') \
  || { echo "STOP numpy or ROOT does not import"; exit 2; }
echo "$env"
[ "$env" = "$ENV_WANT" ] || { echo "STOP the environment is not $ENV_WANT"; exit 2; }
NODE=$(mktemp -d /tmp/inputs2d.XXXXXX) || { echo "STOP no folder in the node's memory"; exit 2; }
trap 'rm -rf -- "${NODE:?}"' EXIT
trap 'exit 143' TERM                 # Slurm's signal at the time limit
room=$(df -Pk "$NODE" | awk 'NR == 2 {print $4}')
echo "node folder $NODE: [$room] KiB free"
[[ $room =~ ^[0-9]+$ ]] && [ "$room" -ge "$ROOM_KIB" ] || { echo "STOP under $ROOM_KIB KiB in $NODE"; exit 2; }
export TMPDIR=$NODE
"$ENVP/bin/python3" -B "$PW/run_inputs.py" "$W" "$PW" "$NODE"
rc=$?
same || rc=9
echo "FILES $(find out -type f 2>/dev/null | wc -l) KIB $(du -sk out 2>/dev/null | cut -f1)"
echo "INPUTS2D rc=$rc end=$(date -u +%FT%TZ)"
exit "$rc"
