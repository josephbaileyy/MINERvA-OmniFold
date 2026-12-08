#!/bin/bash
# cov2d at-risk listing: ONE login connect that pipes cov2d_atrisk_listing.py to root_6_28's python3 (3.11; the audit
# hook needs >= 3.8) on saul, pscratch only. Stat-only: O_NOATIME directory descriptors, lstat of every entry, no file
# opened, nothing written remotely. Runs only on the director's GO for this script's sha and inside cov2d's held window.
# usage: connect_atrisk_listing.sh <sha256 of cov2d_atrisk_listing.py named in the GO> <cov2d window token> [--check-only]
# OUT=/Users/josephbailey/cov2d-data/atrisk-listing/listing-<UTC>/ gets: listing.json (stdout), listing.err, ssh-rc.txt,
# script-sha256.txt, launcher-sha256.txt, remote-command.txt, utc.txt, quota.txt/quota.err (showquota, showquota m3246
# and cfsquota m3246, the CFS project quota). The OUT is committed before it is read.
set -u
HERE=$(cd "$(dirname "$0")" && pwd -P) || { echo "REFUSED: script dir"; exit 2; }
SCRIPT=$HERE/cov2d_atrisk_listing.py
[ "$#" -eq 2 ] || { [ "$#" -eq 3 ] && [ "$3" = --check-only ]; } || { echo "REFUSED: usage: <sha> <token> [--check-only]"; exit 2; }
GOSHA=$1; TOKEN=$2; FLAG=${3:-}
[[ "$GOSHA" =~ ^[0-9a-f]{64}$ ]] || { echo "REFUSED: the GO sha is not 64 hex"; exit 2; }
[[ "$TOKEN" =~ ^ACK-COV2D-[A-Z0-9-]+$ ]] || { echo "REFUSED: the token is not a cov2d ack token"; exit 2; }
s=$(shasum -a 256 "$SCRIPT") || { echo "REFUSED: cannot hash the script"; exit 3; }
[ "${s%% *}" = "$GOSHA" ] || { echo "REFUSED: the script is ${s%% *}, not the GO's $GOSHA"; exit 3; }
[ "$(command -v ssh)" = /usr/bin/ssh ] || { echo "REFUSED: ssh is not /usr/bin/ssh"; exit 3; }
batt=$(pmset -g batt) || { echo "REFUSED: pmset failed"; exit 3; }
case "$batt" in "Now drawing from 'AC Power'"*) ;; *) echo "REFUSED: not on AC power"; exit 3 ;; esac
LOCK=/Users/josephbailey/.cov2d/window.lock
[ -f "$LOCK" ] && /usr/bin/grep -qx "token=$TOKEN" "$LOCK" || { echo "REFUSED: no held cov2d window with token $TOKEN"; exit 3; }
end=$(TZ=UTC ssh-keygen -L -f "$HOME/.ssh/nersc-cert.pub" 2>/dev/null | sed -n 's/^ *Valid: from [^ ]* to \([0-9T:-]*\)$/\1/p')
[[ "$end" =~ ^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}$ ]] || { echo "REFUSED: the NERSC cert could not be read"; exit 4; }
left=$(( $(TZ=UTC date -j -f %Y-%m-%dT%H:%M:%S "$end" +%s) - $(date -u +%s) ))
[ "$left" -ge 1800 ] || { echo "REFUSED: the NERSC cert has $left s left, under 1800"; exit 4; }
RCMD='exec timeout -k 10 900 env -i PATH=/usr/bin:/bin LC_ALL=C /global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3 -I -B -S -'
echo "gates passed: script $GOSHA, token $TOKEN, AC, cert ${left}s"
[ "$FLAG" = --check-only ] && { echo "check-only: no connect made"; exit 0; }
TS=$(date -u +%Y%m%dT%H%M%SZ); OUT=/Users/josephbailey/cov2d-data/atrisk-listing/listing-$TS
mkdir -p /Users/josephbailey/cov2d-data/atrisk-listing && mkdir "$OUT" || { echo "REFUSED: could not create $OUT"; exit 3; }
echo "OUT=$OUT"
printf '%s\n' "$RCMD" > "$OUT/remote-command.txt"
printf '%s\n' "$s" > "$OUT/script-sha256.txt"
shasum -a 256 "$0" > "$OUT/launcher-sha256.txt"
echo "token $TOKEN" > "$OUT/window.txt"
echo "start $(date -u +%FT%TZ)" > "$OUT/utc.txt"
# local wall 1000 s (perl's alarm survives the exec; SIGALRM ends ssh); the remote has its own timeout 900
perl -e 'alarm 1000; exec @ARGV or exit 127' /usr/bin/ssh -T -o ControlPath=none -o BatchMode=yes -o ConnectTimeout=20 \
  -o ServerAliveInterval=15 -o LogLevel=ERROR saul.nersc.gov "$RCMD" < "$SCRIPT" > "$OUT/listing.json" 2> "$OUT/listing.err"
rc=$?
echo "$rc" > "$OUT/ssh-rc.txt"
# the CFS m3246 quota, read in the same window (the director, 2026-12-06 and 2026-12-07): showquota for the user and the
# project, and cfsquota m3246; recorded only, never fatal (the listing's rc stands)
perl -e 'alarm 260; exec @ARGV or exit 127' /usr/bin/ssh -T -o ControlPath=none -o BatchMode=yes -o ConnectTimeout=20 \
  -o LogLevel=ERROR saul.nersc.gov 'timeout 60 showquota; echo "showquota rc=$?"; timeout 60 showquota m3246; echo "showquota m3246 rc=$?"; timeout 60 cfsquota m3246; echo "cfsquota m3246 rc=$?"' \
  < /dev/null > "$OUT/quota.txt" 2> "$OUT/quota.err"
echo "quota ssh rc=$?" >> "$OUT/quota.txt"
echo "end $(date -u +%FT%TZ)" >> "$OUT/utc.txt"
echo "ssh_rc=$rc (output not shown: commit OUT first)"
exit "$rc"
