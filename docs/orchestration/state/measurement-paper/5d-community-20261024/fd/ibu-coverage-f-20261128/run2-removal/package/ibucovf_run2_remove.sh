#!/bin/bash
# IBUCOV-F close-out, step 3: ONE removal connect for /pscratch/sd/j/josephrb/ibucov-f-run2 (the director's order,
# 2026-12-07). ONE ssh to saul.nersc.gov (a Perlmutter login node, pscratch only; no CFS path is named or read) runs
# ibucovf_run2_remove_payload.py from stdin under env -i, timeout -k 10 900, nice 19 and ionice idle. The payload holds
# the literal-path manifest (REMOVAL-MANIFEST.tsv, checked by its sha256) and removes each listed path only if it is
# still the listed kind on the root's device and, for a file or link, the listed size: unlink or rmdir only, by
# descriptor, never recursive, no shell. It stops at the first mismatch and writes one row per path.
# usage: ibucovf_run2_remove.sh <sha256 of this script named in the GO> <cov2d window token> [--check-only]
#   The GO sha must equal this file's sha256. The token must match ^ACK-COV2D-[A-Z0-9-]+$. Before any connect, cov2d's
#   window lock must hold exactly the line `token=<token>`, and its `launch_by_utc=` line must be a UTC time not yet
#   passed (cov2d-window-guard.sh writes both).
#   --check-only runs every local gate except the window lock: no OUT, no connect.
# OUT = <OUTROOT>/run2-remove-<UTC>, created here and must not exist. Commit it. The last line prints the done,
# absent and stopped counts. A STOP (exit 8) is terminal: tell cov2d and the director; a rerun needs a new GO.
# The ssh runs under a local wall of SSH_WALL_S seconds (perl alarm; SIGALRM ends ssh), above the remote 900 + 10 s.
# Exit codes: 0 OK; 2 usage; 3 a local gate (self sha, ssh, power, lid, python, the payload pin, the window, OUT);
#   4 the cert; 6 the connect, the local wall included; 7 the output check, summary.json or SHA256SUMS;
#   8 the remover stopped at a mismatch or error (remote exit 3; its row is the last of remove.tsv).
umask 077
set -C
# --- environment-bound constants (the test rewrites only this block)
SSH=/usr/bin/ssh
PMSET=pmset
IOREG=ioreg
LOCK=/Users/josephbailey/.cov2d/window.lock
CERT=/Users/josephbailey/.ssh/nersc-cert.pub
OUTROOT=/Users/josephbailey/ibucov-data/connects
PY3=/Users/josephbailey/miniconda3/bin/python3
SSH_WALL_S=960
# --- end of the block
HOST=saul.nersc.gov
PY_SHA=bdff51c3383ac0166fe1d0d1efb2dbcdbd85452e70ab2f2a6b649e135732fba8
[ "$#" -eq 2 ] || { [ "$#" -eq 3 ] && [ "$3" = --check-only ]; } || { echo "REFUSED: usage: ibucovf_run2_remove.sh <GO sha> <window token> [--check-only]"; exit 2; }
GOSHA=$1; TOKEN=$2; FLAG=${3:-}
[[ "$GOSHA" =~ ^[0-9a-f]{64}$ ]] || { echo "REFUSED: the GO sha is not 64 hex"; exit 2; }
[[ "$TOKEN" =~ ^ACK-COV2D-[A-Z0-9-]+$ ]] || { echo "REFUSED: the token is not a cov2d ack token"; exit 2; }
D=$(cd "$(dirname "$0")" && pwd -P) || { echo "REFUSED: script directory"; exit 3; }
SELF=$(shasum -a 256 "$D/$(basename "$0")") && SELF=${SELF%% *} || { echo "REFUSED: self hash"; exit 3; }
[ "$SELF" = "$GOSHA" ] || { echo "REFUSED: this script is $SELF, not the GO's $GOSHA"; exit 3; }
[ -x "$SSH" ] || { echo "REFUSED: no $SSH"; exit 3; }
[ -x /usr/bin/perl ] || { echo "REFUSED: no /usr/bin/perl for the local wall"; exit 3; }
batt=$("$PMSET" -g batt) || { echo "REFUSED: pmset failed"; exit 3; }
case "$batt" in "Now drawing from 'AC Power'"*) ;; *) echo "REFUSED: not on AC power"; exit 3 ;; esac
lid=$("$IOREG" -r -k AppleClamshellState -d 4) || { echo "REFUSED: ioreg failed"; exit 3; }
case "$lid" in *'"AppleClamshellState" = No'*) ;; *) echo "REFUSED: the lid is not open"; exit 3 ;; esac
[ -x "$PY3" ] || { echo "REFUSED: $PY3"; exit 3; }
PY=$D/ibucovf_run2_remove_payload.py
s=$(shasum -a 256 "$PY") && [ "${s%% *}" = "$PY_SHA" ] || { echo "REFUSED: ibucovf_run2_remove_payload.py is not $PY_SHA"; exit 3; }
cert=$(TZ=UTC ssh-keygen -L -f "$CERT" 2>/dev/null) || { echo "REFUSED: the cert could not be read"; exit 4; }
left=$(printf '%s\n' "$cert" | "$PY3" -I -B -c '
import re, sys, calendar, time
m = re.search(r"Valid: from \S+ to (\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d)", sys.stdin.read())
print(int(calendar.timegm(time.strptime(m.group(1), "%Y-%m-%dT%H:%M:%S")) - time.time()) if m else -1)')
[ "$left" -gt 1800 ] 2>/dev/null || { echo "REFUSED: the cert has under 30 min left ($left s)"; exit 4; }
echo "local gates passed: payload $PY_SHA, driver $SELF, cert $left s left"
[ "$FLAG" = --check-only ] && exit 0
[ -f "$LOCK" ] && /usr/bin/grep -qx "token=$TOKEN" "$LOCK" || { echo "REFUSED: no held cov2d window with token $TOKEN"; exit 3; }
"$PY3" -I -B -c '
import re, sys, calendar, time
t = [l[len("launch_by_utc="):] for l in open(sys.argv[1]).read().splitlines() if l.startswith("launch_by_utc=")]
m = re.fullmatch(r"(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d)Z?", t[0]) if len(t) == 1 else None
sys.exit(0 if m and calendar.timegm(time.strptime(m.group(1), "%Y-%m-%dT%H:%M:%S")) > time.time() else 1)' "$LOCK" \
    || { echo "REFUSED: the window lock has no single launch_by_utc still in the future"; exit 3; }
OUT=$OUTROOT/run2-remove-$(date -u +%Y%m%dT%H%M%SZ)
mkdir "$OUT" || { echo "REFUSED: $OUT exists or cannot be created"; exit 3; }
echo "OUT=$OUT"
date -u +%FT%TZ > "$OUT/start_utc.txt"
echo "payload $PY_SHA driver $SELF token $TOKEN root /pscratch/sd/j/josephrb/ibucov-f-run2 host $HOST" > "$OUT/code.txt"
caffeinate -i /usr/bin/perl -e 'alarm shift; exec @ARGV or exit 127' "$SSH_WALL_S" \
    "$SSH" -o ControlPath=none -o ConnectTimeout=20 -o BatchMode=yes -o LogLevel=ERROR -o ServerAliveInterval=60 \
    "$HOST" "env -i PATH=/usr/bin:/bin timeout -k 10 900 nice -n 19 ionice -c 3 /usr/bin/python3 -I -B -" \
    < "$PY" > "$OUT/remove.tsv" 2> "$OUT/remove.err"
rc=$?
date -u +%FT%TZ > "$OUT/end_utc.txt"
echo "ssh_rc=$rc" > "$OUT/ssh-rc.txt"
[ "$rc" -eq 0 ] || [ "$rc" -eq 3 ] || { echo "REFUSED: the connect returned $rc (142 = the $SSH_WALL_S s local wall; see remove.err)"; exit 6; }
"$PY3" -I -B "$PY" check "$OUT/remove.tsv" "$OUT/summary.json" > "$OUT/check.txt" 2>&1 \
    || { echo "REFUSED: the output check failed (see check.txt)"; exit 7; }
(cd "$OUT" && shasum -a 256 code.txt start_utc.txt end_utc.txt ssh-rc.txt remove.tsv remove.err summary.json check.txt > SHA256SUMS) \
    || { echo "REFUSED: SHA256SUMS could not be written"; exit 7; }
counts=$("$PY3" -I -B -c '
import json, sys
s = json.load(open(sys.argv[1]))
want = (True, 0) if sys.argv[2] == "0" else (False, 1)
if (s["complete"], s["stopped"]) != want:
    sys.exit("the summary (complete %s, stopped %d) does not fit the remote exit %s" % (s["complete"], s["stopped"], sys.argv[2]))
print("done %d absent %d stopped %d of %d complete %s" % (s["done"], s["absent"], s["stopped"], s["rows"], s["complete"]))' "$OUT/summary.json" "$rc") \
    || { echo "REFUSED: summary.json unreadable or not what the remote exit says"; exit 7; }
[ "$rc" -eq 0 ] || { echo "STOPPED: the remover stopped at a mismatch: $counts; the last row of remove.tsv names it"; exit 8; }
echo "IBUCOV-F run2 removal OK: $(date -u +%FT%TZ) $counts"
