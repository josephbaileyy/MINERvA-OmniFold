#!/bin/bash
# The stage0fetch send step (saul), sent on stdin by connect_tapestage.sh as `bash -s send` in fetch mode, after the
# fetch step. Read-only. Its stdout is ONE pax tar stream and nothing else: RECEIPT.json, SHA256SUMS and the staged
# s0/ and a3/ trees under TOP, which the laptop's pinned receiver (recv_stage0.py) reads. Every message goes to stderr.
# It sends only after the stager's RECEIPT.json says PASS or PARTIAL. Not under set -u.
[ "$1" = send ] && [ "$#" -eq 1 ] || { echo "STOP usage: send" >&2; exit 2; }
TOP=/pscratch/sd/j/josephrb/ensemble-stage0fetch-20261212
[ -d "$TOP" ] && [ ! -L "$TOP" ] || { echo "STOP no $TOP" >&2; exit 2; }
for f in RECEIPT.json SHA256SUMS s0 a3; do
  [ -e "$TOP/$f" ] && [ ! -L "$TOP/$f" ] || { echo "STOP $TOP/$f is missing or a link" >&2; exit 2; }
done
grep -q -x -E ' "verdict": "(PASS|PARTIAL)",?' "$TOP/RECEIPT.json" || { echo "STOP the receipt is not PASS or PARTIAL" >&2; exit 2; }
cd "$TOP" || { echo "STOP cd $TOP" >&2; exit 2; }
echo "host=$(hostname) send start=$(date -u +%FT%TZ)" >&2
tar -cf - --format=pax RECEIPT.json SHA256SUMS s0 a3
rc=$?
echo "send end=$(date -u +%FT%TZ) tar rc=$rc" >&2
exit $rc
