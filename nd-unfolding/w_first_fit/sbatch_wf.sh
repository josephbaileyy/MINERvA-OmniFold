#!/bin/bash
#SBATCH --account=m5425
#SBATCH --constraint=cpu
#SBATCH --qos=regular
#SBATCH --nodes=1
#SBATCH --exclusive
#SBATCH --no-requeue
#SBATCH --export=ALL,HOME=/global/homes/j/josephrb
# The test without W in the first fit (rules: NOTE below). One CPU node, sixteen runs, eight at once. Runs only on the director's go.
# After loop_tests/sbatch_lp.sh; the parts that are the same are the same line for line.
#   arguments: <deploy> <pin> <OUT> [repeat]; the job's name is loop_w, its limit `wf_probe.py limit`.
#   The preflight checks that loop_first and loop_trees ended cleanly with their controls passed and that their lists carry one
#   sum for each of the six reference runs. The first step then copies those six by their sums.
#   repeat: once, on its own signed line, after a technical failure: a run killed by a signal, or one with an I/O or memory
#          error. Finished runs stay; the first log is kept as log-w-first with whatever the unfinished runs left. A job that
#          stopped at a check, also one inside a run, is not repeated.
# A wrong pin, name, limit, fence, manifest, queue, loop folder or number of files refuses (exit 2) before anything is written.
# After a refused gate or a failed run nothing further starts ($L/ABORT), and the job waits for the runs still going: with exit
# 255, xargs would leave at once and Slurm would kill them. Writes only under <OUT>; the loop tests' folder is only read. Nothing
# printed or logged here is a shift, an error or a spread.
set -o pipefail   # NOT set -u
D="${1:?deploy}"; PIN="${2:?pin}"; OUT="${3:?out}"; REPEAT="${4:-}"
NOTE=bc51091890d15c535640e3766577644f2aca0dbc66e1d94c6ec8df60f3a00579
FILES_MAX=2200   # files of this job, the code copy included
PY="$D/nd-unfolding/w_first_fit/wf_probe.py"
refuse() { echo "[wf] refusing: $*" >&2; exit 2; }
head_sha=$(git -C "$D" rev-parse HEAD 2>/dev/null)
dirty=$(git -C "$D" status --porcelain --untracked-files=no 2>/dev/null | wc -l)
[ "$head_sha" = "$PIN" ] && [ "$dirty" -eq 0 ] || refuse "deploy HEAD=$head_sha (pinned $PIN), $dirty modified tracked files"
case "$REPEAT" in
    "") ;;
    repeat) ;;
    *) refuse "the fourth argument is repeat or nothing" ;;
esac
source "$D/setup_salloc_env.sh" > /dev/null 2>&1   # the environment before any python3 call
LIMIT=$(python3 "$PY" limit) || refuse "no declared limit"
LANES_MAX=8
if [ -n "$SLURM_JOB_ID" ]; then
    NAME="$SLURM_JOB_NAME"; TL=$(squeue -h -j "$SLURM_JOB_ID" -o %l 2>/dev/null)
    TIME_BIN=/usr/bin/time
elif [ -n "$LP_SMOKE" ]; then   # the tests, outside Slurm, on made-up files
    NAME="${LP_NAME:-loop_w}"; TL="${LP_TIMELIMIT:-$LIMIT}"; LANES_MAX="${LP_LANES:-8}"
    TIME_BIN="${LP_TIME_BIN:-/usr/bin/time}"
else
    refuse "not inside a Slurm job"
fi
[ "$NAME" = loop_w ] || refuse "job name $NAME is not loop_w"
# the limit in every form Slurm prints it; 0 within, 4 above, 3 unreadable. The gate counts with the job's own limit, which
# may be shorter than the declared one.
LIMIT_H=$(python3 - "$TL" "$LIMIT" <<'EOF'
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
print(tl / 3600)
sys.exit(0 if tl <= lim else 4)
EOF
)
trc=$?
[ "$trc" -ne 3 ] || refuse "could not read the Slurm TimeLimit '$TL'"
[ "$trc" -ne 4 ] || refuse "Slurm TimeLimit $TL exceeds the declared $LIMIT"
[ "$trc" -eq 0 ] || refuse "the TimeLimit check failed (rc $trc)"
# The director's go names the fenced families; nothing starts while any is queued or running. Fails closed.
grep -q '[^[:space:]]' "$OUT/fence.txt" 2>/dev/null || refuse "no $OUT/fence.txt naming the fenced job-name prefixes"
sq=$(squeue -h -u "${USER:-josephrb}" -o '%j|%T|%i' 2>/dev/null) || refuse "squeue failed"
while IFS= read -r pre || [ -n "$pre" ]; do
    [ -n "$pre" ] || continue
    hit=$(printf '%s\n' "$sq" | awk -F'|' -v p="$pre" 'index($1, p) == 1')
    [ -z "$hit" ] || refuse "fenced jobs ($pre*) are queued or running: $hit"
done < "$OUT/fence.txt"
hit=$(printf '%s\n' "$sq" | awk -F'|' -v n="$NAME" -v me="$SLURM_JOB_ID" '$1 == n && $3 != me')
[ -z "$hit" ] || refuse "another $NAME job is queued or running: $hit"

L="$OUT/log-w"
if [ -z "$REPEAT" ]; then
    [ ! -e "$L" ] || refuse "$L exists"
    for x in ref refs.json runs; do [ ! -e "$OUT/$x" ] || refuse "$OUT/$x exists"; done
else
    [ -e "$L" ] || refuse "there is no first job"
    [ ! -e "$L/DONE" ] || refuse "the job finished"
    [ ! -e "$L-first" ] || refuse "the job was already repeated once"
    [ ! -e "$L/STOP" ] || refuse "the job stopped at a check: ask the director"
    [ -s "$OUT/refs.json" ] || refuse "the first job never finished copying the reference runs"
fi
[ -s "$OUT/manifest.json" ] || refuse "no $OUT/manifest.json"
n_files=$(find "$D" "$OUT" -type f | wc -l)
n_q=$(grep -vc '^#' "$OUT/queues/w.tsv" 2>/dev/null) || refuse "no $OUT/queues/w.tsv"
[ $((n_files + 6 * n_q + 40)) -le "$FILES_MAX" ] || refuse "$n_files files are there: this job could pass the limit of $FILES_MAX"
( cd "$D" && python3 "$PY" preflight --run-dir "$OUT" ) || refuse "the preflight"
python3 -c "import lightgbm, scipy, numpy" 2>/dev/null || refuse "the environment lacks lightgbm, scipy or numpy"

# ---------------------------------------------------------------- from here on it writes, under <OUT> alone
stop() { echo "$1" > "$L/STOP"; echo "[wf] STOP: $1" >&2; exit 1; }
receipt() {  # <controls_pass>
    echo "{\"job\": \"w\", \"tasks\": $n_todo, \"ended\": $n_end, \"controls_pass\": $1, \"slurm_job\": \"$SLURM_JOB_ID\", \"note_sha256\": \"$NOTE\"}" > "$L/DONE"
}
probe() { ( cd "$D" && python3 "$PY" "$@" --run-dir "$OUT" ); }
T0=$(python3 -c "import time; print(time.time())")
echo "[wf] job=$SLURM_JOB_ID host=$(hostname) pin=$PIN limit=$LIMIT start=$(date -u +%FT%TZ)"
if [ -n "$REPEAT" ]; then   # the finished runs' marks are taken over, what the others left is set aside
    mv "$L" "$L-first" && mkdir -p "$L/tasks" "$L-first/leftovers" || exit 1
    for e in "$L-first"/*.end; do
        [ -e "$e" ] || continue
        id=$(basename "$e" .end)
        cp "$e" "$L-first/$id.start" "$L/" && cp "$L-first/tasks/$id.time" "$L/tasks/" || stop "the first job's marks of $id are not whole"
    done
    left=$(probe leftovers) || stop "the leftovers can't be listed"
    while IFS= read -r x; do [ -z "$x" ] || mv "$x" "$L-first/leftovers/" || exit 1; done <<< "$left"
else
    mkdir -p "$L/tasks" || exit 1
    probe references > "$L/references.log" 2>&1 || stop "copying the reference runs was refused"
fi
probe verify-stage > "$L/verify-stage.log" 2>&1 || stop "a copied input changed"

probe todo > "$L/todo.txt" || stop "the runs can't be listed"
Q="$OUT/queues/w.tsv"
export D OUT Q L T0 LIMIT_H TIME_BIN PY
xargs -P "$LANES_MAX" -I{} bash -c '
    id="$1"
    [ ! -e "$L/ABORT" ] || exit 0
    python3 "$PY" gate --run-dir "$OUT" --task "$id" --t0 "$T0" --limit-h "$LIMIT_H"
    g=$?
    [ "$g" -eq 4 ] && exit 0
    [ "$g" -eq 0 ] || { echo "$id: the gate said $g" >> "$L/ABORT"; exit 1; }
    cols=(); while IFS= read -r x; do cols+=("$x"); done < <(awk -F "\t" -v id="$id" \
        '"'"'$1 == id { for (i = 1; i <= NF; i++) print $i }'"'"' "$Q")
    [ "${#cols[@]}" -gt 4 ] || { echo "$id: not in the queue" >> "$L/ABORT"; exit 1; }
    ( cd "$D" && "$TIME_BIN" -v -o "$L/tasks/$id.time" python3 "nd-unfolding/${cols[3]}" "${cols[@]:4}" ) \
        > "$L/tasks/$id.log" 2>&1
    r=$?
    if [ "$r" -ne 0 ]; then   # 75 or a signal is technical; anything else is a check, or a fault in the code
        [ "$r" -eq 75 ] || [ "$r" -ge 128 ] || echo "run $id stopped at a check or a fault in the code (rc=$r)" >> "$L/STOP"
        echo "$id: rc=$r" >> "$L/ABORT"
        exit 1
    fi
    python3 -c "import time; print(time.time())" > "$L/$id.end.tmp" && mv "$L/$id.end.tmp" "$L/$id.end"' _ {} < "$L/todo.txt"
rc=$?
echo "[wf] queue rc=$rc end=$(date -u +%FT%TZ)"
probe sums || { echo "sums" > "$L/FAILED"; exit 1; }
[ ! -e "$L/STOP" ] || { echo "[wf] STOP: see $L/STOP" >&2; exit 1; }
n_todo=$(grep -c . "$L/todo.txt"); n_end=0
while IFS= read -r id; do [ -e "$L/$id.end" ] && n_end=$((n_end + 1)); done < "$L/todo.txt"
if [ "$rc" -ne 0 ] || [ "$n_end" -ne "$n_todo" ]; then
    echo "rc=$rc ended=$n_end of $n_todo; first: $(head -n 1 "$L/ABORT" 2>/dev/null)" > "$L/FAILED"; echo "[wf] STOP: $n_end of $n_todo tasks ended (rc=$rc)" >&2; exit 1
fi
probe controls > "$L/controls.log" 2>&1
cc=$?
[ "$cc" -le 1 ] && [ -s "$L/controls.json" ] || stop "the controls did not run (rc=$cc)"
if [ "$cc" -eq 1 ]; then
    receipt false
    echo "[wf] a control did not pass; see $L/controls.log: ask the director" >&2; exit 1
fi
receipt true
echo "[wf] done"
