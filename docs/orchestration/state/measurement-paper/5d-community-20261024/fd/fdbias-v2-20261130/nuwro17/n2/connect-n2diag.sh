#!/bin/bash
# FDBIAS V3-early NuWro 17.01 N2-diag (read-only, after N2's OTHER-FAIL): the local connect (the director's ruling of 2026-12-01).
# Usage: connect-n2diag.sh <sha256 of n2diag-remote.sh named in the director's GO> <new output dir>
# One read-only ssh session to Perlmutter. It refuses, contacting nothing, unless:
#   - the sha256 given equals n2diag-remote.sh's own, and both equal BOUND below;
#   - the output directory does not exist yet (it is created here, so no earlier run is overwritten).
# It reads no credential file; ssh authenticates as configured. No ControlMaster is used or closed.
set -eu
BOUND=e5e131181de7bd24a571ecbf6582e4b9e35f9c451fc57b72f9471e3e277c9869
HERE=$(cd "$(dirname "$0")" && pwd)
REMOTE="$HERE/n2diag-remote.sh"

[ $# -eq 2 ] || { echo "usage: $0 <go-sha256> <new-out-dir>" >&2; exit 2; }
GO=$1; OUT=$2
HAVE=$(shasum -a 256 "$REMOTE" | cut -d' ' -f1)
[ "$GO" = "$HAVE" ] || { echo "REFUSED: GO sha $GO != n2diag-remote.sh $HAVE" >&2; exit 3; }
[ "$BOUND" = "$HAVE" ] || { echo "REFUSED: BOUND $BOUND != n2diag-remote.sh $HAVE" >&2; exit 3; }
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
echo "N2DIAG-EXIT ssh-rc=$RC out=$OUT"
exit "$RC"
