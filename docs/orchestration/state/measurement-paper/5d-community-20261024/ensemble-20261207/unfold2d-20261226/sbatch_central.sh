#!/bin/bash
# The first step of the run in pT and p-parallel (docs/.../unfold2d-20261226/README.md): one CPU node of m5425 for at most 30 minutes.
#   sbatch ... sbatch_central.sh <clone> <its commit> <run folder on scratch> <weights folder in the project space>
# It checks the clone, the job's name and limit, the fence and the Python, copies the three inputs into the node's memory without moving their access
# times, and works only on the copies. Then four unfoldings of the data side by side, each one srun step like version 2's (32 processors, 56 GB):
#   five    all five variables: must give version 2's released central weights bit for bit
#   two     pT and p-parallel: the central value; its weights and fine histogram go straight into the project space
#   again   the same once more, and
#   seed45  the same with training seed 45: both must equal "two" bit for bit; their weights are compared and not kept
# A failure writes STOP and ends the job. It prints no cross section. No thread variable is set, as in version 2's runs.
D=${1:?clone}; C=${2:?commit}; OUT=${3:?run folder}; STORE=${4:?weights folder}
P=/pscratch/sd/j/josephrb
RELEASED="ensemble-refree-leg-20261211/main/r1/product/ensemble-columns/data_b-_j-.w.npz"
INPUTS="$P/eav139-b1-run2/out/of_inputs_5d_v2.npz $P/eav139-u1a/lane4/out/bkg/bkg_dump.npz $P/$RELEASED"
SHM=/dev/shm
ENV_WANT="python 3.11.14 numpy 1.26.4 lightgbm 4.6.0"      # version 2's central ran with these
FENCE="cov2d small139 purity139 met_"                      # these jobs stop if an input's access time moves while they copy it
L=$OUT/log
[ -d "$OUT" ] && [ ! -e "$L" ] || { echo "STOP no $OUT, or $L exists: a run is never continued"; exit 2; }
stop() { echo "STOP $*"; [ ! -d "$L" ] || echo "STOP $*" > "$L/STOP"; echo "end=$(date -u +%FT%TZ)"; exit 2; }
echo "job=$SLURM_JOB_ID node=$(hostname) commit=$C start=$(date -u +%FT%TZ)"
[ -d "$STORE" ] && [ -z "$(ls -A "$STORE")" ] || stop "$STORE isn't an empty folder"
h=$(git -C "$D" rev-parse HEAD) && st=$(git -C "$D" status --porcelain --ignored --untracked-files=all) || stop "git"
[ "$h" = "$C" ] && [ -z "$st" ] || stop "the clone is at $h, not clean at $C: $st"
me=$(squeue -h -j "$SLURM_JOB_ID" -o '%j %l') || stop "squeue"
[ "$me" = "fv2d_central 30:00" ] || stop "this job is [$me], not fv2d_central with a limit of 30:00"
sq=$(squeue -h -u josephrb -o '%j') || stop "squeue"
for n in $FENCE; do ! grep -q "^$n" <<< "$sq" || stop "a job $n* is queued or running"; done
mkdir "$L" || stop "$L"      # from here on the run has started, and submit_remote.sh refuses a second one
unset PYTHONPATH
source "$D/setup_salloc_env.sh" > "$L/env.log" 2>&1
unset PYTHONPATH
export PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
env=$(python3 -I -c 'import sys, numpy, lightgbm, ROOT; print("python", sys.version.split()[0], "numpy", numpy.__version__, "lightgbm", lightgbm.__version__)' 2>> "$L/env.log" | tail -n 1)
echo "$env"; [ "$env" = "$ENV_WANT" ] || stop "the Python is not version 2's: $ENV_WANT"
IN=$(mktemp -d "$SHM/fv2d-in.XXXXXX") || stop "no folder in memory"
trap '[[ $IN == "$SHM"/fv2d-in.* ]] && rm -rf -- "$IN"' EXIT
for f in $INPUTS; do   # iflag=noatime fails, instead of reading normally, if the system refuses it
  a=$(stat -L -c %x "$f") && dd if="$f" of="$IN/${f##*/}" iflag=noatime bs=16M status=none 2>> "$L/copy.log" || stop "copy $f; see copy.log"
  echo "copied $f; last read before: $a; after: $(stat -L -c %x "$f")"
done
member() {   # member <name> <variables> <seed> [fv_member.py's further options]
  local n=$1 v=$2 s=$3; shift 3
  srun --exact -n1 -c 32 --mem 56G /usr/bin/time -v -o "$L/$n.time" python3 -I -B "$D/nd-unfolding/few_vars/fv_member.py" run \
    --variables "$v" --writer s5p_numerics --record "$OUT/records/$n.json" --released "$IN/data_b-_j-.w.npz" \
    --expect-released-sha256 db5882b8e6c20e6b36ee62fde9845341374f8a79b062975aea715944800b1bb5 "$@" -- \
    --npz "$IN/of_inputs_5d_v2.npz" --bkg "$IN/bkg_dump.npz" \
    --expect-npz-sha256 3fcf34c28da5c79ed174a87b2e4342a37d448c64721712c09333402e7685aa0f \
    --expect-bkg-sha256 d1ea28f5b593bf1fe2682c47b5fe76a26cb0a9898c422fbf58d19a2df7f6500a \
    --config R --iters 5 --construction data --pairs=-:- --estimator-seed "$s" --threads 32 --tag data --out "$OUT/products/$n" > "$L/$n.log" 2>&1
}
mkdir "$OUT/records" "$OUT/products" || stop "the output folders"
NAMES="five two again seed45"
pids=()
member five pt,pz,eavail,q3,W 42 --must-equal-released & pids+=($!)
member two pt,pz 42 --weights-dir "$STORE" & pids+=($!)
member again pt,pz 42 & pids+=($!)
member seed45 pt,pz 45 & pids+=($!)
bad=; i=0
for n in $NAMES; do wait "${pids[$i]}"; rc=$?; i=$((i + 1)); echo "$n rc=$rc"; [ "$rc" -eq 0 ] && [ -s "$OUT/records/$n.json" ] || bad="$bad $n"; done
[ -z "$bad" ] || stop "failed:$bad"
python3 -I -B "$D/nd-unfolding/few_vars/fv_member.py" equal "$OUT"/records/{two,again,seed45}.json > "$L/equal.log" 2>&1 || stop "the three runs in two variables differ; see equal.log"
[ "$(LC_ALL=C ls -A "$STORE")" = "$(printf '%s\n' data_b-_j-.fine.npz data_b-_j-.w.npz)" ] || stop "the weights folder doesn't hold exactly the weights and the histogram"
( cd "$OUT" && sha256sum products/{five,two,again,seed45}/data_b-_j-.npz records/{five,two,again,seed45}.json records/{two,again,seed45}.side.npz \
  && sha256sum "$STORE"/data_b-_j-.{w,fine}.npz ) > "$L/SHA256SUMS" || stop "checksums"
echo "job=$SLURM_JOB_ID commit=$C end=$(date -u +%FT%TZ)" | tee "$L/DONE"
