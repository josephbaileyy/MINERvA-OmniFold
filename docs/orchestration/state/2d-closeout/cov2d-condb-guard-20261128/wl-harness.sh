#!/bin/bash
# Local harness for cov2d-window-guard.sh / cov2d-window-release.sh. No ssh: test mode runs a stub in place of it.
# Uses a fresh temp home under this dir; checks the real ~/.cov2d is never created. Also runs the backup's real
# NerscGate class (extracted from the backup.py blob, sha checked) against the same temp home.
set -u
export LC_ALL=C
S=$(cd "$(dirname "$0")" && pwd)
W=$S/cov2d-window-guard.sh; R=$S/cov2d-window-release.sh
H=$S/wl-harness-run; [ -e "$H" ] && { echo "refusing: $H exists"; exit 2; }
mkdir "$H"
T=$H/home; mkdir "$T"
REAL_EXISTED=0; [ -e ~/.cov2d ] && REAL_EXISTED=1
pass=0; fail=0
ok() { if [ "$1" = "$2" ]; then echo "  PASS $3"; pass=$((pass+1)); else echo "  FAIL $3 (got '$1' want '$2')"; fail=$((fail+1)); fi; }
RESL='resource cpu=53.1 gpu=18409.2 pscratch_gib=3747.8 cfs_gib=9217.0 cfs_quota_gib=102400.0'
stub() {  # $1 file, $2 mode: clear|refused|hang; a clear stub records its argument 2 (the registry pairs) in $1.arg2
  case $2 in
    clear) printf '%s\n' 'cat >/dev/null' "printf '%s\\n' \"\$2\" > $1.arg2" 'echo "guard host=stub utc=$(date -u +%FT%TZ) families=x exempt=y"' "echo '$RESL'" 'echo "GUARD CLEAR"' 'exit 0' > "$1" ;;
    refused) printf '%s\n' 'cat >/dev/null' 'echo "guard host=stub utc=$(date -u +%FT%TZ) families=x exempt=y"' 'echo "GUARD REFUSED: a family job is queued or running"' 'exit 3' > "$1" ;;
    hang) printf '%s\n' 'cat >/dev/null' 'echo "guard host=stub utc=$(date -u +%FT%TZ) families=x exempt=y"' 'exec sleep 300' > "$1" ;;
  esac
}
stub "$H/clear.sh" clear; stub "$H/refused.sh" refused; stub "$H/hang.sh" hang
FC=$H/fence-clear.txt; printf 'fence lines\nRESULT: CLEAR\n' > "$FC"   # every ack's FENCE_OUT (r2: 6th argument)
run() {  # $1 case name, $2 stub, rest = args after TOKEN LANE OUT; extra env via E_WAIT
  local c=$1 st=$2 t0 rc; shift 2
  t0=$(date +%s)
  COV2D_TEST=1 COV2D_TEST_HOME=$T COV2D_TEST_GUARD=$st COV2D_TEST_WAIT=${E_WAIT:-6} COV2D_TEST_POLL=2 \
    bash "$W" "ACK-COV2D-HARNESS-$c" harness "$H/out-$c.txt" "${1:-2099-01-01T00:00:00Z}" "${2:-cpu=0 gpu=0 pscratch=0 cfs=0}" "$FC" > "$H/log-$c.txt" 2>&1
  rc=$?; echo $(( $(date +%s) - t0 )) > "$H/el-$c.txt"; echo $rc
}
el() { cat "$H/el-$1.txt"; }                                      # wall seconds the case took
cmp_ge() { [ "$1" -ge "$2" ] && echo y || echo "n($1<$2)"; }     # behavior checks, not log wording
cmp_lt() { [ "$1" -lt "$2" ] && echo y || echo "n($1>=$2)"; }
guard_ran() { [ -e "$H/out-$1.txt" ] && echo ran || echo none; }
marker_present() { [ -e "$T/backup-nersc.busy" ] && echo yes || echo no; }
lock_present() { [ -e "$T/window.lock" ] && echo yes || echo no; }
rel() { COV2D_TEST=1 COV2D_TEST_HOME=$T bash "$R" "$1" > "$H/rel-$1.txt" 2>&1; echo $?; }

echo "A: no busy marker, guard CLEAR -> exit 0, lock held, launch_by = guard utc + 1 h"
ok "$(run A "$H/clear.sh")" 0 "exit"; ok "$(lock_present)" yes "lock held"
g=$(sed -n 's/^guard host=stub utc=\([^ ]*\) .*/\1/p' "$H/out-A.txt")
want=$(python3 -I -c 'import sys,datetime as d; t=d.datetime.strptime(sys.argv[1],"%Y-%m-%dT%H:%M:%SZ")+d.timedelta(hours=1); print(t.strftime("%Y-%m-%dT%H:%M:%SZ"))' "$g")
ok "$([[ $want =~ ^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$ ]] && [ "$want" != "$g" ] && echo iso)" iso "expected launch_by is ISO and differs from guard utc"
iA=$(sed -n 's/^  issued_utc=//p' "$H/log-A.txt" | head -1)
wI=$(python3 -I -c 'import sys,datetime as d; t=d.datetime.strptime(sys.argv[1],"%Y-%m-%dT%H:%M:%SZ")+d.timedelta(hours=1); print(t.strftime("%Y-%m-%dT%H:%M:%SZ"))' "$iA")
ok "$(sed -n 's/^  launch_by_utc=//p' "$H/log-A.txt" | head -1)" "$wI" "initial lock launch_by = issued + 1 h"
ok "$(sed -n 's/^launch_by_utc=//p' "$T/window.lock")" "$want" "launch_by"
ok "$(sed -n 's/^token=//p' "$T/window.lock")" ACK-COV2D-HARNESS-A "token in lock"
echo "F: the SAME token again while A holds its block -> exit 2, A's block untouched, no guard run (rev 11)"
cp "$T/window.lock" "$H/lock-before-F"
COV2D_TEST=1 COV2D_TEST_HOME=$T COV2D_TEST_GUARD=$H/clear.sh COV2D_TEST_WAIT=6 COV2D_TEST_POLL=2 \
  bash "$W" ACK-COV2D-HARNESS-A harness "$H/out-F.txt" 2099-01-01T00:00:00Z 'cpu=0 gpu=0 pscratch=0 cfs=0' "$FC" > "$H/log-F.txt" 2>&1; ok $? 2 "exit"
ok "$(cmp -s "$H/lock-before-F" "$T/window.lock" && echo same)" same "A's lock byte-identical"
ok "$([ -e "$H/out-F.txt" ] && echo ran || echo none)" none "guard not run"
echo "K: release with the wrong token refuses; the right token removes"
ok "$(rel ACK-COV2D-HARNESS-F)" 2 "wrong token refused"; ok "$(lock_present)" yes "lock kept"
ok "$(rel ACK-COV2D-HARNESS-A)" 0 "right token released"; ok "$(lock_present)" no "lock gone"

echo "B: busy marker with a dead pid -> ignored, CLEAR, exit 0"
sh -c 'exit 0' & dp=$!; wait $dp
printf 'pid=%s\nstart_utc=x\n' "$dp" > "$T/backup-nersc.busy"
ok "$(run B "$H/clear.sh")" 0 "exit"; ok "$(guard_ran B)" ran "guard ran"; ok "$(cmp_lt "$(el B)" 2)" y "no wait"
ok "$(marker_present)" yes "backup's marker left untouched"
rel ACK-COV2D-HARNESS-B >/dev/null; rm -f "$T/backup-nersc.busy"

echo "C: busy marker with a live pid that ends in 3 s (wait 6 s) -> waits, then CLEAR, exit 0"
sleep 3 & lp=$!; printf 'pid=%s\nstart_utc=x\n' "$lp" > "$T/backup-nersc.busy"
ok "$(run C "$H/clear.sh")" 0 "exit"; ok "$(cmp_ge "$(el C)" 2)" y "waited >= one poll"
ok "$(kill -0 $lp 2>/dev/null && echo alive || echo gone)" gone "backup pid gone before guard ran"; ok "$(guard_ran C)" ran "guard ran"
rel ACK-COV2D-HARNESS-C >/dev/null; rm -f "$T/backup-nersc.busy"

echo "D: busy marker with a live pid past the wait -> exit 4, lock removed, guard not run"
sleep 60 & lp=$!; printf 'pid=%s\nstart_utc=x\n' "$lp" > "$T/backup-nersc.busy"
ok "$(run D "$H/clear.sh")" 4 "exit"; ok "$(lock_present)" no "lock removed"
ok "$([ -e "$H/out-D.txt" ] && echo ran || echo none)" none "guard not run"
kill $lp; wait $lp 2>/dev/null; rm -f "$T/backup-nersc.busy"

echo "E: malformed busy marker -> exit 4, lock removed"
printf 'garbage\n' > "$T/backup-nersc.busy"
ok "$(run E "$H/clear.sh")" 4 "exit"; ok "$(lock_present)" no "lock removed"; rm -f "$T/backup-nersc.busy"

echo "G: guard REFUSED (rc 3) -> exit 3, lock removed"
ok "$(run G "$H/refused.sh")" 3 "exit"; ok "$(lock_present)" no "lock removed"

echo "N: cap later than guard + 1 h -> launch_by = guard + 1 h (cap not used)"
ok "$(run N "$H/clear.sh" 2099-01-01T00:00:00Z)" 0 "exit"
gN=$(sed -n 's/^guard host=stub utc=\([^ ]*\) .*/\1/p' "$H/out-N.txt")
wN=$(python3 -I -c 'import sys,datetime as d; t=d.datetime.strptime(sys.argv[1],"%Y-%m-%dT%H:%M:%SZ")+d.timedelta(hours=1); print(t.strftime("%Y-%m-%dT%H:%M:%SZ"))' "$gN")
ok "$(sed -n 's/^launch_by_utc=//p' "$T/window.lock")" "$wN" "launch_by = guard + 1 h"
rel ACK-COV2D-HARNESS-N >/dev/null
echo "I: cap earlier than guard + 1 h -> launch_by = cap"
cap=$(date -u -v+10M +%FT%TZ)
ok "$(run I "$H/clear.sh" "$cap")" 0 "exit"; ok "$(sed -n 's/^launch_by_utc=//p' "$T/window.lock")" "$cap" "launch_by = cap"
echo "L: backup's real NerscGate (backup.py cb420a8c @44b70ea5) sees cov2d's lock -> enter() False, marker removed"
B=$S/backup-44b70ea5.py
ok "$(shasum -a 256 "$B" | cut -d' ' -f1)" cb420a8c47bcfda03869e2a9a00091c0ed7e034371eae61823570a98c98ce1cb "backup.py sha"
{ printf '%s\n' 'from __future__ import annotations' 'import os, sys, time, subprocess, signal' 'from contextlib import suppress' \
    'from datetime import datetime, timezone' 'from pathlib import Path' 'from typing import Any' \
    'D = Path(sys.argv[1]); WINDOW_LOCK = D / "window.lock"; BUSY_MARKER = D / "backup-nersc.busy"; STALE_LOCK_SECONDS = 2 * 3600' \
    'def utc_now(): return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())'
  sed -n '/^def _record_child_group/,/^def _run_remote/p' "$B" | sed '$d'
  sed -n '/^class NerscGate:/,/^REAPABLE_COMMANDS/p' "$B" | sed '$d'
  sed -n '/^def _lock_age/,/^class NerscDeferred/p' "$B" | sed '$d'
  echo 'GATE = NerscGate()'; } > "$H/gate_lib.py"
{ cat "$H/gate_lib.py"; printf '%s\n' 'g = GATE; a = g.enter("leg1"); b = g.enter("leg2")' \
    'print("enter", a, b, "marker", BUSY_MARKER.exists(), "lock", WINDOW_LOCK.exists())'; } > "$H/gate_check.py"
ok "$(python3 -I "$H/gate_check.py" "$T" 2>"$H/gate-I.err")" "enter False False marker False lock True" "gate defers with lock"
rel ACK-COV2D-HARNESS-I >/dev/null
ok "$(python3 -I "$H/gate_check.py" "$T" 2>"$H/gate-none.err")" "enter True True marker True lock False" "gate proceeds without lock"
rm -f "$T/backup-nersc.busy"
echo "L3: real marker writer: backup enters, spawns a gated child (setsid + _record_child_group), then dies by SIGKILL"
echo "    leaving the child alive -> cov2d sees 'live child_pgid', waits, skips (exit 4); after the child dies -> stale, CLEAR"
{ cat "$H/gate_lib.py"; printf '%s\n' 'assert GATE.enter("leg-x")' \
    'p = subprocess.Popen(["sleep", "12"], start_new_session=True, preexec_fn=_record_child_group, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)' \
    'time.sleep(0.5); print(p.pid, flush=True); os.kill(os.getpid(), signal.SIGKILL)'; } > "$H/gate_orphan.py"
cpid=$(python3 -I "$H/gate_orphan.py" "$T" 2>/dev/null)
ok "$(/usr/bin/grep -c "^child_pgid=$cpid\$" "$T/backup-nersc.busy")" 1 "marker child_pgid = orphan's group"
ok "$(E_WAIT=4 run L3 "$H/clear.sh")" 4 "exit (orphan live)"; ok "$(lock_present)" no "lock removed"
ok "$(guard_ran L3)" none "guard not run"; ok "$(cmp_ge "$(el L3)" 4)" y "waited the full wait"
ok "$(kill -0 -- -$cpid 2>/dev/null && echo alive || echo gone)" alive "orphan group was alive at skip"
while kill -0 "$cpid" 2>/dev/null; do sleep 1; done
ok "$(run L3b "$H/clear.sh")" 0 "exit after orphan died (stale)"; ok "$(guard_ran L3b)" ran "guard ran"
ok "$(cmp_lt "$(el L3b)" 2)" y "no wait"; ok "$(marker_present)" yes "backup's marker left untouched"
rel ACK-COV2D-HARNESS-L3b >/dev/null; rm -f "$T/backup-nersc.busy"
echo "P: child_pgid edge cases (dead pid in each)"
sh -c 'exit 0' & dp=$!; wait $dp
printf 'pid=%s\nstart_utc=x\nchild_pgid=abc\n' "$dp" > "$T/backup-nersc.busy"
ok "$(run P3 "$H/clear.sh")" 4 "malformed child_pgid -> exit 4"; ok "$(lock_present)" no "lock removed"
printf 'pid=%s\nstart_utc=x\nchild_pgid=1\n' "$dp" > "$T/backup-nersc.busy"
ok "$(run P5 "$H/clear.sh")" 4 "child_pgid=1 -> malformed, exit 4"
printf 'pid=%s\npid=%s\nstart_utc=x\n' "$dp" "$dp" > "$T/backup-nersc.busy"
ok "$(run P6 "$H/clear.sh")" 4 "two pid lines -> malformed, exit 4"
python3 -I -c 'import os,time; os.setsid(); time.sleep(5)' & gp=$!; sleep 0.5
printf 'pid=%s\nstart_utc=x\nchild_pgid=%s\n' "$dp" "$gp" > "$T/backup-nersc.busy"
ok "$(E_WAIT=20 run P4 "$H/clear.sh")" 0 "live group that ends during the wait -> waits, then CLEAR"
ok "$(cmp_ge "$(el P4)" 2)" y "waited on the group"; ok "$(cmp_lt "$(el P4)" 20)" y "did not wait the full 20 s"
ok "$(kill -0 -- -$gp 2>/dev/null && echo alive || echo gone)" gone "group gone before guard ran"; ok "$(guard_ran P4)" ran "guard ran"
wait $gp 2>/dev/null; rel ACK-COV2D-HARNESS-P4 >/dev/null; rm -f "$T/backup-nersc.busy"
ln -s "$T/nowhere" "$T/backup-nersc.busy"
ok "$(run P7 "$H/clear.sh")" 4 "dangling symlink marker -> malformed, exit 4"; rm -f "$T/backup-nersc.busy"
echo "M: the gate's own live marker (this harness pid) makes cov2d wait, then skip"
printf 'pid=%s\nstart_utc=x\n' "$$" > "$T/backup-nersc.busy"
ok "$(E_WAIT=2 run M "$H/clear.sh")" 4 "exit"; ok "$(lock_present)" no "lock removed"; rm -f "$T/backup-nersc.busy"

echo "J: test vars without COV2D_TEST=1 -> refused before any write"
COV2D_TEST_HOME=$T bash "$W" ACK-COV2D-HARNESS-J harness "$H/out-J.txt" 2099-01-01T00:00:00Z 'cpu=0 gpu=0 pscratch=0 cfs=0' "$FC" > "$H/log-J.txt" 2>&1; ok $? 2 "exit"
ok "$([ -e "$H/out-J.txt" ] && echo ran || echo none)" none "guard not run"

echo "H: guard hangs -> LOCAL WALL at 120 s, exit 3, lock removed"
ok "$(run H "$H/hang.sh")" 3 "exit"; ok "$(/usr/bin/grep -c '^LOCAL WALL' "$H/out-H.txt")" 1 "wall line (read by the CLEAR test)"
ok "$(cmp_ge "$(el H)" 120)" y "killed at the 120 s wall, not before"; ok "$(cmp_lt "$(el H)" 130)" y "not long after the wall"; ok "$(lock_present)" no "lock removed"

echo "T: TERM the wrapper while a slow guard runs -> the guard process is gone BEFORE the lock disappears; exit 130"
printf '%s\n' 'cat >/dev/null' "echo \$\$ > $H/stub-T.pid" 'exec sleep 30' > "$H/slow.sh"
COV2D_TEST=1 COV2D_TEST_HOME=$T COV2D_TEST_GUARD=$H/slow.sh COV2D_TEST_WAIT=6 COV2D_TEST_POLL=2 \
  bash "$W" ACK-COV2D-HARNESS-T harness "$H/out-T.txt" 2099-01-01T00:00:00Z 'cpu=0 gpu=0 pscratch=0 cfs=0' "$FC" > "$H/log-T.txt" 2>&1 & wp=$!
i=0; while [ ! -s "$H/stub-T.pid" ] && [ $i -lt 100 ]; do sleep 0.1; i=$((i+1)); done
sp=$(cat "$H/stub-T.pid" 2>/dev/null)
ok "$([ -n "$sp" ] && kill -0 "$sp" 2>/dev/null && echo alive)" alive "slow guard running"; ok "$(lock_present)" yes "lock held while it runs"
kill -TERM $wp
bad=0; i=0
while [ $i -lt 200 ]; do                                     # watch for lock gone while the guard still lives
  l=$(lock_present); kill -0 "$sp" 2>/dev/null && s=alive || s=gone
  [ "$l" = no ] && [ "$s" = alive ] && bad=$((bad+1))
  [ "$l" = no ] && break
  sleep 0.05; i=$((i+1))
done
wait $wp; ok $? 130 "exit 130"
ok "$bad" 0 "never saw the lock gone while the guard lived"
ok "$(kill -0 "$sp" 2>/dev/null && echo alive || echo gone)" gone "guard process gone"; ok "$(lock_present)" no "lock removed"
kill -9 "$sp" 2>/dev/null
. "$S/wl-harness-r11.sh"
ok "$([ -e ~/.cov2d ] && echo 1 || echo 0)" "$REAL_EXISTED" "real ~/.cov2d unchanged (existed=$REAL_EXISTED)"
echo "HARNESS pass $pass fail $fail"
[ "$fail" = 0 ]
