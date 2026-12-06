#!/bin/bash
exec 2>/dev/null   # nothing local reaches the session's stderr; after OUT exists, stderr goes to the private log
# FDBIAS A0-N: the stat-only existence probe's connector. It is built from the closure fetch's connect-cnf.sh (the
# ssh options, the process-group wall and the AC gate carried over), without its validator: the probe's JSON is
# committed before it is read.
#
# One read-only ssh to saul pipes probe-remote.py, which embeds stat_probe.py and readset.tsv, to the login node's
# /usr/bin/python3 on stdin. No remote file is written. The remote program does os.lstat of 206 literal paths and
# nothing else.
#
# Before any contact:
#   - probe-remote.py must equal the director's GO sha and BOUND;
#   - stat_probe.py and readset.tsv must equal their accepted digests, and make_remote.py --check must pass;
#   - the local `stat_probe.py check` against cov2d's 36 must print 0 hits with rc 0;
#   - the laptop must be on AC power.
#
# Usage: connect-probe.sh <sha256 of probe-remote.py named in the director's GO> <existing parent dir> <repo root>
# The session sees exactly one line:
#   PROBE-REFUSED <USAGE|GO-MISMATCH|BOUND-MISMATCH|SOURCE-MISMATCH|CHECK-FAILED|NO-AC|SENT-MISMATCH|INTERNAL>
#   PROBE-EXIT rc=<ssh rc> wall=<ok|expired|survivor> out-bytes=<n> err-bytes=<n> out=<suffix>
# probe.json (stdout) and probe.err (stderr) go to a new private OUT dir and are never printed. Exit 0 only for ssh rc 0
# with no wall expiry and no surviving group member. It reads no credential file: the identity and certificate come
# from the user's ssh config, untouched. macOS bash 3.2.
set -Eeuo pipefail
unset CDPATH
umask 077
export LC_ALL=C
BOUND=22e026c5988d4156a3f60882a559baefc61f16f4fa95ee9c7e6ec1b407cb2e91      # sha256 of probe-remote.py
PROBE_SHA=2ab783541ddefba1f594123b69a5a9770b07ed0694c446fa540d59fc4328305c                                       # sha256 of stat_probe.py
READSET_SHA=805bcd08218dd675900794cc2a1f6a73f803ea8e435f2641bc8eb4adb2e0fa23  # sha256 of readset.tsv
CONFIG_REL=docs/orchestration/state/measurement-paper/5d-community-20261024/fd/rpd-reco/flux4-20261126/production-config.ready.json
RUNAS='exec timeout -k 10 120 env -i PATH=/usr/bin:/bin LC_ALL=C /usr/bin/python3 -I -B -S -'
HOST=saul.nersc.gov
WALL=180
OUT=
SPID=
PG=
group_ok() {
  local g
  kill -0 "$SPID" 2>/dev/null || return 0
  g=$(/bin/ps -o pgid= -p "$SPID" 2>/dev/null | /usr/bin/tr -d ' ') || return 1
  [ -n "$PG" ] && [ "$g" = "$PG" ]
}
signal_group() {
  if group_ok; then
    kill -"$1" -- "-$PG" 2>/dev/null || true
  else
    echo "pgid-mismatch: $1 to pid $SPID only" >> "$LOG"
    kill -"$1" "$SPID" 2>/dev/null || true
  fi
}
cleanup_refuse() {
  [ "${BASH_SUBSHELL:-0}" -eq 0 ] || exit 4
  trap - ERR INT TERM HUP
  if [ -n "$SPID" ]; then signal_group KILL; fi
  echo "PROBE-REFUSED INTERNAL"
  exit 4
}
trap cleanup_refuse ERR INT TERM HUP
refuse() { trap - ERR INT TERM HUP; echo "PROBE-REFUSED $1"; exit 3; }
sha_of() {
  local out
  out=$(/usr/bin/shasum -a 256 "$1") || return 1
  out=${out%% *}
  [[ $out =~ ^[0-9a-f]{64}$ ]] || return 1
  printf '%s' "$out"
}

[ $# -eq 3 ] || refuse USAGE
GO=$1; PARENT=$2; REPO=$3
[[ $GO =~ ^[0-9a-f]{64}$ ]] || refuse USAGE
[ -d "$PARENT" ] && [ -d "$REPO" ] || refuse USAGE
if [ -n "${PROBE_CONNECT_WALL+set}" ]; then   # the harness may only SHORTEN the wall: an integer 1..180
  [[ $PROBE_CONNECT_WALL =~ ^[1-9][0-9]{0,2}$ ]] && [ "$PROBE_CONNECT_WALL" -le 180 ] || refuse USAGE
  WALL=$PROBE_CONNECT_WALL
fi
HERE=$(cd "$(dirname "$0")" && pwd)
OUT=$(/usr/bin/mktemp -d "$PARENT/out-probe.XXXXXX")
LOG=$OUT/connect.log
: > "$LOG"
exec 2>>"$LOG"
HAVE=$(sha_of "$HERE/probe-remote.py") || refuse INTERNAL
[ "$GO" = "$HAVE" ] || refuse GO-MISMATCH
[ "$BOUND" = "$HAVE" ] || refuse BOUND-MISMATCH
SP=$(sha_of "$HERE/stat_probe.py") || refuse INTERNAL
[ "$SP" = "$PROBE_SHA" ] || refuse SOURCE-MISMATCH
RS=$(sha_of "$HERE/readset.tsv") || refuse INTERNAL
[ "$RS" = "$READSET_SHA" ] || refuse SOURCE-MISMATCH
/usr/bin/python3 -I -B "$HERE/make_remote.py" --check >> "$LOG" || refuse SOURCE-MISMATCH
# the local pre-contact check against cov2d's 36 (stat_probe.py check): rc 0 and 0 hits, or no contact
CRC=0
/usr/bin/python3 -I -B "$HERE/stat_probe.py" check --readset "$HERE/readset.tsv" \
  --protected-config "$REPO/$CONFIG_REL" > "$OUT/check.json" || CRC=$?
[ "$CRC" -eq 0 ] || refuse CHECK-FAILED
/usr/bin/grep -q '"hits": 0' "$OUT/check.json" || refuse CHECK-FAILED
if ! P=$(pmset -g batt); then refuse NO-AC; fi
printf '%s\n' "$P" | /usr/bin/grep -qx "Now drawing from 'AC Power'" || refuse NO-AC
/bin/cp "$HERE/probe-remote.py" "$OUT/remote-command.txt"
/bin/chmod 0600 "$OUT/remote-command.txt"
SENT=$(sha_of "$OUT/remote-command.txt") || refuse INTERNAL
[ "$SENT" = "$BOUND" ] || refuse SENT-MISMATCH

echo "local-utc-start $(date -u +%FT%TZ) remote-sha256 $BOUND host $HOST wall ${WALL}s" >> "$LOG"
/usr/bin/perl -e 'setpgrp(0, 0) or exit 126; exec @ARGV or exit 127' ssh -T -o BatchMode=yes -o ControlMaster=no \
  -o ControlPath=none -o ClearAllForwardings=yes -o ForwardAgent=no -o ForwardX11=no -o RequestTTY=no \
  -o PermitLocalCommand=no -o ProxyCommand=none -o ProxyJump=none -o HostName=$HOST -o ConnectTimeout=30 \
  -o ServerAliveInterval=10 -o ServerAliveCountMax=3 -o StrictHostKeyChecking=yes -o UpdateHostKeys=no \
  $HOST "$RUNAS" < "$OUT/remote-command.txt" > "$OUT/probe.json" 2> "$OUT/probe.err" &
SPID=$!
PG=$SPID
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
    if kill -0 -- "-$PG" 2>/dev/null; then
      signal_group KILL
      echo "wall-kill kill $(date -u +%FT%TZ) after 10s more" >> "$LOG"
    fi
    break
  fi
  sleep 1
done
RC=0
wait "$SPID" 2>/dev/null || RC=$?
if [ "$EXPIRED" -eq 0 ] && kill -0 -- "-$PG" 2>/dev/null; then
  SURVIVOR=1
  signal_group KILL
  echo "group-survivor $(date -u +%FT%TZ): killed" >> "$LOG"
fi
SPID=
echo "$RC" > "$OUT/ssh-rc.txt"
echo "local-utc-end $(date -u +%FT%TZ) ssh-rc $RC" >> "$LOG"
W=ok
[ "$EXPIRED" -eq 0 ] || W=expired
[ "$SURVIVOR" -eq 0 ] || W=survivor
OB=$(/usr/bin/wc -c < "$OUT/probe.json" | /usr/bin/tr -d ' ')
EB=$(/usr/bin/wc -c < "$OUT/probe.err" | /usr/bin/tr -d ' ')
(cd "$OUT" && /usr/bin/shasum -a 256 remote-command.txt check.json probe.json probe.err ssh-rc.txt connect.log > SHA256SUMS)
trap - ERR INT TERM HUP
echo "PROBE-EXIT rc=$RC wall=$W out-bytes=$OB err-bytes=$EB out=${OUT##*/out-probe.}"
if [ "$RC" -eq 0 ] && [ "$W" = ok ]; then exit 0; fi
exit 1
