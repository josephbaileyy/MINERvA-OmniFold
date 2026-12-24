#!/bin/bash
# F0 rows 1-4, step 4 packed: K members of ONE class on ONE node (eav139, 2026-12-15). f0_gates.py production prints
# one line per job when the params' pack K > 1 (K <= 4 on cpu, <= 2 on gpu: each member is one 32-core srun --exact
# step, f0_gates.SRUN). Built from sbatch_f0_member.sh: the same arguments' checks, environment hardening, deploy and
# producer checks, run once; then `f0_gates.py packcheck` (read 3 finding 6: the whole pack against the pinned table:
# one class, that class's producer commit, distinct names) before any child starts; then each member's WHOLE
# `f0_gates.py job --in-step` inside its own srun step (f0_gates.SRUN: --exact -n1 -c 32 --mem 56G --gres=none; finding
# 8) IN PARALLEL, each with its own log. Each member writes its rc to status/member-<pool>-<name>.rc the moment it
# exits (finding 7), so a later member's failure is on disk even if the batch is killed waiting for an earlier one;
# the pack's status is read from those files (no file: failed or interrupted). Exit 0 only if every member's file says
# rc=0. It authorizes nothing: a submit needs a director GO, in a cov2d window.
#   sbatch ... sbatch_f0_pack.sh <PW> <M> <producer commit> <cpu|gpu> <member> [<member> ...]
PW=$1; M=$2; PC=$3; POOL=$4; shift 4; MEMBERS=("$@")
DD=$PW/deploy; W=$DD/wrapper; PROD=$DD/producer-$PC
PKG=docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/f0-20261213/gates
PY=/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3
stop() { echo "STOP $*"; echo "end=$(date -u +%FT%TZ)"; exit 2; }
echo "host=$(hostname) node=$SLURMD_NODENAME job=$SLURM_JOB_ID members=${MEMBERS[*]} pool=$POOL start=$(date -u +%FT%TZ)"
n=${#MEMBERS[@]}
case "$POOL" in cpu) kmax=4 ;; gpu) kmax=2 ;; *) kmax=0 ;; esac
[ "$n" -ge 1 ] && [ "$n" -le "$kmax" ] || stop "takes <PW> <M> <producer commit> <cpu|gpu> and 1..$kmax members, not $n"
[ -z "${ENS_DRY_RUN+x}" ] || stop "ENS_DRY_RUN is set in the job's environment"
for v in PYTHONPATH PYTHONHOME PYTHONSTARTUP PYTHONUSERBASE PYTHONINSPECT PYTHONEXECUTABLE; do
  [ -z "${!v+x}" ] || echo "inherited $v=[${!v}]: unset before the setup"
  unset "$v"
done
[[ $M =~ ^[0-9a-f]{40}$ ]] || stop "M is not 40 hex"
[[ $PC =~ ^[0-9a-f]{40}$ ]] || stop "the producer commit is not 40 hex"
for NAME in "${MEMBERS[@]}"; do [[ $NAME =~ ^[A-Za-z0-9_.+-]+$ ]] || stop "the member name [$NAME] is not a plain name"; done
[ "$(printf '%s\n' "${MEMBERS[@]}" | sort -u | wc -l)" -eq "$n" ] || stop "a member is named twice"
case "$POOL" in cpu|gpu) ;; *) stop "pool must be cpu or gpu" ;; esac
# Recorded, not gated: no committed receipt shows the form of a job's constraint field (verify-arrays-20261211
# README:207-209). The pool is bound by the submit line (f0_gates.py sbatch: one explicit -C, its account) and the
# login's SubmitLine read-back.
echo "constraints env=[${SLURM_JOB_CONSTRAINTS:-}] scontrol=[$(scontrol show job "$SLURM_JOB_ID" 2>/dev/null | grep -oE 'Features=[^ ]*')]"
h=$(git -C "$W" rev-parse HEAD) || stop "git rev-parse"; s=$(git -C "$W" status --porcelain) || stop "git status"
[ "$h" = "$M" ] && [ -z "$s" ] || stop "the wrapper is not clean at M (head $h)"
(cd "$W" && sha256sum -c --quiet "$PW/bound.sha256") || stop "bound blobs differ"
h=$(git -C "$PROD" rev-parse HEAD) || stop "git rev-parse producer"; s=$(git -C "$PROD" status --porcelain) || stop "git status producer"
[ "$h" = "$PC" ] && [ -z "$s" ] || stop "the producer worktree is not clean at $PC"
SLOG=$PW/logs/env-$POOL-${SLURM_JOB_ID:-x}.log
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
T=$W/$PKG/tables/f0-members.json
TH=$(awk '$2 == "f0-members.json" {print $1}' "$W/$PKG/tables/SHA256SUMS")
CH=$(cat "$PW/census.sha256") || stop "no census.sha256"
[[ $TH =~ ^[0-9a-f]{64}$ && $CH =~ ^[0-9a-f]{64}$ ]] || stop "the table or census digest is not 64 hex"
python3 -I -B "$W/$PKG/f0_gates.py" packcheck --table "$T" --expect-table-sha256 "$TH" --pool "$POOL" \
  --producer-commit "$PC" "${MEMBERS[@]}" || stop "packcheck: the members are not one class at its producer commit"
ST=$PW/status
mkdir -p "$ST" || stop "mkdir $ST"
for NAME in "${MEMBERS[@]}"; do
  [ ! -e "$ST/member-$POOL-$NAME.rc" ] || stop "$ST/member-$POOL-$NAME.rc exists before the run"
done
pids=()
for NAME in "${MEMBERS[@]}"; do
  ( srun --exact -n1 -c 32 --mem 56G --gres=none python3 -I -B "$W/$PKG/f0_gates.py" job --table "$T" \
      --expect-table-sha256 "$TH" --census "$PW/census.json" --expect-census-sha256 "$CH" --name "$NAME" \
      --pool "$POOL" --pw "$PW" --wrapper-root "$W" --producer "$PROD" --in-step > "$PW/logs/member-$POOL-$NAME.log" 2>&1
    r=$?
    printf 'rc=%s end=%s\n' "$r" "$(date -u +%FT%TZ)" > "$ST/.member-$POOL-$NAME.rc.tmp" \
      && mv -- "$ST/.member-$POOL-$NAME.rc.tmp" "$ST/member-$POOL-$NAME.rc" \
      || echo "member=$NAME: its status write failed"     # read 4 finding 11: whole, or not at all
    echo "f0_gates job member=$NAME rc=$r end=$(date -u +%FT%TZ)" ) &
  pids+=($!)
done
for p in "${pids[@]}"; do wait "$p"; done
rc=0
for NAME in "${MEMBERS[@]}"; do
  st=$(cat "$ST/member-$POOL-$NAME.rc" 2>/dev/null) && [[ $st =~ ^rc=0\ end=[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$ ]] \
    || { rc=1; echo "member=$NAME status=[${st:-none: failed or interrupted}]"; }
  for f in "$PW/out-$POOL-$NAME"/* "$PW/rerun-$POOL-$NAME.json" "$PW/manifest-$POOL-$NAME.tsv"; do
    [ -f "$f" ] && sha256sum "$f"
  done
done
echo "pack rc=$rc end=$(date -u +%FT%TZ)"
exit $rc
