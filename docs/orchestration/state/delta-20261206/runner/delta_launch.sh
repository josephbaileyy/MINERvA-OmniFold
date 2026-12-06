#!/bin/bash
# Submit one Delta campaign stage through Joseph's existing ssh master. No new login is ever started.
# usage: delta_launch.sh <campaign> pilot|array [--check-only]
# The campaign dir is ~/delta-campaigns/<campaign>/ (from build_campaign.sh). Its MANIFEST.sha256 must equal the
# committed copy at ../campaigns/<campaign>/MANIFEST.sha256 beside this script, and every file must match it.
# The remote run dir /work/hdd/bhvk/jbailey2/minerva-runs/<campaign>-<mode> must not exist yet.
# The balance gate refuses if held > remaining - RESERVE. It prints only the rc and the job id; the launch receipt goes to OUT.
set -u
RESERVE=300                 # hours kept back for the rest of the bhvk group
CORE_HOUR_FACTOR_PILOT=128  # pilot assumes the worst case (whole 128-core node charged)
CORE_HOUR_FACTOR_ARRAY=UNSET  # set from the pilot's measured accounts delta; a new sha goes to the director
VENV=/work/hdd/bhvk/jbailey2/minerva-runs/venv-cp31212-np1264
usage() { echo "REFUSED: usage: delta_launch.sh <campaign> pilot|array [--check-only]"; exit 2; }
[ "$#" -ge 2 ] && [ "$#" -le 3 ] || usage
CAMP=$1; MODE=$2; CHECK=${3:-}
[ -z "$CHECK" ] || [ "$CHECK" = --check-only ] || usage
case "$MODE" in
  pilot) LIST=list-pilot.txt; NT=1;  ARRAY=0-0;     WALL=04:15:00; WALLH=4.25; F=$CORE_HOUR_FACTOR_PILOT ;;
  array) LIST=list-array.txt; NT=15; ARRAY=0-14%15; WALL=03:15:00; WALLH=3.25; F=$CORE_HOUR_FACTOR_ARRAY ;;
  *) usage ;;
esac
[[ "$F" =~ ^[0-9]+([.][0-9]+)?$ ]] || { echo "REFUSED: charge factor for $MODE is $F (measure it with the pilot first)"; exit 2; }
[[ "$CAMP" =~ ^[A-Za-z0-9._-]+$ ]] || usage
HERE=$(cd "$(dirname "$0")" && pwd)
C=$HOME/delta-campaigns/$CAMP; PIN=$HERE/../campaigns/$CAMP/MANIFEST.sha256
[ -f "$PIN" ] || { echo "REFUSED: no committed manifest $PIN"; exit 2; }
cmp -s "$PIN" "$C/MANIFEST.sha256" || { echo "REFUSED: campaign manifest differs from the committed one"; exit 2; }
(cd "$C" && shasum -a 256 -c MANIFEST.sha256 >/dev/null 2>&1) || { echo "REFUSED: campaign files do not match the manifest"; exit 2; }
[ "$(command -v ssh)" = /usr/bin/ssh ] || { echo "REFUSED: ssh is not /usr/bin/ssh"; exit 2; }
case "$(pmset -g batt)" in "Now drawing from 'AC Power'"*) ;; *) echo "REFUSED: not on AC power"; exit 2 ;; esac
/usr/bin/ssh -O check delta 2>&1 | grep -q "Master running" || { echo "REFUSED: the Delta ssh master is not running (never start a new login)"; exit 4; }
SSH="/usr/bin/ssh -o BatchMode=yes -o ConnectTimeout=20 -o ServerAliveInterval=15"
RUN=/work/hdd/bhvk/jbailey2/minerva-runs/$CAMP-$MODE
# session 1: balance and run-dir check (read-only)
pre=$(perl -e 'alarm 60; exec @ARGV' $SSH delta "accounts 2>&1; if [ -e '$RUN' ]; then echo RUNDIR-EXISTS; else echo RUNDIR-NEW; fi") || { echo "REFUSED: pre-check session failed"; exit 4; }
bal=$(printf '%s\n' "$pre" | awk '$1=="bhvk-delta-cpu"{print $2}')
[[ "$bal" =~ ^[0-9]+$ ]] || { echo "REFUSED: bhvk-delta-cpu balance unreadable"; exit 4; }
printf '%s\n' "$pre" | grep -qx RUNDIR-NEW || { echo "REFUSED: $RUN already exists"; exit 3; }
held=$(awk -v n="$NT" -v w="$WALLH" -v f="$F" 'BEGIN{printf "%.2f", n*1*w*f}')
awk -v h="$held" -v b="$bal" -v r="$RESERVE" 'BEGIN{exit !(h <= b - r)}' || { echo "REFUSED: held $held h > balance $bal - reserve $RESERVE"; exit 5; }
echo "gates pass: balance $bal h, held $held h (tasks $NT x wall $WALLH h x factor $F), reserve $RESERVE; run dir $RUN"
[ "$CHECK" = --check-only ] && { echo "check-only: nothing sent"; exit 0; }
TS=$(date -u +%Y%m%dT%H%M%SZ); OUT=$C/launch-$MODE-$TS; mkdir "$OUT" || exit 3
printf '%s\n' "$pre" > "$OUT/precheck.txt"; echo "held=$held balance=$bal reserve=$RESERVE factor=$F" > "$OUT/gate.txt"
shasum -a 256 "$0" > "$OUT/launcher-sha256.txt"
# session 2: stage the campaign files (rsync creates the new run dir)
perl -e 'alarm 900; exec @ARGV' rsync -a -e "$SSH" "$C/src.tar.gz" "$C/names-30.txt" "$C/controls-names.txt" "$C/list-pilot.txt" \
  "$C/list-array.txt" "$C/campaign.env" "$C/task.sh" "$C/job.sbatch" "$C/tree-check.txt" "$C/MANIFEST.sha256" "delta:$RUN/" \
  > "$OUT/rsync.txt" 2>&1 || { echo "rsync_rc=$? (see $OUT/rsync.txt)"; exit 6; }
# session 3: re-hash on Delta, then submit
perl -e 'alarm 120; exec @ARGV' $SSH delta "cd '$RUN' && sha256sum -c MANIFEST.sha256 && grep -qx 'VENV=$VENV' campaign.env && mkdir logs && \
  sbatch --parsable --array=$ARRAY --time=$WALL --job-name=mnv-$CAMP-$MODE --output='$RUN/logs/%A_%a.out' job.sbatch '$RUN' $LIST" \
  > "$OUT/submit.txt" 2>&1
rc=$?; echo "submit_rc=$rc" > "$OUT/rc.txt"
job=$(tail -1 "$OUT/submit.txt"); echo "submit_rc=$rc job=$job (receipt in $OUT; commit before reading)"
exit "$rc"
