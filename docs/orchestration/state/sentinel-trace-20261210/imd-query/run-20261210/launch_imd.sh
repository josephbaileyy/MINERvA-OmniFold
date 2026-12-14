#!/bin/bash
# IMD query launch (DIR-GO-IMD-20261210): the launch_by check, --check-only, the one call, and the OUT records.
# usage: launch_imd.sh <ACK-COV2D-IMD-... token>
# Runs the connect from the detached run worktree at M. Prints no reader output (the OUT is committed unread).
set -u
TOKEN=${1:?usage: launch_imd.sh <token>}
M=413fa6873e1b126399cbdddebdef6358a0b224e0
GOSHA=b63b03d5e8aeb927873abca7ea63c41fb402a2f436dd7f82919cff4f09f4eafa
WT=/Users/josephbailey/imd-run-wt
C=$WT/docs/orchestration/state/sentinel-trace-20261210/imd-query/connect_imd.sh
LOCK=/Users/josephbailey/.cov2d/window.lock
OUTROOT=/Users/josephbailey/ibu-chi-data/imd-query
[ "$(/usr/bin/git -C "$WT" rev-parse HEAD)" = "$M" ] || { echo "STOP: the run worktree is not at M"; exit 10; }
[ -z "$(/usr/bin/git -C "$WT" status --porcelain)" ] || { echo "STOP: the run worktree is dirty"; exit 10; }
s=$(shasum -a 256 "$C") && [ "${s%% *}" = "$GOSHA" ] || { echo "STOP: connect_imd.sh is not the GO's sha"; exit 10; }
# --- the launch_by check, exactly as in the GO request
T=$TOKEN
lbline=$(/usr/bin/awk -v t="token=$T" '/^token=/{f=($0==t)} f&&/^launch_by_utc=/{print; exit}' "$LOCK")
lb=$(printf '%s\n' "$lbline" | /usr/bin/sed 's/^launch_by_utc=//')
now=$(date -u +%s); nowz=$(date -u +%Y-%m-%dT%H:%M:%SZ)
e=$(TZ=UTC date -j -f %Y-%m-%dT%H:%M:%SZ "$lb" +%s 2>/dev/null)
CHECK="launch_by check at $nowz: token $T; lock line [$lbline]; launch_by epoch [$e]; now $now"
if ! { [[ $e =~ ^[0-9]+$ ]] && [ "$e" -gt "$now" ]; }; then echo "STOP: $CHECK"; exit 11; fi
echo "$CHECK: OK ($(( e - now )) s left)"
# --- check-only, then the one call
bash "$C" "$GOSHA" "$TOKEN" --check-only; rc=$?
[ "$rc" = 0 ] || { echo "STOP: check-only rc $rc"; exit 12; }
before=$(ls -1 "$OUTROOT" 2>/dev/null | sort)
bash "$C" "$GOSHA" "$TOKEN"; rc=$?
after=$(ls -1 "$OUTROOT" 2>/dev/null | sort)
new=$(comm -13 <(printf '%s\n' "$before") <(printf '%s\n' "$after"))
n=$(printf '%s\n' "$new" | grep -c .)
[ "$n" = 1 ] || { echo "STOP: $n new OUT dirs after the call (rc $rc): [$new]"; exit 13; }
OUT=$OUTROOT/$new
{ echo "$CHECK: OK"; echo "check-only rc 0"; echo "call rc $rc, ended $(date -u +%Y-%m-%dT%H:%M:%SZ)"; } > "$OUT/prelaunch-launch-by.txt"
echo "OUT=$OUT rc=$rc"
exit "$rc"
