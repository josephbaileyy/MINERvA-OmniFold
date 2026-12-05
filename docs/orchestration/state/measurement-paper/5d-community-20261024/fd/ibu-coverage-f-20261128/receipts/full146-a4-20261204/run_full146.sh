#!/bin/bash
# Amendment 4 rev 2 targeted mutation: the names in full146-names.txt, dealt round-robin into 3 shards.
S=$1
cd /Users/josephbailey/ibucovf-M4/docs/orchestration/state/measurement-paper/5d-community-20261024/fd/ibu-coverage-f-20261128/gpu-bulk || exit 3
mapfile -t N < "$S/full146-names.txt" 2>/dev/null || { N=(); while IFS= read -r x; do N+=("$x"); done < "$S/full146-names.txt"; }
A=(); B=(); C=()
for i in "${!N[@]}"; do case $((i % 3)) in 0) A+=("${N[$i]}");; 1) B+=("${N[$i]}");; 2) C+=("${N[$i]}");; esac; done
echo "A ${#A[@]} B ${#B[@]} C ${#C[@]}"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
nohup caffeinate -i nice -n 10 python3 -I -B mutants_ibucovf_gpu.py "${A[@]}" < /dev/null > "$S/mut-full146-A.txt" 2>&1 & echo "A pid $!"
nohup caffeinate -i nice -n 10 python3 -I -B mutants_ibucovf_gpu.py "${B[@]}" < /dev/null > "$S/mut-full146-B.txt" 2>&1 & echo "B pid $!"
nohup caffeinate -i nice -n 10 python3 -I -B mutants_ibucovf_gpu.py "${C[@]}" < /dev/null > "$S/mut-full146-C.txt" 2>&1 & echo "C pid $!"
