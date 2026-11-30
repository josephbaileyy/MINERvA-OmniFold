#!/bin/bash
#SBATCH -J ibucovf_gpu_estimate
#SBATCH -A m3246_g
#SBATCH -q regular
#SBATCH -C gpu
#SBATCH --gpus-per-node=4
#SBATCH -N 1
#SBATCH --exclusive
#SBATCH -t 11:00:00
#SBATCH --no-requeue
set -eo pipefail
export IBUCOVF_PYTHON=/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3
set -C
export IBUCOVF_DEPLOY=ac6d62579211e6ca5141c52ff281b1f13d1e8650
export OMP_NUM_THREADS=64 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1
cd "$(git -C /pscratch/sd/j/josephrb/ibucov-f-run1/deploy/docs/orchestration/state/measurement-paper/5d-community-20261024/fd/ibu-coverage-f-20261128 rev-parse --show-toplevel)"
test "$(git rev-parse HEAD)" = "ac6d62579211e6ca5141c52ff281b1f13d1e8650" || { echo "[ibucovf] deploy is not ac6d62579211e6ca5141c52ff281b1f13d1e8650"; exit 3; }
st=$(git status --porcelain) || { echo "[ibucovf] git status failed"; exit 3; }
test -z "$st" || { echo "[ibucovf] deploy is dirty"; exit 3; }
pids=()
srun --exclusive -n1 -c 64 --mem=110G "$IBUCOVF_PYTHON" -B docs/orchestration/state/measurement-paper/5d-community-20261024/fd/ibu-coverage-f-20261128/ibucov_f_unit.py run --config /pscratch/sd/j/josephrb/ibucov-f-run1/deploy/docs/orchestration/state/measurement-paper/5d-community-20261024/fd/ibu-coverage-f-20261128/config.json --unit uni_G18_MaRES_0 --out /pscratch/sd/j/josephrb/ibucov-f-run1/out-gpu-estimate > /pscratch/sd/j/josephrb/ibucov-f-run1/out-gpu-estimate/lane1-$SLURM_JOB_ID.log 2>&1 &
pids+=($!)
srun --exclusive -n1 -c 64 --mem=110G "$IBUCOVF_PYTHON" -B docs/orchestration/state/measurement-paper/5d-community-20261024/fd/ibu-coverage-f-20261128/ibucov_f_unit.py run --config /pscratch/sd/j/josephrb/ibucov-f-run1/deploy/docs/orchestration/state/measurement-paper/5d-community-20261024/fd/ibu-coverage-f-20261128/config.json --unit lat_G18_Muon_Energy_MINOS_0 --out /pscratch/sd/j/josephrb/ibucov-f-run1/out-gpu-estimate > /pscratch/sd/j/josephrb/ibucov-f-run1/out-gpu-estimate/lane2-$SLURM_JOB_ID.log 2>&1 &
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
with os.fdopen(o, "wb") as f: f.write("".join(rows).encode())' /pscratch/sd/j/josephrb/ibucov-f-run1/out-gpu-estimate "$SLURM_JOB_ID" uni_G18_MaRES_0.done uni_G18_MaRES_0.npz uni_G18_MaRES_0.root lat_G18_Muon_Energy_MINOS_0.done lat_G18_Muon_Energy_MINOS_0.npz lat_G18_Muon_Energy_MINOS_0.root
exit 0
