#!/bin/bash
# The launcher of B3 run 12's count-and-name-only fetch (RULINGS-A2.md, B3 run 12: the director's acceptance of the
# fetch on the STOP). The fetch itself is b3-run11-reads.sh, sha256 FETCH_SHA (its protected digests filled from
# cov2d). This wrapper copies it into a new temporary dir, checks the copy's sha, runs it there on run 12's replay
# dir, and saves its output beside this script as b3-run12-reads.out. It is b3-run11-reads-run.sh (dd4c5247) with
# the replay dir, the output name and these comments changed; the fetch is run 11's b3-run11-reads.sh, byte for
# byte (72778de7).
# Gates, each failing closed (exit 9) before anything connects: no arguments; the output name is free; the laptop
# is on AC power; the cert has at least 600 s left; the copy's sha is FETCH_SHA. The fetch runs under caffeinate -dims.
# The fetch has no ssh keepalive and no wall clock, so the wrapper adds a watchdog. If the fetch has not exited
# after CAP_S seconds (a silent hang), it snapshots the fetch's pid and ALL its descendants (pgrep -P walked to a
# fixed point), TERMs them by pid, leaves first, and 5 s later KILLs any still alive, each named. Then it re-checks
# every snapshot pid: any survivor is printed and the wrapper exits 9. A fetch the watchdog stopped never exits 0.
# Nothing is written on NERSC.
set -u
REPLAY=replay-20261204T094829Z
FETCH_SHA=72778de7a393e8c8345baa820d1834aef96068916265f4712453ef9dd85769ce
NEED_S=600
CAP_S=180
D="$(cd "$(dirname "$0")" && pwd)" || exit 9
OUT="$D/b3-run12-reads.out"
die() { echo "NOT FETCHING: $*"; exit 9; }
# descendants PID: every descendant of PID, parents before children (pgrep -P, walked until no new child).
descendants() {
  local frontier="$1" all="" next p c
  while [ -n "$frontier" ]; do
    next=""
    for p in $frontier; do
      for c in $(pgrep -P "$p"); do all="$all $c"; next="$next $c"; done
    done
    frontier="$next"
  done
  echo $all
}

[ $# -eq 0 ] || die "usage: $0   (no arguments)"
[ ! -e "$OUT" ] || die "$OUT exists"
/usr/bin/pmset -g batt | grep -q "Now drawing from 'AC Power'" || die "not on AC power"
valid=$(TZ=UTC /usr/bin/ssh-keygen -L -f "$HOME/.ssh/nersc-cert.pub" | grep 'Valid:') || die "cannot read the cert"
echo "cert $valid"
end=$(echo "$valid" | sed -nE 's/^ *Valid: from [0-9T:-]+ to ([0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2})$/\1/p')
[ -n "$end" ] || die "cannot parse the cert's end"
end_s=$(TZ=UTC date -j -f "%Y-%m-%dT%H:%M:%S" "$end" +%s) || die "cannot convert the cert's end"
left=$(( end_s - $(date -u +%s) ))
echo "cert ends ${end}Z; ${left} s left; need ${NEED_S} s"
[ "$left" -ge "$NEED_S" ] || die "only ${left} s left on the cert"

T=$(mktemp -d) || die "no temporary dir"
cp "$D/b3-run11-reads.sh" "$T/b3-run11-reads.sh" || die "cannot copy b3-run11-reads.sh"
[ "$(shasum -a 256 "$T/b3-run11-reads.sh" | cut -c1-64)" = "$FETCH_SHA" ] || die "the copy of b3-run11-reads.sh is not $FETCH_SHA"
date -u '+start %FT%TZ'
/usr/bin/caffeinate -dims /bin/bash "$T/b3-run11-reads.sh" "$REPLAY" &
pid=$!
waited=0
while kill -0 "$pid" 2>/dev/null && [ "$waited" -lt "$CAP_S" ]; do sleep 1; waited=$((waited + 1)); done
fired=0
snap=""
if kill -0 "$pid" 2>/dev/null; then
  fired=1
  snap="$pid $(descendants "$pid")"
  leaves_first=$(for p in $snap; do echo "$p"; done | tail -r | tr "\n" " ")
  date -u "+WATCHDOG: no exit in ${CAP_S} s; TERM, leaves first, to pids ${leaves_first}at %FT%TZ"
  for p in $leaves_first; do kill -TERM "$p" 2>/dev/null; done
  sleep 5
  for p in $leaves_first; do
    kill -0 "$p" 2>/dev/null && { echo "WATCHDOG: pid $p alive 5 s after TERM; KILL"; kill -KILL "$p" 2>/dev/null; }
  done
fi
wait "$pid"
rc=$?
survivors=""
if [ "$fired" = 1 ]; then
  for i in 1 2 3; do
    survivors=""
    for p in $snap; do kill -0 "$p" 2>/dev/null && survivors="$survivors $p"; done
    [ -z "$survivors" ] && break
    sleep 1
  done
  [ -n "$survivors" ] && echo "WATCHDOG: survivors$survivors"
  [ "$rc" -eq 0 ] && rc=124
fi
date -u '+end %FT%TZ'
echo "fetch rc=$rc"
if [ -e "$T/b3-run11-reads.out" ]; then
  mv -n "$T/b3-run11-reads.out" "$OUT" || { echo "cannot move the output; it is at $T/b3-run11-reads.out"; exit 9; }
  shasum -a 256 "$OUT"
else
  echo "no output written"
fi
rm "$T/b3-run11-reads.sh" && rmdir "$T"
[ -z "$survivors" ] || exit 9
exit $rc
