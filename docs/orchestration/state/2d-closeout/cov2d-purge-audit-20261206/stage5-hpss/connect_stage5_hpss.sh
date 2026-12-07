#!/bin/bash
# cov2d small tape job: ONE login connect that pipes cov2d_stage5_hpss.sh to `nice -n 19 bash -s` on saul (the login
# environment, as purge audit B ran; hsi and hpssquota are on its PATH), under a remote `timeout -k 10 2400`. It copies
# tier3-design's five held stage files under ibucov-f-run2/stage to HPSS (264 MB; B moved its tar in seconds), re-reads
# every member from tape and compares it with the committed pins. A launcher of the set-2 kind (connect_cfs_set2.sh).
# Runs only on the director's GO for THIS file's sha, inside cov2d's held window. A "PIN MISMATCH" (rc 9) is an incident
# to the director first.
# usage: connect_stage5_hpss.sh <sha256 of this file named in the GO> <cov2d window token> [--check-only]
# OUT=/Users/josephbailey/cov2d-data/stage5-hpss/hpss-<UTC>/ gets: hpss-stdout.txt, hpss-stderr.txt, ssh-rc.txt,
# script-sha256.txt, launcher-sha256.txt, remote-command.txt, window.txt, utc.txt. The OUT is committed before it is read.
set -u
set -o noclobber
HERE=$(cd "$(dirname "$0")" && pwd -P) || { echo "REFUSED: script dir"; exit 2; }
SELF=$HERE/$(basename "$0")
# --- environment-bound constants (the test rewrites only this block)
SSH=/usr/bin/ssh
PMSET=pmset
LOCK=/Users/josephbailey/.cov2d/window.lock
CERT=/Users/josephbailey/.ssh/nersc-cert.pub
OUTROOT=/Users/josephbailey/cov2d-data/stage5-hpss
CAFF="caffeinate -is"
# --- end of the block
SCRIPT=$HERE/cov2d_stage5_hpss.sh
SCRIPT_SHA=4e0e76128179053c1f54b5859ce7f32449dd64b54d7f550dcc45dbc26769751a
[ "$#" -eq 2 ] || { [ "$#" -eq 3 ] && [ "$3" = --check-only ]; } || { echo "REFUSED: usage: <sha> <token> [--check-only]"; exit 2; }
GOSHA=$1; TOKEN=$2; FLAG=${3:-}
[[ "$GOSHA" =~ ^[0-9a-f]{64}$ ]] || { echo "REFUSED: the GO sha is not 64 hex"; exit 2; }
[[ "$TOKEN" =~ ^ACK-COV2D-[A-Z0-9-]+$ ]] || { echo "REFUSED: the token is not a cov2d ack token"; exit 2; }
l=$(shasum -a 256 "$SELF") || { echo "REFUSED: cannot hash the launcher"; exit 3; }
[ "${l%% *}" = "$GOSHA" ] || { echo "REFUSED: the launcher is ${l%% *}, not the GO's $GOSHA"; exit 3; }
s=$(shasum -a 256 "$SCRIPT") || { echo "REFUSED: cannot hash the script"; exit 3; }
[ "${s%% *}" = "$SCRIPT_SHA" ] || { echo "REFUSED: the script is ${s%% *}, not the pinned $SCRIPT_SHA"; exit 3; }
[ -x "$SSH" ] || { echo "REFUSED: no $SSH"; exit 3; }
batt=$("$PMSET" -g batt) || { echo "REFUSED: pmset failed"; exit 3; }
case "$batt" in "Now drawing from 'AC Power'"*) ;; *) echo "REFUSED: not on AC power"; exit 3 ;; esac
[ -f "$LOCK" ] && /usr/bin/grep -qx "token=$TOKEN" "$LOCK" || { echo "REFUSED: no held cov2d window with token $TOKEN"; exit 3; }
end=$(TZ=UTC ssh-keygen -L -f "$CERT" 2>/dev/null | sed -n 's/^ *Valid: from [^ ]* to \([0-9T:-]*\)$/\1/p')
[[ "$end" =~ ^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}$ ]] || { echo "REFUSED: the NERSC cert could not be read"; exit 4; }
left=$(( $(TZ=UTC date -j -f %Y-%m-%dT%H:%M:%S "$end" +%s) - $(date -u +%s) ))
[ "$left" -ge 3600 ] || { echo "REFUSED: the NERSC cert has $left s left, under 3600 (the 2700 s wall plus margin)"; exit 4; }
RCMD='exec timeout -k 10 2400 nice -n 19 bash -s'
echo "gates passed: launcher $GOSHA, script $SCRIPT_SHA, token $TOKEN, AC, cert ${left}s"
[ "$FLAG" = --check-only ] && { echo "check-only: no connect made"; exit 0; }
TS=$(date -u +%Y%m%dT%H%M%SZ); OUT=$OUTROOT/hpss-$TS
mkdir -p "$OUTROOT" && mkdir "$OUT" || { echo "REFUSED: could not create $OUT"; exit 3; }
echo "OUT=$OUT"
printf '%s\n' "$RCMD" > "$OUT/remote-command.txt"
printf '%s\n' "$s" > "$OUT/script-sha256.txt"
printf '%s\n' "$l" > "$OUT/launcher-sha256.txt"
echo "token $TOKEN" > "$OUT/window.txt"
echo "start $(date -u +%FT%TZ)" > "$OUT/utc.txt"
# local wall 2700 s (perl's alarm survives the exec; SIGALRM ends ssh); the remote has its own timeout 2400
$CAFF perl -e 'alarm 2700; exec @ARGV or exit 127' "$SSH" -T -o ControlPath=none -o BatchMode=yes -o ConnectTimeout=20 \
  -o ServerAliveInterval=15 -o ServerAliveCountMax=40 -o LogLevel=ERROR saul.nersc.gov "$RCMD" < "$SCRIPT" > "$OUT/hpss-stdout.txt" 2> "$OUT/hpss-stderr.txt"
rc=$?
echo "$rc" > "$OUT/ssh-rc.txt"
echo "end $(date -u +%FT%TZ)" >> "$OUT/utc.txt"
echo "ssh_rc=$rc (output not shown: commit OUT first)"
exit "$rc"
