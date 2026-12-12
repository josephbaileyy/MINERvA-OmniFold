#!/bin/bash
# The stage0fetch job script (cloned from tapestage-20261212's): ONE xfer job (-q xfer, one task, no srun), submitted
# held by login_tapestage.sh and released after its record is read back.
#   sbatch ... sbatch_tapestage.sh <TOP> <M> submit <table spec> <stager sha256> <job sha256>
# It checks the deploy (the clone at M under <TOP>/work, clean, the bound blobs: exactly the stager, this script and
# the table, each digest as passed by the login; this script's own bytes, as Slurm runs them, must be the passed job
# sha256), then runs the login's PRIVATE copy of
# stage_tape.py (<TOP>/work/stage_tape.py, whose sha256 must be the one passed), which copies the a3 pscratch files
# and streams the Stage 0 tar (`hsi get -`), staging the pinned members under <TOP>. HPSS and the a3 files are only
# read. Writes only under <TOP>, and at its end removes the package's submit lock when it names this job (read 5).
# Not under set -u (as the house job scripts).
# RUN 2 (mode submit2): <TOP> is the run-2 TOP, the table is tables/stage2.json, and the stager stages groups rpd and
# rb (plain pscratch files only; no HPSS read).
TOP=$1; M=$2; MODE=$3; TS=$4; SSHA=$5; JSHA=$6
WK=$TOP/work; W=$WK/deploy/wrapper
HC=docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/stage0fetch-20261212
PY=/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3
stop() { echo "STOP $*"; echo "end=$(date -u +%FT%TZ)"; exit 2; }
# read 5: the login handed the package's submit lock to this job (its owner file names this job id); the job removes it
# at its end, whatever the exit (a STOP, the stager's rc, a TERM from Slurm), and only if it names this job and is a
# real directory, not a link. A job that never runs (cancelled while pending) or is killed leaves it: fail closed;
# only the login's unlock mode removes it, under a director GO.
LOCK=/pscratch/sd/j/josephrb/ensemble-stage0fetch-submit.lock
droplock() {
  if [ -n "${SLURM_JOB_ID:-}" ] && [ -d "$LOCK" ] && [ ! -L "$LOCK" ] && [ -f "$LOCK/owner" ] && [ ! -L "$LOCK/owner" ] \
      && grep -qx "jobid=$SLURM_JOB_ID" "$LOCK/owner"; then
    rm -f -- "$LOCK/owner" && rmdir -- "$LOCK" && echo "lock removed: $LOCK" || echo "lock NOT removed: $LOCK"
  else
    echo "lock kept: $LOCK does not name job ${SLURM_JOB_ID:-?} (or is absent or a link)"
  fi
}
trap droplock EXIT
echo "host=$(hostname) job=$SLURM_JOB_ID mode=$MODE start=$(date -u +%FT%TZ)"
[ "$#" -eq 6 ] || stop "usage: <TOP> <M> <mode> <table spec> <stager sha256> <job sha256>"
[[ $M =~ ^[0-9a-f]{40}$ ]] || stop "M is not 40 hex"
case "$MODE" in
  submit) GROUPS_ARG=s0,a3; TN=stage
          [ "$TOP" = /pscratch/sd/j/josephrb/ensemble-stage0fetch-20261212 ] || stop "TOP is not this package's" ;;
  submit2) GROUPS_ARG=rb,rpd; TN=stage2
           [ "$TOP" = /pscratch/sd/j/josephrb/ensemble-stage0fetch2-20261212 ] || stop "TOP is not this package's run-2 TOP" ;;
  *) stop "mode must be submit or submit2" ;;
esac
[[ $TS =~ ^$HC/tables/$TN[.]json:[0-9a-f]{64}$ ]] || stop "$TS is not $HC/tables/$TN.json:<sha256>"
[[ $SSHA =~ ^[0-9a-f]{64}$ && $JSHA =~ ^[0-9a-f]{64}$ ]] || stop "the stager or job sha256 is not 64 hex"
s=$(sha256sum "$0") || stop "cannot hash this script"
[ "${s%% *}" = "$JSHA" ] || stop "this script is ${s%% *}, not $JSHA"
for f in "$TOP" "$WK" "$WK/deploy" "$W" "$W/.git" "$WK/bound.sha256" "$WK/stage_tape.py"; do
  [ ! -L "$f" ] || stop "$f is a link"
done
bgit() { ( for v in $(compgen -e GIT_); do unset "$v"; done
  HOME=/nonexistent-ensemble-git-home XDG_CONFIG_HOME=/nonexistent-ensemble-git-home GIT_CONFIG_NOSYSTEM=1 \
    GIT_CONFIG_GLOBAL=/dev/null git "$@" ); }
# read 3 (cov2d's no-listing fence): tracked paths only, by name; no directory is read for untracked files
h=$(bgit -C "$W" rev-parse HEAD) || stop "git rev-parse"; st=$(bgit -C "$W" status --porcelain --untracked-files=no) || stop "git status"
echo "wrapper head=$h porcelain=[$st]"
[ "$h" = "$M" ] && [ -z "$st" ] || stop "the wrapper is not clean at M"
want=$(printf '%s  %s\n' "$SSHA" "$HC/stage_tape.py" "$JSHA" "$HC/sbatch_tapestage.sh" "${TS##*:}" "${TS%:*}")
[ "$(cat "$WK/bound.sha256")" = "$want" ] || stop "bound.sha256 is not exactly the stager, this script and the table as passed"
(cd "$W" && sha256sum --strict -c --quiet "$WK/bound.sha256") || stop "bound blobs differ"
s=$(sha256sum "$WK/stage_tape.py") || stop "cannot hash the stager copy"
[ "${s%% *}" = "$SSHA" ] || stop "the stager copy is ${s%% *}, not $SSHA"
HSI=$(command -v hsi) || stop "no hsi on this node"
[[ $HSI == /* ]] || stop "hsi resolves to [$HSI], not an absolute path"
echo "hsi=$HSI"
if [ -n "${PYTHONPATH+x}" ]; then printf 'PYTHONPATH removed in the job: [%s]\n' "$PYTHONPATH"
else echo "PYTHONPATH removed in the job: none"; fi
unset PYTHONPATH
"$PY" -I -B -u "$WK/stage_tape.py" --table "$W/$TS" --groups "$GROUPS_ARG" --dest-top "$TOP" --hsi "$HSI"
rc=$?
echo "stage_tape rc=$rc end=$(date -u +%FT%TZ)"
exit $rc
