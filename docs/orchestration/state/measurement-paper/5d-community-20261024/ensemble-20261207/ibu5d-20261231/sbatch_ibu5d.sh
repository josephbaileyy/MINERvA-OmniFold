#!/bin/bash
# Binned IBU in five observables (README.md): one CPU node of m5425, an array of one task.
#   sbatch --array=0 ... sbatch_ibu5d.sh <clone> <its commit> <run folder on scratch> <first|rest> <replicas A-B> <last start, s> <map> <its sha256>
# The variations go through few_vars/fv_batch.py, 16 side by side, with ibu5_data.py in the place of fv_member.py; then ibu5_data.py makes the replicas, 48 side by side (and the
# central value with replica 1). fv_batch.py and ibu5_data.py copy the inputs into the node's memory without moving their access times and check every sha256.
# DONE-0 only if every run passed, else STOP-0. A failed class doesn't hold up the replicas: both parts always run. It prints no cross section.
D=${1:?clone}; C=${2:?commit}; OUT=${3:?run folder}; SEL=${4:?selection}; NUM=${5:?replicas}; LAST=${6:?last start}; MAP=${7:?map}; MAPSUM=${8:?sum of the map}
ENV_WANT="python 3.11.14 numpy 1.26.4 lightgbm 4.6.0"      # as OmniFold's runs
FENCE="cov2d small139 purity139 met_ ll5d139 ibu2d_ cover139_"                      # these jobs stop if an input's access time moves while they copy it
SHM=/dev/shm; MEM=
K=${SLURM_ARRAY_TASK_ID:?no array task}; L=$OUT/log
[ -d "$L" ] || { echo "STOP no $L"; exit 2; }
trap '[[ $MEM == "$SHM"/ibu5d-store.* ]] && rm -rf -- "$MEM"' EXIT
stop() { echo "STOP $*"; echo "STOP $*" >> "$L/STOP-$K"; echo "end=$(date -u +%FT%TZ)"; exit 2; }
echo "job=$SLURM_JOB_ID node=$(hostname) commit=$C selection=$SEL replicas=$NUM map=$MAPSUM start=$(date -u +%FT%TZ)"
mkdir "$L/part-$K" || stop "part $K has been started before: a run is never continued"
h=$(git -C "$D" rev-parse HEAD) && st=$(git -C "$D" status --porcelain --ignored --untracked-files=all) || stop "git"
[ "$h" = "$C" ] && [ -z "$st" ] || stop "the clone is at $h, not clean at $C: $st"
me=$(squeue -h -j "$SLURM_JOB_ID" -o '%j') || stop "squeue"
[[ $me == ibu5d_* ]] || stop "this job is [$me], not one of ibu5d_"
sq=$(squeue -h -u josephrb -o '%j') || stop "squeue"
for n in $FENCE; do ! grep -q "^$n" <<< "$sq" || stop "a job $n* is queued or running"; done
unset PYTHONPATH
source "$D/setup_salloc_env.sh" > "$L/part-$K/env.log" 2>&1
unset PYTHONPATH
export PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
env=$(python3 -I -c 'import sys, numpy, lightgbm, ROOT; print("python", sys.version.split()[0], "numpy", numpy.__version__, "lightgbm", lightgbm.__version__)' 2>> "$L/part-$K/env.log" | tail -n 1)
echo "$env"; [ "$env" = "$ENV_WANT" ] || stop "the Python is not version 2's: $ENV_WANT"
MEM=$(mktemp -d "$SHM/ibu5d-store.XXXXXX") || { MEM=; stop "no folder in memory"; }
E=$D/docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207
bad=
python3 -I -B "$D/nd-unfolding/few_vars/fv_batch.py" --runs "$E/ibu5d-20261231/variations.tsv" --select "$SEL" --part 0/1 --out "$OUT" --store "$MEM" --lanes 16 --last-start "$LAST" \
  --map "$MAP" --map-sha256 "$MAPSUM" --member "$D/nd-unfolding/ibu_5d/ibu5_data.py" --launcher-json '["srun", "--exact", "-n1", "-c", "8", "--mem", "24G"]' || bad="not all variations passed, see part-0.tsv; "
tar -C "$MEM" -cf "$OUT/results.tar" . || bad+="the variations' results; "
rm -rf -- "$MEM"; MEM=
echo "variations end=$(date -u +%FT%TZ)"
python3 -I -B "$D/nd-unfolding/ibu_5d/ibu5_data.py" replicas --runs "$E/unfold2d-20261226/runs.tsv" --numbers "$NUM" --workers 48 --out "$OUT" || bad+="not all replicas passed, see part-replicas-$NUM.tsv; "
( cd "$OUT" && sha256sum part-0.tsv part-0.tar results.tar "part-replicas-$NUM.tsv" "part-replicas-$NUM.tar" ) > "$L/part-$K/SHA256SUMS" || bad+="checksums; "
sacct -j "$SLURM_JOB_ID" -n -P -o JobID,ElapsedRaw,MaxRSS > "$L/part-$K/memory.txt" 2>&1      # for the price of the next step; it decides nothing
[ -z "$bad" ] || stop "$bad"
echo "job=$SLURM_JOB_ID commit=$C end=$(date -u +%FT%TZ)" | tee "$L/DONE-$K"
