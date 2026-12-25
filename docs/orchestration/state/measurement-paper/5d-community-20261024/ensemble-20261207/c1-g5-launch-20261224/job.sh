#!/bin/bash
#SBATCH --no-requeue
# C1's trial on real data (G5): one step as one job on one GPU node of m3246_g, used for its CPUs.
#   job.sh <edges|count|base|rest|read> <deploy> <M> <work> <rows per node> <memory> <time limit>
# What may come home is written to <work>/out/<step>: exit codes, times, memory, sums and, after `read`, the report and the
# count. Everything that holds or could show an unfolded value stays in <work>/closed: products, edges and the rows' own logs.
# It deletes nothing. A row runs with 32 threads as its own srun step; rows x 32 must fit the node's logical processors.
set -u
umask 077
T0=$(date +%s)
[ "$#" -eq 7 ] || { echo "usage: job.sh <step> <deploy> <M> <work> <rows> <memory> <time limit>" >&2; exit 2; }
STEP=$1; D=$2; M=$3; W=$4; ROWS=$5; MEM=$6; TL=$7
# --- environment-bound constants (the test rewrites only this block)
ENVP=/global/homes/j/josephrb/.conda/envs/root_6_28
CONDA=/global/common/software/nersc/pe/conda/24.10.0/Miniforge3-24.7.1-0/bin/conda
NPZ=/pscratch/sd/j/josephrb/ensemble-stage-20261208/inputs/of_inputs_5d.npz
BKG=/pscratch/sd/j/josephrb/ensemble-stage-20261208/inputs/bkg_dump.npz
SIGMA=/pscratch/sd/j/josephrb/s5e-20260925/runs/cand/dev/sigma
DATA_BOOT=/pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/data/boot
TIME_BIN=/usr/bin/time
export HOME=/global/homes/j/josephrb
# --- end of the block
NPZ_SHA=07fccc1abc7204bc29349b4ba96850986fe91e909e83fc54e8d1a6b3922a649f
BKG_SHA=2addac8f26055c5ed69862e7afe29e12ac51dbe23a8d6eeed79d71bec9d82955
E=docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207
PKG=$E/c1-g5-launch-20261224
CONFIG1=$E/fix-study-20261209/step4/c1-g5/c1-config-v1.json
CONFIG2=$PKG/c1-config-v2.json
THREADS=32
RESERVE=180
OUT=$W/out/$STEP; CLOSED=$W/closed
end() { echo "$2"; echo "C1G5 step=$STEP rc=$1 end=$(date -u +%FT%TZ)"; exit "$1"; }

case "$STEP" in edges|count|base|rest|read) ;; *) end 2 "STOP unknown step [$STEP]" ;; esac
# G5's seeds are fixed. The ensemble's seed offset (nd-unfolding/seed_offset_policy.py) would have no effect here, so a
# job that is given one, 0 and empty included, does not run.
[ -z "${MNV_EST_SEED_OFFSET+x}" ] || end 2 "STOP MNV_EST_SEED_OFFSET is set, and G5 takes no seed offset"
[[ $M =~ ^[0-9a-f]{40}$ ]] || end 2 "STOP bad M"
[[ $ROWS =~ ^[1-9]$ ]] && [[ $MEM =~ ^([1-9][0-9]*)G$ ]] || end 2 "STOP bad rows [$ROWS] or memory [$MEM]"
ROW_MEM=$(( ${BASH_REMATCH[1]} / ROWS ))G
[[ $TL =~ ^([0-9]{2}):([0-9]{2}):([0-9]{2})$ ]] || end 2 "STOP bad time limit [$TL]"
LIMIT=$(( 10#${BASH_REMATCH[1]} * 3600 + 10#${BASH_REMATCH[2]} * 60 + 10#${BASH_REMATCH[3]} ))
[ -d "$W/out" ] && [ -d "$CLOSED" ] && cd "$D" || end 2 "STOP no deploy or work folder"
[ "$(git rev-parse HEAD)" = "$M" ] || end 2 "STOP the deploy is not at M"
st=$(git --no-optional-locks status --porcelain) && [ -z "$st" ] || end 2 "STOP the deploy is not clean"
np=$(nproc)
[ $(( ROWS * THREADS )) -le "$np" ] || end 2 "STOP $ROWS rows x $THREADS threads are more than the node's $np processors"
mkdir "$OUT" || end 3 "STOP $OUT: each step runs once"
mkdir -p "$CLOSED/logs" "$CLOSED/rows" "$CLOSED/tmp" || end 3 "STOP the closed folders"
echo "step=$STEP job=${SLURM_JOB_ID:-none} host=$(hostname) processors=$np rows=$ROWS threads=$THREADS row_memory=$ROW_MEM start=$(date -u +%FT%TZ)"

hook=$("$CONDA" shell.bash hook) && eval "$hook" && conda activate "$ENVP" || end 7 "STOP conda"
unset PYTHONPATH PYTHONHOME PYTHONSTARTUP SLURM_CPUS_PER_TASK
export PYTHONDONTWRITEBYTECODE=1 PYTHONNOUSERSITE=1 TMPDIR=$CLOSED/tmp
[ "$(python3 -I -c 'import sys; print(sys.prefix)')" = "$ENVP" ] || end 7 "STOP python3 is not the environment's"

sha() { local s; s=$(sha256sum < "$1") && echo "${s%% *}"; }
pin() { local s; s=$(sha "$1") && echo "$1:$s"; }   # a bound file: the login step checked its bytes at M

run() {   # run <name> <program> <arguments...>: one srun step; "<exit code> <seconds>" goes to out/<step>/<name>.rc
  local n=$1 s rc; shift
  s=$(date +%s)
  srun --exact -n1 -c "$THREADS" --mem="$ROW_MEM" --gres=none --job-name="$n" "$TIME_BIN" -v -o "$OUT/$n.time" \
    python3 -B nd-unfolding/fs4_row_exit.py "$@" > "$CLOSED/logs/$STEP-$n.log" 2>&1 < /dev/null
  rc=$?
  echo "$rc $(( $(date +%s) - s ))" > "$OUT/$n.rc"
  return "$rc"
}
product() {   # product <role>: the one file that its row writes
  case "$1" in
    data_base) echo "$CLOSED/rows/$1/$1_b-_j-.npz" ;;
    data_jit*) echo "$CLOSED/rows/$1/$1_b-_j${1#data_jit}.npz" ;;
    *)         echo "$CLOSED/rows/$1/$1.npz" ;;
  esac
}
row() {
  run "$1" nd-unfolding/c1_g5_row.py run --role "$1" --config "$C2" --edges "$2" --npz "$NPZ" --bkg "$BKG" --out "$CLOSED/rows/$1"
}
record() {   # record <role...>: the products' sums
  local r s
  for r in "$@"; do s=$(sha "$(product "$r")") || return 1; echo "$s  $r"; done > "$OUT/products.sha256"
}
failed() { local f a b; for f in "$OUT"/*.rc; do [ -f "$f" ] && read -r a b < "$f" && [ "$a" -ne 0 ] && echo "${f##*/}=$a"; done; }
done_ok() { printf 'step=%s M=%s job=%s seconds=%s\n' "$STEP" "$M" "${SLURM_JOB_ID:-none}" "$(( $(date +%s) - T0 ))" > "$OUT/DONE"; end 0 "C1G5 OK"; }

RUNNER=(--npz "$NPZ" --bkg "$BKG" --expect-npz-sha256 "$NPZ_SHA" --expect-bkg-sha256 "$BKG_SHA" --config R --iters 5
        --construction data --pairs=-:- --estimator-seed 42 --threads "$THREADS" --tag data_base)
C1=$(pin "$CONFIG1") || end 4 "STOP no $CONFIG1"
case "$STEP" in
edges)
  mkdir "$CLOSED/edges" || end 3 "STOP $CLOSED/edges"
  run data nd-unfolding/fs4_c1_data.py prep --config "$C1" --edges-out "$CLOSED/edges/data" -- "${RUNNER[@]}" \
    || end 4 "STOP the data edges failed"
  run probe800000 nd-unfolding/c1_g5_row.py prep-probe --config "$C1" --npz "$NPZ" --bkg "$BKG" --edges-out "$CLOSED/edges/probe800000" \
    || end 4 "STOP the probe edges failed"
  for f in data/INDEX.json data/c1-data-edges.json probe800000/INDEX.json probe800000/c1-probe-edges.json; do
    s=$(sha "$CLOSED/edges/$f") || end 4 "STOP no $f"
    echo "$s  $f"
  done > "$OUT/edges.sha256"
  done_ok ;;
count)
  run count nd-unfolding/fs4_c1_data.py dstrad --config "$C1" --edges "$CLOSED/edges/data" --out "$CLOSED/count.json" -- "${RUNNER[@]}" \
    || end 4 "STOP the count failed"
  s=$(sha "$CLOSED/count.json") || end 4 "STOP no count"
  echo "$s  count.json" > "$OUT/count.sha256"   # the count itself comes home beside the report only
  done_ok ;;
base|rest)
  C2=$(pin "$CONFIG2") || end 4 "STOP no $CONFIG2"
  if [ "$STEP" = base ]; then ROLES=(data_base); LONGEST=0
  else
    ROLES=(data_jit1 data_jit2 probe_base probe_seed43 probe_perm1 probe_perm2)
    read -r a LONGEST < "$W/out/base/data_base.rc" && [ "$a" = 0 ] && [[ $LONGEST =~ ^[0-9]+$ ]] || end 4 "STOP the base row's time is unreadable"
  fi
  for r in "${ROLES[@]}"; do
    while [ "$(jobs -rp | wc -l)" -ge "$ROWS" ]; do wait -n; done
    [ -z "$(failed)" ] || break
    left=$(( T0 + LIMIT - $(date +%s) ))
    # a simulated row unfolds half as many simulated events as a data row, so the base row's time bounds it
    [ "$left" -ge $(( LONGEST + LONGEST / 4 + RESERVE )) ] || { echo "no time for $r: $left s left"; break; }
    case "$r" in data_*) edges=$CLOSED/edges/data ;; *) edges=$CLOSED/edges/probe800000 ;; esac
    row "$r" "$edges" &
  done
  wait
  f=$(failed); [ -z "$f" ] || end 4 "STOP a row failed: $f"
  for r in "${ROLES[@]}"; do [ -f "$OUT/$r.rc" ] && [ -s "$(product "$r")" ] || end 4 "STOP $r has not run or left no product"; done
  record "${ROLES[@]}" || end 4 "STOP the products' sums"
  done_ok ;;
read)
  # the GO names the seven products by their sums: products.sha256 is a bound file, and the files must still have them
  args=(); n=0
  while read -r want r; do
    p=$(product "$r")
    [ "$(sha "$p")" = "$want" ] || end 4 "STOP the product $r is not the GO's"
    args+=("--${r//_/-}" "$p"); n=$((n + 1))
  done < "$PKG/products.sha256"
  [ "$n" -eq 7 ] || end 4 "STOP the GO's list has $n products, not 7"
  s=$(sha "$CLOSED/count.json") && [ "$s  count.json" = "$(cat "$W/out/count/count.sha256")" ] || end 4 "STOP the count changed"
  S=docs/orchestration/state
  C2=$(pin "$CONFIG2") || end 4 "STOP no $CONFIG2"
  run g5_readout nd-unfolding/g5_readout.py --candidate C1 --config "$C2" \
    --stage1 "$(pin $S/s5p/stage1/stage1_inspect.json)" --s5c-contract "$(pin $S/s5c/contract.json)" \
    --s5p-receipt "$(pin $S/s5p/stage2/stage2_receipt.json)" --s5e-assess "$(pin $S/s5e/cand/assess_receipt.json)" \
    --amendment "$(pin $S/s5e/contract-amendment-3-candidate-R-and-assessment.json)" \
    --h2-definition "$(pin nd-unfolding/pv-ladder/readouts/h2_definition.json)" \
    --data-boot-pins "$(pin $S/s5e/cand/a3-rounding-shifts-20261109/cluster/a3_rounding_shifts.json)" \
    "${args[@]}" --s5e-sigma-dir "$SIGMA" --data-boot-dir "$DATA_BOOT" --out "$OUT/g5-readout.json"
  # the reader's exit code is its verdict (0 PASS, 1 FAIL, 2 INVALID, 3 REFUSED): the step is done when the report is there
  python3 -I -c 'import json, sys; sys.exit(json.load(open(sys.argv[1]))["verdict"] not in ("PASS", "FAIL", "INVALID", "REFUSED", "JITTER NOT APPLIED", "PREMISE FAILED"))' \
    "$OUT/g5-readout.json" || end 4 "STOP no readable report"
  cp "$CLOSED/count.json" "$OUT/count.json" || end 4 "STOP copy the count"
  done_ok ;;
esac
