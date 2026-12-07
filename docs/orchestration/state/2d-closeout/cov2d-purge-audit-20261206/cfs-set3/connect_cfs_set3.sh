#!/bin/bash
# cov2d CFS copy, set 3 (the cov2d-PROTECTED bank_sweep_5d_bkgaware, 701 files): ONE login connect that pipes
# cfs_set3_copy.py to root_6_28's python3 on saul (`nice -n 19`), as set 1's connect_cfs_set1.sh (b7bc0a40) did.
# Attached: the ssh is held for the whole copy (set 1 moved 171 GB in 6 min; this is 71.6 GB; local wall 7500 s, remote
# timeout 7200 s); a drop is safe by construction (see cfs_set3_copy.py). A protected atime move ends the remote run
# rc 7 (an incident to the director). Runs only on the director's GO for THIS file's sha, inside cov2d's held window.
# usage: connect_cfs_set3.sh <sha256 of this file named in the GO> <cov2d window token> [--check-only]
# OUT=/Users/josephbailey/cov2d-data/cfs-set3/copy-<UTC>/ gets: copy.jsonl (stdout), copy.err, ssh-rc.txt,
# script-sha256.txt, launcher-sha256.txt, remote-command.txt, window.txt, utc.txt. The OUT is committed before it is read.
# Before connecting, every earlier OUT under OUTROOT must pass check_vs_listing_set3.py (exit 0): a move in a run that
# could not report (a dead pipe) is caught there before the next launch (the director's (C), 2026-12-07).
set -u
set -o noclobber
HERE=$(cd "$(dirname "$0")" && pwd -P) || { echo "REFUSED: script dir"; exit 2; }
SELF=$HERE/$(basename "$0")
# --- environment-bound constants (the test rewrites only this block)
SSH=/usr/bin/ssh
PMSET=pmset
LOCK=/Users/josephbailey/.cov2d/window.lock
CERT=/Users/josephbailey/.ssh/nersc-cert.pub
OUTROOT=/Users/josephbailey/cov2d-data/cfs-set3
CAFF="caffeinate -is"
LISTING=$HERE/../listing-20261206T181445Z/listing.json.gz
# --- end of the block
SCRIPT=$HERE/cfs_set3_copy.py
SCRIPT_SHA=0d6640350b37b457c0ecbdfc1498a02fb3e864c89732b27543025df8a956626d
CHECK=$HERE/check_vs_listing_set3.py
CHECK_SHA=ad14da3885f053e305cc9c91e0e3e23eaadc7d01f9f2ad03e91aa9620c72d162
[ "$#" -eq 2 ] || { [ "$#" -eq 3 ] && [ "$3" = --check-only ]; } || { echo "REFUSED: usage: <sha> <token> [--check-only]"; exit 2; }
GOSHA=$1; TOKEN=$2; FLAG=${3:-}
[[ "$GOSHA" =~ ^[0-9a-f]{64}$ ]] || { echo "REFUSED: the GO sha is not 64 hex"; exit 2; }
[[ "$TOKEN" =~ ^ACK-COV2D-[A-Z0-9-]+$ ]] || { echo "REFUSED: the token is not a cov2d ack token"; exit 2; }
l=$(shasum -a 256 "$SELF") || { echo "REFUSED: cannot hash the launcher"; exit 3; }
[ "${l%% *}" = "$GOSHA" ] || { echo "REFUSED: the launcher is ${l%% *}, not the GO's $GOSHA"; exit 3; }
s=$(shasum -a 256 "$SCRIPT") || { echo "REFUSED: cannot hash the script"; exit 3; }
[ "${s%% *}" = "$SCRIPT_SHA" ] || { echo "REFUSED: the script is ${s%% *}, not the pinned $SCRIPT_SHA"; exit 3; }
c=$(shasum -a 256 "$CHECK") || { echo "REFUSED: cannot hash the atime check"; exit 3; }
[ "${c%% *}" = "$CHECK_SHA" ] || { echo "REFUSED: the atime check is ${c%% *}, not the pinned $CHECK_SHA"; exit 3; }
nprev=0
for d in "$OUTROOT"/copy-*; do
  [ -e "$d" ] || continue
  nprev=$((nprev + 1))
  /usr/bin/python3 -I -B "$CHECK" "$d" "$LISTING"; crc=$?
  [ "$crc" -eq 0 ] || { echo "REFUSED: the atime check of $d exited $crc (1 = an incident, as rc 7; 3 = a human looks; 2 = could not run)"; exit 5; }
done
[ -x "$SSH" ] || { echo "REFUSED: no $SSH"; exit 3; }
batt=$("$PMSET" -g batt) || { echo "REFUSED: pmset failed"; exit 3; }
case "$batt" in "Now drawing from 'AC Power'"*) ;; *) echo "REFUSED: not on AC power"; exit 3 ;; esac
[ -f "$LOCK" ] && /usr/bin/grep -qx "token=$TOKEN" "$LOCK" || { echo "REFUSED: no held cov2d window with token $TOKEN"; exit 3; }
end=$(TZ=UTC ssh-keygen -L -f "$CERT" 2>/dev/null | sed -n 's/^ *Valid: from [^ ]* to \([0-9T:-]*\)$/\1/p')
[[ "$end" =~ ^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}$ ]] || { echo "REFUSED: the NERSC cert could not be read"; exit 4; }
left=$(( $(TZ=UTC date -j -f %Y-%m-%dT%H:%M:%S "$end" +%s) - $(date -u +%s) ))
[ "$left" -ge 9000 ] || { echo "REFUSED: the NERSC cert has $left s left, under 9000 (the 7500 s wall plus margin)"; exit 4; }
RCMD='exec timeout -k 10 7200 env -i PATH=/usr/bin:/bin LC_ALL=C nice -n 19 /global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3 -I -B -S -'
echo "gates passed: launcher $GOSHA, script $SCRIPT_SHA, atime check $CHECK_SHA on $nprev earlier OUT(s), token $TOKEN, AC, cert ${left}s"
[ "$FLAG" = --check-only ] && { echo "check-only: no connect made"; exit 0; }
TS=$(date -u +%Y%m%dT%H%M%SZ); OUT=$OUTROOT/copy-$TS
mkdir -p "$OUTROOT" && mkdir "$OUT" || { echo "REFUSED: could not create $OUT"; exit 3; }
echo "OUT=$OUT"
printf '%s\n' "$RCMD" > "$OUT/remote-command.txt"
printf '%s\n' "$s" > "$OUT/script-sha256.txt"
printf '%s\n' "$l" > "$OUT/launcher-sha256.txt"
echo "token $TOKEN" > "$OUT/window.txt"
echo "start $(date -u +%FT%TZ)" > "$OUT/utc.txt"
# local wall 7500 s (perl's alarm survives the exec; SIGALRM ends ssh); the remote has its own timeout 7200
$CAFF perl -e 'alarm 7500; exec @ARGV or exit 127' "$SSH" -T -o ControlPath=none -o BatchMode=yes -o ConnectTimeout=20 \
  -o ServerAliveInterval=15 -o ServerAliveCountMax=40 -o LogLevel=ERROR saul.nersc.gov "$RCMD" < "$SCRIPT" > "$OUT/copy.jsonl" 2> "$OUT/copy.err"
rc=$?
echo "$rc" > "$OUT/ssh-rc.txt"
echo "end $(date -u +%FT%TZ)" >> "$OUT/utc.txt"
echo "ssh_rc=$rc (output not shown: commit OUT first)"
exit "$rc"
