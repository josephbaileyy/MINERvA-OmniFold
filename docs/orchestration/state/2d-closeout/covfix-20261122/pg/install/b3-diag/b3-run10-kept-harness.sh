#!/bin/bash
# Offline harness for b3-run10-kept.sh. Usage: b3-run10-kept-harness.sh WORKDIR   (WORKDIR must not exist)
# Every case runs a COPY of the wrapper beside a decoy b3-run5-kept.sh. No copy holds the real fetch script (its sha is
# 5aec8845; each decoy's differs), so no case can connect. The copies change only KEPT_SHA (the decoy's sha) and
# CAP_S=3, plus, in case S alone, the KILL disabled. Each copy's changed-line count is checked by diff. Cases:
#   A-D  the gates refuse (rc 9) before the fetch starts.
#   E    the decoy exec's a hang (as b3-run5-kept.sh exec's ssh): the watchdog fires, the pid is gone, rc != 0.
#   H    the decoy itself ignores TERM: KILLed by pid, gone, rc != 0.
#   I    a grandchild hang: the decoy runs /bin/sleep in the FOREGROUND, so the sleep sits under bash under
#        caffeinate. The watchdog fires, the sleep's pid (found mid-run) is gone, and rc != 0.
#   K    a great-grandchild hang (decoy, then bash, then sleep): only a recursive walk reaches the sleep. It is named in
#        the TERM line and gone, and rc != 0. (On macOS $! runs the decoy, so I's sleep is a direct child; K is deeper.)
#   J    a descendant ignores TERM: that pid gets the KILL line, it is gone, and rc != 0.
#   S    with KILL disabled, a TERM-ignoring descendant survives: "WATCHDOG: survivors <its pid>", rc 9.
#   F    a clean fetch: rc 0, no WATCHDOG, the output moved.   G   a fetch with rc 3: rc 3, "no output written".
# It prints one PASS/FAIL line per case and exits 0 only if every case passes. The one process it kills is case S's
# deliberate survivor, its own decoy, by pid.
set -u
W="$(cd "$(dirname "$0")" && pwd)/b3-run10-kept.sh"
[ $# -eq 1 ] && [ ! -e "$1" ] || { echo "usage: $0 WORKDIR (must not exist)"; exit 2; }
mkdir -p "$1" && cd "$1" || exit 2
pass=0; fail=0
ok() { if eval "$2"; then echo "PASS $1"; pass=$((pass + 1)); else echo "FAIL $1"; echo "$out" | sed 's/^/    /'; fail=$((fail + 1)); fi; }
alive() { kill -0 "$1" 2>/dev/null; }
each() { local f=$1 p; shift; [ $# -gt 0 ] || return 1; for p in "$@"; do "$f" "$p" || return 1; done; }
termed() { grep "WATCHDOG: no exit" <<<"$out" | grep -q " $1 " && ! alive "$1"; }
killed() { grep -q "WATCHDOG: pid $1 alive 5 s after TERM; KILL" <<<"$out" && ! alive "$1"; }
survived() { grep "WATCHDOG: survivors" <<<"$out " | grep -q " $1\( \|$\)"; }
# mk CASE EXPECTED_CHANGED_LINES DECOY_TEXT [extra sed expression]
mk() {
  mkdir "$1"; printf '%s\n' "$3" > "$1/b3-run5-kept.sh"
  local sh; sh=$(shasum -a 256 "$1/b3-run5-kept.sh" | cut -c1-64)
  sed -e "s/^KEPT_SHA=.*/KEPT_SHA=$sh/" -e 's/^CAP_S=180$/CAP_S=3/' ${4:+-e "$4"} "$W" > "$1/b3-run10-kept.sh"
  local n; n=$(diff "$W" "$1/b3-run10-kept.sh" | grep -c '^>')
  [ "$n" = "$2" ] || { echo "FAIL $1: the copy changes $n lines, not $2"; fail=$((fail + 1)); }
}
# bg CASE: run the copy in the background; after 1.5 s record the decoy's pid (HPID) and its children (KIDS).
bg() {
  ( HPID="$PWD/$1/hpid" bash "$1/b3-run10-kept.sh" > "$1/out.txt" 2>&1; echo $? > "$1/rc" ) &
  local b=$!
  sleep 1.5
  hp=$(cat "$1/hpid" 2>/dev/null); kids=$(pgrep -P "${hp:-0}" | tr '\n' ' ')
  local up; up=$(ps -o ppid= -p "${hp:-0}" 2>/dev/null | tr -d ' ')
  echo "    $1 mid-run: decoy pid ${hp:-none}, its parent ${up:-none}, its children ${kids:-none}:"
  ps -o pid=,ppid=,comm= -p "$(echo ${up:-0} ${hp:-0} $kids | tr ' ' ',')" 2>/dev/null | sed 's/^/      /'
  # work: the decoy's children other than caffeinate (macOS caffeinate is the utility's CHILD: $! runs the utility).
  work=$(for k in $kids; do [ "$(ps -o comm= -p "$k")" = /usr/bin/caffeinate ] || echo "$k"; done | tr '\n' ' ')
  deep=$(for k in $work; do pgrep -P "$k"; done | tr '\n' ' ')
  [ -n "$deep" ] && echo "    $1 mid-run: grandchildren $deep"
  wait "$b"; out=$(cat "$1/out.txt"); rc=$(cat "$1/rc")
}

# A-D: the gates.
for c in A B C D; do mkdir "$c"; cp "$W" "$c/"; done
echo decoy > A/b3-run5-kept.sh; out=$(bash A/b3-run10-kept.sh extra 2>&1); rc=$?
ok A-arg '[ $rc = 9 ] && grep -q "NOT FETCHING: usage" <<<"$out" && ! grep -q "^start " <<<"$out"'
echo decoy > B/b3-run5-kept.sh; : > B/b3-run10-kept.out; out=$(bash B/b3-run10-kept.sh 2>&1); rc=$?
ok B-out-exists '[ $rc = 9 ] && grep -q "b3-run10-kept.out exists" <<<"$out" && ! grep -q "^start " <<<"$out"'
printf 'echo SHOULD-NOT-RUN\n' > C/b3-run5-kept.sh; out=$(bash C/b3-run10-kept.sh 2>&1); rc=$?
ok C-wrong-sha '[ $rc = 9 ] && grep -q "is not 5aec8845" <<<"$out" && ! grep -q "SHOULD-NOT-RUN\|^start " <<<"$out"'
out=$(bash D/b3-run10-kept.sh 2>&1); rc=$?
ok D-missing '[ $rc = 9 ] && grep -q "cannot copy b3-run5-kept.sh" <<<"$out" && ! grep -q "^start " <<<"$out"'

# E: exec'd hang.
mk E 2 'echo $$ > "$HPID"; exec /bin/sleep 1000'; bg E
ok E-exec-hang-termed '[ "$rc" != 0 ] && grep -q "WATCHDOG: no exit in 3 s" <<<"$out" && termed "$hp" && ! grep -q survivors <<<"$out"'
# H: the decoy ignores TERM.
mk H 2 'trap "" TERM; echo $$ > "$HPID"; while :; do /bin/sleep 1; done'; bg H
ok H-decoy-ignores-term-killed '[ "$rc" != 0 ] && killed "$hp" && ! grep -q survivors <<<"$out"'
# I: a foreground grandchild hang.
mk I 2 'echo $$ > "$HPID"; /bin/sleep 600; echo after'; bg I
sp=$work
ok I-grandchild-hang '[ "$rc" != 0 ] && grep -q "WATCHDOG: no exit in 3 s" <<<"$out" && each termed $sp && termed "$hp" && ! grep -q survivors <<<"$out"'
# K: a deeper hang; record the sleep under the decoy's bash child.
mk K 2 'echo $$ > "$HPID"; /bin/bash -c "/bin/sleep 600; :"'; bg K
kp=$deep
ok K-deep-grandchild-hang '[ "$rc" != 0 ] && grep -q "WATCHDOG: no exit in 3 s" <<<"$out" && each termed $kp && each termed $work && ! grep -q survivors <<<"$out"'
# J: a descendant ignores TERM.
mk J 2 'echo $$ > "$HPID"; /bin/bash -c "trap \"\" TERM; while :; do /bin/sleep 1; done"'; bg J
jp=$work
ok J-descendant-ignores-term-killed '[ "$rc" != 0 ] && each killed $jp && ! grep -q survivors <<<"$out"'
# S: KILL disabled, so the TERM-ignoring descendant survives; the wrapper must say so and exit 9.
mk S 3 'echo $$ > "$HPID"; /bin/bash -c "trap \"\" TERM; while :; do /bin/sleep 1; done"' 's/kill -KILL "\$p" 2>\/dev\/null; }/true; }/'
bg S
s_p=$work
ok S-survivor-exit9 '[ "$rc" = 9 ] && each survived $s_p && ! grep -q "^fetch rc=0" <<<"$out"'
for p in $s_p; do alive "$p" && { echo "    S: killing its survivor, pid $p"; kill -KILL "$p"; }; done
# F, G: no watchdog.
mk F 2 'printf hello > "$(dirname "$0")/b3-run5-kept.out"; exit 0'; out=$(bash F/b3-run10-kept.sh 2>&1); rc=$?
ok F-clean-moved '[ $rc = 0 ] && ! grep -q WATCHDOG <<<"$out" && [ "$(cat F/b3-run10-kept.out)" = hello ]'
mk G 2 'exit 3'; out=$(bash G/b3-run10-kept.sh 2>&1); rc=$?
ok G-rc3-passed-through '[ $rc = 3 ] && grep -q "no output written" <<<"$out" && ! grep -q WATCHDOG <<<"$out"'

echo "pass=$pass fail=$fail"
[ "$fail" = 0 ] && [ "$pass" = 12 ]
