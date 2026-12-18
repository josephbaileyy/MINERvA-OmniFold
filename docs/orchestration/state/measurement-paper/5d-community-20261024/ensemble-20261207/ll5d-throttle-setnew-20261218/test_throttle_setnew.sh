#!/bin/bash
# test_throttle_setnew.sh: offline tests of connect_throttle_setnew.sh (arguments, the committed-OUT job-id check, the
# gates and the one connect, with a fake ssh) and of ll5d_throttle_setnew.sh (fake scontrol, squeue and sleep on
# PATH). No NERSC, no real cert, no real window: the launcher runs from a copy inside a throwaway git repo that holds
# the committed fleet-hosts.txt (so the fleet power predicate can pass on a listed host) and fake committed set-new
# submit OUTs; the end-to-end cases rewrite only the copy's environment-bound block (lock, cert, ssh, OUT root,
# snapshot root) to throwaway files, the cert a self-signed one made here. Derived from
# ll5d-launch-run-20261215/throttle-20261215/test_throttle.sh.
# Run: bash test_throttle_setnew.sh   -> "THROTTLE-SETNEW TESTS: N passed, 0 failed", exit 0 only if all pass.
set -u
HERE=$(cd "$(dirname "$0")" && pwd -P)
L0=$HERE/connect_throttle_setnew.sh; R=$HERE/ll5d_throttle_setnew.sh
REAL=${THR_REAL_REPO:-$(git -C "$HERE" rev-parse --show-toplevel)} || exit 9   # mutants_throttle_setnew.py runs copies
# the temp dir is under $HOME, not /tmp: the launcher's safe_dir refuses a snapshot root under a group/other-writable
# directory such as a 1777 /tmp (the fleet's /home/agent is 750); mktemp -d makes it 0700.
T=$(mktemp -d "$HOME/.thrn.XXXXXX") || exit 9
trap 'rm -rf -- "$T"' EXIT
pass=0; fail=0
ok()  { pass=$((pass + 1)); echo "ok   $1"; }
bad() { fail=$((fail + 1)); echo "FAIL $1"; }
expect() {   # expect <name> <want rc> <want substring> <got rc> <got output>
  if [ "$4" = "$2" ] && [[ "$5" == *"$3"* ]]; then ok "$1"; else bad "$1 (rc $4, want $2; output: ${5:0:400})"; fi
}
TOK=ACK-COV2D-ZZTEST-THROTTLESETNEW-NOT-A-WINDOW

# --- the throwaway repo: fleet-hosts.txt from the real HEAD, the launcher pair at its real path, fake submit OUTs
E=docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207
PKG=$E/ll5d-throttle-setnew-20261218
G=$T/repo; mkdir -p "$G/docs/orchestration" "$G/$PKG"
git -C "$REAL" show HEAD:docs/orchestration/fleet-hosts.txt > "$G/docs/orchestration/fleet-hosts.txt" || exit 9
cp "$L0" "$R" "$G/$PKG/"
mkout() {   # mkout <run dir> <body>
  mkdir -p "$G/$E/$1"; printf '%s\n' "$2" > "$G/$E/$1/s.out"
}
GOOD='SUBMITTED first=63400001 main=63400002 repeat=63400003 array=0-974%64 PW=/pscratch/sd/j/josephrb/ensemble-ll5d-new-20261218T130000Z'
mkout ll5d-launch-run-20261218/submit-20261218T130000Z "$(printf 'plan: tasks=975\n%s\nDONE' "$GOOD")"
mkout ll5d-launch-run-20261218/submit-20261218T130100Z "SUBMITTED first=63400011 main=63400012 repeat=63400013 array=169,224%64 PW=/pscratch/sd/j/josephrb/ensemble-ll5d-rerun-20261218T130100Z"
mkout ll5d-launch-run-20261218/submit-20261218T130200Z "$(printf '%s\n%s' "$GOOD" "$GOOD")"
mkout ll5d-launch-run-20261218/submit-20261218T130300Z "plan: tasks=975 (no SUBMITTED line)"
mkout ll5d-launch-run-20261218/submit-20261218T130400Z "SUBMITTED first=63400001 main=63400002 repeat=63400003 array=0-974%64 PW=/pscratch/sd/j/josephrb/ensemble-ll5d-new-20261218T130000Z extra"
gq() { /usr/bin/env -i PATH=/usr/bin:/bin HOME="$T" git -C "$G" "$@"; }
gq init -q && gq add -A && gq -c user.name=t -c user.email=t@t commit -qm fixture || exit 9
mkout ll5d-launch-run-20261218/submit-20261218T130500Z "$GOOD"          # never committed
P=$E/ll5d-launch-run-20261218
sh_of() { sha256sum "$G/$1" | cut -d' ' -f1; }
OK_REF=$P/submit-20261218T130000Z/s.out:$(sh_of "$P/submit-20261218T130000Z/s.out")
L=$G/$PKG/connect_throttle_setnew.sh
SHA=$(sha256sum "$L" | cut -d' ' -f1)
[ "$SHA" = "$(sha256sum "$L0" | cut -d' ' -f1)" ] && ok "the copy is the launcher, byte for byte" || bad "copy differs"

# --- launcher: argument refusals (exit 2, before any gate)
run_l() { bash "$L" "$@" 2>&1; }
o=$(run_l "$SHA" "$TOK" throttle 6340000 128 "$OK_REF");          expect "L 7-digit job id refused" 2 "REFUSED: job id 6340000 is not 8 or 9 digits" $? "$o"
o=$(run_l "$SHA" "$TOK" throttle 63400002x 128 "$OK_REF");        expect "L non-digit job id refused" 2 "REFUSED: job id" $? "$o"
o=$(run_l "$SHA" "$TOK" throttle 63400002 65 "$OK_REF");          expect "L N=65 refused" 2 "REFUSED: N=65" $? "$o"
o=$(run_l "$SHA" "$TOK" throttle 63400002 128);                   expect "L missing OUTREF refused" 2 "REFUSED: usage" $? "$o"
o=$(run_l "$SHA" "$TOK" throttle 63400002 128 "$OK_REF" --go);    expect "L bad 7th arg refused" 2 "REFUSED: usage" $? "$o"
o=$(run_l "$SHA" "$TOK" fetch x);                                 expect "L other mode refused" 2 "REFUSED: usage" $? "$o"
o=$(run_l "$SHA" "$TOK" throttle 63400002 128 "$P/submit-20261218T130000Z/s.out"); expect "L OUTREF without sha refused" 2 "is not <a set-new submit s.out repo path>:<sha256>" $? "$o"
o=$(run_l "$SHA" "$TOK" throttle 63400002 128 "$E/elsewhere/s.out:${OK_REF##*:}"); expect "L OUTREF outside a submit dir refused" 2 "is not <a set-new submit s.out repo path>:<sha256>" $? "$o"
o=$(run_l "$SHA" "$TOK" throttle 63400002 128 "/$OK_REF");        expect "L absolute OUTREF refused" 2 "is not <a set-new submit s.out repo path>:<sha256>" $? "$o"
o=$(run_l "$SHA" "$TOK" throttle 63400002 128 "$P/submit-20261218T130500Z/s.out:$(sh_of "$P/submit-20261218T130500Z/s.out")")
expect "L uncommitted s.out refused" 2 "is not a committed file" $? "$o"
o=$(run_l "$SHA" "$TOK" throttle 63400002 128 "${OK_REF%:*}:$(printf '0%.0s' {1..64})"); expect "L wrong OUT sha refused" 2 "is not committed with sha256" $? "$o"
for c in "130100Z:a rerun submit" "130200Z:two SUBMITTED lines" "130300Z:no SUBMITTED line" "130400Z:a malformed SUBMITTED line"; do
  d=${c%%:*}; f=$P/submit-20261218T$d/s.out
  o=$(run_l "$SHA" "$TOK" throttle 63400012 128 "$f:$(sh_of "$f")"); expect "L OUT with ${c#*:} refused" 2 "does not hold exactly one SUBMITTED line of a set-new submit" $? "$o"
done
o=$(run_l "$SHA" "$TOK" throttle 63400001 128 "$OK_REF");         expect "L the first job's id refused" 2 "REFUSED: job id 63400001 is not the set-new main 63400002 or repeat 63400003" $? "$o"
o=$(run_l "$SHA" "$TOK" throttle 63400004 128 "$OK_REF");         expect "L a job id not in the OUT refused" 2 "is not the set-new main" $? "$o"
# --- launcher: the GO-sha and window gates (exit 3): the OUT check passed for main and for repeat
o=$(run_l 0000000000000000000000000000000000000000000000000000000000000000 "$TOK" throttle 63400002 128 "$OK_REF" --check-only)
expect "L wrong GO sha refused (after the OUT check)" 3 "REFUSED: the launcher is $SHA" $? "$o"
o=$(run_l "$SHA" "$TOK" throttle 63400002 128 "$OK_REF" --check-only); expect "L main: OUT check passes, window gate refuses" 3 "REFUSED: no held cov2d window with token $TOK" $? "$o"
o=$(run_l "$SHA" "$TOK" throttle 63400003 64 "$OK_REF" --check-only);  expect "L repeat: OUT check passes, window gate refuses" 3 "REFUSED: no held cov2d window with token $TOK" $? "$o"
# the working file is never read: a working-tree edit that names another main changes nothing
printf '%s\n' "${GOOD/main=63400002/main=63400099}" > "$G/$P/submit-20261218T130000Z/s.out"
o=$(run_l "$SHA" "$TOK" throttle 63400099 128 "$OK_REF");         expect "L working-tree edit not read (its id refused)" 2 "is not the set-new main 63400002" $? "$o"
o=$(run_l "$SHA" "$TOK" throttle 63400002 128 "$OK_REF" --check-only); expect "L working-tree edit not read (HEAD's id passes)" 3 "REFUSED: no held cov2d window" $? "$o"
gq checkout -q -- "$P/submit-20261218T130000Z/s.out"

# --- end to end on a rewritten copy: throwaway lock, self-signed cert, fake ssh, temp OUT root
mkdir -m 0700 "$T/e2e" "$T/e2e/snap"; mkdir -p "$T/e2e/out"
ssh-keygen -q -t ed25519 -N '' -f "$T/e2e/ca" -C zz-test-ca </dev/null && ssh-keygen -q -t ed25519 -N '' -f "$T/e2e/key" -C zz-test </dev/null \
  && ssh-keygen -q -s "$T/e2e/ca" -I zz-test -n zz -V -5m:+2h "$T/e2e/key.pub" </dev/null || exit 9
echo "token=$TOK" > "$T/e2e/window.lock"
cat > "$T/e2e/ssh" <<EOF
#!/bin/bash
printf '%s\n' "\$@" > "$T/e2e/ssh-args"; cat > "$T/e2e/ssh-stdin"; echo "fake remote ran"; exit 0
EOF
chmod 755 "$T/e2e/ssh"
L2=$G/$PKG/connect_throttle_e2e.sh
/usr/bin/perl -0pe "s#^SSH=.*\$#SSH=$T/e2e/ssh#m; s#^LOCK=.*\$#LOCK=$T/e2e/window.lock#m; s#^CERT=.*\$#CERT=$T/e2e/key-cert.pub#m; s#^KEY=.*\$#KEY=$T/e2e/key#m; s#^OUTROOT=.*\$#OUTROOT=$T/e2e/out#m; s#^SNAPROOT=.*\$#SNAPROOT=$T/e2e/snap/s#m" "$L" > "$L2"
n=$(diff "$L" "$L2" | grep -c '^>'); [ "$n" = 6 ] && ok "e2e copy rewrites exactly 6 constants" || bad "e2e copy rewrote $n lines"
gq add -A && gq -c user.name=t -c user.email=t@t commit -qm e2e || exit 9
S2=$(sha256sum "$L2" | cut -d' ' -f1)
o=$(bash "$L2" "$S2" "$TOK" throttle 63400003 128 "$OK_REF" --check-only 2>&1); rc=$?
expect "E repeat --check-only: gates pass, role repeat named" 0 "job 63400003 (repeat, in HEAD:$P/submit-20261218T130000Z/s.out)" $rc "$o"
[ ! -e "$T/e2e/ssh-args" ] && ok "E --check-only: no connect" || bad "E --check-only connected"
o=$(bash "$L2" "$S2" "$TOK" throttle 63400002 128 "$OK_REF" 2>&1); rc=$?
expect "E main: one connect, rc 0" 0 "step s ssh_rc=0" $rc "$o"
tail -1 "$T/e2e/ssh-args" | grep -qx 'exec timeout -k 10 180 nice -n 19 bash -s 63400002 128 main' \
  && ok "E main: remote command carries job, N and role main" || bad "E main remote command: $(tail -1 "$T/e2e/ssh-args")"
cmp -s "$T/e2e/ssh-stdin" "$R" && ok "E main: the remote script sent is ll5d_throttle_setnew.sh" || bad "E main sent other bytes"
O=$(ls -d "$T/e2e/out"/throttle-* 2>/dev/null | head -1)
[ -n "$O" ] && grep -qx "${OK_REF##*:}  $P/submit-20261218T130000Z/s.out (HEAD) role=main job=63400002" "$O/submit-out.txt" \
  && ok "E main: OUT records submit-out.txt" || bad "E main submit-out.txt: $(cat "$O/submit-out.txt" 2>&1)"

# --- remote script, with fakes
mkdir -p "$T/bin"
cat > "$T/bin/scontrol" <<'EOF'
#!/bin/bash
echo "scontrol $*" >> "$FAKE/calls"
case "$1" in
  show) [ -f "$FAKE/fail-show" ] && { echo "slurm_load_jobs error"; exit 1; }
        th=$(cat "$FAKE/throttle"); name=$(cat "$FAKE/name")
        echo "JobId=63400002 ArrayJobId=63400002 ArrayTaskId=64-974%$th ArrayTaskThrottle=$th JobName=$name UserId=josephrb(12345) GroupId=x JobState=PENDING Reason=JobArrayTaskLimit Dependency=(null)"
        echo "JobId=63400100 ArrayJobId=63400002 ArrayTaskId=3 ArrayTaskThrottle=$th JobName=$name UserId=josephrb(12345) GroupId=x JobState=FAILED Reason=NonZeroExitCode Dependency=(null)" ;;
  update) [ -f "$FAKE/fail-update" ] && exit 1
        v=${3#ArrayTaskThrottle=}; [ -f "$FAKE/ignore-update" ] || echo "$v" > "$FAKE/throttle" ;;
esac
EOF
cat > "$T/bin/squeue" <<'EOF'
#!/bin/bash
echo "squeue $*" >> "$FAKE/calls"
for i in 64 65 66; do echo "63400002_$i|PENDING|JobArrayTaskLimit|2026-12-18T13:47:18"; done
EOF
printf '#!/bin/bash\necho "sleep $*" >> "$FAKE/calls"\n' > "$T/bin/sleep"
chmod 755 "$T/bin/"*
run_r() {   # run_r <case dir> <args...>: runs the remote script as the launcher sends it (bash -s on stdin)
  local c=$1; shift
  FAKE=$c PATH="$T/bin:$PATH" bash -s "$@" < "$R" 2>&1
}
newcase() { local c=$T/$1; mkdir -p "$c"; echo 64 > "$c/throttle"; echo "${2:-ensll5d_new_main}" > "$c/name"; : > "$c/calls"; echo "$c"; }
updates() { grep -c '^scontrol update' "$1/calls"; }

for a in "6340000 128 main" "634000020 128 mainx" "63400002 65 main" "63400002 129 main" "63400002 128 first" "63400002 128 Main" "x63400002 128 main"; do
  c=$(newcase "ref-${a// /-}"); o=$(run_r "$c" $a); rc=$?
  expect "R refuses '$a'" 2 "REFUSED" $rc "$o"
  [ ! -s "$c/calls" ] && ok "R '$a': no scontrol or squeue call" || bad "R '$a' called: $(cat "$c/calls")"
done
c=$(newcase args2); o=$(run_r "$c" 63400002 128); expect "R two arguments refused" 2 "REFUSED: usage" $? "$o"
c=$(newcase args4); o=$(run_r "$c" 63400002 128 main x); expect "R four arguments refused" 2 "REFUSED: usage" $? "$o"

c=$(newcase owner ensll5d_new_repeat); o=$(run_r "$c" 63400002 128 main)
expect "R main asked, records are repeat: STOP" 3 "STOP: 0 of 2 records are JobName=ensll5d_new_main" $? "$o"
[ "$(updates "$c")" = 0 ] && ok "R role/name mismatch: no update" || bad "R role/name mismatch updated"
c=$(newcase rerunname ensll5d_rerun_main); o=$(run_r "$c" 63400002 128 main)
expect "R a rerun array: STOP" 3 "STOP: 0 of 2 records" $? "$o"
[ "$(updates "$c")" = 0 ] && ok "R rerun array: no update" || bad "R rerun array updated"

c=$(newcase noread); : > "$c/fail-show"; o=$(run_r "$c" 63400002 128 main)
expect "R unreadable job: STOP" 3 "STOP: cannot read job 63400002 before the update" $? "$o"
[ "$(updates "$c")" = 0 ] && ok "R unreadable job: no update" || bad "R unreadable job updated"

c=$(newcase good); o=$(run_r "$c" 63400002 128 main); rc=$?
expect "R main 128: THROTTLE SET" 0 "THROTTLE SET: JobId=63400002 ArrayTaskThrottle=128" $rc "$o"
[ "$(updates "$c")" = 1 ] && grep -qx 'scontrol update JobId=63400002 ArrayTaskThrottle=128' "$c/calls" \
  && ok "R main 128: exactly one update, exact arguments" || bad "R main 128 calls: $(cat "$c/calls")"
grep -q 'sleep 30' "$c/calls" && ok "R main 128: waits 30 s before the last read-back" || bad "R did not sleep 30"
[[ "$o" == *"owner check: 2 of 2 records are ensll5d_new_main"* && "$o" == *"== before:"* && "$o" == *"== after+30s:"* && "$o" == *"3 PENDING|JobArrayTaskLimit"* ]] \
  && ok "R main 128: owner check and before/after read-backs printed" || bad "R read-backs missing: ${o:0:400}"

c=$(newcase rep ensll5d_new_repeat); o=$(run_r "$c" 63400002 128 repeat); rc=$?
expect "R repeat 128: THROTTLE SET" 0 "THROTTLE SET: JobId=63400002 ArrayTaskThrottle=128" $rc "$o"
c=$(newcase revert); echo 128 > "$c/throttle"; o=$(run_r "$c" 63400002 64 main); rc=$?
expect "R 64 (revert): THROTTLE SET" 0 "ArrayTaskThrottle=64" $rc "$o"

c=$(newcase updfail); : > "$c/fail-update"; o=$(run_r "$c" 63400002 128 main)
expect "R update rc 1: STOP" 3 "STOP: the update returned 1" $? "$o"
[ "$(updates "$c")" = 1 ] && ok "R update rc 1: not retried" || bad "R update retried"
c=$(newcase ignored); : > "$c/ignore-update"; o=$(run_r "$c" 63400002 128 main)
expect "R update ignored by Slurm: STOP" 3 "STOP: no pending record reads ArrayTaskThrottle=128" $? "$o"

echo "THROTTLE-SETNEW TESTS: $pass passed, $fail failed"
[ "$fail" -eq 0 ]
