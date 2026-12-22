#!/bin/bash
# F0 rows 5-6: one task on one GPU node (eav139, 2026-12-22). Built from ../../f0-20261213/gates/sbatch_f0_pack.sh, whose
# checks of the arguments, the environment, the deploy and the producer are kept; carryover-job.diff is the difference.
# `array`: task SLURM_ARRAY_TASK_ID, 16 members of one row in 4 waves of 4. `smoke`: 2 waves of 4, both rows.
# rows56_gates.py names the members; none comes from the command line. In a wave each member runs whole
# (rows56_gates.py job: gates, unfold, comparison with its reference) in its own srun step, and leaves its rc in
# status/ when it exits. A wave with a failed member is the last one: the task fails and all loose files stay.
# After the last wave task_tar.py writes the task's tar, checks it, and only then removes the loose files. The rc and end time
# of every member are on this script's stdout, because the status files go into the tar.
# Exit 0 only if every member passed and the tar step ended 0. A submit needs a director GO, in a cov2d window.
#   sbatch ... sbatch_rows56.sh <PW> <M> <producer commit> <smoke|array>
PW=$1; M=$2; PC=$3; WHAT=$4; POOL=gpu
DD=$PW/deploy; W=$DD/wrapper; PROD=$DD/producer-$PC
PKG=docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/f0-rows56-20261222
PY=/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3
stop() { echo "STOP $*"; echo "end=$(date -u +%FT%TZ)"; exit 2; }
case "$WHAT" in
  smoke) TASK=smoke; TARNO=000; [ -z "${SLURM_ARRAY_TASK_ID+x}" ] || stop "the smoke is not an array" ;;
  array) [[ ${SLURM_ARRAY_TASK_ID:-} =~ ^[0-9]{1,3}$ ]] || stop "SLURM_ARRAY_TASK_ID is [${SLURM_ARRAY_TASK_ID:-}]"
         TASK=$(printf '%03d' "$((10#$SLURM_ARRAY_TASK_ID))"); TARNO=$TASK ;;
  *) stop "takes <PW> <M> <producer commit> <smoke|array>" ;;
esac
[ "$#" -eq 4 ] || stop "takes 4 arguments, not $#"
echo "host=$(hostname) node=${SLURMD_NODENAME:-} job=${SLURM_JOB_ID:-} task=$TASK start=$(date -u +%FT%TZ)"
[ -z "${ENS_DRY_RUN+x}" ] || stop "ENS_DRY_RUN is set in the job's environment"
for v in PYTHONPATH PYTHONHOME PYTHONSTARTUP PYTHONUSERBASE PYTHONINSPECT PYTHONEXECUTABLE; do
  [ -z "${!v+x}" ] || echo "inherited $v=[${!v}]: unset before the setup"
  unset "$v"
done
[[ $M =~ ^[0-9a-f]{40}$ ]] || stop "M is not 40 hex"
[[ $PC =~ ^[0-9a-f]{40}$ ]] || stop "the producer commit is not 40 hex"
# Recorded, not gated: no committed receipt shows the form of a job's constraint field (verify-arrays-20261211
# README:207-209). The pool is bound by the submit line (f0_gates.py sbatch: one explicit -C, its account) and the
# login's SubmitLine read-back.
echo "constraints env=[${SLURM_JOB_CONSTRAINTS:-}] scontrol=[$(scontrol show job "$SLURM_JOB_ID" 2>/dev/null | grep -oE 'Features=[^ ]*')]"
h=$(git -C "$W" rev-parse HEAD) || stop "git rev-parse"; s=$(git -C "$W" status --porcelain) || stop "git status"
[ "$h" = "$M" ] && [ -z "$s" ] || stop "the wrapper is not clean at M (head $h)"
(cd "$W" && sha256sum -c --quiet "$PW/bound.sha256") || stop "bound blobs differ"
h=$(git -C "$PROD" rev-parse HEAD) || stop "git rev-parse producer"; s=$(git -C "$PROD" status --porcelain) || stop "git status producer"
[ "$h" = "$PC" ] && [ -z "$s" ] || stop "the producer worktree is not clean at $PC"
SLOG=$PW/logs/env-$TASK-${SLURM_JOB_ID:-x}.log
unset MINERVA_PREFIX CONDA_PREFIX
: > "$SLOG" || stop "cannot write the setup log $SLOG"
source "$W/setup_salloc_env.sh" > "$SLOG" 2>&1 || stop "environment did not activate (the setup script returned $?)"
mp=$(readlink -f "${MINERVA_PREFIX:-/nonexistent-}"); wmp=$(readlink -f "$W/MINERvA101/opt")
cp_=$(readlink -f "${CONDA_PREFIX:-/nonexistent-}"); wcp=$(readlink -f "${PY%/bin/python3}")
[ -n "${MINERVA_PREFIX:-}" ] && [ "$mp" = "$wmp" ] && [ -n "${CONDA_PREFIX:-}" ] && [ "$cp_" = "$wcp" ] \
  || stop "environment did not activate (MINERVA_PREFIX=[${MINERVA_PREFIX:-}], CONDA_PREFIX=[${CONDA_PREFIX:-}])"
[ -z "${ENS_DRY_RUN+x}" ] || stop "ENS_DRY_RUN is set after the environment's setup script"
unset PYTHONHOME PYTHONSTARTUP PYTHONUSERBASE PYTHONINSPECT PYTHONEXECUTABLE
p3=$(command -v python3) && p3=$(readlink -f "$p3") && want=$(readlink -f "$PY") || stop "no python3"
[ "$p3" = "$want" ] || stop "python3 is [$p3], not $PY"
pv=$(python3 -c 'import sys; print("%d.%d" % sys.version_info[:2])') || stop "python3 did not run"
[ "$pv" = 3.11 ] || stop "python $pv, not 3.11"
export PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
T=$W/$PKG/tables
TH=$(sha256sum < "$T/SHA256SUMS") || stop "hash the tables' SHA256SUMS"; TH=${TH%% *}
CH=$(cat "$PW/census.sha256") || stop "no census.sha256"
[[ $TH =~ ^[0-9a-f]{64}$ && $CH =~ ^[0-9a-f]{64}$ ]] || stop "the table or census digest is not 64 hex"
G=$W/$PKG/gates/rows56_gates.py
wl=$(python3 -I -B "$G" members --tables "$T" --expect-sums-sha256 "$TH" --task "$TASK" --producer-commit "$PC") \
  || stop "members: task $TASK is not in the table at this producer commit"
mapfile -t WAVES <<< "$wl"
read -r -a MEMBERS <<< "${WAVES[*]}"
[ "${#WAVES[@]}" -ge 1 ] && [ "${#WAVES[@]}" -le 4 ] && [ "${#MEMBERS[@]}" -ge 1 ] && [ "${#MEMBERS[@]}" -le 16 ] || stop "members printed [$wl]"
ST=$PW/status
mkdir -p "$ST" || stop "mkdir $ST"
for NAME in "${MEMBERS[@]}"; do
  [ ! -e "$ST/member-$POOL-$NAME.rc" ] || stop "$ST/member-$POOL-$NAME.rc exists before the run"
done
rc=0
for ((k = 1; k <= ${#WAVES[@]}; k++)); do
  read -r -a WM <<< "${WAVES[$((k - 1))]}"
  [ "${#WM[@]}" -ge 1 ] && [ "${#WM[@]}" -le 4 ] || stop "wave $k has ${#WM[@]} members"
  echo "wave=$k members=${WM[*]} start=$(date -u +%FT%TZ)"
  pids=()
  for NAME in "${WM[@]}"; do
    ( srun --exact -n1 -c 32 --mem 56G --gres=none python3 -I -B "$G" job --tables "$T" --expect-sums-sha256 "$TH" \
        --census "$PW/census.json" --expect-census-sha256 "$CH" --name "$NAME" --pw "$PW" --wrapper-root "$W" \
        --producer "$PROD" > "$PW/logs/member-$POOL-$NAME.log" 2>&1
      r=$?
      printf 'rc=%s end=%s\n' "$r" "$(date -u +%FT%TZ)" > "$ST/.member-$POOL-$NAME.rc.tmp" \
        && mv -- "$ST/.member-$POOL-$NAME.rc.tmp" "$ST/member-$POOL-$NAME.rc" \
        || echo "member $NAME: its status write failed" ) &
    pids+=($!)
  done
  for p in "${pids[@]}"; do wait "$p"; done
  for NAME in "${WM[@]}"; do
    st=$(cat "$ST/member-$POOL-$NAME.rc" 2>/dev/null) || st=
    echo "member=$NAME ${st:-rc=none (failed or interrupted)}"
    [[ $st =~ ^rc=0\ end=[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$ ]] || rc=1
  done
  echo "wave=$k rc=$rc end=$(date -u +%FT%TZ)"
  [ "$rc" = 0 ] || break
done
if [ "$rc" = 0 ]; then
  python3 -I -B "$W/$PKG/task_tar.py" pack --pw "$PW" --task "$TARNO" "${MEMBERS[@]}"; rc=$?
  echo "tar rc=$rc end=$(date -u +%FT%TZ)"
else
  echo "a member failed: no tar, every loose file stays"
fi
echo "task rc=$rc end=$(date -u +%FT%TZ)"
exit "$rc"
