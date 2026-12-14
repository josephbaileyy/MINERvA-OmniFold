#!/bin/bash
#SBATCH --account=m3246
#SBATCH --constraint=cpu
#SBATCH --nodes=1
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
dirty=$(( $(git -C "$D" status --porcelain --untracked-files=no 2>/dev/null | wc -l) + \
         $(git -C "$D" status --porcelain --untracked-files=all -- nd-unfolding 3d-unfolding/genie 2d-unfolding/pv2d 2>/dev/null | wc -l) ))
if [ "$head_sha" != "$PIN" ] || [ "$dirty" -ne 0 ]; then
    echo "[pvl] refusing: deploy HEAD=$head_sha (pinned $PIN), $dirty changed or untracked files" >&2
    exit 2
fi
V="$D/nd-unfolding/pv-ladder"
K="$D/docs/orchestration/state/v2-20261130/eavail139/binding-2k"; CFG="$K/config-139.json"
mkdir -p "$OUT/logs" "$OUT/prep/cells" "$OUT/inventory"
source /pscratch/sd/j/josephrb/MINERvA-OmniFold/setup_salloc_env.sh > "$OUT/logs/env-prep-${SLURM_JOB_ID}.log" 2>&1
case "$(python -V 2>&1)" in
    *3.11*) ;;
    *) echo "[pvl] refusing: environment did not activate ($(python -V 2>&1))" >&2; exit 2 ;;
esac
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
