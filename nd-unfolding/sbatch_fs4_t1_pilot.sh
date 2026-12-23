#!/bin/bash
#SBATCH --account=m3246_g
#SBATCH --constraint=gpu
#SBATCH --gpus-per-node=4
#SBATCH --qos=regular
#SBATCH --nodes=1
#SBATCH --time=01:15:00
#SBATCH --exclusive
#SBATCH --no-requeue
#SBATCH --job-name=fs4t1_pilot
#SBATCH --export=ALL,HOME=/global/homes/j/josephrb
# Fix study step (iv), T1: the second one-node pilot (T1 erratum 8, section 3; STEP4-T1-INTERFACE-SPEC-ERRATUM-8.md).
# Runs five named rows of the rerun's queue (1 R stability, 2 B0 stability, 2 other B0 rows; fs4_t1_pilot.PILOT_IDS), to
# measure each row's time and peak memory. The rows' commands are run.tsv's with two paths changed: --root names the
# stopped root, read only, for prep's sets and members.json; --out goes under this pilot's own directory.
#   sbatch ... sbatch_fs4_t1_pilot.sh <deploy> <pin> <pilot dir>
# Refuses (exit 2, before anything is written) unless: Slurm's readback shows QOS gpu_regular, TimeLimit 01:15:00 and one
# node; the deploy is at <pin> with no modified or untracked file; <pilot dir> does not exist and is not inside the
# stopped root, the fresh root or set S's folder; and every input file (prep's 354, members.json, set S's five) is at its
# committed sha256. Any task still running 4,200 s into the job is ended.
# Leaves <pilot dir>/records only: times, exit statuses, peaks, the node's MemAvailable every 10 s, REPORT and DELETED.
# The products and the finished tasks' logs are deleted unread; a failed task's log stays, unopened. A job ended by KILL
# or a node failure never gets that far: without records/DELETED, or with products/ still there, nobody opens anything. Exit 0 only if all
# rows finished and were measured.
set -o pipefail   # NOT set -u: setup_salloc_env.sh reads unset variables, and the run jobs do not set it either
ENVLOG=
fail() { [ -z "$ENVLOG" ] || rm -f -- "$ENVLOG"; echo "[fs4pilot] refusing: $*" >&2; exit 2; }
[ $# -eq 3 ] || fail "usage: sbatch_fs4_t1_pilot.sh <deploy> <pin> <pilot dir>"
D="$1"; PIN="$2"; OUT="$3"
DEADLINE_S="${FS4_PILOT_DEADLINE_S:-4200}"; SAMPLE_S="${FS4_PILOT_SAMPLE_S:-10}"   # the local test shortens both
TIME_BIN="${STAB_TIME_BIN:-/usr/bin/time}"   # GNU time; the local test may substitute one
[[ $OUT =~ ^/[A-Za-z0-9._/-]+/fs4-t1-pilot-[0-9]{8}$ ]] || fail "the pilot's directory [$OUT] is not an absolute .../fs4-t1-pilot-<date>"
case "$OUT/" in */../*|*/./*|*//*) fail "the pilot's directory [$OUT] has a . or .. part or an empty one" ;; esac
REAL=$(readlink -m -- "$OUT") || fail "readlink $OUT"
for p in fs4-t1-20261210 fs4-t1-20261222 pfbs-20261210; do   # the stopped root, the fresh root, set S's folder
    p=/pscratch/sd/j/josephrb/$p; rp=$(readlink -m -- "$p") || fail "readlink $p"
    case "$OUT/|$REAL/" in "$p"/*|*"|$p"/*|*"|$rp"/*) fail "the pilot's directory [$OUT] is inside $p" ;; esac
done
[[ $SLURM_JOB_ID =~ ^[0-9]+$ ]] || fail "outside a Slurm job"
[ "$SLURM_JOB_NAME" = fs4t1_pilot ] || fail "the job name is ${SLURM_JOB_NAME:-none}, not fs4t1_pilot"
[ "$SLURM_JOB_NUM_NODES" = 1 ] || fail "the pilot runs on 1 node, the job has ${SLURM_JOB_NUM_NODES:-none}"
JOBINFO=$(scontrol show job "$SLURM_JOB_ID" 2>/dev/null) || fail "scontrol show job failed"
QOS=$(printf '%s\n' "$JOBINFO" | tr ' ' '\n' | sed -n 's/^QOS=//p')
TL=$(printf '%s\n' "$JOBINFO" | tr ' ' '\n' | sed -n 's/^TimeLimit=//p')
[ "$QOS" = gpu_regular ] || fail "QOS is '$QOS', not gpu_regular"
[ "$TL" = 01:15:00 ] || fail "TimeLimit is '$TL', not 01:15:00"
head_sha=$(git -C "$D" rev-parse HEAD 2>/dev/null) || fail "the deploy $D is not a git checkout"
[ "$head_sha" = "$PIN" ] || fail "deploy HEAD=$head_sha, pinned $PIN"
st=$(git --no-optional-locks -C "$D" status --porcelain 2>/dev/null) || st="(git status failed)"
[ -z "$st" ] || fail "the deploy has modified or untracked files"
[ ! -e "$OUT" ] && [ ! -L "$OUT" ] || fail "$OUT exists"
# The run jobs' environment, before the first python3: the nodes' own /usr/bin/python3 is 3.6.15, too old for the helper.
ENVLOG=$(mktemp /tmp/fs4pilot-env.XXXXXX) || fail "mktemp"
source "$D/setup_salloc_env.sh" > "$ENVLOG" 2>&1
python3 -c "import lightgbm, scipy, numpy" >> "$ENVLOG" 2>&1 || fail "the environment lacks lightgbm/scipy"
H="$D/nd-unfolding/fs4_t1_pilot.py"
python3 -I -B "$H" check || fail "the inputs are not all there"

# without -p: it fails if another job made $OUT since the check above, so all that is deleted below is this job's own
mkdir "$OUT" && mkdir "$OUT/records" "$OUT/logs" "$OUT/products" || fail "cannot make $OUT"
R="$OUT/records"
STEP_PID=; MEM_PID=
finish() {   # however the job ends: stop the lanes and the sampler, report, then delete the products and logs
    rc=$?; trap '' TERM INT; trap - EXIT
    [ -z "$STEP_PID" ] || { kill "$STEP_PID" 2>/dev/null; wait "$STEP_PID" 2>/dev/null; }
    [ -z "$MEM_PID" ] || { kill "$MEM_PID" 2>/dev/null; wait "$MEM_PID" 2>/dev/null; }
    python3 -I -B "$H" report --out "$OUT"; rep=$?
    python3 -I -B "$H" clean --out "$OUT"; cl=$?
    echo "[fs4pilot] lanes rc=$rc report rc=$rep clean rc=$cl end=$(date -u +%FT%TZ)"
    [ "$rc" -eq 0 ] && [ "$rep" -eq 0 ] && [ "$cl" -eq 0 ] || exit 1
    exit 0
}
cat "$ENVLOG" > "$R/env.log"; rm -f -- "$ENVLOG"; ENVLOG=
python3 -VV >> "$R/env.log" 2>&1
grep MemTotal /proc/meminfo >> "$R/env.log" 2>&1
# the queue at the rerun's root, made here and checked against the committed fs4_t1_queue.sha256; then the pilot's rows
( cd "$D" && python3 -B nd-unfolding/fs4_t1_queue.py --root /pscratch/sd/j/josephrb/fs4-t1-20261222 --out "$R/queue" ) >> "$R/env.log" 2>&1 \
    && ( cd "$R/queue" && sha256sum -c "$D/nd-unfolding/fs4_t1_queue.sha256" ) >> "$R/env.log" 2>&1 \
    && python3 -I -B "$H" rows --queue "$R/queue" --sums "$D/nd-unfolding/fs4_t1_queue.sha256" --out "$OUT" \
    || { rm -rf -- "${OUT:?}/products" "${OUT:?}/logs"; fail "the pilot's rows could not be made"; }
trap finish EXIT; trap 'exit 143' TERM INT
( while :; do printf '%s\t%s\n' "$(date +%s)" "$(awk '$1 == "MemAvailable:" { print $2 }' /proc/meminfo)"; sleep "$SAMPLE_S"; done ) > "$R/memavailable.tsv" &
MEM_PID=$!
LEFT_S=$((DEADLINE_S - SECONDS)); [ "$LEFT_S" -gt 0 ] || { echo "[fs4pilot] no time left before the lanes" >&2; exit 1; }
export D OUT R TIME_BIN LEFT_S
echo "[fs4pilot] job=$SLURM_JOB_ID host=$(hostname) pin=$PIN start=$(date -u +%FT%TZ) after ${SECONDS} s; tasks may run ${LEFT_S} s"
# The run jobs' lanes on one node: 8 at once, one row each, the row's own command, GNU time around it. Without the gate
# (it only projects the charge) and with timeout inside GNU time, so that an ended task still leaves its measurement.
# --foreground: the KILL after TERM goes to the task alone. Without it timeout kills itself too, before it has collected the
# task, and GNU time then records timeout's own peak.
IFS= read -r -d '' LANES <<'EOF'
unset SLURM_CPUS_PER_TASK
cut -f1 "$R/rows.tsv" | xargs -P 8 -I{} bash -c '
    id="$1"
    cols=(); while IFS= read -r x; do cols+=("$x"); done < <(awk -F "\t" -v id="$id" \
        '"'"'$1 == id { for (i = 1; i <= NF; i++) print $i }'"'"' "$R/rows.tsv")
    [ "${#cols[@]}" -gt 3 ] || exit 1
    date +%s.%N > "$R/$id.start"
    ( cd "$D" && exec "$TIME_BIN" -v -o "$R/$id.time" timeout --foreground -k 10 "$LEFT_S" python3 "nd-unfolding/${cols[2]}" "${cols[@]:3}" ) \
        > "$OUT/logs/$id.log" 2>&1
    rc=$?
    date +%s.%N > "$R/$id.end"; echo "$rc" > "$R/$id.rc"
    [ "$rc" -eq 0 ]' _ {}
EOF
srun --nodes=1 --ntasks=1 --cpus-per-task="$(nproc)" --cpu-bind=none --exclusive --gres=none bash -c "$LANES" &
STEP_PID=$!
wait "$STEP_PID"; rc=$?; STEP_PID=
exit "$rc"
