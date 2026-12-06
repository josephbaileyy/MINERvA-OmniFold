#!/bin/bash
# Submit one Delta campaign stage through Joseph's existing ssh master. No new login is ever started.
# usage: delta_launch.sh <campaign> pilot|array [--check-only]
#        delta_launch.sh <label> calib [--check-only]   (charge calibration: 1 core, 5 min, sleep 120; no campaign files)
# The campaign dir is ~/delta-campaigns/<campaign>/ (from build_campaign.sh). Its MANIFEST.sha256 must equal the
# committed copy at ../campaigns/<campaign>/MANIFEST.sha256 beside this script, and every file must match it.
# The remote run dir /work/hdd/bhvk/jbailey2/minerva-runs/<campaign>-<mode> must not exist yet.
# The balance gate refuses if held > remaining - RESERVE, or if this week's ledger + held > BUDGET_WEEK_H
# (the director's ruling, 12-06: at most 150 h of bhvk-delta-cpu per week without Joseph's further OK). It prints only the rc and the job id; the launch receipt goes to OUT.
set -u
RESERVE=300                 # hours kept back for the rest of the bhvk group
BUDGET_WEEK_H=150           # director's weekly cap; the window is [WEEK_START, WEEK_START + 7 d)
WEEK_START=2026-12-06T00:00:00Z
CORE_HOUR_FACTOR_PILOT=1    # per-core: billing=1000 per core (calib AllocTRES, job 25016092) + no measurable balance drop vs per-node expectation (director, 12-06)
CORE_HOUR_FACTOR_ARRAY=1    # with --mem=1900M each task bills 1000 = 1 core (pilot 25017838 showed billing = max(cpu, mem) terms); fetch checks AllocTRES billing=1000 per task, else STOP
VENV=/work/hdd/bhvk/jbailey2/minerva-runs/venv-cp31212-np1264
usage() { echo "REFUSED: usage: delta_launch.sh <campaign> pilot|array|calib [--check-only]"; exit 2; }
[ "$#" -ge 2 ] && [ "$#" -le 3 ] || usage
CAMP=$1; MODE=$2; CHECK=${3:-}
[ -z "$CHECK" ] || [ "$CHECK" = --check-only ] || usage
case "$MODE" in
  pilot) LIST=list-pilot.txt; NT=1;  ARRAY=0-0;     WALL=04:15:00; WALLH=4.25; F=$CORE_HOUR_FACTOR_PILOT ;;
  array) LIST=list-array.txt; NT=15; ARRAY=0-14%15; WALL=03:15:00; WALLH=3.25; F=$CORE_HOUR_FACTOR_ARRAY ;;
  calib) LIST=;               NT=1;  ARRAY=0-0;     WALL=00:05:00; WALLH=0.0833333; F=128 ;;
  *) usage ;;
esac
[[ "$F" =~ ^[0-9]+([.][0-9]+)?$ ]] || { echo "REFUSED: charge factor for $MODE is $F (measure it with the pilot first)"; exit 2; }
[[ "$CAMP" =~ ^[A-Za-z0-9._-]+$ ]] || usage
HERE=$(cd "$(dirname "$0")" && pwd)
LEDGER=$HERE/../budget-ledger.tsv
[ -f "$LEDGER" ] || { echo "REFUSED: no ledger $LEDGER"; exit 2; }
C=$HOME/delta-campaigns/$CAMP
if [ "$MODE" != calib ]; then
  PIN=$HERE/../campaigns/$CAMP/MANIFEST.sha256
  [ -f "$PIN" ] || { echo "REFUSED: no committed manifest $PIN"; exit 2; }
  cmp -s "$PIN" "$C/MANIFEST.sha256" || { echo "REFUSED: campaign manifest differs from the committed one"; exit 2; }
  (cd "$C" && shasum -a 256 -c MANIFEST.sha256 >/dev/null 2>&1) || { echo "REFUSED: campaign files do not match the manifest"; exit 2; }
else
  mkdir -p "$C"
fi
[ "$(command -v ssh)" = /usr/bin/ssh ] || { echo "REFUSED: ssh is not /usr/bin/ssh"; exit 2; }
case "$(pmset -g batt)" in "Now drawing from 'AC Power'"*) ;; *) echo "REFUSED: not on AC power"; exit 2 ;; esac
/usr/bin/ssh -O check delta 2>&1 | grep -q "Master running" || { echo "REFUSED: the Delta ssh master is not running (never start a new login)"; exit 4; }
SSH="/usr/bin/ssh -o BatchMode=yes -o ConnectTimeout=20 -o ServerAliveInterval=15"
RUN=/work/hdd/bhvk/jbailey2/minerva-runs/$CAMP-$MODE
ws=$(TZ=UTC date -j -f %Y-%m-%dT%H:%M:%SZ "$WEEK_START" +%s); now=$(date -u +%s)
[ "$now" -ge "$ws" ] && [ "$now" -lt $((ws + 7 * 86400)) ] || { echo "REFUSED: now is outside the budget week starting $WEEK_START (a new week needs a new cap)"; exit 5; }
used=$(awk -F'\t' -v ws="$WEEK_START" 'NR>1 && $1>=ws {s+=$4} END{printf "%.2f", s+0}' "$LEDGER")
# session 1: balance and run-dir check (read-only)
pre=$(perl -e 'alarm 60; exec @ARGV' $SSH delta "accounts 2>&1; if [ -e '$RUN' ]; then echo RUNDIR-EXISTS; else echo RUNDIR-NEW; fi") || { echo "REFUSED: pre-check session failed"; exit 4; }
bal=$(printf '%s\n' "$pre" | awk '$1=="bhvk-delta-cpu"{print $2}')
[[ "$bal" =~ ^[0-9]+$ ]] || { echo "REFUSED: bhvk-delta-cpu balance unreadable"; exit 4; }
printf '%s\n' "$pre" | grep -qx RUNDIR-NEW || { echo "REFUSED: $RUN already exists"; exit 3; }
held=$(awk -v n="$NT" -v w="$WALLH" -v f="$F" 'BEGIN{printf "%.2f", n*1*w*f}')
awk -v h="$held" -v b="$bal" -v r="$RESERVE" 'BEGIN{exit !(h <= b - r)}' || { echo "REFUSED: held $held h > balance $bal - reserve $RESERVE"; exit 5; }
awk -v h="$held" -v u="$used" -v c="$BUDGET_WEEK_H" 'BEGIN{exit !(u + h <= c)}' || { echo "REFUSED: week ledger $used h + held $held h > weekly cap $BUDGET_WEEK_H h"; exit 5; }
echo "gates pass: balance $bal h, held $held h (tasks $NT x wall $WALLH h x factor $F), reserve $RESERVE, week $used + $held <= $BUDGET_WEEK_H; run dir $RUN"
[ "$CHECK" = --check-only ] && { echo "check-only: nothing sent"; exit 0; }
TS=$(date -u +%Y%m%dT%H%M%SZ); OUT=$C/launch-$MODE-$TS; mkdir "$OUT" || exit 3
printf '%s\n' "$pre" > "$OUT/precheck.txt"; echo "held=$held balance=$bal reserve=$RESERVE factor=$F" > "$OUT/gate.txt"
shasum -a 256 "$0" > "$OUT/launcher-sha256.txt"
if [ "$MODE" = calib ]; then
  perl -e 'alarm 120; exec @ARGV' $SSH delta "mkdir '$RUN' && cd '$RUN' && sbatch --parsable --account=bhvk-delta-cpu --partition=cpu \
    --array=$ARRAY --time=$WALL -c 1 --mem=1G --job-name=mnv-calib --output='$RUN/%A_%a.out' --wrap='sleep 120; date -u; nproc'" \
    > "$OUT/submit.txt" 2>&1
  rc=$?
else
# session 2: stage the campaign files (rsync creates the new run dir)
perl -e 'alarm 900; exec @ARGV' rsync -a -e "$SSH" "$C/src.tar.gz" "$C/names-30.txt" "$C/controls-names.txt" "$C/list-pilot.txt" \
  "$C/list-array.txt" "$C/campaign.env" "$C/task.sh" "$C/job.sbatch" "$C/tree-check.txt" "$C/MANIFEST.sha256" "delta:$RUN/" \
  > "$OUT/rsync.txt" 2>&1 || { echo "rsync_rc=$? (see $OUT/rsync.txt)"; exit 6; }
# session 3: re-hash on Delta, then submit
perl -e 'alarm 120; exec @ARGV' $SSH delta "cd '$RUN' && sha256sum -c MANIFEST.sha256 && grep -qx 'VENV=$VENV' campaign.env && mkdir logs && \
  sbatch --parsable --array=$ARRAY --time=$WALL --job-name=mnv-$CAMP-$MODE --output='$RUN/logs/%A_%a.out' job.sbatch '$RUN' $LIST" \
  > "$OUT/submit.txt" 2>&1
rc=$?
fi
echo "submit_rc=$rc" > "$OUT/rc.txt"
[ "$rc" -eq 0 ] && printf '%s\t%s\t%s\t%s\t%s\n' "$(date -u +%FT%TZ)" "$MODE" "$CAMP" "$held" "held(worst case at factor $F)" >> "$LEDGER"
job=$(tail -1 "$OUT/submit.txt"); echo "submit_rc=$rc job=$job (receipt in $OUT; commit before reading)"
exit "$rc"
