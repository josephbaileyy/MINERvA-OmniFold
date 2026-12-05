#!/bin/bash
# Amendment 5 rev 4.2 targeted mutation (c): the 2 rev-4 survivors and the 2 deterministic hangs, in 2 shards
# (one hang each), at ~/ibucovf-M42 (mut/ibucovf-a5r42-20261205, local only) at 2577ebdf. Nothing else runs.
S=$1
cd /Users/josephbailey/ibucovf-M42/docs/orchestration/state/measurement-paper/5d-community-20261024/fd/ibu-coverage-f-20261128/gpu-bulk || exit 3
[ "$(git rev-parse HEAD)" = 2577ebdf11d89ba75561ecd44a6b16ab39e960e5 ] || { echo "REFUSED: M42 is not at 2577ebdf"; exit 3; }
[ -z "$(git status --porcelain)" ] || { echo "REFUSED: M42 is not clean"; exit 3; }
if pgrep -f 'mutants_ibucovf_(bulk|gpu)\.py' > /dev/null; then echo "REFUSED: another mutation runner is still running"; exit 3; fi
N=(); while IFS= read -r x; do [ -n "$x" ] && N+=("$x"); done < "$S/a5r42-targeted.txt"
[ "${#N[@]}" = 4 ] || { echo "REFUSED: expected 4 names"; exit 3; }
A=("${N[0]}" "${N[2]}"); B=("${N[1]}" "${N[3]}")
echo "rev 4.2 targeted 4: A ${A[*]}; B ${B[*]}"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
nohup caffeinate -i nice -n 10 python3 -I -B mutants_ibucovf_bulk.py "${A[@]}" < /dev/null > "$S/mut-a5r42-A.txt" 2>&1 & echo "A pid $!"
nohup caffeinate -i nice -n 10 python3 -I -B mutants_ibucovf_bulk.py "${B[@]}" < /dev/null > "$S/mut-a5r42-B.txt" 2>&1 & echo "B pid $!"
