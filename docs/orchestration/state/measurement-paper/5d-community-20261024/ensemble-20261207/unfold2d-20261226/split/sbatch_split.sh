#!/bin/bash
# The data, the simulation and the shift of the coordinates varied separately in five variables (README.md here): an array job, one CPU node of m5425 per part.
#   sbatch --array=0-<parts-1> ... sbatch_split.sh <clone> <its commit> <run folder on scratch> <selection> <parts> <last start, s>
# From ../sbatch_batch.sh. Each node checks the clone, the job's name, the fence and the Python. Then it makes version 2's replica 1 again, with all streams varied:
# the weights and the cross section must equal version 2's bit for bit, else nothing more starts on this node. Then it gives its part of the selection to
# fv_batch.py, which runs eight unfoldings side by side (32 processors, 56 GB each) from copies in the node's memory and checks every sha256. At the end the check's
# files are added to the part's archive.
# No per-event weights are kept: the check's go into the node's memory and are deleted at the end.
# A part writes log/DONE-<k> only if all its runs passed, else log/STOP-<k>. It prints no cross section. No thread variable is set, as in version 2's runs.
D=${1:?clone}; C=${2:?commit}; OUT=${3:?run folder}; SEL=${4:?selection}; N=${5:?parts}; LAST=${6:?last start}
ENV_WANT="python 3.11.14 numpy 1.26.4 lightgbm 4.6.0"      # version 2's central ran with these
FENCE="cov2d small139 purity139 met_"                      # these jobs stop if an input's access time moves while they copy it
SHM=/dev/shm
K=${SLURM_ARRAY_TASK_ID:?no array task}; L=$OUT/log; MEM=
[ -d "$L" ] || { echo "STOP no $L"; exit 2; }
clear() { [[ $MEM == "$SHM"/fv2d-split.* ]] && rm -rf -- "$MEM"; }
trap clear EXIT
stop() { echo "STOP $*"; echo "STOP $*" >> "$L/STOP-$K"; echo "end=$(date -u +%FT%TZ)"; exit 2; }
echo "job=$SLURM_JOB_ID part=$K of $N node=$(hostname) commit=$C selection=$SEL start=$(date -u +%FT%TZ)"
mkdir "$L/part-$K" || stop "part $K has been started before: a run is never continued"
h=$(git -C "$D" rev-parse HEAD) && st=$(git -C "$D" status --porcelain --ignored --untracked-files=all) || stop "git"
[ "$h" = "$C" ] && [ -z "$st" ] || stop "the clone is at $h, not clean at $C: $st"
# An array's last task has the whole array's number: squeue then answers once for each task that is left, always with the array's name.
me=$(squeue -h -j "$SLURM_JOB_ID" -o '%j') && me=$(sort -u <<< "$me") || stop "squeue"
[ "$me" = fv2d_split ] || stop "this job is [$me], not fv2d_split"
sq=$(squeue -h -u josephrb -o '%j') || stop "squeue"
for n in $FENCE; do ! grep -q "^$n" <<< "$sq" || stop "a job $n* is queued or running"; done
unset PYTHONPATH
source "$D/setup_salloc_env.sh" > "$L/part-$K/env.log" 2>&1
unset PYTHONPATH
export PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
env=$(python3 -I -c 'import sys, numpy, lightgbm, ROOT; print("python", sys.version.split()[0], "numpy", numpy.__version__, "lightgbm", lightgbm.__version__)' 2>> "$L/part-$K/env.log" | tail -n 1)
echo "$env"; [ "$env" = "$ENV_WANT" ] || stop "the Python is not version 2's: $ENV_WANT"
MEM=$(mktemp -d "$SHM/fv2d-split.XXXXXX") && mkdir "$OUT/check-$K" || stop "mktemp or mkdir"
batch() { python3 -I -B "$D/nd-unfolding/few_vars/fv_batch.py" --runs "$D/docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/unfold2d-20261226/split/split.tsv" --store "$MEM" "$@"; }
batch --select first --part 0/1 --out "$OUT/check-$K" --lanes 1 --last-start 600 || stop "version 2's replica 1 did not come out bit for bit on this node; see check-$K/part-0.tsv"
clear; mkdir "$MEM" || stop "mkdir $MEM"
batch --select "$SEL" --part "$K/$N" --out "$OUT" --lanes 8 --last-start $(( LAST - SECONDS )) || stop "not all runs of part $K passed; see part-$K.tsv"
tar -A -f "$OUT/part-$K.tar" "$OUT/check-$K/part-0.tar" || stop "tar"      # so that the check comes home, too, and the reading can compare it with version 2's row
( cd "$OUT" && sha256sum "part-$K.tsv" "part-$K.tar" "check-$K/part-0.tsv" "check-$K/part-0.tar" ) > "$L/part-$K/SHA256SUMS" || stop "checksums"
echo "job=$SLURM_JOB_ID part=$K commit=$C end=$(date -u +%FT%TZ)" | tee "$L/DONE-$K"
