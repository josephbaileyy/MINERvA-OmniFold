#!/bin/bash
#SBATCH --account=m5425
#SBATCH --constraint=cpu
#SBATCH --qos=regular
#SBATCH --nodes=1
#SBATCH --exclusive
#SBATCH --no-requeue
#SBATCH --export=ALL,HOME=/global/homes/j/josephrb
# MET, the missed-event transfer test at 139.57 MeV (declaration: DECL below; sections 7, 8 and 11). One CPU node,
# 8 lanes x 32 threads. Runs only on the director's go. The checks are sbatch_t3p.sh's, one by one.
#   arguments: <mode> <deploy> <pin> <OUT>; the job's name is met_<mode>, its limit `met_probe.py limit <mode>`.
#   every mode refuses unless <OUT>/fence.txt names the job-name prefixes the director fenced and none of them is
#          queued or running.
#   dry:   stages every shared input once through O_NOATIME, runs the 8 declared unfolds, then the controls.
#   main:  after a clean dry job only; the staged copies are verified again, the dry job's times copied in, every task
#          starts through the gate, then the controls on all 89 products.
#   partb: one task, met_partb.py (another file; the mode refuses while it does not exist). Needs no dry job.
# A wrong pin, mode, name, limit, fence, manifest or queue refuses before anything is written. A refused gate or a failed
# task exits 255, so xargs starts nothing further. Writes only under <OUT>; refuses if this mode's log exists (a stopped
# run is continued only by an addendum the director binds). Nothing printed or logged here is an error quantity, a
# spread or a weight sum: section 11, item 2.
set -o pipefail   # NOT set -u
MODE="${1:?dry|main|partb}"; D="${2:?deploy}"; PIN="${3:?pin}"; OUT="${4:?out}"
DECL=1fc9f2c603d1f3e2288a26a945ada94275406154f9c177f58cb69d8eeb20ba3c
PY="$D/nd-unfolding/missed_event/met_probe.py"
head_sha=$(git -C "$D" rev-parse HEAD 2>/dev/null)
dirty=$(git -C "$D" status --porcelain --untracked-files=no 2>/dev/null | wc -l)
if [ "$head_sha" != "$PIN" ] || [ "$dirty" -ne 0 ]; then
    echo "[met] refusing: deploy HEAD=$head_sha (pinned $PIN), $dirty modified tracked files" >&2; exit 2
fi
case "$MODE" in
    dry|main|partb) ;;
    *) echo "[met] refusing: mode $MODE" >&2; exit 2 ;;
esac
source "$D/setup_salloc_env.sh" > /dev/null 2>&1   # FD-PRR A1: the environment before any python3 call
LIMIT=$(python3 "$PY" limit "$MODE") || { echo "[met] refusing: no declared limit for $MODE" >&2; exit 2; }
LANES=8
if [ -n "$SLURM_JOB_ID" ]; then
    NAME="$SLURM_JOB_NAME"; TL=$(squeue -h -j "$SLURM_JOB_ID" -o %l 2>/dev/null)
    TIME_BIN=/usr/bin/time
elif [ -n "$MET_SMOKE" ]; then   # the tests, outside Slurm: they check the refusals and run made-up files
    NAME="${MET_NAME:-met_$MODE}"; TL="${MET_TIMELIMIT:-$LIMIT}"; LANES="${MET_LANES:-8}"
    TIME_BIN="${MET_TIME_BIN:-/usr/bin/time}"
else
    echo "[met] refusing: not inside a Slurm job" >&2; exit 2
fi
[ "$NAME" = "met_$MODE" ] || { echo "[met] refusing: job name $NAME is not met_$MODE" >&2; exit 2; }
# FD-PRR A3: the limit in every form Slurm prints it; 0 within, 4 above, 3 unreadable
python3 - "$TL" "$LIMIT" <<'EOF'
import sys
def sec(t):
    d, dash, rest = t.partition("-")
    f = rest.split(":") if dash else t.split(":")
    if (dash and not d.isdigit()) or not all(x.isdigit() for x in f) or len(f) > 3:
        raise ValueError(t)
    f = [int(x) for x in f]
    if dash:
        h, m, s = f + [0] * (3 - len(f))
        return int(d) * 86400 + h * 3600 + m * 60 + s
    if len(f) == 1:
        return f[0] * 60
    if len(f) == 2:
        return f[0] * 60 + f[1]
    return f[0] * 3600 + f[1] * 60 + f[2]
try:
    tl, lim = sec(sys.argv[1]), sec(sys.argv[2])
except ValueError:
    sys.exit(3)
sys.exit(0 if tl <= lim else 4)
EOF
trc=$?
[ "$trc" -ne 3 ] || { echo "[met] refusing: could not read the Slurm TimeLimit '$TL'" >&2; exit 2; }
[ "$trc" -ne 4 ] || { echo "[met] refusing: Slurm TimeLimit $TL exceeds the declared $LIMIT" >&2; exit 2; }
[ "$trc" -eq 0 ] || { echo "[met] refusing: the TimeLimit check failed (rc $trc)" >&2; exit 2; }
LIMIT_H=$(python3 -c "import sys; h,m,s=(int(x) for x in sys.argv[1].split(':')); print(h+m/60+s/3600)" "$LIMIT")
L="$OUT/log-$MODE"
[ ! -e "$L" ] || { echo "[met] refusing: $L exists" >&2; exit 2; }
# The director's go names the fenced families; no job stages, writes or runs while any is queued or running. Fails
# closed: no fence file, an empty one, or a squeue that cannot answer refuses.
fence_check() {
    grep -q '[^[:space:]]' "$OUT/fence.txt" 2>/dev/null \
        || { echo "[met] refusing: no $OUT/fence.txt naming the fenced job-name prefixes" >&2; exit 2; }
    sq=$(squeue -h -u "${USER:-josephrb}" -o '%j|%T' 2>/dev/null) || { echo "[met] refusing: squeue failed" >&2; exit 2; }
    while IFS= read -r pre || [ -n "$pre" ]; do
        [ -n "$pre" ] || continue
        hit=$(printf '%s\n' "$sq" | grep -F -- "$pre" | awk -F'|' -v p="$pre" 'index($1, p) == 1')
        [ -z "$hit" ] || { echo "[met] refusing: fenced jobs ($pre*) are queued or running: $hit" >&2; exit 2; }
    done < "$OUT/fence.txt"
}
if [ "$MODE" = dry ]; then
    [ -s "$OUT/manifest.json" ] || { echo "[met] refusing: no $OUT/manifest.json" >&2; exit 2; }
    for x in stage stage.json runs; do
        [ ! -e "$OUT/$x" ] || { echo "[met] refusing: $OUT/$x exists" >&2; exit 2; }
    done
elif [ "$MODE" = main ]; then
    [ -s "$OUT/log-dry/DONE" ] && [ ! -e "$OUT/log-dry/STOP" ] || { echo "[met] refusing: no DONE receipt from the dry job" >&2; exit 2; }
    for id in $(grep -v '^#' "$OUT/queues/dry.tsv" | cut -f1); do
        [ -e "$OUT/log-dry/$id.end" ] || { echo "[met] refusing: dry-job task $id never ended" >&2; exit 2; }
    done
else
    [ -s "$D/nd-unfolding/missed_event/met_partb.py" ] || { echo "[met] refusing: met_partb.py does not exist" >&2; exit 2; }
    [ ! -e "$OUT/partb" ] || { echo "[met] refusing: $OUT/partb exists" >&2; exit 2; }
fi
fence_check
if [ "$MODE" = partb ]; then
    ARGV=$(cd "$D" && python3 "$PY" partb-argv --run-dir "$OUT") || { echo "[met] refusing: Part B's inputs" >&2; exit 2; }
    mkdir -p "$L" "$OUT/partb"
    source "$D/setup_salloc_env.sh" > "$L/env.log" 2>&1
    args=(); while IFS= read -r x; do args+=("$x"); done <<< "$ARGV"
    echo "[met] mode=partb job=$SLURM_JOB_ID host=$(hostname) pin=$PIN limit=$LIMIT start=$(date -u +%FT%TZ)"
    ( cd "$D" && "$TIME_BIN" -v -o "$L/partb.time" python3 "${args[@]}" ) > "$L/partb.log" 2>&1
    rc=$?
    echo "[met] partb rc=$rc end=$(date -u +%FT%TZ)"
    [ "$rc" -eq 0 ] && [ -s "${args[5]}" ] || { echo "rc=$rc" > "$L/FAILED"; echo "[met] STOP: Part B failed or wrote nothing (rc=$rc)" >&2; exit 1; }
    ( cd "$OUT" && sha256sum partb/* ) > "$L/SHA256SUMS"
    echo "{\"mode\": \"partb\", \"tasks\": 1, \"ended\": 1, \"rc\": 0, \"job\": \"$SLURM_JOB_ID\", \"declaration_sha256\": \"$DECL\"}" > "$L/DONE"
    echo "[met] done"
    exit 0
fi
Q="$OUT/queues/$MODE.tsv"
[ -s "$Q" ] || { echo "[met] refusing: no queue $Q" >&2; exit 2; }
# the code pins, the inputs' lists, the manifest and the queue, line for line, before anything is written
( cd "$D" && python3 "$PY" preflight --run-dir "$OUT" --job "$MODE" ) || { echo "[met] refusing: the preflight" >&2; exit 2; }
mkdir -p "$L/tasks"
source "$D/setup_salloc_env.sh" > "$L/env.log" 2>&1
python3 -c "import lightgbm, scipy, numpy" >> "$L/env.log" 2>&1 || { echo "[met] refusing: the environment lacks lightgbm/scipy" >&2; exit 7; }
if [ "$MODE" = dry ]; then
    ( cd "$D" && python3 "$PY" stage --run-dir "$OUT" ) > "$L/stage.log" 2>&1 \
        || { echo "staging refused" > "$L/STOP"; echo "[met] STOP: staging refused; see $L/stage.log" >&2; exit 1; }
else
    ( cd "$D" && python3 "$PY" verify-stage --run-dir "$OUT" ) > "$L/verify-stage.log" 2>&1 \
        || { echo "verify-stage failed" > "$L/STOP"; echo "[met] STOP: a staged copy changed" >&2; exit 1; }
    cp "$OUT"/log-dry/*.start "$OUT"/log-dry/*.end "$L/" || { echo "[met] refusing: dry-job times missing" >&2; exit 2; }
fi
T0=$(python3 -c "import time; print(time.time())")
echo "[met] mode=$MODE job=$SLURM_JOB_ID host=$(hostname) pin=$PIN lanes=$LANES limit=$LIMIT start=$(date -u +%FT%TZ)"
export D Q L T0 LIMIT_H MODE TIME_BIN PY
grep -v '^#' "$Q" | cut -f1 | xargs -P "$LANES" -I{} bash -c '
    id="$1"
    python3 "$PY" gate --task "$id" --queue "$Q" --log "$L" --t0 "$T0" --limit-h "$LIMIT_H" --job "$MODE"
    g=$?
    [ "$g" -eq 4 ] && exit 0
    [ "$g" -eq 0 ] || exit 255
    cols=(); while IFS= read -r x; do cols+=("$x"); done < <(awk -F "\t" -v id="$id" \
        '"'"'$1 == id { for (i = 1; i <= NF; i++) print $i }'"'"' "$Q")
    [ "${#cols[@]}" -gt 4 ] || exit 255
    ( cd "$D" && "$TIME_BIN" -v -o "$L/tasks/$id.time" python3 "nd-unfolding/${cols[3]}" "${cols[@]:4}" ) \
        > "$L/tasks/$id.log" 2>&1 || exit 255
    python3 -c "import time; print(time.time())" > "$L/$id.end.tmp" && mv "$L/$id.end.tmp" "$L/$id.end"' _ {}
rc=$?
echo "[met] queue rc=$rc end=$(date -u +%FT%TZ)"
( cd "$OUT" && find runs -type f -name '*.npz' -print0 | sort -z | xargs -0 sha256sum ) > "$L/SHA256SUMS"
[ -e "$L/STOP" ] && { echo "[met] STOP: see $L/STOP" >&2; exit 1; }
[ "$rc" -eq 0 ] || { echo "rc=$rc" > "$L/FAILED"; echo "[met] STOP: a task failed (rc=$rc)" >&2; exit 1; }
n_q=$(grep -vc '^#' "$Q"); n_end=0
for id in $(grep -v '^#' "$Q" | cut -f1); do [ -e "$L/$id.end" ] && n_end=$((n_end + 1)); done
[ "$n_end" -eq "$n_q" ] || { echo "ended=$n_end of $n_q" > "$L/FAILED"; echo "[met] STOP: $n_end of $n_q tasks ended" >&2; exit 1; }
( cd "$D" && python3 "$PY" controls --run-dir "$OUT" --job "$MODE" --out "$L/controls.json" ) > "$L/controls.log" 2>&1
cc=$?
[ "$cc" -eq 0 ] || { echo "controls rc=$cc" > "$L/STOP"; echo "[met] STOP: a control did not pass (rc=$cc); see $L/controls.log" >&2; exit 1; }
echo "{\"mode\": \"$MODE\", \"tasks\": $n_q, \"ended\": $n_end, \"rc\": 0, \"job\": \"$SLURM_JOB_ID\", \"declaration_sha256\": \"$DECL\"}" > "$L/DONE"
echo "[met] done"
