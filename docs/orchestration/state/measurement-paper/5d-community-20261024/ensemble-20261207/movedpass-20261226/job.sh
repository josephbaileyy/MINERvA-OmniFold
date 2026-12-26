#!/bin/bash
# One pass over the simulation's event files (movedpass-20261226): job.sh <PW>, 16 CPUs of one shared CPU node on m5425. It runs
# nd-unfolding/moved_pass/run_moved.py once, for the run periods in periods.txt. It writes only under <PW>; the results stay there.
umask 077
PW=$1
C=@C@
SETUP=/pscratch/sd/j/josephrb/MINERvA-OmniFold/setup_salloc_env.sh
SETUP_SHA=@SETUP@
ENV_WANT="python 3.11.14 numpy 1.26.4"
[[ $PW =~ ^/pscratch/sd/j/josephrb/movedpass-[0-9]{8}T[0-9]{6}Z$ ]] && [ -d "$PW" ] || { echo "STOP bad PW [$PW]"; exit 2; }
W=$PW/code
export HOME=/global/homes/j/josephrb
cd "$PW" && mkdir tmp work work/logs || { echo "STOP mkdir under $PW"; exit 2; }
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
mapfile -t periods < periods.txt
python3 -B "$W/nd-unfolding/moved_pass/run_moved.py" "$PW/config.json" "$PW/work" "${periods[@]}"
rc=$?
same || rc=9
(cd work && LC_ALL=C && sha256sum -- *.root *.json headers.sha256 moved_dump) > products.sha256 || { [ "$rc" != 0 ] || rc=9; }
echo "size: $(du -sk --apparent-size work | cut -f1) KiB in work, $(du -sk code | cut -f1) KiB in code"
echo "MOVEDPASS rc=$rc end=$(date -u +%FT%TZ)"
exit "$rc"
