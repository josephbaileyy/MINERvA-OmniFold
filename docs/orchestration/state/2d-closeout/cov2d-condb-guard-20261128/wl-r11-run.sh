#!/bin/bash
# Fast runner for the rev 11 cases only (wl-harness-r11.sh), for the mutation driver. W/R may name mutant copies.
# Usage: WL_W=<wrapper> WL_R=<release> bash wl-r11-run.sh   (exit 0 iff every check passes)
# Local harness for cov2d-window-guard.sh / cov2d-window-release.sh. No ssh: test mode runs a stub in place of it.
# Uses a fresh temp home under this dir; checks the real ~/.cov2d is never created. Also runs the backup's real
# NerscGate class (extracted from the backup.py blob, sha checked) against the same temp home.
set -u
export LC_ALL=C
S=$(cd "$(dirname "$0")" && pwd)
W=${WL_W:-$S/cov2d-window-guard.sh}; R=${WL_R:-$S/cov2d-window-release.sh}
H=$(mktemp -d "${TMPDIR:-/tmp}/wlr11.XXXXXX")/run; trap 'rm -rf "$(dirname "$H")"' EXIT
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

export COV2D_TEST_MUTEX_TRIES=4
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
. "$S/wl-harness-r11.sh"
echo "R11 pass $pass fail $fail"
[ "$fail" = 0 ]
