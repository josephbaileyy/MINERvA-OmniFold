#!/bin/bash
# Sends the 139.57 MeV event file home, read-only: sent on stdin by connect_events139.sh as `bash -s events139`.
# One fixed path. It must be a regular file, no link, of at most 6 GB (6,000,000,000 bytes), at the sha256 below. Only then are its bytes written to
# stdout, as they are and without a tar. Otherwise stdout stays empty. The log goes to stderr and shows no content.
# It writes, submits, changes and deletes nothing on NERSC. Every read is O_NOATIME (dd), so the access time stays as it was.
# Exit 0: the whole file was written; 3: a check failed, or the last read did; 2: usage.
set -o pipefail
F=/pscratch/sd/j/josephrb/eav139-b1-run2/out/of_inputs_5d_v2.npz
SHA=3fcf34c28da5c79ed174a87b2e4342a37d448c64721712c09333402e7685aa0f
MAX=6000000000
say() { echo "$@" >&2; }
stop() { say "STOP $*; end=$(date -u +%FT%TZ) rc=3"; exit 3; }
[ "$#" -eq 1 ] && [ "$1" = events139 ] || { say "STOP usage"; exit 2; }
say "host=$(hostname) start=$(date -u +%FT%TZ) set=$1"
[ -f "$F" ] && [ ! -L "$F" ] || stop "not a regular file; nothing sent"
n=$(stat -c %s -- "$F") && [[ $n =~ ^[0-9]+$ ]] || stop "cannot stat; nothing sent"
say "SIZE $n"
[ "$n" -le "$MAX" ] || stop "over $MAX bytes; nothing sent"
s=$(dd if="$F" iflag=noatime bs=4M status=none | sha256sum) || stop "cannot read; nothing sent"
[ "${s%% *}" = "$SHA" ] || stop "sha256 ${s%% *}, not $SHA; nothing sent"
say "OK $SHA"
dd if="$F" iflag=noatime bs=4M status=none || stop "the file was not sent whole"
say "end=$(date -u +%FT%TZ) rc=0"
exit 0
