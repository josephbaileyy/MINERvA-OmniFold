#!/bin/bash
#SBATCH --account=m5425
#SBATCH --constraint=cpu
#SBATCH --qos=regular
#SBATCH --nodes=1
#SBATCH --exclusive
#SBATCH --no-requeue
#SBATCH --export=ALL,HOME=/global/homes/j/josephrb
# LT, the larger-tree test (declaration: DECL below; sections 6 to 8). One CPU node, 32 threads a task. Runs only on the
# director's go. After missed_event/sbatch_met.sh.
#   arguments: <mode> <deploy> <pin> <OUT> [repeat]; the job's name is lt_<mode>, its limit `lt_probe.py limit <mode>`.
#   sizes: the six strengths, in a run folder of its own. No unfold.
#   dry:   copies the inputs; part 1, four larger-tree runs at once; the check (controls, memory); part 2, 14 runs, eight
#          at once; the controls; the times for main A and B.
#   mainA: 32 runs, eight at once, after a dry job whose controls passed.
#   mainB: the 32 rounding repeats, eight at once, only after a pass: the preflight wants the finished grade as OUT/grade.json.
#   repeat: once per job, on its own signed line, after a technical failure: a run killed by a signal, or one with an I/O
#          or memory error. Finished runs stay; the first log is kept as log-<part>-first with whatever the unfinished runs
#          left. A job that stopped at a check, also one inside a run, is not repeated.
# A wrong pin, mode, name, limit, fence, manifest or queue refuses (exit 2) before anything is written. A refused gate or a
# failed task exits 255, so xargs starts nothing further. Writes only under <OUT>. Nothing printed or logged here is a
# bias, a gain or a spread.
set -o pipefail   # NOT set -u
MODE="${1:?sizes|dry|mainA|mainB}"; D="${2:?deploy}"; PIN="${3:?pin}"; OUT="${4:?out}"; REPEAT="${5:-}"
DECL=d0be120e5831337a78362faff11da3ce93dc2b9ba8fb5a22b54fbd8dddaae5d6
PY="$D/nd-unfolding/larger_trees/lt_probe.py"
refuse() { echo "[lt] refusing: $*" >&2; exit 2; }
head_sha=$(git -C "$D" rev-parse HEAD 2>/dev/null)
dirty=$(git -C "$D" status --porcelain --untracked-files=no 2>/dev/null | wc -l)
[ "$head_sha" = "$PIN" ] && [ "$dirty" -eq 0 ] || refuse "deploy HEAD=$head_sha (pinned $PIN), $dirty modified tracked files"
case "$MODE" in
    sizes) PARTS="" ;;
    dry) PARTS="dry1 dry2" ;;
    mainA|mainB) PARTS="$MODE" ;;
    *) refuse "mode $MODE" ;;
esac
[ "$MODE" = sizes ] || ( cd "$D/nd-unfolding/larger_trees" && git ls-files --error-unmatch strengths.json draw.json ) > /dev/null 2>&1 \
    || refuse "strengths.json and draw.json are not both committed"
case "$REPEAT" in
    "") ;;
    repeat) [ "$MODE" != sizes ] || refuse "the sizes job is not repeated here: give it a new folder" ;;
    *) refuse "the fifth argument is repeat or nothing" ;;
esac
source "$D/setup_salloc_env.sh" > /dev/null 2>&1   # the environment before any python3 call
LIMIT=$(python3 "$PY" limit "$MODE") || refuse "no declared limit for $MODE"
LANES_MAX=8
if [ -n "$SLURM_JOB_ID" ]; then
    NAME="$SLURM_JOB_NAME"; TL=$(squeue -h -j "$SLURM_JOB_ID" -o %l 2>/dev/null)
    TIME_BIN=/usr/bin/time
elif [ -n "$LT_SMOKE" ]; then   # the tests, outside Slurm, on made-up files
    NAME="${LT_NAME:-lt_$MODE}"; TL="${LT_TIMELIMIT:-$LIMIT}"; LANES_MAX="${LT_LANES:-8}"
    TIME_BIN="${LT_TIME_BIN:-/usr/bin/time}"
else
    refuse "not inside a Slurm job"
fi
[ "$NAME" = "lt_$MODE" ] || refuse "job name $NAME is not lt_$MODE"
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
for p in ${PARTS:-sizes}; do
    if [ -z "$REPEAT" ]; then
        [ ! -e "$OUT/log-$p" ] || refuse "$OUT/log-$p exists"
    elif [ ! -e "$OUT/log-$p/DONE" ]; then
        [ ! -e "$OUT/log-$p-first" ] || refuse "$p was already repeated once"
        [ ! -e "$OUT/log-$p/STOP" ] || refuse "$p stopped at a check: ask the director"
    fi
done
if [ -n "$REPEAT" ]; then
    f="${PARTS%% *}"; l="${PARTS##* }"
    [ -e "$OUT/log-$f" ] || refuse "there is no first $MODE job"
    [ ! -e "$OUT/log-$l/DONE" ] || refuse "the $MODE job finished"
    [ -s "$OUT/stage.json" ] || refuse "the first job never finished copying the inputs"
fi
case "$MODE" in
    sizes) [ ! -e "$OUT/stage" ] && [ ! -e "$OUT/strengths.json" ] || refuse "$OUT holds an earlier sizes job" ;;
    dry) [ -s "$OUT/manifest.json" ] || refuse "no $OUT/manifest.json"
         if [ -z "$REPEAT" ]; then
             for x in stage stage.json runs between.json rates.json; do [ ! -e "$OUT/$x" ] || refuse "$OUT/$x exists"; done
         fi ;;
    *) done_ok dry2 && [ -s "$OUT/rates.json" ] || refuse "no dry job whose controls passed" ;;
esac
( cd "$D" && python3 "$PY" preflight --run-dir "$OUT" --job "$MODE" ) || refuse "the preflight"
python3 -c "import lightgbm, scipy, numpy" 2>/dev/null || refuse "the environment lacks lightgbm, scipy or numpy"

# ---------------------------------------------------------------- from here on it writes, under <OUT> alone
stop() { echo "$2" > "$OUT/log-$1/STOP"; echo "[lt] STOP: $2" >&2; exit 1; }
receipt() {  # <part> <tasks> <ended> <controls_pass>
    echo "{\"job\": \"$1\", \"tasks\": $2, \"ended\": $3, \"controls_pass\": $4, \"slurm_job\": \"$SLURM_JOB_ID\", \"declaration_sha256\": \"$DECL\"}" > "$OUT/log-$1/DONE"
}
T0=$(python3 -c "import time; print(time.time())")
echo "[lt] mode=$MODE job=$SLURM_JOB_ID host=$(hostname) pin=$PIN limit=$LIMIT start=$(date -u +%FT%TZ)"
if [ "$MODE" = sizes ]; then
    mkdir -p "$OUT/log-sizes"
    ( cd "$D" && python3 "$PY" sizes --run-dir "$OUT" ) > "$OUT/log-sizes/sizes.log" 2>&1 || stop sizes "the sizes job failed"
    ( cd "$OUT" && sha256sum strengths.json ) > "$OUT/log-sizes/SHA256SUMS"
    receipt sizes 1 1 true
    echo "[lt] done"
    exit 0
fi

prepare() {  # <part>: its log folder; in a repeat, the finished runs' marks are taken over and leftovers set aside
    L="$OUT/log-$1"
    if [ -n "$REPEAT" ] && [ -e "$L" ]; then
        mv "$L" "$L-first" && mkdir -p "$L/tasks" "$L-first/leftovers" || exit 1
        for e in "$L-first"/*.end; do
            [ -e "$e" ] || continue
            id=$(basename "$e" .end)
            cp "$e" "$L-first/$id.start" "$L/" && cp "$L-first/tasks/$id.time" "$L/tasks/" || stop "$1" "the first job's marks of $id are not whole"
        done
        left=$(cd "$D" && python3 "$PY" leftovers --run-dir "$OUT" --job "$1" --log "$L") || stop "$1" "the leftovers can't be listed"
        while IFS= read -r x; do [ -z "$x" ] || mv "$x" "$L-first/leftovers/" || exit 1; done <<< "$left"
    else
        mkdir -p "$L/tasks" || exit 1
    fi
}

run_part() {  # <part> <lanes> [--rates FILE]
    J="$1"; L="$OUT/log-$1"; Q="$OUT/queues/$1.tsv"; lanes="$2"; RATES="$3"
    [ "$lanes" -le "$LANES_MAX" ] || lanes="$LANES_MAX"
    export D Q L T0 LIMIT_H J TIME_BIN PY RATES
    grep -v '^#' "$Q" | cut -f1 | xargs -P "$lanes" -I{} bash -c '
        id="$1"
        python3 "$PY" gate --task "$id" --queue "$Q" --log "$L" --t0 "$T0" --limit-h "$LIMIT_H" --job "$J" ${RATES:+--rates "$RATES"}
        g=$?
        [ "$g" -eq 4 ] && exit 0
        [ "$g" -eq 0 ] || exit 255
        cols=(); while IFS= read -r x; do cols+=("$x"); done < <(awk -F "\t" -v id="$id" \
            '"'"'$1 == id { for (i = 1; i <= NF; i++) print $i }'"'"' "$Q")
        [ "${#cols[@]}" -gt 4 ] || exit 255
        ( cd "$D" && "$TIME_BIN" -v -o "$L/tasks/$id.time" python3 "nd-unfolding/${cols[3]}" "${cols[@]:4}" ) \
            > "$L/tasks/$id.log" 2>&1
        r=$?
        if [ "$r" -ne 0 ]; then   # 75 or a signal is technical; anything else is a check, or a fault in the code
            [ "$r" -eq 75 ] || [ "$r" -ge 128 ] || echo "run $id stopped at a check or a fault in the code (rc=$r)" >> "$L/STOP"
            exit 255
        fi
        python3 -c "import time; print(time.time())" > "$L/$id.end.tmp" && mv "$L/$id.end.tmp" "$L/$id.end"' _ {}
    rc=$?
    echo "[lt] $J queue rc=$rc end=$(date -u +%FT%TZ)"
    ( cd "$D" && python3 "$PY" sums --run-dir "$OUT" --job "$J" --log "$L" ) || { echo "sums" > "$L/FAILED"; exit 1; }
    [ ! -e "$L/STOP" ] || { echo "[lt] STOP: see $L/STOP" >&2; exit 1; }
    n_q=$(grep -vc '^#' "$Q"); n_end=0
    for id in $(grep -v '^#' "$Q" | cut -f1); do [ -e "$L/$id.end" ] && n_end=$((n_end + 1)); done
    if [ "$rc" -ne 0 ] || [ "$n_end" -ne "$n_q" ]; then
        echo "rc=$rc ended=$n_end of $n_q" > "$L/FAILED"; echo "[lt] STOP: $n_end of $n_q tasks ended (rc=$rc)" >&2; exit 1
    fi
}

finish() {  # <part> <job>: the controls, then the receipt; a failed control leaves a receipt that says so
    ( cd "$D" && python3 "$PY" controls --run-dir "$OUT" --job "$2" --out "$OUT/log-$1/controls.json" ) > "$OUT/log-$1/controls.log" 2>&1
    cc=$?
    [ "$cc" -le 1 ] && [ -s "$OUT/log-$1/controls.json" ] || stop "$1" "the controls did not run (rc=$cc)"
    if [ "$cc" -eq 1 ]; then
        receipt "$1" "$n_q" "$n_end" false
        echo "[lt] a control did not pass; see $OUT/log-$1/controls.log: ask the director" >&2; exit 1
    fi
}

if [ "$MODE" = dry ]; then
    if [ ! -e "$OUT/log-dry1/DONE" ]; then
        prepare dry1
        if [ -z "$REPEAT" ]; then
            ( cd "$D" && python3 "$PY" stage --run-dir "$OUT" ) > "$L/stage.log" 2>&1 || stop dry1 "copying the inputs was refused"
        else
            ( cd "$D" && python3 "$PY" verify-stage --run-dir "$OUT" ) > "$L/verify-stage.log" 2>&1 || stop dry1 "a copied input changed"
        fi
        run_part dry1 4
        ( cd "$D" && python3 "$PY" between --run-dir "$OUT" --out "$OUT/between.json" ) > "$L/between.log" 2>&1 \
            || stop dry1 "the check after part 1 did not pass; see $L/between.log"
        receipt dry1 "$n_q" "$n_end" true
    else
        ( cd "$D" && python3 "$PY" verify-stage --run-dir "$OUT" ) || { echo "[lt] STOP: a copied input changed" >&2; exit 1; }
    fi
    prepare dry2
    run_part dry2 8
    finish dry2 dry
    ( cd "$D" && python3 "$PY" rates --run-dir "$OUT" --out "$OUT/rates.json" ) > "$L/rates.log" 2>&1 || stop dry2 "the times can't be read"
    receipt dry2 "$n_q" "$n_end" true
else
    prepare "$MODE"
    ( cd "$D" && python3 "$PY" verify-stage --run-dir "$OUT" ) > "$L/verify-stage.log" 2>&1 || stop "$MODE" "a copied input changed"
    run_part "$MODE" 8 "$OUT/rates.json"
    finish "$MODE" "$MODE"
    receipt "$MODE" "$n_q" "$n_end" true
fi
echo "[lt] done"
