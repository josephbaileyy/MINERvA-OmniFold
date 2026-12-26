#!/bin/bash
# The match of the missed events with their true weights (README.md beside this file): one CPU node of m5425 for at most 30 minutes.
#   sbatch ... job.sh <clone> <its commit> <run folder on scratch> <folder for the map in the project space>
# It checks the clone, the job's name and limit, the fence and the Python. Then miss_job.py copies the 335 inputs (44 GB) into the node's memory without moving
# their access times and checks every sum; miss_map.py matches the two lists and tests all 167 variations on the copies; miss_job.py checks the order.
# Only then does the map get its final name in the project space, is read back there and compared. A failure writes STOP and ends the job.
# If the two lists don't fit, explain.log says how many events look alike or stand alone in each playlist. No cross section is made or read.
D=${1:?clone}; C=${2:?commit}; OUT=${3:?run folder}; STORE=${4:?folder for the map}
P=/pscratch/sd/j/josephrb
BANK=$P/eav139-b1-run2/out/bank_v2
SHM=/dev/shm
ENV_WANT="python 3.11.14 numpy 1.26.4"
FENCE="cov2d small139 purity139 met_"                      # these jobs stop if an input's access time moves while they copy it
L=$OUT/log
[ -d "$OUT" ] && [ ! -e "$L" ] || { echo "STOP no $OUT, or $L exists: a run is never continued"; exit 2; }
stop() { echo "STOP $*"; [ ! -d "$L" ] || echo "STOP $*" > "$L/STOP"; echo "end=$(date -u +%FT%TZ)"; exit 2; }
echo "job=$SLURM_JOB_ID node=$(hostname) commit=$C start=$(date -u +%FT%TZ)"
[ -d "$STORE" ] && [ -z "$(ls -A "$STORE")" ] || stop "$STORE isn't an empty folder"
h=$(git -C "$D" rev-parse HEAD) && st=$(git -C "$D" status --porcelain --ignored --untracked-files=all) || stop "git"
[ "$h" = "$C" ] && [ -z "$st" ] || stop "the clone is at $h, not clean at $C: $st"
me=$(squeue -h -j "$SLURM_JOB_ID" -o '%j %l') || stop "squeue"
[ "$me" = "missmap 30:00" ] || stop "this job is [$me], not missmap with a limit of 30:00"
sq=$(squeue -h -u josephrb -o '%j') || stop "squeue"
for n in $FENCE; do ! grep -q "^$n" <<< "$sq" || stop "a job $n* is queued or running"; done
mkdir "$L" || stop "$L"      # from here on the run has started, and submit_remote.sh refuses a second one
unset PYTHONPATH
source "$D/setup_salloc_env.sh" > "$L/env.log" 2>&1
unset PYTHONPATH
export PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
env=$(python3 -I -c 'import sys, numpy; print("python", sys.version.split()[0], "numpy", numpy.__version__)' 2>> "$L/env.log" | tail -n 1)
echo "$env"; [ "$env" = "$ENV_WANT" ] || stop "the Python is not version 2's: $ENV_WANT"
IN=$(mktemp -d "$SHM/missmap-in.XXXXXX") || stop "no folder in memory"
trap '[[ $IN == "$SHM"/missmap-in.* ]] && rm -rf -- "$IN"' EXIT
M=$D/nd-unfolding/missed_event
MANIFEST=$D/docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/inputs-139-20261211/inputs-139.json
python3 -I -B "$M/miss_job.py" copy --bank "$BANK" --manifest "$MANIFEST" --to "$IN/bank_v2" --workers 16 > "$L/copy.log" 2>&1 || stop "the copy of the inputs; see copy.log"
tail -n 1 "$L/copy.log"; date -u +%FT%TZ
/usr/bin/time -v -o "$L/match.time" python3 -I -B "$M/miss_map.py" --bank "$IN/bank_v2" --manifest "$MANIFEST" --out "$IN/map" --workers 16 > "$L/match.log" 2>&1; rc=$?
echo "match rc=$rc"; date -u +%FT%TZ
[ ! -e "$IN/map/report.json" ] || cp "$IN/map/report.json" "$OUT/report.json" || stop "the report"
if [ "$rc" -ne 0 ]; then
  [ -e "$OUT/report.json" ] || python3 -I -B "$M/miss_job.py" explain --bank "$IN/bank_v2" > "$L/explain.log" 2>&1
  stop "the match failed; see match.log, and explain.log if there is no report"
fi
python3 -I -B "$M/miss_job.py" check --bank "$IN/bank_v2" --map "$IN/map/miss_map.npz" --report "$OUT/report.json" > "$L/check.log" 2>&1 || stop "the check of the map; see check.log"
sum=$(sha256sum < "$IN/map/miss_map.npz") && cp "$IN/map/miss_map.npz" "$STORE/miss_map.npz.part" && sync "$STORE/miss_map.npz.part" || stop "the map's copy in the project space"
back=$(dd if="$STORE/miss_map.npz.part" iflag=nocache bs=16M status=none | sha256sum) && [ "$back" = "$sum" ] || stop "the map's copy differs"
mv -n "$STORE/miss_map.npz.part" "$STORE/miss_map.npz" && [ "$(ls -A "$STORE")" = miss_map.npz ] || stop "the map's final name"
( cd "$OUT" && sha256sum report.json "$STORE/miss_map.npz" ) > "$L/SHA256SUMS" || stop "checksums"
echo "job=$SLURM_JOB_ID commit=$C end=$(date -u +%FT%TZ)" | tee "$L/DONE"
