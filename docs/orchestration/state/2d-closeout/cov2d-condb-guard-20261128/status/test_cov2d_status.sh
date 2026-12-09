#!/bin/bash
# Tests for cov2d_status.sh (no network: test mode runs a stub in place of the ssh). The stub executes the launcher's
# remote script with a PATH that holds ONLY fake hostname/date/sacct/squeue/sacctmgr, each logging its argv; so any other
# external command in the remote script fails, and the log is the exact list of queries run.
# Usage: bash test_cov2d_status.sh [LAUNCHER]   (exit 0 iff all pass; last line ALL PASS or SOME FAILED (N))
set -u
export LC_ALL=C
S=$(cd "$(dirname "$0")" && pwd)
L=${1:-$S/cov2d_status.sh}
H=$(mktemp -d "${TMPDIR:-/tmp}/st.XXXXXX"); trap 'rm -rf "$H"' EXIT
T=$H/home; mkdir -p "$T/.cov2d"
fail=0; n=0
check() { n=$((n+1)); if [ "$2" = "$3" ]; then echo "ok   $1"; else echo "FAIL $1: got '$2' want '$3'"; fail=$((fail+1)); fi; }
mkdir "$H/fake"
for c in hostname date sacct squeue sacctmgr; do
  cat > "$H/fake/$c" <<EOF
#!/bin/bash
printf '%s' "$c" >> "\$FAKE_LOG"; for a in "\$@"; do printf ' [%s]' "\$a" >> "\$FAKE_LOG"; done; echo >> "\$FAKE_LOG"
case $c in
  hostname) echo login99 ;;
  date) echo 2026-12-09T12:00:00Z ;;
  *) echo "$c output"; [ "\${FAKE_FAIL:-}" = "$c" ] && exit 1 ;;
esac
exit 0
EOF
  chmod +x "$H/fake/$c"
done
# the stub: the ssh's stand-in. It saves the script it receives, then runs it like `bash -s IDS QOS` with the fake PATH.
cat > "$H/stub.sh" <<EOF
#!/bin/bash
cat > "$H/received.sh"
[ "\${STUB_MODE:-}" = down ] && { echo "ssh: connect to host saul.nersc.gov port 22: Connection refused"; exit 255; }
[ "\${STUB_MODE:-}" = hang ] && { echo \$\$ > "$H/hang.pid"; exec sleep 30; }   # exec keeps the pid: the orphan check is exact
[ "\${STUB_MODE:-}" = truncate ] && { PATH=$H/fake /bin/bash -s "\$@" < "$H/received.sh" | /usr/bin/sed '/^== end\$/d'; exit 0; }
[ "\${STUB_MODE:-}" = rcfail ] && { PATH=$H/fake /bin/bash -s "\$@" < "$H/received.sh"; exit 1; }
[ "\${STUB_MODE:-}" = noheader ] && { PATH=$H/fake /bin/bash -s "\$@" < "$H/received.sh" | /usr/bin/sed '/^status host=/d'; exit 0; }
[ "\${STUB_MODE:-}" = extrarc ] && { PATH=$H/fake /bin/bash -s "\$@" < "$H/received.sh"; echo "== rc 0"; exit 0; }
[ "\${STUB_MODE:-}" = slowend ] && { trap 'kill \$sp 2>/dev/null; exit 0' TERM; PATH=$H/fake /bin/bash -s "\$@" < "$H/received.sh"; /bin/sleep 31 & sp=\$!; wait; exit 0; }
[ "\${STUB_MODE:-}" = extra ] && { PATH=$H/fake /bin/bash -s "\$@" < "$H/received.sh"; echo "== squeue --me"; exit 0; }
PATH=$H/fake exec /bin/bash -s "\$@" < "$H/received.sh"
EOF
block() { printf 'token=%s\nlane=x\nissued_utc=2026-12-09T11:00:00Z\nlaunch_by_utc=2026-12-09T12:00:00Z\nreserve=%s\nfence=%064d\n' "$1" "$2" 0; }
lock() { { local first=1; while [ $# -gt 0 ]; do [ $first = 1 ] || echo; first=0; block "$1" "$2"; shift 2; done; } > "$T/.cov2d/window.lock"; }
Z='cpu=0 gpu=0 pscratch=0 cfs=0'
TOK=ACK-COV2D-STATUS-20261209T110000Z
run() {  # run ARGS... -> prints rc; FAKE_LOG reset; output in $H/last.txt (run is called in $( ), so no counters)
  : > "$H/fake.log"
  FAKE_LOG=$H/fake.log COV2D_TEST=1 COV2D_TEST_HOME=$T COV2D_TEST_REMOTE=$H/stub.sh COV2D_TEST_WALL=${WALLV:-20} \
    bash "$L" "$@" > "$H/last.txt" 2>&1 </dev/null; echo $?; }
last() { cat "$H/last.txt"; }
why() { /usr/bin/grep -c "^STATUS REFUSED: $1" "$H/last.txt"; }   # the refusal's reason, not only exit 2

lock "$TOK" "$Z"
# 1. arguments refused before anything is created
check "no args" "$(run)" 2
check "two args" "$(run "$TOK" "$H/o1")" 2
check "5 args" "$(run "$TOK" "$H/o1" 1 --qos x)" 2
check "4th not --qos" "$(run "$TOK" "$H/o1" 1 --all)" 2
for bad in '' 'a' '1,' ',1' '1,,2' '1 2' '1;id' '1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21' '1234567890123'; do
  check "ids '$bad' refused" "$(run "$TOK" "$H/o1" "$bad")" 2; check "  for its grammar" "$(why "job ids")" 1
done
check "20 ids accepted" "$(run "$TOK" "$H/o20" 1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20)" 0
for bad in 'ack-cov2d-x' 'ACK-COV2D-' 'ACK-COV2D-X Y' 'ACK-COV2D-X;id'; do
  check "token '$bad' refused" "$(run "$bad" "$H/o1" 1)" 2; check "  for its grammar" "$(why "token '")" 1
done
check "nothing created by refusals" "$([ -e "$H/o1" ] && echo yes || echo no)" no
# 2. the token: exactly one HELD block with a zero reserve
lock ACK-COV2D-OTHER-1 "$Z"
check "token absent" "$(run "$TOK" "$H/o2" 1)" 2
lock "PENDING-$TOK-123" "$Z"
check "PENDING only" "$(run "$TOK" "$H/o2" 1)" 2
lock "$TOK" 'cpu=0 gpu=0 pscratch=0 cfs=1'
check "non-zero reserve" "$(run "$TOK" "$H/o2" 1)" 2
lock "$TOK" 'cpu=0.0 gpu=0 pscratch=0 cfs=0'
check "reserve 0.0 is not the exact zero line" "$(run "$TOK" "$H/o2" 1)" 2
lock "$TOK" "$Z" "$TOK" "$Z"
check "token twice" "$(run "$TOK" "$H/o2" 1)" 2; check "  as not exactly one block" "$(why "token $TOK is not exactly one HELD block")" 1
lock "$TOK" 'cpu=0 gpu=0 pscratch=0 cfs=0.5'
check "reserve cfs=0.5 (the zero line as a prefix) refused" "$(run "$TOK" "$H/o2" 1)" 2; check "  as not status-only" "$(why "token $TOK is not a status-only window")" 1
printf 'token=ACK-COV2D-OTHER-1\ntoken=%s\nlane=x\nissued_utc=x\nlaunch_by_utc=x\nreserve=%s\n' "$TOK" "$Z" > "$T/.cov2d/window.lock"
check "the token on a block's 2nd line is not its block" "$(run "$TOK" "$H/o2" 1)" 2; check "  as not a HELD block" "$(why "token $TOK is not exactly one HELD block")" 1
lock ACK-COV2D-OTHER-1 'cpu=0 gpu=0 pscratch=0 cfs=0' "$TOK" 'cpu=30 gpu=0 pscratch=0 cfs=0'
check "another block's zero reserve does not count" "$(run "$TOK" "$H/o2" 1)" 2
rm -f "$T/.cov2d/window.lock"
check "no lock" "$(run "$TOK" "$H/o2" 1)" 2
ln -s "$H/elsewhere" "$T/.cov2d/window.lock"; lock_target=$H/elsewhere; block "$TOK" "$Z" > "$lock_target"
check "symlinked lock" "$(run "$TOK" "$H/o2" 1)" 2
rm -f "$T/.cov2d/window.lock"
lock ACK-COV2D-OTHER-1 'cpu=10 gpu=0 pscratch=0 cfs=0' "$TOK" "$Z"
check "second block, zero reserve: accepted" "$(run "$TOK" "$H/o2" 1)" 0
# 3. OUTDIR
check "relative OUTDIR" "$(run "$TOK" rel/o3 1)" 2; check "  as not absolute" "$(why "OUTDIR 'rel/o3' is not absolute")" 1
mkdir "$H/o3e"; check "existing OUTDIR" "$(run "$TOK" "$H/o3e" 1)" 2
ln -s "$H/nowhere" "$H/o3l"; check "dangling-symlink OUTDIR" "$(run "$TOK" "$H/o3l" 1)" 2; check "  as existing" "$(why "OUTDIR $H/o3l exists")" 1
check "dot component" "$(run "$TOK" "$H/./o3d" 1)" 2
check "dotdot component" "$(run "$TOK" "$H/x/../o3d" 1)" 2
check "bad character" "$(run "$TOK" "$H/o 3" 1)" 2
for v in COV2D_TEST_HOME=$T COV2D_TEST_REMOTE=$H/stub.sh COV2D_TEST_WALL=1; do
  check "${v%%=*} without COV2D_TEST=1" "$(env "$v" bash "$L" "$TOK" "$H/o3t" 1 > "$H/last.txt" 2>&1; echo $?)" 2
  check "  as test variables" "$(why "test variables set without COV2D_TEST=1")" 1
done
# 4. a clean run: the exact queries, nothing else
check "clean run" "$(run "$TOK" "$H/o4" 62899491,62899492)" 0
want="hostname
date [-u] [+%FT%TZ]
sacct [-X] [-P] [-j] [62899491,62899492] [-o] [JobID,JobName,Partition,QOS,State,ExitCode,Submit,Start,End,Elapsed,Timelimit,Reason]
squeue [--me] [-o] [%i|%j|%P|%q|%T|%r|%S|%M|%l]
squeue [--start] [--me] [-o] [%i|%j|%T|%r|%S]"
check "exactly these queries, in order" "$(cat "$H/fake.log")" "$want"
check "status.txt written" "$([ -f "$H/o4/status.txt" ] && echo yes)" yes
check "header line" "$(/usr/bin/grep -c '^status host=login99 utc=2026-12-09T12:00:00Z ids=62899491,62899492 qos=0$' "$H/o4/status.txt")" 1
check "sections" "$(/usr/bin/grep -E '^== ' "$H/o4/status.txt" | paste -sd'|' -)" "== sacct|== rc 0|== squeue --me|== rc 0|== squeue --start --me|== rc 0|== end"
check "OK line" "$(last | tail -1)" "STATUS OK: $H/o4/status.txt"
check "only status.txt in OUTDIR" "$(ls "$H/o4")" status.txt
check "--qos adds sacctmgr" "$(run "$TOK" "$H/o4q" 7 --qos)" 0
check "sacctmgr query" "$(tail -1 "$H/fake.log")" "sacctmgr [-P] [show] [qos]"
check "qos header" "$(/usr/bin/grep -c '^status host=login99 utc=[^ ]* ids=7 qos=1$' "$H/o4q/status.txt")" 1
# 5. failures: exit 3, OUTDIR kept
for c in sacct squeue sacctmgr; do
  check "$c fails -> 3" "$(FAKE_FAIL=$c run "$TOK" "$H/o5$c" 7 --qos)" 3
done
check "connect refused -> 3" "$(STUB_MODE=down run "$TOK" "$H/o5d" 7)" 3
check "the record kept" "$(/usr/bin/grep -c 'connect rc 255' "$H/o5d/status.txt")" 1
check "no end marker -> 3" "$(STUB_MODE=truncate run "$TOK" "$H/o5t" 7)" 3
check "an extra section -> 3" "$(STUB_MODE=extra run "$TOK" "$H/o5x" 7)" 3
check "complete output, connect rc 1 -> 3" "$(STUB_MODE=rcfail run "$TOK" "$H/o5r" 7)" 3
check "no header line -> 3" "$(STUB_MODE=noheader run "$TOK" "$H/o5n" 7)" 3
check "an extra rc line -> 3" "$(STUB_MODE=extrarc run "$TOK" "$H/o5e" 7)" 3
check "complete output, then walled (stub exits 0 on TERM) -> 3" "$(WALLV=2 STUB_MODE=slowend run "$TOK" "$H/o5s" 7)" 3
check "  the connect itself reported rc 0" "$(/usr/bin/grep -c '^connect rc 0;' "$H/o5s/status.txt")" 1
t0=$(date +%s)
check "hang -> wall -> 3" "$(WALLV=2 STUB_MODE=hang run "$TOK" "$H/o5h" 7)" 3
check "the wall line" "$(/usr/bin/grep -c '^LOCAL WALL: killed the connect after 2 s$' "$H/o5h/status.txt")" 1
check "wall within 15 s" "$([ $(( $(date +%s) - t0 )) -le 15 ] && echo yes)" yes
hp=$(cat "$H/hang.pid" 2>/dev/null); sleep 1   # the stub's own pid (not a system-wide pgrep: other lanes run sleep 30)
check "the hang stub recorded its pid" "$([[ $hp =~ ^[1-9][0-9]*$ ]] && echo yes)" yes
check "no sleep 30 left (the hang stub's pid is gone)" "$(kill -0 "$hp" 2>/dev/null && { ps -o pid,ppid,command -p "$hp" >&2; echo left; } || echo none)" none
# 6. the remote script runs only builtins and the five fakes (the fake PATH has nothing else)
check "no 'command not found' in any run" "$(cat "$H"/o*/status.txt | /usr/bin/grep -c 'command not found')" 0
# 7. the fence gate on the launcher itself
G=${COV2D_SSH_GATE:-$S/cov2d_ssh_gate.py}
if [ -f "$G" ]; then
  check "ssh gate CLEAR on the launcher" "$(/Users/josephbailey/miniconda3/bin/python3 -I "$G" "$L" | tail -1)" "SSH GATE: CLEAR (0 finding(s) in 1 file(s))"
fi
if [ "$fail" = 0 ]; then echo "ALL PASS ($n)"; exit 0; fi
echo "SOME FAILED ($fail)"; exit 1
