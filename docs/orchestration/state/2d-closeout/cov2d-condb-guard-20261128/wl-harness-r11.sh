# Rev 11 cases for wl-harness.sh (sourced; uses its ok/run/rel/stub/lock_present and $T $H $W $R $S $RESL).
# Behavior checks only: exit codes, lock blocks, registry rows, ledger events, the stub's received argument.
blocks() { [ -f "$T/window.lock" ] && awk 'BEGIN { RS = "" } { n++ } END { print n + 0 }' "$T/window.lock" || echo 0; }
has_block() { [ -f "$T/window.lock" ] && /usr/bin/grep -qx "token=$1" "$T/window.lock" && echo yes || echo no; }
ledger_n() { [ -f "$T/window-ledger.tsv" ] && awk -F'\t' -v e="$1" -v t="$2" '$2 == e && $3 == t { n++ } END { print n + 0 }' "$T/window-ledger.tsv" || echo 0; }
reg_n() { [ -f "$T/fenced-jobs.tsv" ] && /usr/bin/grep -c . "$T/fenced-jobs.tsv" || echo 0; }
runr() {  # runr CASE STUB RESERVE  (cap far away)
  local c=$1 st=$2 rs=$3
  COV2D_TEST=1 COV2D_TEST_HOME=$T COV2D_TEST_GUARD=$st COV2D_TEST_WAIT=6 COV2D_TEST_POLL=2 \
    bash "$W" "ACK-COV2D-HARNESS-$c" harness "$H/out-$c.txt" 2099-01-01T00:00:00Z "$rs" "${E_FENCE:-$FC}" > "$H/log-$c.txt" 2>&1; echo $?
}
relr() { COV2D_TEST=1 COV2D_TEST_HOME=$T COV2D_TEST_REPO=$H/repo bash "$R" "$@" > "$H/relr-$1-$RANDOM.txt" 2>&1; echo $?; }
rm -f "$T/window.lock" "$T/fenced-jobs.tsv" "$T/window-ledger.tsv"; rmdir "$T/window.mutex" 2>/dev/null
echo "R0: the rev 11 ssh gate is CLEAR on the wrapper itself (its one real ssh carries ControlPath=none)"
ok "$(python3 -I "$S/cov2d_ssh_gate.py" "$W" >/dev/null 2>&1; echo $?)" 0 "ssh gate CLEAR on cov2d-window-guard.sh"

echo "R1: two windows held at once -> two blocks; launchers' grep -qx works for each; backup defers; release one keeps the other"
ok "$(runr R1a "$H/clear.sh" 'cpu=1 gpu=0 pscratch=0 cfs=0')" 0 "first ack"
ok "$(runr R1b "$H/clear.sh" 'cpu=1 gpu=0 pscratch=0 cfs=0')" 0 "second ack while the first is held"
ok "$(blocks)" 2 "two blocks"; ok "$(has_block ACK-COV2D-HARNESS-R1a)$(has_block ACK-COV2D-HARNESS-R1b)" yesyes "both tokens grep -qx"
ok "$(awk 'BEGIN { RS = ""; FS = "\n" } NF != 6 { b = 1 } END { print b + 0 }' "$T/window.lock")" 0 "each block has 6 lines"
ok "$(sed -n 's/^fence=//p' "$T/window.lock" | sort -u)" "$(shasum -a 256 "$FC" | cut -d' ' -f1)" "each block carries the fence sha"
ok "$(python3 -I "$H/gate_check.py" "$T" 2>/dev/null)" "enter False False marker False lock True" "backup gate defers on two blocks"
ok "$(rel ACK-COV2D-HARNESS-R1a)" 0 "release first"; ok "$(blocks)" 1 "one block left"; ok "$(has_block ACK-COV2D-HARNESS-R1b)" yes "second kept"
ok "$(rel ACK-COV2D-HARNESS-R1a)" 2 "release first again refused"
ok "$(rel ACK-COV2D-HARNESS-R1b)" 0 "release second"; ok "$(lock_present)" no "lock gone after the last block"
ok "$(ledger_n OPEN ACK-COV2D-HARNESS-R1a)$(ledger_n HELD ACK-COV2D-HARNESS-R1a)$(ledger_n RELEASE ACK-COV2D-HARNESS-R1a)" 111 "ledger OPEN/HELD/RELEASE once each"

echo "R2: reservations sum across held blocks against the guard's balances (cpu 53.1, floor 20)"
ok "$(runr R2a "$H/clear.sh" 'cpu=30 gpu=0 pscratch=0 cfs=0')" 0 "A cpu=30 (53.1-30 >= 20)"
ok "$(runr R2b "$H/clear.sh" 'cpu=10 gpu=0 pscratch=0 cfs=0')" 3 "B cpu=10 refused (53.1-40 < 20)"
ok "$(has_block ACK-COV2D-HARNESS-R2b)" no "B's block removed"; ok "$(has_block ACK-COV2D-HARNESS-R2a)" yes "A's block kept"
ok "$(ledger_n DROPPED ACK-COV2D-HARNESS-R2b)" 1 "B DROPPED in the ledger"
ok "$(runr R2c "$H/clear.sh" 'cpu=3.1 gpu=0 pscratch=0 cfs=0')" 0 "C cpu=3.1 fits exactly (53.1-33.1 = 20)"
ok "$(runr R2d "$H/clear.sh" 'cpu=0.1 gpu=0 pscratch=0 cfs=0')" 3 "D cpu=0.1 refused (A+C leave 20.0)"
ok "$(runr R2d2 "$H/clear.sh" 'cpu=0.04 gpu=0 pscratch=0 cfs=0')" 3 "cpu=0.04 refused (19.96 < 20: no rounding)"
rel ACK-COV2D-HARNESS-R2a >/dev/null; rel ACK-COV2D-HARNESS-R2c >/dev/null
ok "$(runr R2e "$H/clear.sh" 'cpu=33.2 gpu=0 pscratch=0 cfs=0')" 3 "a single reserve over the headroom refuses"
ok "$(runr R2f "$H/clear.sh" 'cpu=0 gpu=18409.3 pscratch=0 cfs=0')" 3 "gpu over balance (floor 0) refuses"
ok "$(runr R2g "$H/clear.sh" 'cpu=0 gpu=18409.2 pscratch=0 cfs=0')" 0 "gpu = balance fits"; rel ACK-COV2D-HARNESS-R2g >/dev/null
ok "$(runr R2h "$H/clear.sh" 'cpu=0 gpu=0 pscratch=3697.9 cfs=0')" 3 "pscratch leaving < 50 GiB refuses"
ok "$(runr R2i "$H/clear.sh" 'cpu=0 gpu=0 pscratch=3697.8 cfs=0')" 0 "pscratch leaving 50 GiB fits"; rel ACK-COV2D-HARNESS-R2i >/dev/null
ok "$(runr R2j "$H/clear.sh" 'cpu=0 gpu=0 pscratch=0 cfs=4097.1')" 3 "cfs leaving < 5% of 102400 refuses"
ok "$(runr R2k "$H/clear.sh" 'cpu=0 gpu=0 pscratch=0 cfs=4097')" 0 "cfs leaving 5120 fits"; rel ACK-COV2D-HARNESS-R2k >/dev/null
ok "$(lock_present)" no "no lock left"

echo "R3: argument and lock validation"
for bad in '' 'cpu=1' 'cpu=1 gpu=0 pscratch=0' 'cpu=1 gpu=0 pscratch=0 cfs=0 x=1' 'gpu=0 cpu=1 pscratch=0 cfs=0' 'cpu=-1 gpu=0 pscratch=0 cfs=0' \
           'cpu=1 gpu=0 pscratch=0 cfs=1e3' 'cpu=1  gpu=0 pscratch=0 cfs=0' 'cpu=1 gpu=0 pscratch=0 cfs=0 '; do
  ok "$(runr R3 "$H/clear.sh" "$bad")" 2 "reserve '$bad' refused"; ok "$(lock_present)" no "no lock written ['$bad']"; rm -f "$H/out-R3.txt"
done
COV2D_TEST=1 COV2D_TEST_HOME=$T COV2D_TEST_GUARD=$H/clear.sh COV2D_TEST_WAIT=6 COV2D_TEST_POLL=2 \
  bash "$W" ACK-COV2D-HARNESS-R3b harness "$H/out-R3b.txt" 2099-01-01T00:00:00Z > /dev/null 2>&1; ok $? 2 "4 args refused"
COV2D_TEST=1 COV2D_TEST_HOME=$T COV2D_TEST_GUARD=$H/clear.sh COV2D_TEST_WAIT=6 COV2D_TEST_POLL=2 \
  bash "$W" ACK-COV2D-HARNESS-R3b harness "$H/out-R3b.txt" 2099-01-01T00:00:00Z 'cpu=0 gpu=0 pscratch=0 cfs=0' > /dev/null 2>&1; ok $? 2 "5 args (no fence) refused"
printf 'RESULT: STOP\n' > "$H/w-fence-stop.txt"; printf 'RESULT: CLEAR\nRESULT: STOP\n' > "$H/w-fence-two.txt"
printf 'RESULT: CLEAR \n' > "$H/w-fence-sp.txt"; ln -sf "$FC" "$H/w-fence-link.txt"
for f in w-fence-stop w-fence-two w-fence-sp w-fence-link nofence; do
  ok "$(E_FENCE=$H/$f.txt runr R3w "$H/clear.sh" 'cpu=0 gpu=0 pscratch=0 cfs=0')" 2 "ack with fence $f refused"
  ok "$(lock_present)" no "no lock written [$f]"; ok "$(guard_ran R3w)" none "guard not run [$f]"
done
printf 'token=ACK-COV2D-X\nlane=x\nissued_utc=x\nlaunch_by_utc=x\n' > "$T/window.lock"; cp "$T/window.lock" "$H/bad.lock"
ok "$(runr R3c "$H/clear.sh" 'cpu=0 gpu=0 pscratch=0 cfs=0')" 2 "a 4-line block (rev 10 lock) refuses"
ok "$(cmp -s "$H/bad.lock" "$T/window.lock" && echo same)" same "malformed lock untouched"
ok "$(rel ACK-COV2D-X)" 2 "release on a malformed lock refuses"; rm -f "$T/window.lock"
printf 'token=ACK-COV2D-X\nlane=x\nissued_utc=x\nlaunch_by_utc=x\nreserve=cpu=0 gpu=0 pscratch=0 cfs=0\n' > "$T/window.lock"
ok "$(runr R3c5 "$H/clear.sh" 'cpu=0 gpu=0 pscratch=0 cfs=0')" 2 "a 5-line block (r1 lock) refuses"
printf 'token=ACK-COV2D-X\nlane=x\nissued_utc=x\nlaunch_by_utc=x\nreserve=cpu=1e3 gpu=0 pscratch=0 cfs=0\nfence=%064d\n' 0 > "$T/window.lock"
ok "$(runr R3c6 "$H/clear.sh" 'cpu=0 gpu=0 pscratch=0 cfs=0')" 2 "another block's reserve off the ack grammar refuses"
rm -f "$T/window.lock"
ok "$(runr R3d "$H/refused.sh" 'cpu=0 gpu=0 pscratch=0 cfs=0')" 3 "guard REFUSED -> exit 3"; ok "$(lock_present)" no "block removed"
printf '%s\n' 'cat >/dev/null' 'echo "guard host=stub utc=$(date -u +%FT%TZ) families=x exempt=y"' 'echo "GUARD CLEAR"' 'exit 0' > "$H/nores.sh"
ok "$(runr R3e "$H/nores.sh" 'cpu=0 gpu=0 pscratch=0 cfs=0')" 3 "CLEAR without a resource line -> exit 3"; ok "$(lock_present)" no "block removed"
printf '%s\n' 'cat >/dev/null' 'echo "guard host=stub utc=$(date -u +%FT%TZ) families=x exempt=y"' "echo '$RESL'" "echo '$RESL'" 'echo "GUARD CLEAR"' 'exit 0' > "$H/twores.sh"
ok "$(runr R3f "$H/twores.sh" 'cpu=0 gpu=0 pscratch=0 cfs=0')" 3 "two resource lines -> exit 3"
mkdir "$T/window.mutex"
ok "$(runr R3g "$H/clear.sh" 'cpu=0 gpu=0 pscratch=0 cfs=0')" 2 "a held mutex refuses after its wait"; ok "$(lock_present)" no "no lock written"
ok "$([ -d "$T/window.mutex" ] && echo kept)" kept "someone else's mutex is never removed"; rmdir "$T/window.mutex"

echo "R4: the registry: --register refusals leave the block and the registry untouched"
G=$H/repo; mkdir -p "$G" && git -C "$G" init -q && git init -q --bare "$H/remote.git" && git -C "$G" remote add origin "$H/remote.git"
mkdir -p "$G/receipts"; printf 'SUBMITTED main=62899491 repeat=62899492\nJobId=62899491 JobName=enspilot_main\nJobId=62899492 JobName=enspilot_repeat\n' > "$G/receipts/s.out"
git -C "$G" add receipts/s.out && git -C "$G" -c user.name=h -c user.email=h@h commit -qm out && git -C "$G" push -q origin HEAD:main 2>/dev/null
CM=$(git -C "$G" rev-parse HEAD)
printf 'SUBMITTED 62899491\nname enspilot_main\n' > "$G/receipts/split.out"
git -C "$G" add receipts/split.out && git -C "$G" -c user.name=h -c user.email=h@h commit -qm split && git -C "$G" push -q origin HEAD:main 2>/dev/null
CM2=$(git -C "$G" rev-parse HEAD)
printf 'x\n' > "$G/local.txt"; git -C "$G" add local.txt && git -C "$G" -c user.name=h -c user.email=h@h commit -qm local; CL=$(git -C "$G" rev-parse HEAD)
printf 'RESULT: STOP\n' > "$H/fence-stop.txt"
printf 'RESULT: CLEAR\nRESULT: STOP\n' > "$H/fence-two.txt"; printf 'xRESULT: CLEAR\n' > "$H/fence-near.txt"
ok "$(runr R4 "$H/clear.sh" 'cpu=30 gpu=3 pscratch=0 cfs=0')" 0 "window R4 held (cpu=30 gpu=3)"
J='62899491:enspilot_main 62899492:enspilot_repeat'
ok "$(relr ACK-COV2D-HARNESS-R4 --register "$J" --fence "$H/fence-stop.txt" --out "$CM:receipts/s.out")" 2 "fence STOP refused"
ok "$(relr ACK-COV2D-HARNESS-R4 --register "$J" --fence "$H/fence-two.txt" --out "$CM:receipts/s.out")" 2 "fence with two RESULT lines refused"
ok "$(relr ACK-COV2D-HARNESS-R4 --register "$J" --fence "$H/fence-near.txt" --out "$CM:receipts/s.out")" 2 "fence 'xRESULT: CLEAR' refused"
ok "$(relr ACK-COV2D-HARNESS-R4 --register "$J" --fence "$H/nofile" --out "$CM:receipts/s.out")" 2 "missing fence refused"
ln -s "$H/fence-clear.txt" "$H/fence-link.txt"
ok "$(relr ACK-COV2D-HARNESS-R4 --register "$J" --fence "$H/fence-link.txt" --out "$CM:receipts/s.out")" 2 "symlinked fence refused"
ok "$(relr ACK-COV2D-HARNESS-R4 --register "$J" --fence "$H/fence-clear.txt" --out "$CL:local.txt")" 2 "unpushed commit refused"
printf 'other fence\nRESULT: CLEAR\n' > "$H/fence-other.txt"
ok "$(relr ACK-COV2D-HARNESS-R4 --register "$J" --fence "$H/fence-other.txt" --out "$CM:receipts/s.out")" 2 "a CLEAR fence that is not the block's refused"
ok "$(relr ACK-COV2D-HARNESS-R4 --register '62899491:enspilot_main' --fence "$H/fence-clear.txt" --out "$CM2:receipts/split.out")" 2 "id and name on different lines refused"
ok "$(relr ACK-COV2D-HARNESS-R4 --register "$J" --fence "$H/fence-clear.txt" --out "$CM:receipts/s.out x")" 2 "PATH with a space refused"
ok "$(relr ACK-COV2D-HARNESS-R4 --register "$J" --fence "$H/fence-clear.txt" --out "$CM:receipts/s.out;id")" 2 "PATH with a ; refused"
ok "$(relr ACK-COV2D-HARNESS-R4 --register "$J" --fence "$H/fence-clear.txt" --out "$CM:receipts/none.out")" 2 "path not in commit refused"
ok "$(relr ACK-COV2D-HARNESS-R4 --register "$J" --fence "$H/fence-clear.txt" --out "$CM:receipts")" 2 "a tree, not a blob, refused"
ok "$(relr ACK-COV2D-HARNESS-R4 --register '62899493:enspilot_main' --fence "$H/fence-clear.txt" --out "$CM:receipts/s.out")" 2 "id not in OUT refused"
ok "$(relr ACK-COV2D-HARNESS-R4 --register '62899491:enspilot_mai' --fence "$H/fence-clear.txt" --out "$CM:receipts/s.out")" 2 "name only as a substring refused"
ok "$(relr ACK-COV2D-HARNESS-R4 --register '6289949:enspilot_main' --fence "$H/fence-clear.txt" --out "$CM:receipts/s.out")" 2 "id only as a substring refused"
ok "$(relr ACK-COV2D-HARNESS-R4 --register '62899491:enspilot_main 62899491:enspilot_repeat' --fence "$H/fence-clear.txt" --out "$CM:receipts/s.out")" 2 "repeated id refused"
ok "$(relr ACK-COV2D-HARNESS-R4 --register '62899491:Enspilot' --fence "$H/fence-clear.txt" --out "$CM:receipts/s.out")" 2 "bad name grammar refused"
ok "$(relr ACK-COV2D-HARNESS-R4 --register "$J" --fence "$H/fence-clear.txt")" 2 "missing --out refused"
ok "$(relr ACK-COV2D-HARNESS-R4 --register "$J" --fence "$H/fence-clear.txt" --out "${CM:0:39}:receipts/s.out")" 2 "short commit refused"
ok "$(relr ACK-COV2D-HARNESS-NONE --register "$J" --fence "$H/fence-clear.txt" --out "$CM:receipts/s.out")" 2 "token without a block refused"
ok "$(reg_n)" 0 "registry still empty"; ok "$(has_block ACK-COV2D-HARNESS-R4)" yes "R4 block kept through refusals"
ok "$(COV2D_TEST_HOME=$T bash "$R" ACK-COV2D-HARNESS-R4 >/dev/null 2>&1; echo $?)" 2 "test vars without COV2D_TEST=1 refused"

term_stub() {  # $1 file, $2.. exempt lines; records its argument 2 (the registry pairs) in $1.arg2
  local f=$1; shift
  { printf '%s\n' 'cat >/dev/null' "printf '%s\\n' \"\$2\" > $f.arg2" 'echo "guard host=stub utc=$(date -u +%FT%TZ) families=x exempt=y"'
    for l in "$@"; do printf "echo 'sacct exempt: %s'\n" "$l"; done
    printf "echo '%s'\n" "$RESL"; printf '%s\n' 'echo "GUARD CLEAR"' 'exit 0'; } > "$f"; }
term_stub "$H/both-live.sh" '62899491|enspilot_main|RUNNING' '62899492|enspilot_repeat|PENDING'
echo "R5: --register writes one row per job; the next ack passes the pairs to the guard and counts the token's reserve once"
ok "$(relr ACK-COV2D-HARNESS-R4 --register "$J" --fence "$H/fence-clear.txt" --out "$CM:receipts/s.out")" 0 "register + release"
ok "$(reg_n)" 2 "two registry rows"; ok "$(lock_present)" no "R4 released"
ok "$(awk -F'\t' 'NF != 8 { b = 1 } END { print b + 0 }' "$T/fenced-jobs.tsv")" 0 "rows have 8 fields"
ok "$(cut -f6 "$T/fenced-jobs.tsv" | sort -u)" "cpu=30 gpu=3 pscratch=0 cfs=0" "rows carry the block's reserve"
ok "$(cut -f4 "$T/fenced-jobs.tsv" | sort -u)" "$(shasum -a 256 "$H/fence-clear.txt" | cut -d' ' -f1)" "rows carry the fence sha"
ok "$(ledger_n REGISTER ACK-COV2D-HARNESS-R4)" 2 "two REGISTER events"
ok "$(relr ACK-COV2D-HARNESS-R4 --register "$J" --fence "$H/fence-clear.txt" --out "$CM:receipts/s.out")" 1 "no lock -> release exit 1"
ok "$(runr R5x "$H/clear.sh" 'cpu=0 gpu=0 pscratch=0 cfs=0')" 3 "a passed registry pair with no sacct row refuses"; ok "$(lock_present)" no "block removed"
ok "$(runr R5a "$H/both-live.sh" 'cpu=3.1 gpu=0 pscratch=0 cfs=0')" 0 "cpu=3.1 fits beside the token's 30 (counted once, not twice)"
ok "$(cat "$H/both-live.sh.arg2")" "$J" "the guard received the registry pairs"
rel ACK-COV2D-HARNESS-R5a >/dev/null
ok "$(runr R5b "$H/both-live.sh" 'cpu=3.2 gpu=0 pscratch=0 cfs=0')" 3 "cpu=3.2 refused (registry 30 + 3.2 > 33.1)"
ok "$(relr ACK-COV2D-HARNESS-R5b --register '62899491:enspilot_main' --fence "$H/fence-clear.txt" --out "$CM:receipts/s.out")" 1 "no block -> nothing registered"
ok "$(reg_n)" 2 "registry unchanged"
term_stub "$H/one-ended.sh" '62899491|enspilot_main|COMPLETED' '62899492|enspilot_repeat|RUNNING'
ok "$(runr R5c "$H/one-ended.sh" 'cpu=3.2 gpu=0 pscratch=0 cfs=0')" 3 "one of the two jobs ended: reserve still counted"
ok "$(ledger_n TERMINAL -)" 1 "TERMINAL for the ended job"
term_stub "$H/both-ended.sh" '62899491|enspilot_main|COMPLETED' '62899492|enspilot_repeat|CANCELLED by 4242'
ok "$(runr R5d "$H/both-ended.sh" 'cpu=33.1 gpu=0 pscratch=0 cfs=0')" 0 "both ended: the token's reserve no longer counted"
ok "$(ledger_n TERMINAL -)" 2 "TERMINAL for each job, once"
rel ACK-COV2D-HARNESS-R5d >/dev/null
ok "$(runr R5e "$H/clear.sh" 'cpu=33.1 gpu=0 pscratch=0 cfs=0')" 0 "ledger-TERMINAL pairs are not passed (no sacct row needed) nor counted"
ok "$(cat "$H/clear.sh.arg2")" "" "no pairs passed"; ok "$(ledger_n TERMINAL -)" 2 "no TERMINAL repeated"
rel ACK-COV2D-HARNESS-R5e >/dev/null
term_stub "$H/fake-ended.sh" '62899491|enspilot_main|COMPLETED' '62899492|enspilot_repeat|COMPLETING'
cp "$T/window-ledger.tsv" "$H/ledger-keep"; awk -F'\t' '$2 != "TERMINAL"' "$H/ledger-keep" > "$T/window-ledger.tsv"
ok "$(runr R5f "$H/fake-ended.sh" 'cpu=3.2 gpu=0 pscratch=0 cfs=0')" 3 "COMPLETING is not terminal: reserve counted"
rel ACK-COV2D-HARNESS-R5f >/dev/null 2>&1

echo "R6: registry rows older than 14 days are neither passed nor counted; a malformed registry refuses"
cp "$T/fenced-jobs.tsv" "$H/reg-keep"
awk -F'\t' 'BEGIN { OFS = "\t" } { $7 = "2026-01-01T00:00:00Z"; print }' "$H/reg-keep" > "$T/fenced-jobs.tsv"
ok "$(runr R6a "$H/clear.sh" 'cpu=33.1 gpu=0 pscratch=0 cfs=0')" 0 "old rows not counted"
ok "$(cat "$H/clear.sh.arg2")" "" "old rows not passed"; rel ACK-COV2D-HARNESS-R6a >/dev/null
printf '1\tx\n' > "$T/fenced-jobs.tsv"
ok "$(runr R6b "$H/clear.sh" 'cpu=0 gpu=0 pscratch=0 cfs=0')" 3 "a 2-field registry row refuses"; ok "$(lock_present)" no "block removed"
printf '1\tx y\tT\tf\to\tcpu=0 gpu=0 pscratch=0 cfs=0\t2099-01-01T00:00:00Z\tp\n' > "$T/fenced-jobs.tsv"
ok "$(runr R6c "$H/clear.sh" 'cpu=0 gpu=0 pscratch=0 cfs=0')" 3 "a registry name with a space refuses"
printf '1\tx\tT\tf\to\tcpu=zz\t2099-01-01T00:00:00Z\tp\n' > "$T/fenced-jobs.tsv"
ok "$(runr R6d "$H/clear.sh" 'cpu=0 gpu=0 pscratch=0 cfs=0')" 3 "a malformed registry reserve refuses"
printf '1\tx\tACK-COV2D-T\t%064d\to\tcpu=0 gpu=0 pscratch=0 cfs=0\t2099-01-01T00:00:00Z\tp\n1\ty\tACK-COV2D-T\t%064d\to\tcpu=0 gpu=0 pscratch=0 cfs=0\t2099-01-01T00:00:00Z\tp\n' 0 0 > "$T/fenced-jobs.tsv"
ok "$(runr R6e "$H/clear.sh" 'cpu=0 gpu=0 pscratch=0 cfs=0')" 3 "a registry id on two rows refuses"
cp "$H/reg-keep" "$T/fenced-jobs.tsv"
ok "$(lock_present)" no "no lock left after R6"
ok "$(ls "$T" | /usr/bin/grep -c "^window\.lock\..*\.tmp$")" 0 "no temp lock files left behind"
ok "$([ -d "$T/window.mutex" ] && echo held || echo free)" free "mutex free at the end"

echo "R7 (r2, B1): until HELD the block is token=PENDING-<TOKEN>-<pid>: no launcher grep and no release can use it"
printf '%s\n' 'cat >/dev/null' "touch $H/slow7.started" 'sleep 3' 'echo "guard host=stub utc=$(date -u +%FT%TZ) families=x exempt=y"' "echo '$RESL'" 'echo "GUARD CLEAR"' 'exit 0' > "$H/slow7.sh"
rm -f "$H/slow7.started"; mv "$T/fenced-jobs.tsv" "$H/reg-R7"   # R7-R8 run with an empty registry
COV2D_TEST=1 COV2D_TEST_HOME=$T COV2D_TEST_GUARD=$H/slow7.sh COV2D_TEST_WAIT=6 COV2D_TEST_POLL=2 \
  bash "$W" ACK-COV2D-HARNESS-R7 harness "$H/out-R7.txt" 2099-01-01T00:00:00Z 'cpu=0 gpu=0 pscratch=0 cfs=0' "$FC" > "$H/log-R7.txt" 2>&1 & w7=$!
i=0; while [ ! -e "$H/slow7.started" ] && [ $i -lt 100 ]; do sleep 0.1; i=$((i+1)); done
ok "$(has_block ACK-COV2D-HARNESS-R7)" no "launcher grep -qx token=<TOKEN> fails while PENDING"
ok "$(/usr/bin/grep -cx "token=PENDING-ACK-COV2D-HARNESS-R7-$w7" "$T/window.lock")" 1 "the PENDING block names the wrapper's pid"
ok "$(rel ACK-COV2D-HARNESS-R7)" 2 "release of a PENDING token refused"
ok "$(/usr/bin/grep -c '^token=PENDING-ACK-COV2D-HARNESS-R7-' "$T/window.lock")" 1 "PENDING block kept through the refused release"
wait $w7; ok $? 0 "wrapper then HELD"; ok "$(has_block ACK-COV2D-HARNESS-R7)" yes "token=<TOKEN> after HELD"
ok "$(/usr/bin/grep -c '^token=PENDING' "$T/window.lock")" 0 "no PENDING block left"
echo "R7b: a second wrapper's cleanup removes only its own PENDING block (the other's PENDING block survives a refusal)"
rm -f "$H/slow7.started"
COV2D_TEST=1 COV2D_TEST_HOME=$T COV2D_TEST_GUARD=$H/slow7.sh COV2D_TEST_WAIT=6 COV2D_TEST_POLL=2 \
  bash "$W" ACK-COV2D-HARNESS-R7c harness "$H/out-R7c.txt" 2099-01-01T00:00:00Z 'cpu=0 gpu=0 pscratch=0 cfs=0' "$FC" > "$H/log-R7c.txt" 2>&1 & w7c=$!
i=0; while [ ! -e "$H/slow7.started" ] && [ $i -lt 100 ]; do sleep 0.1; i=$((i+1)); done
ok "$(runr R7d "$H/refused.sh" 'cpu=0 gpu=0 pscratch=0 cfs=0')" 3 "a refused ack meanwhile"
ok "$(/usr/bin/grep -cx "token=PENDING-ACK-COV2D-HARNESS-R7c-$w7c" "$T/window.lock")" 1 "the other wrapper's PENDING block survives"
ok "$(has_block ACK-COV2D-HARNESS-R7)" yes "the HELD block survives"
wait $w7c; ok $? 0 "the other wrapper then HELD"
rel ACK-COV2D-HARNESS-R7 >/dev/null; rel ACK-COV2D-HARNESS-R7c >/dev/null; ok "$(lock_present)" no "both released"

echo "R8 (r2, B3): a failed ledger append refuses; no window is held that the ledger does not show"
chmod 400 "$T/window-ledger.tsv"
ok "$(runr R8a "$H/clear.sh" 'cpu=0 gpu=0 pscratch=0 cfs=0')" 2 "ledger OPEN append fails -> refused"
ok "$(lock_present)" no "no lock written"; ok "$(guard_ran R8a)" none "guard not run"
chmod 600 "$T/window-ledger.tsv"
printf '%s\n' 'cat >/dev/null' "chmod 400 $T/window-ledger.tsv" 'echo "guard host=stub utc=$(date -u +%FT%TZ) families=x exempt=y"' "echo '$RESL'" 'echo "GUARD CLEAR"' 'exit 0' > "$H/ro-ledger.sh"
ok "$(runr R8b "$H/ro-ledger.sh" 'cpu=0 gpu=0 pscratch=0 cfs=0')" 3 "ledger HELD append fails -> no ack"
ok "$(lock_present)" no "block removed"; chmod 600 "$T/window-ledger.tsv"
ok "$([ -d "$T/window.mutex" ] && echo held || echo free)" free "mutex free after the failures"
echo "R8c: the overlap tool reads the ledger the wrappers wrote"
ok "$(python3 -I "$S/cov2d_overlap_set.py" "$T/window-ledger.tsv" 2000-01-01T00:00:00Z 2099-01-01T00:00:00Z >/dev/null 2>&1; echo $?)" 0 "ledger parses (rc 0)"

echo "R9 (r2, M6): an id already registered under a held token refuses; registry names may repeat"
cp "$H/reg-R7" "$T/fenced-jobs.tsv"
ok "$(runr R9a "$H/clear.sh" 'cpu=0 gpu=0 pscratch=0 cfs=0')" 3 "registry pairs passed but no rows -> refused"
mv "$T/fenced-jobs.tsv" "$H/reg-R9"
ok "$(runr R9 "$H/clear.sh" 'cpu=0 gpu=0 pscratch=0 cfs=0')" 0 "window R9 held (empty registry)"
cp "$H/reg-R9" "$T/fenced-jobs.tsv"
ok "$(relr ACK-COV2D-HARNESS-R9 --register '62899491:enspilot_main' --fence "$FC" --out "$CM:receipts/s.out")" 2 "id registered by another token refused (block held)"
ok "$(has_block ACK-COV2D-HARNESS-R9)" yes "R9 block kept"; ok "$(reg_n)" 2 "registry unchanged"
rel ACK-COV2D-HARNESS-R9 >/dev/null; mv "$H/reg-R9" "$H/reg-R9-keep"; rm -f "$T/fenced-jobs.tsv"

echo "R10 (r2, M9): true concurrency: wrappers started at once; held reserves always fit; nothing left behind"
printf '%s\n' 'cat >/dev/null' 'sleep 1' 'echo "guard host=stub utc=$(date -u +%FT%TZ) families=x exempt=y"' "echo '$RESL'" 'echo "GUARD CLEAR"' 'exit 0' > "$H/slow1.sh"
conc() {  # $1 n, $2 reserve cpu; prints "held=<n> rcs=<sorted exit codes>"
  local n=$1 c=$2 k pids=() rcs=""
  for k in $(seq 1 "$n"); do
    COV2D_TEST=1 COV2D_TEST_HOME=$T COV2D_TEST_GUARD=$H/slow1.sh COV2D_TEST_WAIT=6 COV2D_TEST_POLL=2 COV2D_TEST_MUTEX_TRIES=40 \
      bash "$W" "ACK-COV2D-HARNESS-C$n-$k" harness "$H/out-C$n-$k.txt" 2099-01-01T00:00:00Z "cpu=$c gpu=0 pscratch=0 cfs=0" "$FC" > "$H/log-C$n-$k.txt" 2>&1 &
    pids+=($!)
  done
  for k in "${pids[@]}"; do wait "$k"; rcs="$rcs $?"; done
  echo "held=$( [ -f "$T/window.lock" ] && awk '/^token=ACK-COV2D-HARNESS-C/ { n++ } END { print n + 0 }' "$T/window.lock" || echo 0) rcs=$(printf '%s\n' $rcs | sort | tr '\n' ' ')"
}
ok "$(conc 3 8)" "held=3 rcs=0 0 0 " "3 x cpu=8 at once: all held (24 <= 33.1 even counting PENDING)"
ok "$(awk -F'[ =]' '/^reserve=/ { s += $3 } END { print (s <= 33.1 + 1e-6) ? "fits" : "over " s }' "$T/window.lock")" fits "held reserves fit"
for k in 1 2 3; do rel "ACK-COV2D-HARNESS-C3-$k" >/dev/null; done
r=$(conc 6 8); h=${r#held=}; h=${h%% *}
ok "$([ "$h" -le 4 ] && echo le4)" le4 "6 x cpu=8 at once: at most 4 held ($r)"
ok "$(printf '%s\n' "${r#*rcs=}" | tr ' ' '\n' | /usr/bin/grep -v '^$' | /usr/bin/grep -cv '^[03]$')" 0 "every exit is 0 (held) or 3 (does not fit)"
ok "$( [ -f "$T/window.lock" ] && awk -F'[ =]' '/^reserve=/ { s += $3 } END { print (s <= 33.1 + 1e-6) ? "fits" : "over " s }' "$T/window.lock" || echo fits)" fits "held reserves fit"
ok "$( [ -f "$T/window.lock" ] && awk '/^token=PENDING/ { n++ } END { print n + 0 }' "$T/window.lock" || echo 0)" 0 "no PENDING block left"
ok "$([ -d "$T/window.mutex" ] && echo held || echo free)" free "mutex free"
ok "$(ls "$T" | /usr/bin/grep -c "^window\.lock\..*\.tmp$")" 0 "no temp lock files"
for k in 1 2 3 4 5 6; do rel "ACK-COV2D-HARNESS-C6-$k" >/dev/null 2>&1; done
ok "$(lock_present)" no "no lock left after R10"
ok "$(python3 -I "$S/cov2d_overlap_set.py" "$T/window-ledger.tsv" 2000-01-01T00:00:00Z 2099-01-01T00:00:00Z >/dev/null 2>&1; echo $?)" 0 "ledger still parses after the concurrent run"

echo "R11 (r3, after the r2 delta read): single-use tokens; OUTFILE never in the state dir; TERM right after the PENDING rename"
COV2D_TEST=1 COV2D_TEST_HOME=$T COV2D_TEST_GUARD=$H/clear.sh COV2D_TEST_WAIT=6 COV2D_TEST_POLL=2 \
  bash "$W" ACK-COV2D-HARNESS-R1a harness "$H/out-R11reuse.txt" 2099-01-01T00:00:00Z 'cpu=0 gpu=0 pscratch=0 cfs=0' "$FC" > "$H/log-R11reuse.txt" 2>&1
ok $? 2 "a released token is refused (tokens are single-use)"; ok "$([ -e "$H/out-R11reuse.txt" ] && echo ran || echo none)" none "guard not run"
cp "$T/window-ledger.tsv" "$H/ledger-before-R11"
for o in "$T/window-ledger.tsv" "$T/new-out.txt" "$T/sub/../x.txt" "relative-out.txt"; do
  COV2D_TEST=1 COV2D_TEST_HOME=$T COV2D_TEST_GUARD=$H/clear.sh COV2D_TEST_WAIT=6 COV2D_TEST_POLL=2 \
    bash "$W" ACK-COV2D-HARNESS-R11o-$RANDOM harness "$o" 2099-01-01T00:00:00Z 'cpu=0 gpu=0 pscratch=0 cfs=0' "$FC" > "$H/log-R11o.txt" 2>&1
  ok $? 2 "OUTFILE $o refused"
done
ok "$(cmp -s "$H/ledger-before-R11" "$T/window-ledger.tsv" && echo same)" same "ledger untouched by the OUTFILE refusals"
ok "$([ -e "$T/new-out.txt" ] && echo made || echo none)" none "no file made in the state dir"
ln -s "$H/nowhere-R11" "$H/out-R11link.txt"
COV2D_TEST=1 COV2D_TEST_HOME=$T COV2D_TEST_GUARD=$H/clear.sh COV2D_TEST_WAIT=6 COV2D_TEST_POLL=2 \
  bash "$W" ACK-COV2D-HARNESS-R11l harness "$H/out-R11link.txt" 2099-01-01T00:00:00Z 'cpu=0 gpu=0 pscratch=0 cfs=0' "$FC" > "$H/log-R11l.txt" 2>&1
ok $? 2 "a dangling-symlink OUTFILE refused"; ok "$([ -e "$H/nowhere-R11" ] && echo made || echo none)" none "nothing written through it"
mkdir -p "$H/shim"; printf '%s\n' '#!/bin/bash' '/bin/mv "$@" || exit' 'kill -TERM "$PPID"' > "$H/shim/mv"; chmod 700 "$H/shim/mv"
PATH=$H/shim:$PATH COV2D_TEST=1 COV2D_TEST_HOME=$T COV2D_TEST_GUARD=$H/clear.sh COV2D_TEST_WAIT=6 COV2D_TEST_POLL=2 \
  bash "$W" ACK-COV2D-HARNESS-R11t harness "$H/out-R11t.txt" 2099-01-01T00:00:00Z 'cpu=0 gpu=0 pscratch=0 cfs=0' "$FC" > "$H/log-R11t.txt" 2>&1
ok $? 130 "TERM right after the PENDING rename -> exit 130"
ok "$( [ -f "$T/window.lock" ] && awk '/^token=PENDING/ { n++ } END { print n + 0 }' "$T/window.lock" || echo 0)" 0 "no PENDING block stranded"
ok "$([ -d "$T/window.mutex" ] && echo held || echo free)" free "mutex free"

echo "R12 (r3): a job registered while another wrapper's guard runs still counts in that wrapper's sum (fresh registry read)"
printf 'JobId=777 JobName=transfer_job\nJobId=11 JobName=pilot\n' > "$G/receipts/t.out"
git -C "$G" add receipts/t.out && git -C "$G" -c user.name=h -c user.email=h@h commit -qm t && git -C "$G" push -q origin HEAD:main 2>/dev/null
CM3=$(git -C "$G" rev-parse HEAD)
rm -f "$T/fenced-jobs.tsv"
ok "$(runr R12b "$H/clear.sh" 'cpu=30 gpu=0 pscratch=0 cfs=0')" 0 "B held (cpu=30)"
ok "$(relr ACK-COV2D-HARNESS-R12b --register '1:pilot' --fence "$FC" --out "$CM3:receipts/t.out")" 2 "id 1 is not a whole word in 'JobId=11' (refused)"
cp "$FC" "$H/fence	tab.txt"
ok "$(relr ACK-COV2D-HARNESS-R12b --register '777:transfer_job' --fence "$H/fence	tab.txt" --out "$CM3:receipts/t.out")" 2 "a fence path with a tab refused"
ok "$(has_block ACK-COV2D-HARNESS-R12b)" yes "B's block kept through both refusals"
rm -f "$H/r12.sampled" "$H/r12.resume"
printf '%s\n' 'cat >/dev/null' "touch $H/r12.sampled" "i=0; while [ ! -e $H/r12.resume ] && [ \$i -lt 100 ]; do sleep 0.1; i=\$((i+1)); done" \
  'echo "guard host=stub utc=$(date -u +%FT%TZ) families=x exempt=y"' "echo '$RESL'" 'echo "GUARD CLEAR"' 'exit 0' > "$H/paused.sh"
COV2D_TEST=1 COV2D_TEST_HOME=$T COV2D_TEST_GUARD=$H/paused.sh COV2D_TEST_WAIT=6 COV2D_TEST_POLL=2 \
  bash "$W" ACK-COV2D-HARNESS-R12a harness "$H/out-R12a.txt" 2099-01-01T00:00:00Z 'cpu=10 gpu=0 pscratch=0 cfs=0' "$FC" > "$H/log-R12a.txt" 2>&1 & wa=$!
i=0; while [ ! -e "$H/r12.sampled" ] && [ $i -lt 100 ]; do sleep 0.1; i=$((i+1)); done
ok "$([ -e "$H/r12.sampled" ] && echo yes || echo no)" yes "A's guard reached its pause before B's release (r4)"
ok "$(relr ACK-COV2D-HARNESS-R12b --register '777:transfer_job' --fence "$FC" --out "$CM3:receipts/t.out")" 0 "B releases, registering its job, while A's guard runs"
touch "$H/r12.resume"; wait $wa
ok $? 3 "A refused: B's job reserve (30) + 10 > 33.1 though the job was not passed to A's guard"
ok "$(/usr/bin/grep -c 'reservations do not fit' "$H/log-R12a.txt")$(/usr/bin/grep -c 'registry 1)' "$H/log-R12a.txt")" 11 "A refused at the sum, counting B's registry reserve (r4)"
ok "$(lock_present)" no "no lock left"
ok "$(python3 -I "$S/cov2d_overlap_set.py" "$T/window-ledger.tsv" 2000-01-01T00:00:00Z 2099-01-01T00:00:00Z >/dev/null 2>&1; echo $?)" 0 "ledger parses after R11-R12"
rm -f "$T/fenced-jobs.tsv"

echo "R13 (r4, after the r3 delta read): read errors fail closed; OUTFILE raced or replaced; TERM after HELD; fresh TERMINAL read; release order"
pstub() {  # $1 file, $2 tag, $3.. exempt lines: touches $H/<tag>.sampled, waits (<= 10 s) for $H/<tag>.resume, then CLEAR
  local f=$1 g=$2; shift 2
  { printf '%s\n' 'cat >/dev/null' "touch $H/$g.sampled" "i=0; while [ ! -e $H/$g.resume ] && [ \$i -lt 100 ]; do sleep 0.1; i=\$((i+1)); done" \
      'echo "guard host=stub utc=$(date -u +%FT%TZ) families=x exempt=y"'
    for l in "$@"; do printf "echo 'sacct exempt: %s'\n" "$l"; done
    printf "echo '%s'\n" "$RESL"; printf '%s\n' 'echo "GUARD CLEAR"' 'exit 0'; } > "$f"; }
waitfor() { local i=0; while [ ! -e "$1" ] && [ $i -lt 100 ]; do sleep 0.1; i=$((i+1)); done; [ -e "$1" ] && echo yes || echo no; }
arun() {  # arun CASE STUB RESERVE: one wrapper in the background; sets apid
  COV2D_TEST=1 COV2D_TEST_HOME=$T COV2D_TEST_GUARD=$2 COV2D_TEST_WAIT=${E_WAIT:-6} COV2D_TEST_POLL=2 \
    bash "$W" "ACK-COV2D-HARNESS-$1" harness "$H/out-$1.txt" 2099-01-01T00:00:00Z "$3" "$FC" > "$H/log-$1.txt" 2>&1 & apid=$!
}
regrow() { printf '%s\t%s\t%s\t%064d\tc:p\t%s\t%s\t/f\n' "$1" "$2" "$3" 0 "$4" "$(date -u +%FT%TZ)"; }
fakereg() {  # a registry row with its ledger story (OPEN, HELD, REGISTER, RELEASE), as release --register leaves it
  local u; u=$(date -u +%FT%TZ)
  printf '%s\tOPEN\t%s\tlane=x\n%s\tHELD\t%s\tlaunch_by=x\n%s\tREGISTER\t%s\t%s:%s\n%s\tRELEASE\t%s\t-\n' \
    "$u" "$3" "$u" "$3" "$u" "$3" "$1" "$2" "$u" "$3" >> "$T/window-ledger.tsv"
  regrow "$@" > "$T/fenced-jobs.tsv"; }
pending_n() { [ -f "$T/window.lock" ] && awk '/^token=PENDING/ { n++ } END { print n + 0 }' "$T/window.lock" || echo 0; }
rm -f "$T/fenced-jobs.tsv"

# a. the registry turns unreadable while A's guard runs: the sum refuses (r3 counted zero registry reserves and acked)
fakereg 913001 r13_job ACK-COV2D-HARNESS-R13ax 'cpu=30 gpu=0 pscratch=0 cfs=0'
pstub "$H/p13a.sh" r13a '913001|r13_job|RUNNING'
arun R13a "$H/p13a.sh" 'cpu=1 gpu=0 pscratch=0 cfs=0'
ok "$(waitfor "$H/r13a.sampled")" yes "R13a: A's guard reached its pause"
chmod 000 "$T/fenced-jobs.tsv"; touch "$H/r13a.resume"; wait $apid; rc=$?; chmod 600 "$T/fenced-jobs.tsv"
ok $rc 3 "R13a: registry unreadable at the sum -> no ack"
ok "$(has_block ACK-COV2D-HARNESS-R13a)" no "R13a: no block left"
ok "$(/usr/bin/grep -c 'registry unreadable or malformed at the sum' "$H/log-R13a.txt")" 1 "R13a: refused at the sum"

# b. a ledger that cannot be read refuses at the token check, before anything is appended
n0=$(wc -l < "$T/window-ledger.tsv"); chmod 200 "$T/window-ledger.tsv"
r=$(runr R13b "$H/clear.sh" 'cpu=0 gpu=0 pscratch=0 cfs=0'); chmod 600 "$T/window-ledger.tsv"
ok "$r" 2 "R13b: unreadable ledger -> refused at the token check"
ok "$(wc -l < "$T/window-ledger.tsv")" "$n0" "R13b: nothing appended to the ledger"; ok "$(guard_ran R13b)" none "R13b: guard not run"

# c. OUTFILE or FENCE_OUT with a . or .. component, or a tab: refused (a symlinked dir before .. would land in ~/.cov2d)
mkdir -p "$T/sub13"; ln -s "$T/sub13" "$H/alias13"; cp "$FC" "$H/fence13	tab.txt"
for pair in "$H/alias13/../new-out13.txt|$FC" "$H/./out-R13c1.txt|$FC" "$H/out-R13c2.txt|$H/alias13/../../run/fence-clear.txt" \
            "$H/out-R13c3.txt|$H/./fence-clear.txt" "$H/out-R13c4.txt|$H/fence13	tab.txt"; do
  COV2D_TEST=1 COV2D_TEST_HOME=$T COV2D_TEST_GUARD=$H/clear.sh COV2D_TEST_WAIT=6 COV2D_TEST_POLL=2 \
    bash "$W" ACK-COV2D-HARNESS-R13c-$RANDOM harness "${pair%%|*}" 2099-01-01T00:00:00Z 'cpu=0 gpu=0 pscratch=0 cfs=0' "${pair#*|}" > "$H/log-R13c.txt" 2>&1
  ok $? 2 "R13c: OUTFILE|FENCE '$pair' refused"
done
ok "$([ -e "$T/new-out13.txt" ] && echo made || echo none)" none "R13c: nothing made in the state dir"

# d. a FIFO put at OUTFILE while the wrapper waits on a busy marker: no hang, no ack, no PENDING block left
sleep 4 & lp=$!; printf 'pid=%s\nstart_utc=x\n' "$lp" > "$T/backup-nersc.busy"
E_WAIT=10 arun R13d "$H/clear.sh" 'cpu=0 gpu=0 pscratch=0 cfs=0'
sleep 1; mkfifo "$H/out-R13d.txt"
i=0; while kill -0 $apid 2>/dev/null && [ $i -lt 200 ]; do sleep 0.1; i=$((i+1)); done
if kill -0 $apid 2>/dev/null; then ok hung exited "R13d: wrapper did not block on the FIFO"; kill $apid; sleep 1; kill -9 $apid 2>/dev/null
else ok exited exited "R13d: wrapper did not block on the FIFO"; fi
wait $apid; ok $? 3 "R13d: a FIFO at OUTFILE -> no ack"
rm -f "$T/backup-nersc.busy" "$H/out-R13d.txt"; kill $lp 2>/dev/null
ok "$(pending_n)" 0 "R13d: no PENDING block left"; ok "$(has_block ACK-COV2D-HARNESS-R13d)" no "R13d: no block"

# e. OUTFILE replaced by name while the guard runs (a forged CLEAR in the new file): no ack; the guard's output is in
#    the wrapper's own file
rm -f "$T/fenced-jobs.tsv"
pstub "$H/p13e.sh" r13e
arun R13e "$H/p13e.sh" 'cpu=0 gpu=0 pscratch=0 cfs=0'
ok "$(waitfor "$H/r13e.sampled")" yes "R13e: A's guard reached its pause"
mv "$H/out-R13e.txt" "$H/out-R13e.moved"
printf 'guard host=stub utc=%s families=x exempt=y\n%s\nGUARD CLEAR\n' "$(date -u +%FT%TZ)" "$RESL" > "$H/out-R13e.txt"
touch "$H/r13e.resume"; wait $apid; ok $? 3 "R13e: OUTFILE replaced -> no ack"
ok "$(has_block ACK-COV2D-HARNESS-R13e)" no "R13e: no block left"
ok "$(/usr/bin/grep -c '^GUARD CLEAR$' "$H/out-R13e.moved")$(/usr/bin/grep -c '^ssh rc' "$H/out-R13e.moved")" 11 "R13e: guard output and ssh rc went to the wrapper's own file"

# f. TERM right after the HELD rename: ignored; the wrapper completes, exit 0, block HELD, ledger HELD once
mkdir -p "$H/shim13"
printf '%s\n' '#!/bin/bash' '/bin/mv "$@" || exit' 'for a in "$@"; do :; done' \
  '/usr/bin/grep -qx "token=ACK-COV2D-HARNESS-R13f" "$a" 2>/dev/null && kill -TERM "$PPID"' 'exit 0' > "$H/shim13/mv"
chmod 700 "$H/shim13/mv"
PATH=$H/shim13:$PATH COV2D_TEST=1 COV2D_TEST_HOME=$T COV2D_TEST_GUARD=$H/clear.sh COV2D_TEST_WAIT=6 COV2D_TEST_POLL=2 \
  bash "$W" ACK-COV2D-HARNESS-R13f harness "$H/out-R13f.txt" 2099-01-01T00:00:00Z 'cpu=0 gpu=0 pscratch=0 cfs=0' "$FC" > "$H/log-R13f.txt" 2>&1
ok $? 0 "R13f: TERM after the HELD rename is ignored -> exit 0"
ok "$(has_block ACK-COV2D-HARNESS-R13f)" yes "R13f: block HELD"; ok "$(ledger_n HELD ACK-COV2D-HARNESS-R13f)$(ledger_n DROPPED ACK-COV2D-HARNESS-R13f)" 10 "R13f: ledger HELD once, no DROPPED"
ok "$(rel ACK-COV2D-HARNESS-R13f)" 0 "R13f: released"; ok "$(lock_present)" no "R13f: no lock left"

# g. a passed job turns TERMINAL in the ledger (another wrapper's record) while A's guard runs: the fresh read drops it
fakereg 913007 r13_g ACK-COV2D-HARNESS-R13gx 'cpu=30 gpu=0 pscratch=0 cfs=0'
pstub "$H/p13g.sh" r13g '913007|r13_g|RUNNING'
arun R13g "$H/p13g.sh" 'cpu=10 gpu=0 pscratch=0 cfs=0'
ok "$(waitfor "$H/r13g.sampled")" yes "R13g: A's guard reached its pause"
printf '%s\tTERMINAL\t-\t913007:r13_g\n' "$(date -u +%FT%TZ)" >> "$T/window-ledger.tsv"
touch "$H/r13g.resume"; wait $apid; ok $? 0 "R13g: 10 fits once the job is TERMINAL in the ledger (30 + 10 would not)"
ok "$(/usr/bin/grep -c 'registry 0)' "$H/log-R13g.txt")" 1 "R13g: the sum counted no registry reserve"
rel ACK-COV2D-HARNESS-R13g >/dev/null; rm -f "$T/fenced-jobs.tsv"

# h. release: a registry it cannot read refuses at the duplicate check; a failed registry append keeps the block
printf 'JobId=913010 JobName=r13_j\nJobId=913011 JobName=r13_k\n' > "$G/receipts/r13.out"
git -C "$G" add receipts/r13.out && git -C "$G" -c user.name=h -c user.email=h@h commit -qm r13 && git -C "$G" push -q origin HEAD:main 2>/dev/null
CM4=$(git -C "$G" rev-parse HEAD)
ok "$(runr R13h "$H/clear.sh" 'cpu=0 gpu=0 pscratch=0 cfs=0')" 0 "R13h: window held"
fakereg 913099 r13_other ACK-COV2D-HARNESS-R13hx 'cpu=0 gpu=0 pscratch=0 cfs=0'; chmod 200 "$T/fenced-jobs.tsv"   # final: write-only, so only the read refuses
ok "$(relr ACK-COV2D-HARNESS-R13h --register '913010:r13_j' --fence "$FC" --out "$CM4:receipts/r13.out")" 2 "R13h: unreadable registry -> release refused"
chmod 600 "$T/fenced-jobs.tsv"; ok "$(has_block ACK-COV2D-HARNESS-R13h)" yes "R13h: block kept"; ok "$(reg_n)" 1 "R13h: registry unchanged"
chmod 400 "$T/fenced-jobs.tsv"
ok "$(relr ACK-COV2D-HARNESS-R13h --register '913011:r13_k' --fence "$FC" --out "$CM4:receipts/r13.out")" 2 "R13h: registry append fails -> refused, not exit 5"
chmod 600 "$T/fenced-jobs.tsv"
ok "$(has_block ACK-COV2D-HARNESS-R13h)" yes "R13h: block KEPT when the registry append fails (its reserve stays counted)"
ok "$(rel ACK-COV2D-HARNESS-R13h)" 0 "R13h: plain release"; ok "$(lock_present)" no "R13h: no lock left"
rm -f "$T/fenced-jobs.tsv"
ok "$([ -d "$T/window.mutex" ] && echo held || echo free)" free "mutex free after R13"
ok "$(ls "$T" "$H" | /usr/bin/grep -c '^\.cov2d-out\.')" 0 "no OUTFILE temp names left"

# i. two wrappers that both saw the same job COMPLETED: one TERMINAL row, not two (de-dup under the mutex)
fakereg 913020 r13_i ACK-COV2D-HARNESS-R13ix 'cpu=0 gpu=0 pscratch=0 cfs=0'
pstub "$H/p13i1.sh" r13i1 '913020|r13_i|COMPLETED'; pstub "$H/p13i2.sh" r13i2 '913020|r13_i|COMPLETED'
arun R13i1 "$H/p13i1.sh" 'cpu=0 gpu=0 pscratch=0 cfs=0'; a1=$apid; arun R13i2 "$H/p13i2.sh" 'cpu=0 gpu=0 pscratch=0 cfs=0'; a2=$apid
ok "$(waitfor "$H/r13i1.sampled")$(waitfor "$H/r13i2.sampled")" yesyes "R13i: both guards sampled the job before either sum"
touch "$H/r13i1.resume" "$H/r13i2.resume"; wait $a1; r1=$?; wait $a2; r2=$?
ok "$r1$r2" 00 "R13i: both acked"
ok "$(awk -F'\t' '$2 == "TERMINAL" && $4 == "913020:r13_i" { n++ } END { print n + 0 }' "$T/window-ledger.tsv")" 1 "R13i: one TERMINAL row for the job"
rel ACK-COV2D-HARNESS-R13i1 >/dev/null; rel ACK-COV2D-HARNESS-R13i2 >/dev/null; rm -f "$T/fenced-jobs.tsv"

# j. release: a committed blob whose path has a tab is refused by the COMMIT:PATH grammar (it would break the TSV row)
printf 'JobId=913030 JobName=r13_jt\n' > "$G/receipts/r13	j.out"
git -C "$G" add "receipts/r13	j.out" && git -C "$G" -c user.name=h -c user.email=h@h commit -qm r13j && git -C "$G" push -q origin HEAD:main 2>/dev/null
CM5=$(git -C "$G" rev-parse HEAD)
ok "$(git -C "$G" cat-file -t "$CM5:receipts/r13	j.out")" blob "R13j: git holds a blob path with a tab"
ok "$(runr R13j "$H/clear.sh" 'cpu=0 gpu=0 pscratch=0 cfs=0')" 0 "R13j: window held"
ok "$(relr ACK-COV2D-HARNESS-R13j --register '913030:r13_jt' --fence "$FC" --out "$CM5:receipts/r13	j.out")" 2 "R13j: a tab in COMMIT:PATH refused"
ok "$(reg_n)" 0 "R13j: nothing registered"; ok "$(rel ACK-COV2D-HARNESS-R13j)" 0 "R13j: plain release"

# k. the ledger turns unreadable while A's guard runs: the sum refuses (it cannot see TERMINAL rows)
pstub "$H/p13k.sh" r13k
arun R13k "$H/p13k.sh" 'cpu=0 gpu=0 pscratch=0 cfs=0'
ok "$(waitfor "$H/r13k.sampled")" yes "R13k: A's guard reached its pause"
chmod 200 "$T/window-ledger.tsv"; touch "$H/r13k.resume"; wait $apid; rc=$?; chmod 600 "$T/window-ledger.tsv"
ok $rc 3 "R13k: ledger unreadable at the sum -> no ack"
ok "$(/usr/bin/grep -c 'ledger unreadable at the sum' "$H/log-R13k.txt")" 1 "R13k: refused at the sum"; ok "$(lock_present)" no "R13k: no lock left"

# l. my PENDING block removed by hand while the guard runs: no ack (a window never comes back from nothing)
pstub "$H/p13l.sh" r13l
arun R13l "$H/p13l.sh" 'cpu=0 gpu=0 pscratch=0 cfs=0'
ok "$(waitfor "$H/r13l.sampled")" yes "R13l: A's guard reached its pause"
rm -f "$T/window.lock"; touch "$H/r13l.resume"; wait $apid
ok $? 3 "R13l: PENDING block gone before the sum -> no ack"
ok "$(/usr/bin/grep -c 'my PENDING block is gone' "$H/log-R13l.txt")" 1 "R13l: refused for that reason"; ok "$(lock_present)" no "R13l: no lock written"
python3 -I "$S/cov2d_overlap_set.py" "$T/window-ledger.tsv" 2000-01-01T00:00:00Z 2099-01-01T00:00:00Z > "$H/ov13.txt" 2>&1; rc=$?
[ $rc = 0 ] || sed 's/^/    overlap: /' "$H/ov13.txt" | tail -3
ok $rc 0 "ledger parses after R13"

echo "R13 final (the r4 read's probes): non-regular state files, TERMINAL grammar, OUTFILE read by fd, physical OUTFILE dir, temp cleanup"
# m. BLOCKER reproduction (registry-directory): the registry replaced by a directory while A's guard runs -> no ack
#    (awk reads a directory as empty with rc 0, so the sum would count no registry reserve)
fakereg 913060 r13_m ACK-COV2D-HARNESS-R13mx 'cpu=30 gpu=0 pscratch=0 cfs=0'
pstub "$H/p13m.sh" r13m '913060|r13_m|RUNNING'
arun R13m "$H/p13m.sh" 'cpu=10 gpu=0 pscratch=0 cfs=0'
ok "$(waitfor "$H/r13m.sampled")" yes "R13m: A's guard reached its pause"
mv "$T/fenced-jobs.tsv" "$H/reg-R13m"; mkdir "$T/fenced-jobs.tsv"; touch "$H/r13m.resume"; wait $apid; rc=$?
ok $rc 3 "R13m: registry turned into a directory -> no ack (MUST STOP)"
ok "$(has_block ACK-COV2D-HARNESS-R13m)" no "R13m: no block left"
# m2. a registry that is a directory from the start refuses at the token check
ok "$(runr R13m2 "$H/clear.sh" 'cpu=0 gpu=0 pscratch=0 cfs=0')" 2 "R13m2: registry is a directory -> refused before OPEN"
rmdir "$T/fenced-jobs.tsv"; rm -f "$H/reg-R13m"
# n. a malformed TERMINAL row for a counted job, written while A's guard runs -> no ack (it must not read as terminal)
fakereg 913070 r13_n ACK-COV2D-HARNESS-R13nx 'cpu=30 gpu=0 pscratch=0 cfs=0'
pstub "$H/p13n.sh" r13n '913070|r13_n|RUNNING'
arun R13n "$H/p13n.sh" 'cpu=10 gpu=0 pscratch=0 cfs=0'
ok "$(waitfor "$H/r13n.sampled")" yes "R13n: A's guard reached its pause"
cp "$T/window-ledger.tsv" "$H/ledger-R13n"
printf '%s\tTERMINAL\t-\t913070:r13_n trailing\n' "$(date -u +%FT%TZ)" >> "$T/window-ledger.tsv"
touch "$H/r13n.resume"; wait $apid; ok $? 3 "R13n: a malformed TERMINAL row refuses (not read as terminal)"
awk -F'\t' '$4 !~ / trailing$/' "$T/window-ledger.tsv" > "$H/ledger-R13n2"; cp "$H/ledger-R13n2" "$T/window-ledger.tsv"
rm -f "$T/fenced-jobs.tsv"
# o. OUTFILE swapped for a forged one right after the inode check: the wrapper reads its own output through fd 8
mkdir -p "$H/shim13o"; printf 'guard host=stub utc=%s families=x exempt=y\nresource cpu=100 gpu=18409.2 pscratch_gib=3747.8 cfs_gib=9217.0 cfs_quota_gib=102400.0\nGUARD CLEAR\n' "$(date -u +%FT%TZ)" > "$H/forged13o"
printf '%s\n' '#!/bin/bash' '/usr/bin/stat "$@" || exit' 'if [ "$3" = "$PROBE_OUT" ] || [ "$3" = "$PROBE_OUT2" ]; then' \
  '  if [ -e "$PROBE_OUT.seen" ]; then /bin/mv "$3" "$PROBE_OUT.orig"; /bin/cp "$PROBE_FORGED" "$3"; else touch "$PROBE_OUT.seen"; fi' 'fi' > "$H/shim13o/stat"
chmod 700 "$H/shim13o/stat"
PROBE_OUT=$(cd "$H" && pwd -P)/out-R13o.txt PROBE_OUT2=$H/out-R13o.txt PROBE_FORGED=$H/forged13o PATH=$H/shim13o:$PATH COV2D_TEST=1 COV2D_TEST_HOME=$T COV2D_TEST_GUARD=$H/clear.sh \
  COV2D_TEST_WAIT=6 COV2D_TEST_POLL=2 bash "$W" ACK-COV2D-HARNESS-R13o harness "$H/out-R13o.txt" 2099-01-01T00:00:00Z 'cpu=40 gpu=0 pscratch=0 cfs=0' "$FC" > "$H/log-R13o.txt" 2>&1
ok $? 3 "R13o: the real balance (53.1) is used, not the forged one (100): cpu=40 refused"
ok "$([ -e "$H/out-R13o.txt.orig" ] && echo swapped)" swapped "R13o: the swap did happen"
ok "$(has_block ACK-COV2D-HARNESS-R13o)" no "R13o: no block"
# p. OUTFILE's symlinked parent swapped into the state dir just before the link: OUTFILE stays in the checked directory
mkdir -p "$H/allowed13p" "$T/sub13p" "$H/shim13p"; ln -s "$H/allowed13p" "$H/alias13p"
printf '%s\n' '#!/bin/bash' 'rm -f "$PROBE_ALIAS"; /bin/ln -s "$PROBE_TARGET" "$PROBE_ALIAS"' '/bin/ln "$@"' > "$H/shim13p/ln"; chmod 700 "$H/shim13p/ln"
PROBE_ALIAS=$H/alias13p PROBE_TARGET=$T/sub13p PATH=$H/shim13p:$PATH COV2D_TEST=1 COV2D_TEST_HOME=$T COV2D_TEST_GUARD=$H/clear.sh \
  COV2D_TEST_WAIT=6 COV2D_TEST_POLL=2 bash "$W" ACK-COV2D-HARNESS-R13p harness "$H/alias13p/x13p.out" 2099-01-01T00:00:00Z 'cpu=0 gpu=0 pscratch=0 cfs=0' "$FC" > "$H/log-R13p.txt" 2>&1
ok $? 0 "R13p: acked"
ok "$([ -e "$T/sub13p/x13p.out" ] && echo instate || echo none)$([ -f "$H/allowed13p/x13p.out" ] && echo -allowed)" none-allowed "R13p: OUTFILE in the checked directory, none in the state dir"
rel ACK-COV2D-HARNESS-R13p >/dev/null
# q. TERM right after the link: no temp OUTFILE name left behind
mkdir -p "$H/q13" "$H/shim13q"; printf '%s\n' '#!/bin/bash' '/bin/ln "$@" || exit' 'kill -TERM "$PPID"' > "$H/shim13q/ln"; chmod 700 "$H/shim13q/ln"
PATH=$H/shim13q:$PATH COV2D_TEST=1 COV2D_TEST_HOME=$T COV2D_TEST_GUARD=$H/clear.sh COV2D_TEST_WAIT=6 COV2D_TEST_POLL=2 \
  bash "$W" ACK-COV2D-HARNESS-R13q harness "$H/q13/out.txt" 2099-01-01T00:00:00Z 'cpu=0 gpu=0 pscratch=0 cfs=0' "$FC" > "$H/log-R13q.txt" 2>&1
ok $? 130 "R13q: TERM after the link -> exit 130"
ok "$(ls -a "$H/q13" | /usr/bin/grep -c '^\.cov2d-out\.')" 0 "R13q: no temp OUTFILE name left"; ok "$(pending_n)" 0 "R13q: no PENDING block left"
# r. release: the registry turns unreadable between the evidence checks and the mutex -> refused, block kept
ok "$(runr R13r "$H/clear.sh" 'cpu=0 gpu=0 pscratch=0 cfs=0')" 0 "R13r: window held"
fakereg 913098 r13_other ACK-COV2D-HARNESS-R13rx 'cpu=0 gpu=0 pscratch=0 cfs=0'
mkdir "$T/window.mutex"; echo 999999 > "$T/window.mutex/owner"
( relr ACK-COV2D-HARNESS-R13r --register '913010:r13_j' --fence "$FC" --out "$CM4:receipts/r13.out" > "$H/r13r.rc" ) & rp=$!
sleep 3; chmod 200 "$T/fenced-jobs.tsv"; rm -f "$T/window.mutex/owner"; rmdir "$T/window.mutex"; wait $rp; chmod 600 "$T/fenced-jobs.tsv"
ok "$(cat "$H/r13r.rc")" 2 "R13r: registry unreadable under the mutex -> refused"
ok "$(has_block ACK-COV2D-HARNESS-R13r)" yes "R13r: block kept"; ok "$(rel ACK-COV2D-HARNESS-R13r)" 0 "R13r: plain release"
# s. a malformed registry row appended while A's guard runs -> the sum refuses
pstub "$H/p13s.sh" r13s '913098|r13_other|RUNNING'
arun R13s "$H/p13s.sh" 'cpu=0 gpu=0 pscratch=0 cfs=0'
ok "$(waitfor "$H/r13s.sampled")" yes "R13s: A's guard reached its pause"
printf '1\tx\n' >> "$T/fenced-jobs.tsv"; touch "$H/r13s.resume"; wait $apid
ok $? 3 "R13s: a malformed registry row at the sum -> no ack"; rm -f "$T/fenced-jobs.tsv"
# t. an ENDED pair already TERMINAL (written by another wrapper) and the ledger write-only at the TERMINAL check:
#    refuse without a duplicate TERMINAL row (agy read of r4)
fakereg 913110 r13_t ACK-COV2D-HARNESS-R13tx 'cpu=0 gpu=0 pscratch=0 cfs=0'
pstub "$H/p13t.sh" r13t '913110|r13_t|COMPLETED'
arun R13t "$H/p13t.sh" 'cpu=0 gpu=0 pscratch=0 cfs=0'
ok "$(waitfor "$H/r13t.sampled")" yes "R13t: A's guard reached its pause"
printf '%s\tTERMINAL\t-\t913110:r13_t\n' "$(date -u +%FT%TZ)" >> "$T/window-ledger.tsv"
chmod 200 "$T/window-ledger.tsv"; touch "$H/r13t.resume"; wait $apid; rc=$?; chmod 600 "$T/window-ledger.tsv"
ok $rc 3 "R13t: ledger unreadable at the TERMINAL check -> no ack"
ok "$(awk -F'\t' '$2 == "TERMINAL" && $4 == "913110:r13_t" { n++ } END { print n + 0 }' "$T/window-ledger.tsv")" 1 "R13t: no duplicate TERMINAL row"
rm -f "$T/fenced-jobs.tsv"
# u. a ledger or registry that is a symlink (to a valid file) or dangling refuses before OPEN; the release refuses too
cp "$T/window-ledger.tsv" "$H/ledger-R13u"; mv "$T/window-ledger.tsv" "$H/ledger-R13u.real"; ln -s "$H/ledger-R13u.real" "$T/window-ledger.tsv"
ok "$(runr R13u1 "$H/clear.sh" 'cpu=0 gpu=0 pscratch=0 cfs=0')" 2 "R13u: a symlinked ledger -> refused"
rm -f "$T/window-ledger.tsv"; mv "$H/ledger-R13u.real" "$T/window-ledger.tsv"
ok "$(runr R13u4 "$H/clear.sh" 'cpu=0 gpu=0 pscratch=0 cfs=0')" 0 "R13u: window held (no registry yet)"
fakereg 913111 r13_u ACK-COV2D-HARNESS-R13ux 'cpu=0 gpu=0 pscratch=0 cfs=0'
mv "$T/fenced-jobs.tsv" "$H/reg-R13u"; ln -s "$H/reg-R13u" "$T/fenced-jobs.tsv"
ok "$(runr R13u2 "$H/clear.sh" 'cpu=0 gpu=0 pscratch=0 cfs=0')" 2 "R13u: a symlinked registry -> refused"
rm -f "$T/fenced-jobs.tsv"; ln -s "$H/reg-R13u-missing" "$T/fenced-jobs.tsv"
ok "$(runr R13u3 "$H/clear.sh" 'cpu=0 gpu=0 pscratch=0 cfs=0')" 2 "R13u: a dangling registry symlink -> refused"
rm -f "$T/fenced-jobs.tsv"; ln -s "$H/reg-R13u" "$T/fenced-jobs.tsv"
ok "$(relr ACK-COV2D-HARNESS-R13u4 --register '913010:r13_j' --fence "$FC" --out "$CM4:receipts/r13.out")" 2 "R13u: release with a symlinked registry -> refused"
ok "$(has_block ACK-COV2D-HARNESS-R13u4)" yes "R13u: block kept"
rm -f "$T/fenced-jobs.tsv"; mv "$H/reg-R13u" "$T/fenced-jobs.tsv"; ok "$(rel ACK-COV2D-HARNESS-R13u4)" 0 "R13u: plain release"
rm -f "$T/fenced-jobs.tsv"
# v. STATUS-ONLY window (director 2026-12-09): while registered jobs run and their reserves leave cpu below the floor,
#    a zero-reserve window is held; any non-zero reserve is still refused
fakereg 913120 r13_v ACK-COV2D-HARNESS-R13vx 'cpu=40 gpu=0 pscratch=0 cfs=0'
term_stub "$H/v-live.sh" '913120|r13_v|RUNNING'
ok "$(runr R13v1 "$H/v-live.sh" 'cpu=0.1 gpu=0 pscratch=0 cfs=0')" 3 "R13v: cpu=0.1 refused (53.1 - 40 - 0.1 < 20)"
ok "$(runr R13v2 "$H/v-live.sh" 'cpu=0 gpu=0 pscratch=0 cfs=0')" 0 "R13v: STATUS-ONLY (zero reserve) held while a registered job runs below the floor"
ok "$(/usr/bin/grep -c 'status-only window (zero reserve)' "$H/log-R13v2.txt")" 1 "R13v: held as status-only"
ok "$(runr R13v3 "$H/v-live.sh" 'cpu=0 gpu=0.0 pscratch=0 cfs=0.5')" 3 "R13v: cfs=0.5 is not status-only: refused"
rel ACK-COV2D-HARNESS-R13v2 >/dev/null
printf '%s\n' 'cat >/dev/null' 'echo "guard host=stub utc=$(date -u +%FT%TZ) families=x exempt=y"' "echo 'sacct unended: 913121|foreign|RUNNING'" 'echo "GUARD REFUSED: a job is queued or running and is not an exempt pair"' 'exit 3' > "$H/v-foreign.sh"
ok "$(runr R13v4 "$H/v-foreign.sh" 'cpu=0 gpu=0 pscratch=0 cfs=0')" 3 "R13v: STATUS-ONLY still refused beside an unregistered job (closed world)"
rm -f "$T/fenced-jobs.tsv"
ok "$(lock_present)" no "no lock left after R13 final"
python3 -I "$S/cov2d_overlap_set.py" "$T/window-ledger.tsv" 2000-01-01T00:00:00Z 2099-01-01T00:00:00Z > "$H/ov13f.txt" 2>&1; rc=$?
[ $rc = 0 ] || sed 's/^/    overlap: /' "$H/ov13f.txt" | tail -3
ok $rc 0 "ledger parses after R13 final"

echo "R14: cases added after the final campaign (end-appended: earlier checks are unchanged)"
# a. the same token while its block is HELD and the ledger is missing: the lock's own check refuses
#    (not the ledger's single-use check); lock and ledger untouched
ok "$(runr R14a "$H/clear.sh" 'cpu=0 gpu=0 pscratch=0 cfs=0')" 0 "R14a: window held"
mv "$T/window-ledger.tsv" "$H/ledger-R14a"; cp "$T/window.lock" "$H/lock-R14a"
COV2D_TEST=1 COV2D_TEST_HOME=$T COV2D_TEST_GUARD=$H/clear.sh COV2D_TEST_WAIT=6 COV2D_TEST_POLL=2 \
  bash "$W" ACK-COV2D-HARNESS-R14a harness "$H/out-R14a2.txt" 2099-01-01T00:00:00Z 'cpu=0 gpu=0 pscratch=0 cfs=0' "$FC" > "$H/log-R14a2.txt" 2>&1
ok $? 2 "R14a: the same token again (ledger missing) -> refused"
ok "$(cmp -s "$H/lock-R14a" "$T/window.lock" && echo same)" same "R14a: lock untouched"
ok "$([ -e "$T/window-ledger.tsv" ] && echo written || echo none)" none "R14a: no ledger written"
ok "$(guard_ran R14a2)" none "R14a: guard not run"
mv "$H/ledger-R14a" "$T/window-ledger.tsv"; ok "$(rel ACK-COV2D-HARNESS-R14a)" 0 "R14a: release"
# b. another block with 7 lines refuses; the same block with its 6 lines is accepted (control)
FX=$(printf 'fence=%064d' 0)
printf 'token=ACK-COV2D-X\nlane=x\nissued_utc=x\nlaunch_by_utc=x\nreserve=cpu=0 gpu=0 pscratch=0 cfs=0\n%s\nextra=x\n' "$FX" > "$T/window.lock"; cp "$T/window.lock" "$H/lock-R14b"
ok "$(runr R14b "$H/clear.sh" 'cpu=0 gpu=0 pscratch=0 cfs=0')" 2 "R14b: a 7-line block refuses"
ok "$(cmp -s "$H/lock-R14b" "$T/window.lock" && echo same)" same "R14b: malformed lock untouched"
printf 'token=ACK-COV2D-X\nlane=x\nissued_utc=x\nlaunch_by_utc=x\nreserve=cpu=0 gpu=0 pscratch=0 cfs=0\n%s\n' "$FX" > "$T/window.lock"
ok "$(runr R14c "$H/clear.sh" 'cpu=0 gpu=0 pscratch=0 cfs=0')" 0 "R14c: control: the same block with 6 lines is accepted"
ok "$(blocks)" 2 "R14c: two blocks"; ok "$(rel ACK-COV2D-HARNESS-R14c)" 0 "R14c: release mine"
ok "$(has_block ACK-COV2D-X)" yes "R14c: the other block kept"; rm -f "$T/window.lock"
# d. a reserve argument with text before its grammar refuses (the reserve regex is anchored at both ends)
for bad in 'x cpu=0 gpu=0 pscratch=0 cfs=0' 'xcpu=0 gpu=0 pscratch=0 cfs=0' ' cpu=0 gpu=0 pscratch=0 cfs=0'; do
  ok "$(runr R14d "$H/clear.sh" "$bad")" 2 "R14d: reserve '$bad' refused"; ok "$(lock_present)" no "R14d: no lock ['$bad']"
  ok "$(guard_ran R14d)" none "R14d: guard not run ['$bad']"; rm -f "$H/out-R14d.txt"
done
# e. a registry row whose reserve is off the grammar (zero-valued, so a sum would pass it) refuses before any ack
fakereg 913130 r14_e ACK-COV2D-HARNESS-R14ex 'cpu=0 gpu=0 pscratch=0 cfs=0 extra=1'
term_stub "$H/e-live.sh" '913130|r14_e|RUNNING'
ok "$(runr R14e "$H/e-live.sh" 'cpu=0 gpu=0 pscratch=0 cfs=0')" 3 "R14e: a registry reserve off the grammar -> no ack"
ok "$(has_block ACK-COV2D-HARNESS-R14e)" no "R14e: no block left"
ok "$(guard_ran R14e)" none "R14e: refused before the guard runs (the first registry check, not the sum's)"
fakereg 913131 r14_e2 ACK-COV2D-HARNESS-R14ey 'cpu=0 gpu=0 pscratch=0 cfs=0'
term_stub "$H/e2-live.sh" '913131|r14_e2|RUNNING'
ok "$(runr R14e2 "$H/e2-live.sh" 'cpu=0 gpu=0 pscratch=0 cfs=0')" 0 "R14e: control: the same row on the grammar is accepted"
ok "$(rel ACK-COV2D-HARNESS-R14e2)" 0 "R14e: release"; rm -f "$T/fenced-jobs.tsv"
# f. two registry rows with one job id refuse at the first registry check (before the guard runs)
{ regrow 913140 r14_f ACK-COV2D-HARNESS-R14fx 'cpu=0 gpu=0 pscratch=0 cfs=0'; regrow 913140 r14_f2 ACK-COV2D-HARNESS-R14fy 'cpu=0 gpu=0 pscratch=0 cfs=0'; } > "$T/fenced-jobs.tsv"
term_stub "$H/f-live.sh" '913140|r14_f|RUNNING'
ok "$(runr R14f "$H/f-live.sh" 'cpu=0 gpu=0 pscratch=0 cfs=0')" 3 "R14f: a duplicate registry job id -> no ack"
ok "$(guard_ran R14f)" none "R14f: refused before the guard runs"; ok "$(has_block ACK-COV2D-HARNESS-R14f)" no "R14f: no block left"
rm -f "$T/fenced-jobs.tsv"
# g-i. release --register: an unpushed commit, a tree as the OUT, a repeated id: each refused, registry untouched
printf 'JobId=913150 JobName=r14_g\n' > "$G/receipts/r14g.out"
git -C "$G" add receipts/r14g.out && git -C "$G" -c user.name=h -c user.email=h@h commit -qm r14g; CU=$(git -C "$G" rev-parse HEAD)
git -C "$G" reset -q --hard HEAD~1
mkdir -p "$G/receipts/r14h"; : > "$G/receipts/r14h/JobId=913151 JobName=r14_h"
printf 'JobId=913152 JobName=r14_i\n' > "$G/receipts/r14i.out"
git -C "$G" add receipts/r14h receipts/r14i.out && git -C "$G" -c user.name=h -c user.email=h@h commit -qm r14hi && git -C "$G" push -q origin HEAD:main 2>/dev/null
CH=$(git -C "$G" rev-parse HEAD)
ok "$(git -C "$G" cat-file -t "$CU" 2>/dev/null)" commit "R14g: the unpushed commit exists locally"
ok "$(git -C "$G" cat-file -t "$CH:receipts/r14h")" tree "R14h: receipts/r14h is a tree"
ok "$(runr R14g "$H/clear.sh" 'cpu=0 gpu=0 pscratch=0 cfs=0')" 0 "R14g: window held"
ok "$(relr ACK-COV2D-HARNESS-R14g --register '913150:r14_g' --fence "$FC" --out "$CU:receipts/r14g.out")" 2 "R14g: an unpushed commit (OUT names the job) refused"
ok "$(relr ACK-COV2D-HARNESS-R14g --register '913151:r14_h' --fence "$FC" --out "$CH:receipts/r14h")" 2 "R14h: a tree as the OUT (its listing names the job) refused"
ok "$(relr ACK-COV2D-HARNESS-R14g --register '913152:r14_i 913152:r14_i' --fence "$FC" --out "$CH:receipts/r14i.out")" 2 "R14i: a repeated id in --register refused"
ok "$(reg_n)" 0 "R14g-i: no registry row written"; ok "$(has_block ACK-COV2D-HARNESS-R14g)" yes "R14g-i: block kept"
ok "$(relr ACK-COV2D-HARNESS-R14g --register '913152:r14_i' --fence "$FC" --out "$CH:receipts/r14i.out")" 0 "R14i: control: the id once is registered"
ok "$(reg_n)" 1 "R14i: one registry row"; rm -f "$T/fenced-jobs.tsv"
# j. two resource lines refuse BEFORE the sum: no TERMINAL row is written for an ended registered pair
fakereg 913160 r14_j ACK-COV2D-HARNESS-R14jx 'cpu=0 gpu=0 pscratch=0 cfs=0'
printf '%s\n' 'cat >/dev/null' 'echo "guard host=stub utc=$(date -u +%FT%TZ) families=x exempt=y"' "echo 'sacct exempt: 913160|r14_j|COMPLETED'" \
  "echo '$RESL'" "echo '$RESL'" 'echo "GUARD CLEAR"' 'exit 0' > "$H/j-two.sh"
ok "$(runr R14j "$H/j-two.sh" 'cpu=0 gpu=0 pscratch=0 cfs=0')" 3 "R14j: two resource lines -> no ack"
ok "$(awk -F'\t' '$2 == "TERMINAL" && $4 == "913160:r14_j" { n++ } END { print n + 0 }' "$T/window-ledger.tsv")" 0 "R14j: refused before the sum (no TERMINAL row)"
ok "$(has_block ACK-COV2D-HARNESS-R14j)" no "R14j: no block left"; rm -f "$T/fenced-jobs.tsv"
ok "$(lock_present)" no "no lock left after R14"

echo "R15 (rev 11.1, the pilot-c smoke incident): the REAL guard runs under scheduler shims; a registered job PENDING on"
echo "     afterany is absent from the window listing but listed by -j: the ack CLEARs and its reserve is counted"
mkdir -p "$H/r15bin"
cat > "$H/r15bin/sacct" <<S
#!/bin/bash
case " \$* " in *" -j "*) cat "$H/r15-j.txt" ;; *) cat "$H/r15-win.txt" ;; esac
S
cat > "$H/r15bin/date" <<'S'
#!/bin/bash
if [ "$1" = -d ]; then /bin/date -v-14d +%Y-%m-%dT%H:%M:%S; else /bin/date "$@"; fi
S
printf '#!/bin/bash\necho stubuser\n' > "$H/r15bin/id"; printf '#!/bin/bash\necho stubhost\n' > "$H/r15bin/hostname"
printf '#!/bin/bash\nshift; exec "$@"\n' > "$H/r15bin/timeout"
cat > "$H/r15bin/iris" <<'S'
#!/bin/bash
cat <<'Q'
Project      Charged(user)    Allocated(user)     Charged    Allocated
---------  ---------------  -----------------  ----------  -----------
m3246               2640.6            10000.0     19946.9      20000.0
m3246_g             1331.1            90000.0    161590.8     180000.0
Q
S
cat > "$H/r15bin/showquota" <<'S'
#!/bin/bash
cat <<'Q'
+-------------+------------+-------------+----------------+------------+-------------+----------------+
| File system | Space used | Space quota | Space used (%) | Inode used | Inode quota | Inode used (%) |
+-------------+------------+-------------+----------------+------------+-------------+----------------+
|        home |   20.30GiB |    40.00GiB |          50.8% |    272.88K |       1.00M |          27.3% |
|    pscratch |   16.34TiB |    20.00TiB |          81.7% |      6.16M |      10.00M |          61.6% |
+-------------+------------+-------------+----------------+------------+-------------+----------------+
Q
S
cat > "$H/r15bin/cfsquota" <<'S'
#!/bin/bash
cat <<'Q'
Project                Usage(GiB) Quota(GiB) Usage(%)       Files  FileQuota Files(%)
m3246                 93183     102400         90       42155408    75000000          56
Q
S
chmod +x "$H/r15bin/"*
printf '#!/bin/bash\nPATH="%s:$PATH" exec bash -s "$1" "$2"\n' "$H/r15bin" > "$H/real-guard.sh"
rm -f "$T/fenced-jobs.tsv"
fakereg 915002 r15_repeat ACK-COV2D-HARNESS-R15x 'cpu=0 gpu=18000 pscratch=0 cfs=0'
: > "$H/r15-win.txt"; printf '915002|r15_repeat|PENDING\n' > "$H/r15-j.txt"
ok "$(runr R15a "$H/real-guard.sh" 'cpu=0 gpu=1 pscratch=0 cfs=0')" 0 "R15a: pending-on-dependency registered job listed only by -j: ack (18000+1 <= 18409.2)"
ok "$(/usr/bin/grep -c '^sacct exempt: 915002|r15_repeat|PENDING$' "$H/out-R15a.txt")" 1 "R15a: the real guard printed exactly one exempt row for the pair"
ok "$(has_block ACK-COV2D-HARNESS-R15a)" yes "R15a: block held"; rel ACK-COV2D-HARNESS-R15a >/dev/null
ok "$(runr R15b "$H/real-guard.sh" 'cpu=0 gpu=500 pscratch=0 cfs=0')" 3 "R15b: the same job's 18000 gpu reserve is counted (18000+500 > 18409.2)"
ok "$(has_block ACK-COV2D-HARNESS-R15b)" no "R15b: no block left"
ok "$(/usr/bin/grep -c '^GUARD CLEAR$' "$H/out-R15b.txt")" 1 "R15b: the guard itself CLEARed; the wrapper's sum refused"
ok "$(/usr/bin/grep -c 'did not parse' "$H/out-R15a.txt" "$H/out-R15b.txt" | awk -F: '{ n += $2 } END { print n + 0 }')" 0 "R15a-b: every balance parsed"
: > "$H/r15-j.txt"
ok "$(runr R15c "$H/real-guard.sh" 'cpu=0 gpu=0 pscratch=0 cfs=0')" 3 "R15c: a registered id absent from BOTH queries still refuses"
ok "$(/usr/bin/grep -c '^sacct no row for registry pair 915002:r15_repeat$' "$H/out-R15c.txt")" 1 "R15c: refused for the missing pair"
ok "$(has_block ACK-COV2D-HARNESS-R15c)" no "R15c: no block left"; rm -f "$T/fenced-jobs.tsv"
ok "$(lock_present)" no "no lock left after R15"
