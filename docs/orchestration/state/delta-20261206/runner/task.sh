#!/bin/bash
# One array task on Delta. Called by job.sbatch as: task.sh <RUN> <LISTFILE>
# Runs tier3's M5 runner, unmodified, on one line of LISTFILE in job-local /tmp. Writes only $RUN/results/task-<i>/.
set -u
RUN=$1; LIST=$2; i=${SLURM_ARRAY_TASK_ID:-0}
. "$RUN/campaign.env" || exit 3          # PKG, RUNNER_SHA, M5, VENV, SRC_SHA (from the committed MANIFEST)
OUT="$RUN/results/task-$i"; mkdir -p "$RUN/results"; mkdir "$OUT" || exit 3
log() { echo "$*" >> "$OUT/receipt.txt"; }
NAMES=$(sed -n "$((i + 1))p" "$RUN/$LIST")
[ -n "$NAMES" ] || { log "REFUSED: no line $((i + 1)) in $LIST"; exit 3; }
W="/tmp/mnv-${SLURM_JOB_ID:-nojob}-$i"
mkdir "$W" || { log "REFUSED: $W exists"; exit 3; }
trap 'rm -rf "${W:?}"' EXIT
log "task $i names: $NAMES"; log "utc_start $(date -u +%FT%TZ) host $(hostname) job ${SLURM_JOB_ID:-} array ${SLURM_ARRAY_JOB_ID:-}_${i}"
got=$(sha256sum "$RUN/src.tar.gz" | cut -d' ' -f1); [ "$got" = "$SRC_SHA" ] || { log "REFUSED: src.tar.gz $got != $SRC_SHA"; exit 3; }
tar -xzf "$RUN/src.tar.gz" -C "$W" || { log "REFUSED: extract failed"; exit 3; }
G="$W/$PKG/gpu-bulk"
got=$(sha256sum "$G/mutants_ibucovf_bulk.py" | cut -d' ' -f1); [ "$got" = "$RUNNER_SHA" ] || { log "REFUSED: runner $got != $RUNNER_SHA"; exit 3; }
log "m5 $M5 src_sha $SRC_SHA"
(cd "$G" && sha256sum mutants_ibucovf_bulk.py test_ibucovf_bulk.py ibucovf_bulk.py ibucovf_bulk_connect.template.sh) >> "$OUT/receipt.txt" 2>&1
module load cray-python/3.12.12 >/dev/null 2>&1
export PATH="$VENV/env/bin:$PATH" TMPDIR="$W/tmp"; mkdir "$TMPDIR"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
log "python3 $(command -v python3) | $(python3 -VV 2>&1)"
log "numpy $(python3 -I -c 'import numpy; print(numpy.__version__)' 2>&1)"
log "tar $(tar --version | head -1) | nproc $(nproc) | /tmp $(df -h /tmp | tail -1)"
cd "$G" || exit 3
# tier3's exact command; $NAMES word-splits into the mutant names on purpose
python3 -I -B mutants_ibucovf_bulk.py $NAMES > "$OUT/runner.out" 2>&1
rc=$?
log "runner_rc $rc"; log "utc_end $(date -u +%FT%TZ)"
exit 0
