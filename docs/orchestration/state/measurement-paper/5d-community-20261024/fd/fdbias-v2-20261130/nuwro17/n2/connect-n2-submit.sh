#!/bin/bash
# FDBIAS V3-early NuWro 17.01 N2, connect 1 of 2 (SUBMIT): the local connect (the director's rulings of 2026-12-01).
# Usage: connect-n2-submit.sh <sha256 of submit-remote.sh named in the director's GO> <new output dir>
# One ssh session to Perlmutter (it writes $NS/run/ and submits one job; see submit-remote.sh). It refuses, contacting nothing, unless:
#   - the sha256 given equals submit-remote.sh's own, and both equal BOUND below;
#   - the output directory does not exist yet (it is created here, so no earlier run is overwritten).
# It reads no credential file; ssh authenticates as configured. No ControlMaster is used or closed.
set -eu
BOUND=d2506d0e9182128b9784c17ce042cfeca0e6830446678593b35f3b346ade653e
HERE=$(cd "$(dirname "$0")" && pwd)
REMOTE="$HERE/submit-remote.sh"

[ $# -eq 2 ] || { echo "usage: $0 <go-sha256> <new-out-dir>" >&2; exit 2; }
GO=$1; OUT=$2
HAVE=$(shasum -a 256 "$REMOTE" | cut -d' ' -f1)
[ "$GO" = "$HAVE" ] || { echo "REFUSED: GO sha $GO != submit-remote.sh $HAVE" >&2; exit 3; }
[ "$BOUND" = "$HAVE" ] || { echo "REFUSED: BOUND $BOUND != submit-remote.sh $HAVE" >&2; exit 3; }
[ ! -e "$OUT" ] || { echo "REFUSED: $OUT exists" >&2; exit 3; }
mkdir -p "$OUT"

cp -p "$REMOTE" "$OUT/remote-command.txt"
echo "local-utc-start $(date -u +%FT%TZ) remote-sha256 $HAVE" > "$OUT/connect.log"
set +e
ssh -o ControlPath=none -o BatchMode=yes -o ConnectTimeout=30 saul.nersc.gov 'bash -s' \
  < "$REMOTE" > "$OUT/listing.out" 2> "$OUT/listing.err"
RC=$?
set -e
echo "$RC" > "$OUT/ssh-rc.txt"
echo "local-utc-end $(date -u +%FT%TZ) ssh-rc $RC" >> "$OUT/connect.log"
(cd "$OUT" && shasum -a 256 remote-command.txt listing.out listing.err ssh-rc.txt connect.log > SHA256SUMS)
echo "N2-SUBMIT-EXIT ssh-rc=$RC out=$OUT"
exit "$RC"
