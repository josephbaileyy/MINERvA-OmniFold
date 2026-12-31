#!/bin/bash
#SBATCH --account=m5425
#SBATCH --job-name=smoothround_one
#SBATCH --constraint=cpu
#SBATCH --qos=regular
#SBATCH --nodes=1
#SBATCH --exclusive
#SBATCH --mem=0
#SBATCH --no-requeue
#SBATCH --export=ALL,HOME=/global/homes/j/josephrb
# Candidate 10's rounding test, first experiment (plan: sr_design.PLAN_SHA256). One CPU node, four runs side by side on 32 cores each.
# Runs only on the director's go.
#   arguments: <deploy> <pin> <OUT> <first test's folder> <events> <bkg> [folder of the network rounding test, for today's method]
#   the control "same program" -> candidate 10 without a shift, alone -> do the others fit into the time? -> all other runs -> check
# A wrong pin, name, limit, fence or folder refuses (exit 2) before anything is written. Writes only under <OUT>, and copies the two
# inputs into the node's memory without moving their access times; the copies go when the job ends. After a STOP file or a stopped run
# nothing starts. Going on in the same folder repeats a run that ended early once, never twice.
# Prints counts, times and memory, and whether the controls passed; never how much a result moved.
set -o pipefail   # NOT set -u
D="${1:?deploy}"; PIN="${2:?pin}"; OUT="${3:?out}"; FIRST="${4:?first test}"; EVENTS="${5:?events}"; BKG="${6:?bkg}"; TAKEN="$7"
export PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
refuse() { echo "[sr] refusing: $*" >&2; exit 2; }
head_sha=$(git -C "$D" rev-parse HEAD 2>/dev/null)
dirty=$(git -C "$D" status --porcelain --untracked-files=no 2>/dev/null | wc -l)
[ "$head_sha" = "$PIN" ] && [ "$dirty" -eq 0 ] || refuse "deploy HEAD=$head_sha (pinned $PIN), $dirty modified tracked files"
[ -d "$OUT" ] || refuse "no folder $OUT"
[ -s "$FIRST/manifest.json" ] && [ -s "$FIRST/knots.json" ] || refuse "no manifest or knots of the first test in $FIRST"
[ -s "$EVENTS" ] && [ -s "$BKG" ] || refuse "an input is missing"
[ -z "$TAKEN" ] || [ -d "$TAKEN/runs" ] || refuse "no runs in $TAKEN"
taken=(); [ -z "$TAKEN" ] || taken=(--taken "$TAKEN")
if [ -n "$SLURM_JOB_ID" ]; then
    NAME="$SLURM_JOB_NAME"; TL=$(squeue -h -j "$SLURM_JOB_ID" -o %l 2>/dev/null)
    CONDA=/global/common/software/nersc/pe/conda/24.10.0/Miniforge3-24.7.1-0/bin/conda
    env_on() { unset PYTHONPATH; export PYTHONNOUSERSITE=1; eval "$("$CONDA" shell.bash hook)" && conda activate "$HOME/.conda/envs/root_6_28"; }
    lane() { local a=$(( $1 * 32 )); taskset -c "$a-$((a + 31)),$((a + 128))-$((a + 159))" "${@:2}"; }   # 32 cores with both their threads
elif [ -n "$SR_SMOKE" ]; then   # the tests, outside Slurm
    NAME="${SR_NAME:-smoothround_one}"; TL="${SR_TIMELIMIT:-6:00:00}"
    env_on() { :; }
    lane() { SR_LANE=$1 "${@:2}"; }
else
    refuse "not inside a Slurm job"
fi
[ "$NAME" = smoothround_one ] || refuse "job name $NAME is not smoothround_one"
# fs4_row_exit.py: ROOT can crash while a finished program is ending (KNOWN_ISSUES 176), and that isn't the run's own exit code
sr() { ( env_on > /dev/null 2>&1; cd "$D/nd-unfolding" && exec python3 fs4_row_exit.py smooth_rounding/sr_run.py "$@" ); }
STOP_AT=$(sr stop-at --limit "$TL") || refuse "the time limit $TL"
# nothing starts while a job of a fenced family, or another one of this test, is queued or running. Fails closed.
grep -q '[^[:space:]]' "$OUT/fence.txt" 2>/dev/null || refuse "no $OUT/fence.txt naming the fenced job-name prefixes"
sq=$(squeue -h -u "${USER:-josephrb}" -o '%j|%T|%i' 2>/dev/null) || refuse "squeue failed"
while IFS= read -r pre || [ -n "$pre" ]; do
    [ -n "$pre" ] || continue
    hit=$(printf '%s\n' "$sq" | awk -F'|' -v p="$pre" 'index($1, p) == 1')
    [ -z "$hit" ] || refuse "fenced jobs ($pre*) are queued or running: $hit"
done < "$OUT/fence.txt"
hit=$(printf '%s\n' "$sq" | awk -F'|' -v me="$SLURM_JOB_ID" 'index($1, "smoothround_") == 1 && $3 != me')
[ -z "$hit" ] || refuse "another job of this test is queued or running: $hit"
sr ready --out "$OUT" || refuse "the folder isn't ready"
( env_on > /dev/null 2>&1; python3 -c "import ROOT, lightgbm, sklearn, scipy, numpy" 2>/dev/null ) || refuse "the environment lacks ROOT, lightgbm, sklearn, scipy or numpy"

# ---------------------------------------------------------------- from here on it writes, under <OUT> alone
L="$OUT/log-${SLURM_JOB_ID:-$(date -u +%Y%m%dT%H%M%S%N)}"
mkdir "$L" || refuse "$L exists"
stop() { echo "$1" >> "$OUT/STOP"; echo "[sr] STOP: $1" >&2; exit 1; }
echo "[sr] slurm=$SLURM_JOB_ID host=$(hostname) pin=$PIN limit=$TL start=$(date -u +%FT%TZ)"
sr set-aside --out "$OUT" || stop "a run ended early twice, or the claims can't be set aside"
NODE=$(mktemp -d "${SR_NODE:-/dev/shm}/smoothround.XXXXXX") || stop "no folder in the node's memory"
trap 'rm -rf -- "${NODE:?}"' EXIT
( env_on > /dev/null 2>&1; cd "$D/nd-unfolding" && exec python3 fs4_row_exit.py net_rounding/nr_run.py copy --events "$EVENTS" --bkg "$BKG" --node "$NODE" ) \
    > "$L/copy.log" 2>&1 || stop "an input can't be copied"
files=(--first-test "$FIRST" --events "$NODE/events.npz" --bkg "$NODE/bkg.npz" --out "$OUT")
# the libraries' own threads; the fits set theirs, the trees too
export OPENBLAS_NUM_THREADS=32 OMP_NUM_THREADS=32 MKL_NUM_THREADS=32
export -f sr env_on; export D CONDA
in_lane() { local i="$1"; shift; lane "$i" bash -c 'sr "$@"' sr "$@"; }
if [ ! -e "$OUT/control.json" ]; then
    in_lane 0 control "${files[@]}" > "$L/control.log" 2>&1 || stop "the control 'same program' failed"
    echo "[sr] control done $(date -u +%FT%TZ)"
fi
in_lane 0 worker "${files[@]}" --stage first --stop-at "$STOP_AT" > "$L/first.log" 2>&1
rc=$?
[ "$rc" -eq 0 ] || { echo "[sr] the run without a shift ended with $rc, so no other run starts: ask the director" >&2; exit 1; }
sr price --out "$OUT" --stop-at "$STOP_AT" "${taken[@]}" || { echo "[sr] the other runs don't fit into the time, so none starts: ask the director" >&2; exit 1; }
worker() {  # <lane> <method> ...: 0 the list is done, 3 time is up, 4 another run stopped, 6 the method's stop, 7 another error
    local i="$1" m rc; shift
    for m in "$@"; do
        in_lane "$i" worker "${files[@]}" --stage rest --method "$m" --stop-at "$STOP_AT" "${taken[@]}" > "$L/lane$i-$m.log" 2>&1
        rc=$?
        echo "$rc" > "$L/lane$i-$m.rc"
        [ "$rc" -eq 0 ] || break
    done
}
for i in 0 1 2; do worker "$i" smooth & done
if [ -n "$TAKEN" ]; then worker 3 smooth & else worker 3 trees smooth & fi
wait
echo "[sr] workers ended $(date -u +%FT%TZ): $(cd "$L" && for x in *.rc; do printf '%s=%s ' "${x%.rc}" "$(cat "$x")"; done)"
sr check --out "$OUT" "${taken[@]}" > "$L/check.json"
rc=$?
cat "$L/check.json"
[ "$rc" -eq 0 ] || { echo "[sr] not complete, a run stopped, or a control failed: ask the director" >&2; exit 1; }
echo "[sr] done"
