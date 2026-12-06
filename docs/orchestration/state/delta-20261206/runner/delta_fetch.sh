#!/bin/bash
# Bring one campaign stage's text results back through the existing master, into a new local dir. Prints only the rc.
# usage: delta_fetch.sh <campaign> pilot|array|calib <jobid>   (calib: the whole small run dir; re-run until the accounts delta posts)
set -u
[ "$#" -eq 3 ] || { echo "REFUSED: usage: delta_fetch.sh <campaign> pilot|array|calib <jobid>"; exit 2; }
CAMP=$1; MODE=$2; JOB=$3
[[ "$CAMP" =~ ^[A-Za-z0-9._-]+$ && "$MODE" =~ ^(pilot|array|calib)$ && "$JOB" =~ ^[0-9]+$ ]] || { echo "REFUSED: bad arguments"; exit 2; }
/usr/bin/ssh -O check delta 2>&1 | grep -q "Master running" || { echo "REFUSED: the Delta ssh master is not running"; exit 4; }
SSH="/usr/bin/ssh -o BatchMode=yes -o ConnectTimeout=20 -o ServerAliveInterval=15"
RUN=/work/hdd/bhvk/jbailey2/minerva-runs/$CAMP-$MODE
mkdir -p "$HOME/delta-campaigns/$CAMP"
OUT=$HOME/delta-campaigns/$CAMP/fetch-$MODE-$(date -u +%Y%m%dT%H%M%SZ); mkdir "$OUT" || exit 3
if [ "$MODE" = calib ]; then
  perl -e 'alarm 120; exec @ARGV' rsync -a -e "$SSH" "delta:$RUN/" "$OUT/run/" > "$OUT/rsync-run.txt" 2>&1; r1=$?; r2=0
else
  perl -e 'alarm 300; exec @ARGV' rsync -a -e "$SSH" "delta:$RUN/results/" "$OUT/results/" > "$OUT/rsync-results.txt" 2>&1; r1=$?
  perl -e 'alarm 300; exec @ARGV' rsync -a -e "$SSH" "delta:$RUN/logs/" "$OUT/logs/" > "$OUT/rsync-logs.txt" 2>&1; r2=$?
fi
perl -e 'alarm 60; exec @ARGV' $SSH delta "date -u; sacct -j $JOB -P --format=JobID,JobName,State,ExitCode,Start,End,Elapsed,ElapsedRaw,MaxRSS,AllocCPUS,AllocTRES,ReqMem,NodeList; echo ==; squeue -u jbailey2; echo ==; accounts; echo ==; scontrol show config | grep -i -E 'ProctrackType|TaskPlugin'" \
  > "$OUT/sacct-accounts.txt" 2>&1; r3=$?
(cd "$OUT" && find . -type f ! -name SHA256SUMS -print0 | sort -z | xargs -0 shasum -a 256 > SHA256SUMS)
echo "fetch rc results=$r1 logs=$r2 sacct=$r3 (OUT=$OUT; commit before reading)"
[ "$r1$r2$r3" = 000 ]
