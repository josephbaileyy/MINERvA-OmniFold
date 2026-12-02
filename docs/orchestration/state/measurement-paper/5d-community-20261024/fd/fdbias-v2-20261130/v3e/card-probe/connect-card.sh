#!/bin/bash
# FDBIAS V3-early, Amendment V3E plan step 2: the G18_02b CARD PROBE's local connect (configuration only; the seal G-V3E-2).
# Usage: connect-card.sh <sha256 of card-remote.sh named in the director's GO> <new output dir>
# One ssh session to Perlmutter (its only write is the sealed $SEAL/card-probe/). It refuses, contacting nothing, unless:
#   - the sha256 given equals card-remote.sh's own, and both equal BOUND below;
#   - the output directory does not exist yet (it is created here, so no earlier run is overwritten).
# It reads no credential file; ssh authenticates as configured. No ControlMaster is used or closed.
# The bytes sent are the saved copy remote-command.txt, re-hashed against BOUND just before ssh (one read is what runs).
# The remote shell is `env -u FDBIAS_V3E_TEST_ROOT -u BASH_ENV bash --norc --noprofile -s`: no rc or BASH_ENV file of the inner bash runs, and
# the harness-only test root cannot move the probe off its fenced paths.
set -eu
BOUND=eedd2b0beb6b8935574d507a2d7750569cf4ae20eefff7366d62ab91b8ca77c9
HERE=$(cd "$(dirname "$0")" && pwd)
REMOTE="$HERE/card-remote.sh"

[ $# -eq 2 ] || { echo "usage: $0 <go-sha256> <new-out-dir>" >&2; exit 2; }
GO=$1; OUT=$2
HAVE=$(shasum -a 256 "$REMOTE" | cut -d' ' -f1)
[ "$GO" = "$HAVE" ] || { echo "REFUSED: GO sha $GO != card-remote.sh $HAVE" >&2; exit 3; }
[ "$BOUND" = "$HAVE" ] || { echo "REFUSED: BOUND $BOUND != card-remote.sh $HAVE" >&2; exit 3; }
[ ! -e "$OUT" ] || { echo "REFUSED: $OUT exists" >&2; exit 3; }
mkdir -p "$OUT"

cp -p "$REMOTE" "$OUT/remote-command.txt"
SENT=$(shasum -a 256 "$OUT/remote-command.txt" | cut -d' ' -f1)
[ "$SENT" = "$BOUND" ] || { echo "REFUSED: the saved copy $SENT != BOUND" >&2; exit 3; }
echo "local-utc-start $(date -u +%FT%TZ) remote-sha256 $HAVE" > "$OUT/connect.log"
# Local wall (the director, after the 2026-12-02 hang): ssh keepalives, and a watchdog that sends TERM to the ssh after
# WALL seconds, so a remote hang cannot hold the ack or the session. CARD_CONNECT_WALL may only SHORTEN it (harness).
WALL=300
if [ -n "${CARD_CONNECT_WALL:-}" ]; then
  [[ $CARD_CONNECT_WALL =~ ^[0-9]+$ ]] && [ "$CARD_CONNECT_WALL" -ge 1 ] && [ "$CARD_CONNECT_WALL" -lt "$WALL" ] && WALL=$CARD_CONNECT_WALL
fi
echo "local-wall ${WALL}s" >> "$OUT/connect.log"
set +e
ssh -o ControlPath=none -o BatchMode=yes -o ConnectTimeout=30 -o ServerAliveInterval=10 -o ServerAliveCountMax=3 \
  saul.nersc.gov 'env -u FDBIAS_V3E_TEST_ROOT -u BASH_ENV bash --norc --noprofile -s' \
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
echo "V3E-CARD-EXIT ssh-rc=$RC out=$OUT"
exit "$RC"
