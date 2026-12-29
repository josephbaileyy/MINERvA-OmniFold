#!/bin/bash
# The rounding test for networks: the read-only fetch. connect_nr.sh sends it on stdin as `bash -s <job id>`.
# It takes the job's log folder (exit codes, times, memory, whether the controls passed) and its two Slurm files. The products
# stay at NERSC until all runs are done; nothing here names them.
{
set -u
JOB=${1:-}
exec < /dev/null
# --- environment-bound constants (the test rewrites only this block)
REMOTE_BASE=/pscratch/sd/j/josephrb
# --- end of the block
WORK_FOLDER=netround-20261227-work
STAGE_FOLDER=netround-20261227-stage-1
stop() { local rc=$1; shift; echo "STOP: $*" >&2; exit "$rc"; }
echo "netround fetch: job=$JOB start=$(date -u +%FT%TZ)" >&2
[[ $JOB =~ ^[1-9][0-9]{0,11}$ ]] || stop 2 "the job id is not a number"
[ -z "${SLURM_JOB_ID-}" ] || stop 3 "inside a job"
cd "$REMOTE_BASE" || stop 3 "no $REMOTE_BASE"
echo "== sacct" >&2
s=$(sacct -j "$JOB" -X -n -P -o JobID,JobName,State,ExitCode,Start,End,ElapsedRaw,NNodes) || stop 3 "sacct"
printf '%s\n' "$s" >&2
[ "$(printf '%s\n' "$s" | awk 'END { print NR }')" = 1 ] || stop 3 "sacct shows not exactly one record for $JOB"
IFS='|' read -r jid jn state _ <<< "$s"
[ "$jid" = "$JOB" ] && [[ $jn =~ ^netround_first$ ]] || stop 3 "job $JOB is [$jid $jn], not a job of this test"
case "$state" in PENDING|RUNNING|REQUEUED|RESIZING|SUSPENDED|CONFIGURING|COMPLETING|"") stop 3 "job $JOB has not ended ($state)" ;; esac
f=()
for p in "$WORK_FOLDER"/log-*-"$JOB"/* "$STAGE_FOLDER/slurm-$JOB.out" "$STAGE_FOLDER/slurm-$JOB.err"; do
  [ -f "$p" ] && [ ! -L "$p" ] && f+=("$p")
done
[ "${#f[@]}" -gt 0 ] || stop 3 "none of the fixed list's files exists"
echo "== fetch ${#f[@]} files" >&2
printf '%s\n' "${f[@]}" >&2
tar -cf - "${f[@]}"
echo "tar_rc=$?" >&2
exit
}
