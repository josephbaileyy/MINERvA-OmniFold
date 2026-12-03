#!/bin/bash
exec 2>/dev/null   # nothing local reaches the session's stderr; after OUT exists, stderr goes to the private log
# FDBIAS V3E package (a) v2, local connector (DESIGN-v2-20261202.md section 3): one read-only ssh to saul that runs
# tid-remote.py. Usage: connect-tid.sh <sha256 of tid-remote.py named in the director's GO> <existing parent dir>
# Remote output is NEVER printed to the session. It goes to files in a new private OUT dir under the parent, and the
# local validator judges it. The session sees exactly one line:
#   TID-REFUSED <USAGE|GO-MISMATCH|BOUND-MISMATCH|NO-AC|SENT-MISMATCH|INTERNAL>
#   TID-EXIT rc=<ssh rc> transcript=<VALID|INVALID> verdict=<PASS|HEADER-ONLY|FAIL|NONE> err-bytes=<n> out=<suffix>
# The remote's Python version (validated >= 3.6) is recorded in connect.log only. On an INVALID transcript the raw
# listing.out/listing.err are moved into OUT/quarantine-do-not-read/, left out of SHA256SUMS, and marked: they are never
# read or committed (README, T6). Exit 0 only for a VALID PASS or HEADER-ONLY with ssh rc 0 and no wall expiry. It
# reads no credential file; the identity and certificate come from the user's ssh config, untouched; command-line
# options override that config for every option listed. macOS bash 3.2.
set -euo pipefail
unset CDPATH
umask 077
export LC_ALL=C
BOUND=f531579fb962bcf041108182b024882fe4d80e93e03b3df8e2b2e33d137fe9da      # sha256 of tid-remote.py
VBOUND=a8da465a40061102ac201fddbb950fb7338c3fd3b9c2e07cbe991d52f93a3de3     # sha256 of validate-tid.py
RUNAS='exec timeout -k 10 120 env -i PATH=/usr/bin:/bin LC_ALL=C /usr/bin/python3 -I -B -S -'
HOST=saul.nersc.gov
WALL=180
OUT=
SPID=
trap 'echo "TID-REFUSED INTERNAL"; [ -n "$SPID" ] && kill -KILL -- "-$SPID" 2>/dev/null; exit 4' ERR
refuse() { trap - ERR; echo "TID-REFUSED $1"; exit 3; }
# sha_of <file>: its sha256, or a nonzero status (the producer's status is checked, and the digest's form)
sha_of() {
  local out
  out=$(/usr/bin/shasum -a 256 "$1") || return 1
  out=${out%% *}
  [[ $out =~ ^[0-9a-f]{64}$ ]] || return 1
  printf '%s' "$out"
}

[ $# -eq 2 ] || refuse USAGE
GO=$1; PARENT=$2
[[ $GO =~ ^[0-9a-f]{64}$ ]] || refuse USAGE
[ -d "$PARENT" ] || refuse USAGE
if [ -n "${TID_CONNECT_WALL+set}" ]; then   # the harness may only SHORTEN the wall: an integer 1..180, else refused
  [[ $TID_CONNECT_WALL =~ ^[1-9][0-9]{0,2}$ ]] && [ "$TID_CONNECT_WALL" -le 180 ] || refuse USAGE
  WALL=$TID_CONNECT_WALL
fi
HERE=$(cd "$(dirname "$0")" && pwd)
OUT=$(/usr/bin/mktemp -d "$PARENT/out-tid.XXXXXX")
LOG=$OUT/connect.log
: > "$LOG"
exec 2>>"$LOG"     # from here every local stderr (job notices included) goes to the private log, never the session
HAVE=$(sha_of "$HERE/tid-remote.py") || refuse INTERNAL
[ "$GO" = "$HAVE" ] || refuse GO-MISMATCH
[ "$BOUND" = "$HAVE" ] || refuse BOUND-MISMATCH
VHAVE=$(sha_of "$HERE/validate-tid.py") || refuse INTERNAL
[ "$VBOUND" = "$VHAVE" ] || refuse BOUND-MISMATCH
if ! P=$(pmset -g batt); then refuse NO-AC; fi
printf '%s\n' "$P" | /usr/bin/grep -qx "Now drawing from 'AC Power'" || refuse NO-AC
/bin/cp "$HERE/tid-remote.py" "$OUT/remote-command.txt"
/bin/cp "$HERE/validate-tid.py" "$OUT/validator.py"
/bin/chmod 0600 "$OUT/remote-command.txt" "$OUT/validator.py"
SENT=$(sha_of "$OUT/remote-command.txt") || refuse INTERNAL
[ "$SENT" = "$BOUND" ] || refuse SENT-MISMATCH
VSENT=$(sha_of "$OUT/validator.py") || refuse INTERNAL
[ "$VSENT" = "$VBOUND" ] || refuse SENT-MISMATCH

echo "local-utc-start $(date -u +%FT%TZ) remote-sha256 $BOUND host $HOST wall ${WALL}s" >> "$LOG"
# ssh in its own process group (perl setpgrp, refused if it fails), so the wall can signal the whole group
/usr/bin/perl -e 'setpgrp(0, 0) or exit 126; exec @ARGV or exit 127' ssh -T -o BatchMode=yes -o ControlMaster=no \
  -o ControlPath=none -o ClearAllForwardings=yes -o ForwardAgent=no -o ForwardX11=no -o RequestTTY=no \
  -o PermitLocalCommand=no -o ProxyCommand=none -o ProxyJump=none -o HostName=$HOST -o ConnectTimeout=30 \
  -o ServerAliveInterval=10 -o ServerAliveCountMax=3 -o StrictHostKeyChecking=yes -o UpdateHostKeys=no \
  $HOST "$RUNAS" < "$OUT/remote-command.txt" > "$OUT/listing.out" 2> "$OUT/listing.err" &
SPID=$!
EXPIRED=0
i=0
while kill -0 "$SPID" 2>/dev/null; do
  if [ "$i" -ge "$WALL" ]; then
    EXPIRED=1
    kill -TERM -- "-$SPID" 2>/dev/null || true
    echo "wall-kill term $(date -u +%FT%TZ) after ${WALL}s" >> "$LOG"
    j=0
    while kill -0 -- "-$SPID" 2>/dev/null && [ "$j" -lt 10 ]; do sleep 1; j=$((j + 1)); done
    if kill -0 -- "-$SPID" 2>/dev/null; then       # any member of ssh's process group still alive
      kill -KILL -- "-$SPID" 2>/dev/null || true
      echo "wall-kill kill $(date -u +%FT%TZ) after 10s more" >> "$LOG"
    fi
    break
  fi
  sleep 1; i=$((i + 1))
done
RC=0
wait "$SPID" 2>/dev/null || RC=$?
SPID=
echo "$RC" > "$OUT/ssh-rc.txt"
echo "local-utc-end $(date -u +%FT%TZ) ssh-rc $RC" >> "$LOG"

if [ "$EXPIRED" -ne 0 ]; then
  echo "wall-expired: the transcript is not judged" >> "$LOG"
  J="transcript=INVALID verdict=NONE remote-python=NONE"
elif R2=$(sha_of "$OUT/remote-command.txt") && V2=$(sha_of "$OUT/validator.py") && [ "$R2" = "$BOUND" ] && [ "$V2" = "$VBOUND" ]; then
  J=$(/usr/bin/python3 -I -B -S "$OUT/validator.py" "$OUT" 2>>"$LOG") || J="transcript=INVALID verdict=NONE remote-python=NONE"
else
  echo "sent-copy-changed" >> "$LOG"
  J="transcript=INVALID verdict=NONE remote-python=NONE"
fi
if [[ $J =~ ^(transcript=VALID\ verdict=(PASS|HEADER-ONLY|FAIL))\ remote-python=([0-9]+\.[0-9]+)$ ]]; then
  PY=${BASH_REMATCH[3]}; J=${BASH_REMATCH[1]}
else
  PY=NONE; J="transcript=INVALID verdict=NONE"
fi
EB=$(/usr/bin/wc -c < "$OUT/listing.err" | /usr/bin/tr -d ' ')
echo "judged $J remote-python $PY err-bytes $EB" >> "$LOG"
if [ "$J" = "transcript=INVALID verdict=NONE" ]; then
  # T6: raw remote bytes of an INVALID run are never read or committed
  /bin/mkdir -m 0700 "$OUT/quarantine-do-not-read"
  /bin/mv "$OUT/listing.out" "$OUT/listing.err" "$OUT/quarantine-do-not-read/"
  echo "INVALID transcript: quarantine-do-not-read/ is never read or committed; escalate to cov2d and the director" > "$OUT/INVALID-DO-NOT-READ"
  (cd "$OUT" && /usr/bin/shasum -a 256 remote-command.txt validator.py ssh-rc.txt connect.log INVALID-DO-NOT-READ > SHA256SUMS)
else
  (cd "$OUT" && /usr/bin/shasum -a 256 remote-command.txt validator.py listing.out listing.err ssh-rc.txt connect.log > SHA256SUMS)
fi
trap - ERR
echo "TID-EXIT rc=$RC $J err-bytes=$EB out=${OUT##*/out-tid.}"
if [ "$RC" -eq 0 ] && [ "$EXPIRED" -eq 0 ]; then
  case "$J" in *"verdict=PASS"|*"verdict=HEADER-ONLY") exit 0 ;; esac
fi
exit 1
