# Delta read-only probe (director's GO, 2026-12-06). Fed as: ssh -o BatchMode=yes delta 'bash -l -s' < probe.sh
# Read-only: no mkdir, clone, sbatch or write anywhere.
run() { echo "== $*"; eval "$@" 2>&1; echo "rc=$?"; }
run hostname
run date -u
run accounts
run quota
run 'echo "SCRATCH=${SCRATCH:-} WORK=${WORK:-} PROJECTS=${PROJECTS:-} HOME=$HOME"'
run 'module avail python 2>&1 | head -40'
run which python3
run python3 -V
run sinfo -s
run squeue -u jbailey2
run 'df -h "$HOME" ${SCRATCH:+"$SCRATCH"} ${WORK:+"$WORK"} ${PROJECTS:+"$PROJECTS"}'
