#!/bin/bash
# KI-108 closing connects (ruling (b), MILESTONE 2026-12-22T18:00Z, owner eav139): the fleet launcher for the two
# read-only login connects of cov2d's two-connect class (2026-12-20), each sent as `bash -s`:
#   meta: ki108_meta.sh (metadata only: readlink -f on opt/lib/*.so, readelf -d on the two binaries);
#   read: ki108_remote.sh (the content read), only after cov2d has count-checked and pinned meta's committed OUT.
#   connect_ki108.sh <sha256 of this file named in the GO> <cov2d window token> <meta|read> [--check-only]
# Runs only on the director's GO for THIS file's sha, inside cov2d's held window (the token must be in the lock).
# Gates, in order (any failure: REFUSED, nothing connects):
#   1. usage (the phase is meta or read); this file's sha256 == the GO sha;
#   2. EAV139_EXEMPT_JOBS is not set at all (nothing is submitted);
#   3. the token's form, and `token=<TOKEN>` is a whole line of cov2d's window.lock;
#   4. the phase's remote script is copied once to a private snapshot and that copy's sha256 == the phase's pin
#      (PIN_META or PIN_READ; only the copy is sent);
#   5. the desk's cert validity file (hub/nersc-cert-validity.txt; this launcher never reads the cert itself)
#      gives an end at least WALL + 900 s away.
# --check-only stops after the gates. Otherwise OUT=$OUTROOT/ki108-<phase>-<UTC>/ gets s.out, s.err, s-rc.txt, utc.txt,
# window.txt, script-sha256.txt, launcher-sha256.txt, remote-commands.txt. The OUT is committed unread; cov2d's
# count-only check comes before anyone reads it.
set -u
umask 077
# --- environment-bound constants
SSH=/usr/bin/ssh
LOCK=/home/agent/.cov2d/window.lock
VALIDITY=/home/agent/director-tools/hub/nersc-cert-validity.txt
CERT=/Users/josephbailey/.ssh/nersc-cert.pub
KEY=/Users/josephbailey/.ssh/nersc
NUSER=josephrb
HOST_L=saul.nersc.gov
OUTROOT=/home/agent/lr-runs/eav139-ki108
SNAPROOT=/home/agent/.fleet-snap/ki108-snap
WALL=420
PIN_META=ccb8c3bb8e5edce1b3b8bf35ff31d85f530b82f5a38e0f620c6c241abdf9cda6
PIN_READ=60d69efcb2348e3cc49d77cb60e0a1323f0872023406b9cc3f53801892c2930e
# ---
HERE=$(cd "$(dirname "$0")" && pwd -P) || { echo "REFUSED: script dir"; exit 2; }
SELF=$HERE/$(basename "$0")
GOSHA=${1:-}; TOKEN=${2:-}; PHASE=${3:-}; CHECK=${4:-}
{ [ "$#" -eq 3 ] || { [ "$#" -eq 4 ] && [ "$CHECK" = --check-only ]; }; } \
  || { echo "REFUSED: usage: connect_ki108.sh <sha> <token> <meta|read> [--check-only]"; exit 2; }
case "$PHASE" in
  meta) SCRIPT=$HERE/ki108_meta.sh; SNAME=ki108_meta.sh; PIN=$PIN_META ;;
  read) SCRIPT=$HERE/ki108_remote.sh; SNAME=ki108_remote.sh; PIN=$PIN_READ ;;
  *) echo "REFUSED: usage: the phase is meta or read, not [$PHASE]"; exit 2 ;;
esac
[[ "$GOSHA" =~ ^[0-9a-f]{64}$ ]] || { echo "REFUSED: the GO sha is not 64 hex"; exit 2; }
me=$(sha256sum -- "$SELF") || { echo "REFUSED: cannot hash this launcher"; exit 2; }
[ "${me%% *}" = "$GOSHA" ] || { echo "REFUSED: this launcher is ${me%% *}, not the GO's $GOSHA"; exit 2; }
[ -z "${EAV139_EXEMPT_JOBS+x}" ] || { echo "REFUSED: EAV139_EXEMPT_JOBS is set (this connect submits nothing; unset it)"; exit 2; }
[[ "$TOKEN" =~ ^ACK-COV2D-[A-Z0-9-]+$ ]] || { echo "REFUSED: the token is not a cov2d ack token"; exit 2; }
[ -f "$LOCK" ] && [ ! -L "$LOCK" ] && /usr/bin/grep -qx "token=$TOKEN" "$LOCK" \
  || { echo "REFUSED: no held cov2d window with token $TOKEN"; exit 3; }
[[ "$PIN" =~ ^[0-9a-f]{64}$ ]] || { echo "REFUSED: PIN is not filled"; exit 3; }
[ -x "$SSH" ] || { echo "REFUSED: no $SSH"; exit 3; }
for d in "${SNAPROOT%/*}" "$SNAPROOT"; do
  [ -e "$d" ] || [ -L "$d" ] || /bin/mkdir -m 0700 "$d" || { echo "REFUSED: cannot create $d"; exit 3; }
  [ -d "$d" ] && [ ! -L "$d" ] && [ "$(stat -c '%u %a' -- "$d")" = "$(id -u) 700" ] \
    || { echo "REFUSED: $d is not a private (0700, mine, not a link) directory"; exit 3; }
done
SNAPDIR=$(/usr/bin/mktemp -d "$SNAPROOT/k.XXXXXX") || { echo "REFUSED: mktemp -d"; exit 3; }
trap 'rm -rf -- "${SNAPDIR:?}"' EXIT
SNAP=$SNAPDIR/s.sh
[ -f "$SCRIPT" ] && [ ! -L "$SCRIPT" ] || { echo "REFUSED: $SCRIPT is not a regular file"; exit 3; }
cat -- "$SCRIPT" > "$SNAP" || { echo "REFUSED: cannot copy $SCRIPT"; exit 3; }
s=$(sha256sum -- "$SNAP") || { echo "REFUSED: cannot hash the snapshot"; exit 3; }
[ "${s%% *}" = "$PIN" ] || { echo "REFUSED: $SNAME is ${s%% *}, not the pinned $PIN"; exit 3; }
v=$(head -n 1 -- "$VALIDITY" 2>/dev/null) || v=
[[ "$v" =~ ^([0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2})Z(\ |$) ]] || { echo "REFUSED: cannot read the cert end from $VALIDITY"; exit 4; }
end=$(date -u -d "${BASH_REMATCH[1]}:00Z" +%s) && now=$(date -u +%s) || { echo "REFUSED: date failed"; exit 4; }
left=$(( end - now ))
[ "$left" -ge $(( WALL + 900 )) ] || { echo "REFUSED: the cert has $left s left (desk file), under $(( WALL + 900 ))"; exit 4; }
echo "gates passed: launcher $GOSHA, phase $PHASE, script $SNAME $PIN, token $TOKEN, cert ${left}s (desk file)"
[ "$CHECK" = --check-only ] && { echo "check-only: no connect made"; exit 0; }
TS=$(date -u +%Y%m%dT%H%M%SZ); OUT=$OUTROOT/ki108-$PHASE-$TS
mkdir -p -- "$OUTROOT" && mkdir -- "$OUT" || { echo "REFUSED: could not create $OUT"; exit 3; }
RCMD="exec env -i PATH=/usr/bin:/bin HOME=/tmp timeout -k 10 300 nice -n 19 bash -s"
{ echo "$GOSHA  connect_ki108.sh" > "$OUT/launcher-sha256.txt" && echo "$PIN  $SNAME" > "$OUT/script-sha256.txt" \
  && echo "s $HOST_L $RCMD" > "$OUT/remote-commands.txt" && echo "token $TOKEN" > "$OUT/window.txt" \
  && echo "start $(date -u +%FT%TZ)" > "$OUT/utc.txt"; } || { echo "REFUSED: could not write the OUT records under $OUT"; exit 3; }
timeout -k 10 "$WALL" "$SSH" -F /dev/null -T -o ControlPath=none -o BatchMode=yes \
  -o ConnectTimeout=20 -o ServerAliveInterval=15 -o ServerAliveCountMax=8 -o LogLevel=ERROR \
  -o ProxyJump=none -o ProxyCommand=none -o ForwardAgent=no \
  -o User="$NUSER" -o IdentityFile="$KEY" -o CertificateFile="$CERT" -o IdentitiesOnly=yes "$HOST_L" "$RCMD" \
  < "$SNAP" > "$OUT/s.out" 2> "$OUT/s.err"
rc=$?
echo "$rc" > "$OUT/s-rc.txt" || { echo "STEP RECORD FAILED: could not write s-rc.txt (ssh rc $rc)"; exit 5; }
echo "end $(date -u +%FT%TZ) rc=$rc" >> "$OUT/utc.txt"
echo "OUT $OUT ssh_rc=$rc (output not shown: commit the OUT unread; cov2d count-checks it first)"
exit "$rc"
