#!/bin/bash
# The counting pass's comparison again, on the file of its first run (movedcmp-20261231): job.sh <PW>, 34 CPUs of one shared CPU node on m5425.
# It runs nd-unfolding/moved_pass/check_moved.py once. No event file is read, and nothing is built. It writes only under <PW>.
umask 077
PW=$1
C=@C@
SETUP=/pscratch/sd/j/josephrb/MINERvA-OmniFold/setup_salloc_env.sh
SETUP_SHA=@SETUP@
ROOT_FILE=/pscratch/sd/j/josephrb/movedpass-20261231T201141Z/work/1L.root      # written by job 64282472
ROOT_SHA=fc228b7a0cc6938e38c21c1283024d4a451ef5212c51b2f0fdfdbe0aa6d82f5c
ENV_WANT="python 3.11.14 numpy 1.26.4"
[[ $PW =~ ^/pscratch/sd/j/josephrb/movedcmp-[0-9]{8}T[0-9]{6}Z$ ]] && [ -d "$PW" ] || { echo "STOP bad PW [$PW]"; exit 2; }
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
SECONDS=0
python3 -B "$W/nd-unfolding/moved_pass/check_moved.py" "$PW/config.json" "$PW/work/check.json" "1L=$ROOT_FILE"
rc=$?
echo "comparison: rc $rc, $SECONDS s"
same || rc=9
(cd work && sha256sum -- check.json) > products.sha256 || { [ "$rc" != 0 ] || rc=9; }
echo "MOVEDCMP rc=$rc end=$(date -u +%FT%TZ)"
exit "$rc"
