#!/bin/bash
# Amendment 5 rev 4: rerun, alone and at low load, every mutant that was BROKEN or timed out in the targeted run
# (the director: "rerun alone at low load, as ruled, and never counted"). Same checkout and pins as run_a5r4_targeted.sh.
# usage: run_a5r4_rerun.sh SCRATCH NAME...
S=$1; shift
[ $# -ge 1 ] || { echo "REFUSED: no mutant named"; exit 3; }
cd /Users/josephbailey/ibucovf-M4/docs/orchestration/state/measurement-paper/5d-community-20261024/fd/ibu-coverage-f-20261128/gpu-bulk || exit 3
[ "$(git rev-parse HEAD)" = 3e3f6827ffdff5c59cf83fb1f59ced93a45b3398 ] || { echo "REFUSED: M4 is not at 3e3f6827ffdff5c59cf83fb1f59ced93a45b3398"; exit 3; }
[ -z "$(git status --porcelain)" ] || { echo "REFUSED: M4 is not clean"; exit 3; }
if pgrep -f 'mutants_ibucovf_(bulk|gpu)\.py' > /dev/null; then echo "REFUSED: another mutation runner is still running"; exit 3; fi
L=$(sysctl -n vm.loadavg | awk '{print $2}')
awk -v l="$L" 'BEGIN{exit !(l < 8)}' || { echo "REFUSED: 1-min load $L is not under 8"; exit 3; }
echo "rerun alone: $* (1-min load $L at $(date -u +%Y-%m-%dT%H:%M:%SZ))"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
nohup caffeinate -i nice -n 10 python3 -I -B mutants_ibucovf_bulk.py "$@" < /dev/null > "$S/mut-a5r4-R.txt" 2>&1 & echo "R pid $!"
