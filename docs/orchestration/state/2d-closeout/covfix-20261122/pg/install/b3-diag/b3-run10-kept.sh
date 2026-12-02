#!/bin/bash
# A read-only fetch of B3 run 10's kept coverage records, for the director's read. The sealed G stays gated until the
# director has read them (REHEARSAL-CHECKLIST). The fetch itself is b3-run5-kept.sh, approved at sha256 5aec8845 and
# run here unchanged; run 7's fetch used a byte-identical copy the same way. This wrapper copies that script into a
# new temporary dir, checks the copy's sha, runs it there on run 10's replay dir, and saves its output beside this
# script as b3-run10-kept.out. b3-run5-kept.out already holds run 6's, so the output gets a new name.
# Gates, each failing closed (exit 9) before anything connects: no arguments; the output name is free; the laptop
# is on AC power; the cert has at least 600 s left; the copy's sha is 5aec8845. The fetch runs under caffeinate -dims.
# b3-run5-kept.sh has no ssh keepalive and no wall clock, so the wrapper adds a watchdog. If the fetch has not exited
# after CAP_S seconds (a silent hang; run 7's took 3 s), it snapshots the fetch's pid and ALL its descendants (pgrep -P
# walked to a fixed point), TERMs them by pid, leaves first, and 5 s later KILLs any still alive, each named. Then it
# re-checks every snapshot pid: any survivor is printed and the wrapper exits 9. A fetch the watchdog stopped never
# exits 0. Nothing is written on NERSC.
set -u
REPLAY=replay-20261202T130622Z
KEPT_SHA=5aec8845301529193151befd0bc2e51067e162fa91d23a6f133b13631ea41a13
NEED_S=600
CAP_S=180
D="$(cd "$(dirname "$0")" && pwd)" || exit 9
OUT="$D/b3-run10-kept.out"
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
cp "$D/b3-run5-kept.sh" "$T/b3-run5-kept.sh" || die "cannot copy b3-run5-kept.sh"
[ "$(shasum -a 256 "$T/b3-run5-kept.sh" | cut -c1-64)" = "$KEPT_SHA" ] || die "the copy of b3-run5-kept.sh is not $KEPT_SHA"
date -u '+start %FT%TZ'
/usr/bin/caffeinate -dims /bin/bash "$T/b3-run5-kept.sh" "$REPLAY" &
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
if [ -e "$T/b3-run5-kept.out" ]; then
  mv -n "$T/b3-run5-kept.out" "$OUT" || { echo "cannot move the output; it is at $T/b3-run5-kept.out"; exit 9; }
  shasum -a 256 "$OUT"
else
  echo "no output written"
fi
rm "$T/b3-run5-kept.sh" && rmdir "$T"
[ -z "$survivors" ] || exit 9
exit $rc
