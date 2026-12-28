#!/bin/bash
#SBATCH --account=m5425
#SBATCH --constraint=cpu
#SBATCH --qos=regular
#SBATCH --nodes=1
#SBATCH --exclusive
#SBATCH --no-requeue
#SBATCH --export=ALL,HOME=/global/homes/j/josephrb
# The own check of the rule for replacing the method (rule_probe.py; its bound text: blind-rule/RULE-APPLICATION.md). One CPU
# node, 32 threads a run. Runs only on the director's go. After sbatch_lt.sh.
#   arguments: <deploy> <pin> <OUT> [repeat]; the job's name is lt_rule, its limit `rule_probe.py limit`.
#   It copies the inputs into its own run folder, makes the 80 runs, eight at once, and checks the products. OUT/rates.json is a
#   copy of the times that step 1's dry job measured.
#   repeat: once, on its own signed line, after a technical failure: a run killed by a signal, or one with an I/O or memory
#          error. Finished runs stay; the first log is kept as log-check-first with whatever the unfinished runs left. A job that
#          stopped at a check, also one inside a run, is not repeated.
# A wrong pin, name, limit, fence, manifest or queue refuses (exit 2) before anything is written. A refused gate or a
# failed run exits 255, so xargs starts nothing further. Writes only under <OUT>. Nothing printed or logged here is a
# bias, a ratio or a spread.
set -o pipefail   # NOT set -u
J=check; D="${1:?deploy}"; PIN="${2:?pin}"; OUT="${3:?out}"; REPEAT="${4:-}"
PY="$D/nd-unfolding/larger_trees/rule_probe.py"; L="$OUT/log-$J"; Q="$OUT/queues/$J.tsv"
refuse() { echo "[rule] refusing: $*" >&2; exit 2; }
head_sha=$(git -C "$D" rev-parse HEAD 2>/dev/null)
dirty=$(git -C "$D" status --porcelain --untracked-files=no 2>/dev/null | wc -l)
[ "$head_sha" = "$PIN" ] && [ "$dirty" -eq 0 ] || refuse "deploy HEAD=$head_sha (pinned $PIN), $dirty modified tracked files"
( cd "$D/nd-unfolding/larger_trees" && git ls-files --error-unmatch strengths.json draw.json starts.tsv ) > /dev/null 2>&1 \
    || refuse "strengths.json, draw.json and starts.tsv are not all committed"
case "$REPEAT" in
    ""|repeat) ;;
    *) refuse "the fourth argument is repeat or nothing" ;;
esac
source "$D/setup_salloc_env.sh" > /dev/null 2>&1   # the environment before any python3 call
LIMIT=$(python3 "$PY" limit) || refuse "no declared limit"
LANES=8
if [ -n "$SLURM_JOB_ID" ]; then
    NAME="$SLURM_JOB_NAME"; TL=$(squeue -h -j "$SLURM_JOB_ID" -o %l 2>/dev/null)
    TIME_BIN=/usr/bin/time
elif [ -n "$LT_SMOKE" ]; then   # the tests, outside Slurm, on made-up files
    NAME="${LT_NAME:-lt_rule}"; TL="${LT_TIMELIMIT:-$LIMIT}"; LANES="${LT_LANES:-8}"
    TIME_BIN="${LT_TIME_BIN:-/usr/bin/time}"
else
    refuse "not inside a Slurm job"
fi
[ "$NAME" = lt_rule ] || refuse "job name $NAME is not lt_rule"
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

if [ -z "$REPEAT" ]; then
    for x in "log-$J" stage stage.json runs; do [ ! -e "$OUT/$x" ] || refuse "$OUT/$x exists"; done
else
    [ -e "$L" ] || refuse "there is no first job"
    [ ! -e "$L/DONE" ] || refuse "the job finished"
    [ ! -e "$L-first" ] || refuse "the job was already repeated once"
    [ ! -e "$L/STOP" ] || refuse "the job stopped at a check: ask the director"
    [ -s "$OUT/stage.json" ] || refuse "the first job never finished copying the inputs"
fi
[ -s "$OUT/manifest.json" ] && [ -s "$OUT/rates.json" ] || refuse "manifest.json or rates.json is missing in $OUT"
( cd "$D" && python3 "$PY" preflight --run-dir "$OUT" ) || refuse "the preflight"
python3 -c "import lightgbm, scipy, numpy" 2>/dev/null || refuse "the environment lacks lightgbm, scipy or numpy"

# ---------------------------------------------------------------- from here on it writes, under <OUT> alone
stop() { echo "$1" > "$L/STOP"; echo "[rule] STOP: $1" >&2; exit 1; }
receipt() {  # <controls_pass>
    echo "{\"job\": \"$J\", \"tasks\": $n_q, \"ended\": $n_end, \"controls_pass\": $1, \"slurm_job\": \"$SLURM_JOB_ID\"}" > "$L/DONE"
}
T0=$(python3 -c "import time; print(time.time())")
echo "[rule] job=$SLURM_JOB_ID host=$(hostname) pin=$PIN limit=$LIMIT start=$(date -u +%FT%TZ)"
if [ -n "$REPEAT" ]; then   # the finished runs' marks are taken over and leftovers set aside
    mv "$L" "$L-first" && mkdir -p "$L/tasks" "$L-first/leftovers" || exit 1
    for e in "$L-first"/*.end; do
        [ -e "$e" ] || continue
        id=$(basename "$e" .end)
        cp "$e" "$L-first/$id.start" "$L/" && cp "$L-first/tasks/$id.time" "$L/tasks/" || stop "the first job's marks of $id are not whole"
    done
    left=$(cd "$D" && python3 "$PY" leftovers --run-dir "$OUT" --log "$L") || stop "the leftovers can't be listed"
    while IFS= read -r x; do [ -z "$x" ] || mv "$x" "$L-first/leftovers/" || exit 1; done <<< "$left"
    ( cd "$D" && python3 "$PY" verify-stage --run-dir "$OUT" ) > "$L/verify-stage.log" 2>&1 || stop "a copied input changed"
else
    mkdir -p "$L/tasks" || exit 1
    ( cd "$D" && python3 "$PY" stage --run-dir "$OUT" ) > "$L/stage.log" 2>&1 || stop "copying the inputs was refused"
fi

export D Q L T0 LIMIT_H TIME_BIN PY OUT
grep -v '^#' "$Q" | cut -f1 | xargs -P "$LANES" -I{} bash -c '
    id="$1"
    python3 "$PY" gate --task "$id" --queue "$Q" --log "$L" --t0 "$T0" --limit-h "$LIMIT_H" --rates "$OUT/rates.json"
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
echo "[rule] queue rc=$rc end=$(date -u +%FT%TZ)"
( cd "$D" && python3 "$PY" sums --run-dir "$OUT" --log "$L" ) || { echo "sums" > "$L/FAILED"; exit 1; }
[ ! -e "$L/STOP" ] || { echo "[rule] STOP: see $L/STOP" >&2; exit 1; }
n_q=$(grep -vc '^#' "$Q"); n_end=0
for id in $(grep -v '^#' "$Q" | cut -f1); do [ -e "$L/$id.end" ] && n_end=$((n_end + 1)); done
if [ "$rc" -ne 0 ] || [ "$n_end" -ne "$n_q" ]; then
    echo "rc=$rc ended=$n_end of $n_q" > "$L/FAILED"; echo "[rule] STOP: $n_end of $n_q runs ended (rc=$rc)" >&2; exit 1
fi
( cd "$D" && python3 "$PY" controls --run-dir "$OUT" --out "$L/controls.json" ) > "$L/controls.log" 2>&1
cc=$?
[ "$cc" -le 1 ] && [ -s "$L/controls.json" ] || stop "the controls did not run (rc=$cc)"
if [ "$cc" -eq 1 ]; then   # a failed control leaves a receipt that says so
    receipt false
    echo "[rule] a control did not pass; see $L/controls.log: ask the director" >&2; exit 1
fi
receipt true
echo "[rule] done"
