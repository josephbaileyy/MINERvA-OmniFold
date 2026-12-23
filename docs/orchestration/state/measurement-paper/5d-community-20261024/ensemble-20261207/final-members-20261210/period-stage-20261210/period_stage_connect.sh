#!/bin/bash
# cov2d's PERIOD STAGE connect (GO DIR-GO-PERIODSTAGE-20261210; LR's PERIOD-STAGE-SPEC.md 44ac9a21). Two attached ssh
# calls to saul login nodes: (1) stage_periods_login.py (pinned) stages the 3 files into the NEW
# /pscratch/sd/j/josephrb/ensemble-stage-20261208/inputs-periods; (2) ONLY on STAGE PASS, meta_ls.sh (pinned) prints the
# spec's ls -la and META line. Gates and ssh argv as fs4_stage_connect.sh dc2ca91f.
# Usage: bash period_stage_connect.sh TOKEN OUTDIR
# Fails closed before any contact unless the window lock holds token=TOKEN with a future launch_by, the NERSC cert has
# >= 1500 s left, OUTDIR does not exist, and both private snapshots hash to their pins. The bytes sent are the hashed
# bytes. Outputs: OUTDIR/{s.out,s.err,m.out,m.err,rc.txt,pass-check.txt,RECEIPT.txt}. RECEIPT.txt is assembled
# mechanically: the RECEIPT lines of s.out, one META<TAB><the meta line>, then the ls block.
# PASS = ssh 0 and last line 'PERIOD-STAGE DONE files=3 bytes=1576901832' (else exit 6, or the ssh rc), then
# ssh 0 for step 2 with '== ls rc 0', '== meta rc 0' and exactly one meta line (else exit 7).
set -u
TOKEN=${1:?token}; OUTDIR=${2:?outdir}
LOCK=/Users/josephbailey/.cov2d/window.lock; CERT=/Users/josephbailey/.ssh/nersc-cert.pub
HERE=/Users/josephbailey/cov2d-ops/scratchpad-20261210/period-stage
SCRIPT=$HERE/stage_periods_login.py
SCRIPT_SHA=5232de67115b321649f320c9201ee95856bbf3eae98ca61a96136f3f4875a3ec
META=$HERE/meta_ls.sh
META_SHA=f8c9c2c195d2097fab6f0fd92ce204708b27f039517387d8178dbcd6cbf445a2
SSH=/usr/bin/ssh
RCMD='exec timeout -k 10 900 env -i PATH=/usr/bin:/bin LC_ALL=C nice -n 19 /usr/bin/python3 -I -B -S -'
RCMD2='exec timeout -k 10 180 env -i PATH=/usr/bin:/bin LC_ALL=C nice -n 19 /bin/bash -s'
[[ $TOKEN =~ ^ACK-COV2D-PERIODSTAGE-[0-9]{8}T[0-9]{6}Z$ ]] || { echo "REFUSED: token $TOKEN"; exit 3; }
/usr/bin/grep -qx "token=$TOKEN" "$LOCK" 2>/dev/null || { echo "REFUSED: no lock for $TOKEN"; exit 3; }
lb=$(/usr/bin/grep -A3 -x "token=$TOKEN" "$LOCK" | /usr/bin/sed -n 's/^launch_by_utc=//p'); now=$(date -u +%Y-%m-%dT%H:%M:%SZ)
[[ $lb =~ ^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$ ]] && [[ "$lb" > "$now" ]] || { echo "REFUSED: launch_by $lb vs now $now"; exit 3; }
end=$(TZ=UTC /usr/bin/ssh-keygen -L -f "$CERT" 2>/dev/null | /usr/bin/sed -n 's/^ *Valid: from [^ ]* to \([0-9T:-]*\)$/\1/p')
[[ $end =~ ^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}$ ]] || { echo "REFUSED: cert unreadable"; exit 3; }
left=$(( $(TZ=UTC date -j -f %Y-%m-%dT%H:%M:%S "$end" +%s) - $(date -u +%s) ))
[ "$left" -ge 1500 ] || { echo "REFUSED: cert has $left s left"; exit 3; }
[ ! -e "$OUTDIR" ] || { echo "REFUSED: $OUTDIR exists"; exit 3; }
base=$(/usr/bin/getconf DARWIN_USER_TEMP_DIR) && [ -d "$base" ] && [ ! -L "${base%/}" ] || { echo "REFUSED: no private temp base"; exit 3; }
SNAP=
trap '[ -n "$SNAP" ] && /bin/rm -f "$SNAP/s.py" "$SNAP/m.sh" && /bin/rmdir "$SNAP"' EXIT
trap 'exit 3' INT TERM HUP
SNAP=$(/usr/bin/mktemp -d "${base%/}/perstage.XXXXXX") || { echo "REFUSED: mktemp"; exit 3; }
/bin/cp "$SCRIPT" "$SNAP/s.py" && /bin/cp "$META" "$SNAP/m.sh" || { echo "REFUSED: snapshot"; exit 3; }
got=$(/usr/bin/shasum -a 256 "$SNAP/s.py" | /usr/bin/cut -d' ' -f1)
[ "$got" = "$SCRIPT_SHA" ] || { echo "REFUSED: script sha $got is not $SCRIPT_SHA"; exit 3; }
got2=$(/usr/bin/shasum -a 256 "$SNAP/m.sh" | /usr/bin/cut -d' ' -f1)
[ "$got2" = "$META_SHA" ] || { echo "REFUSED: meta sha $got2 is not $META_SHA"; exit 3; }
mkdir -p "$OUTDIR" || exit 3
printf '%s\n%s\n' "$RCMD" "$RCMD2" > "$OUTDIR/command.txt"
printf '%s  stage_periods_login.py (sent bytes)\n%s  meta_ls.sh (sent bytes)\n' "$got" "$got2" > "$OUTDIR/script-sha256.txt"
printf 'token %s\ncert valid to %sZ (%s s left)\nssh argv: %s -o ControlPath=none -o BatchMode=yes -o ServerAliveInterval=15 -o ServerAliveCountMax=8 saul.nersc.gov <command.txt line> < <snapshot>\n' "$TOKEN" "$end" "$left" "$SSH" > "$OUTDIR/preflight.txt"
t0=$(date -u +%FT%TZ)
$SSH -o ControlPath=none -o BatchMode=yes -o ServerAliveInterval=15 -o ServerAliveCountMax=8 saul.nersc.gov "$RCMD" < "$SNAP/s.py" > "$OUTDIR/s.out" 2> "$OUTDIR/s.err"; rc=$?
echo "start=$t0 end=$(date -u +%FT%TZ) ssh_rc=$rc" > "$OUTDIR/rc.txt"
last=$(/usr/bin/tail -n 1 "$OUTDIR/s.out")
echo "pass-check: ssh_rc=$rc last=$last" | /usr/bin/tee "$OUTDIR/pass-check.txt"
[ "$rc" -eq 0 ] || exit "$rc"
[ "$last" = "PERIOD-STAGE DONE files=3 bytes=1576901832" ] || { echo "STAGE NOT PASS"; exit 6; }
echo "STAGE PASS"
t1=$(date -u +%FT%TZ)
$SSH -o ControlPath=none -o BatchMode=yes -o ServerAliveInterval=15 -o ServerAliveCountMax=8 saul.nersc.gov "$RCMD2" < "$SNAP/m.sh" > "$OUTDIR/m.out" 2> "$OUTDIR/m.err"; rc2=$?
echo "meta start=$t1 end=$(date -u +%FT%TZ) ssh_rc=$rc2" >> "$OUTDIR/rc.txt"
nmeta=$(/usr/bin/sed -n '/^== meta$/,/^== meta rc /p' "$OUTDIR/m.out" | /usr/bin/sed '1d;$d' | /usr/bin/grep -c .)
if [ "$rc2" -ne 0 ] || ! /usr/bin/grep -qx '== ls rc 0' "$OUTDIR/m.out" || ! /usr/bin/grep -qx '== meta rc 0' "$OUTDIR/m.out" || [ "$nmeta" != 1 ]; then
  echo "meta-check: ssh_rc=$rc2 meta_lines=$nmeta: META NOT PASS" | /usr/bin/tee -a "$OUTDIR/pass-check.txt"; exit 7
fi
{ /usr/bin/grep '^RECEIPT	' "$OUTDIR/s.out"
  printf 'META\t%s\n' "$(/usr/bin/sed -n '/^== meta$/,/^== meta rc /p' "$OUTDIR/m.out" | /usr/bin/sed '1d;$d')"
  /usr/bin/sed -n '/^== ls$/,/^== ls rc /p' "$OUTDIR/m.out" | /usr/bin/sed '1d;$d'; } > "$OUTDIR/RECEIPT.txt"
nrec=$(/usr/bin/grep -c '^RECEIPT	' "$OUTDIR/RECEIPT.txt")
[ "$nrec" = 3 ] || { echo "receipt-check: $nrec RECEIPT lines: NOT PASS" | /usr/bin/tee -a "$OUTDIR/pass-check.txt"; exit 7; }
echo "meta-check: ssh_rc=0 meta_lines=1 receipt_lines=3: PASS" | /usr/bin/tee -a "$OUTDIR/pass-check.txt"
exit 0
