#!/bin/bash
#SBATCH -J ibucovf_gpu_smoke
#SBATCH -A m3246_g
#SBATCH -q regular
#SBATCH -C gpu
#SBATCH --gpus-per-node=4
#SBATCH -N 1
#SBATCH --exclusive
#SBATCH -t 01:05:00
#SBATCH --no-requeue
set -eo pipefail
export IBUCOVF_PYTHON=/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3
export SLURM_STEP_GRES=none
hook=$(/global/common/software/nersc/pe/conda/24.10.0/Miniforge3-24.7.1-0/bin/conda shell.bash hook) || { echo "[ibucovf] conda hook failed"; exit 3; }
eval "$hook" || { echo "[ibucovf] conda hook eval failed"; exit 3; }
conda activate /global/homes/j/josephrb/.conda/envs/root_6_28 || { echo "[ibucovf] conda activate failed"; exit 3; }
test -n "$IBUCOVF_PYTHON" && test "$(command -v python3)" = "$IBUCOVF_PYTHON" || { echo "[ibucovf] python3 is $(command -v python3), not $IBUCOVF_PYTHON"; exit 3; }
set -C
export IBUCOVF_DEPLOY=6eff18d03b2749779cb8c8da7e7108c4598f3003
export OMP_NUM_THREADS=64 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1
cd "$(git -C /pscratch/sd/j/josephrb/ibucov-f-run2/deploy/docs/orchestration/state/measurement-paper/5d-community-20261024/fd/ibu-coverage-f-20261128 rev-parse --show-toplevel)"
test "$(git rev-parse HEAD)" = "6eff18d03b2749779cb8c8da7e7108c4598f3003" || { echo "[ibucovf] deploy is not 6eff18d03b2749779cb8c8da7e7108c4598f3003"; exit 3; }
st=$(git status --porcelain) || { echo "[ibucovf] git status failed"; exit 3; }
test -z "$st" || { echo "[ibucovf] deploy is dirty"; exit 3; }
pids=()
srun --exclusive -n1 -c 64 --mem=110G "$IBUCOVF_PYTHON" -B docs/orchestration/state/measurement-paper/5d-community-20261024/fd/ibu-coverage-f-20261128/ibucov_f_unit.py run --config /pscratch/sd/j/josephrb/ibucov-f-run2/deploy/docs/orchestration/state/measurement-paper/5d-community-20261024/fd/ibu-coverage-f-20261128/config.json --unit rep_G18_s48_1 --out /pscratch/sd/j/josephrb/ibucov-f-run2/out-smoke > /pscratch/sd/j/josephrb/ibucov-f-run2/out-smoke/lane1-$SLURM_JOB_ID.log 2>&1 &
pids+=($!)
srun --exclusive -n1 -c 64 --mem=110G "$IBUCOVF_PYTHON" -B docs/orchestration/state/measurement-paper/5d-community-20261024/fd/ibu-coverage-f-20261128/ibucov_f_unit.py run --config /pscratch/sd/j/josephrb/ibucov-f-run2/deploy/docs/orchestration/state/measurement-paper/5d-community-20261024/fd/ibu-coverage-f-20261128/config.json --unit rep_G18_s51_1 --out /pscratch/sd/j/josephrb/ibucov-f-run2/out-smoke > /pscratch/sd/j/josephrb/ibucov-f-run2/out-smoke/lane2-$SLURM_JOB_ID.log 2>&1 &
pids+=($!)
rc=0
for p in "${pids[@]}"; do wait "$p" || rc=1; done
[ "$rc" = 0 ] || exit 1
"$IBUCOVF_PYTHON" -I -B -c 'import hashlib, os, sys; d, j, names = sys.argv[1], sys.argv[2], sys.argv[3:]; rows = []
for n in names:
    fd = os.open(os.path.join(d, n), os.O_RDONLY | os.O_NOFOLLOW); h = hashlib.sha256()
    with os.fdopen(fd, "rb") as f:
        for b in iter(lambda: f.read(1 << 22), b""): h.update(b)
    rows.append(h.hexdigest() + "  " + n + "\n")
o = os.open(os.path.join(d, "SHA256SUMS-" + j), os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o444)
with os.fdopen(o, "wb") as f: f.write("".join(rows).encode())' /pscratch/sd/j/josephrb/ibucov-f-run2/out-smoke "$SLURM_JOB_ID" rep_G18_s48_1.done rep_G18_s48_1.npz rep_G18_s48_1.root rep_G18_s51_1.done rep_G18_s51_1.npz rep_G18_s51_1.root
exit 0
