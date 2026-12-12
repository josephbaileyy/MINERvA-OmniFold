#!/bin/bash
# The stage0fetch send step (saul), sent on stdin by connect_tapestage.sh as `bash -s send` in fetch mode, after the
# fetch step. Read-only. Its stdout is ONE pax tar stream and nothing else: RECEIPT.json, SHA256SUMS and exactly the
# staged files SHA256SUMS lists (no directory entries, no .REFUSED set-asides) under TOP, which the laptop's pinned
# receiver (recv_stage0.py) reads. Every message goes to stderr. It sends only after the stager's RECEIPT.json has
# exactly one "verdict" key, at the top level, PASS or PARTIAL. TAR_OPTIONS is cleared (GNU tar would read it).
# Not under set -u.
[ "$1" = send ] && [ "$#" -eq 1 ] || { echo "STOP usage: send" >&2; exit 2; }
unset TAR_OPTIONS
TOP=/pscratch/sd/j/josephrb/ensemble-stage0fetch-20261212
[ -d "$TOP" ] && [ ! -L "$TOP" ] || { echo "STOP no $TOP" >&2; exit 2; }
for f in RECEIPT.json SHA256SUMS s0 a3; do
  [ -e "$TOP/$f" ] && [ ! -L "$TOP/$f" ] || { echo "STOP $TOP/$f is missing or a link" >&2; exit 2; }
done
nv=$(grep -c -F '"verdict"' "$TOP/RECEIPT.json"); rc=$?
[ "$rc" -eq 0 ] && [ "$nv" = 1 ] || { echo "STOP the receipt has $nv \"verdict\" lines, not 1 (grep rc $rc)" >&2; exit 2; }
grep -q -x -E ' "verdict": "(PASS|PARTIAL)",?' "$TOP/RECEIPT.json" || { echo "STOP the receipt is not PASS or PARTIAL" >&2; exit 2; }
cd "$TOP" || { echo "STOP cd $TOP" >&2; exit 2; }
PTOP=$(pwd -P) || { echo "STOP pwd" >&2; exit 2; }
[ -s SHA256SUMS ] || { echo "STOP SHA256SUMS is empty" >&2; exit 2; }
grep -q -v -x -E '[0-9a-f]{64}  (s0|a3)/[A-Za-z0-9_+-][A-Za-z0-9_.+-]*(/[A-Za-z0-9_+-][A-Za-z0-9_.+-]*)*' SHA256SUMS; rc=$?
[ "$rc" -eq 1 ] || { echo "STOP SHA256SUMS has a malformed row (grep rc $rc)" >&2; exit 2; }
list=$(cut -c67- SHA256SUMS) || { echo "STOP cut" >&2; exit 2; }
files=()
while IFS= read -r f; do
  [ -f "$f" ] && [ ! -L "$f" ] || { echo "STOP $f is not a regular file, or is a link" >&2; exit 2; }
  [ "$(cd "${f%/*}" && pwd -P)" = "$PTOP/${f%/*}" ] || { echo "STOP a link on the path of $f" >&2; exit 2; }
  files+=("$f")
done <<< "$list"
echo "host=$(hostname) send start=$(date -u +%FT%TZ) files=${#files[@]}" >&2
tar -cf - --format=pax RECEIPT.json SHA256SUMS "${files[@]}"
rc=$?
echo "send end=$(date -u +%FT%TZ) tar rc=$rc" >&2
exit $rc
