#!/bin/bash
# zero-reserve '-' window -> one ssh of remote_xferprobe.sh -> release only on ssh rc 0
set -u
D=$HOME/cov2d-ops/scratchpad-20261213/xferprobe
I=$HOME/cov2d-ops/rev11-installed
TS=$(date -u +%Y%m%dT%H%M%SZ); TOKEN=ACK-COV2D-XFERPROBE-$TS
FENCE=$HOME/cov2d-ops/scratchpad-20261210/fence-pfbs/fence-out-pfbs-2741a8b0.txt
OUT=$D/probe-$TS.txt; [ -e "$OUT" ] && exit 9
"$I/cov2d-window-guard.sh" "$TOKEN" cov2d-status "$D/guard-$TS.txt" 2026-12-13T16:00:00Z 'cpu=0 gpu=0 pscratch=0 cfs=0' "$FENCE" - > "$D/wrapper-$TS.log" 2>&1
g=$?; echo "guard rc=$g token=$TOKEN"; tail -1 "$D/wrapper-$TS.log"; [ $g -eq 0 ] || exit 3
echo "local start $(date -u +%FT%TZ)" > "$OUT"
/usr/bin/ssh -o ControlPath=none -o BatchMode=yes -o ConnectTimeout=20 -o ServerAliveInterval=10 -o ServerAliveCountMax=3 saul.nersc.gov bash -s < "$D/remote_xferprobe.sh" >> "$OUT" 2>&1
s=$?; echo "ssh rc $s; local end $(date -u +%FT%TZ)" >> "$OUT"; cat "$OUT"
if [ $s -eq 0 ]; then "$I/cov2d-window-release.sh" "$TOKEN" > "$D/release-$TS.log" 2>&1; echo "release rc=$?"; tail -1 "$D/release-$TS.log"; else echo "SSH FAILED: window LEFT HELD: $TOKEN"; fi
