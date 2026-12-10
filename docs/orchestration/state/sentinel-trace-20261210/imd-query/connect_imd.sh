#!/bin/bash
# IMD query: the laptop launcher. ONE attached, read-only connect to a saul login node (README.md).
#   connect_imd.sh <sha256 of this file named in the GO> <cov2d window token> [--check-only]
# It sends imd_remote.py on stdin, as a private snapshot whose bytes were hashed against READER_SHA, to
#   nice -n 19 ionice -c 3 <omnifold_py310 python> -I -B -
# under env -i. The reader opens only MP-2's twelve S1 dumps (O_RDONLY|O_NOATIME|O_NOFOLLOW) and writes nothing on
# NERSC: no file, directory, cache or job. Its JSON comes back on stdout.
# Gates, in order (exit): usage 2; this file's sha256 is the GO's 2; a cov2d token 2; power (AC, or battery >= 25%) 3;
# the held cov2d window names the token 3; the reader snapshot is READER_SHA 3; the cert covers WALL + 900 s 4.
# --check-only stops after every gate, before any connect. Runs only on the director's GO for THIS file's sha, inside
# cov2d's held window. OUT=$OUTROOT/imd-<UTC>/ gets s.out, s.err, s-rc.txt, script-sha256.txt, launcher-sha256.txt,
# remote-commands.txt, window.txt, utc.txt; it is committed before it is read (imd_verify.py reads it).
set -u
set -o noclobber
HERE=$(cd "$(dirname "$0")" && pwd -P) || { echo "REFUSED: script dir"; exit 2; }
SELF=$HERE/$(basename "$0")
# --- environment-bound constants (the test rewrites only this block)
SSH=/usr/bin/ssh
PMSET=pmset
LOCK=/Users/josephbailey/.cov2d/window.lock
CERT=/Users/josephbailey/.ssh/nersc-cert.pub
KEY=/Users/josephbailey/.ssh/nersc
NUSER=josephrb
OUTROOT=/Users/josephbailey/ibu-chi-data/imd-query
CAFF="/usr/bin/caffeinate -is"
PERL=/usr/bin/perl
SNAPROOT=/private/var/folders/gn/_qj5k2lj0cgfdp5p263yqcm80000gn/T/imd-snap
HOST_L=saul.nersc.gov
# --- end of the block
READER=$HERE/imd_remote.py
READER_SHA=0a2050256b6fda5c9fb26e9ea7c1a0b21c099450d9947cc935e7fd295dec69e4
WALL=1800
PY=/global/homes/j/josephrb/.conda/envs/omnifold_py310/bin/python
RCMD="env -i PATH=/usr/bin:/bin HOME=/global/homes/j/josephrb OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 nice -n 19 ionice -c 3 $PY -I -B -"

GOSHA=${1:-}; TOKEN=${2:-}; FLAG=${3:-}
{ [ "$#" -eq 2 ] || { [ "$#" -eq 3 ] && [ "$FLAG" = --check-only ]; }; } || { echo "REFUSED: usage: <sha> <token> [--check-only]"; exit 2; }
l=$(shasum -a 256 "$SELF") || { echo "REFUSED: cannot hash $SELF"; exit 2; }
l=${l%% *}
[ "$l" = "$GOSHA" ] || { echo "REFUSED: this launcher is $l, not the GO's $GOSHA"; exit 2; }
[[ "$TOKEN" =~ ^ACK-COV2D-[A-Z0-9-]+$ ]] || { echo "REFUSED: the token is not a cov2d ack token"; exit 2; }
batt=$($PMSET -g batt 2>/dev/null) || { echo "REFUSED: pmset failed"; exit 3; }
case "$batt" in
  "Now drawing from 'AC Power'"*) power=AC ;;
  "Now drawing from 'Battery Power'"*)
    pct=$(printf '%s\n' "$batt" | /usr/bin/sed -n 's/.*[[:space:]]\([0-9]\{1,3\}\)%;.*/\1/p' | /usr/bin/head -n 1)
    { [[ $pct =~ ^[0-9]{1,3}$ ]] && [ "$pct" -ge 25 ] && [ "$pct" -le 100 ]; } || { echo "REFUSED: on battery at [$pct]%, not 25-100%"; exit 3; }
    power="battery $pct%" ;;
  *) echo "REFUSED: the power source is unreadable"; exit 3 ;;
esac
[ -f "$LOCK" ] && /usr/bin/grep -qx "token=$TOKEN" "$LOCK" || { echo "REFUSED: no held cov2d window with token $TOKEN"; exit 3; }
# the reader goes on stdin as a private snapshot: hashed after the copy, and the hashed bytes are the bytes sent
( umask 077; mkdir -p "$SNAPROOT" ) || { echo "REFUSED: cannot create $SNAPROOT"; exit 3; }
SNAPDIR=$(umask 077; /usr/bin/mktemp -d "$SNAPROOT/r.XXXXXX") || { echo "REFUSED: mktemp"; exit 3; }
SNAP=$SNAPDIR/imd_remote.py
/bin/cp "$READER" "$SNAP" || { echo "REFUSED: cannot snapshot the reader"; exit 3; }
s=$(shasum -a 256 "$SNAP") || { echo "REFUSED: cannot hash the snapshot"; exit 3; }
PIN=${s%% *}
[ "$PIN" = "$READER_SHA" ] || { echo "REFUSED: imd_remote.py is $PIN, not the pinned $READER_SHA"; exit 3; }
certleft() {
  local end
  end=$(TZ=UTC ssh-keygen -L -f "$CERT" 2>/dev/null | /usr/bin/sed -n 's/^ *Valid: from [^ ]* to \([0-9T:-]*\)$/\1/p')
  [[ "$end" =~ ^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}$ ]] || { echo -1; return; }
  echo $(( $(TZ=UTC date -j -f %Y-%m-%dT%H:%M:%S "$end" +%s) - $(date -u +%s) ))
}
left=$(certleft)
[[ $left =~ ^[0-9]{1,9}$ ]] && [ "$left" -ge $(( WALL + 900 )) ] || { echo "REFUSED: the NERSC cert has $left s left, under $(( WALL + 900 ))"; exit 4; }
echo "gates passed: launcher $GOSHA, reader $PIN, token $TOKEN, $power, cert ${left}s"
[ "$FLAG" = --check-only ] && { echo "check-only: no connect made"; exit 0; }
TS=$(date -u +%Y%m%dT%H%M%SZ); OUT=$OUTROOT/imd-$TS
mkdir -p "$OUTROOT" && mkdir "$OUT" || { echo "REFUSED: could not create $OUT"; exit 3; }
echo "OUT=$OUT"
printf 's %s %s\n' "$HOST_L" "$RCMD" > "$OUT/remote-commands.txt"
printf '%s  %s (sent as its verified snapshot)\n' "$PIN" "$READER" > "$OUT/script-sha256.txt"
printf '%s\n' "$l" > "$OUT/launcher-sha256.txt"
echo "token $TOKEN" > "$OUT/window.txt"
echo "start $(date -u +%FT%TZ)" > "$OUT/utc.txt"
$CAFF "$PERL" -e 'alarm shift; exec @ARGV or exit 127' "$WALL" "$SSH" -F /dev/null -T -o ControlPath=none -o BatchMode=yes \
  -o ConnectTimeout=20 -o ServerAliveInterval=15 -o ServerAliveCountMax=40 -o LogLevel=ERROR \
  -o ProxyJump=none -o ProxyCommand=none -o ForwardAgent=no -o StdinNull=no -o SessionType=default \
  -o User="$NUSER" -o IdentityFile="$KEY" -o CertificateFile="$CERT" -o IdentitiesOnly=yes "$HOST_L" "$RCMD" \
  < "$SNAP" > "$OUT/s.out" 2> "$OUT/s.err"
rc=$?
echo "$rc" > "$OUT/s-rc.txt"
echo "end $(date -u +%FT%TZ) rc=$rc" >> "$OUT/utc.txt"
echo "step s ssh_rc=$rc (output not shown: commit OUT first)"
exit "$rc"
