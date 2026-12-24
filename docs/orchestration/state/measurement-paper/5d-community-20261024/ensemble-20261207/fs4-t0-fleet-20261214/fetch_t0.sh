#!/bin/bash
# The fs4 T0 rerun's fetch (fs4-t0-fleet-20261214): connect_fs4_t0.sh sends it as its verified snapshot on stdin,
# `bash -s smoke|full <job id>` on a NERSC login node. It reads only: sacct, a listing, and a tar of a fixed list of
# regular files on stdout; no compute, no write on the cluster. The form of the 12-10 fetches (receipts/fetch-62955291/
# command.txt for the smoke, FETCH-PLAN-full.txt for the full run), rebuilt (their drivers' bytes were laptop-only and
# lost) at the new root, with the job's name and end checked first: everything but the tar goes to stderr, and the last
# stderr line is tar_rc=<rc>. The launcher's pass check: exactly one tar_rc= line, tar_rc=0, and the "== fetch N files"
# count equal to the tar's member count.
# KI-117 detection (DIR-RULING-T0-FULL-CODE-1219): T0 runs at step-A's M, whose s5n_pseudo.py writes a
# `<product>.partial-<pid>.npz` temp that a stage-2 `*.npz` glob (and the job's own runs/*.npz SHA256SUMS) would count.
# Before the tar, every `*.partial-*` under OUT (all T0 writes are under OUT, both modes) is counted; any one STOPs
# (exit 4) with its paths, and nothing is tarred. A find that fails also STOPs.
# The whole body is one { ...; exit; } group: bash reads it all from stdin before running any of it, so a child that
# reads stdin cannot eat the rest of the script (bash -s), and every child's stdin is /dev/null.
{
set -u
KIND=${1:-}; JOB=${2:-}
exec < /dev/null
# --- environment-bound constants (the test rewrites only this block)
OUT=/pscratch/sd/j/josephrb/fs4-20261210b
# --- end of the block
stop() { local rc=$1; shift; echo "STOP: $*" >&2; exit "$rc"; }
echo "fs4-t0 fetch: kind=$KIND job=$JOB host=$(hostname) start=$(date -u +%FT%TZ)" >&2
case "$KIND" in smoke|full) ;; *) stop 2 "the kind must be smoke or full" ;; esac
[[ $JOB =~ ^[1-9][0-9]{0,11}$ ]] || stop 2 "the job id is not a number"
[ -z "${SLURM_JOB_ID-}" ] || stop 3 "inside a job"
cd "$OUT" || stop 3 "no $OUT"
echo "== sacct" >&2
s=$(sacct -j "$JOB" -X -n -P -o JobID,JobName,State,ExitCode,Start,End,ElapsedRaw,NNodes) || stop 3 "sacct"
printf '%s\n' "$s" >&2
[ "$(printf '%s\n' "$s" | awk 'END { print NR }')" = 1 ] || stop 3 "sacct shows not exactly one record for $JOB"
IFS='|' read -r jid jn state _ <<< "$s"
[ "$jid" = "$JOB" ] && [ "$jn" = "fs4_t0_$KIND" ] || stop 3 "job $JOB is [$jid $jn], not fs4_t0_$KIND"
case "$state" in PENDING|RUNNING|REQUEUED|RESIZING|SUSPENDED|CONFIGURING|COMPLETING|"") stop 3 "job $JOB has not ended ($state)" ;; esac
L=log-$KIND
echo "== listing" >&2
ls -laR "$L" read >&2
ls -la "$OUT"/*.out >&2
echo "== partial files" >&2
pl=$(find "$OUT" -name '*.partial-*') || stop 3 "find over $OUT failed"
np=$(printf '%s' "$pl" | awk 'NF { n++ } END { print n + 0 }')
echo "partial files under $OUT: $np" >&2
[ "$np" = 0 ] || { printf '%s\n' "$pl" | head -n 20 >&2; stop 4 "$np *.partial-* file(s) under $OUT (KI-117: a stage-2 *.npz glob may count one twice)"; }
f=()
extra=()
[ "$KIND" = smoke ] && extra=("$L/truth-control.json" "$L/truth-control.fs4.json" "$L/truth-control.log")
for p in "$L/DONE" "$L/STOP" "$L/FAILED" "$L/READOUT" "$L/SHA256SUMS" "$L/env.log" "$L/readout.log" ${extra[@]+"${extra[@]}"} \
         "$L"/node-*/STOP "$L"/node-*/*.start "$L"/node-*/*.end "read/fs4-manifest-$KIND.json" "read/fs4-readout-$KIND.json" \
         "fs4_t0_${KIND}_$JOB.out"; do
  [ -f "$p" ] && [ ! -L "$p" ] && f+=("$p")
done
[ "${#f[@]}" -gt 0 ] || stop 3 "none of the fixed list's files exists"
echo "== fetch ${#f[@]} files" >&2
printf '%s\n' "${f[@]}" >&2
tar -cf - "${f[@]}"
echo "tar_rc=$?" >&2
exit
}
