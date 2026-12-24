#!/bin/bash
# REF-G1-139's IBU units for version 2 (refg1units-20261224): job.sh <PW>, one whole CPU node on m5425. It starts run_units.py once, which makes every unit with
# nd-unfolding/ref_g1_139/ref_g1_139.py. The units and the copies of the inputs are in the node's memory (/tmp); only the logs and one tar go to <PW>.
# run_units.py measures time and memory of one unit of each kind first, starts only as many processes as fit, and stops itself after 2.2 h.
umask 077
PW=$1
ENVP=/global/homes/j/josephrb/.conda/envs/root_6_28
CONDA=/global/common/software/nersc/pe/conda/24.10.0/Miniforge3-24.7.1-0/bin/conda
C=@C@
ENV_WANT="python 3.11.14 numpy 1.26.4 scipy 1.16.3"   # what REF-G1's addendum A1 ran with
ROOM_KIB=83886080                                      # 80 GiB: 24 times 2 GiB of copies and the units; the program itself needs up to 24 times 13.5 GB beside it
[[ $PW =~ ^/pscratch/sd/j/josephrb/refg1u-[0-9]{8}T[0-9]{6}Z$ ]] && [ -d "$PW" ] || { echo "STOP bad PW [$PW]"; exit 2; }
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
env=$("$ENVP/bin/python3" -I -c 'import sys, numpy, scipy; print("python", sys.version.split()[0], "numpy", numpy.__version__, "scipy", scipy.__version__)') \
  || { echo "STOP numpy or scipy does not import"; exit 2; }
echo "$env"
[ "$env" = "$ENV_WANT" ] || { echo "STOP the environment is not A1's: $ENV_WANT"; exit 2; }
NODE=$(mktemp -d /tmp/refg1u.XXXXXX) || { echo "STOP no folder in the node's memory"; exit 2; }
trap 'rm -rf -- "${NODE:?}"' EXIT   # the units and copies in the node's memory go at every end; units.tar is in PW by then
trap 'exit 143' TERM                 # Slurm's signal at the time limit
mkdir "$NODE/tmp" || { echo "STOP no folder in the node's memory"; exit 2; }
export TMPDIR=$NODE/tmp
room=$(df -Pk "$NODE" | awk 'NR == 2 {print $4}')
echo "node folder $NODE: [$room] KiB free"
[[ $room =~ ^[0-9]+$ ]] && [ "$room" -ge "$ROOM_KIB" ] || { echo "STOP under $ROOM_KIB KiB in $NODE"; exit 2; }
"$ENVP/bin/python3" -B "$PW/run_units.py" "$W" "$NODE" "$PW"
rc=$?
same || rc=9
echo "REFG1U rc=$rc end=$(date -u +%FT%TZ)"
exit "$rc"
