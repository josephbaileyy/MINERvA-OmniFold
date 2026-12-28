#!/bin/bash
#SBATCH --account=m5425
#SBATCH --constraint=cpu
#SBATCH --qos=regular
#SBATCH --nodes=1
#SBATCH --exclusive
#SBATCH --no-requeue
#SBATCH --export=ALL,HOME=/global/homes/j/josephrb
# The loop tests (declaration: DECL below). One CPU node, eight runs at once. Runs only on the director's go.
# After larger_trees/sbatch_lt.sh.
#   arguments: <mode> <deploy> <pin> <OUT> [repeat|again]; the job's name is loop_<mode>, its limit `lp_probe.py limit <mode>`, but
#   trees and nets have each other's: since 26 December 2026 trees also tries test D's cluster summaries again.
#   first: copies the inputs, control 3 and the cluster summaries, one run of each kind that costs a different time, the
#          controls, the times for the other jobs.
#   trees: every other run without a network; before them, if the first job stopped test D, lp_repair.py beside <OUT>.
#   nets:  every other run with one. Both after a first job whose controls passed; they may run side by side.
#   repeat: once per job, on its own signed line, after a technical failure: a run killed by a signal, or one with an I/O
#          or memory error. Finished runs stay; the first log is kept as log-<mode>-first with whatever the unfinished runs
#          left. A job that stopped at a check, also one inside a run, is not repeated.
#   again: trees only, once, on its own signed line, job name loop_trees2: the one exception to that. The job stopped at a check
#          whose limit was below the rounding of LightGBM (README.md beside the declaration, 28 December 2026). As repeat, but only
#          after exactly that stop, and the runs and the controls go through lp_from_one.py beside <OUT>, which has the new limit.
# A wrong pin, mode, name, limit, fence, manifest, queue, torch folder or number of files refuses (exit 2) before anything is
# written. After a refused gate or a failed run nothing further starts ($L/ABORT), and the job waits for the runs still going:
# with exit 255, xargs would leave at once and Slurm would kill them. Writes only under <OUT>. Nothing printed or logged here is
# a bias, a gain or a spread.
set -o pipefail   # NOT set -u
MODE="${1:?first|trees|nets}"; D="${2:?deploy}"; PIN="${3:?pin}"; OUT="${4:?out}"; REPEAT="${5:-}"
DECL=89884156b7b750d6241990b9c086c191096ddf81eda341a955445c0a7134c2a2
FILES_MAX=3000   # files of all three jobs together, the code copy included
TORCH=/global/common/software/m5425/josephrb/torch-2.16.0-cpu-py311
TORCH_LIST=75e17777f8d19b263b2b4644b849cdd00d9c098fda09d0e5e8499b4b5eaa5f45   # of the list of its files, as c4-timing-20261223/job.sh
PY="$D/nd-unfolding/loop_tests/lp_probe.py"
REPAIR="$(dirname "$OUT")/lp_repair.py"   # sent along like this script: newer than the deploy
REPAIR_SHA=29cf5e80be46d4a6ff79d5dabf246e9afb238ba132c6585f318cbc9a61d31c3c
ONE="$(dirname "$OUT")/lp_from_one.py"   # likewise; only for "again"
ONE_SHA=0fb24af86f3ef272ae61ce08cb57c6aafa79fe0a81b2b6c3549528b3addf52df
KNOWN_STOP="run lp_opL_nominal_s997000 stopped at a check or a fault in the code (rc=2)"
refuse() { echo "[lp] refusing: $*" >&2; exit 2; }
head_sha=$(git -C "$D" rev-parse HEAD 2>/dev/null)
dirty=$(git -C "$D" status --porcelain --untracked-files=no 2>/dev/null | wc -l)
[ "$head_sha" = "$PIN" ] && [ "$dirty" -eq 0 ] || refuse "deploy HEAD=$head_sha (pinned $PIN), $dirty modified tracked files"
case "$MODE" in first|trees|nets) ;; *) refuse "mode $MODE" ;; esac
case "$REPEAT" in
    "") ;;
    repeat) ;;
    again) [ "$MODE" = trees ] || refuse "only trees may run again" ;;
    *) refuse "the fifth argument is repeat, again or nothing" ;;
esac
WANT_NAME="loop_$MODE"; [ "$REPEAT" != again ] || WANT_NAME=loop_trees2
source "$D/setup_salloc_env.sh" > /dev/null 2>&1   # the environment before any python3 call
case "$MODE" in trees) OF=nets ;; nets) OF=trees ;; *) OF=first ;; esac
LIMIT=$(python3 "$PY" limit "$OF") || refuse "no declared limit for $MODE"
LANES_MAX=8
if [ -n "$SLURM_JOB_ID" ]; then
    NAME="$SLURM_JOB_NAME"; TL=$(squeue -h -j "$SLURM_JOB_ID" -o %l 2>/dev/null)
    TIME_BIN=/usr/bin/time
elif [ -n "$LP_SMOKE" ]; then   # the tests, outside Slurm, on made-up files
    NAME="${LP_NAME:-$WANT_NAME}"; TL="${LP_TIMELIMIT:-$LIMIT}"; LANES_MAX="${LP_LANES:-8}"
    TIME_BIN="${LP_TIME_BIN:-/usr/bin/time}"
else
    refuse "not inside a Slurm job"
fi
[ "$NAME" = "$WANT_NAME" ] || refuse "job name $NAME is not $WANT_NAME"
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

done_ok() {  # <part>: its receipt says that every run ended and the controls passed
    python3 - "$OUT/log-$1/DONE" "$DECL" <<'EOF'
import json, sys
try:
    d = json.load(open(sys.argv[1]))
except (OSError, ValueError):
    sys.exit(1)
sys.exit(0 if d.get("controls_pass") is True and d.get("declaration_sha256") == sys.argv[2] else 1)
EOF
}
L="$OUT/log-$MODE"
if [ -z "$REPEAT" ]; then
    [ ! -e "$L" ] || refuse "$L exists"
else
    [ -e "$L" ] || refuse "there is no first $MODE job"
    [ ! -e "$L/DONE" ] || refuse "the $MODE job finished"
    [ ! -e "$L-first" ] || refuse "$MODE was already repeated once"
    if [ "$REPEAT" = again ]; then
        [ "$(cat "$L/STOP" 2>/dev/null)" = "$KNOWN_STOP" ] || refuse "$MODE did not stop at the known check alone"
        [ "$(sha256sum < "$ONE")" = "$ONE_SHA  -" ] || refuse "$ONE is not the reviewed one"
    else
        [ ! -e "$L/STOP" ] || refuse "$MODE stopped at a check: ask the director"
    fi
    [ -s "$OUT/stage.json" ] || refuse "the first job never finished copying the inputs"
    [ "$MODE" != first ] || [ -s "$OUT/prep/extras.npz.sha256" ] || [ -e "$OUT/prep/NO-D" ] || refuse "the first job never finished the cluster summaries"
fi
if [ "$MODE" = first ]; then
    [ -s "$OUT/manifest.json" ] || refuse "no $OUT/manifest.json"
    if [ -z "$REPEAT" ]; then
        for x in stage stage.json prep runs rates.json; do [ ! -e "$OUT/$x" ] || refuse "$OUT/$x exists"; done
    fi
else
    done_ok first && [ -s "$OUT/rates.json" ] || refuse "no first job whose controls passed"
    [ "$MODE" != trees ] || [ ! -e "$OUT/prep/NO-D" ] || [ "$(sha256sum < "$REPAIR")" = "$REPAIR_SHA  -" ] || refuse "$REPAIR is not the reviewed one"
fi
n_files=$(find "$D" "$OUT" -type f | wc -l)
n_q=$(grep -vc '^#' "$OUT/queues/$MODE.tsv" 2>/dev/null) || refuse "no $OUT/queues/$MODE.tsv"
[ $((n_files + 6 * n_q + 40)) -le "$FILES_MAX" ] || refuse "$n_files files are there: this job could pass the limit of $FILES_MAX"
( cd "$D" && python3 "$PY" preflight --run-dir "$OUT" --job "$MODE" ) || refuse "the preflight"
python3 -c "import lightgbm, scipy, numpy" 2>/dev/null || refuse "the environment lacks lightgbm, scipy or numpy"
if [ -n "$LP_SMOKE" ] && [ -z "$SLURM_JOB_ID" ]; then
    TORCH="${LP_TORCH:-}"
elif [ "$MODE" != trees ]; then   # the networks' library is the installed one, file for file
    list=$(set -o pipefail; cd "$TORCH" 2>/dev/null && find . -type f -printf '%P\0' | LC_ALL=C sort -z | xargs -0 sha256sum | sha256sum) \
        && [ "${list%% *}" = "$TORCH_LIST" ] || refuse "$TORCH is not the installed torch"
    PYTHONPATH="$TORCH" python3 -c "import torch, lightgbm; assert torch.__version__ == '2.16.0+cpu'" 2>/dev/null || refuse "torch does not import"
fi

# ---------------------------------------------------------------- from here on it writes, under <OUT> alone
stop() { echo "$1" > "$L/STOP"; echo "[lp] STOP: $1" >&2; exit 1; }
receipt() {  # <controls_pass>
    local d='[]'
    [ ! -e "$OUT/prep/NO-D" ] || d='["D"]'
    echo "{\"job\": \"$MODE\", \"tasks\": $n_todo, \"ended\": $n_end, \"controls_pass\": $1, \"tests_stopped\": $d, \"slurm_job\": \"$SLURM_JOB_ID\", \"declaration_sha256\": \"$DECL\"}" > "$L/DONE"
}
AGAIN=""; [ "$REPEAT" != again ] || AGAIN="$ONE"
probe() { ( cd "$D" && if [ -n "$AGAIN" ]; then python3 "$AGAIN" "$D" "$@" --run-dir "$OUT"; else python3 "$PY" "$@" --run-dir "$OUT"; fi ); }
T0=$(python3 -c "import time; print(time.time())")
echo "[lp] mode=$MODE job=$SLURM_JOB_ID host=$(hostname) pin=$PIN limit=$LIMIT start=$(date -u +%FT%TZ)"
if [ -n "$REPEAT" ]; then   # the finished runs' marks are taken over, what the others left is set aside
    mv "$L" "$L-first" && mkdir -p "$L/tasks" "$L-first/leftovers" || exit 1
    for e in "$L-first"/*.end; do
        [ -e "$e" ] || continue
        id=$(basename "$e" .end)
        cp "$e" "$L-first/$id.start" "$L/" && cp "$L-first/tasks/$id.time" "$L/tasks/" || stop "the first job's marks of $id are not whole"
    done
    left=$(probe leftovers --job "$MODE") || stop "the leftovers can't be listed"
    while IFS= read -r x; do [ -z "$x" ] || mv "$x" "$L-first/leftovers/" || exit 1; done <<< "$left"
    if [ -n "$AGAIN" ]; then   # what the stopped job finished is still what its own list says
        ( cd "$OUT" && sha256sum -c --quiet --strict "$L-first/SHA256SUMS" ) > "$L/finished.log" 2>&1 || stop "a finished product is not the listed one"
        echo "[lp] again: $(grep -c . "$L-first/SHA256SUMS") finished runs stay, checked against $L-first/SHA256SUMS"
    fi
else
    mkdir -p "$L/tasks" || exit 1
fi
if [ "$MODE" = first ] && [ -z "$REPEAT" ]; then
    probe stage > "$L/stage.log" 2>&1 || stop "copying the inputs was refused"
    "$TIME_BIN" -v -o "$L/prepare.time" bash -c 'cd "$1" && exec python3 "$2" prepare --run-dir "$3"' _ "$D" "$PY" "$OUT" > "$L/prepare.log" 2>&1
    r=$?
    [ "$r" -eq 0 ] || [ "$r" -eq 3 ] || stop "the cluster summaries were not made (rc=$r)"
    [ "$r" -eq 0 ] || echo "[lp] test D stopped at control 3, the other tests go on: $(cat "$OUT/prep/NO-D")"
else
    probe verify-stage > "$L/verify-stage.log" 2>&1 || stop "a copied input changed"
fi
if [ "$MODE" = trees ] && [ -e "$OUT/prep/NO-D" ]; then   # whatever happens in it, the other tests' runs follow
    python3 "$REPAIR" --run-dir "$OUT" --code "$D" --log "$L" --t0 "$T0" --limit-h "$LIMIT_H" --time-bin "$TIME_BIN"
    r=$?
    [ ! -e "$OUT/prep/NO-D" ] || echo "[lp] test D doesn't run (rc=$r), the other tests go on"
    [ "$r" -eq 0 ] || [ -e "$OUT/prep/NO-D" ] || stop "test D's mark is gone, but its repair failed (rc=$r)"
fi

probe todo --job "$MODE" > "$L/todo.txt" || stop "the runs can't be listed"
Q="$OUT/queues/$MODE.tsv"
export D OUT Q L T0 LIMIT_H MODE TIME_BIN PY TORCH AGAIN
xargs -P "$LANES_MAX" -I{} bash -c '
    id="$1"
    [ ! -e "$L/ABORT" ] || exit 0
    python3 "$PY" gate --run-dir "$OUT" --task "$id" --job "$MODE" --t0 "$T0" --limit-h "$LIMIT_H"
    g=$?
    [ "$g" -eq 4 ] && exit 0
    [ "$g" -eq 0 ] || { echo "$id: the gate said $g" >> "$L/ABORT"; exit 1; }
    cols=(); while IFS= read -r x; do cols+=("$x"); done < <(awk -F "\t" -v id="$id" \
        '"'"'$1 == id { for (i = 1; i <= NF; i++) print $i }'"'"' "$Q")
    [ "${#cols[@]}" -gt 4 ] || { echo "$id: not in the queue" >> "$L/ABORT"; exit 1; }
    case "$id" in   # torch is on the path of the networks alone
        lp_net*) export PYTHONPATH="$TORCH${PYTHONPATH:+:$PYTHONPATH}" MKL_DYNAMIC=FALSE ;;
    esac
    prog=("nd-unfolding/${cols[3]}"); [ -z "$AGAIN" ] || prog=("$AGAIN" "$D")
    ( cd "$D" && "$TIME_BIN" -v -o "$L/tasks/$id.time" python3 "${prog[@]}" "${cols[@]:4}" ) \
        > "$L/tasks/$id.log" 2>&1
    r=$?
    if [ "$r" -ne 0 ]; then   # 75 or a signal is technical; anything else is a check, or a fault in the code
        [ "$r" -eq 75 ] || [ "$r" -ge 128 ] || echo "run $id stopped at a check or a fault in the code (rc=$r)" >> "$L/STOP"
        echo "$id: rc=$r" >> "$L/ABORT"
        exit 1
    fi
    python3 -c "import time; print(time.time())" > "$L/$id.end.tmp" && mv "$L/$id.end.tmp" "$L/$id.end"' _ {} < "$L/todo.txt"
rc=$?
echo "[lp] $MODE queue rc=$rc end=$(date -u +%FT%TZ)"
[ -z "$AGAIN" ] || grep -hs "^\[lp\] from one: " "$L"/tasks/*.log   # the distances from 1, of refused runs too
probe sums --job "$MODE" || { echo "sums" > "$L/FAILED"; exit 1; }
[ ! -e "$L/STOP" ] || { echo "[lp] STOP: see $L/STOP" >&2; exit 1; }
n_todo=$(grep -c . "$L/todo.txt"); n_end=0
while IFS= read -r id; do [ -e "$L/$id.end" ] && n_end=$((n_end + 1)); done < "$L/todo.txt"
if [ "$rc" -ne 0 ] || [ "$n_end" -ne "$n_todo" ]; then
    echo "rc=$rc ended=$n_end of $n_todo; first: $(head -n 1 "$L/ABORT" 2>/dev/null)" > "$L/FAILED"; echo "[lp] STOP: $n_end of $n_todo tasks ended (rc=$rc)" >&2; exit 1
fi
probe controls --job "$MODE" > "$L/controls.log" 2>&1
cc=$?
[ "$cc" -le 1 ] && [ -s "$L/controls.json" ] || stop "the controls did not run (rc=$cc)"
if [ "$cc" -eq 1 ]; then
    receipt false
    echo "[lp] a control did not pass; see $L/controls.log: ask the director" >&2; exit 1
fi
if [ "$MODE" = first ]; then
    probe rates --t0 "$T0" > "$L/rates.log" 2>&1
    r=$?
    [ "$r" -le 1 ] && [ -s "$OUT/rates.json" ] || stop "the times can't be read"
    [ "$r" -eq 0 ] || stop "the other jobs don't fit into the limits or the node's memory; see $L/rates.log: ask the director"
fi
receipt true
echo "[lp] done"
