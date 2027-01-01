#!/bin/bash
# The pass over the event files for the other eleven run periods (movedrest-20270101): job.sh <PW>, 56 CPUs of one shared CPU node on m5425.
# It runs nd-unfolding/moved_pass/run_moved.py once for each run period in periods.txt, side by side, each in its own folder: a period that fails stops only itself.
# Only if all of them passed, check_moved.py compares the twelve periods together, with 1L's file from the first run. It writes only under <PW>; the results stay there.
umask 077
PW=$1
C=@C@
SETUP=/pscratch/sd/j/josephrb/MINERvA-OmniFold/setup_salloc_env.sh
SETUP_SHA=@SETUP@
ROOT_FILE=/pscratch/sd/j/josephrb/movedpass-20261231T201141Z/work/1L.root      # written by job 64282472
ROOT_SHA=fc228b7a0cc6938e38c21c1283024d4a451ef5212c51b2f0fdfdbe0aa6d82f5c
ENV_WANT="python 3.11.14 numpy 1.26.4"
[[ $PW =~ ^/pscratch/sd/j/josephrb/movedrest-[0-9]{8}T[0-9]{6}Z$ ]] && [ -d "$PW" ] || { echo "STOP bad PW [$PW]"; exit 2; }
W=$PW/code
export HOME=/global/homes/j/josephrb
cd "$PW" && mkdir tmp work || { echo "STOP mkdir under $PW"; exit 2; }
echo "host=$(hostname) job=${SLURM_JOB_ID:-none} start=$(date -u +%FT%TZ)"
same() {   # the sent files and the code copy are still what the login step checked
  local st h
  sha256sum -c --quiet --strict sent.sha256 || { echo "STOP a sent file changed"; return 1; }
  h=$(git -C "$W" rev-parse HEAD) && st=$(git -C "$W" status --porcelain) && [ "$h" = "$C" ] && [ -z "$st" ] \
    || { echo "STOP the code copy is not clean at $C"; return 1; }
}
same || exit 2
s=$(sha256sum < "$SETUP") && [ "${s%% *}" = "$SETUP_SHA" ] || { echo "STOP the setup script is not the committed one"; exit 2; }
unset PYTHONPATH PYTHONHOME PYTHONSTARTUP PYTHONUSERBASE PYTHONINSPECT PYTHONEXECUTABLE
source "$SETUP" > "$PW/logs/setup.txt" 2>&1
unset CODEX_HOME
export TMPDIR=$PW/tmp PYTHONDONTWRITEBYTECODE=1 PYTHONNOUSERSITE=1 PYTHONUNBUFFERED=1
env=$(python3 -B -c 'import sys, numpy, ROOT; print("python", sys.version.split()[0], "numpy", numpy.__version__); print("root", ROOT.gROOT.GetVersion())') \
  || { echo "STOP numpy or ROOT does not import"; exit 2; }
echo "$env"
[ "$(head -n 1 <<< "$env")" = "$ENV_WANT" ] || { echo "STOP the environment is not $ENV_WANT"; exit 2; }
s=$(sha256sum < "$ROOT_FILE") && [ "${s%% *}" = "$ROOT_SHA" ] || { echo "STOP 1L's file is not the first run's"; exit 2; }
mapfile -t periods < periods.txt
declare -A pid
rc=0; all=("1L=$ROOT_FILE")
for p in "${periods[@]}"; do
  mkdir "work/$p" "work/$p/logs" || { echo "STOP mkdir for $p"; exit 2; }
done
for p in "${periods[@]}"; do
  python3 -B "$W/nd-unfolding/moved_pass/run_moved.py" "$PW/config.json" "$PW/work/$p" "$p" > "logs/run-$p.txt" 2>&1 &
  pid[$p]=$!; all+=("$p=$PW/work/$p/$p.root")
done
for p in "${periods[@]}"; do
  wait "${pid[$p]}"; r=$?
  echo "period $p: rc $r"
  [ "$r" = 0 ] || rc=1
done
if [ "$rc" = 0 ]; then
  SECONDS=0
  python3 -B "$W/nd-unfolding/moved_pass/check_moved.py" "$PW/config.json" "$PW/work/check-all.json" "${all[@]}" > logs/run-all.txt 2>&1
  rc=$?
  echo "comparison of all ${#all[@]} periods: rc $rc, $SECONDS s"
else
  echo "comparison of all ${#all[@]} periods: not made, a period failed"
fi
same || rc=9
(cd work && LC_ALL=C && sha256sum -- */*.root */*.json */headers.sha256 */moved_dump check-all.json) > products.sha256 || { [ "$rc" != 0 ] || rc=9; }
echo "size: $(du -sk --apparent-size work | cut -f1) KiB in work, $(du -sk code | cut -f1) KiB in code, $(du -s --inodes . | cut -f1) files and folders"
echo "MOVEDREST rc=$rc end=$(date -u +%FT%TZ)"
exit "$rc"
