#!/bin/bash
# After #2631 is on main: the version-1 replay (control 6), then the empty bins, on the merged code. No unfolded version-2 value is read.
# ops' GO (after #2631 merges): load below 8, 8 GB of memory, 30.5e9 bytes of disk, 20 minutes for both; read the slot list by eye first.
# usage: run_steps.sh MERGE_COMMIT      It uses the existing checkout, on a new branch from origin/main.
W=/home/agent/ens-build-wt/v2-projection-20261222; H=$HOME/director-tools/hub/v2-projection-steps-20261222; S=$HOME/director-tools/hub/mutant-slots.txt
PY=/Users/josephbailey/miniconda3/bin/python3; B=receipts/v2-projection-steps-20261222; APPROVED=841f6699f9b49fdffcbb594e3ceaa14be55c1bc2
D=docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/v2-projection-20261222/run-139
FILES=/home/agent/ibu-chi-data/copyhome/v1replay-20261222T121940Z/unpacked/evw5d-20261125-r2/evw5d
TABLE=/home/agent/ibu-chi-data/copyhome/central-20261222T053427Z/unpacked/ensemble-refree-leg-20261211/main/table/of_inputs_5d_v2.table.npz
cd $W || exit 1
awk '{exit !($1 < 8)}' /proc/loadavg || { echo "load $(cat /proc/loadavg)"; exit 9; }
[ "$(awk '/MemAvailable/ {print $2}' /proc/meminfo)" -ge 8000000 ] || { echo "memory"; exit 9; }
[ "$(df -B1 --output=avail /home | tail -1)" -ge 30500000000 ] || { echo "disk"; exit 9; }
[ -z "$(git status --porcelain)" ] || { echo "the checkout is not clean"; exit 1; }
git fetch -q origin && git merge-base --is-ancestor "$1" origin/main || { echo "$1 is not on main"; exit 1; }
git switch -q -c $B --no-track origin/main || exit 1
git diff --quiet $APPROVED HEAD -- nd-unfolding/v2_projection.py nd-unfolding/v2_projection_compare.py nd-unfolding/v2_projection_figure.py \
  nd-unfolding/v2_union_cells.py nd-unfolding/v2_s1_assemble.py || { echo "the merged program differs from the approved one"; exit 1; }
echo "main $(git rev-parse HEAD), merge $1" | tee $H/run.txt
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1; mkdir -p $D
printf 'START\tens-build\tv2-projection replay (version 1) and empty bins, 1 process, nice 19, hard stop 20 min, expected about 5 min. START %s\n' "$(date -u +%FT%TZ)" >> "$S"
t0=$SECONDS
/usr/bin/time -v -o $H/replay-time.txt timeout 1200 nice -n 19 $PY -B nd-unfolding/v2_projection.py replay --files $FILES --out $H/replay > $H/replay-out.txt 2>&1; r=$?
echo "replay rc $r $(date -u +%FT%TZ)" | tee -a $H/run.txt; cat $H/replay-out.txt
left=$((1200 - SECONDS + t0)); [ $left -gt 90 ] || { printf 'END\tens-build\tv2-projection replay rc %s; no time left for the empty bins. END %s\n' $r "$(date -u +%FT%TZ)" >> "$S"; cat $H/replay-time.txt; exit 8; }
/usr/bin/time -v -o $H/empty-time.txt timeout $left nice -n 19 $PY -B nd-unfolding/v2_projection.py empty --table $TABLE --declaration docs/orchestration/state/v2-20261130/v2-projection-20261222/DECLARATION.md \
  --out $D/empty > $H/empty-out.txt 2>&1; e=$?
echo "empty rc $e $(date -u +%FT%TZ)" | tee -a $H/run.txt; cat $H/empty-out.txt
printf 'END\tens-build\tv2-projection replay rc %s, empty rc %s. END %s\n' $r $e "$(date -u +%FT%TZ)" >> "$S"
sha256sum $H/replay/replay.json $D/empty/* 2>/dev/null
grep -h 'Elapsed\|Maximum resident' $H/*-time.txt
