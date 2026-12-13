#!/bin/bash
set -u
D=$HOME/cov2d-ops/scratchpad-20261213/s0fetch2-submit-window
TS=$(date -u +%Y%m%dT%H%M%SZ)
TOKEN=ACK-COV2D-S0FETCH2SUBMIT-$TS
OUT=$D/guard-$TS.txt
[ -e "$OUT" ] && { echo "OUT exists"; exit 9; }
echo "$TOKEN" > "$D/token.txt"
FENCE=$HOME/cov2d-ops/scratchpad-20261213/live-fence-stage0fetch2/fence-out-live-2b54c033-20261213T050907Z.txt
[ "$(tail -1 "$FENCE")" = "RESULT: CLEAR" ] || { echo "fence not CLEAR"; exit 8; }
"$HOME/cov2d-ops/rev11-installed/cov2d-window-guard.sh" "$TOKEN" fs4-readout "$OUT" 2026-12-13T16:00:00Z 'cpu=0.05 gpu=0 pscratch=6 cfs=0' "$FENCE" enss0_fetch > "$D/wrapper-$TS.log" 2>&1
echo "TOKEN=$TOKEN rc=$?"; tail -5 "$D/wrapper-$TS.log"
