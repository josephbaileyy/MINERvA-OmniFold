#!/bin/bash
# Test C6a, first look at neutrons and the ECAL (c6a-20261226): copies the event file and its receipt home, read-only. Sent on stdin as
#   bash -s results <PW name> <sha256 of products.sha256, from the log step>
# All or nothing: the job must be COMPLETED with exit code 0; the list must be the pinned one and name exactly these two files; both must be plain files at
# their listed sums, together at most 5 GB (more needs the director's word first). Only then does it write one tar to stdout. The log goes to stderr: sums, sizes, names.
# Nothing is written, submitted, changed or deleted at NERSC. Exit 0: the whole tar was written; 3: a check failed, or tar did; 2: usage.
set -o pipefail
P=/pscratch/sd/j/josephrb
LIMIT=5000000000
say() { echo "$@" >&2; }
stop() { say "COPY-ERROR $*"; say "STOP nothing sent"; exit 3; }
H='^[0-9a-f]{64}$'
[ "$#" -eq 3 ] && [ "$1" = results ] && [[ $2 =~ ^c6a-[0-9]{8}T[0-9]{6}Z$ && $3 =~ $H ]] || { say "STOP usage: results <PW name> <sha256>"; exit 2; }
R=$P/$2
say "host=$(hostname) start=$(date -u +%FT%TZ) PW=$R"
for d in "$R" "$R/out"; do [ -d "$d" ] && [ ! -L "$d" ] || stop "$d: not a folder"; done
id=$(cat "$R/job.jobid") && [[ $id =~ ^[0-9]+$ ]] || stop "no job id"
st=$(sacct -X -n -P -j "$id" -o State,ExitCode) || stop "sacct failed"
[ "$st" = "COMPLETED|0:0" ] || stop "the job's state is [$st]"
l=$R/products.sha256; [ -f "$l" ] && [ ! -L "$l" ] || stop "no products.sha256"
s=$(sha256sum < "$l") && [ "${s%% *}" = "$3" ] || stop "products.sha256 isn't the pinned list"
[ "$(cut -c65- "$l")" = "  c6a-columns.npz
  c6a-receipt.json" ] || stop "products.sha256 doesn't name exactly the two files"
SUM=0
while read -r want f; do
  p=$R/out/$f; [ -f "$p" ] && [ ! -L "$p" ] || stop "$f: not a plain file"
  n=$(stat -c %s -- "$p") || stop "$f: cannot stat"
  SUM=$((SUM + n)); [ "$SUM" -le "$LIMIT" ] || stop "over $LIMIT bytes: ask the director first"
  s=$(sha256sum < "$p") && [ "${s%% *}" = "$want" ] || stop "$f: another sha256 than the job listed"
  say "OK $want $n $f"
done < "$l"
tar --create --file=- --format=ustar --no-recursion -C "$R/out" c6a-columns.npz c6a-receipt.json || { say "COPY-ERROR tar"; exit 3; }
say "end=$(date -u +%FT%TZ) files=2 rc=0"
exit 0
