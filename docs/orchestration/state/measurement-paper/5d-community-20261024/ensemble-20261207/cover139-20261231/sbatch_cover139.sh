#!/bin/bash
# Binned IBU's coverage test at 139.57 MeV (README.md): whole CPU nodes of m5425, one for the trial, two at once for the main job.
#   sbatch --array=0 ... sbatch_cover139.sh <clone> <its commit> <run folder on scratch> <trial|main> <the trial's node, or none>
# The job checks the clone and the queue, then starts itself once on each node ("part"), where run_cover139.py makes that node's unfoldings in the node's memory and leaves one archive.
# DONE-0 only if every part passed and no two parts, nor the trial, had the same node; else STOP-0. The logs name runs, times and sizes, never a value of a result.
D=${1:?clone}; C=${2:?commit}; OUT=${3:?run folder}; STEP=${4:?step}; NODE1=${5:?node of the trial}; PART=${6:-}
ENV_WANT="python 3.11.14 numpy 1.26.4 scipy 1.16.3"        # as REF-G1-139's units, which control 3 makes again bit for bit
FENCE="cov2d small139 purity139 met_ ll5d139 ibu2d_ ibu5d_"        # these jobs stop if an input's access time moves while they copy it
SHM=/dev/shm; MEM=; ROOM_KIB=8388608                        # 8 GiB in the node's memory for its files and their archive's sources
L=$OUT/log; SELF=$D/docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/cover139-20261231/sbatch_cover139.sh
[ -d "$L" ] || { echo "STOP no $L"; exit 2; }
if [ "$PART" = part ]; then                                 # ------ on each node
  K=${SLURM_PROCID:?no part}; [[ $K =~ ^[01]$ ]] || exit 2
  trap '[[ $MEM == "$SHM"/cover139.* ]] && rm -rf -- "$MEM"' EXIT
  trap 'exit 143' TERM
  halt() { echo "STOP $*"; exit 2; }
  echo "part=$K node=$(hostname) start=$(date -u +%FT%TZ)"
  unset PYTHONPATH
  source "$D/setup_salloc_env.sh" > "$L/env-$K.log" 2>&1
  unset PYTHONPATH
  export PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 OMP_NUM_THREADS=4 OPENBLAS_NUM_THREADS=4 MKL_NUM_THREADS=4 NUMEXPR_NUM_THREADS=4     # as REF-G1-139's units
  env=$(python3 -I -c 'import sys, numpy, scipy; print("python", sys.version.split()[0], "numpy", numpy.__version__, "scipy", scipy.__version__)' 2>> "$L/env-$K.log" | tail -n 1)
  echo "$env"; [ "$env" = "$ENV_WANT" ] || halt "the Python is not REF-G1-139's: $ENV_WANT"
  MEM=$(mktemp -d "$SHM/cover139.XXXXXX") || { MEM=; halt "no folder in memory"; }
  room=$(df -Pk "$MEM" | awk 'NR == 2 {print $4}')
  [[ $room =~ ^[0-9]+$ ]] && [ "$room" -ge "$ROOM_KIB" ] || halt "under $ROOM_KIB KiB free in $SHM: [$room]"
  python3 -I -B "$D/nd-unfolding/ibu_cover139/run_cover139.py" "$STEP" --part "$K" --node "$MEM" --out "$OUT" & pid=$!
  trap 'kill -TERM "$pid"; exit 143' TERM
  wait "$pid"; rc=$?
  echo "part=$K rc=$rc end=$(date -u +%FT%TZ)"
  exit "$rc"
fi
K=${SLURM_ARRAY_TASK_ID:?no array task}                     # ------ the job itself, on its first node
stop() { echo "STOP $*"; echo "STOP $*" >> "$L/STOP-$K"; echo "end=$(date -u +%FT%TZ)"; exit 2; }
echo "job=$SLURM_JOB_ID node=$(hostname) commit=$C step=$STEP trial's node=$NODE1 start=$(date -u +%FT%TZ)"
mkdir "$L/part-$K" || stop "the job has been started before: a run is never continued"
case "$STEP" in trial) NN=1 ;; main) NN=2 ;; *) stop "no step $STEP" ;; esac
clean() {
  local h st
  h=$(git -C "$D" rev-parse HEAD) && st=$(git -C "$D" status --porcelain --ignored --untracked-files=all) || stop "git"
  [ "$h" = "$C" ] && [ -z "$st" ] || stop "the clone is at $h, not clean at $C: $st"
}
clean
me=$(squeue -h -j "$SLURM_JOB_ID" -o '%j') || stop "squeue"
[ "$me" = "cover139_$STEP" ] || stop "this job is [$me], not cover139_$STEP"
sq=$(squeue -h -u josephrb -o '%j') || stop "squeue"
for n in $FENCE; do ! grep -q "^$n" <<< "$sq" || stop "a job $n* is queued or running"; done
srun -N "$NN" -n "$NN" --ntasks-per-node=1 --cpus-per-task=256 --cpu-bind=none --mem=0 --kill-on-bad-exit=0 --output="$L/part-%t.log" --error="$L/part-%t.err" bash "$SELF" "$D" "$C" "$OUT" "$STEP" "$NODE1" part
rc=$?
sacct -j "$SLURM_JOB_ID" -n -P -o JobID,ElapsedRaw,MaxRSS,NodeList > "$L/memory.txt" 2>&1      # it decides nothing
clean
bad=
[ "$rc" -eq 0 ] || bad="a part ended with $rc; "
for ((i = 0; i < NN; i++)); do
  grep -qx "DONE $STEP part $i" "$L/part-$i.log" && [ -f "$OUT/part-$i.tar" ] || bad+="part $i isn't done; "
done
nodes=$(cat "$OUT"/node-?.txt) || bad+="the nodes' names; "
[ "$(sort -u <<< "$nodes"$'\n'"$NODE1" | wc -l)" -eq $(( NN + 1 )) ] || bad+="a repeat would be on the node of its first run: [$(tr '\n' ' ' <<< "$nodes")$NODE1]; "
[ -z "$bad" ] || stop "$bad"
echo "job=$SLURM_JOB_ID commit=$C nodes=[$(tr '\n' ' ' <<< "$nodes")] end=$(date -u +%FT%TZ)" | tee "$L/DONE-$K"
