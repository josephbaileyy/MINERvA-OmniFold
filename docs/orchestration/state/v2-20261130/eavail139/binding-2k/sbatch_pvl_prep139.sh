#!/bin/bash
#SBATCH --account=m3246_g
#SBATCH --constraint=gpu
#SBATCH --nodes=1
#SBATCH --gpus-per-node=4
#SBATCH --exclusive
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=16
#SBATCH --no-requeue
#SBATCH --export=ALL,HOME=/global/homes/j/josephrb
# PV ladder preparation (DECLARATION.md §2): each rung's cell sets (pvl_cells.py) and vertex reweights
# (pvl_ratios.py), from a clean deploy at <pin>, into <OUT>/prep/. No unfolding.
#   sbatch --qos=debug --time=0:20:00 --job-name=<the GO's job name> --output=<OUT>/logs/%x_%j.out \
#          docs/orchestration/state/v2-20261130/eavail139/binding-2k/sbatch_pvl_prep139.sh <deploy> <pin> <OUT>
# DEF 139 (step 2k): rung L-5D-PV only, reading the committed config-139.json (make_pvl_config139.py); C-DEF first.
set -o pipefail   # NOT set -u (the environment's activation aborts under it)
D="${1:?deploy}"; PIN="${2:?pin}"; OUT="${3:?out}"; shift 3
[ "$#" -eq 0 ] || { echo "[pvl] the 139 prep takes no rung list: its rung is L-5D-PV" >&2; exit 2; }
set -- L-5D-PV
head_sha=$(git -C "$D" rev-parse HEAD 2>/dev/null)
if st=$(git -C "$D" status --porcelain --untracked-files=no) && \
   su=$(git -C "$D" status --porcelain --untracked-files=all -- nd-unfolding 3d-unfolding/genie 2d-unfolding/pv2d) && \
   lv=$(git -C "$D" ls-files -v); then
    dirty=0; [ -z "$st$su" ] || dirty=1
    # KI 129: an index entry marked assume-unchanged (a lowercase tag) or skip-worktree (S) hides an edit from status;
    # the tags are matched case-sensitively whatever the startup options (read 1: nocasematch reads h as H)
    shopt -u nocasematch
    [[ $'\n'$lv =~ $'\n'[^H] ]] && { echo "[pvl] the deploy has assume-unchanged or skip-worktree entries (E8: counted as dirty)" >&2; dirty=1; }
else
    echo "[pvl] git status failed in the deploy (E8: counted as dirty)" >&2; dirty=1
fi
if [ "$head_sha" != "$PIN" ] || [ "$dirty" -ne 0 ]; then
    echo "[pvl] refusing: deploy HEAD=$head_sha (pinned $PIN), $dirty changed or untracked files" >&2
    exit 2
fi
V="$D/nd-unfolding/pv-ladder"
K="$D/docs/orchestration/state/v2-20261130/eavail139/binding-2k"; CFG="$K/config-139.json"
mkdir -p "$OUT/logs" "$OUT/prep/cells" "$OUT/inventory"
mkdir -m 700 "$OUT/tmp" || { echo "[pvl] refusing: cannot make $OUT/tmp" >&2; exit 2; }
export TMPDIR="$OUT/tmp"; cd "$OUT" || { echo "[pvl] refusing: cannot enter $OUT" >&2; exit 2; }
# E7 (make_prep139.py): root_6_28 by full prefix through the conda 24.10.0 hook, each status checked (U-A's
# activation, binding-u1 eav139_u1a.sbatch:18-19); not setup_salloc_env.sh, whose nested sources are unchecked
export HOME=/global/homes/j/josephrb   # read 2: as order 3 (eav139_order3.sbatch:29-37), not the submit's HOME
CONDA_HOOK=/global/common/software/nersc/pe/conda/24.10.0/Miniforge3-24.7.1-0/bin/conda
ENV_PREFIX=/global/homes/j/josephrb/.conda/envs/root_6_28
{ hook=$("$CONDA_HOOK" shell.bash hook) && eval "$hook" && conda activate "$ENV_PREFIX"; } \
    > "$OUT/logs/env-prep-${SLURM_JOB_ID}.log" 2>&1 || { echo "[pvl] refusing: conda activation of $ENV_PREFIX failed" >&2; exit 2; }
unset PYTHONPATH
# order 3's conda_on checks (eav139_order3.sbatch:121-125), which passed on a compute node in its 12-12 job
[ "${CONDA_PREFIX:-}" = "$ENV_PREFIX" ] && [ "$(command -v python)" = "$ENV_PREFIX/bin/python" ] && [ -z "${PYTHONHOME:-}" ] \
    && pfx=$(python -I -c 'import sys; print(sys.prefix)' 2>&1) && [ "$pfx" = "$ENV_PREFIX" ] \
    || { echo "[pvl] refusing: the running python is not the one in $ENV_PREFIX" >&2; exit 2; }
# E10 (KI 129): python -V must succeed and print exactly Python 3.11.<n> (the parent matched any *3.11* substring)
pyv=$(python -V 2>&1) && [[ $pyv =~ ^Python\ 3\.11\.[0-9]+$ ]] \
    || { echo "[pvl] refusing: environment did not activate (python -V: $pyv)" >&2; exit 2; }
export PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
[ -f "$CFG" ] && [ ! -L "$CFG" ] || { echo "[pvl] refusing: no committed $CFG in the deploy" >&2; exit 3; }
echo "[pvl] config-139 sha256 $(sha256sum "$CFG" | cut -d" " -f1)"
python "$D/nd-unfolding/mnv_guarded_run.py" --expect-root "$D" --inventory "$OUT/inventory/prep-cdef.jsonl" \
    --label "pvl:prep-cdef" -- "$K/check_def139_inputs.py" --config "$CFG" \
    || { echo "[pvl] refusing: C-DEF did not pass; nothing was prepared" >&2; exit 3; }
rc=0
for rung in "$@"; do
    for step in ratios; do   # ratios only (DIR-RULING-2K-RATIOS-ONLY-20261214): no 139 cells, see make_prep139.py E6
        if [ "$step" = cells ]; then args=(--config "$CFG" --rung "$rung" --out "$OUT/prep/cells/$rung.json")
        else args=(--config "$CFG" --rung "$rung" --out "$OUT/prep/ratios"); fi
        python "$D/nd-unfolding/mnv_guarded_run.py" --expect-root "$D" --inventory "$OUT/inventory/prep-$step-$rung.jsonl" \
            --label "pvl:prep-$step-$rung" -- "$V/pvl_$step.py" "${args[@]}" || { echo "[pvl] $step $rung failed" >&2; rc=1; }
    done
done
(cd "$OUT/prep" && find . -type f -name '*.json' | sort | xargs sha256sum)
echo "[pvl] prep rc=$rc end=$(date -u +%FT%TZ)"
exit $rc
