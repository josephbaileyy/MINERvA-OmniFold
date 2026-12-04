#!/bin/bash
# cov2d atime sweep after B3 run 12 (director 2026-12-04). Sends atime-b3r12-remote.py (sha pinned below) over ONE
# ssh to a login node, where python3.11 lstats each listed path: no open, no readdir, no write. Output goes to a NEW
# file. Runs only inside a held cov2d window (the token's lock must exist), after the director's GO naming both shas.
# Usage: atime-b3r12.sh TOKEN OUTFILE
set -u
export LC_ALL=C
S=$(cd "$(dirname "$0")" && pwd)
BODY=$S/atime-b3r12-remote.py
BODY_SHA=49a9c282483f212473cf5dcf06c0d094c12e1f2939afd848cec5785199f98250
TOKEN=${1:-}; OUT=${2:-}
die() { echo "ATIME SWEEP REFUSED: $*"; exit 2; }
[ $# -eq 2 ] || die "usage: atime-b3r12.sh TOKEN OUTFILE"
[[ $TOKEN =~ ^ACK-COV2D-[A-Za-z0-9-]+$ ]] || die "bad token"
[ -e "$OUT" ] && die "$OUT exists"
/usr/bin/grep -qx "token=$TOKEN" "$HOME/.cov2d/window.lock" 2>/dev/null || die "no held window for $TOKEN"
got=$(shasum -a 256 "$BODY" | cut -d' ' -f1)
[ "$got" = "$BODY_SHA" ] || die "body sha $got is not $BODY_SHA"
echo "local start $(date -u +%FT%TZ) body $got" > "$OUT"
/usr/bin/ssh -o ControlPath=none -o BatchMode=yes -o ConnectTimeout=20 -o ServerAliveInterval=10 \
  -o ServerAliveCountMax=3 saul.nersc.gov "env -i PATH=/usr/bin:/bin LC_ALL=C /usr/bin/python3.11 -I -S -B -" \
  < "$BODY" >> "$OUT" 2>&1 &
pid=$!
( sleep 180; kill -0 "$pid" 2>/dev/null && { echo "LOCAL WALL: killed ssh after 180 s" >> "$OUT"; kill "$pid"; } ) &
wd=$!
wait "$pid"; rc=$?
kill "$wd" 2>/dev/null; wait "$wd" 2>/dev/null
echo "ssh rc $rc; local end $(date -u +%FT%TZ)" >> "$OUT"
exit $rc
