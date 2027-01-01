#!/bin/bash
# The coverage test in pT and p-parallel (README.md here): the unfoldings of one CPU node of m5425, a single job (first) or one part of an array (main).
#   sbatch --array=0-<parts-1> ... sbatch_unfold.sh <clone> <its commit> <run folder on scratch> <first|main> <parts> <last start, s>
# From ../split/sbatch_split.sh. Each node checks the clone, the job's name, the fence and the Python, then gives its part to pseudo_batch.py, which runs eight unfoldings side by side
# (32 processors, 56 GB each), checks every product and starts nothing new after a failure. The programs read the inputs without moving their access times. No product is opened here.
# A part writes log/DONE-<k> only if all its runs passed, else log/STOP-<k>. It prints no cross section. No thread variable is set, as in the coverage test at 139.57 MeV.
D=${1:?clone}; C=${2:?commit}; OUT=${3:?run folder}; STEP=${4:?step}; N=${5:?parts}; LAST=${6:?last start}
E=docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207
OWN=$E/ll5d139-own-20261227/own139.json:fd22be9b6c3e3c8997bb7f8fc6865fc7fa54d9c5f48fc4208a419b33efd315b8                 # the missed events' own weights: map and sums
MAP=/global/cfs/cdirs/m3246/josephrb/missed-weights-20261226/missmap-20261227T011354Z/miss_map.npz                       # its sha256 is in that list
DET=/pscratch/sd/j/josephrb/inputs2d-20261227T112133Z/out/detector                                                       # the detector variations in pT and p-parallel
DETLIST=$E/inputs2d-20261226/products.tsv:986817631cdbdab75c628dcaec1c29df92746a635f737db9b8aa8f7eb424641d
ENV_WANT="python 3.11.14 numpy 1.26.4 lightgbm 4.6.0"      # version 2's central ran with these
FENCE="cov2d small139 purity139 met_"                      # these jobs stop if an input's access time moves while they copy it
SHM=/dev/shm
K=${SLURM_ARRAY_TASK_ID:?no array task}; L=$OUT/log
[ -d "$L" ] || { echo "STOP no $L"; exit 2; }
stop() { echo "STOP $*"; echo "STOP $*" >> "$L/STOP-$K"; echo "end=$(date -u +%FT%TZ)"; exit 2; }
echo "job=$SLURM_JOB_ID part=$K of $N node=$(hostname) commit=$C step=$STEP start=$(date -u +%FT%TZ)"
mkdir "$L/part-$K" || stop "part $K has been started before: a run is never continued"
[[ $STEP =~ ^(first|main)$ ]] || stop "no step $STEP"
h=$(git -C "$D" rev-parse HEAD) && st=$(git -C "$D" status --porcelain --ignored --untracked-files=all) || stop "git"
[ "$h" = "$C" ] && [ -z "$st" ] || stop "the clone is at $h, not clean at $C: $st"
# An array's last task has the whole array's number: squeue then answers once for each task that is left, always with the array's name.
me=$(squeue -h -j "$SLURM_JOB_ID" -o '%j') && me=$(sort -u <<< "$me") || stop "squeue"
[ "$me" = "fv2d_cover$STEP" ] || stop "this job is [$me], not fv2d_cover$STEP"
sq=$(squeue -h -u josephrb -o '%j') || stop "squeue"
for n in $FENCE; do ! grep -q "^$n" <<< "$sq" || stop "a job $n* is queued or running"; done
unset PYTHONPATH
source "$D/setup_salloc_env.sh" > "$L/part-$K/env.log" 2>&1
unset PYTHONPATH
export PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
env=$(python3 -I -c 'import sys, numpy, lightgbm, ROOT; print("python", sys.version.split()[0], "numpy", numpy.__version__, "lightgbm", lightgbm.__version__)' 2>> "$L/part-$K/env.log" | tail -n 1)
echo "$env"; [ "$env" = "$ENV_WANT" ] || stop "the Python is not version 2's: $ENV_WANT"
python3 -I -B "$D/nd-unfolding/few_vars/pseudo_batch.py" run --step "$STEP" --part "$K/$N" --out "$OUT" --own "$D/$OWN" --map "$MAP" --detector-2d "$DET" --detector-2d-list "$D/$DETLIST" \
  --last-start $(( LAST - SECONDS )) --memory "$SHM" || stop "not all runs of part $K passed; see part-$K.tsv"
( cd "$OUT" && sha256sum "part-$K.tsv" "part-$K.tar" ) > "$L/part-$K/SHA256SUMS" || stop "checksums"
echo "job=$SLURM_JOB_ID part=$K commit=$C end=$(date -u +%FT%TZ)" | tee "$L/DONE-$K"
