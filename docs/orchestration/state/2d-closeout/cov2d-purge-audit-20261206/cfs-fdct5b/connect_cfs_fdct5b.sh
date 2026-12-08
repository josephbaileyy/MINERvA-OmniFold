#!/bin/bash
# cov2d CFS copy of the fd-ct-5b run-period inputs: ONE login connect that pipes cfs_fdct5b_copy.py to root_6_28's
# python3 on saul (`nice -n 19`, as set 1). Attached: the ssh is held for the whole copy (15.9 GB; set 1 moved 171 GB in
# one connect; local wall 3900 s, remote timeout 3600 s); a drop is safe by construction (see cfs_fdct5b_copy.py). Runs
# only on the director's GO for THIS file's sha, inside cov2d's held window.
# usage: connect_cfs_fdct5b.sh <sha256 of this file named in the GO> <cov2d window token> [--check-only]
# OUT=/Users/josephbailey/cov2d-data/cfs-fdct5b/copy-<UTC>/ gets: copy.jsonl (stdout), copy.err, ssh-rc.txt,
# script-sha256.txt, launcher-sha256.txt, remote-command.txt, window.txt, utc.txt. The OUT is committed before it is read.
# The script is copied to a private mktemp snapshot, the snapshot is hashed against SCRIPT_SHA, and the snapshot is
# what ssh reads: the bytes sent are the bytes hashed. ssh is pinned to no proxy, no agent forwarding, the gated cert.
set -u
set -o noclobber
HERE=$(cd "$(dirname "$0")" && pwd -P) || { echo "REFUSED: script dir"; exit 2; }
SELF=$HERE/$(basename "$0")
# --- environment-bound constants (the test rewrites only this block)
SSH=/usr/bin/ssh
PMSET=pmset
LOCK=/Users/josephbailey/.cov2d/window.lock
CERT=/Users/josephbailey/.ssh/nersc-cert.pub
OUTROOT=/Users/josephbailey/cov2d-data/cfs-fdct5b
CAFF="caffeinate -is"
# --- end of the block
SCRIPT=$HERE/cfs_fdct5b_copy.py
SCRIPT_SHA=e80c833220d022edca7e31d357b9243e683a07fd2b3e6719fc730e229e93bbd6
[ "$#" -eq 2 ] || { [ "$#" -eq 3 ] && [ "$3" = --check-only ]; } || { echo "REFUSED: usage: <sha> <token> [--check-only]"; exit 2; }
GOSHA=$1; TOKEN=$2; FLAG=${3:-}
[[ "$GOSHA" =~ ^[0-9a-f]{64}$ ]] || { echo "REFUSED: the GO sha is not 64 hex"; exit 2; }
[[ "$TOKEN" =~ ^ACK-COV2D-[A-Z0-9-]+$ ]] || { echo "REFUSED: the token is not a cov2d ack token"; exit 2; }
l=$(shasum -a 256 "$SELF") || { echo "REFUSED: cannot hash the launcher"; exit 3; }
[ "${l%% *}" = "$GOSHA" ] || { echo "REFUSED: the launcher is ${l%% *}, not the GO's $GOSHA"; exit 3; }
SNAP=$(mktemp "${TMPDIR:-/tmp}/cfsb.XXXXXX") || { echo "REFUSED: mktemp"; exit 3; }   # macOS mktemp -t ignores TMPDIR
trap 'rm -f -- "$SNAP"' EXIT
cat -- "$SCRIPT" >| "$SNAP" || { echo "REFUSED: cannot snapshot the script"; exit 3; }
s=$(shasum -a 256 "$SNAP") || { echo "REFUSED: cannot hash the script"; exit 3; }
[ "${s%% *}" = "$SCRIPT_SHA" ] || { echo "REFUSED: the script is ${s%% *}, not the pinned $SCRIPT_SHA"; exit 3; }
[ -x "$SSH" ] || { echo "REFUSED: no $SSH"; exit 3; }
batt=$("$PMSET" -g batt) || { echo "REFUSED: pmset failed"; exit 3; }
case "$batt" in "Now drawing from 'AC Power'"*) ;; *) echo "REFUSED: not on AC power"; exit 3 ;; esac
[ -f "$LOCK" ] && /usr/bin/grep -qx "token=$TOKEN" "$LOCK" || { echo "REFUSED: no held cov2d window with token $TOKEN"; exit 3; }
end=$(TZ=UTC ssh-keygen -L -f "$CERT" 2>/dev/null | sed -n 's/^ *Valid: from [^ ]* to \([0-9T:-]*\)$/\1/p')
[[ "$end" =~ ^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}$ ]] || { echo "REFUSED: the NERSC cert could not be read"; exit 4; }
left=$(( $(TZ=UTC date -j -f %Y-%m-%dT%H:%M:%S "$end" +%s) - $(date -u +%s) ))
[ "$left" -ge 5400 ] || { echo "REFUSED: the NERSC cert has $left s left, under 5400 (the 3900 s wall plus margin)"; exit 4; }
RCMD='exec timeout -k 10 3600 env -i PATH=/usr/bin:/bin LC_ALL=C nice -n 19 /global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3 -I -B -S -'
echo "gates passed: launcher $GOSHA, script $SCRIPT_SHA, token $TOKEN, AC, cert ${left}s"
[ "$FLAG" = --check-only ] && { echo "check-only: no connect made"; exit 0; }
TS=$(date -u +%Y%m%dT%H%M%SZ); OUT=$OUTROOT/copy-$TS
mkdir -p "$OUTROOT" && mkdir "$OUT" || { echo "REFUSED: could not create $OUT"; exit 3; }
echo "OUT=$OUT"
printf '%s\n' "$RCMD" > "$OUT/remote-command.txt"
printf '%s  %s\n' "${s%% *}" "$SCRIPT" > "$OUT/script-sha256.txt"
printf '%s\n' "$l" > "$OUT/launcher-sha256.txt"
echo "token $TOKEN" > "$OUT/window.txt"
echo "start $(date -u +%FT%TZ)" > "$OUT/utc.txt"
# local wall 3900 s (perl's alarm survives the exec; SIGALRM ends ssh); the remote has its own timeout 3600
$CAFF perl -e 'alarm 3900; exec @ARGV or exit 127' "$SSH" -T -o ControlPath=none -o BatchMode=yes -o ConnectTimeout=20 \
  -o ProxyJump=none -o ProxyCommand=none -o ForwardAgent=no -o CertificateFile="$CERT" \
  -o ServerAliveInterval=15 -o ServerAliveCountMax=40 -o LogLevel=ERROR saul.nersc.gov "$RCMD" < "$SNAP" > "$OUT/copy.jsonl" 2> "$OUT/copy.err"
rc=$?
echo "$rc" > "$OUT/ssh-rc.txt"
echo "end $(date -u +%FT%TZ)" >> "$OUT/utc.txt"
echo "ssh_rc=$rc (output not shown: commit OUT first)"
exit "$rc"
