#!/bin/bash
# FDBIAS V3-early NuWro 17.01 N2c, connect 1 of 2 (SUBMIT): the local connect (the director's rulings of 2026-12-01).
# Usage: connect-n2c-submit.sh <sha256 of submit-remote-n2c.sh named in the director's GO> <new output dir>
# One ssh session to Perlmutter (it may write $NS/products/.upsfiles/dbconfig, writes $NS/run-n2c/ and submits one job; see submit-remote-n2c.sh). It refuses, contacting nothing, unless:
#   - the sha256 given equals submit-remote-n2c.sh's own, and both equal BOUND below;
#   - the output directory does not exist yet (it is created here, so no earlier run is overwritten).
# It reads no credential file; ssh authenticates as configured. No ControlMaster is used or closed.
set -eu
BOUND=3d5dc5974235c1355a73c078c3023c1c3d6f8415fd99411c7992395d46c21160
HERE=$(cd "$(dirname "$0")" && pwd)
REMOTE="$HERE/submit-remote-n2c.sh"

[ $# -eq 2 ] || { echo "usage: $0 <go-sha256> <new-out-dir>" >&2; exit 2; }
GO=$1; OUT=$2
HAVE=$(shasum -a 256 "$REMOTE" | cut -d' ' -f1)
[ "$GO" = "$HAVE" ] || { echo "REFUSED: GO sha $GO != submit-remote-n2c.sh $HAVE" >&2; exit 3; }
[ "$BOUND" = "$HAVE" ] || { echo "REFUSED: BOUND $BOUND != submit-remote-n2c.sh $HAVE" >&2; exit 3; }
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
echo "N2C-SUBMIT-EXIT ssh-rc=$RC out=$OUT"
exit "$RC"
