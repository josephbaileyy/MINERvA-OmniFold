#!/bin/bash
# Bring one campaign stage's text results back through the existing master, into a new local dir. Prints only the rc.
# usage: delta_fetch.sh <campaign> pilot|array <jobid>
set -u
[ "$#" -eq 3 ] || { echo "REFUSED: usage: delta_fetch.sh <campaign> pilot|array <jobid>"; exit 2; }
CAMP=$1; MODE=$2; JOB=$3
[[ "$CAMP" =~ ^[A-Za-z0-9._-]+$ && "$MODE" =~ ^(pilot|array)$ && "$JOB" =~ ^[0-9]+$ ]] || { echo "REFUSED: bad arguments"; exit 2; }
/usr/bin/ssh -O check delta 2>&1 | grep -q "Master running" || { echo "REFUSED: the Delta ssh master is not running"; exit 4; }
SSH="/usr/bin/ssh -o BatchMode=yes -o ConnectTimeout=20 -o ServerAliveInterval=15"
RUN=/work/hdd/bhvk/jbailey2/minerva-runs/$CAMP-$MODE
OUT=$HOME/delta-campaigns/$CAMP/fetch-$MODE-$(date -u +%Y%m%dT%H%M%SZ); mkdir "$OUT" || exit 3
perl -e 'alarm 300; exec @ARGV' rsync -a -e "$SSH" "delta:$RUN/results/" "$OUT/results/" > "$OUT/rsync-results.txt" 2>&1; r1=$?
perl -e 'alarm 300; exec @ARGV' rsync -a -e "$SSH" "delta:$RUN/logs/" "$OUT/logs/" > "$OUT/rsync-logs.txt" 2>&1; r2=$?
perl -e 'alarm 60; exec @ARGV' $SSH delta "sacct -j $JOB -P --format=JobID,JobName,State,ExitCode,Elapsed,MaxRSS,AllocCPUS,ReqMem,NodeList; echo ==; squeue -u jbailey2; echo ==; accounts" \
  > "$OUT/sacct-accounts.txt" 2>&1; r3=$?
(cd "$OUT" && find . -type f ! -name SHA256SUMS -print0 | sort -z | xargs -0 shasum -a 256 > SHA256SUMS)
echo "fetch rc results=$r1 logs=$r2 sacct=$r3 (OUT=$OUT; commit before reading)"
[ "$r1$r2$r3" = 000 ]
