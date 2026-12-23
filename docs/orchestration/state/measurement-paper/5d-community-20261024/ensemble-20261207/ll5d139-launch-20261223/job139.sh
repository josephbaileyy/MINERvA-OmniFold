#!/bin/bash
# LL5D-139's job script, one for every pass:  job139.sh <PW> <M> <pass> <index|array> <table PATH:SHA|-> [<step> [<calibration F:SHA:NPZSHA>]]
# It checks the two checkouts, turns the analysis environment on, and starts drive139.py. It writes only under <PW>. Not under set -u (the
# environment's scripts are not -u clean). Its exit code is the driver's: 12 is a repeat that landed on a node of its originals and wrote nothing.
PW=$1; M=$2; PASS=$3; INDEX=$4; TABLE=$5; STEP=$6; CAL=$7
P=/pscratch/sd/j/josephrb
PRODUCER=a4fde1d9cae498d39161dd0478de95258db36c69
PY=/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3
W=$PW/deploy/wrapper; PROD=$PW/deploy/producer-$PRODUCER
stop() { echo "STOP $*"; echo "end=$(date -u +%FT%TZ) rc=2"; exit 2; }
echo "host=$(hostname) node=$SLURMD_NODENAME job=$SLURM_JOB_ID array=$SLURM_ARRAY_JOB_ID task=$SLURM_ARRAY_TASK_ID pass=$PASS index=$INDEX step=$STEP start=$(date -u +%FT%TZ)"
[ -z "${ENS_DRY_RUN+x}" ] || stop "ENS_DRY_RUN is set (only the driver's debug pass sets it)"
[ "$INDEX" != array ] || INDEX=$SLURM_ARRAY_TASK_ID
[[ $M =~ ^[0-9a-f]{40}$ && $INDEX =~ ^[0-9]+$ && $PW == "$P"/* ]] || stop "bad arguments"
for d in "$W $M" "$PROD $PRODUCER"; do
  h=$(git -C "${d% *}" rev-parse HEAD) && st=$(git -C "${d% *}" status --porcelain) || stop "git in ${d% *}"
  [ "$h" = "${d#* }" ] && [ -z "$st" ] || stop "${d% *} is not clean at ${d#* }"
done
SLOG=$PW/logs/env-$PASS-$SLURM_JOB_ID.log
unset MINERVA_PREFIX CONDA_PREFIX
source "$W/setup_salloc_env.sh" > "$SLOG" 2>&1 || stop "the environment's setup script returned $?"
[ "$(readlink -f "${CONDA_PREFIX:-/nonexistent-}")" = "$(readlink -f "${PY%/bin/python3}")" ] || stop "the environment did not activate"
[ "$(readlink -f "$(command -v python3)")" = "$(readlink -f "$PY")" ] || stop "python3 is not $PY"
[ -z "${ENS_DRY_RUN+x}" ] || stop "ENS_DRY_RUN is set after the environment's setup script"
export PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
A=(--pass "$PASS" --index "$INDEX" --pw "$PW" --wrapper "$W" --producer "$PROD")
if [ "$PASS" = step ]; then      # one BLAS thread, as at 135 (A2.1 ruling (a)); an unfold sets no thread variable, as at 135
  export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1
  A+=(--step "$STEP"); [ -z "$CAL" ] || A+=(--calibration "$CAL")
else
  A+=(--table "$TABLE")
fi
python3 -I -B "$W/nd-unfolding/ensemble/ll5d139/drive139.py" "${A[@]}"
rc=$?
echo "end=$(date -u +%FT%TZ) rc=$rc"
exit "$rc"
