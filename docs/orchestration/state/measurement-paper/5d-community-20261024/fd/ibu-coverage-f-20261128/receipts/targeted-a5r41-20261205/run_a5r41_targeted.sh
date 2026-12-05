#!/bin/bash
# Amendment 5 rev 4.1 targeted mutation: the 5 new mutants and the 2 re-anchored ones, in 2 shards,
# at ~/ibucovf-M41 (mut/ibucovf-a5r41-20261205, local only) at 49e6105f.
S=$1
cd /Users/josephbailey/ibucovf-M41/docs/orchestration/state/measurement-paper/5d-community-20261024/fd/ibu-coverage-f-20261128/gpu-bulk || exit 3
[ "$(git rev-parse HEAD)" = 49e6105ffdf10118412e316b05c758140f5030a4 ] || { echo "REFUSED: M41 is not at 49e6105f"; exit 3; }
[ -z "$(git status --porcelain)" ] || { echo "REFUSED: M41 is not clean"; exit 3; }
N=(); while IFS= read -r x; do [ -n "$x" ] && N+=("$x"); done < "$S/a5r41-targeted.txt"
A=(); B=(); for i in "${!N[@]}"; do if [ $((i % 2)) = 0 ]; then A+=("${N[$i]}"); else B+=("${N[$i]}"); fi; done
echo "rev 4.1 targeted ${#N[@]}: A ${#A[@]} B ${#B[@]}"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
nohup caffeinate -i nice -n 10 python3 -I -B mutants_ibucovf_bulk.py "${A[@]}" < /dev/null > "$S/mut-a5r41-A.txt" 2>&1 & echo "A pid $!"
nohup caffeinate -i nice -n 10 python3 -I -B mutants_ibucovf_bulk.py "${B[@]}" < /dev/null > "$S/mut-a5r41-B.txt" 2>&1 & echo "B pid $!"
