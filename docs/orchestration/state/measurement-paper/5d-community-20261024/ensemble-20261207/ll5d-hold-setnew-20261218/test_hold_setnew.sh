#!/bin/bash
# test_hold_setnew.sh: offline tests of connect_hold_setnew.sh (arguments, the committed-OUT job-id check, the gates
# and the one connect, with a fake ssh) and of ll5d_hold_setnew.sh (a stateful fake scontrol, fake squeue and sleep on
# PATH). No NERSC, no real cert, no real window: the launcher runs from a copy inside a throwaway git repo that holds
# the committed fleet-hosts.txt and fake committed set-new submit OUTs; the end-to-end cases rewrite only the copy's
# environment-bound block (lock, cert, ssh, OUT root, snapshot root) to throwaway files, the cert a self-signed one
# made here. Derived from ../ll5d-throttle-setnew-20261218/test_throttle_setnew.sh.
# Run: bash test_hold_setnew.sh   -> "HOLD-SETNEW TESTS: N passed, 0 failed", exit 0 only if all pass.
set -u
HERE=$(cd "$(dirname "$0")" && pwd -P)
L0=$HERE/connect_hold_setnew.sh; R=$HERE/ll5d_hold_setnew.sh
REAL=${HOLD_REAL_REPO:-$(git -C "$HERE" rev-parse --show-toplevel)} || exit 9   # mutants_hold_setnew.py runs copies
# the temp dir is under $HOME, not /tmp: the launcher's safe_dir refuses a snapshot root under a group/other-writable
# directory such as a 1777 /tmp (the fleet's /home/agent is 750); mktemp -d makes it 0700.
T=$(mktemp -d "$HOME/.hldn.XXXXXX") || exit 9
trap 'rm -rf -- "$T"' EXIT
pass=0; fail=0
ok()  { pass=$((pass + 1)); echo "ok   $1"; }
bad() { fail=$((fail + 1)); echo "FAIL $1"; }
expect() {   # expect <name> <want rc> <want substring> <got rc> <got output>
  if [ "$4" = "$2" ] && [[ "$5" == *"$3"* ]]; then ok "$1"; else bad "$1 (rc $4, want $2; output: ${5:0:400})"; fi
}
TOK=ACK-COV2D-ZZTEST-HOLDSETNEW-NOT-A-WINDOW

# --- the throwaway repo: fleet-hosts.txt from the real HEAD, the launcher pair at its real path, fake submit OUTs
E=docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207
PKG=$E/ll5d-hold-setnew-20261218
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
L=$G/$PKG/connect_hold_setnew.sh
SHA=$(sha256sum "$L" | cut -d' ' -f1)
[ "$SHA" = "$(sha256sum "$L0" | cut -d' ' -f1)" ] && ok "the copy is the launcher, byte for byte" || bad "copy differs"

# --- launcher: argument refusals (exit 2, before any gate)
run_l() { bash "$L" "$@" 2>&1; }
o=$(run_l "$SHA" "$TOK" hold 6340000 "$OK_REF");                 expect "L 7-digit job id refused" 2 "REFUSED: job id 6340000 is not 8 or 9 digits" $? "$o"
o=$(run_l "$SHA" "$TOK" release 63400002x "$OK_REF");             expect "L non-digit job id refused" 2 "REFUSED: job id" $? "$o"
o=$(run_l "$SHA" "$TOK" hold 63400002);                           expect "L missing OUTREF refused" 2 "REFUSED: usage" $? "$o"
o=$(run_l "$SHA" "$TOK" hold 63400002 128 "$OK_REF");             expect "L a throttle-style extra argument refused" 2 "REFUSED" $? "$o"
o=$(run_l "$SHA" "$TOK" hold 63400002 "$OK_REF" --go);            expect "L bad 6th arg refused" 2 "REFUSED: usage" $? "$o"
for m in throttle cancel requeue Hold fetch; do
  o=$(run_l "$SHA" "$TOK" $m 63400002 "$OK_REF");                 expect "L verb $m refused" 2 "REFUSED: usage" $? "$o"
done
o=$(run_l "$SHA" "$TOK" hold 63400002 "$P/submit-20261218T130000Z/s.out"); expect "L OUTREF without sha refused" 2 "is not <a set-new submit s.out repo path>:<sha256>" $? "$o"
o=$(run_l "$SHA" "$TOK" hold 63400002 "$E/elsewhere/s.out:${OK_REF##*:}"); expect "L OUTREF outside a submit dir refused" 2 "is not <a set-new submit s.out repo path>:<sha256>" $? "$o"
o=$(run_l "$SHA" "$TOK" hold 63400002 "/$OK_REF");                expect "L absolute OUTREF refused" 2 "is not <a set-new submit s.out repo path>:<sha256>" $? "$o"
o=$(run_l "$SHA" "$TOK" hold 63400002 "$P/submit-20261218T130500Z/s.out:$(sh_of "$P/submit-20261218T130500Z/s.out")")
expect "L uncommitted s.out refused" 2 "is not a committed file" $? "$o"
o=$(run_l "$SHA" "$TOK" hold 63400002 "${OK_REF%:*}:$(printf '0%.0s' {1..64})"); expect "L wrong OUT sha refused" 2 "is not committed with sha256" $? "$o"
for c in "130100Z:a rerun submit" "130200Z:two SUBMITTED lines" "130300Z:no SUBMITTED line" "130400Z:a malformed SUBMITTED line"; do
  d=${c%%:*}; f=$P/submit-20261218T$d/s.out
  o=$(run_l "$SHA" "$TOK" hold 63400012 "$f:$(sh_of "$f")"); expect "L OUT with ${c#*:} refused" 2 "does not hold exactly one SUBMITTED line of a set-new submit" $? "$o"
done
o=$(run_l "$SHA" "$TOK" hold 63400001 "$OK_REF");                 expect "L the first job's id refused" 2 "REFUSED: job id 63400001 is not the set-new main 63400002 or repeat 63400003" $? "$o"
o=$(run_l "$SHA" "$TOK" release 63400004 "$OK_REF");              expect "L a job id not in the OUT refused" 2 "is not the set-new main" $? "$o"
# --- launcher: the GO-sha and window gates (exit 3): the OUT check passed for main and for repeat
o=$(run_l 0000000000000000000000000000000000000000000000000000000000000000 "$TOK" hold 63400002 "$OK_REF" --check-only)
expect "L wrong GO sha refused (after the OUT check)" 3 "REFUSED: the launcher is $SHA" $? "$o"
o=$(run_l "$SHA" "$TOK" hold 63400002 "$OK_REF" --check-only); expect "L main: OUT check passes, window gate refuses" 3 "REFUSED: no held cov2d window with token $TOK" $? "$o"
o=$(run_l "$SHA" "$TOK" release 63400003 "$OK_REF" --check-only);  expect "L repeat: OUT check passes, window gate refuses" 3 "REFUSED: no held cov2d window with token $TOK" $? "$o"
# the working file is never read: a working-tree edit that names another main changes nothing
printf '%s\n' "${GOOD/main=63400002/main=63400099}" > "$G/$P/submit-20261218T130000Z/s.out"
o=$(run_l "$SHA" "$TOK" hold 63400099 "$OK_REF");         expect "L working-tree edit not read (its id refused)" 2 "is not the set-new main 63400002" $? "$o"
o=$(run_l "$SHA" "$TOK" hold 63400002 "$OK_REF" --check-only); expect "L working-tree edit not read (HEAD's id passes)" 3 "REFUSED: no held cov2d window" $? "$o"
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
L2=$G/$PKG/connect_hold_e2e.sh
/usr/bin/perl -0pe "s#^SSH=.*\$#SSH=$T/e2e/ssh#m; s#^LOCK=.*\$#LOCK=$T/e2e/window.lock#m; s#^CERT=.*\$#CERT=$T/e2e/key-cert.pub#m; s#^KEY=.*\$#KEY=$T/e2e/key#m; s#^OUTROOT=.*\$#OUTROOT=$T/e2e/out#m; s#^SNAPROOT=.*\$#SNAPROOT=$T/e2e/snap/s#m" "$L" > "$L2"
n=$(diff "$L" "$L2" | grep -c '^>'); [ "$n" = 6 ] && ok "e2e copy rewrites exactly 6 constants" || bad "e2e copy rewrote $n lines"
gq add -A && gq -c user.name=t -c user.email=t@t commit -qm e2e || exit 9
S2=$(sha256sum "$L2" | cut -d' ' -f1)
o=$(bash "$L2" "$S2" "$TOK" release 63400003 "$OK_REF" --check-only 2>&1); rc=$?
expect "E repeat --check-only: gates pass, role repeat named" 0 "job 63400003 (repeat, in HEAD:$P/submit-20261218T130000Z/s.out)" $rc "$o"
[ ! -e "$T/e2e/ssh-args" ] && ok "E --check-only: no connect" || bad "E --check-only connected"
o=$(bash "$L2" "$S2" "$TOK" hold 63400002 "$OK_REF" 2>&1); rc=$?
expect "E main: one connect, rc 0" 0 "step s ssh_rc=0" $rc "$o"
tail -1 "$T/e2e/ssh-args" | grep -qx 'exec timeout -k 10 420 nice -n 19 bash -s 63400002 hold main' \
  && ok "E main: remote command carries job, verb hold and role main" || bad "E main remote command: $(tail -1 "$T/e2e/ssh-args")"
cmp -s "$T/e2e/ssh-stdin" "$R" && ok "E main: the remote script sent is ll5d_hold_setnew.sh" || bad "E main sent other bytes"
O=$(ls -d "$T/e2e/out"/hold-* 2>/dev/null | head -1)
[ -n "$O" ] && grep -qx "${OK_REF##*:}  $P/submit-20261218T130000Z/s.out (HEAD) role=main job=63400002" "$O/submit-out.txt" \
  && ok "E main: OUT records submit-out.txt" || bad "E main submit-out.txt: $(cat "$O/submit-out.txt" 2>&1)"

rm -f "$T/e2e/ssh-args" "$T/e2e/ssh-stdin"
o=$(bash "$L2" "$S2" "$TOK" release 63400003 "$OK_REF" 2>&1); rc=$?
expect "E repeat release: one connect, rc 0" 0 "step s ssh_rc=0" $rc "$o"
tail -1 "$T/e2e/ssh-args" | grep -qx 'exec timeout -k 10 420 nice -n 19 bash -s 63400003 release repeat' \
  && ok "E repeat: remote command carries job, verb release and role repeat" || bad "E repeat remote command: $(tail -1 "$T/e2e/ssh-args")"
O=$(ls -d "$T/e2e/out"/release-* 2>/dev/null | head -1)
[ -n "$O" ] && grep -qx "${OK_REF##*:}  $P/submit-20261218T130000Z/s.out (HEAD) role=repeat job=63400003" "$O/submit-out.txt" \
  && ok "E repeat: release OUT dir named release-<UTC>, records submit-out.txt" || bad "E repeat release OUT: $(ls "$T/e2e/out")"

# --- remote script, with fakes: scontrol keeps the records in $FAKE/records and applies hold/release to them
mkdir -p "$T/bin"
cat > "$T/bin/scontrol" <<'FAKE_SCONTROL'
#!/bin/bash
echo "scontrol $*" >> "$FAKE/calls"
case "$1" in
  show) [ -f "$FAKE/fail-show" ] && { echo "slurm_load_jobs error"; exit 1; }
        cat "$FAKE/records" ;;
  hold|release)
        id=$2
        [ -f "$FAKE/fail-$1" ] && exit 1
        if [ -f "$FAKE/race-$id" ]; then          # the element started between the read and the call
          sed -i "s/^JobId=$id \(.*\)JobState=PENDING Priority=[0-9]* Reason=[^ ]*/JobId=$id \1JobState=RUNNING Priority=67688 Reason=None/" "$FAKE/records"
          echo "Job has already started"; exit 1
        fi
        grep -q "^JobId=$id .*JobState=PENDING" "$FAKE/records" || { echo "Job is not pending"; exit 1; }
        [ -f "$FAKE/ignore-$1" ] && exit 0
        if [ "$1" = hold ]; then
          sed -i "s/^JobId=$id \(.*\)Priority=[0-9]* Reason=[^ ]*/JobId=$id \1Priority=0 Reason=JobHeldUser/" "$FAKE/records"
        else
          sed -i "s/^JobId=$id \(.*\)Priority=0 Reason=JobHeldUser/JobId=$id \1Priority=67679 Reason=Priority/" "$FAKE/records"
        fi ;;
  *) echo "unexpected scontrol $*" >> "$FAKE/unexpected"; exit 1 ;;
esac
FAKE_SCONTROL
cat > "$T/bin/squeue" <<'FAKE_SQUEUE'
#!/bin/bash
echo "squeue $*" >> "$FAKE/calls"
grep -E 'JobState=(PENDING|RUNNING)' "$FAKE/records" | while read -r r; do
  id=$(grep -oE '^JobId=[0-9]+' <<< "$r"); st=$(grep -oE 'JobState=[A-Z]+' <<< "$r"); why=$(grep -oE 'Reason=[^ ]+' <<< "$r")
  echo "${id#JobId=}|${st#JobState=}|${why#Reason=}|67679"
done
FAKE_SQUEUE
printf '#!/bin/bash\necho "sleep $*" >> "$FAKE/calls"\n' > "$T/bin/sleep"
chmod 755 "$T/bin/scontrol" "$T/bin/squeue" "$T/bin/sleep"
run_r() {   # run_r <case dir> <args...>: runs the remote script as the launcher sends it (bash -s on stdin)
  local c=$1; shift
  FAKE=$c PATH="$T/bin:$PATH" bash -s "$@" < "$R" 2>&1
}
rec() {   # rec <JobId> <ArrayTaskId> <name> <state> <priority> <reason>
  echo "JobId=$1 ArrayJobId=63400002 ArrayTaskId=$2 JobName=$3 UserId=josephrb(12345) GroupId=x JobState=$4 Priority=$5 Reason=$6 Dependency=(null)"
}
newcase() {   # newcase <dir> [name]: the unsplit pending remainder, a split pending task, a running and a completed one
  local c=$T/$1 n=${2:-ensll5d_new_main}; mkdir -p "$c"; : > "$c/calls"
  { rec 63400002 "10-974%64" "$n" PENDING 67679 Priority; rec 63400150 9 "$n" PENDING 67679 Priority
    rec 63400151 8 "$n" RUNNING 67688 None; rec 63400100 3 "$n" COMPLETED 67679 None; } > "$c/records"
  echo "$c"
}
calls() { grep -cE "^scontrol (hold|release)" "$1/calls"; }
hr() { grep -E '^scontrol (hold|release)' "$1/calls" | tr '\n' ';'; }

for a in "6340000 hold main" "634000020 hold mainx" "63400002 Hold main" "63400002 cancel main" "63400002 throttle main" "63400002 hold first" "x63400002 hold main" "63400002 release Main"; do
  c=$(newcase "ref-${a// /-}"); o=$(run_r "$c" $a); rc=$?
  expect "R refuses '$a'" 2 "REFUSED" $rc "$o"
  [ ! -s "$c/calls" ] && ok "R '$a': no scontrol or squeue call" || bad "R '$a' called: $(cat "$c/calls")"
done
c=$(newcase args2); o=$(run_r "$c" 63400002 hold); expect "R two arguments refused" 2 "REFUSED: usage" $? "$o"
c=$(newcase args4); o=$(run_r "$c" 63400002 hold main x); expect "R four arguments refused" 2 "REFUSED: usage" $? "$o"

c=$(newcase owner ensll5d_new_repeat); o=$(run_r "$c" 63400002 hold main)
expect "R main asked, records are repeat: STOP" 3 "STOP: 0 of 4 records are JobName=ensll5d_new_main" $? "$o"
[ "$(calls "$c")" = 0 ] && ok "R role/name mismatch: no hold" || bad "R role/name mismatch held"
c=$(newcase rerunname ensll5d_rerun_main); o=$(run_r "$c" 63400002 hold main)
expect "R a rerun array: STOP" 3 "STOP: 0 of 4 records" $? "$o"
c=$(newcase mixed); sed -i '2s/UserId=josephrb(12345)/UserId=someone(1)/' "$c/records"; o=$(run_r "$c" 63400002 hold main)
expect "R one record of another user: STOP" 3 "STOP: 3 of 4 records" $? "$o"
[ "$(calls "$c")" = 0 ] && ok "R another user's record: no hold" || bad "R another user's record: held"
c=$(newcase mixname); sed -i '3s/JobName=ensll5d_new_main/JobName=ensll5d_new_repeat/' "$c/records"; o=$(run_r "$c" 63400002 hold main)
expect "R one record of another name: STOP" 3 "STOP: 3 of 4 records" $? "$o"
c=$(newcase badid); sed -i '2s/^JobId=63400150/JobId=6340015x/' "$c/records"; o=$(run_r "$c" 63400002 hold main)
expect "R a malformed JobId: STOP" 3 "is not 8 or 9 digits; nothing changed" $? "$o"
[ "$(calls "$c")" = 0 ] && ok "R malformed JobId: no hold (not even the good record before it)" || bad "R malformed JobId: held"
c=$(newcase noread); : > "$c/fail-show"; o=$(run_r "$c" 63400002 hold main)
expect "R unreadable job: STOP" 3 "STOP: cannot read job 63400002 before the hold" $? "$o"
[ "$(calls "$c")" = 0 ] && ok "R unreadable job: no hold" || bad "R unreadable job held"
c=$(newcase empty); : > "$c/records"; o=$(run_r "$c" 63400002 hold main)
expect "R no records: STOP" 3 "STOP: 0 of 0 records" $? "$o"

c=$(newcase good); o=$(run_r "$c" 63400002 hold main); rc=$?
expect "R hold main: HELD" 0 "HELD: JobId=63400002 role main: 2 PENDING record(s) held (0 call(s) nonzero)" $rc "$o"
[ "$(hr "$c")" = "scontrol hold 63400002;scontrol hold 63400150;" ] \
  && ok "R hold main: exactly the two PENDING JobIds (split one included), never the RUNNING or COMPLETED" || bad "R hold calls: $(cat "$c/calls")"
grep -qx 'sleep 30' "$c/calls" && ok "R hold: waits 30 s before the last read-back" || bad "R did not sleep 30"
[ "$(grep -c '^squeue --me -r -j 63400002 -h -o %i|%T|%r|%Q$' "$c/calls")" = 3 ] && ok "R hold: three squeue -r read-backs of this job only" || bad "R squeue calls: $(grep squeue "$c/calls")"
[[ "$o" == *"owner check: 4 of 4 records are ensll5d_new_main"* && "$o" == *"== before:"* && "$o" == *"== after+30s:"* && "$o" == *"2 PENDING|JobHeldUser"* ]] \
  && ok "R hold: owner check and before/after read-backs printed" || bad "R read-backs missing: ${o:0:600}"
[ ! -e "$c/unexpected" ] && ok "R hold: no other scontrol verb" || bad "R other verbs: $(cat "$c/unexpected")"
: > "$c/calls"; o=$(run_r "$c" 63400002 hold main); rc=$?
expect "R hold again: nothing left to hold, still HELD" 0 "HELD: JobId=63400002 role main: 2 PENDING" $rc "$o"
[ "$(calls "$c")" = 0 ] && ok "R hold again: no call (already held skipped)" || bad "R hold again called: $(cat "$c/calls")"
: > "$c/calls"; o=$(run_r "$c" 63400002 release main); rc=$?
expect "R release main: RELEASED" 0 "RELEASED: JobId=63400002 role main: 2 PENDING record(s), none held (0 call(s) nonzero)" $rc "$o"
[ "$(hr "$c")" = "scontrol release 63400002;scontrol release 63400150;" ] \
  && ok "R release: exactly the held PENDING JobIds" || bad "R release calls: $(cat "$c/calls")"
c=$(newcase relnone); o=$(run_r "$c" 63400002 release main); rc=$?
expect "R release with nothing held: RELEASED, no call" 0 "RELEASED: JobId=63400002 role main: 2 PENDING record(s), none held (0 call" $rc "$o"
[ "$(calls "$c")" = 0 ] && ok "R release nothing held: no call" || bad "R release nothing held called"
c=$(newcase partial); sed -i '1s/Priority=67679 Reason=Priority/Priority=0 Reason=JobHeldUser/' "$c/records"; o=$(run_r "$c" 63400002 release main); rc=$?
[ "$(hr "$c")" = "scontrol release 63400002;" ] && ok "R release: only the held record is named" || bad "R partial release calls: $(cat "$c/calls")"
expect "R partial release: RELEASED" 0 "RELEASED:" $rc "$o"
c=$(newcase partialh); sed -i '1s/Priority=67679 Reason=Priority/Priority=0 Reason=JobHeldUser/' "$c/records"; o=$(run_r "$c" 63400002 hold main); rc=$?
[ "$(hr "$c")" = "scontrol hold 63400150;" ] && ok "R hold: an already-held record is skipped" || bad "R partial hold calls: $(cat "$c/calls")"
c=$(newcase heldrun); sed -i '3s/Priority=67688 Reason=None/Priority=0 Reason=None/' "$c/records"; o=$(run_r "$c" 63400002 release main)
[ "$(calls "$c")" = 0 ] && ok "R release: a RUNNING record is never named, even at Priority=0" || bad "R release named RUNNING: $(cat "$c/calls")"

c=$(newcase reasononly); sed -i '1s/Reason=Priority/Reason=JobHeldUser/' "$c/records"; o=$(run_r "$c" 63400002 release main)
[ "$(hr "$c")" = "scontrol release 63400002;" ] && ok "R release: Reason=JobHeldUser counts as held even at Priority>0" || bad "R reason-only release calls: $(cat "$c/calls")"
c=$(newcase reasononlyh); sed -i '1s/Reason=Priority/Reason=JobHeldUser/' "$c/records"; o=$(run_r "$c" 63400002 hold main)
[ "$(hr "$c")" = "scontrol hold 63400150;" ] && ok "R hold: a Reason=JobHeldUser record is skipped" || bad "R reason-only hold calls: $(cat "$c/calls")"

c=$(newcase rep ensll5d_new_repeat); sed -i 's/Reason=Priority/Reason=Dependency/' "$c/records"; o=$(run_r "$c" 63400002 hold repeat); rc=$?
expect "R hold repeat (Dependency-pending): HELD" 0 "HELD: JobId=63400002 role repeat: 2 PENDING" $rc "$o"

c=$(newcase holdfail); : > "$c/fail-hold"; o=$(run_r "$c" 63400002 hold main)
expect "R hold calls fail: STOP" 3 "STOP: 2 PENDING record(s) are not held 30 s after the hold" $? "$o"
[ "$(calls "$c")" = 2 ] && ok "R hold calls fail: each tried once, not retried" || bad "R hold retried: $(cat "$c/calls")"
c=$(newcase holdignored); : > "$c/ignore-hold"; o=$(run_r "$c" 63400002 hold main)
expect "R hold ignored by Slurm: STOP" 3 "are not held 30 s after the hold" $? "$o"
c=$(newcase relignored); sed -i '1,2s/Priority=67679 Reason=Priority/Priority=0 Reason=JobHeldUser/' "$c/records"; : > "$c/ignore-release"
o=$(run_r "$c" 63400002 release main); expect "R release ignored by Slurm: STOP" 3 "STOP: 2 PENDING record(s) are still held 30 s after the release" $? "$o"
c=$(newcase race); : > "$c/race-63400150"; o=$(run_r "$c" 63400002 hold main); rc=$?
expect "R an element starts between read and hold: judged by the read-back, HELD" 0 "HELD: JobId=63400002 role main: 1 PENDING record(s) held (1 call(s) nonzero)" $rc "$o"

echo "HOLD-SETNEW TESTS: $pass passed, $fail failed"
[ "$fail" -eq 0 ]
