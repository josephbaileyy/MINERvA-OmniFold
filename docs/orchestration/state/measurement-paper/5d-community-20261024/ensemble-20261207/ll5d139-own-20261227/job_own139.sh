#!/bin/bash
# The job script of LL5D-139's repeated blocks:  job_own139.sh <PW> <M> <trial|all|again> <table PATH:SHA> <main run's folder> <sha of own139.json> <last start, s> [<names>]
# job139.sh with another driver: it checks the queue's fence and the two checkouts, turns the analysis environment on and starts drive_own139.py. It writes only
# under <PW>. Not under set -u (the environment's scripts are not -u clean). Its exit code is the driver's.
PW=$1; M=$2; STEP=$3; TABLE=$4; MAIN=$5; OWN_SHA=$6; LAST=$7; ONLY=$8
P=/pscratch/sd/j/josephrb
PRODUCER=a4fde1d9cae498d39161dd0478de95258db36c69
PY=/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3
FENCE="cov2d small139 purity139 met_"      # these jobs stop if an input's access time moves while they copy it
W=$PW/deploy/wrapper; PROD=$PW/deploy/producer-$PRODUCER; PART=${SLURM_ARRAY_TASK_ID:-0}
stop() { echo "STOP $*"; echo "end=$(date -u +%FT%TZ) rc=2"; exit 2; }
echo "host=$(hostname) node=$SLURMD_NODENAME job=$SLURM_JOB_ID array=$SLURM_ARRAY_JOB_ID step=$STEP part=$PART start=$(date -u +%FT%TZ)"
[ -z "${ENS_DRY_RUN+x}" ] || stop "ENS_DRY_RUN is set"
[[ $M =~ ^[0-9a-f]{40}$ && $STEP =~ ^(trial|all|again)$ && $PART =~ ^[0-9]+$ && $PW == "$P"/* && $MAIN == "$P"/* ]] || stop "bad arguments"
sq=$(squeue -h -u josephrb -o '%j') || stop "squeue"
for n in $FENCE; do ! grep -q "^$n" <<< "$sq" || stop "a job $n* is queued or running"; done
for d in "$W $M" "$PROD $PRODUCER"; do
  h=$(git -C "${d% *}" rev-parse HEAD) && st=$(git -C "${d% *}" status --porcelain) || stop "git in ${d% *}"
  [ "$h" = "${d#* }" ] && [ -z "$st" ] || stop "${d% *} is not clean at ${d#* }"
done
SLOG=$PW/logs/env-$STEP-$PART-$SLURM_JOB_ID.log
unset MINERVA_PREFIX CONDA_PREFIX
source "$W/setup_salloc_env.sh" > "$SLOG" 2>&1 || stop "the environment's setup script returned $?"
[ "$(readlink -f "${CONDA_PREFIX:-/nonexistent-}")" = "$(readlink -f "${PY%/bin/python3}")" ] || stop "the environment did not activate"
[ "$(readlink -f "$(command -v python3)")" = "$(readlink -f "$PY")" ] || stop "python3 is not $PY"
[ -z "${ENS_DRY_RUN+x}" ] || stop "ENS_DRY_RUN is set after the environment's setup script"
export PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
# no thread variable is set, as in the main run's unfoldings
python3 -I -B "$W/nd-unfolding/ensemble/ll5d139/drive_own139.py" --step "$STEP" --part "$PART" --pw "$PW" --wrapper "$W" --producer "$PROD" --table "$TABLE" \
  --own "$W/docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/ll5d139-own-20261227/own139.json:$OWN_SHA" \
  --main "$MAIN" --last-start "$LAST" ${ONLY:+--only "$ONLY"}
rc=$?
echo "end=$(date -u +%FT%TZ) rc=$rc"
exit "$rc"
