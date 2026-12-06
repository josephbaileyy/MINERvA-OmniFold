#!/bin/bash
# IBUCOV-F amendment 5: the pre-submit mutation gate at M5 (the director's narrowed scope, 2026-12-05):
#   bulk: the 51 mutants in no targeted set (rev 4's 115, rev 4.1's 7, rev 4.2's 4), in 3 shards (the director: x19 runs 3 jobs);
#   GPU:  the 15 mutants anchored in ibucovf_gpu.py code changed after M'''' (sbatch_gpu, gate_gpu, read_log,
#         STEP_GRES) that rev 4's targeted run did not cover, in 1 shard.
# usage: run_a5_m5_gate.sh SCRATCH M5_SHA CHECKOUT
# The checkout must be clean at M5, M5 must be on origin/main, and gpu-bulk/ at M5 must be the tree bound at 15fc54ce.
S=$1; M5=$2; W=$3
[ -n "$S" ] && [ -n "$M5" ] && [ -n "$W" ] || { echo "REFUSED: usage: run_a5_m5_gate.sh SCRATCH M5_SHA CHECKOUT"; exit 3; }
P=docs/orchestration/state/measurement-paper/5d-community-20261024/fd/ibu-coverage-f-20261128/gpu-bulk
cd "$W/$P" || exit 3
[ "$(git rev-parse HEAD)" = "$M5" ] || { echo "REFUSED: the checkout is not at $M5"; exit 3; }
[ -z "$(git status --porcelain)" ] || { echo "REFUSED: the checkout is not clean"; exit 3; }
git merge-base --is-ancestor "$M5" origin/main || { echo "REFUSED: $M5 is not on origin/main"; exit 3; }
[ "$(git rev-parse "$M5:$P")" = "$(git rev-parse "15fc54ce1234fdbcb133bdda162f7cf34b960c83:$P")" ] \
    || { echo "REFUSED: gpu-bulk/ at M5 is not the tree at 15fc54ce"; exit 3; }
if pgrep -f 'mutants_ibucovf_(bulk|gpu)\.py' > /dev/null; then echo "REFUSED: another mutation runner is live"; exit 3; fi
N=(); while IFS= read -r x; do [ -n "$x" ] && N+=("$x"); done < "$S/a5-remainder-bulk.txt"
G=(); while IFS= read -r x; do [ -n "$x" ] && G+=("$x"); done < "$S/a5-remainder-gpu.txt"
[ "${#N[@]}" = 51 ] && [ "${#G[@]}" = 15 ] || { echo "REFUSED: expected 51 bulk and 15 GPU names"; exit 3; }
A=(); B=(); C=()
for i in "${!N[@]}"; do case $((i % 3)) in 0) A+=("${N[$i]}");; 1) B+=("${N[$i]}");; 2) C+=("${N[$i]}");; esac; done
echo "M5 gate: bulk ${#N[@]} (A ${#A[@]} B ${#B[@]} C ${#C[@]}); gpu ${#G[@]}; at $M5"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
for x in A B C; do
  eval "L=(\"\${$x[@]}\")"
  nohup caffeinate -i nice -n 10 python3 -I -B mutants_ibucovf_bulk.py "${L[@]}" < /dev/null > "$S/mut-a5m5-$x.txt" 2>&1 & echo "$x pid $!"
done
nohup caffeinate -i nice -n 10 python3 -I -B mutants_ibucovf_gpu.py "${G[@]}" < /dev/null > "$S/mut-a5m5-G.txt" 2>&1 & echo "G pid $!"
