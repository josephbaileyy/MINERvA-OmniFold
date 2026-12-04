#!/bin/bash
# IBUCOV-F amendment 5: one read-only iris balance query before the GPU binding (DECISION-20261124:38-42; the
# director's ruling of 2026-12-04). The same remote line as fd/iris-20261124/remote-command.txt; nothing is written
# on the cluster. usage: launch-iris-a5.sh [--check-only]   (--check-only: the local gates only, no connect, no OUT)
# OUT=/Users/josephbailey/ibucov-data/connects/iris-<UTC>/ gets remote-command.txt, iris.out (the session's stdout,
# verbatim), iris.err, ssh-rc.txt, launcher-sha256.txt and utc.txt. The OUT is committed before it is read.
[ "$#" -eq 0 ] || { [ "$#" -eq 1 ] && [ "$1" = --check-only ]; } || { echo "REFUSED: usage: launch-iris-a5.sh [--check-only]"; exit 2; }
[ "$(command -v ssh)" = /usr/bin/ssh ] || { echo "REFUSED: ssh is not /usr/bin/ssh"; exit 2; }
batt=$(pmset -g batt) || { echo "REFUSED: pmset failed"; exit 2; }
case "$batt" in "Now drawing from 'AC Power'"*) ;; *) echo "REFUSED: not on AC power"; exit 2 ;; esac
end=$(TZ=UTC ssh-keygen -L -f "$HOME/.ssh/nersc-cert.pub" 2>/dev/null | sed -n 's/^ *Valid: from [^ ]* to \([0-9T:-]*\)$/\1/p')
[[ "$end" =~ ^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}$ ]] || { echo "REFUSED: the NERSC cert could not be read"; exit 4; }
left=$(( $(TZ=UTC date -j -f %Y-%m-%dT%H:%M:%S "$end" +%s) - $(date -u +%s) ))
[ "$left" -ge 600 ] || { echo "REFUSED: the NERSC cert has $left s left, under 600"; exit 4; }
echo "cert: valid to ${end}Z, $left s left"
RCMD='echo "utc $(date -u +%FT%TZ)"; echo "node $(hostname)"; echo "== iris"; timeout 120 iris < /dev/null 2>&1; echo "iris rc=$?"'
[ "${1:-}" = --check-only ] && { echo "check-only: gates pass; remote line: $RCMD"; exit 0; }
TS=$(date -u +%Y%m%dT%H%M%SZ); OUT=/Users/josephbailey/ibucov-data/connects/iris-$TS
mkdir "$OUT" || { echo "REFUSED: could not create $OUT"; exit 3; }
echo "OUT=$OUT"
printf '%s\n' "$RCMD" > "$OUT/remote-command.txt" || exit 3
shasum -a 256 "$0" > "$OUT/launcher-sha256.txt" || exit 3
echo "start $(date -u +%FT%TZ)" > "$OUT/utc.txt" || exit 3
# local wall 200 s: perl's alarm survives the exec and SIGALRM ends ssh
perl -e 'alarm 200; exec @ARGV or exit 127' /usr/bin/ssh -o ControlPath=none -o ConnectTimeout=20 -o BatchMode=yes \
  -o LogLevel=ERROR -o ServerAliveInterval=15 saul.nersc.gov "$RCMD" < /dev/null > "$OUT/iris.out" 2> "$OUT/iris.err"
rc=$?
echo "ssh rc=$rc" > "$OUT/ssh-rc.txt"
echo "end $(date -u +%FT%TZ)" >> "$OUT/utc.txt"
echo "ssh_rc=$rc (output not shown: commit OUT first)"
exit "$rc"
