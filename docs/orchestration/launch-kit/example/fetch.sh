#!/bin/bash
# Example fetch script for launch-kit tests.
{
set -u
JOB=${1:-}
exec < /dev/null
# --- environment-bound constants (the test rewrites only this block)
REMOTE_BASE=/pscratch/sd/e/example_user
# --- end of the block
WORK_FOLDER=example-work
STAGE_FOLDER=example-stage
JOB_NAME=ex_proton
stop() { local rc=$1; shift; echo "STOP: $*" >&2; exit "$rc"; }
echo "example fetch: job=$JOB start=$(date -u +%FT%TZ)" >&2
[[ $JOB =~ ^[1-9][0-9]{0,11}$ ]] || stop 2 "the job id is not a number"
[ -z "${SLURM_JOB_ID-}" ] || stop 3 "inside a job"
cd "$REMOTE_BASE" || stop 3 "no $REMOTE_BASE"
echo "== sacct" >&2
s=$(sacct -j "$JOB" -X -n -P -o JobID,JobName,State,ExitCode,Start,End,ElapsedRaw,NNodes) || stop 3 "sacct"
printf '%s\n' "$s" >&2
[ "$(printf '%s\n' "$s" | awk 'END { print NR }')" = 1 ] || stop 3 "sacct shows not exactly one record for $JOB"
IFS='|' read -r jid jn state _ <<< "$s"
[ "$jid" = "$JOB" ] && [ "$jn" = "$JOB_NAME" ] || stop 3 "job $JOB is [$jid $jn], not $JOB_NAME"
case "$state" in PENDING|RUNNING|REQUEUED|RESIZING|SUSPENDED|CONFIGURING|COMPLETING|"") stop 3 "job $JOB has not ended ($state)" ;; esac
f=()
for p in "$WORK_FOLDER/status.json" "$WORK_FOLDER/result.txt" "$WORK_FOLDER"/logs/* \
         "$STAGE_FOLDER/slurm-$JOB.out" "$STAGE_FOLDER/slurm-$JOB.err"; do
  [ -f "$p" ] && [ ! -L "$p" ] && f+=("$p")
done
[ "${#f[@]}" -gt 0 ] || stop 3 "none of the fixed list's files exists"
echo "== fetch ${#f[@]} files" >&2
printf '%s\n' "${f[@]}" >&2
tar -cf - "${f[@]}"
echo "tar_rc=$?" >&2
exit
}
