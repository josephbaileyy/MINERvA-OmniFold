#!/bin/bash
#SBATCH -J ibucovf_pilot
#SBATCH -A m3246
#SBATCH -q regular
#SBATCH -C cpu
#SBATCH -N 1
#SBATCH --exclusive
#SBATCH -t 00:30:00
#SBATCH --no-requeue
set -eo pipefail
export IBUCOVF_PYTHON=/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3
hook=$(/global/common/software/nersc/pe/conda/24.10.0/Miniforge3-24.7.1-0/bin/conda shell.bash hook) || { echo "[ibucovf] conda hook failed"; exit 3; }
eval "$hook" || { echo "[ibucovf] conda hook eval failed"; exit 3; }
conda activate /global/homes/j/josephrb/.conda/envs/root_6_28 || { echo "[ibucovf] conda activate failed"; exit 3; }
test -n "$IBUCOVF_PYTHON" && test "$(command -v python3)" = "$IBUCOVF_PYTHON" || { echo "[ibucovf] python3 is $(command -v python3), not $IBUCOVF_PYTHON"; exit 3; }
set -C
export IBUCOVF_DEPLOY=d73a9c0aedf6092cb469eec4b295a212fb06f2d0
export OMP_NUM_THREADS=64 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1
cd "$(git -C /pscratch/sd/j/josephrb/ibucov-f-run2/deploy/docs/orchestration/state/measurement-paper/5d-community-20261024/fd/ibu-coverage-f-20261128 rev-parse --show-toplevel)"
test "$(git rev-parse HEAD)" = "d73a9c0aedf6092cb469eec4b295a212fb06f2d0" || { echo "[ibucovf] deploy is not d73a9c0aedf6092cb469eec4b295a212fb06f2d0"; exit 3; }
st=$(git status --porcelain) || { echo "[ibucovf] git status failed"; exit 3; }
test -z "$st" || { echo "[ibucovf] deploy is dirty"; exit 3; }
pids=()
srun --exclusive -n1 -c 64 --mem=110G "$IBUCOVF_PYTHON" -B docs/orchestration/state/measurement-paper/5d-community-20261024/fd/ibu-coverage-f-20261128/ibucov_f_unit.py run --config /pscratch/sd/j/josephrb/ibucov-f-run2/deploy/docs/orchestration/state/measurement-paper/5d-community-20261024/fd/ibu-coverage-f-20261128/config.json --unit uni_G18_MaRES_0 --out /pscratch/sd/j/josephrb/ibucov-f-run2/out > /pscratch/sd/j/josephrb/ibucov-f-run2/out/lane1-$SLURM_JOB_ID.log 2>&1 &
pids+=($!)
srun --exclusive -n1 -c 64 --mem=110G "$IBUCOVF_PYTHON" -B docs/orchestration/state/measurement-paper/5d-community-20261024/fd/ibu-coverage-f-20261128/ibucov_f_unit.py run --config /pscratch/sd/j/josephrb/ibucov-f-run2/deploy/docs/orchestration/state/measurement-paper/5d-community-20261024/fd/ibu-coverage-f-20261128/config.json --unit uni_G18_NormDISCC_0 --out /pscratch/sd/j/josephrb/ibucov-f-run2/out > /pscratch/sd/j/josephrb/ibucov-f-run2/out/lane2-$SLURM_JOB_ID.log 2>&1 &
pids+=($!)
srun --exclusive -n1 -c 64 --mem=110G "$IBUCOVF_PYTHON" -B docs/orchestration/state/measurement-paper/5d-community-20261024/fd/ibu-coverage-f-20261128/ibucov_f_unit.py run --config /pscratch/sd/j/josephrb/ibucov-f-run2/deploy/docs/orchestration/state/measurement-paper/5d-community-20261024/fd/ibu-coverage-f-20261128/config.json --unit lat_G18_Muon_Energy_MINOS_0 --out /pscratch/sd/j/josephrb/ibucov-f-run2/out > /pscratch/sd/j/josephrb/ibucov-f-run2/out/lane3-$SLURM_JOB_ID.log 2>&1 &
pids+=($!)
srun --exclusive -n1 -c 64 --mem=110G "$IBUCOVF_PYTHON" -B docs/orchestration/state/measurement-paper/5d-community-20261024/fd/ibu-coverage-f-20261128/ibucov_f_unit.py run --config /pscratch/sd/j/josephrb/ibucov-f-run2/deploy/docs/orchestration/state/measurement-paper/5d-community-20261024/fd/ibu-coverage-f-20261128/config.json --unit central_G18 --unit rep_G18_s42_1 --unit rep_G18_s45_1 --out /pscratch/sd/j/josephrb/ibucov-f-run2/out > /pscratch/sd/j/josephrb/ibucov-f-run2/out/lane4-$SLURM_JOB_ID.log 2>&1 &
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
with os.fdopen(o, "wb") as f: f.write("".join(rows).encode())' /pscratch/sd/j/josephrb/ibucov-f-run2/out "$SLURM_JOB_ID" uni_G18_MaRES_0.done uni_G18_MaRES_0.npz uni_G18_MaRES_0.root uni_G18_NormDISCC_0.done uni_G18_NormDISCC_0.npz uni_G18_NormDISCC_0.root lat_G18_Muon_Energy_MINOS_0.done lat_G18_Muon_Energy_MINOS_0.npz lat_G18_Muon_Energy_MINOS_0.root central_G18.done central_G18.npz central_G18.root rep_G18_s42_1.done rep_G18_s42_1.npz rep_G18_s42_1.root rep_G18_s45_1.done rep_G18_s45_1.npz rep_G18_s45_1.root
exit 0
