#!/bin/bash
# GiBUU's starting shape, old and corrected, in five variables and in pT and p-parallel (README.md here): four unfoldings on one CPU node of m5425.
# Written by mk_gibuu.py from ../sbatch_batch.sh; do not hand-edit.
#   sbatch --array=0-<parts-1> ... sbatch_gibuu.sh <clone> <its commit> <run folder on scratch> <weights folder in the project space> <selection> <parts> <last start, s>
# Each node checks the clone, the job's name, the fence and the Python and then gives its part of the selection to fv_batch.py, which runs eight unfoldings
# side by side (32 processors, 56 GB each), copies the inputs into the node's memory without moving their access times and checks every sha256.
# A part writes log/DONE-<k> only if all its runs passed, else log/STOP-<k>. It prints no cross section. No thread variable is set, as in version 2's runs.
D=${1:?clone}; C=${2:?commit}; OUT=${3:?run folder}; STORE=${4:?weights folder}; SEL=${5:?selection}; N=${6:?parts}; LAST=${7:?last start}
ENV_WANT="python 3.11.14 numpy 1.26.4 lightgbm 4.6.0"      # version 2's central ran with these
FENCE="cov2d small139 purity139 met_"                      # these jobs stop if an input's access time moves while they copy it
K=${SLURM_ARRAY_TASK_ID:?no array task}; L=$OUT/log
[ -d "$L" ] && [ -d "$STORE" ] || { echo "STOP no $L or no $STORE"; exit 2; }
stop() { echo "STOP $*"; echo "STOP $*" >> "$L/STOP-$K"; echo "end=$(date -u +%FT%TZ)"; exit 2; }
echo "job=$SLURM_JOB_ID part=$K of $N node=$(hostname) commit=$C selection=$SEL start=$(date -u +%FT%TZ)"
mkdir "$L/part-$K" || stop "part $K has been started before: a run is never continued"
h=$(git -C "$D" rev-parse HEAD) && st=$(git -C "$D" status --porcelain --ignored --untracked-files=all) || stop "git"
[ "$h" = "$C" ] && [ -z "$st" ] || stop "the clone is at $h, not clean at $C: $st"
me=$(squeue -h -j "$SLURM_JOB_ID" -o '%j') || stop "squeue"
[ "$me" = fv2d_gibuu ] || stop "this job is [$me], not fv2d_gibuu"
sq=$(squeue -h -u josephrb -o '%j') || stop "squeue"
for n in $FENCE; do ! grep -q "^$n" <<< "$sq" || stop "a job $n* is queued or running"; done
unset PYTHONPATH
source "$D/setup_salloc_env.sh" > "$L/part-$K/env.log" 2>&1
unset PYTHONPATH
export PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
env=$(python3 -I -c 'import sys, numpy, lightgbm, ROOT; print("python", sys.version.split()[0], "numpy", numpy.__version__, "lightgbm", lightgbm.__version__)' 2>> "$L/part-$K/env.log" | tail -n 1)
echo "$env"; [ "$env" = "$ENV_WANT" ] || stop "the Python is not version 2's: $ENV_WANT"
# The corrected ratio lies in the clone: here the list gets the clone's path. Every file is still compared with its sha256 in the list.
( set -C; sed "s,@CLONE@,$D," "$D/docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/unfold2d-20261226/gibuu/runs-gibuu.tsv" > "$OUT/runs.tsv" ) || stop "the list"
python3 -I -B "$D/nd-unfolding/few_vars/fv_batch.py" --runs "$OUT/runs.tsv" --select "$SEL" --part "$K/$N" --out "$OUT" --store "$STORE" \
  --lanes 8 --last-start "$LAST" || stop "not all runs of part $K passed; see part-$K.tsv"
( cd "$OUT" && sha256sum "part-$K.tsv" "part-$K.tar" runs.tsv ) > "$L/part-$K/SHA256SUMS" || stop "checksums"
echo "job=$SLURM_JOB_ID part=$K commit=$C end=$(date -u +%FT%TZ)" | tee "$L/DONE-$K"
