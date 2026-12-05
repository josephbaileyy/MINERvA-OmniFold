#!/bin/bash
# Amendment 5 rev 4 targeted mutation (director's scope (A), 5 shards), at ~/ibucovf-M4 detached at 3e3f6827ffdff5c59cf83fb1f59ced93a45b3398:
# every bulk mutant new or changed since 57baea6b (115), dealt round-robin into 5 shards, plus the 4 new GPU mutants.
S=$1
cd /Users/josephbailey/ibucovf-M4/docs/orchestration/state/measurement-paper/5d-community-20261024/fd/ibu-coverage-f-20261128/gpu-bulk || exit 3
[ "$(git rev-parse HEAD)" = 3e3f6827ffdff5c59cf83fb1f59ced93a45b3398 ] || { echo "REFUSED: M4 is not at 3e3f6827ffdff5c59cf83fb1f59ced93a45b3398"; exit 3; }
[ -z "$(git status --porcelain)" ] || { echo "REFUSED: M4 is not clean"; exit 3; }
N=(); while IFS= read -r x; do [ -n "$x" ] && N+=("$x"); done < "$S/a5r4-targeted-bulk.txt"
G=(); while IFS= read -r x; do [ -n "$x" ] && G+=("$x"); done < "$S/a5r4-targeted-gpu.txt"
A=(); B=(); C=(); D=(); E=()
for i in "${!N[@]}"; do case $((i % 5)) in 0) A+=("${N[$i]}");; 1) B+=("${N[$i]}");; 2) C+=("${N[$i]}");; 3) D+=("${N[$i]}");; 4) E+=("${N[$i]}");; esac; done
echo "bulk ${#N[@]}: A ${#A[@]} B ${#B[@]} C ${#C[@]} D ${#D[@]} E ${#E[@]}; gpu ${#G[@]}"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
for x in A B C D E; do
  eval "L=(\"\${$x[@]}\")"
  nohup caffeinate -i nice -n 10 python3 -I -B mutants_ibucovf_bulk.py "${L[@]}" < /dev/null > "$S/mut-a5r4-$x.txt" 2>&1 & echo "$x pid $!"
done
nohup caffeinate -i nice -n 10 python3 -I -B mutants_ibucovf_gpu.py "${G[@]}" < /dev/null > "$S/mut-a5r4-G.txt" 2>&1 & echo "G pid $!"
