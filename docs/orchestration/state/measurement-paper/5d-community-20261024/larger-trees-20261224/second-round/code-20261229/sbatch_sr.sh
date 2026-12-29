#!/bin/bash
#SBATCH --account=m5425
#SBATCH --constraint=cpu
#SBATCH --qos=regular
#SBATCH --nodes=1
#SBATCH --exclusive
#SBATCH --no-requeue
#SBATCH --export=ALL,HOME=/global/homes/j/josephrb
# The second round's first tests (rules: RULES below). One CPU node, eight runs at once. Runs only on the director's go.
# After loop_tests/sbatch_lp.sh.
#   arguments: <test0|methods> <deploy> <pin> <OUT> [repeat]; the job's name is sr_<job>, its limit `sr_probe.py limit`.
#   test0:   the eight first fits of the loop, then one regression alone, which is timed, then the other 49.
#   methods: the runs of the case that the manifest names.
#   Whichever comes first in <OUT> copies the inputs and makes the columns; the other one checks them and goes on.
#   repeat: once per job, on its own signed line, after a technical failure: a run killed by a signal, or one with an I/O or memory
#           error. Finished runs stay. A job that stopped at a check, also one inside a run, is not repeated.
# A wrong pin, job, name, limit, fence, manifest, queue or number of files refuses (exit 2) before anything is written. After a refused
# gate or a failed run nothing further starts ($L/ABORT), and the job waits for the runs still going: with exit 255, xargs would leave at
# once and Slurm would kill them. Writes only under <OUT>. Nothing printed or logged here is an error, a ratio or a word of the rules.
set -o pipefail   # NOT set -u
JOB="${1:?test0|methods}"; D="${2:?deploy}"; PIN="${3:?pin}"; OUT="${4:?out}"; REPEAT="${5:-}"
RULES=b1b7b75b68ed4ac46df8426feab917205c98a33cf5db9b24e4a4bdb6ee5a0f5e
FILES_MAX=3000   # files of both jobs together, the code copy included
PY="$D/docs/orchestration/state/measurement-paper/5d-community-20261024/larger-trees-20261224/second-round/code-20261229/sr_probe.py"
refuse() { echo "[sr] refusing: $*" >&2; exit 2; }
head_sha=$(git -C "$D" rev-parse HEAD 2>/dev/null)
dirty=$(git -C "$D" status --porcelain --untracked-files=no 2>/dev/null | wc -l)
[ "$head_sha" = "$PIN" ] && [ "$dirty" -eq 0 ] || refuse "deploy HEAD=$head_sha (pinned $PIN), $dirty modified tracked files"
case "$JOB" in test0|methods) ;; *) refuse "job $JOB" ;; esac
case "$REPEAT" in ""|repeat) ;; *) refuse "the fifth argument is repeat or nothing" ;; esac
[ -s "$OUT/manifest.json" ] || refuse "no $OUT/manifest.json"
source "$D/setup_salloc_env.sh" > /dev/null 2>&1   # the environment before any python3 call
LIMIT=$(python3 "$PY" limit --run-dir "$OUT" --job "$JOB" 2>/dev/null) || refuse "no limit for $JOB: does the manifest name a case?"
LANES_MAX=8
if [ -n "$SLURM_JOB_ID" ]; then
    NAME="$SLURM_JOB_NAME"; TL=$(squeue -h -j "$SLURM_JOB_ID" -o %l 2>/dev/null); TIME_BIN=/usr/bin/time
elif [ -n "$SR_SMOKE" ]; then   # the tests, outside Slurm, on made-up files
    NAME="${SR_NAME:-sr_$JOB}"; TL="${SR_TIMELIMIT:-$LIMIT}"; LANES_MAX="${SR_LANES:-8}"; TIME_BIN="${SR_TIME_BIN:-/usr/bin/time}"
else
    refuse "not inside a Slurm job"
fi
[ "$NAME" = "sr_$JOB" ] || refuse "job name $NAME is not sr_$JOB"
# the limit in every form Slurm prints it; 0 within, 4 above, 3 unreadable. The gate counts with the job's own limit, which may be shorter.
LIMIT_H=$(python3 - "$TL" "$LIMIT" <<'EOP'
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
EOP
)
trc=$?
[ "$trc" -ne 3 ] || refuse "could not read the Slurm TimeLimit '$TL'"
[ "$trc" -ne 4 ] || refuse "Slurm TimeLimit $TL exceeds $LIMIT"
[ "$trc" -eq 0 ] || refuse "the TimeLimit check failed (rc $trc)"
# The director's go names the fenced families; nothing starts while any is queued or running. Fails closed.
grep -q '[^[:space:]]' "$OUT/fence.txt" 2>/dev/null || refuse "no $OUT/fence.txt naming the fenced job-name prefixes"
sq=$(squeue -h -u "${USER:-josephrb}" -o '%j|%T|%i' 2>/dev/null) || refuse "squeue failed"
while IFS= read -r pre || [ -n "$pre" ]; do
    [ -n "$pre" ] || continue
    hit=$(printf '%s\n' "$sq" | awk -F'|' -v p="$pre" 'index($1, p) == 1')
    [ -z "$hit" ] || refuse "fenced jobs ($pre*) are queued or running: $hit"
done < "$OUT/fence.txt"
hit=$(printf '%s\n' "$sq" | awk -F'|' -v me="$SLURM_JOB_ID" 'index($1, "sr_") == 1 && $3 != me')   # the two jobs share <OUT>
[ -z "$hit" ] || refuse "another job of this study is queued or running: $hit"

L="$OUT/log-$JOB"
if [ -z "$REPEAT" ]; then
    [ ! -e "$L" ] || refuse "$L exists"
else
    [ -e "$L" ] || refuse "there is no first $JOB job"
    [ ! -e "$L/DONE" ] || refuse "the $JOB job finished"
    [ ! -e "$L-first" ] || refuse "$JOB was already repeated once"
    [ ! -e "$L/STOP" ] || refuse "$JOB stopped at a check: ask the director"
fi
NEW=""
if [ ! -e "$OUT/stage.json" ]; then
    NEW=1
    for x in stage prep runs; do [ ! -e "$OUT/$x" ] || refuse "$OUT/$x exists, but no $OUT/stage.json: a copy that never finished"; done
elif [ ! -s "$OUT/prep/columns.json" ]; then
    refuse "the columns were never finished"
fi
n_files=$(find "$D" "$OUT" -type f | wc -l)
n_q=$(grep -vc '^#' "$OUT/queues/$JOB.tsv" 2>/dev/null) || refuse "no $OUT/queues/$JOB.tsv"
[ $((n_files + 8 * n_q + 40)) -le "$FILES_MAX" ] || refuse "$n_files files are there: this job could pass the limit of $FILES_MAX"
( cd "$D" && python3 "$PY" preflight --run-dir "$OUT" --job "$JOB" ) || refuse "the preflight"
python3 -c "import lightgbm, scipy, numpy" 2>/dev/null || refuse "the environment lacks lightgbm, scipy or numpy"

# ---------------------------------------------------------------- from here on it writes, under <OUT> alone
stop() { echo "$1" > "$L/STOP"; echo "[sr] STOP: $1" >&2; exit 1; }
probe() { ( cd "$D" && python3 "$PY" "$@" --run-dir "$OUT" ); }
T0=$(python3 -c "import time; print(time.time())")
echo "[sr] job=$JOB slurm=$SLURM_JOB_ID host=$(hostname) pin=$PIN limit=$LIMIT start=$(date -u +%FT%TZ)"
if [ -n "$REPEAT" ]; then   # the finished runs' marks are taken over, what the others left is set aside
    mv "$L" "$L-first" && mkdir -p "$L/tasks" "$L-first/leftovers" || exit 1
    for e in "$L-first"/*.end; do
        [ -e "$e" ] || continue
        id=$(basename "$e" .end)
        cp "$e" "$L-first/$id.start" "$L/" && cp "$L-first/tasks/$id.time" "$L/tasks/" || stop "the first job's marks of $id are not whole"
    done
    left=$(probe leftovers --job "$JOB") || stop "the leftovers can't be listed"
    while IFS= read -r x; do [ -z "$x" ] || mv "$x" "$L-first/leftovers/" || exit 1; done <<< "$left"
else
    mkdir -p "$L/tasks" || exit 1
fi
if [ -n "$NEW" ]; then
    probe stage > "$L/stage.log" 2>&1 || stop "copying the inputs was refused"
    "$TIME_BIN" -v -o "$L/prepare.time" bash -c 'cd "$1" && exec python3 "$2" prepare --run-dir "$3"' _ "$D" "$PY" "$OUT" > "$L/prepare.log" 2>&1
    r=$?
    [ "$r" -eq 0 ] || stop "the columns were not made (rc=$r)"
    grep -h '"stopped"' "$L/prepare.log"
else
    probe verify-stage > "$L/verify-stage.log" 2>&1 || stop "a copied input or a column changed"
fi

Q="$OUT/queues/$JOB.tsv"
export D OUT Q L T0 LIMIT_H JOB TIME_BIN PY
one='
    id="$1"
    [ ! -e "$L/ABORT" ] || exit 0
    python3 "$PY" gate --run-dir "$OUT" --task "$id" --job "$JOB" --t0 "$T0" --limit-h "$LIMIT_H"
    g=$?
    [ "$g" -eq 4 ] && exit 0
    [ "$g" -eq 0 ] || { echo "$id: the gate said $g" >> "$L/ABORT"; exit 1; }
    cols=(); while IFS= read -r x; do cols+=("$x"); done < <(awk -F "\t" -v id="$id" '"'"'$1 == id { for (i = 1; i <= NF; i++) print $i }'"'"' "$Q")
    [ "${#cols[@]}" -gt 4 ] || { echo "$id: not in the queue" >> "$L/ABORT"; exit 1; }
    ( cd "$D" && "$TIME_BIN" -v -o "$L/tasks/$id.time" python3 "$PY" "${cols[@]:4}" ) > "$L/tasks/$id.log" 2>&1
    r=$?
    if [ "$r" -ne 0 ]; then   # 75 or a signal is technical; anything else is a check, or a fault in the code
        [ "$r" -eq 75 ] || [ "$r" -ge 128 ] || echo "run $id stopped at a check or a fault in the code (rc=$r)" >> "$L/STOP"
        echo "$id: rc=$r" >> "$L/ABORT"
        exit 1
    fi
    python3 -c "import time; print(time.time())" > "$L/$id.end.tmp" && mv "$L/$id.end.tmp" "$L/$id.end"'
rc=0; w=0; : > "$L/todo.txt"
while probe todo --job "$JOB" --wave "$w" > "$L/wave$w.txt"; do   # each wave waits for the one before it
    cat "$L/wave$w.txt" >> "$L/todo.txt"
    [ -e "$L/ABORT" ] || xargs -P "$LANES_MAX" -I{} bash -c "$one" _ {} < "$L/wave$w.txt" || rc=$?
    w=$((w + 1))
done
rm -f "$L/wave$w.txt"
[ "$w" -gt 0 ] || stop "the runs can't be listed"
echo "[sr] $JOB queue rc=$rc end=$(date -u +%FT%TZ)"
probe sums --job "$JOB" || { echo "sums" > "$L/FAILED"; exit 1; }
[ ! -e "$L/STOP" ] || { echo "[sr] STOP: see $L/STOP" >&2; exit 1; }
n_todo=$(grep -c . "$L/todo.txt"); n_end=0
while IFS= read -r id; do [ -z "$id" ] || [ ! -e "$L/$id.end" ] || n_end=$((n_end + 1)); done < "$L/todo.txt"
if [ "$rc" -ne 0 ] || [ "$n_end" -ne "$n_todo" ]; then
    echo "rc=$rc ended=$n_end of $n_todo; first: $(head -n 1 "$L/ABORT" 2>/dev/null)" > "$L/FAILED"; echo "[sr] STOP: $n_end of $n_todo tasks ended (rc=$rc)" >&2; exit 1
fi
probe controls --job "$JOB" > "$L/controls.log" 2>&1
cc=$?
[ "$cc" -le 1 ] && [ -s "$L/controls.json" ] || stop "the controls did not run (rc=$cc)"
ok=true; [ "$cc" -eq 0 ] || ok=false
echo "{\"job\": \"$JOB\", \"tasks\": $n_todo, \"ended\": $n_end, \"controls_pass\": $ok, \"slurm_job\": \"$SLURM_JOB_ID\", \"rules_sha256\": \"$RULES\"}" > "$L/DONE"
[ "$cc" -eq 0 ] || { echo "[sr] a control did not pass; see $L/controls.log: ask the director" >&2; exit 1; }
echo "[sr] done"
