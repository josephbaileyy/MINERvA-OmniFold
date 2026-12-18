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
printf '%s\n' "\$@" > "$T/e2e/ssh-args"; cat > "$T/e2e/ssh-stdin"; echo connect >> "$T/e2e/ssh-count"; echo "fake remote ran"; exit 0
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

[ "$(wc -l < "$T/e2e/ssh-count")" = 1 ] && ok "E main: exactly one connect" || bad "E main connects: $(wc -l < "$T/e2e/ssh-count")"
rm -f "$T/e2e/ssh-args" "$T/e2e/ssh-stdin"
o=$(bash "$L2" "$S2" "$TOK" release 63400003 "$OK_REF" 2>&1); rc=$?
expect "E repeat release: one connect, rc 0" 0 "step s ssh_rc=0" $rc "$o"
tail -1 "$T/e2e/ssh-args" | grep -qx 'exec timeout -k 10 420 nice -n 19 bash -s 63400003 release repeat' \
  && ok "E repeat: remote command carries job, verb release and role repeat" || bad "E repeat remote command: $(tail -1 "$T/e2e/ssh-args")"
O=$(ls -d "$T/e2e/out"/release-* 2>/dev/null | head -1)
[ -n "$O" ] && grep -qx "${OK_REF##*:}  $P/submit-20261218T130000Z/s.out (HEAD) role=repeat job=63400003" "$O/submit-out.txt" \
  && ok "E repeat: release OUT dir named release-<UTC>, records submit-out.txt" || bad "E repeat release OUT: $(ls "$T/e2e/out")"
[ "$(wc -l < "$T/e2e/ssh-count")" = 2 ] && ok "E repeat: exactly one more connect" || bad "E connects after release: $(wc -l < "$T/e2e/ssh-count")"

# --- remote script, with fakes. The fake scontrol keeps the array's records in $FAKE/records (the real -o layout, with a
# free-text tail) and models Slurm: a bare array id reaches EVERY element (a RUNNING one gets Priority=0, per
# scontrol(1)); JOB_[list] reaches a record only when all its tasks are in the list (a partial overlap is logged, no
# change); a finished task in the selection errors. The fake squeue expands the records into per-task -r rows.
mkdir -p "$T/bin"
cat > "$T/bin/scontrol" <<'FAKE_SCONTROL'
#!/bin/bash
echo "scontrol $*" >> "$FAKE/calls"
expand() { local IFS=, p; for p in $1; do if [[ $p == *-* ]]; then seq "${p%-*}" "${p#*-}"; else echo "$p"; fi; done; }
case "$1" in
  show) n=$(( $(cat "$FAKE/nshow" 2>/dev/null || echo 0) + 1 )); echo "$n" > "$FAKE/nshow"
        { [ -f "$FAKE/fail-show" ] || [ -f "$FAKE/fail-show-$n" ]; } && { echo "slurm_load_jobs error"; exit 1; }
        [ -f "$FAKE/empty-show-$n" ] && exit 0
        [ -f "$FAKE/junk-show-$n" ] && { echo "Unexpected message received"; exit 0; }
        cat "$FAKE/records" ;;
  hold|release)
        verb=$1; sel=${2:-}
        [ "$#" -eq 2 ] || { echo "ARGS $*" >> "$FAKE/unexpected"; exit 1; }
        [ -f "$FAKE/fail-$verb" ] && exit 1
        [ -f "$FAKE/race-records" ] && mv "$FAKE/race-records" "$FAKE/records"    # a task started before the call
        case "$sel" in
          *_\[*\]) aj=${sel%%_*}; list=${sel#*_\[}; list=${list%\]}; expand "$list" | sort > "$FAKE/want" ;;
          *) echo "NOT-TASK-QUALIFIED $sel" >> "$FAKE/bare"; aj=$sel; list=ALL ;;
        esac
        rc=0; : > "$FAKE/new"
        while IFS= read -r r; do
          raj=$(sed -E 's/^.* ArrayJobId=([0-9]+) .*$/\1/' <<< "$r"); spec=$(sed -E 's/^.* ArrayTaskId=([0-9,-]+).*$/\1/' <<< "$r")
          st=$(sed -E 's/^.* JobState=([A-Z_]+) .*$/\1/' <<< "$r"); hit=no
          if [ "$raj" = "$aj" ]; then
            if [ "$list" = ALL ]; then hit=yes
            else
              expand "$spec" | sort > "$FAKE/have"
              if [ -z "$(comm -23 "$FAKE/have" "$FAKE/want")" ]; then hit=yes
              elif [ -n "$(comm -12 "$FAKE/have" "$FAKE/want")" ]; then echo "PARTIAL $spec" >> "$FAKE/partial"; fi
            fi
          fi
          if [ "$hit" = yes ]; then
            case "$st" in
              PENDING|RUNNING)
                if [ ! -f "$FAKE/ignore-$verb" ]; then
                  if [ "$verb" = hold ]; then r=$(sed -E 's/ Priority=[0-9]+ / Priority=0 /; s/ Reason=[^ ]+ / Reason=JobHeldUser /' <<< "$r")
                  elif grep -q ' Priority=0 ' <<< "$r"; then r=$(sed -E 's/ Priority=0 / Priority=67679 /; s/ Reason=JobHeldUser / Reason=Priority /' <<< "$r"); fi
                fi ;;
              *) echo "Job has already finished for task $spec"; rc=1 ;;
            esac
          fi
          printf '%s\n' "$r" >> "$FAKE/new"
        done < "$FAKE/records"
        mv "$FAKE/new" "$FAKE/records"
        if [ "$verb" = hold ] && [ -f "$FAKE/split-on-hold" ]; then        # Slurm materializes one record per task
          : > "$FAKE/new"
          while IFS= read -r r; do
            spec=$(sed -E 's/^.* ArrayTaskId=([0-9,-]+).*$/\1/' <<< "$r")
            if [[ "$spec" == *[-,]* ]]; then
              for t in $(expand "$spec"); do
                sed -E "s/^JobId=[0-9]+ /JobId=$((63500000 + t)) /; s/ ArrayTaskId=[^ ]+( ArrayTaskThrottle=[0-9]+)? / ArrayTaskId=$t /" <<< "$r" >> "$FAKE/new"
              done
            else printf '%s\n' "$r" >> "$FAKE/new"; fi
          done < "$FAKE/records"
          mv "$FAKE/new" "$FAKE/records"
        fi
        [ "$verb" = hold ] && [ -f "$FAKE/others-on-hold" ] && sed -i 's/^63999991|PENDING|5$/63999991|PENDING|0/' "$FAKE/others"
        [ -f "$FAKE/finish-after-$verb" ] && sed -i 's/^\(JobId=63400160 .*\)JobState=RUNNING /\1JobState=COMPLETED /' "$FAKE/records"
        exit "$rc" ;;
  *) echo "unexpected scontrol $*" >> "$FAKE/unexpected"; exit 1 ;;
esac
FAKE_SCONTROL
cat > "$T/bin/squeue" <<'FAKE_SQUEUE'
#!/bin/bash
echo "squeue $*" >> "$FAKE/calls"
[ -f "$FAKE/fail-squeue" ] && { echo "squeue: error: slurm_load_jobs"; exit 1; }
if [[ " $* " != *" -j "* ]]; then cat "$FAKE/others"; exit 0; fi       # squeue --me: our other jobs
n=$(( $(cat "$FAKE/nsq" 2>/dev/null || echo 0) + 1 )); echo "$n" > "$FAKE/nsq"
[ -f "$FAKE/fail-squeue-r-$n" ] && { echo "squeue: error: slurm_load_jobs"; exit 1; }
expand() { local IFS=, p; for p in $1; do if [[ $p == *-* ]]; then seq "${p%-*}" "${p#*-}"; else echo "$p"; fi; done; }
while IFS= read -r r; do
  st=$(sed -E 's/^.* JobState=([A-Z_]+) .*$/\1/' <<< "$r"); [ "$st" = PENDING ] || [ "$st" = RUNNING ] || continue
  aj=$(sed -E 's/^.* ArrayJobId=([0-9]+) .*$/\1/' <<< "$r"); spec=$(sed -E 's/^.* ArrayTaskId=([0-9,-]+).*$/\1/' <<< "$r")
  pr=$(sed -E 's/^.* Priority=([0-9]+) .*$/\1/' <<< "$r"); why=$(sed -E 's/^.* Reason=([^ ]+) .*$/\1/' <<< "$r")
  for t in $(expand "$spec"); do echo "${aj}_${t}|$st|$why|$pr"; done
done < "$FAKE/records" | awk -F'|' -v nz="$([ -f "$FAKE/sq-nz" ] && echo 1)" -v z="$([ -f "$FAKE/sq-z" ] && echo 1)" \
  'BEGIN{OFS="|"} $2 == "PENDING" && !done && nz { $4 = 5; done = 1 } $2 == "PENDING" && !done && z { $4 = 0; done = 1 } { print }' 
[ -f "$FAKE/squeue-extra" ] && cat "$FAKE/squeue-extra"
exit 0
FAKE_SQUEUE
printf '#!/bin/bash\necho "sleep $*" >> "$FAKE/calls"\n' > "$T/bin/sleep"
chmod 755 "$T/bin/scontrol" "$T/bin/squeue" "$T/bin/sleep"
run_r() {   # run_r <case dir> <args...>: runs the remote script as the launcher sends it (bash -s on stdin)
  local c=$1; shift
  FAKE=$c PATH="$T/bin:$PATH" bash -s "$@" < "$R" 2>&1
}
rec() {   # rec <JobId> <task spec> <name> <state> <priority> <reason> [throttle]: one record in the real -o layout
  echo "JobId=$1 ArrayJobId=63400002 ArrayTaskId=$2${7:+ ArrayTaskThrottle=$7} JobName=$3 UserId=josephrb(112498) GroupId=josephrb(112498) MCS_label=N/A Priority=$5 Nice=0 Account=m3246_g QOS=gpu_regular JobState=$4 Reason=$6 Dependency=(null) Requeue=0 Restarts=0 BatchFlag=1 Comment=zz WorkDir=/pscratch/zz Command=/pscratch/zz/run.sh"
}
newcase() {   # newcase <dir> [name]: the unsplit pending remainder, a split pending task, a running and a completed one
  local c=$T/$1 n=${2:-ensll5d_new_main}; mkdir -p "$c"; : > "$c/calls"
  { rec 63400002 "10-974%64" "$n" PENDING 67679 Priority 64; rec 63400150 9 "$n" PENDING 67679 Priority
    rec 63400151 8 "$n" RUNNING 67688 None; rec 63400100 3 "$n" COMPLETED 67679 None; } > "$c/records"
  printf '%s\n' '63999991|PENDING|5' '63999992|PENDING|0' '63999993_[1-4%2]|PENDING|0' '63999994_2|RUNNING|0' > "$c/others"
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

# --- STOPs before the call (nothing changed)
stop_before() {   # stop_before <name> <case dir> <want substring>: STOP 3, no hold/release call
  local o rc; o=$(run_r "$2" 63400002 hold main); rc=$?
  expect "R $1: STOP" 3 "$3" $rc "$o"
  [ "$(calls "$2")" = 0 ] && ok "R $1: no hold call" || bad "R $1: called $(hr "$2")"
}
c=$(newcase owner ensll5d_new_repeat); stop_before "main asked, records are repeat" "$c" "record 1 (JobId=63400002) is JobName=ensll5d_new_repeat UserId=josephrb, not ensll5d_new_main josephrb"
c=$(newcase rerunname ensll5d_rerun_main); stop_before "a rerun array" "$c" "is JobName=ensll5d_rerun_main"
c=$(newcase user); sed -i '2s/UserId=josephrb(112498)/UserId=someone(1)/' "$c/records"; stop_before "one record of another user" "$c" "record 2 (JobId=63400150) is JobName=ensll5d_new_main UserId=someone"
c=$(newcase name3); sed -i '3s/JobName=ensll5d_new_main/JobName=ensll5d_new_repeat/' "$c/records"; stop_before "one record of another name" "$c" "record 3 (JobId=63400151) is JobName=ensll5d_new_repeat"
c=$(newcase foreign); sed -i '2s/ArrayJobId=63400002/ArrayJobId=63499999/' "$c/records"; stop_before "a record of another array" "$c" "record 2 (JobId=63400150) is in array 63499999, not 63400002"
c=$(newcase spoof); sed -i '2s/JobName=ensll5d_new_main/JobName=other/; 2s/Comment=zz/Comment=x JobName=ensll5d_new_main UserId=josephrb(1) Priority=1/' "$c/records"
stop_before "owner text in a free-text field" "$c" "record 2 names JobName= 2 times"
L2REC='JobId=63400150 ArrayJobId=63400002 ArrayTaskId=9 JobName=ensll5d_new_main UserId=josephrb(1) GroupId=g MCS_label=N/A Priority=67679 Nice=0 Account=a QOS=q JobState=PENDING Reason=Priority'
c=$(newcase spacename); sed -i "2s#JobName=ensll5d_new_main#JobName=ensll5d_new_main x#; 2s#Comment=zz#Comment=$L2REC#" "$c/records"
stop_before "a JobName with a space (a whole layout in Comment)" "$c" "record 2 names ArrayJobId= 2 times"
EMB='JobName=ensll5d_new_main UserId=josephrb(1) GroupId=g MCS_label=N/A Priority=67679 Nice=0 Account=a QOS=q JobState=PENDING Reason=Priority'
c=$(newcase embed); sed -i "2s#JobName=ensll5d_new_main UserId=josephrb(112498)#$EMB z UserId=someone(1)#" "$c/records"
stop_before "a JobName embedding a whole UserId..Reason sequence" "$c" "record 2 names UserId= 2 times"
c=$(newcase lead); sed -i '2s/^JobId=/zz JobId=/' "$c/records"; stop_before "a record with a leading token" "$c" "record 2 does not open with the scontrol -o layout"
c=$(newcase badid); sed -i '2s/^JobId=63400150/JobId=6340015x/' "$c/records"; stop_before "a malformed JobId" "$c" "record 2 does not open with the scontrol -o layout"
c=$(newcase step); sed -i '1s/ArrayTaskId=10-974%64/ArrayTaskId=10-974:2%64/' "$c/records"; stop_before "a stepped task range" "$c" "record 1 does not open with the scontrol -o layout"
c=$(newcase badspec); sed -i '1s/ArrayTaskId=10-974%64/ArrayTaskId=10--974%64/' "$c/records"; stop_before "a malformed task spec" "$c" "record 1 (JobId=63400002) has task spec [10--974]"
c=$(newcase noread); : > "$c/fail-show"; stop_before "unreadable job" "$c" "STOP: cannot read job 63400002 before the hold"
c=$(newcase empty); : > "$c/records"; stop_before "no records" "$c" "STOP: before: no record of job 63400002"
c=$(newcase junk); : > "$c/junk-show-1"; stop_before "junk output with rc 0" "$c" "record 1 names JobId= 0 times"
c=$(newcase sqme); : > "$c/fail-squeue"; stop_before "our other jobs unreadable" "$c" "STOP: cannot read our other jobs before the hold (squeue --me rc=1); nothing changed"

# --- hold and release
c=$(newcase good); o=$(run_r "$c" 63400002 hold main); rc=$?
expect "R hold main: HELD" 0 "HELD: JobId=63400002 role main: 2 PENDING record(s), 966 task(s), held (0 call(s) nonzero)" $rc "$o"
[ "$(hr "$c")" = "scontrol hold 63400002_[10-974,9];" ] \
  && ok "R hold main: ONE call naming exactly the PENDING tasks (remainder + split), never the RUNNING or COMPLETED" || bad "R hold calls: $(hr "$c")"
grep -q '^JobId=63400151 .* Priority=67688 .* JobState=RUNNING ' "$c/records" && ok "R hold: the RUNNING task keeps its priority" || bad "R hold touched the RUNNING task"
[ ! -e "$c/partial" ] && ok "R hold: no partial overlap (no record split)" || bad "R partial: $(cat "$c/partial")"
grep -qx 'sleep 30' "$c/calls" && ok "R hold: waits 30 s before the last read-back" || bad "R did not sleep 30"
[ "$(grep -c '^squeue --me -r -j 63400002 -h -o %i|%T|%r|%Q$' "$c/calls")" = 3 ] && ok "R hold: three squeue -r read-backs of this job only" || bad "R squeue calls: $(grep squeue "$c/calls")"
[[ "$o" == *"owner check: 4 of 4 records are ensll5d_new_main, user josephrb, array 63400002"* && "$o" == *"== before:"* && "$o" == *"== after+30s:"* && "$o" == *"966 PENDING|JobHeldUser|yes"* ]] \
  && ok "R hold: owner check and before/after read-backs printed (966 held squeue rows)" || bad "R read-backs missing: ${o:0:900}"
[ ! -e "$c/unexpected" ] && ok "R hold: no other scontrol verb" || bad "R other verbs: $(cat "$c/unexpected")"
: > "$c/calls"; o=$(run_r "$c" 63400002 hold main); rc=$?
expect "R hold again: nothing left to hold, still HELD" 0 "HELD: JobId=63400002 role main: 2 PENDING" $rc "$o"
[ "$(calls "$c")" = 0 ] && ok "R hold again: no call (already held skipped)" || bad "R hold again called: $(hr "$c")"
: > "$c/calls"; o=$(run_r "$c" 63400002 release main); rc=$?
expect "R release main: RELEASED" 0 "RELEASED: JobId=63400002 role main: 2 PENDING record(s), 966 task(s), none held (0 call(s) nonzero)" $rc "$o"
[ "$(hr "$c")" = "scontrol release 63400002_[10-974,9];" ] && ok "R release: ONE call naming exactly the held PENDING tasks" || bad "R release calls: $(hr "$c")"
c=$(newcase relnone); o=$(run_r "$c" 63400002 release main); rc=$?
expect "R release with nothing held: RELEASED, no call" 0 "RELEASED: JobId=63400002 role main: 2 PENDING record(s), 966 task(s), none held (0 call" $rc "$o"
[ "$(calls "$c")" = 0 ] && ok "R release nothing held: no call" || bad "R release nothing held called"
c=$(newcase partial); sed -i '1s/Priority=67679/Priority=0/; 1s/Reason=Priority/Reason=JobHeldUser/' "$c/records"; o=$(run_r "$c" 63400002 release main); rc=$?
[ "$(hr "$c")" = "scontrol release 63400002_[10-974];" ] && ok "R release: only the held record's tasks are named" || bad "R partial release calls: $(hr "$c")"
expect "R partial release: RELEASED" 0 "RELEASED:" $rc "$o"
c=$(newcase partialh); sed -i '1s/Priority=67679/Priority=0/; 1s/Reason=Priority/Reason=JobHeldUser/' "$c/records"; o=$(run_r "$c" 63400002 hold main)
[ "$(hr "$c")" = "scontrol hold 63400002_[9];" ] && ok "R hold: an already-held record is skipped" || bad "R partial hold calls: $(hr "$c")"
c=$(newcase heldrun); sed -i '3s/Priority=67688/Priority=0/' "$c/records"; o=$(run_r "$c" 63400002 release main); rc=$?
[ "$(calls "$c")" = 0 ] && ok "R release: a RUNNING record is never named, even at Priority=0" || bad "R release named RUNNING: $(hr "$c")"
expect "R release, RUNNING at Priority=0 only: RELEASED" 0 "RELEASED:" $rc "$o"
c=$(newcase reasononly); sed -i '1s/Reason=Priority/Reason=JobHeldUser/' "$c/records"; o=$(run_r "$c" 63400002 hold main)
[ "$(hr "$c")" = "scontrol hold 63400002_[10-974,9];" ] && ok "R hold: held means Priority=0 (Reason=JobHeldUser at Priority>0 is held again)" || bad "R reason-only hold calls: $(hr "$c")"
c=$(newcase reasononlyr); sed -i '1s/Reason=Priority/Reason=JobHeldUser/' "$c/records"; o=$(run_r "$c" 63400002 release main)
[ "$(calls "$c")" = 0 ] && ok "R release: Reason=JobHeldUser at Priority>0 is not named" || bad "R reason-only release calls: $(hr "$c")"
c=$(newcase rep ensll5d_new_repeat); sed -i 's/Reason=Priority/Reason=Dependency/' "$c/records"; o=$(run_r "$c" 63400002 hold repeat); rc=$?
expect "R hold repeat (Dependency-pending): HELD" 0 "HELD: JobId=63400002 role repeat: 2 PENDING" $rc "$o"

# --- failures judged by the 30 s read-back
c=$(newcase holdfail); : > "$c/fail-hold"; o=$(run_r "$c" 63400002 hold main)
expect "R hold call fails: STOP" 3 "STOP: 2 PENDING record(s) and 966 squeue row(s) are not held 30 s after the hold" $? "$o"
[ "$(calls "$c")" = 1 ] && ok "R hold call fails: tried once, not retried" || bad "R hold retried: $(hr "$c")"
c=$(newcase holdignored); : > "$c/ignore-hold"; o=$(run_r "$c" 63400002 hold main)
expect "R hold ignored by Slurm: STOP" 3 "are not held 30 s after the hold" $? "$o"
c=$(newcase relignored); sed -i '1,2s/Priority=67679/Priority=0/; 1,2s/Reason=Priority/Reason=JobHeldUser/' "$c/records"; : > "$c/ignore-release"
o=$(run_r "$c" 63400002 release main); expect "R release ignored by Slurm: STOP" 3 "STOP: 2 PENDING record(s) and 966 squeue row(s) are still held 30 s after the release" $? "$o"
c=$(newcase race); { rec 63400002 "11-974%64" ensll5d_new_main PENDING 67679 Priority 64; rec 63400150 9 ensll5d_new_main PENDING 67679 Priority
  rec 63400151 8 ensll5d_new_main RUNNING 67688 None; rec 63400100 3 ensll5d_new_main COMPLETED 67679 None
  rec 63400160 10 ensll5d_new_main RUNNING 67688 None; } > "$c/race-records"; cp "$c/race-records" "$c/race-records.keep"; o=$(run_r "$c" 63400002 hold main)
expect "R task 10 starts between the read and the hold: STOP" 3 "STOP: 1 non-PENDING record(s) read Priority=0 after the hold (it reached a started or finished task)" $? "$o"
c=$(newcase racefin); cp "$T/race/race-records.keep" "$c/race-records"; : > "$c/finish-after-hold"; o=$(run_r "$c" 63400002 hold main)
expect "R task 10 starts, is held at Priority=0 and FINISHES before the read: STOP" 3 "STOP: 1 non-PENDING record(s) read Priority=0 after the hold" $? "$o"
c=$(newcase offset); sed -i '3s/Priority=67688/Priority=0/' "$c/records"; grep -v '^JobId=63400151 ' "$T/race/race-records.keep" > "$c/race-records"
o=$(run_r "$c" 63400002 hold main)
expect "R a RUNNING task at 0 leaves while task 10 is hit (net count unchanged): STOP" 3 "STOP: 1 non-PENDING record(s) read Priority=0 after the hold" $? "$o"
c=$(newcase others); : > "$c/others-on-hold"; o=$(run_r "$c" 63400002 hold main)
expect "R the hold reaches another job of ours: STOP" 3 "STOP: our other jobs at priority 0 went from 2 to 3 during the hold" $? "$o"
c=$(newcase split); : > "$c/split-on-hold"; sed -i '1s/ArrayTaskId=10-974%64/ArrayTaskId=10-60%64/' "$c/records"; o=$(run_r "$c" 63400002 hold main); rc=$?
expect "R Slurm splits the remainder into one record per task: judged on all records, HELD" 0 "HELD: JobId=63400002 role main: 52 PENDING record(s), 52 task(s), held" $rc "$o"
[ "$(grep -c '^JobId=635000[1-6][0-9] .* JobState=PENDING ' "$c/records")" = 51 ] && ok "R split case: the fake did materialize 51 records" || bad "R split fake: $(grep -c . "$c/records") records"
c=$(newcase after2); : > "$c/fail-show-2"; o=$(run_r "$c" 63400002 hold main); rc=$?
expect "R the read right after fails: the 30 s read decides, HELD" 0 "HELD: JobId=63400002 role main: 2 PENDING" $rc "$o"
[[ "$o" == *"WARN: cannot read job 63400002 right after the hold"* ]] && ok "R the failed read after is reported" || bad "R no WARN line"
c=$(newcase final3); : > "$c/fail-show-3"; o=$(run_r "$c" 63400002 hold main)
expect "R the 30 s read fails: STOP" 3 "STOP: cannot read job 63400002 30 s after the hold" $? "$o"
c=$(newcase empty3); : > "$c/empty-show-3"; o=$(run_r "$c" 63400002 hold main)
expect "R the 30 s read is empty (rc 0): STOP" 3 "STOP: after+30s: no record of job 63400002" $? "$o"
c=$(newcase junk3); : > "$c/junk-show-3"; o=$(run_r "$c" 63400002 hold main)
expect "R the 30 s read is junk (rc 0): STOP" 3 "STOP: after+30s: record 1 names JobId= 0 times" $? "$o"
c=$(newcase sqfail); : > "$c/fail-squeue-r-3"; o=$(run_r "$c" 63400002 hold main)
expect "R the 30 s squeue -r read-back fails: STOP" 3 "STOP: the squeue read-backs 30 s after: -r rc=1 malformed-or-other rows=1" $? "$o"
c=$(newcase sqextra); echo "63400002_999|PENDING|Priority|67679" > "$c/squeue-extra"; o=$(run_r "$c" 63400002 hold main)
expect "R squeue shows a PENDING task scontrol does not: STOP" 3 "STOP: squeue -r shows 967 PENDING task(s), scontrol 966" $? "$o"
c=$(newcase sqlie); : > "$c/sq-nz"; o=$(run_r "$c" 63400002 hold main)
expect "R squeue shows a PENDING row not held: STOP" 3 "STOP: 0 PENDING record(s) and 1 squeue row(s) are not held" $? "$o"
c=$(newcase sqlier); : > "$c/sq-z"; o=$(run_r "$c" 63400002 release main)
expect "R squeue shows a PENDING row still held after a release: STOP" 3 "STOP: 0 PENDING record(s) and 1 squeue row(s) are still held" $? "$o"
c=$(newcase sqother); echo "63499999_1|PENDING|Priority|5" > "$c/squeue-extra"; o=$(run_r "$c" 63400002 hold main)
expect "R squeue shows another job's row: STOP" 3 "malformed-or-other rows=1" $? "$o"
c=$(newcase sqshort); echo "63400002_9|" > "$c/squeue-extra"; o=$(run_r "$c" 63400002 hold main)
expect "R squeue shows a row with empty fields: STOP" 3 "malformed-or-other rows=1" $? "$o"
c=$(newcase nopend); sed -i '1,2d' "$c/records"; o=$(run_r "$c" 63400002 hold main)
expect "R no PENDING record at all: STOP, no call" 3 "STOP: no PENDING record 30 s after the hold" $? "$o"
[ "$(calls "$c")" = 0 ] && ok "R no PENDING record: no call" || bad "R no PENDING called: $(hr "$c")"

n=$(ls "$T"/*/bare 2>/dev/null | wc -l); [ "$n" -eq 0 ] && ok "R no case named the bare array id" || bad "R $n case(s) named the bare array id"

echo "HOLD-SETNEW TESTS: $pass passed, $fail failed"
[ "$fail" -eq 0 ]
