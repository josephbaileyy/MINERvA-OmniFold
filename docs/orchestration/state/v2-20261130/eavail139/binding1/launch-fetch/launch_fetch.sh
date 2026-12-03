#!/bin/bash
# EAVAIL139 binding 1: the fetch launcher (the director, 12-02). It adds ONE pre-step in front of the bound fetch:
#   the job's sacct row, printed verbatim; anything but one "62487548|eav139_b1|COMPLETED|0:0" row is a STOP, and
#   nothing else is read. Only then does it run the bound eavail139_b1_connect.sh (cdbda35e) in fetch mode, unchanged.
# It lives OUTSIDE the M worktree: an untracked file there would trip the connect's own clean-tree gate.
#   launch_fetch.sh WT OUT      WT = the worktree at M; OUT must not exist (the pre-step writes OUT.pre)
# Exit codes: 2 usage; 3 a local gate; 4 the cert; 6 the pre-step's connect; 9 the job is not COMPLETED 0:0;
#             otherwise the bound connect's own code.
umask 077
set -u
JID=62487548
NAME=eav139_b1
M=d5bb450838ffc98e2862a8a705644ee4c700fbec
CONNECT_SHA=cdbda35e1a551b018d8024763179597e55509a9045e5fd20424aeae5ccb629ab
B=docs/orchestration/state/v2-20261130/eavail139/binding1
HOST=saul.nersc.gov
SSH=(ssh -o ControlPath=none -o ConnectTimeout=20 -o BatchMode=yes -o LogLevel=ERROR)
RB=(/usr/bin/env -i PATH=/usr/bin:/bin HOME=/tmp /bin/bash --noprofile --norc -c)

refuse() { echo "REFUSED: $2"; exit "$1"; }
[ "$#" -eq 2 ] || refuse 2 "usage: launch_fetch.sh WT OUT"
WT=$1; OUT=$2; PRE=$OUT.pre
: "${EAV139_LOG:?EAV139_LOG is required}" "${EAV139_COV2D_ACK:?EAV139_COV2D_ACK is required}"

# --- local gates, before any connect
[ "$(git -C "$WT" rev-parse HEAD)" = "$M" ] || refuse 3 "the worktree is not at M"
st=$(git -C "$WT" status --porcelain) || refuse 3 "git status failed"
[ -z "$st" ] || refuse 3 "the worktree is dirty: ${st:0:200}"
s=$(shasum -a 256 "$WT/$B/eavail139_b1_connect.sh") || refuse 3 "the connect's sha256"
[ "${s%% *}" = "$CONNECT_SHA" ] || refuse 3 "the connect is not $CONNECT_SHA (${s%% *})"
[ ! -e "$OUT" ] && [ ! -e "$PRE" ] || refuse 3 "OUT or OUT.pre exists"
TZ=UTC ssh-keygen -L -f "$HOME/.ssh/nersc-cert.pub" > "$OUT.cert" 2>&1 || refuse 4 "the NERSC cert could not be read"
left=$(python3 -I -B -c '
import re, sys, calendar, time
m = re.search(r"Valid: from \S+ to (\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d)", open(sys.argv[1]).read())
print(int(calendar.timegm(time.strptime(m.group(1), "%Y-%m-%dT%H:%M:%S")) - time.time()))' "$OUT.cert") \
    || refuse 4 "the NERSC cert could not be parsed"
[ "$left" -gt 1800 ] 2>/dev/null || refuse 4 "the NERSC cert has under 1800 s left ($left)"
echo "launch-fetch local gates passed: M $M, connect $CONNECT_SHA, job $JID, ack $EAV139_COV2D_ACK, cert ${left} s left"

# --- the pre-step: the job's sacct row, before anything else is read
mkdir "$PRE" || refuse 3 "cannot create $PRE"
date -u +%FT%TZ > "$PRE/start_utc.txt"
"${SSH[@]}" "$HOST" "${RB[*]} \"sacct -X -n -P -j $JID -o JobID,JobName,State,ExitCode,Start,End,Elapsed\"" \
    < /dev/null > "$PRE/sacct-pre.txt" 2> "$PRE/sacct-pre.err" || refuse 6 "the pre-step sacct failed; see $PRE/sacct-pre.err"
date -u +%FT%TZ > "$PRE/end_utc.txt"
echo "=== sacct -X -n -P -j $JID (verbatim) ==="
cat "$PRE/sacct-pre.txt"
echo "=== end ==="
python3 -I -B -c '
import sys
rows = [l.split("|") for l in open(sys.argv[1]).read().splitlines() if l.strip()]
ok = len(rows) == 1 and len(rows[0]) == 7 and rows[0][0] == sys.argv[2] and rows[0][1] == sys.argv[3] \
    and rows[0][2] == "COMPLETED" and rows[0][3] == "0:0"
sys.exit(0 if ok else 1)' "$PRE/sacct-pre.txt" "$JID" "$NAME" \
    || refuse 9 "job $JID is not one COMPLETED 0:0 $NAME row; send the row above to the director and stop"
echo "pre-step: job $JID COMPLETED 0:0"

# --- the bound fetch, unchanged
cd "$WT" || refuse 3 "cd $WT"
exec bash "$B/eavail139_b1_connect.sh" fetch "$JID" "$OUT" "$M"
