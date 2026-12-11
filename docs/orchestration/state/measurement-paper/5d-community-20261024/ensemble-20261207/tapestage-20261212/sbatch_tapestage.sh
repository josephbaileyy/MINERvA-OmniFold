#!/bin/bash
# The tape-stage job script: ONE xfer job (-q xfer, one task, no srun), submitted held by login_tapestage.sh and
# released after its record is read back.
#   sbatch ... sbatch_tapestage.sh <TOP> <M> <submit|submit-central> <table spec>
# It checks the deploy (the clone at M under <TOP>/work, clean, the bound blobs), then runs stage_tape.py, which streams
# each requested tar (its pscratch copy if one of the exact size exists, else `hsi get -`) and stages the pinned members
# under <TOP>. HPSS is only read. Writes only under <TOP>. Not under set -u (as the house job scripts).
TOP=$1; M=$2; MODE=$3; TS=$4
WK=$TOP/work; W=$WK/deploy/wrapper
HC=docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/tapestage-20261212
PY=/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3
stop() { echo "STOP $*"; echo "end=$(date -u +%FT%TZ)"; exit 2; }
echo "host=$(hostname) job=$SLURM_JOB_ID mode=$MODE start=$(date -u +%FT%TZ)"
[ "$#" -eq 4 ] || stop "usage: <TOP> <M> <mode> <table spec>"
[ "$TOP" = /pscratch/sd/j/josephrb/ensemble-tapestage-20261212 ] || stop "TOP is not this package's"
[[ $M =~ ^[0-9a-f]{40}$ ]] || stop "M is not 40 hex"
case "$MODE" in
  submit) GROUPS_ARG=cstat,cresp ;;
  submit-central) GROUPS_ARG=cstat,cresp,central ;;
  *) stop "mode must be submit or submit-central" ;;
esac
[[ $TS == "$HC/tables/stage.json:"* && ${TS##*:} =~ ^[0-9a-f]{64}$ ]] || stop "$TS is not $HC/tables/stage.json:<sha256>"
for f in "$TOP" "$WK" "$WK/deploy" "$W" "$W/.git" "$WK/bound.sha256"; do
  [ ! -L "$f" ] || stop "$f is a link"
done
bgit() { ( for v in $(compgen -e GIT_); do unset "$v"; done
  HOME=/nonexistent-ensemble-git-home XDG_CONFIG_HOME=/nonexistent-ensemble-git-home GIT_CONFIG_NOSYSTEM=1 \
    GIT_CONFIG_GLOBAL=/dev/null git "$@" ); }
h=$(bgit -C "$W" rev-parse HEAD) || stop "git rev-parse"; st=$(bgit -C "$W" status --porcelain) || stop "git status"
echo "wrapper head=$h porcelain=[$st]"
[ "$h" = "$M" ] && [ -z "$st" ] || stop "the wrapper is not clean at M"
(cd "$W" && sha256sum -c --quiet "$WK/bound.sha256") || stop "bound blobs differ"
[ "$(cd "$W" && sha256sum "${TS%:*}" | cut -d' ' -f1)" = "${TS##*:}" ] || stop "${TS%:*} is not ${TS##*:}"
HSI=$(command -v hsi) || stop "no hsi on this node"
[[ $HSI == /* ]] || stop "hsi resolves to [$HSI], not an absolute path"
echo "hsi=$HSI"
if [ -n "${PYTHONPATH+x}" ]; then printf 'PYTHONPATH removed in the job: [%s]\n' "$PYTHONPATH"
else echo "PYTHONPATH removed in the job: none"; fi
unset PYTHONPATH
"$PY" -I -B "$W/$HC/stage_tape.py" --table "$W/$TS" --groups "$GROUPS_ARG" --dest-top "$TOP" --hsi "$HSI"
rc=$?
echo "stage_tape rc=$rc end=$(date -u +%FT%TZ)"
exit $rc
