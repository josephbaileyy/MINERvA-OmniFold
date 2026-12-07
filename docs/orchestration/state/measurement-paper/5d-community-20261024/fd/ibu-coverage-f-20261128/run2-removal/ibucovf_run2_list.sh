#!/bin/bash
# IBUCOV-F close-out: ONE read-only listing connect of /pscratch/sd/j/josephrb/ibucov-f-run2 (the director's rulings,
# 2026-12-07). ONE ssh to saul.nersc.gov (a Perlmutter login node, pscratch only; no CFS path is named or read) runs
# ibucovf_run2_list.py from stdin under env -i, timeout, nice 19 and ionice idle. lstat, scandir and readlink only:
# no file is opened, nothing is written on NERSC. Directory reads move the atime of each directory listed, all inside
# ibucov-f-run2/; no file's atime moves.
# usage: ibucovf_run2_list.sh [--check-only]   (--check-only: the local gates only; no OUT, no connect)
# OUT = /Users/josephbailey/ibucov-data/connects/run2-list-<UTC>, created here and must not exist. Commit it unread.
# Exit codes: 0 OK; 2 usage or power; 3 a local gate; 4 the cert; 6 the connect; 7 the output check.
umask 077
set -C
[ "$#" -eq 0 ] || { [ "$#" -eq 1 ] && [ "$1" = --check-only ]; } || { echo "REFUSED: usage: ibucovf_run2_list.sh [--check-only]"; exit 2; }
[ "$(command -v ssh)" = /usr/bin/ssh ] || { echo "REFUSED: ssh is not /usr/bin/ssh"; exit 2; }
batt=$(pmset -g batt) || { echo "REFUSED: pmset failed"; exit 2; }
case "$batt" in "Now drawing from 'AC Power'"*) ;; *) echo "REFUSED: not on AC power"; exit 2 ;; esac
lid=$(ioreg -r -k AppleClamshellState -d 4) || { echo "REFUSED: ioreg failed"; exit 2; }
case "$lid" in *'"AppleClamshellState" = No'*) ;; *) echo "REFUSED: the lid is not open"; exit 2 ;; esac
PY3=/Users/josephbailey/miniconda3/bin/python3
[ -x "$PY3" ] || { echo "REFUSED: $PY3"; exit 3; }
D=$(cd "$(dirname "$0")" && pwd -P) || { echo "REFUSED: script directory"; exit 3; }
PY=$D/ibucovf_run2_list.py
PY_SHA=5f3949b23cb672f4787716a0d436fe1577b7186ba89d8d36d22831b94c7fd3d9
s=$(shasum -a 256 "$PY") && [ "${s%% *}" = "$PY_SHA" ] || { echo "REFUSED: ibucovf_run2_list.py is not $PY_SHA"; exit 3; }
SELF=$(shasum -a 256 "$0" | cut -d' ' -f1) || { echo "REFUSED: self hash"; exit 3; }
left=$(TZ=UTC ssh-keygen -L -f "$HOME/.ssh/nersc-cert.pub" 2>/dev/null) || { echo "REFUSED: the cert could not be read"; exit 4; }
left=$(printf '%s\n' "$left" | "$PY3" -I -B -c '
import re, sys, calendar, time
m = re.search(r"Valid: from \S+ to (\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d)", sys.stdin.read())
print(int(calendar.timegm(time.strptime(m.group(1), "%Y-%m-%dT%H:%M:%S")) - time.time()) if m else -1)')
[ "$left" -gt 1800 ] 2>/dev/null || { echo "REFUSED: the cert has under 30 min left ($left s)"; exit 4; }
echo "local gates passed: list $PY_SHA, driver $SELF, cert $left s left"
[ "$#" -eq 0 ] || exit 0
OUT=/Users/josephbailey/ibucov-data/connects/run2-list-$(date -u +%Y%m%dT%H%M%SZ)
mkdir "$OUT" || { echo "REFUSED: $OUT exists or cannot be created"; exit 3; }
echo "OUT=$OUT"
date -u +%FT%TZ > "$OUT/start_utc.txt"
echo "list $PY_SHA driver $SELF root /pscratch/sd/j/josephrb/ibucov-f-run2 host saul.nersc.gov" > "$OUT/code.txt"
caffeinate -i ssh -o ControlPath=none -o ConnectTimeout=20 -o BatchMode=yes -o LogLevel=ERROR -o ServerAliveInterval=60 \
    saul.nersc.gov "env -i PATH=/usr/bin:/bin timeout 900 nice -n 19 ionice -c 3 /usr/bin/python3 -I -B -" \
    < "$PY" > "$OUT/raw.tsv" 2> "$OUT/raw.err"
rc=$?
date -u +%FT%TZ > "$OUT/end_utc.txt"
echo "ssh_rc=$rc" > "$OUT/ssh-rc.txt"
[ "$rc" -eq 0 ] || { echo "REFUSED: the connect returned $rc (see raw.err)"; exit 6; }
"$PY3" -I -B "$PY" check "$OUT/raw.tsv" "$OUT/summary.json" > "$OUT/check.txt" 2>&1 \
    || { echo "REFUSED: the output check failed (see check.txt)"; exit 7; }
(cd "$OUT" && shasum -a 256 code.txt start_utc.txt end_utc.txt ssh-rc.txt raw.tsv raw.err summary.json check.txt > SHA256SUMS)
echo "IBUCOV-F run2 listing OK: $(date -u +%FT%TZ)"
