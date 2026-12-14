#!/bin/bash
# cov2d's T0-fix STAGE connect (ruling A): one attached ssh to a saul login node that runs stage_nullsF_login.py
# (pinned below), which copies the 4 F-null rho files from /pscratch/sd/j/josephrb/s5p-20260926/ratios/nullsF/ to the
# fresh /pscratch/sd/j/josephrb/fs4-stage-20261210/ratios/nullsF/ by remote.py's stage (O_NOATIME, O_EXCL, link, no
# overwrite), sha-checked against the committed F-null JSONs. Gates and ssh argv as fs4_full_fetch.sh 60060d89.
# Usage: bash fs4_stage_connect.sh TOKEN OUTDIR
# Fails closed before any contact unless the window lock holds token=TOKEN with a future launch_by, the NERSC cert has
# >= 1500 s left, OUTDIR does not exist, and the script's private snapshot hashes to SCRIPT_SHA. The bytes sent are the
# hashed bytes (the snapshot, on stdin). stdout -> OUTDIR/s.out, stderr -> OUTDIR/s.err. PASS = ssh rc 0 and the last
# stdout line 'FS4-STAGE-NULLSF DONE files=4 bytes=157927 ...'; else exit 6 (or the ssh rc).
set -u
TOKEN=${1:?token}; OUTDIR=${2:?outdir}
LOCK=/Users/josephbailey/.cov2d/window.lock; CERT=/Users/josephbailey/.ssh/nersc-cert.pub
SCRIPT=/Users/josephbailey/cov2d-ops/scratchpad-20261210/fs4-stage-nullsF/stage_nullsF_login.py
SCRIPT_SHA=46583f5417c98931f355409c484133723177277d4fc59242e01d940433295258
RCMD='exec timeout -k 10 600 env -i PATH=/usr/bin:/bin LC_ALL=C nice -n 19 /usr/bin/python3 -I -B -S -'
[[ $TOKEN =~ ^ACK-COV2D-FS4STAGE-[0-9]{8}T[0-9]{6}Z$ ]] || { echo "REFUSED: token $TOKEN"; exit 3; }
/usr/bin/grep -qx "token=$TOKEN" "$LOCK" 2>/dev/null || { echo "REFUSED: no lock for $TOKEN"; exit 3; }
lb=$(/usr/bin/sed -n 's/^launch_by_utc=//p' "$LOCK"); now=$(date -u +%Y-%m-%dT%H:%M:%SZ)
[[ $lb =~ ^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$ ]] && [[ "$lb" > "$now" ]] || { echo "REFUSED: launch_by $lb vs now $now"; exit 3; }
end=$(TZ=UTC /usr/bin/ssh-keygen -L -f "$CERT" 2>/dev/null | /usr/bin/sed -n 's/^ *Valid: from [^ ]* to \([0-9T:-]*\)$/\1/p')
[[ $end =~ ^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}$ ]] || { echo "REFUSED: cert unreadable"; exit 3; }
left=$(( $(TZ=UTC date -j -f %Y-%m-%dT%H:%M:%S "$end" +%s) - $(date -u +%s) ))
[ "$left" -ge 1500 ] || { echo "REFUSED: cert has $left s left"; exit 3; }
[ ! -e "$OUTDIR" ] || { echo "REFUSED: $OUTDIR exists"; exit 3; }
base=$(/usr/bin/getconf DARWIN_USER_TEMP_DIR) && [ -d "$base" ] && [ ! -L "${base%/}" ] || { echo "REFUSED: no private temp base"; exit 3; }
SNAP=
trap '[ -n "$SNAP" ] && /bin/rm -f "$SNAP/s.py" && /bin/rmdir "$SNAP"' EXIT
trap 'exit 3' INT TERM HUP
SNAP=$(/usr/bin/mktemp -d "${base%/}/fs4stage.XXXXXX") || { echo "REFUSED: mktemp"; exit 3; }
/bin/cp "$SCRIPT" "$SNAP/s.py" || { echo "REFUSED: snapshot"; exit 3; }
got=$(/usr/bin/shasum -a 256 "$SNAP/s.py" | /usr/bin/cut -d' ' -f1)
[ "$got" = "$SCRIPT_SHA" ] || { echo "REFUSED: script sha $got is not $SCRIPT_SHA"; exit 3; }
mkdir -p "$OUTDIR" || exit 3
printf '%s\n' "$RCMD" > "$OUTDIR/command.txt"
printf '%s  stage_nullsF_login.py (sent bytes)\n' "$got" > "$OUTDIR/script-sha256.txt"
printf 'token %s\ncert valid to %sZ (%s s left)\nssh argv: /usr/bin/ssh -o ControlPath=none -o BatchMode=yes -o ServerAliveInterval=15 -o ServerAliveCountMax=8 saul.nersc.gov <command.txt> < <snapshot>\n' "$TOKEN" "$end" "$left" > "$OUTDIR/preflight.txt"
t0=$(date -u +%FT%TZ)
/usr/bin/ssh -o ControlPath=none -o BatchMode=yes -o ServerAliveInterval=15 -o ServerAliveCountMax=8 saul.nersc.gov "$RCMD" < "$SNAP/s.py" > "$OUTDIR/s.out" 2> "$OUTDIR/s.err"; rc=$?
echo "start=$t0 end=$(date -u +%FT%TZ) ssh_rc=$rc" > "$OUTDIR/rc.txt"
last=$(/usr/bin/tail -n 1 "$OUTDIR/s.out")
echo "pass-check: ssh_rc=$rc last=$last" | /usr/bin/tee "$OUTDIR/pass-check.txt"
[ "$rc" -eq 0 ] || exit "$rc"
[[ $last == "FS4-STAGE-NULLSF DONE files=4 bytes=157927 "* ]] || { echo "STAGE NOT PASS"; exit 6; }
echo "STAGE PASS"; exit 0
