#!/bin/bash
#SBATCH --account=m5425
#SBATCH --job-name=smooth_first
#SBATCH --constraint=cpu
#SBATCH --qos=regular
#SBATCH --nodes=1
#SBATCH --exclusive
#SBATCH --mem=0
#SBATCH --time=02:00:00
#SBATCH --no-requeue
#SBATCH --export=ALL,HOME=/global/homes/j/josephrb
#SBATCH --output=sf-%j.log
#SBATCH --error=sf-%j.log
# sbatch sbatch_sf.sh /absolute/deploy <full commit> /absolute/output /absolute/loop-run
# The output directory contains the director's fence.txt before submission.
# This job runs only on the director's go.
set -eo pipefail

refuse() { echo "[sf] refusing: $*" >&2; exit 2; }
[[ $# -eq 4 ]] || refuse "expected deploy, pin, output and D run directory"
deploy=$1; pin=$2; out=$3; inputs=$4
[[ $deploy = /* && $out = /* && $inputs = /* ]] || refuse "deploy, output and D run directories must be absolute"
[[ -n ${SLURM_JOB_ID:-} ]] || refuse "not inside a Slurm job"
[[ ${SLURM_JOB_NAME:-} = smooth_first ]] || refuse "job name must be smooth_first"
head_sha=$(git -C "$deploy" rev-parse HEAD) || refuse "cannot read deploy HEAD"
dirty=$(git -C "$deploy" status --porcelain --untracked-files=normal) || refuse "cannot check deploy status"
[[ $head_sha = "$pin" && -z $dirty ]] || refuse "deploy must be clean at the pinned commit"
cd "$deploy"
source "$deploy/setup_salloc_env.sh" > /dev/null 2>&1 || refuse "could not set up the Python environment"

limit=$(squeue -h -j "$SLURM_JOB_ID" -o '%l') || refuse "cannot read the Slurm time limit"
allocation_seconds=$(python3 -B - "$limit" <<'PY'
import sys

days, dash, clock = sys.argv[1].partition("-")
fields = clock.split(":") if dash else days.split(":")
if (dash and not days.isdigit()) or not 1 <= len(fields) <= 3 or not all(f.isdigit() for f in fields):
    sys.exit(2)
parts = [int(f) for f in fields]
if dash:
    hours, minutes, seconds = parts + [0] * (3 - len(parts))
    hours += 24 * int(days)
else:
    hours, minutes, seconds = {1: [0, *parts, 0], 2: [0, *parts], 3: parts}[len(parts)]
total = hours * 3600 + minutes * 60 + seconds
if not 0 < total <= 7200:
    sys.exit(2)
print(total)
PY
) || refuse "Slurm time limit '$limit' must be positive and at most two hours"
allocation_start=$(squeue -h -j "$SLURM_JOB_ID" -o '%S') || refuse "cannot read the Slurm start time"
[[ -n $allocation_start ]] || refuse "no Slurm start time"
allocation_epoch=$(date -d "$allocation_start" +%s) || refuse "invalid Slurm start time"

grep -q '[^[:space:]]' "$out/fence.txt" 2>/dev/null || refuse "no $out/fence.txt naming the fenced job-name prefixes"
jobs=$(squeue -h -u "${USER:-josephrb}" -o '%j|%T|%i') || refuse "cannot check the Slurm queue"
while IFS= read -r prefix || [[ -n $prefix ]]; do
    [[ $prefix =~ [^[:space:]] ]] || continue
    hit=$(awk -F'|' -v p="$prefix" 'index($1, p) == 1' <<< "$jobs")
    [[ -z $hit ]] || refuse "fenced jobs ($prefix*) are queued or running: $hit"
done < "$out/fence.txt"
hit=$(awk -F'|' -v me="$SLURM_JOB_ID" '$1 == "smooth_first" && $3 != me' <<< "$jobs")
[[ -z $hit ]] || refuse "another smooth_first job is queued or running: $hit"

log="$out/log-smooth_first"
[[ ! -e $out/job.log ]] && mkdir -- "$log" || refuse "candidate 10 has already started in $out"

gradients() {   # loop-tests' independent control. It needs the audit files, which stay here. After DONE, so it can't cost the job its result.
    local left=$(( allocation_seconds - ($(date +%s) - allocation_epoch) - 60 )) rc=0
    if ((left < 60)); then
        echo "not started: $left seconds left" > "$log/gradients.log"
        return 0
    fi
    OPENBLAS_NUM_THREADS=32 OMP_NUM_THREADS=32 timeout -k 10 "$left" python3 -B "$deploy/nd-unfolding/smooth_gradient/gradient_control.py" \
        --run "$out" --out "$out/gradients.json" > "$log/gradients.log" 2>&1 || rc=$?
    echo "gradient control rc=$rc" >> "$log/gradients.log"
}

finish() {
    local rc=$?
    trap - EXIT
    if ! (
        cd "$out" || exit 1
        shopt -s nullglob
        products=(products/*.npz)
        products+=(status/*.json)
        for f in made-up.json manifest.json knots.json controls.json queue-stop.json; do
            if [[ -f $f ]]; then products+=("$f"); fi
        done
        if (("${#products[@]}" > 0)); then sha256sum -- "${products[@]}"; fi
    ) > "$log/SHA256SUMS"; then
        echo "[sf] could not checksum the products" >&2
        rc=1
    fi
    if ((rc == 0)); then
        echo "job=$SLURM_JOB_ID pin=$pin controls passed" > "$log/DONE"
        gradients
    else
        echo "job=$SLURM_JOB_ID pin=$pin rc=$rc" > "$log/STOP"
    fi
    exit "$rc"
}
trap finish EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

allocation_elapsed=$(( $(date +%s) - allocation_epoch ))
export OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1
python3 -B "$deploy/nd-unfolding/smooth_fits/sf_probe.py" queue --slurm \
    --run-dir "$out" --inputs "$inputs" --allocation-seconds "$allocation_seconds" \
    --allocation-elapsed "$allocation_elapsed"
