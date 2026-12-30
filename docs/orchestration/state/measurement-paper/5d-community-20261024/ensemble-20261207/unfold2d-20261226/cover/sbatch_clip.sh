#!/bin/bash
# The coverage test in pT and p-parallel (README.md here): the draws for the clipping of negative weights, on one CPU node of m5425. No unfolding.
#   sbatch --array=0 ... sbatch_clip.sh <clone> <its commit> <run folder on scratch> <draws> <processes>
# From ../split/sbatch_split.sh. It checks the clone, the job's name, the fence and the Python, then starts pseudo_clip.py with the coverage test's own inputs (world139.json).
# The output, clip/, holds a result of simulation: nothing here opens it. It is DONE only if the program ended well and the three files are there, else STOP.
D=${1:?clone}; C=${2:?commit}; OUT=${3:?run folder}; DRAWS=${4:?draws}; PROCS=${5:?processes}
E=docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207
OWN=$E/ll5d139-own-20261227/own139.json; OWNSUM=fd22be9b6c3e3c8997bb7f8fc6865fc7fa54d9c5f48fc4208a419b33efd315b8         # the missed events' own weights: map and sums
MAP=/global/cfs/cdirs/m3246/josephrb/missed-weights-20261226/missmap-20261227T011354Z/miss_map.npz                       # its sha256 is in that list
ENV_WANT="python 3.11.14 numpy 1.26.4 lightgbm 4.6.0"      # version 2's central ran with these
FENCE="cov2d small139 purity139 met_"                      # these jobs stop if an input's access time moves while they copy it
K=${SLURM_ARRAY_TASK_ID:?no array task}; L=$OUT/log
[ -d "$L" ] || { echo "STOP no $L"; exit 2; }
stop() { echo "STOP $*"; echo "STOP $*" >> "$L/STOP-$K"; echo "end=$(date -u +%FT%TZ)"; exit 2; }
echo "job=$SLURM_JOB_ID part=$K of 1 node=$(hostname) commit=$C draws=$DRAWS processes=$PROCS start=$(date -u +%FT%TZ)"
mkdir "$L/part-$K" || stop "part $K has been started before: a run is never continued"
h=$(git -C "$D" rev-parse HEAD) && st=$(git -C "$D" status --porcelain --ignored --untracked-files=all) || stop "git"
[ "$h" = "$C" ] && [ -z "$st" ] || stop "the clone is at $h, not clean at $C: $st"
me=$(squeue -h -j "$SLURM_JOB_ID" -o '%j') || stop "squeue"
[ "$me" = fv2d_coverclip ] || stop "this job is [$me], not fv2d_coverclip"
sq=$(squeue -h -u josephrb -o '%j') || stop "squeue"
for n in $FENCE; do ! grep -q "^$n" <<< "$sq" || stop "a job $n* is queued or running"; done
unset PYTHONPATH
source "$D/setup_salloc_env.sh" > "$L/part-$K/env.log" 2>&1
unset PYTHONPATH
export PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1   # one thread for each process: the program asks for it
env=$(python3 -I -c 'import sys, numpy, lightgbm, ROOT; print("python", sys.version.split()[0], "numpy", numpy.__version__, "lightgbm", lightgbm.__version__)' 2>> "$L/part-$K/env.log" | tail -n 1)
echo "$env"; [ "$env" = "$ENV_WANT" ] || stop "the Python is not version 2's: $ENV_WANT"
cd "$D" || stop "cd"                                       # the world file names the repository's files from here
args=$(python3 -I -B -c 'import sys
from pathlib import Path
sys.path[:0] = ["nd-unfolding", "nd-unfolding/ensemble", "nd-unfolding/ensemble/ll5d139"]
import bind139, table139
print("\n".join(table139.world_argv(table139.load_world(Path("nd-unfolding/ensemble/ll5d139/world139.json"), bind139.read_pins(), clip_prep=False))))') || stop "the world file"
mapfile -t args <<< "$args"
python3 -I -B "$D/nd-unfolding/few_vars/pseudo_clip.py" --own "$OWN" --expect-own-sha256 "$OWNSUM" --map "$MAP" --out "$OUT/clip" --draws "$DRAWS" --processes "$PROCS" "${args[@]}" || stop "pseudo_clip.py"
f="clip/limits.json clip/clip-g18.npz clip/clip-ar23.npz"   # packed as a part's files are, for the same fetch and unpack.py
( cd "$OUT" && sha256sum $f > "part-$K.tsv" && tar -cf "part-$K.tar" $f && sha256sum "part-$K.tsv" "part-$K.tar" > "$L/part-$K/SHA256SUMS" ) || stop "not all three files are there"
echo "job=$SLURM_JOB_ID part=$K commit=$C end=$(date -u +%FT%TZ)" | tee "$L/DONE-$K"
