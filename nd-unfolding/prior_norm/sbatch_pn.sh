#!/bin/bash
# The starting-normalization test (docs/.../prior-norm-20261223/DECLARATION.md): one CPU node of m5425 for at most 30 minutes.
#   sbatch ... sbatch_pn.sh <clone> <its commit> <run folder>
# It checks the clone, the job's name and limit, the fence and the Python; copies the three inputs into the node's memory without moving their access
# times, and works only on the copies; writes the four arms' weight files; runs the four unfolds side by side,
# each as one srun step like version 2's universes (32 processors, 56 GB); and writes checksums and DONE. A failure writes STOP and ends the job.
# It writes only in the run folder and prints no cross section. No thread variable is set: version 2's runs set none, and one control is bit for bit.
D=${1:?clone}; C=${2:?commit}; OUT=${3:?run folder}
P=/pscratch/sd/j/josephrb
INPUTS="$P/eav139-b1-run2/out/of_inputs_5d_v2.npz $P/eav139-u1a/lane4/out/bkg/bkg_dump.npz $P/eav139-b1-run2/out/bank_v2/cv.npz"
SHM=/dev/shm
ENV_WANT="python 3.11.14 numpy 1.26.4 lightgbm 4.6.0"      # version 2's central ran with these
FENCE="cov2d small139 purity139 met_"                      # these jobs stop if an input's access time moves while they copy it
L=$OUT/log
[ -d "$OUT" ] && [ ! -e "$L" ] || { echo "STOP no $OUT, or $L exists: a run is never continued"; exit 2; }
stop() { echo "STOP $*"; [ ! -d "$L" ] || echo "STOP $*" > "$L/STOP"; echo "end=$(date -u +%FT%TZ)"; exit 2; }
echo "job=$SLURM_JOB_ID node=$(hostname) commit=$C start=$(date -u +%FT%TZ)"
h=$(git -C "$D" rev-parse HEAD) && st=$(git -C "$D" status --porcelain --ignored --untracked-files=all) || stop "git"
[ "$h" = "$C" ] && [ -z "$st" ] || stop "the clone is at $h, not clean at $C: $st"
me=$(squeue -h -j "$SLURM_JOB_ID" -o '%j %l') || stop "squeue"
[ "$me" = "pn139 30:00" ] || stop "this job is [$me], not pn139 with a limit of 30:00"
sq=$(squeue -h -u josephrb -o '%j') || stop "squeue"
for n in $FENCE; do ! grep -q "^$n" <<< "$sq" || stop "a job $n* is queued or running"; done
mkdir "$L" || stop "$L"      # from here on the run has started, and submit_remote.sh refuses a second one
unset PYTHONPATH
source "$D/setup_salloc_env.sh" > "$L/env.log" 2>&1
unset PYTHONPATH
export PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
env=$(python3 -I -c 'import sys, numpy, lightgbm, ROOT; print("python", sys.version.split()[0], "numpy", numpy.__version__, "lightgbm", lightgbm.__version__)' 2>> "$L/env.log" | tail -n 1)
echo "$env"; [ "$env" = "$ENV_WANT" ] || stop "the Python is not version 2's: $ENV_WANT"
IN=$(mktemp -d "$SHM/pn139-in.XXXXXX") || stop "no folder in memory"
trap '[[ $IN == "$SHM"/pn139-in.* ]] && rm -rf -- "$IN"' EXIT
for f in $INPUTS; do   # iflag=noatime fails, instead of reading normally, if the system refuses it
  a=$(stat -L -c %x "$f") && dd if="$f" of="$IN/${f##*/}" iflag=noatime bs=16M status=none 2>> "$L/copy.log" || stop "copy $f; see copy.log"
  echo "copied $f; last read before: $a; after: $(stat -L -c %x "$f")"
done
NPZ=$IN/of_inputs_5d_v2.npz; BKG=$IN/bkg_dump.npz; BANK=$IN
python3 -I -B "$D/nd-unfolding/prior_norm/norm_weights.py" --npz "$NPZ" --bkg "$BKG" --out "$OUT/weights" > "$L/weights.log" 2>&1 || stop "the weight files; see weights.log"
echo "weights written $(date -u +%FT%TZ)"
pids=()
for i in 0 1 2 3; do
  srun --exact -n1 -c 32 --mem 56G /usr/bin/time -v -o "$L/Norm_$i.time" python3 -I -B "$D/nd-unfolding/s5p_universe.py" \
    --npz "$NPZ" --bkg "$BKG" --bank "$BANK" --weights-dir "$OUT/weights" \
    --expect-npz-sha256 3fcf34c28da5c79ed174a87b2e4342a37d448c64721712c09333402e7685aa0f \
    --expect-bkg-sha256 d1ea28f5b593bf1fe2682c47b5fe76a26cb0a9898c422fbf58d19a2df7f6500a \
    --config R --iters 5 --estimator-seed 42 --threads 32 --tag PN --out "$OUT/products" --universes "Norm:$i" > "$L/Norm_$i.log" 2>&1 &
  pids+=($!)
done
bad=
for i in 0 1 2 3; do wait "${pids[$i]}"; rc=$?; echo "Norm_$i rc=$rc"; [ "$rc" -eq 0 ] && [ -s "$OUT/products/PN_Norm_$i.npz" ] || bad="$bad Norm_$i"; done
[ -z "$bad" ] || stop "failed:$bad"
[ "$(ls -A "$OUT/products")" = "$(printf 'PN_Norm_%s.npz\n' 0 1 2 3)" ] || stop "the products folder holds other files"
( cd "$OUT" && sha256sum products/PN_Norm_{0,1,2,3}.npz weights/weights.json ) > "$L/SHA256SUMS" || stop "checksums"
echo "job=$SLURM_JOB_ID commit=$C end=$(date -u +%FT%TZ)" | tee "$L/DONE"
