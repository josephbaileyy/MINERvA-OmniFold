#!/bin/bash
# FDBIAS V3-early NuWro 17.01 N2c-diag (read-only, after N2b's PREFLIGHT-FAIL): the local connect (the director's ruling of 2026-12-01).
# Usage: connect-n2cdiag.sh <sha256 of n2cdiag-remote.sh named in the director's GO> <new output dir>
# One read-only ssh session to Perlmutter. It refuses, contacting nothing, unless:
#   - the sha256 given equals n2cdiag-remote.sh's own, and both equal BOUND below;
#   - the output directory does not exist yet (it is created here, so no earlier run is overwritten).
# It reads no credential file; ssh authenticates as configured. No ControlMaster is used or closed.
set -eu
BOUND=ec36fbb890a693efb0f69097062e25039677eb00c1d99d8632cf0bbacbbd1184
HERE=$(cd "$(dirname "$0")" && pwd)
REMOTE="$HERE/n2cdiag-remote.sh"

[ $# -eq 2 ] || { echo "usage: $0 <go-sha256> <new-out-dir>" >&2; exit 2; }
GO=$1; OUT=$2
HAVE=$(shasum -a 256 "$REMOTE" | cut -d' ' -f1)
[ "$GO" = "$HAVE" ] || { echo "REFUSED: GO sha $GO != n2cdiag-remote.sh $HAVE" >&2; exit 3; }
[ "$BOUND" = "$HAVE" ] || { echo "REFUSED: BOUND $BOUND != n2cdiag-remote.sh $HAVE" >&2; exit 3; }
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
echo "N2CDIAG-EXIT ssh-rc=$RC out=$OUT"
exit "$RC"
