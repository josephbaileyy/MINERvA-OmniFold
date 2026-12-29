#!/bin/bash
# The measuring stick's first round (nd-unfolding/stick_fit, DECLARATION-stick.md): one CPU node, no unfolding, simulated data only.
#   sbatch_stick.sh <clone> <pin> <PW>     the login step submits it (submit_remote.sh), from the folder PW
# In order: the clone is at its pin; the job's name and limit; FD-PRR's records have their committed sha256 (records.sha256); the fits; the
# tables and the rule. stick.py checks the sha256 of every staged file and program itself. FD-PRR's files are read where they are and never
# written; reading them moves their access time, on purpose: it is no protected folder. Writes only under PW/run, refuses if it ran before.
set -o pipefail
D=${1:?clone}; PIN=${2:?pin}; PW=${3:?PW}; OUT=$PW/run; L=$OUT/log
FD=/pscratch/sd/j/josephrb/fd-prr-20261108
READOUT=docs/orchestration/state/measurement-paper/5d-community-20261024/fd/receipts-prr/read/cluster/readout.json
refuse() { echo "[stick] refusing: $*" >&2; exit 2; }
[ "$(git -C "$D" rev-parse HEAD)" = "$PIN" ] && st=$(git -C "$D" status --porcelain) && [ -z "$st" ] || refuse "the clone is not clean at $PIN"
[ "$SLURM_JOB_NAME" = stick_fit ] || refuse "the job's name is [$SLURM_JOB_NAME]"
tl=$(squeue -h -j "$SLURM_JOB_ID" -o %l) && [ "$tl" = 1:00:00 ] || refuse "the job's limit is [$tl], not 1:00:00"
[ -d "$OUT" ] && [ ! -e "$L" ] && [ ! -e "$OUT/fit" ] && [ ! -e "$OUT/read.json" ] || refuse "$OUT is missing, or holds an earlier run"
( cd "$PW" && sha256sum -c --quiet --strict records.sha256 ) || refuse "a record of FD-PRR is missing or changed"
mkdir "$L" || refuse "could not make $L"
# stage-a4.json has no committed sha256: this names the bytes the job used
( cd "$FD" && stat -c '%s %n' stage.json stage-a4.json && sha256sum stage.json stage-a4.json ) > "$L/stage.txt" || refuse "a stage list is missing"
source "$D/setup_salloc_env.sh" > "$L/env.log" 2>&1
cd "$D" || refuse "no $D"
echo "[stick] job=$SLURM_JOB_ID host=$(hostname) pin=$PIN start=$(date -u +%FT%TZ)"
python3 -B nd-unfolding/stick_fit/stick.py fit --queue-dir "$FD/queues" --stage "$FD/stage.json" --out "$OUT/fit" --workers 66 > "$L/fit.log" 2>&1
rc=$?; echo "[stick] fit rc=$rc end=$(date -u +%FT%TZ)"
[ "$rc" -eq 0 ] || { echo "fit rc=$rc" > "$L/FAILED"; exit 1; }
python3 -B nd-unfolding/stick_fit/stick.py read --fit "$OUT/fit" --readout "$READOUT" --out "$OUT/read.json" > "$L/read.log" 2>&1
rc=$?
( cd "$OUT" && sha256sum fit/fit.npz fit/fit.json read.json ) > "$L/SHA256SUMS" || { echo "a result file is missing; read rc=$rc" > "$L/FAILED"; exit 1; }
[ "$rc" -eq 0 ] || { echo "read rc=$rc" > "$L/STOP"; echo "[stick] STOP: a control did not pass (rc=$rc)" >&2; exit 1; }
echo "{\"rc\": 0, \"job\": \"$SLURM_JOB_ID\", \"pin\": \"$PIN\"}" > "$L/DONE"
echo "[stick] done"
