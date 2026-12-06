#!/bin/bash
# IBUCOV-F amendment 5: resume the M5 gate after the 25 GB stop-floor stop (2026-12-05T23:25:38Z), per the director's (a):
#   the 30 bulk mutants not yet KILLED (a5m5-left-bulk.txt), by name, at M5, in 3 shards, nice 10, BLAS/OMP threads 1.
#   It waits (every 60 s, at most 6 h) until free space on the Data volume is >= 27 GB, the 1-minute load is < 12 and
#   no mutation runner is live; then it launches the shards and watches the disk, stopping them (kill -TERM on the
#   runner pids, then their children) if free space falls under 25 GB.
# usage: resume_a5_m5_gate.sh SCRATCH M5_SHA CHECKOUT
S=$1; M5=$2; W=$3
[ -n "$S" ] && [ -n "$M5" ] && [ -n "$W" ] || { echo "REFUSED: usage: resume_a5_m5_gate.sh SCRATCH M5_SHA CHECKOUT"; exit 3; }
P=docs/orchestration/state/measurement-paper/5d-community-20261024/fd/ibu-coverage-f-20261128/gpu-bulk
cd "$W/$P" || exit 3
[ "$(git rev-parse HEAD)" = "$M5" ] || { echo "REFUSED: the checkout is not at $M5"; exit 3; }
[ -z "$(git status --porcelain)" ] || { echo "REFUSED: the checkout is not clean"; exit 3; }
git merge-base --is-ancestor "$M5" origin/main || { echo "REFUSED: $M5 is not on origin/main"; exit 3; }
[ "$(git rev-parse "$M5:$P")" = "$(git rev-parse "15fc54ce1234fdbcb133bdda162f7cf34b960c83:$P")" ] \
    || { echo "REFUSED: gpu-bulk/ at M5 is not the tree at 15fc54ce"; exit 3; }
N=(); while IFS= read -r x; do [ -n "$x" ] && N+=("$x"); done < "$S/a5m5-left-bulk.txt"
[ "${#N[@]}" = 30 ] || { echo "REFUSED: expected 30 bulk names"; exit 3; }
for x in "${N[@]}"; do grep -qxF "$x" "$S/a5-remainder-bulk.txt" || { echo "REFUSED: $x is not in the 51"; exit 3; }
  if grep -qE "^$x +killed\$" "$S/mut-a5m5-A.txt" "$S/mut-a5m5-B.txt" "$S/mut-a5m5-C.txt"; then echo "REFUSED: $x is already KILLED"; exit 3; fi; done
for x in A B C; do [ ! -e "$S/mut-a5m5r-$x.txt" ] || { echo "REFUSED: $S/mut-a5m5r-$x.txt exists"; exit 3; }; done
free_gb() { df -g /System/Volumes/Data | awk 'NR==2{print $4}'; }
load1() { sysctl -n vm.loadavg | awk '{print $2}'; }
t0=$(date +%s)
while :; do
  f=$(free_gb); l=$(load1)
  live=0; pgrep -f 'mutants_ibucovf_(bulk|gpu)\.py' > /dev/null && live=1
  if [ "$f" -ge 27 ] && awk -v l="$l" 'BEGIN{exit !(l < 12)}' && [ "$live" = 0 ]; then break; fi
  [ $(( $(date +%s) - t0 )) -lt 21600 ] || { echo "REFUSED: conditions not met within 6 h (free ${f} GB, load $l, runner live $live)"; exit 4; }
  sleep 60
done
A=(); B=(); C=()
for i in "${!N[@]}"; do case $((i % 3)) in 0) A+=("${N[$i]}");; 1) B+=("${N[$i]}");; 2) C+=("${N[$i]}");; esac; done
echo "M5 gate resume $(date -u +%FT%TZ): free ${f} GB, load $l; bulk ${#N[@]} (A ${#A[@]} B ${#B[@]} C ${#C[@]}) at $M5"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
PIDS=()
for x in A B C; do
  eval "L=(\"\${$x[@]}\")"
  nohup caffeinate -i nice -n 10 python3 -I -B mutants_ibucovf_bulk.py "${L[@]}" < /dev/null > "$S/mut-a5m5r-$x.txt" 2>&1 &
  PIDS+=("$!"); echo "$x pid $!"
done
while :; do
  alive=0; for p in "${PIDS[@]}"; do kill -0 "$p" 2> /dev/null && alive=1; done
  [ "$alive" = 1 ] || { echo "gate resume ended $(date -u +%FT%TZ); free $(free_gb) GB"; exit 0; }
  f=$(free_gb)
  if [ "$f" -lt 25 ]; then
    echo "DISK LOW: ${f} GB free at $(date -u +%FT%TZ); stopping the shards"
    for p in "${PIDS[@]}"; do for c in $(pgrep -P "$p"); do for g in $(pgrep -P "$c"); do kill -TERM "$g"; done; kill -TERM "$c"; done; kill -TERM "$p"; done
    exit 5
  fi
  sleep 120
done
