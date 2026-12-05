#!/bin/bash
# flux-diff stage (a) connector: one ssh session feeding one fenced script on stdin.
# usage: connect.sh phase1|phase2 [--check-only]   (--check-only: run the gates only; no connect, no OUT)
#   phase1 feeds phase1_list.sh, which must have sha256 de39b9ac4f3f8867ac06965eb01b36a3752337535022f19d0e8efdfc7eb38f17
#   phase2 feeds phase2_fetch.sh, which must have sha256 a5351c0b76a9a89be2d10f7fcfb45d3d0848e13c4861dd00f24117feb6d5f48b
# OUT=/Users/josephbailey/flux-diff-data/connects/<phase>-<UTC>/ must be new (mkdir, no -p). It receives:
#   stdout.txt, stderr.txt, ssh-rc.txt, utc.txt, script-sha256.txt, launcher-sha256.txt, SHA256SUMS
# It prints only the rc. Commit before reading: phase1's OUT is committed whole; for phase2, SHA256SUMS,
# ssh-rc.txt, stderr.txt and utc.txt are committed, and stdout.txt stays local under its committed sha.
# Nothing is written on NERSC. The remote command is exactly "bash -s".
set -u
[ "$#" -ge 1 ] && [ "$#" -le 2 ] || { echo "REFUSED: usage: connect.sh phase1|phase2 [--check-only]"; exit 2; }
case "$1" in
  phase1) SCRIPT=phase1_list.sh;   WANT=de39b9ac4f3f8867ac06965eb01b36a3752337535022f19d0e8efdfc7eb38f17; WALL=120 ;;
  phase2) SCRIPT=phase2_fetch.sh;  WANT=a5351c0b76a9a89be2d10f7fcfb45d3d0848e13c4861dd00f24117feb6d5f48b; WALL=300 ;;
  *) echo "REFUSED: usage: connect.sh phase1|phase2 [--check-only]"; exit 2 ;;
esac
[ "$#" -eq 1 ] || [ "$2" = --check-only ] || { echo "REFUSED: usage: connect.sh phase1|phase2 [--check-only]"; exit 2; }
HERE=$(cd "$(dirname "$0")" && pwd) || { echo "REFUSED: cannot resolve script dir"; exit 2; }
S="$HERE/$SCRIPT"
GOT=$(shasum -a 256 "$S" 2>/dev/null | cut -d' ' -f1)
[ "$GOT" = "$WANT" ] || { echo "REFUSED: $SCRIPT sha256 is '$GOT', not the fenced $WANT"; exit 2; }
[ "$(command -v ssh)" = /usr/bin/ssh ] || { echo "REFUSED: ssh is not /usr/bin/ssh"; exit 2; }
# power: AC, or battery >= 40% with the lid open; anything unreadable refuses
batt=$(pmset -g batt) || { echo "REFUSED: pmset failed"; exit 2; }
case "$batt" in
  "Now drawing from 'AC Power'"*) ;;
  *) pct=$(printf '%s\n' "$batt" | sed -n 's/.*[[:space:]]\([0-9][0-9]*\)%;.*/\1/p' | head -1)
     [[ "$pct" =~ ^[0-9]+$ ]] || { echo "REFUSED: battery level unreadable"; exit 2; }
     lid=$(ioreg -r -k AppleClamshellState -d 1 | sed -n 's/.*"AppleClamshellState" = \([A-Za-z]*\).*/\1/p' | head -1)
     [ "$lid" = No ] || { echo "REFUSED: on battery and the lid is closed or unreadable ($lid)"; exit 2; }
     [ "$pct" -ge 40 ] || { echo "REFUSED: on battery at $pct%, under 40%"; exit 2; } ;;
esac
# cert: at least 600 s left
end=$(TZ=UTC ssh-keygen -L -f "$HOME/.ssh/nersc-cert.pub" 2>/dev/null | sed -n 's/^ *Valid: from [^ ]* to \([0-9T:-]*\)$/\1/p')
[[ "$end" =~ ^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}$ ]] || { echo "REFUSED: the NERSC cert could not be read"; exit 4; }
left=$(( $(TZ=UTC date -j -f %Y-%m-%dT%H:%M:%S "$end" +%s) - $(date -u +%s) ))
[ "$left" -ge 600 ] || { echo "REFUSED: the NERSC cert has $left s left, under 600"; exit 4; }
echo "cert: valid to ${end}Z, $left s left; $SCRIPT sha256 ok"
[ "$#" -eq 2 ] && { echo "check-only: gates pass; remote command: bash -s < $SCRIPT"; exit 0; }
TS=$(date -u +%Y%m%dT%H%M%SZ); OUT=/Users/josephbailey/flux-diff-data/connects/$1-$TS
mkdir "$OUT" || { echo "REFUSED: could not create $OUT (its parent must exist; OUT must be new)"; exit 3; }
echo "OUT=$OUT"
echo "$GOT  $SCRIPT" > "$OUT/script-sha256.txt" || exit 3
shasum -a 256 "$0" > "$OUT/launcher-sha256.txt" || exit 3
echo "start $(date -u +%FT%TZ)" > "$OUT/utc.txt" || exit 3
# local wall: perl's alarm survives the exec, and SIGALRM ends ssh
perl -e 'alarm shift; exec @ARGV or exit 127' "$WALL" /usr/bin/ssh -o ControlPath=none -o ConnectTimeout=20 \
  -o BatchMode=yes -o LogLevel=ERROR -o ServerAliveInterval=15 saul.nersc.gov "bash -s" \
  < "$S" > "$OUT/stdout.txt" 2> "$OUT/stderr.txt"
rc=$?
echo "ssh rc=$rc" > "$OUT/ssh-rc.txt"
echo "end $(date -u +%FT%TZ)" >> "$OUT/utc.txt"
(cd "$OUT" && shasum -a 256 stdout.txt stderr.txt ssh-rc.txt utc.txt script-sha256.txt launcher-sha256.txt > SHA256SUMS) || exit 3
echo "ssh_rc=$rc (output not shown: commit OUT first)"
exit "$rc"
