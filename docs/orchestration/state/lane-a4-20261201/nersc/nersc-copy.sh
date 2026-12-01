#!/bin/bash
# Lane A round 4: copy the local evidence epoch to NERSC home, verify it there, restore the 369 A4 paths from the bundle
# on NERSC, and record squeue and the scratch checkouts. Usage: nersc-copy.sh <cov2d-ack-token> | --check-only
# Exit: 0 OK; 2 usage; 3 a local gate; 4 the cert; 6 a connect or copy; 7 the remote step.
set -uo pipefail
ACK=${1:-}; [ -n "$ACK" ] || { echo "usage: $0 <cov2d-ack-token> | --check-only"; exit 2; }
E=/Users/josephbailey/local-research/evidence-epochs/lane-a4-2026-12-01-6717315f
N=/global/homes/j/josephrb/evidence/repository-epochs/lane-a4-2026-12-01-6717315f
REMOTE=$(dirname "$0")/nersc-remote.sh
REMOTE_SHA=fcb5cc8f57fd5d93d0f047ca99b7088fba65892e5d8cdbc0ff7aad3b18bb0590
HOST=saul.nersc.gov
KEY=$HOME/.ssh/nersc
CERT=$HOME/.ssh/nersc-cert.pub
OPTS=(-o ControlPath=none -o ConnectTimeout=20 -o BatchMode=yes -o LogLevel=ERROR -o IdentitiesOnly=yes -o "IdentityFile=$KEY" -o "CertificateFile=$CERT")
refuse() { echo "REFUSED: $2"; exit "$1"; }
s=$(shasum -a 256 "$REMOTE") && [ "${s%% *}" = "$REMOTE_SHA" ] || refuse 3 "nersc-remote.sh is not $REMOTE_SHA"
(cd "$E" && shasum -a 256 -c SHA256SUMS > /dev/null) || refuse 3 "the local epoch fails its SHA256SUMS"
[ -f "$KEY" ] && [ -f "$CERT" ] || refuse 3 "the NERSC key or certificate is missing"
ck=$(TZ=UTC ssh-keygen -L -f "$CERT") || refuse 4 "ssh-keygen -L failed"
left=$(printf '%s\n' "$ck" | python3 -I -c '
import re, sys, calendar, time
m = re.search(r"Valid: from \S+ to (\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d)", sys.stdin.read())
print(int(calendar.timegm(time.strptime(m.group(1), "%Y-%m-%dT%H:%M:%S")) - time.time()))') && [ "$left" -gt 3600 ] 2>/dev/null   || refuse 4 "the NERSC cert has under an hour left, or could not be read ($left)"
echo "local gates passed: remote $REMOTE_SHA; epoch SHA256SUMS OK; cert ${left} s left"
[ "$ACK" = --check-only ] && { echo "check-only: no connect made"; exit 0; }
echo "cov2d=$ACK utc=$(date -u +%FT%TZ)" > "$E/nersc-ack.txt"
ssh "${OPTS[@]}" "$HOST" "test ! -e $N && mkdir -p $N" || refuse 6 "$N exists on NERSC, or mkdir failed"
for f in $(cd "$E" && ls | grep -v -e '^nersc-'); do
  scp -q "${OPTS[@]}" "$E/$f" "$HOST:$N/$f" || refuse 6 "scp $f"
  echo "copied $f"
done
ssh "${OPTS[@]}" "$HOST" "bash -s" < "$REMOTE" | tee "$E/nersc-remote-output.txt"
rc=${PIPESTATUS[0]}; [ "$rc" -eq 0 ] || refuse 7 "the remote step exited $rc"
for f in nersc-sha256sum-c.txt nersc-bundle-recovery-proof.txt nersc-squeue.txt nersc-scratch-checkouts.txt; do
  scp -q "${OPTS[@]}" "$HOST:$N/$f" "$E/$f" || refuse 6 "fetch back $f"
done
echo "NERSC EPOCH OK: $(tail -1 $E/nersc-bundle-recovery-proof.txt)"
