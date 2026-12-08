#!/bin/bash
# The ENSEMBLE pilot's job script (one GPU node, m3246_g). Submitted twice by pilot_login.sh: the main pass, then
# the repeat pass on ANOTHER node (C-REPEAT). It checks the deploy (the wrapper clone at M and each producer worktree
# at its commit, porcelain 0, the bound blobs), activates the analysis environment, then hands over to run_pilot.py,
# which runs each wave's attempts as `srun --exact -n1 -c 32 --mem 56G` steps (4 lanes x 32 CPUs).
#   sbatch ... sbatch_pilot.sh <PW> <M> <main|repeat> <roster> <tables spec> [<tables spec> ...]
# The main pass reads the repeat job's id from <PW>/repeat.jobid (written by pilot_login.sh before it releases the
# held main job) and excludes its own node from that job (scontrol update ExcNodeList, read back). The
# repeat pass refuses on the main pass's node all the same (run_pilot.py), so a failed update cannot pass C-REPEAT.
# Writes only under <PW>. Not under set -u (the environment's setup scripts are not -u clean).
PW=$1; M=$2; PASS=$3; ROSTER=$4; shift 4
DD=$PW/deploy; W=$DD/wrapper
RUN=docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/pilot-20261208/run_pilot.py
stop() { echo "STOP $*"; echo "end=$(date -u +%FT%TZ)"; exit 2; }
echo "host=$(hostname) node=$SLURMD_NODENAME job=$SLURM_JOB_ID pass=$PASS start=$(date -u +%FT%TZ)"
[[ $M =~ ^[0-9a-f]{40}$ ]] || stop "M is not 40 hex"
[ "$#" -ge 1 ] || stop "no tables"
case "$PASS" in main|repeat) ;; *) stop "pass must be main or repeat" ;; esac
h=$(git -C "$W" rev-parse HEAD) || stop "git rev-parse"; st=$(git -C "$W" status --porcelain) || stop "git status"
echo "wrapper head=$h porcelain=[$st]"
[ "$h" = "$M" ] && [ -z "$st" ] || stop "the wrapper is not clean at M"
(cd "$W" && sha256sum -c --quiet "$PW/bound.sha256") || stop "bound blobs differ"
for d in "$DD"/producer-*; do
  c=${d##*/producer-}; h=$(git -C "$d" rev-parse HEAD) || stop "git rev-parse $c"; st=$(git -C "$d" status --porcelain) || stop "git status $c"
  echo "producer $c head=$h porcelain=[$st]"
  [ "$h" = "$c" ] && [ -z "$st" ] || stop "producer $c is not clean at its commit"
done
if [ "$PASS" = main ]; then
  REPEAT=$(cat "$PW/repeat.jobid" 2>/dev/null)
  if [[ $REPEAT =~ ^[0-9]+$ ]]; then
    scontrol update JobId="$REPEAT" ExcNodeList="$SLURMD_NODENAME" \
      || echo "WARN could not exclude $SLURMD_NODENAME from $REPEAT (run_pilot.py refuses a repeat on it)"
    echo "repeat $REPEAT $(scontrol show job "$REPEAT" | grep -oE 'ExcNodeList=[^ ]*')"
  else
    stop "no repeat job id in $PW/repeat.jobid"
  fi
fi
source "$W/setup_salloc_env.sh" > "$PW/logs/env-$PASS.log" 2>&1
case "$(python3 -V 2>&1)" in *3.11*) ;; *) stop "environment did not activate ($(python3 -V 2>&1))" ;; esac
# No thread variables are set, as in pilot-r2's and gpu-timing's job scripts (C-BIND is bitwise).
export PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
python3 -c 'import ROOT' > /dev/null 2>&1 && echo "pyroot ok" || echo "WARN pyroot does not import (the Flux member STOPs if it runs)"
T=(); for t in "$@"; do T+=(--tables "$W/$t"); done
if [ "$PASS" = main ]; then
  python3 -I -B "$W/$RUN" --pass main --wrapper "$W" --producers "$DD" --root "$PW/main" --refs "$PW/refs" --roster "$ROSTER" "${T[@]}"
else
  python3 -I -B "$W/$RUN" --pass repeat --wrapper "$W" --producers "$DD" --root "$PW/repeat" --refs "$PW/refs" \
    --main-root "$PW/main" --roster "$ROSTER" "${T[@]}"
fi
rc=$?
echo "run_pilot rc=$rc"
find "$PW/$PASS" -type f ! -name '*.npz' -print0 | sort -z | xargs -0 sha256sum
find "$PW/$PASS" -type f -name '*.npz' -print0 | sort -z | xargs -0 sha256sum
echo "end=$(date -u +%FT%TZ)"
exit $rc
