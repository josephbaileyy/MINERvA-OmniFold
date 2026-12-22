#!/bin/bash
# The two tunes' truth ratios at DEF 139 (tunes139-20261222): job.sh <PW>. One short debug node on m3246_g; it uses no GPU (the
# director, 2026-12-15: critical-path jobs leave the m3246 CPU allocation). It writes only under <PW>. The environment is order 3's.
umask 077
PW=$1
ENVP=/global/homes/j/josephrb/.conda/envs/root_6_28
CONDA=/global/common/software/nersc/pe/conda/24.10.0/Miniforge3-24.7.1-0/bin/conda
EVENTS=/global/cfs/cdirs/m3246/josephrb/f1-genie-v3-copy-20261215
DRV=repo/docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/tunes139-20261222/tunes139.py
export HOME=/global/homes/j/josephrb
[[ $PW =~ ^/pscratch/sd/j/josephrb/tunes139-[0-9]{8}T[0-9]{6}Z$ ]] && [ -d "$PW" ] || { echo "STOP bad PW [$PW]"; exit 2; }
cd "$PW" && mkdir tmp || { echo "STOP $PW/tmp"; exit 2; }
echo "host=$(hostname) job=${SLURM_JOB_ID:-none} start=$(date -u +%FT%TZ)"
sha256sum -c --quiet --strict sent.sha256 || { echo "STOP a sent file changed"; exit 2; }
( hook=$("$CONDA" shell.bash hook) && eval "$hook" && conda activate "$ENVP" || { echo "STOP conda"; exit 2; }
  unset PYTHONPATH PYTHONHOME PYTHONSTARTUP
  export PYTHONDONTWRITEBYTECODE=1 PYTHONNOUSERSITE=1 OMP_NUM_THREADS=8 OPENBLAS_NUM_THREADS=8 MKL_NUM_THREADS=8 TMPDIR=$PW/tmp
  [ "$(python3 -I -c 'import sys; print(sys.prefix)')" = "$ENVP" ] || { echo "STOP python3 is not $ENVP's"; exit 2; }
  exec python3 -B "$DRV" --events "$EVENTS" --out "$PW/out" )
rc=$?
sha256sum -c --quiet --strict sent.sha256 || { echo "STOP a sent file changed during the job"; rc=9; }
echo "TUNES139 rc=$rc end=$(date -u +%FT%TZ)"
exit "$rc"
