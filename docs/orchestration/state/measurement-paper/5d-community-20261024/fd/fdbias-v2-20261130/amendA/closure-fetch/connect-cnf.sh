#!/bin/bash
exec 2>/dev/null   # nothing local reaches the session's stderr; after OUT exists, stderr goes to the private log
# FDBIAS Amendment A, R1 item 2: the local connector of the closure_nuwro fetch, built from package (a)'s bound
# connect-tid.sh (P1-P6 carried unchanged): one read-only ssh to saul that runs cnf-remote.py.
# Usage: connect-cnf.sh <sha256 of cnf-remote.py named in the director's GO> <existing parent dir>
# Remote output is NEVER printed to the session. It goes to files in a new private OUT dir under the parent, and the
# local validator judges it. The session sees exactly one line:
#   CNF-REFUSED <USAGE|GO-MISMATCH|BOUND-MISMATCH|NO-AC|SENT-MISMATCH|INTERNAL>
#   CNF-EXIT rc=<ssh rc> transcript=<VALID|INVALID> verdict=<PASS|FAIL|NONE> err-bytes=<n> out=<suffix>
# The remote's Python version (validated >= 3.6) is recorded in connect.log only. On an INVALID transcript the raw
# listing.out/listing.err (and any nuwro.json) are moved into OUT/quarantine-do-not-read/, left out of SHA256SUMS, and
# marked: they are never
# read or committed (README, T6). Exit 0 only for a VALID PASS with ssh rc 0 and no wall expiry;
# the validator then has written OUT/nuwro.json, checked against PIN. It
# reads no credential file; the identity and certificate come from the user's ssh config, untouched; command-line
# options override that config for every option listed. macOS bash 3.2.
set -Eeuo pipefail   # -E: the ERR trap also fires inside functions
unset CDPATH
umask 077
export LC_ALL=C
BOUND=95f99d3b826a9d3c3b20c71197bdce4e4ef1daf6c9726e47a0ce66a7c2416c36      # sha256 of cnf-remote.py
VBOUND=bc8e761cd04f773a2ced6e3795cc785eb2c7362e80f6ce86522f833600d1ee48     # sha256 of validate-cnf.py
RUNAS='exec timeout -k 10 120 env -i PATH=/usr/bin:/bin LC_ALL=C /usr/bin/python3 -I -B -S -'
HOST=saul.nersc.gov
WALL=180
OUT=
SPID=
PG=        # ssh's own process group (recorded at launch); signals go only to it, never by name
# quarantine: an unjudged or INVALID run's raw remote bytes are never read or committed; the marker comes first
quarantine() {
  echo "INVALID transcript: quarantine-do-not-read/ is never read or committed; escalate to cov2d and the director" > "$OUT/INVALID-DO-NOT-READ"
  [ -d "$OUT/quarantine-do-not-read" ] || /bin/mkdir -m 0700 "$OUT/quarantine-do-not-read"
  for f in listing.out listing.err nuwro.json; do
    if [ -e "$OUT/$f" ]; then /bin/mv "$OUT/$f" "$OUT/quarantine-do-not-read/"; fi
  done
}
# group_ok: true unless ssh's leader is alive outside the recorded group (then only its own pid is signalled)
group_ok() {
  local g
  kill -0 "$SPID" 2>/dev/null || return 0
  g=$(/bin/ps -o pgid= -p "$SPID" 2>/dev/null | /usr/bin/tr -d ' ') || return 1
  [ -n "$PG" ] && [ "$g" = "$PG" ]
}
signal_group() {   # signal_group TERM|KILL
  if group_ok; then
    kill -"$1" -- "-$PG" 2>/dev/null || true
  else
    echo "pgid-mismatch: $1 to pid $SPID only" >> "$LOG"
    kill -"$1" "$SPID" 2>/dev/null || true
  fi
}
cleanup_refuse() {   # an unexpected failure or an interruption: stop ssh's group, quarantine, one fixed line
  [ "${BASH_SUBSHELL:-0}" -eq 0 ] || exit 4   # set -E runs this trap inside $(...) too: fail only that subshell
  trap - ERR INT TERM HUP
  if [ -n "$SPID" ]; then signal_group KILL; fi
  if [ -n "$OUT" ] && [ -d "$OUT" ]; then quarantine 2>/dev/null || true; fi
  echo "CNF-REFUSED INTERNAL"
  exit 4
}
trap cleanup_refuse ERR INT TERM HUP
refuse() { trap - ERR INT TERM HUP; echo "CNF-REFUSED $1"; exit 3; }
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
if [ -n "${CNF_CONNECT_WALL+set}" ]; then   # the harness may only SHORTEN the wall: an integer 1..180, else refused
  [[ $CNF_CONNECT_WALL =~ ^[1-9][0-9]{0,2}$ ]] && [ "$CNF_CONNECT_WALL" -le 180 ] || refuse USAGE
  WALL=$CNF_CONNECT_WALL
fi
HERE=$(cd "$(dirname "$0")" && pwd)
OUT=$(/usr/bin/mktemp -d "$PARENT/out-cnf.XXXXXX")
LOG=$OUT/connect.log
: > "$LOG"
exec 2>>"$LOG"     # from here every local stderr (job notices included) goes to the private log, never the session
HAVE=$(sha_of "$HERE/cnf-remote.py") || refuse INTERNAL
[ "$GO" = "$HAVE" ] || refuse GO-MISMATCH
[ "$BOUND" = "$HAVE" ] || refuse BOUND-MISMATCH
VHAVE=$(sha_of "$HERE/validate-cnf.py") || refuse INTERNAL
[ "$VBOUND" = "$VHAVE" ] || refuse BOUND-MISMATCH
if ! P=$(pmset -g batt); then refuse NO-AC; fi
printf '%s\n' "$P" | /usr/bin/grep -qx "Now drawing from 'AC Power'" || refuse NO-AC
/bin/cp "$HERE/cnf-remote.py" "$OUT/remote-command.txt"
/bin/cp "$HERE/validate-cnf.py" "$OUT/validator.py"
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
PG=$SPID   # perl's setpgrp(0, 0) makes ssh the leader of group SPID (or perl exits 126)
EXPIRED=0
SURVIVOR=0
START=$SECONDS
while kill -0 "$SPID" 2>/dev/null; do
  if [ $((SECONDS - START)) -ge "$WALL" ]; then
    EXPIRED=1
    signal_group TERM
    echo "wall-kill term $(date -u +%FT%TZ) after ${WALL}s" >> "$LOG"
    j=0
    while kill -0 -- "-$PG" 2>/dev/null && [ "$j" -lt 10 ]; do sleep 1; j=$((j + 1)); done
    if kill -0 -- "-$PG" 2>/dev/null; then       # any member of ssh's process group still alive
      signal_group KILL
      echo "wall-kill kill $(date -u +%FT%TZ) after 10s more" >> "$LOG"
    fi
    break
  fi
  sleep 1
done
RC=0
wait "$SPID" 2>/dev/null || RC=$?
if [ "$EXPIRED" -eq 0 ] && kill -0 -- "-$PG" 2>/dev/null; then   # ssh exited but a member of its group lives on
  SURVIVOR=1
  signal_group KILL
  echo "group-survivor $(date -u +%FT%TZ): killed; the transcript is not judged" >> "$LOG"
fi
SPID=
echo "$RC" > "$OUT/ssh-rc.txt"
echo "local-utc-end $(date -u +%FT%TZ) ssh-rc $RC" >> "$LOG"

if [ "$EXPIRED" -ne 0 ] || [ "$SURVIVOR" -ne 0 ]; then
  echo "wall-expired or group-survivor: the transcript is not judged" >> "$LOG"
  J="transcript=INVALID verdict=NONE remote-python=NONE"
elif R2=$(sha_of "$OUT/remote-command.txt") && V2=$(sha_of "$OUT/validator.py") && [ "$R2" = "$BOUND" ] && [ "$V2" = "$VBOUND" ]; then
  J=$(/usr/bin/perl -e 'alarm 60; exec @ARGV or exit 127' /usr/bin/python3 -I -B -S "$OUT/validator.py" "$OUT" 2>>"$LOG") \
    || J="transcript=INVALID verdict=NONE remote-python=NONE"
else
  echo "sent-copy-changed" >> "$LOG"
  J="transcript=INVALID verdict=NONE remote-python=NONE"
fi
if [[ $J =~ ^(transcript=VALID\ verdict=(PASS|FAIL))\ remote-python=([0-9]+\.[0-9]+)$ ]]; then
  PY=${BASH_REMATCH[3]}; J=${BASH_REMATCH[1]}
else
  PY=NONE; J="transcript=INVALID verdict=NONE"
fi
EB=$(/usr/bin/wc -c < "$OUT/listing.err" | /usr/bin/tr -d ' ')
echo "judged $J remote-python $PY err-bytes $EB" >> "$LOG"
if [ "$J" = "transcript=INVALID verdict=NONE" ]; then
  quarantine      # T6: raw remote bytes of an INVALID run are never read or committed
  (cd "$OUT" && /usr/bin/shasum -a 256 remote-command.txt validator.py ssh-rc.txt connect.log INVALID-DO-NOT-READ > SHA256SUMS)
else
  if [ "$J" = "transcript=VALID verdict=PASS" ]; then
    (cd "$OUT" && /usr/bin/shasum -a 256 remote-command.txt validator.py listing.out listing.err ssh-rc.txt connect.log nuwro.json > SHA256SUMS)
  else
    (cd "$OUT" && /usr/bin/shasum -a 256 remote-command.txt validator.py listing.out listing.err ssh-rc.txt connect.log > SHA256SUMS)
  fi
fi
trap - ERR INT TERM HUP
echo "CNF-EXIT rc=$RC $J err-bytes=$EB out=${OUT##*/out-cnf.}"
if [ "$RC" -eq 0 ] && [ "$EXPIRED" -eq 0 ] && [ "$SURVIVOR" -eq 0 ]; then
  case "$J" in *"verdict=PASS") exit 0 ;; esac
fi
exit 1
