#!/bin/bash
# cov2d pscratch health check connect (director 2026-12-02). Runs health-probe.sh (sha pinned below) on a saul login
# node over one ssh session, with a LOCAL 60 s wall enforced by a background kill (macOS has no `timeout`; a remote
# command stuck in a Lustre metadata wait cannot be killed from the remote side). Writes only the local OUT file.
# PASS: ssh rc 0, every TIMING line rc=0 and secs < 10, five TIMING lines, and no local kill.
set -u
S=$(cd "$(dirname "$0")" && pwd)
PROBE=$S/health-probe.sh
PROBE_SHA=16b56b231cd92666d02e298deb603037a8e847803264663f047ccb3390ee873a
OUT=${1:?usage: health-connect.sh OUTFILE}
[ -e "$OUT" ] && { echo "refusing: $OUT exists"; exit 2; }
got=$(shasum -a 256 "$PROBE" | cut -d' ' -f1)
[ "$got" = "$PROBE_SHA" ] || { echo "refusing: probe sha $got is not $PROBE_SHA"; exit 2; }
echo "local start $(date -u +%FT%TZ)" > "$OUT"
/usr/bin/ssh -o ControlPath=none -o BatchMode=yes -o ConnectTimeout=20 -o ServerAliveInterval=10 \
  -o ServerAliveCountMax=3 saul.nersc.gov bash -s < "$PROBE" >> "$OUT" 2>&1 &
pid=$!
( sleep 60; kill -0 "$pid" 2>/dev/null && { echo "LOCAL WALL: killed ssh after 60 s" >> "$OUT"; kill "$pid"; } ) &
wd=$!
wait "$pid"; rc=$?
kill "$wd" 2>/dev/null; wait "$wd" 2>/dev/null
echo "ssh rc $rc; local end $(date -u +%FT%TZ)" >> "$OUT"
n=$(grep -c '^TIMING ' "$OUT")
bad=$(awk '/^TIMING /{split($2,a,"=");split($3,b,"="); if (a[2]!="0" || b[2] !~ /^[0-9]+\.[0-9]+$/ || b[2]+0>=10) print}' "$OUT" | wc -l | tr -d ' ')
if [ "$rc" = 0 ] && [ "$n" = 5 ] && [ "$bad" = 0 ] && ! grep -q '^LOCAL WALL' "$OUT"; then
  echo "HEALTH PASS" >> "$OUT"; cat "$OUT"; exit 0
fi
echo "HEALTH FAIL (rc $rc, timing lines $n, bad $bad)" >> "$OUT"; cat "$OUT"; exit 1
