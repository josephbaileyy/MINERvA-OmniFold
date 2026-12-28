#!/bin/bash
# The runs in pT and p-parallel after the central value (docs/.../unfold2d-20261226/README.md): an array job, one CPU node of m5425 per part.
#   sbatch --array=0-<parts-1> ... sbatch_batch.sh <clone> <its commit> <run folder on scratch> <weights folder in the project space> <selection> <parts> <last start, s> <map> <its sha256>
# Each node checks the clone, the job's name, the fence and the Python and then gives its part of the selection to fv_batch.py, which runs eight unfoldings
# side by side (32 processors, 56 GB each), copies the inputs into the node's memory without moving their access times and checks every sha256.
# In a weight-only variation, the missed events get the variation's own weights by the map, in the node's memory.
# In the step `first`, one_program/check_paired_events.py first compares the replicas' weights with version 2's, event by event, in version 2's own files. If one
# differs, no run starts.
# A part writes log/DONE-<k> only if all its runs passed, else log/STOP-<k>. It prints no cross section. No thread variable is set, as in version 2's runs.
D=${1:?clone}; C=${2:?commit}; OUT=${3:?run folder}; STORE=${4:?weights folder}; SEL=${5:?selection}; N=${6:?parts}; LAST=${7:?last start}; MAP=${8:?map}; MAPSUM=${9:?sum of the map}
ENV_WANT="python 3.11.14 numpy 1.26.4 lightgbm 4.6.0"      # version 2's central ran with these
FENCE="cov2d small139 purity139 met_"                      # these jobs stop if an input's access time moves while they copy it
K=${SLURM_ARRAY_TASK_ID:?no array task}; L=$OUT/log
[ -d "$L" ] && [ -d "$STORE" ] || { echo "STOP no $L or no $STORE"; exit 2; }
stop() { echo "STOP $*"; echo "STOP $*" >> "$L/STOP-$K"; echo "end=$(date -u +%FT%TZ)"; exit 2; }
echo "job=$SLURM_JOB_ID part=$K of $N node=$(hostname) commit=$C selection=$SEL map=$MAPSUM start=$(date -u +%FT%TZ)"
mkdir "$L/part-$K" || stop "part $K has been started before: a run is never continued"
h=$(git -C "$D" rev-parse HEAD) && st=$(git -C "$D" status --porcelain --ignored --untracked-files=all) || stop "git"
[ "$h" = "$C" ] && [ -z "$st" ] || stop "the clone is at $h, not clean at $C: $st"
me=$(squeue -h -j "$SLURM_JOB_ID" -o '%j') || stop "squeue"
[[ $me == fv2d_* ]] || stop "this job is [$me], not one of fv2d_"
sq=$(squeue -h -u josephrb -o '%j') || stop "squeue"
for n in $FENCE; do ! grep -q "^$n" <<< "$sq" || stop "a job $n* is queued or running"; done
unset PYTHONPATH
source "$D/setup_salloc_env.sh" > "$L/part-$K/env.log" 2>&1
unset PYTHONPATH
export PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
env=$(python3 -I -c 'import sys, numpy, lightgbm, ROOT; print("python", sys.version.split()[0], "numpy", numpy.__version__, "lightgbm", lightgbm.__version__)' 2>> "$L/part-$K/env.log" | tail -n 1)
echo "$env"; [ "$env" = "$ENV_WANT" ] || stop "the Python is not version 2's: $ENV_WANT"
if [ "$SEL" = first ]; then
  P=/pscratch/sd/j/josephrb
  python3 -I -B "$D/nd-unfolding/one_program/check_paired_events.py" "$P/eav139-b1-run2/out/of_inputs_5d_v2.npz" 3fcf34c28da5c79ed174a87b2e4342a37d448c64721712c09333402e7685aa0f \
    "$P/eav139-u1a/lane4/out/bkg/bkg_dump.npz" d1ea28f5b593bf1fe2682c47b5fe76a26cb0a9898c422fbf58d19a2df7f6500a | tee "$L/part-$K/paired.txt"
  [ "${PIPESTATUS[0]}" -eq 0 ] && [ "$(tail -n 1 "$L/part-$K/paired.txt")" = "SAME WEIGHTS" ] || stop "the replicas aren't paired with version 2's"
fi
python3 -I -B "$D/nd-unfolding/few_vars/fv_batch.py" --runs "$D/docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/unfold2d-20261226/runs.tsv" --select "$SEL" --part "$K/$N" --out "$OUT" --store "$STORE" \
  --lanes 8 --last-start "$LAST" --map "$MAP" --map-sha256 "$MAPSUM" || stop "not all runs of part $K passed; see part-$K.tsv"
( cd "$OUT" && sha256sum "part-$K.tsv" "part-$K.tar" ) > "$L/part-$K/SHA256SUMS" || stop "checksums"
echo "job=$SLURM_JOB_ID part=$K commit=$C end=$(date -u +%FT%TZ)" | tee "$L/DONE-$K"
