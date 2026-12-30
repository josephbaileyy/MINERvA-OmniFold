#!/bin/bash
#SBATCH --account=m3246_g
#SBATCH --constraint=gpu&hbm40g
#SBATCH --qos=regular
#SBATCH --nodes=1
#SBATCH --exclusive
#SBATCH --gpus-per-node=4
#SBATCH --no-requeue
#SBATCH --export=ALL,HOME=/global/homes/j/josephrb
# The rounding test for networks (plan: nr_design.PLAN_SHA256). One GPU node: four workers with networks, one on each GPU, and
# one with today's method on 32 of the processors: beside them if the memory measured by the first job allows it, else after them.
# Runs only on the director's go.
#   arguments: <job> <deploy> <pin> <OUT> <events> <bkg> [method]; the job's name is netround_<job>, its limit nr_design.LIMITS_S.
#   first: the background fit, one run of each kind and the repeats.   main: every other run.
#   more: shifts 11 to 20 for the one method named last.
# A wrong pin, job, name, limit, fence or folder refuses (exit 2) before anything is written. Writes only under <OUT>, and copies the two
# inputs into the node's memory without moving their access times; the copies go when the job ends. If the
# first job ends in any way but a full pass, its finished runs stay, but going on needs a new version of the launch package with new
# folder names. After a STOP file nothing starts.
# Prints counts, times and memory, and whether the controls passed; never how much a result moved.
set -o pipefail   # NOT set -u
JOB="${1:?first|main|more}"; D="${2:?deploy}"; PIN="${3:?pin}"; OUT="${4:?out}"; EVENTS="${5:?events}"; BKG="${6:?bkg}"; METHOD="$7"
export PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
refuse() { echo "[nr] refusing: $*" >&2; exit 2; }
head_sha=$(git -C "$D" rev-parse HEAD 2>/dev/null)
dirty=$(git -C "$D" status --porcelain --untracked-files=no 2>/dev/null | wc -l)
[ "$head_sha" = "$PIN" ] && [ "$dirty" -eq 0 ] || refuse "deploy HEAD=$head_sha (pinned $PIN), $dirty modified tracked files"
case "$JOB:$METHOD" in first:|main:|more:net1|more:net2|more:trees) ;; *) refuse "job $JOB $METHOD" ;; esac
[ -d "$OUT" ] || refuse "no folder $OUT"
[ -s "$EVENTS" ] && [ -s "$BKG" ] || refuse "an input is missing"
which=(--job "$JOB" --out "$OUT"); [ -z "$METHOD" ] || which+=(--method "$METHOD")
if [ -n "$SLURM_JOB_ID" ]; then
    NAME="$SLURM_JOB_NAME"; TL=$(squeue -h -j "$SLURM_JOB_ID" -o %l 2>/dev/null)
    CONDA=/global/common/software/nersc/pe/conda/24.10.0/Miniforge3-24.7.1-0/bin/conda
    trees_env() { unset PYTHONPATH; export PYTHONNOUSERSITE=1; eval "$("$CONDA" shell.bash hook)" && conda activate "$HOME/.conda/envs/root_6_28"; }
    nets_env() { unset PYTHONPATH; export PYTHONNOUSERSITE=1; type module > /dev/null 2>&1 || source /etc/profile; module load pytorch/2.6.0; }
elif [ -n "$NR_SMOKE" ]; then   # the tests, outside Slurm
    NAME="${NR_NAME:-netround_$JOB}"; TL="${NR_TIMELIMIT:-1:00:00}"
    trees_env() { export NR_ENV=trees; }
    nets_env() { export NR_ENV=nets; }
else
    refuse "not inside a Slurm job"
fi
[ "$NAME" = "netround_$JOB" ] || refuse "job name $NAME is not netround_$JOB"
# fs4_row_exit.py: ROOT can crash while a finished program is ending (KNOWN_ISSUES 176), and that isn't the run's own exit code
nr() { ( cd "$D/nd-unfolding" && exec python3 fs4_row_exit.py net_rounding/nr_run.py "$@" ); }
in_trees() { ( trees_env > /dev/null 2>&1; nr "$@" ); }
in_nets() { ( nets_env > /dev/null 2>&1; export CUBLAS_WORKSPACE_CONFIG=:4096:8 OMP_NUM_THREADS=8 MKL_NUM_THREADS=8; nr "$@" ); }
STOP_AT=$(in_trees stop-at --job "$JOB" --limit "$TL") || refuse "the time limit $TL"
# nothing starts while a job of a fenced family, or another one of this test, is queued or running. Fails closed.
grep -q '[^[:space:]]' "$OUT/fence.txt" 2>/dev/null || refuse "no $OUT/fence.txt naming the fenced job-name prefixes"
sq=$(squeue -h -u "${USER:-josephrb}" -o '%j|%T|%i' 2>/dev/null) || refuse "squeue failed"
while IFS= read -r pre || [ -n "$pre" ]; do
    [ -n "$pre" ] || continue
    hit=$(printf '%s\n' "$sq" | awk -F'|' -v p="$pre" 'index($1, p) == 1')
    [ -z "$hit" ] || refuse "fenced jobs ($pre*) are queued or running: $hit"
done < "$OUT/fence.txt"
hit=$(printf '%s\n' "$sq" | awk -F'|' -v me="$SLURM_JOB_ID" 'index($1, "netround_") == 1 && $3 != me')
[ -z "$hit" ] || refuse "another job of this test is queued or running: $hit"
in_trees ready "${which[@]}" || refuse "the folder isn't ready for the $JOB job"
( trees_env > /dev/null 2>&1; python3 -c "import ROOT, lightgbm, sklearn, scipy, numpy" 2>/dev/null ) || refuse "today's environment lacks ROOT, lightgbm, sklearn, scipy or numpy"
( nets_env > /dev/null 2>&1; python3 -c "import torch, scipy, numpy; assert torch.cuda.device_count() == 4" 2>/dev/null ) || refuse "no PyTorch with four GPUs"

# ---------------------------------------------------------------- from here on it writes, under <OUT> alone
L="$OUT/log-$JOB-${SLURM_JOB_ID:-$(date -u +%Y%m%dT%H%M%S%N)}"
mkdir "$L" || refuse "$L exists"
stop() { echo "$1" >> "$OUT/STOP"; echo "[nr] STOP: $1" >&2; }
echo "[nr] job=$JOB $METHOD slurm=$SLURM_JOB_ID host=$(hostname) pin=$PIN limit=$TL start=$(date -u +%FT%TZ)"
in_trees set-aside --out "$OUT" || { stop "the claims can't be set aside"; exit 1; }
NODE=$(mktemp -d "${NR_NODE:-/dev/shm}/netround.XXXXXX") || { stop "no folder in the node's memory"; exit 1; }
trap 'rm -rf -- "${NODE:?}"' EXIT
in_trees copy --events "$EVENTS" --bkg "$BKG" --node "$NODE" > "$L/copy.log" 2>&1 || { stop "an input can't be copied"; exit 1; }
files=(--events "$NODE/events.npz" --bkg "$NODE/bkg.npz")
if [ "$JOB" = first ]; then
    in_trees background --out "$OUT" "${files[@]}" > "$L/background.log" 2>&1 || { stop "the background fit failed"; exit 1; }
    echo "[nr] background fit done $(date -u +%FT%TZ)"
fi
worker() {  # <name> <trees|nets> <arguments>: 0 the list is done, 3 time is up, 4 another worker stopped
    local name="$1" env="$2" rc; shift 2
    "in_$env" worker --kind "$env" "${which[@]}" "${files[@]}" --stop-at "$STOP_AT" "$@" > "$L/$name.log" 2>&1
    rc=$?
    echo "$rc" > "$L/$name.rc"
    case "$rc" in 0|3|4) ;; *) stop "worker $name ended with $rc" ;; esac
}
if [ "$METHOD" != trees ]; then
    for i in 0 1 2 3; do CUDA_VISIBLE_DEVICES=$i worker "gpu$i" nets --device cuda:0 & done
    [ -n "$METHOD" ] || in_trees together --job "$JOB" --out "$OUT" || { echo "[nr] today's method waits for the networks"; wait; }
fi
case "$METHOD" in net*) ;; *) worker trees trees & ;; esac
wait
echo "[nr] workers ended $(date -u +%FT%TZ): $(cd "$L" && for x in *.rc; do printf '%s=%s ' "${x%.rc}" "$(cat "$x")"; done)"
in_trees check "${which[@]}" > "$L/check.json"
rc=$?
cat "$L/check.json"
[ ! -e "$OUT/STOP" ] || { echo "[nr] STOP: see $OUT/STOP" >&2; exit 1; }
[ "$rc" -eq 0 ] || { echo "[nr] not complete, or a control failed: ask the director" >&2; exit 1; }
echo "[nr] done"
