#!/bin/bash
#SBATCH -J fdb_a0n
#SBATCH -A m3246
#SBATCH -q debug
#SBATCH -C cpu
#SBATCH -N 1
#SBATCH --exclusive
#SBATCH -t 00:30:00
#SBATCH --licenses=scratch
#SBATCH --no-requeue
#SBATCH -o /pscratch/sd/j/josephrb/fdb-a0n-run1/job-%j.out
#SBATCH -e /pscratch/sd/j/josephrb/fdb-a0n-run1/job-%j.err
# FDBIAS A0-N: the paired recompute (A0N-JOB-DESIGN-20261206.md). The conda setup is binding 1's proven form (job
# 62487548): no `set -e` or `set -u` before the hook and activate (set -u breaks activate); activate's failure stops.
set -o pipefail
set -C
eval "$(/global/common/software/nersc/pe/conda/24.10.0/Miniforge3-24.7.1-0/bin/conda shell.bash hook)"
conda activate /global/homes/j/josephrb/.conda/envs/root_6_28 || { echo "[a0n] conda activate failed"; exit 2; }
set -eu
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
export TMPDIR=/pscratch/sd/j/josephrb/fdb-a0n-run1/tmp PYTHONUNBUFFERED=1
test -d /pscratch/sd/j/josephrb/fdb-a0n-run1 && test ! -L /pscratch/sd/j/josephrb/fdb-a0n-run1 || { echo "[a0n] the job root is not a directory"; exit 3; }
test -d /pscratch/sd/j/josephrb/fdb-a0n-run1/out && test ! -L /pscratch/sd/j/josephrb/fdb-a0n-run1/out && test -d /pscratch/sd/j/josephrb/fdb-a0n-run1/tmp && test ! -L /pscratch/sd/j/josephrb/fdb-a0n-run1/tmp \
    || { echo "[a0n] out/ or tmp/ is missing or a link"; exit 3; }
cd /pscratch/sd/j/josephrb/fdb-a0n-run1/deploy || exit 3
test "$(git rev-parse HEAD)" = "803348bbf9161d335a8f61bd6124037e8c6e3957" || { echo "[a0n] deploy is not 803348bbf9161d335a8f61bd6124037e8c6e3957"; exit 3; }
st=$(git status --porcelain) || { echo "[a0n] git status failed"; exit 3; }
test -z "$st" || { echo "[a0n] deploy is dirty"; exit 3; }
test "$(sha256sum < /pscratch/sd/j/josephrb/fdb-a0n-run1/binding-files.sha256 | cut -c1-64)" = "bf798b0fc5b1e6998ba0ffb4644ed564691d1bb97e8b5d38beef4e8e603127f3" \
    || { echo "[a0n] binding-files.sha256 is not the connect's list"; exit 3; }
sha256sum -c --strict --quiet /pscratch/sd/j/josephrb/fdb-a0n-run1/binding-files.sha256 || { echo "[a0n] a binding file is not at its sha"; exit 3; }
test "$(command -v python3)" = "/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3" || { echo "[a0n] python3 is $(command -v python3), not /global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3"; exit 3; }
python3 -I -c 'import os, sys, numpy; assert os.O_NOATIME; print("[a0n] python", sys.version.split()[0], "numpy", numpy.__version__, "O_NOATIME ok")'
echo "[a0n] start $(date -u +%FT%TZ) host $(hostname) job ${SLURM_JOB_ID}"
exec python3 -I -B /pscratch/sd/j/josephrb/fdb-a0n-run1/deploy/docs/orchestration/state/measurement-paper/5d-community-20261024/fd/fdbias-v2-20261130/amendA/a0n/a0n_job.py --deploy /pscratch/sd/j/josephrb/fdb-a0n-run1/deploy --ns /pscratch/sd/j/josephrb/fdb-a0n-run1 \
    --replay /pscratch/sd/j/josephrb/fdb-a0n-run1/deploy/docs/orchestration/state/measurement-paper/5d-community-20261024/fd/fdbias-v2-20261130/amendA/a0n/replay.json --readset /pscratch/sd/j/josephrb/fdb-a0n-run1/deploy/docs/orchestration/state/measurement-paper/5d-community-20261024/fd/fdbias-v2-20261130/amendA/a0n/readset-job.tsv \
    --wall-s 1500 --require-noatime
