#!/bin/bash
# The stage0fetch job script (cloned from tapestage-20261212's): ONE xfer job (-q xfer, one task, no srun), submitted
# held by login_tapestage.sh and released after its record is read back.
#   sbatch ... sbatch_tapestage.sh <TOP> <M> submit <table spec> <stager sha256> <job sha256>
# It checks the deploy (the clone at M under <TOP>/work, clean, the bound blobs: exactly the stager, this script and
# the table, each digest as passed by the login; this script's own bytes, as Slurm runs them, must be the passed job
# sha256), then runs the login's PRIVATE copy of
# stage_tape.py (<TOP>/work/stage_tape.py, whose sha256 must be the one passed), which copies the a3 pscratch files
# and streams the Stage 0 tar (`hsi get -`), staging the pinned members under <TOP>. HPSS and the a3 files are only
# read. Writes only under <TOP>; never touches the package's submit lock (read 5, the director: only the login's
# unlock mode removes it). Not under set -u (as the house job scripts).
# RUN 2 (mode submit2): <TOP> is the run-2 TOP, the table is tables/stage2.json, and the stager stages groups rpd and
# rb (plain pscratch files only; no HPSS read). RUN 3 (mode submit3): the run-3 TOP, tables/stage3.json, group g5 (the
# five gen5d npz, plain pscratch files; no HPSS read); its fallback (mode submit3h): the run-3h TOP, tables/stage3h.json,
# group g5h (the same five files streamed from the A9 HPSS tar, as s0 is). RUN 4 (mode submit4, the director
# 2026-12-21): the run-4 TOP, tables/stage4.json, groups e5b (36 members of the 5B Stage 0 HPSS tar, streamed as s0 is)
# and elat (the six 5B lat dumps, plain pscratch files).
TOP=$1; M=$2; MODE=$3; TS=$4; SSHA=$5; JSHA=$6
WK=$TOP/work; W=$WK/deploy/wrapper
HC=docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/stage0fetch-20261212
PY=/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3
stop() { echo "STOP $*"; echo "end=$(date -u +%FT%TZ)"; exit 2; }
SJOB=${SLURM_JOB_ID:-}                                  # read before the clearing below
clear_slurm_env() {   # read 6 (D01): the package's ONE clearing of the Slurm client environment, the same text in each script
  cleared=
  for v in $(compgen -e SBATCH_) $(compgen -e SLURM_) $(compgen -e SQUEUE_) $(compgen -e SACCT_) $(compgen -e SCANCEL_) $(compgen -e SCONTROL_); do
    cleared="$cleared $v"; unset "$v"
  done
}
clear_slurm_env
echo "host=$(hostname) job=$SJOB mode=$MODE start=$(date -u +%FT%TZ)"
echo "cleared:${cleared:- none}"
[ "$#" -eq 6 ] || stop "usage: <TOP> <M> <mode> <table spec> <stager sha256> <job sha256>"
[[ $M =~ ^[0-9a-f]{40}$ ]] || stop "M is not 40 hex"
case "$MODE" in
  submit) GROUPS_ARG=s0,a3; TN=stage
          [ "$TOP" = /pscratch/sd/j/josephrb/ensemble-stage0fetch-20261212 ] || stop "TOP is not this package's" ;;
  submit2) GROUPS_ARG=rb,rpd; TN=stage2
           [ "$TOP" = /pscratch/sd/j/josephrb/ensemble-stage0fetch2r-20261213 ] || stop "TOP is not this package's run-2 TOP" ;;
  submit3) GROUPS_ARG=g5; TN=stage3
           [ "$TOP" = /pscratch/sd/j/josephrb/ensemble-stage0fetch3-20261213 ] || stop "TOP is not this package's run-3 TOP" ;;
  submit3h) GROUPS_ARG=g5h; TN=stage3h
            [ "$TOP" = /pscratch/sd/j/josephrb/ensemble-stage0fetch3h-20261213 ] || stop "TOP is not this package's run-3h TOP" ;;
  submit4) GROUPS_ARG=e5b,elat; TN=stage4
           [ "$TOP" = /pscratch/sd/j/josephrb/ensemble-stage0fetch4-20261221 ] || stop "TOP is not this package's run-4 TOP" ;;
  *) stop "mode must be submit, submit2, submit3, submit3h or submit4" ;;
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
