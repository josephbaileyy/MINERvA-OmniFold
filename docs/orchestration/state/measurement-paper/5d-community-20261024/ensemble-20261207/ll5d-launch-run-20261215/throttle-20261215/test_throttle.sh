#!/bin/bash
# test_throttle.sh: offline tests of connect_throttle.sh's argument refusals and ll5d_throttle.sh's behaviour, with
# fake scontrol, squeue and sleep on PATH (no NERSC, no ssh: the launcher cases all stop before its lock and cert
# gates). Run: bash test_throttle.sh   -> "THROTTLE TESTS: N passed, 0 failed", exit 0 only if all pass.
set -u
HERE=$(cd "$(dirname "$0")" && pwd -P)
L=$HERE/connect_throttle.sh; R=$HERE/ll5d_throttle.sh
T=$(mktemp -d "${TMPDIR:-/tmp}/thr.XXXXXX") || exit 9
trap 'rm -rf -- "$T"' EXIT
pass=0; fail=0
ok()  { pass=$((pass + 1)); echo "ok   $1"; }
bad() { fail=$((fail + 1)); echo "FAIL $1"; }
expect() {   # expect <name> <want rc> <want substring> <got rc> <got output>
  if [ "$4" = "$2" ] && [[ "$5" == *"$3"* ]]; then ok "$1"; else bad "$1 (rc $4, want $2; output: ${5:0:300})"; fi
}
SHA=$(sha256sum "$L" | cut -d' ' -f1)
TOK=ACK-COV2D-ZZTEST-THROTTLE-NOT-A-WINDOW

# --- launcher: argument refusals (exit 2, before any gate)
o=$(bash "$L" "$SHA" "$TOK" throttle 63256804 128 2>&1); expect "L job id 63256804 (the repeat) refused" 2 "REFUSED: job id 63256804" $? "$o"
o=$(bash "$L" "$SHA" "$TOK" throttle 6325680 128 2>&1);  expect "L job id prefix refused" 2 "REFUSED: job id" $? "$o"
o=$(bash "$L" "$SHA" "$TOK" throttle 63256802 65 2>&1);  expect "L N=65 refused" 2 "REFUSED: N=65" $? "$o"
o=$(bash "$L" "$SHA" "$TOK" throttle 63256802 1280 2>&1); expect "L N=1280 refused" 2 "REFUSED: N=1280" $? "$o"
o=$(bash "$L" "$SHA" "$TOK" throttle 63256802 "" 2>&1);  expect "L empty N refused" 2 "REFUSED: N=" $? "$o"
o=$(bash "$L" "$SHA" "$TOK" throttle 63256802 2>&1);     expect "L missing N refused" 2 "REFUSED: usage" $? "$o"
o=$(bash "$L" "$SHA" "$TOK" throttle 63256802 128 --go 2>&1); expect "L bad 6th arg refused" 2 "REFUSED: usage" $? "$o"
o=$(bash "$L" "$SHA" "$TOK" fetch ensemble-ll5d-rerun-20261215T162854Z 2>&1); expect "L other mode refused" 2 "REFUSED: usage" $? "$o"
# --- launcher: the GO-sha gate and the window gate (exit 3; no lock written, no connect)
o=$(bash "$L" 0000000000000000000000000000000000000000000000000000000000000000 "$TOK" throttle 63256802 128 --check-only 2>&1)
expect "L wrong GO sha refused" 3 "REFUSED: the launcher is $SHA" $? "$o"
o=$(bash "$L" "$SHA" "$TOK" throttle 63256802 128 --check-only 2>&1)
expect "L token not in the window lock refused" 3 "REFUSED: no held cov2d window with token $TOK" $? "$o"

# --- remote script, with fakes
mkdir -p "$T/bin"
cat > "$T/bin/scontrol" <<'EOF'
#!/bin/bash
echo "scontrol $*" >> "$FAKE/calls"
case "$1" in
  show) [ -f "$FAKE/fail-show" ] && { echo "slurm_load_jobs error"; exit 1; }
        th=$(cat "$FAKE/throttle"); name=$(cat "$FAKE/name")
        echo "JobId=63256802 ArrayJobId=63256802 ArrayTaskId=219-414%$th ArrayTaskThrottle=$th JobName=$name UserId=josephrb(12345) GroupId=x JobState=PENDING Reason=JobArrayTaskLimit Dependency=(null)"
        echo "JobId=63265806 ArrayJobId=63256802 ArrayTaskId=169 ArrayTaskThrottle=$th JobName=$name UserId=josephrb(12345) GroupId=x JobState=FAILED Reason=NonZeroExitCode Dependency=(null)" ;;
  update) [ -f "$FAKE/fail-update" ] && exit 1
        v=${3#ArrayTaskThrottle=}; [ -f "$FAKE/ignore-update" ] || echo "$v" > "$FAKE/throttle" ;;
esac
EOF
cat > "$T/bin/squeue" <<'EOF'
#!/bin/bash
echo "squeue $*" >> "$FAKE/calls"
for i in 219 220 221; do echo "63256802_$i|PENDING|JobArrayTaskLimit|2026-12-15T13:47:18"; done
EOF
printf '#!/bin/bash\necho "sleep $*" >> "$FAKE/calls"\n' > "$T/bin/sleep"
chmod 755 "$T/bin/"*
run_r() {   # run_r <case dir> <args...>: runs the remote script as the launcher sends it (bash -s on stdin)
  local c=$1; shift
  FAKE=$c PATH="$T/bin:$PATH" bash -s "$@" < "$R" 2>&1
}
newcase() { local c=$T/$1; mkdir -p "$c"; echo 64 > "$c/throttle"; echo ensll5d_rerun_main > "$c/name"; : > "$c/calls"; echo "$c"; }
updates() { grep -c '^scontrol update' "$1/calls"; }

for a in "63256804 128" "63256803 128" "63256802 65" "63256802 129" "63256802 64x"; do
  c=$(newcase "ref-${a// /-}"); o=$(run_r "$c" $a); rc=$?
  expect "R refuses '$a'" 2 "REFUSED" $rc "$o"
  [ ! -s "$c/calls" ] && ok "R '$a': no scontrol or squeue call" || bad "R '$a' called: $(cat "$c/calls")"
done
c=$(newcase args1); o=$(run_r "$c" 63256802); expect "R one argument refused" 2 "REFUSED: usage" $? "$o"
c=$(newcase args3); o=$(run_r "$c" 63256802 128 x); expect "R three arguments refused" 2 "REFUSED: usage" $? "$o"

c=$(newcase owner); echo ensll5d_rerun_repeat > "$c/name"; o=$(run_r "$c" 63256802 128)
expect "R other job name: STOP" 3 "STOP: 0 of 2 records" $? "$o"
[ "$(updates "$c")" = 0 ] && ok "R other job name: no update" || bad "R other job name updated"

c=$(newcase noread); : > "$c/fail-show"; o=$(run_r "$c" 63256802 128)
expect "R unreadable job: STOP" 3 "STOP: cannot read job 63256802 before the update" $? "$o"
[ "$(updates "$c")" = 0 ] && ok "R unreadable job: no update" || bad "R unreadable job updated"

c=$(newcase good); o=$(run_r "$c" 63256802 128); rc=$?
expect "R 128: THROTTLE SET" 0 "THROTTLE SET: JobId=63256802 ArrayTaskThrottle=128" $rc "$o"
[ "$(updates "$c")" = 1 ] && grep -qx 'scontrol update JobId=63256802 ArrayTaskThrottle=128' "$c/calls" \
  && ok "R 128: exactly one update, exact arguments" || bad "R 128 calls: $(cat "$c/calls")"
grep -q 'sleep 30' "$c/calls" && ok "R 128: waits 30 s before the last read-back" || bad "R 128 did not sleep 30"
[[ "$o" == *"owner check: 2 of 2"* && "$o" == *"== before:"* && "$o" == *"== after+30s:"* && "$o" == *"3 PENDING|JobArrayTaskLimit"* ]] \
  && ok "R 128: owner check and before/after read-backs printed" || bad "R 128 read-backs missing: ${o:0:400}"

c=$(newcase revert); echo 128 > "$c/throttle"; o=$(run_r "$c" 63256802 64); rc=$?
expect "R 64 (revert): THROTTLE SET" 0 "ArrayTaskThrottle=64" $rc "$o"

c=$(newcase updfail); : > "$c/fail-update"; o=$(run_r "$c" 63256802 128)
expect "R update rc 1: STOP" 3 "STOP: the update returned 1" $? "$o"
[ "$(updates "$c")" = 1 ] && ok "R update rc 1: not retried" || bad "R update retried"

c=$(newcase ignored); : > "$c/ignore-update"; o=$(run_r "$c" 63256802 128)
expect "R update ignored by Slurm: STOP" 3 "STOP: no pending record reads ArrayTaskThrottle=128" $? "$o"

echo "THROTTLE TESTS: $pass passed, $fail failed"
[ "$fail" -eq 0 ]
