#!/bin/bash
# FDBIAS Amendment A pricing: the read-only BALANCE READ's local connect (iris rows m3246 and m3246_g only).
# Usage: connect-balance.sh <sha256 of balance-remote.sh named in the director's GO> <new output dir>
# One read-only ssh session to Perlmutter (it writes nothing there). It refuses, contacting nothing, unless:
#   - the sha256 given equals balance-remote.sh's own, and both equal BOUND below;
#   - the output directory does not exist yet (it is created here, so no earlier run is overwritten).
# It reads no credential file; ssh authenticates as configured. No ControlMaster is used or closed.
# The bytes sent are the saved copy remote-command.txt, re-hashed against BOUND just before ssh (one read is what runs).
# The remote shell is `env -u BASH_ENV bash --norc --noprofile -s`: no rc or BASH_ENV file of the inner bash runs.
set -eu
BOUND=5dfcedbb0e623d73cc7ee4a33006be5bf05a587fa920cb626a2eec7944ca137b
HERE=$(cd "$(dirname "$0")" && pwd)
REMOTE="$HERE/balance-remote.sh"

[ $# -eq 2 ] || { echo "usage: $0 <go-sha256> <new-out-dir>" >&2; exit 2; }
GO=$1; OUT=$2
HAVE=$(shasum -a 256 "$REMOTE" | cut -d' ' -f1)
[ "$GO" = "$HAVE" ] || { echo "REFUSED: GO sha $GO != balance-remote.sh $HAVE" >&2; exit 3; }
[ "$BOUND" = "$HAVE" ] || { echo "REFUSED: BOUND $BOUND != balance-remote.sh $HAVE" >&2; exit 3; }
[ ! -e "$OUT" ] || { echo "REFUSED: $OUT exists" >&2; exit 3; }
mkdir -p "$OUT"

cp -p "$REMOTE" "$OUT/remote-command.txt"
SENT=$(shasum -a 256 "$OUT/remote-command.txt" | cut -d' ' -f1)
[ "$SENT" = "$BOUND" ] || { echo "REFUSED: the saved copy $SENT != BOUND" >&2; exit 3; }
echo "local-utc-start $(date -u +%FT%TZ) remote-sha256 $HAVE" > "$OUT/connect.log"
# Local wall (the director's design after the 2026-12-02 hang): ssh keepalives, and a watchdog that sends TERM to the
# ssh after WALL seconds. BALANCE_CONNECT_WALL may only SHORTEN it (harness).
WALL=120
if [ -n "${BALANCE_CONNECT_WALL:-}" ]; then
  [[ $BALANCE_CONNECT_WALL =~ ^[0-9]+$ ]] && [ "$BALANCE_CONNECT_WALL" -ge 1 ] && [ "$BALANCE_CONNECT_WALL" -lt "$WALL" ] && WALL=$BALANCE_CONNECT_WALL
fi
echo "local-wall ${WALL}s" >> "$OUT/connect.log"
set +e
ssh -o ControlPath=none -o BatchMode=yes -o ConnectTimeout=30 -o ServerAliveInterval=10 -o ServerAliveCountMax=3 \
  saul.nersc.gov 'env -u BASH_ENV bash --norc --noprofile -s' \
  < "$OUT/remote-command.txt" > "$OUT/listing.out" 2> "$OUT/listing.err" &
SPID=$!
( i=0
  while kill -0 "$SPID" 2>/dev/null; do
    if [ "$i" -ge "$WALL" ]; then
      kill -TERM "$SPID" 2>/dev/null && echo "local-wall-kill $(date -u +%FT%TZ) after ${WALL}s" >> "$OUT/connect.log"
      break
    fi
    sleep 1; i=$((i + 1))
  done ) &
WPID=$!
wait "$SPID"; RC=$?
wait "$WPID" 2>/dev/null
set -e
echo "$RC" > "$OUT/ssh-rc.txt"
echo "local-utc-end $(date -u +%FT%TZ) ssh-rc $RC" >> "$OUT/connect.log"
(cd "$OUT" && shasum -a 256 remote-command.txt listing.out listing.err ssh-rc.txt connect.log > SHA256SUMS)
echo "BALANCE-EXIT ssh-rc=$RC out=$OUT"
exit "$RC"
