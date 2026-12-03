#!/bin/bash
# Harness for launch_fetch.sh. A stub `ssh` first on PATH answers every remote call and logs it. Every case first
# checks that `command -v ssh` is the stub, so no case can reach NERSC. Exit 0 only if every case gives its expected
# rc and its expected ssh-call count.
set -u
HERE=$(cd "$(dirname "$0")" && pwd -P)
L=$HERE/launch_fetch.sh
WT=${1:?usage: test_launch_fetch.sh WT_AT_M}
T=$(mktemp -d "$HOME/eavail139-draft/binding1/launch/t.XXXXXX")
mkdir "$T/bin"
cat > "$T/bin/ssh" <<'EOF'
#!/bin/bash
echo "$*" >> "$STUB_LOG"
case "$*" in
  *"sacct -X -n -P -j 62487548 -o JobID,JobName,State,ExitCode,Start,End,Elapsed"*) printf '%b' "$STUB_ROW"; exit 0 ;;
  *) exit 1 ;;
esac
EOF
chmod 755 "$T/bin/ssh"
pass=0; fail=0
run() { # name expected_rc expected_calls row [wt]
  local name=$1 want=$2 calls=$3 row=$4 wt=${5:-$WT}
  local d=$T/$name; mkdir "$d"; : > "$d/calls"; printf '62487548 21600 eav139_b1\n' > "$d/log"
  local got
  got=$(PATH="$T/bin:$PATH" bash -c 'command -v ssh')
  [ "$got" = "$T/bin/ssh" ] || { echo "ABORT: ssh resolves to $got, not the stub"; exit 99; }
  PATH="$T/bin:$PATH" STUB_LOG=$d/calls STUB_ROW=$row EAV139_LOG=$d/log EAV139_COV2D_ACK=TEST-NO-ACK \
      bash "$L" "$wt" "$d/OUT" > "$d/stdout" 2>&1
  local rc=$? n; n=$(wc -l < "$d/calls" | tr -d ' ')
  if [ "$rc" = "$want" ] && [ "$n" = "$calls" ]; then pass=$((pass + 1)); echo "ok   $name: rc $rc, ssh calls $n"
  else fail=$((fail + 1)); echo "FAIL $name: rc $rc (want $want), ssh calls $n (want $calls)"; sed 's/^/     /' "$d/stdout"; fi
}
# COMPLETED 0:0: the pre-step passes, and the bound fetch runs (its first call, the job's sacct, gets rc 1 from the stub)
run completed 6 2 '62487548|eav139_b1|COMPLETED|0:0|2026-12-02T18:30:00|2026-12-02T20:10:00|01:40:00\n'
run failed 9 1 '62487548|eav139_b1|FAILED|1:0|2026-12-02T18:30:00|2026-12-02T18:40:00|00:10:00\n'
run running 9 1 '62487548|eav139_b1|RUNNING|0:0|2026-12-02T18:30:00|Unknown|00:30:00\n'
run timeout 9 1 '62487548|eav139_b1|TIMEOUT|0:15|2026-12-02T18:30:00|2026-12-03T00:30:00|06:00:00\n'
run two_rows 9 1 '62487548|eav139_b1|COMPLETED|0:0|a|b|c\n62487548|eav139_b1|COMPLETED|0:0|a|b|c\n'
run wrong_job 9 1 '62433043|eav139_b1|COMPLETED|0:0|a|b|c\n'
run run1_job 9 1 '62433042|eav139_b1|COMPLETED|0:0|a|b|c\n'
run empty 9 1 ''
# local gates: no ssh call at all
D=$T/dirty-wt; git -C "$WT" worktree add -q --detach "$D" HEAD >/dev/null 2>&1 && touch "$D/untracked-file"
run dirty 3 0 '' "$D"
[ -d "$D" ] && rm -f "$D/untracked-file" && git -C "$WT" worktree remove "$D"
run not_a_repo 3 0 '' "$T"
echo "launch_fetch harness: $pass passed, $fail failed"
[ "$fail" = 0 ]
