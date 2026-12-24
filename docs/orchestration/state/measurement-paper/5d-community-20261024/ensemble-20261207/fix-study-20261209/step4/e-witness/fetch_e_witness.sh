#!/bin/bash
# E, the node-class witness: its fetch (tier3-design, 2026-12-15; README.md). connect_e_witness.sh sends it as its
# verified snapshot on stdin, `bash -s <job id>` on a NERSC login node. Adapted from fs4-t0-fleet-20261214's fetch_t0.sh.
# It reads only: sacct, a listing, and a tar of a fixed list of regular files on stdout; no compute, no write on the
# cluster. The job's name and end are checked first. Everything but the tar goes to stderr, and the last stderr line is
# tar_rc=<rc>. The launcher's pass check: exactly one tar_rc= line, tar_rc=0, and the "== fetch N files" count equal to
# the tar's member count. The witness products themselves are not fetched: compare.json holds their digests.
# The whole body is one { ...; exit; } group: bash reads it all from stdin before running any of it, so a child that
# reads stdin cannot eat the rest of the script (bash -s), and every child's stdin is /dev/null.
{
set -u
JOB=${1:-}
exec < /dev/null
# --- environment-bound constants (the test rewrites only this block)
BASE=/pscratch/sd/j/josephrb
# --- end of the block
W=e-witness-20261218
STG=e-witness-20261218-stage
stop() { local rc=$1; shift; echo "STOP: $*" >&2; exit "$rc"; }
echo "e-witness fetch: job=$JOB host=$(hostname) start=$(date -u +%FT%TZ)" >&2
[[ $JOB =~ ^[1-9][0-9]{0,11}$ ]] || stop 2 "the job id is not a number"
[ -z "${SLURM_JOB_ID-}" ] || stop 3 "inside a job"
cd "$BASE" || stop 3 "no $BASE"
echo "== sacct" >&2
s=$(sacct -j "$JOB" -X -n -P -o JobID,JobName,State,ExitCode,Start,End,ElapsedRaw,NNodes) || stop 3 "sacct"
printf '%s\n' "$s" >&2
[ "$(printf '%s\n' "$s" | awk 'END { print NR }')" = 1 ] || stop 3 "sacct shows not exactly one record for $JOB"
IFS='|' read -r jid jn state _ <<< "$s"
[ "$jid" = "$JOB" ] && [ "$jn" = ew_witness ] || stop 3 "job $JOB is [$jid $jn], not ew_witness"
case "$state" in PENDING|RUNNING|REQUEUED|RESIZING|SUSPENDED|CONFIGURING|COMPLETING|"") stop 3 "job $JOB has not ended ($state)" ;; esac
echo "== listing" >&2
ls -laR "$W" "$STG" >&2
f=()
for p in "$W/status.json" "$W/pre.json" "$W/compare.json" "$W/node.txt" "$W/SHA256SUMS" "$W"/logs/* "$W"/argv/* \
         "$STG/slurm-$JOB.out" "$STG/slurm-$JOB.err"; do
  [ -f "$p" ] && [ ! -L "$p" ] && f+=("$p")
done
[ "${#f[@]}" -gt 0 ] || stop 3 "none of the fixed list's files exists"
echo "== fetch ${#f[@]} files" >&2
printf '%s\n' "${f[@]}" >&2
tar -cf - "${f[@]}"
echo "tar_rc=$?" >&2
exit
}
