#!/bin/bash
#SBATCH --job-name=smooth_first
#SBATCH --constraint=cpu
#SBATCH --nodes=1
#SBATCH --exclusive
#SBATCH --mem=0
#SBATCH --time=02:00:00
#SBATCH --no-requeue
#SBATCH --output=sf-%j.log
#SBATCH --error=sf-%j.log
# sbatch sbatch_sf.sh /absolute/deploy /absolute/output /absolute/loop-run /absolute/loop-read
# Run in the loop tests' Python environment, when authorized. The external
# gradient result is read afterwards by sf_read.py.
set -euo pipefail

deploy="${1:?deploy repository}"
out="${2:?new candidate 10 run directory}"
inputs="${3:?D run directory}"
reference_read="${4:?D reading directory}"
[[ $# -eq 4 && -n "${SLURM_JOB_ID:-}" ]] || exit 2
allocation_start="$(squeue -h -j "$SLURM_JOB_ID" -o '%S')"
allocation_epoch="$(date -d "$allocation_start" +%s)"
allocation_elapsed="$(( $(date +%s) - allocation_epoch ))"
export OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1
exec python3 -B "$deploy/nd-unfolding/smooth_fits/sf_probe.py" queue --slurm \
    --run-dir "$out" --inputs "$inputs" --reference-read "$reference_read" \
    --allocation-elapsed "$allocation_elapsed"
