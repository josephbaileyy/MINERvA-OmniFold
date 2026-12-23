#!/bin/bash
#SBATCH --account=m5425
#SBATCH --constraint=cpu
#SBATCH --qos=regular
#SBATCH --nodes=1
#SBATCH --exclusive
#SBATCH --no-requeue
#SBATCH --time=01:12:00
#SBATCH --job-name=cause_run
#SBATCH --licenses=scratch,cfs
#SBATCH --export=ALL,HOME=/global/homes/j/josephrb
# CAUSE-RUN, steps A and B (cause_run.py). One CPU node, 8 lanes x 32 threads. Runs only on the director's go.
#   arguments: <deploy> <pin> <OUT> <sha256 of OUT/truth.json, or none: then only step A, C0 and B4 run>
# It refuses before writing anything: a wrong pin, name or limit, a fenced job queued or running, an OUT already used.
# Every input is copied once into node memory and compared with its sha256; the copies go away with the job.
# The tasks start in the declared order, 8 at a time, each through the gate: one that wouldn't end in time isn't started.
# A task that fails is noted and the others go on, because no task reads another's product. The checks at the end say
# which parts are complete. Nothing printed or logged here is a sum.
set -o pipefail   # NOT set -u
D="${1:?deploy}"; PIN="${2:?pin}"; OUT="${3:?out}"; TRUTH_SHA="${4:?truth sha256}"
PY="$D/nd-unfolding/cause_run/cause_run.py"
no() { echo "[cause] refusing: $*" >&2; exit 2; }
now() { date +%s.%N; }
T0=$(now)
[ "$(git -C "$D" rev-parse HEAD 2>/dev/null)" = "$PIN" ] || no "the deploy isn't at $PIN"
[ -z "$(git -C "$D" status --porcelain --untracked-files=no 2>&1)" ] || no "the deploy has modified files"
source "$D/setup_salloc_env.sh" > /dev/null 2>&1
LIMIT=$(python3 -B "$PY" limit) || no "no declared limit"
SHM=/dev/shm; LANES=8; TIME_BIN=/usr/bin/time
if [ -n "$SLURM_JOB_ID" ]; then
    NAME="$SLURM_JOB_NAME"; TL=$(squeue -h -j "$SLURM_JOB_ID" -o %l 2>/dev/null); ID=$SLURM_JOB_ID
elif [ -n "$CAUSE_SMOKE" ]; then   # the tests, outside Slurm, on made-up files
    NAME="${CAUSE_NAME:-cause_run}"; TL="${CAUSE_TIMELIMIT:-1:12:00}"; SHM="$CAUSE_SMOKE"; ID=smoke; LANES=2
    TIME_BIN="${CAUSE_TIME_BIN:-/usr/bin/time}"
else
    no "not inside a Slurm job"
fi
[ "$NAME" = cause_run ] || no "the job's name is $NAME"
[ "0$TL" = "$LIMIT" ] || [ "$TL" = "$LIMIT" ] || no "the job's limit is $TL, not $LIMIT"
if [ "$TRUTH_SHA" = none ]; then [ ! -e "$OUT/truth.json" ] || no "a truth table is there, but its sha256 isn't given"
else [ -s "$OUT/truth.json" ] || no "no $OUT/truth.json"; fi
for x in log runs stage.json; do [ ! -e "$OUT/$x" ] || no "$OUT/$x exists"; done
# the fenced job names: fails closed on a missing or empty list and on a squeue that can't answer
grep -q '[^[:space:]]' "$OUT/fence.txt" 2>/dev/null || no "no $OUT/fence.txt"
sq=$(squeue -h -u "${USER:-josephrb}" -o '%j|%T' 2>/dev/null) || no "squeue failed"
while IFS= read -r pre || [ -n "$pre" ]; do
    [ -n "$pre" ] || continue
    ! awk -F'|' -v p="$pre" 'index($1, p) == 1 { f = 1 } END { exit !f }' <<< "$sq" || no "a job named $pre* is there"
done < "$OUT/fence.txt"
L="$OUT/log"; STAGE="$SHM/cause-run-$ID"
[ ! -e "$STAGE" ] || no "$STAGE exists"
mkdir -p "$L" "$OUT/runs"
trap 'rm -rf -- "${STAGE:?}"' EXIT
python3 -B -c "import lightgbm, numpy; print(lightgbm.__version__, numpy.__version__)" > "$L/env.log" 2>&1 \
    || { echo env > "$L/STOP"; echo "[cause] STOP: the environment" >&2; exit 1; }
echo "[cause] job=$ID host=$(hostname) pin=$PIN limit=$LIMIT start=$(date -u +%FT%TZ)"
( cd "$D" && python3 -B "$PY" stage --run-dir "$OUT" --dest "$STAGE" --truth "$OUT/truth.json" \
    --truth-sha256 "$TRUTH_SHA" ) > "$L/stage.log" 2>&1 \
    || { echo staging > "$L/STOP"; echo "[cause] STOP: staging; see log/stage.log" >&2; exit 1; }
echo "[cause] staged=$(date -u +%FT%TZ)"
python3 -B "$PY" queue --stage "$OUT/stage.json" > "$L/queue.txt" && [ -s "$L/queue.txt" ] \
    || { echo queue > "$L/STOP"; echo "[cause] STOP: the queue" >&2; exit 1; }
export D OUT PY L T0 TIME_BIN
END=$(python3 -B -c "import sys; h, m, s = map(int, sys.argv[1].split(':')); print(float(sys.argv[2]) + h*3600 + m*60 + s - 240)" "$LIMIT" "$T0")
export END
# <id>.end is renamed into place: another lane's gate reads it, and an unfinished one would stop that gate
xargs -P "$LANES" -I{} bash -c '
    python3 -B "$PY" gate --task "$1" --stage "$OUT/stage.json" --log "$L" --t0 "$T0" 2>> "$L/gate.err"
    case $? in 0) ;; 5) exit 0 ;; *) echo gate > "$L/$1.failed"; exit 0 ;; esac
    left=$(python3 -B -c "import sys, time; print(max(1, int(float(sys.argv[1]) - time.time())))" "$END")
    ( cd "$D" && "$TIME_BIN" -v -o "$L/$1.time" timeout "$left" python3 -B "$PY" run --task "$1" \
        --stage "$OUT/stage.json" --run-dir "$OUT" ) > "$L/$1.log" 2>&1
    rc=$?
    [ "$rc" -eq 0 ] || { echo "$rc" > "$L/$1.failed"; exit 0; }
    date +%s.%N > "$L/$1.end.tmp" && mv "$L/$1.end.tmp" "$L/$1.end"' _ {} < "$L/queue.txt"
echo "[cause] queue rc=$? end=$(date -u +%FT%TZ)"
( cd "$OUT" && sha256sum runs/*.npz ) > "$L/SHA256SUMS" 2>/dev/null
( cd "$D" && python3 -B "$PY" check --stage "$OUT/stage.json" --run-dir "$OUT" --out "$L/check.json" ) > "$L/check.log" 2>&1
cc=$?
n() { find "$L" -maxdepth 1 -name "*.$1" | wc -l; }
echo "[cause] tasks=$(wc -l < "$L/queue.txt") ended=$(n end) left=$(n left) failed=$(n failed) controls_rc=$cc"
[ "$cc" -eq 0 ] && [ "$(n failed)" -eq 0 ] || { echo "[cause] NOT CLEAN: see log/check.json" >&2; exit 1; }
echo ok > "$L/DONE"
