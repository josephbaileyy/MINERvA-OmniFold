#!/bin/bash
# C1's trial on real data (G5): the read-only fetch. connect_c1g5.sh sends it on stdin as `bash -s <job id>`.
# It takes <work>/out only (exit codes, times, memory, sums, the report) and the job's own two Slurm files. It never
# names <work>/closed, which holds the products, the edges and the rows' logs; the launcher refuses any other file.
{
set -u
JOB=${1:-}
exec < /dev/null
# --- environment-bound constants (the test rewrites only this block)
REMOTE_BASE=/pscratch/sd/j/josephrb
# --- end of the block
WORK_FOLDER=c1g5-20261224-work
STAGE_FOLDER=c1g5-20261224-stage-1
stop() { local rc=$1; shift; echo "STOP: $*" >&2; exit "$rc"; }
echo "c1g5 fetch: job=$JOB start=$(date -u +%FT%TZ)" >&2
[[ $JOB =~ ^[1-9][0-9]{0,11}$ ]] || stop 2 "the job id is not a number"
[ -z "${SLURM_JOB_ID-}" ] || stop 3 "inside a job"
cd "$REMOTE_BASE" || stop 3 "no $REMOTE_BASE"
echo "== sacct" >&2
s=$(sacct -j "$JOB" -X -n -P -o JobID,JobName,State,ExitCode,Start,End,ElapsedRaw,NNodes) || stop 3 "sacct"
printf '%s\n' "$s" >&2
[ "$(printf '%s\n' "$s" | awk 'END { print NR }')" = 1 ] || stop 3 "sacct shows not exactly one record for $JOB"
IFS='|' read -r jid jn state _ <<< "$s"
[ "$jid" = "$JOB" ] && [[ $jn =~ ^c1g5_(edges|count|base|rest|read)$ ]] || stop 3 "job $JOB is [$jid $jn], not one of C1's G5 jobs"
case "$state" in PENDING|RUNNING|REQUEUED|RESIZING|SUSPENDED|CONFIGURING|COMPLETING|"") stop 3 "job $JOB has not ended ($state)" ;; esac
f=()
for p in "$WORK_FOLDER"/out/*/* "$STAGE_FOLDER/slurm-$JOB.out" "$STAGE_FOLDER/slurm-$JOB.err"; do
  [ -f "$p" ] && [ ! -L "$p" ] && f+=("$p")
done
[ "${#f[@]}" -gt 0 ] || stop 3 "none of the fixed list's files exists"
echo "== fetch ${#f[@]} files" >&2
printf '%s\n' "${f[@]}" >&2
tar -cf - "${f[@]}"
echo "tar_rc=$?" >&2
exit
}
