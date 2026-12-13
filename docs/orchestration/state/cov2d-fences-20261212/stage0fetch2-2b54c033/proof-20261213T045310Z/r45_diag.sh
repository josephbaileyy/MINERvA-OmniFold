#!/bin/bash
# R4/R5 16-MISS diagnosis at normal load: T1 unplanted fence (timestamped rows), T2 one plant old (72c96be8) vs fixed plants.
set -u -o pipefail
FD=/Users/josephbailey/cov2d-ops/scratchpad-20261212/fence-stage0fetch2; P=$FD/proof-miss-20261213
PY=/opt/homebrew/bin/python3; M=2b54c033e69656e5c6a390aee5c372b110dce0f8
REAL=/Users/josephbailey/cov2d-ops/scratchpad-20261212/status-passes/status-20261212T224804Z/status.txt
PL="R5 --all dropped from sqall (behaviour)"
TS=$(date -u +%Y%m%dT%H%M%SZ); O=$P/r45diag-$TS; mkdir "$O" || exit 1
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
stamp() { perl -MTime::HiRes=time -MPOSIX=strftime -ne '$t=time; printf "%s.%03d %s", strftime("%H:%M:%S",gmtime($t)), ($t-int($t))*1000, $_'; }
echo "T1 start $(date -u +%FT%TZ) load: $(uptime)" > $O/timing.txt
( cd "$FD" && nice -n 19 "$PY" -u fence_stage0fetch2.py "$M" --jobs-snapshot "$REAL" ) 2>&1 | stamp > $O/T1-fence-unplanted.out
echo "T1 rc ${PIPESTATUS[0]} end $(date -u +%FT%TZ) load: $(uptime)" >> $O/timing.txt
echo "T2 start $(date -u +%FT%TZ) load: $(uptime)" >> $O/timing.txt
( cd "$P" && PLANTS_ONLY="$PL" nice -n 19 "$PY" -u plants_stage0fetch2.py "$M" --run --jobs-snapshot "$REAL" ) 2>&1 | stamp > $O/T2-old-72c96be8.out &
A=$!
( cd "$FD" && PLANTS_ONLY="$PL" nice -n 19 "$PY" -u plants_stage0fetch2.py "$M" --run --jobs-snapshot "$REAL" ) 2>&1 | stamp > $O/T2-fixed.out &
B=$!
wait $A; echo "T2-old rc $? end $(date -u +%FT%TZ)" >> $O/timing.txt
wait $B; echo "T2-fixed rc $? end $(date -u +%FT%TZ) load: $(uptime)" >> $O/timing.txt
shasum -a 256 $FD/plants_stage0fetch2.py $P/plants_stage0fetch2.py $FD/fence_stage0fetch2.py >> $O/timing.txt
echo DONE $O
