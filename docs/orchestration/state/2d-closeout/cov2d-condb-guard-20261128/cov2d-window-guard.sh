#!/bin/bash
# cov2d window guard (director 2026-12-02, backup lock protocol). Wraps guard-main.sh (sha pinned below) with cov2d's
# half of the lock protocol that tools/backup.py (MINERvA-Agentic-Research 44b70ea5, backup.py cb420a8c, NerscGate +
# child_pgid marker) implements the other half of:
#   1. write my block into ~/.cov2d/window.lock (under the mutex; the file exists while any block does);
#   2. THEN read ~/.cov2d/backup-nersc.busy: absent, or a dead pid whose child_pgid (if any) has no live member ->
#      go on; a live pid or a live child group -> keep my block and wait up to 20 min for it to clear, else remove
#      my block and skip (exit 4); a malformed marker -> remove my block and refuse (exit 4);
#   3. run the guard over one ssh with a local 120 s wall, writing a NEW output file;
#   4. guard CLEAR and the reservations fit -> my block becomes HELD with launch_by_utc = min(guard utc + 1 h, CAP),
#      exit 0; anything else -> remove my block (no ack follows), exit 3.
# A HELD block is removed at END with cov2d-window-release.sh TOKEN. The backup writes its marker first and then reads
# the lock, so at least one side always sees the other. The backup never writes or expires the lock.
#
# Rev 11 (the director, 2026-12-09: parallel windows), r2 after the codex-school read (REVISE, 2026-12-09):
# - window.lock holds one 6-line block per window: token= lane= issued_utc= launch_by_utc= reserve= fence=, blocks
#   separated by one blank line, the file rewritten whole (temp file, rename) under the mutex. Until HELD my block's
#   first line is token=PENDING-<TOKEN>-<my pid>, so no launcher's `grep -qx token=<TOKEN>` and no release can use it;
#   the backup defers on the file's existence either way. Only HELD turns it into token=<TOKEN>. My cleanup removes
#   only my own PENDING-<TOKEN>-<pid> block. The file is deleted only when its last block goes.
# - The mutex is the directory window.mutex with an owner file holding the owner's pid; only the owner removes it, and
#   taking or dropping it runs with INT/TERM/HUP ignored (no half-taken mutex on a signal). A held mutex is waited on
#   for 30 s, never broken. A KILL mid-section leaves a stale mutex: every later ack refuses until it is cleared by hand.
# - Arguments: TOKEN LANE OUTFILE CAP_UTC RESERVE FENCE_OUT. RESERVE is 'cpu=<node-h> gpu=<node-h> pscratch=<GiB>
#   cfs=<GiB>'. FENCE_OUT is the package's fence output: a regular file with exactly one "RESULT:" line, and that line
#   is "RESULT: CLEAR". Its sha256 goes into the block (fence=), and release --register takes it from there.
# - The guard gets, as its argument 2, the registry pairs (fenced-jobs.tsv, written only by release --register)
#   registered in the last 14 days and not yet TERMINAL in the ledger. Each passed pair must come back as exactly one
#   "sacct exempt:" row, else no ack (a registered job with no accounting row is an anomaly).
# - Under the mutex: registry jobs the guard shows terminal are appended to the ledger (once each); then the sum. The
#   window is HELD only if, for every resource, balance - (every other block's reserve, PENDING blocks included, + one
#   reserve per registering token while any of its passed jobs is not shown terminal) - this reserve >= the floor, to
#   1e-6 (cpu 20 node-h, gpu 0, pscratch 50 GiB, cfs 5% of quota).
# r3/r4: tokens are single-use; OUTFILE is a new file outside ~/.cov2d, written through one fd; the sum reads the
#   registry and ledger afresh and refuses on any read error; signals are ignored from the HELD write to exit 0.
# - Every lock change is appended to window-ledger.tsv (OPEN, HELD, DROPPED; release writes REGISTER and RELEASE). A
#   failed ledger append refuses: no window is held that the audit's overlap set (cov2d_overlap_set.py) would miss.
# Usage: cov2d-window-guard.sh TOKEN LANE OUTFILE CAP_UTC RESERVE FENCE_OUT   (CAP_UTC like 2026-12-02T16:30:00Z)
# Test mode (harness only, never ssh): COV2D_TEST=1 with COV2D_TEST_HOME, COV2D_TEST_GUARD (a local stub run in
# place of the ssh), COV2D_TEST_WAIT and COV2D_TEST_POLL (seconds), optional COV2D_TEST_MUTEX_TRIES. Any COV2D_TEST_*
# without COV2D_TEST=1 refuses.
set -u
export LC_ALL=C
S=$(cd "$(dirname "$0")" && pwd)
GUARD=$S/guard-main.sh
GUARD_SHA=0e2e5155f6100c9e0420ceaa5bc9440551bf6daf6c94370b911d3c24a8532336
WAIT=1200
MUTEX_TRIES=60
POLL=15
FLOOR_CPU=20; FLOOR_GPU=0; FLOOR_PSCRATCH=50; FLOOR_CFS_FRAC=0.05
die() { echo "WINDOW GUARD REFUSED: $*"; exit 2; }
[ $# -eq 6 ] || die "usage: cov2d-window-guard.sh TOKEN LANE OUTFILE CAP_UTC RESERVE FENCE_OUT"
TOKEN=$1; LANE=$2; OUT=$3; CAP=$4; RESERVE=$5; FENCE=$6
RES_RE='^cpu=[0-9]+(\.[0-9]+)? gpu=[0-9]+(\.[0-9]+)? pscratch=[0-9]+(\.[0-9]+)? cfs=[0-9]+(\.[0-9]+)?$'
[[ $RESERVE =~ $RES_RE ]] || die "reserve '$RESERVE' is not 'cpu=N gpu=N pscratch=N cfs=N'"
[[ $TOKEN =~ ^ACK-COV2D-[A-Za-z0-9-]+$ ]] || die "token '$TOKEN' is not ACK-COV2D-<A-Za-z0-9->"
[[ $LANE =~ ^[a-z0-9-]+$ ]] || die "lane '$LANE' is not [a-z0-9-]+"
[[ $CAP =~ ^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$ ]] || die "cap '$CAP' is not YYYY-MM-DDTHH:MM:SSZ"
PATH_RE='^/[A-Za-z0-9._/@+-]+$'
[[ $OUT =~ $PATH_RE && $FENCE =~ $PATH_RE ]] || die "OUTFILE and FENCE_OUT must be absolute paths of [A-Za-z0-9._/@+-]"
case "/$OUT/" in */./*|*/../*) die "OUTFILE '$OUT' has a . or .. component" ;; esac   # r4: a symlink before .. would mislead the dir check
case "/$FENCE/" in */./*|*/../*) die "FENCE_OUT '$FENCE' has a . or .. component" ;; esac
[ -e "$OUT" ] || [ -L "$OUT" ] && die "$OUT exists"
[ -f "$FENCE" ] && [ ! -L "$FENCE" ] || die "fence output '$FENCE' is not a regular file"
# r4: the CLEAR check and the sha read ONE private copy, so the sha in the block is of bytes that were checked CLEAR
FCOPY=$(mktemp "${TMPDIR:-/tmp}/cov2d-fence.XXXXXXXX") || die "cannot make a temp copy of the fence output"
cp "$FENCE" "$FCOPY" || { rm -f "$FCOPY"; die "cannot copy the fence output"; }
[ "$(/usr/bin/grep -c '^RESULT:' "$FCOPY")" = 1 ] && [ "$(/usr/bin/grep -cx 'RESULT: CLEAR' "$FCOPY")" = 1 ] \
  || { rm -f "$FCOPY"; die "fence output '$FENCE' has no single 'RESULT: CLEAR' line"; }
FSHA=$(shasum -a 256 "$FCOPY" | cut -d' ' -f1); rm -f "$FCOPY"
[[ $FSHA =~ ^[0-9a-f]{64}$ ]] || die "fence sha256 failed"

TEST=0
if [ "${COV2D_TEST:-}" = 1 ]; then
  TEST=1
  D=${COV2D_TEST_HOME:?test mode needs COV2D_TEST_HOME}
  STUB=${COV2D_TEST_GUARD:?test mode needs COV2D_TEST_GUARD}
  WAIT=${COV2D_TEST_WAIT:?test mode needs COV2D_TEST_WAIT}
  POLL=${COV2D_TEST_POLL:?test mode needs COV2D_TEST_POLL}
  [[ $WAIT =~ ^[0-9]+$ && $POLL =~ ^[1-9][0-9]*$ ]] || die "test wait/poll not integers"
  MUTEX_TRIES=${COV2D_TEST_MUTEX_TRIES:-60}; [[ $MUTEX_TRIES =~ ^[1-9][0-9]*$ ]] || die "test mutex tries not an integer"
  mkdir -p "$D" || die "cannot make $D"
  [ "$(cd "$D" && pwd -P)" != "$(cd ~ && pwd -P)/.cov2d" ] || die "test home is the real ~/.cov2d"
else
  [ -z "$(env | /usr/bin/grep '^COV2D_TEST')" ] || die "COV2D_TEST_* set without COV2D_TEST=1"
  D=$HOME/.cov2d
fi
LOCK=$D/window.lock
BUSY=$D/backup-nersc.busy
MUTEX=$D/window.mutex
REGF=$D/fenced-jobs.tsv
LEDGER=$D/window-ledger.tsv
TMP=$D/window.lock.$$.tmp
PEND="PENDING-$TOKEN-$$"
# r3: OUTFILE never inside the state dir (it would overwrite the ledger, lock or registry)
OUTDIR=$(cd "$(dirname "$OUT")" 2>/dev/null && pwd -P) || die "OUTFILE's directory does not exist"
DREAL=$(mkdir -p "$D" && cd "$D" && pwd -P) || die "cannot resolve $D"
case "$OUTDIR/" in "$DREAL/"*) die "OUTFILE $OUT is inside the state dir $D" ;; esac
OUT=$OUTDIR/${OUT##*/}   # final: the physical directory, so a symlinked parent swapped later cannot move OUTFILE
[ -e "$OUT" ] || [ -L "$OUT" ] && die "$OUT exists"

got=$(shasum -a 256 "$GUARD" | cut -d' ' -f1)
[ "$got" = "$GUARD_SHA" ] || die "guard sha $got is not $GUARD_SHA"

now() { date -u +%FT%TZ; }
ISO='^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$'
plus1h() {  # fails closed: prints nothing and returns 1 unless both input and output are ISO UTC
  [[ $1 =~ $ISO ]] || return 1
  local r; r=$(TZ=UTC date -j -u -v+1H -f %Y-%m-%dT%H:%M:%SZ "$1" +%FT%TZ) || return 1
  [[ $r =~ $ISO ]] || return 1
  echo "$r"
}
capped() { if [[ $CAP < $1 ]]; then echo "$CAP"; else echo "$1"; fi; }
block() {  # $1 first-line token, $2 issued, $3 launch_by
  printf 'token=%s\nlane=%s\nissued_utc=%s\nlaunch_by_utc=%s\nreserve=%s\nfence=%s\n' "$1" "$LANE" "$2" "$3" "$RESERVE" "$FSHA"
}
ledger() { printf '%s\t%s\t%s\t%s\n' "$(now)" "$1" "$TOKEN" "$2" >> "$LEDGER"; }
regular() {  # absent, or a regular file that is not a symlink (final: awk reads a directory as empty, rc 0)
  { [ ! -e "$1" ] && [ ! -L "$1" ]; } || { [ -f "$1" ] && [ ! -L "$1" ]; }
}
# TERMINAL rows: "<utc> TERMINAL - <id>:<name>", exactly; any other TERMINAL row refuses (final)
TERMS='$2 == "TERMINAL" { if (NF != 4 || $4 !~ /^[0-9]+:[a-z0-9_]+$/) { bad = 1; exit } printf "%s ", $4 } END { exit bad }'

# Signals: INT/TERM/HUP end the script through on_exit (installed before any lock or mutex is touched).
MINE=0; HELD=0; WROTE=0; pid=""; wd=""; OTMP=""
SIGS='exit 130'
quiet() { trap '' INT TERM HUP; }
loud() { trap "$SIGS" INT TERM HUP; }
mutex_take() {  # mkdir is atomic; the owner file says whose it is; wait up to MUTEX_TRIES x 0.5 s, never break it
  local i=0
  while :; do
    quiet
    if mkdir "$MUTEX" 2>/dev/null; then
      if printf '%s\n' "$$" > "$MUTEX/owner"; then MINE=1; loud; return 0; fi
      rmdir "$MUTEX" 2>/dev/null; loud; return 1
    fi
    loud
    i=$((i + 1)); [ $i -le "$MUTEX_TRIES" ] || return 1; sleep 0.5
  done
}
mutex_drop() {  # only the owner removes it
  quiet
  if [ "$MINE" = 1 ] && [ "$(cat "$MUTEX/owner" 2>/dev/null)" = "$$" ]; then rm -f "$MUTEX/owner" && rmdir "$MUTEX"; fi
  MINE=0
  loud
}
VALID='BEGIN { RS = ""; FS = "\n" }
  { if (NF != 6 || $1 !~ /^token=(PENDING-)?ACK-COV2D-[A-Za-z0-9-]+$/ || $2 !~ /^lane=[a-z0-9-]+$/ ||
        $3 !~ /^issued_utc=/ || $4 !~ /^launch_by_utc=/ ||
        $5 !~ /^reserve=cpu=[0-9]+(\.[0-9]+)? gpu=[0-9]+(\.[0-9]+)? pscratch=[0-9]+(\.[0-9]+)? cfs=[0-9]+(\.[0-9]+)?$/ ||
        $6 !~ /^fence=[0-9a-f]+$/ || length($6) != 70) { bad = 1; exit }'
others() {  # every block except the one whose first line is token=$1, verbatim; fails if the lock is malformed
  [ -f "$LOCK" ] || return 0
  awk -v t="token=$1" "$VALID"'
      if ($1 != t) printf "%s\n\n", $0 }
    END { exit bad }' "$LOCK"
}
write_lock() {  # $1 = the other blocks (others() output), $2 = my block or ""; both empty deletes the lock
  if [ -z "$1" ] && [ -z "$2" ]; then rm -f "$LOCK"; return; fi
  local t=""
  [ -n "$1" ] && t="$1"$'\n'
  [ -n "$1" ] && [ -n "$2" ] && t="$t"$'\n'
  [ -n "$2" ] && t="$t$2"$'\n'
  printf '%s' "$t" > "$TMP" && mv -f "$TMP" "$LOCK" || { rm -f "$TMP"; return 1; }
}
release_mine() {  # remove only my own PENDING block; never a HELD one, never another wrapper's
  [ "$WROTE" = 1 ] || return 0
  mutex_take || { echo "WINDOW GUARD: mutex held; my block ($PEND) KEPT: clear it by hand"; return; }
  if [ -f "$LOCK" ] && /usr/bin/grep -qx "token=$PEND" "$LOCK"; then
    local o; o=$(others "$PEND") || { mutex_drop; echo "WINDOW GUARD: lock malformed; my block KEPT: clear it by hand"; return; }
    if write_lock "$o" ""; then
      echo "lock block removed ($PEND)"
      ledger DROPPED "-" || echo "WINDOW GUARD: ledger DROPPED append FAILED (token $TOKEN): the audit shows this window open"
    else
      echo "WINDOW GUARD: lock rewrite failed; my block KEPT: clear it by hand"
    fi
  fi
  mutex_drop
}
on_exit() {  # the guard's ssh must be gone BEFORE my block goes (director 12-02): else a backup leg could overlap it
  quiet
  [ -n "$OTMP" ] && rm -f "$OTMP"   # final: a signal between the link and its removal
  [ -n "$wd" ] && kill "$wd" 2>/dev/null
  local kids p i
  kids=$pid; [ -n "$kids" ] || kids=$(jobs -p)   # a signal between '&' and 'pid=$!' leaves pid empty
  for p in $kids; do
    kill -0 "$p" 2>/dev/null || continue
    kill "$p" 2>/dev/null
    i=0; while kill -0 "$p" 2>/dev/null && [ $i -lt 50 ]; do sleep 0.1; i=$((i + 1)); done
    kill -0 "$p" 2>/dev/null && { kill -9 "$p" 2>/dev/null; sleep 1; }
    if kill -0 "$p" 2>/dev/null; then
      echo "WINDOW GUARD: child pid $p survived TERM and KILL; block KEPT ($PEND): clear it by hand"; MINE_KEEP=1
    else
      echo "child pid $p stopped before the block was released"
    fi
  done
  [ "${MINE_KEEP:-0}" = 1 ] && { mutex_drop; return; }
  if [ "$MINE" = 1 ]; then mutex_drop; fi
  [ "$HELD" = 1 ] || release_mine
}
trap on_exit EXIT
loud

# 1. Under the mutex: refuse a token already present (HELD or PENDING); write my PENDING block; ledger OPEN.
mkdir -p "$D" && chmod 700 "$D" || die "cannot make $D"
ISSUED=$(now)
LB0=$(plus1h "$ISSUED") || die "cannot compute launch_by from '$ISSUED'"
mutex_take || die "the mutex $MUTEX stayed held (or could not be taken)"
if [ -f "$LOCK" ] && /usr/bin/grep -Eqx "token=$TOKEN|token=PENDING-$TOKEN-[0-9]+" "$LOCK"; then
  mutex_drop; die "token $TOKEN is already in $LOCK"
fi
regular "$LEDGER" && regular "$REGF" || { mutex_drop; die "$LEDGER or $REGF is not a regular file"; }
if [ -e "$LEDGER" ] || [ -L "$LEDGER" ]; then   # r4: a ledger read error refuses (it is not "token absent")
  awk -F'\t' -v t="$TOKEN" '$3 == t { f = 1 } END { exit !f }' "$LEDGER"; lr=$?
  case $lr in
    0) mutex_drop; die "token $TOKEN was used before (it is in $LEDGER): tokens are single-use" ;;
    1) ;;
    *) mutex_drop; die "cannot read $LEDGER (awk rc $lr)" ;;
  esac
fi
OTH=$(others "$PEND") || { mutex_drop; echo "WINDOW GUARD REFUSED: $LOCK is malformed:"; cat "$LOCK" 2>&1; exit 2; }
ledger OPEN "lane=$LANE reserve=$RESERVE fence=$FSHA" || { mutex_drop; die "ledger OPEN append failed: $LEDGER"; }
WROTE=1   # before the write: a signal right after the rename must still find and remove my PENDING block
write_lock "$OTH" "$(block "$PEND" "$ISSUED" "$(capped "$LB0")")" \
  || { ledger DROPPED "-"; mutex_drop; die "cannot write $LOCK"; }
mutex_drop
echo "lock block written $(now): $LOCK"; awk -v t="token=$PEND" 'BEGIN { RS = "" } $1 == t' "$LOCK" | sed 's/^/  /'

# 2. THEN the backup's busy marker.
busy_state() {  # prints absent | malformed | live <what> | stale <what>
  # Marker (backup.py 44b70ea5): pid=<backup pid>, start_utc=..., and child_pgid=<N> once a gated child exists.
  # Live if the pid runs OR, when child_pgid is present, its process group still has a member (an orphaned
  # ssh/scp/rsync of a killed backup). Stale only if neither. A pid line or child_pgid that is not all digits,
  # or more than one of either, is malformed (blocks).
  [ -e "$BUSY" ] || [ -L "$BUSY" ] || { echo absent; return; }
  local np ng p g
  np=$(/usr/bin/grep -c '^pid=' "$BUSY" 2>/dev/null); ng=$(/usr/bin/grep -c '^child_pgid=' "$BUSY" 2>/dev/null)
  p=$(sed -n 's/^pid=//p' "$BUSY" 2>/dev/null); g=$(sed -n 's/^child_pgid=//p' "$BUSY" 2>/dev/null)
  [ "$np" = 1 ] && [[ $p =~ ^[1-9][0-9]*$ ]] || { echo malformed; return; }
  case "$ng" in
    0) g="" ;;
    1) [[ $g =~ ^[1-9][0-9]*$ ]] && [ "$g" != 1 ] || { echo malformed; return; } ;;
    *) echo malformed; return ;;
  esac
  if ps -p "$p" >/dev/null 2>&1; then echo "live pid $p${g:+ (child_pgid $g)}"; return; fi
  if [ -n "$g" ] && kill -0 -- "-$g" 2>/dev/null; then echo "live child_pgid $g (pid $p dead)"; return; fi
  echo "stale pid $p dead${g:+, child_pgid $g empty}"
}
waited=0
while :; do
  b=$(busy_state)
  case "$b" in
    absent) echo "busy marker: absent"; break ;;
    malformed) echo "busy marker: MALFORMED:"; cat "$BUSY" 2>&1; echo "WINDOW SKIPPED: busy marker malformed"; exit 4 ;;
    stale*) echo "busy marker: $b (stale marker, ignored)"; break ;;
  esac
  if [ "$waited" -ge "$WAIT" ]; then
    echo "WINDOW SKIPPED: backup marker still $b after ${waited} s"; exit 4
  fi
  echo "busy marker: $b, waiting ($waited/$WAIT s)"
  sleep "$POLL"; waited=$((waited + POLL))
done

# 3. The guard, to a new output file, with the registry pairs (last 14 days, not TERMINAL in the ledger) as argument 2.
PAIR_RE='^([0-9]+:[a-z0-9_]+( [0-9]+:[a-z0-9_]+)*)?$'
CUT=$(TZ=UTC date -u -v-14d +%FT%TZ) && [[ $CUT =~ $ISO ]] || { echo "WINDOW GUARD: cannot compute the 14-day cut; no ack"; exit 3; }
ENDED_LEDGER=" "
regular "$LEDGER" && regular "$REGF" || { echo "WINDOW GUARD: $LEDGER or $REGF is not a regular file; no ack"; exit 3; }
if [ -e "$LEDGER" ]; then
  ENDED_LEDGER=" $(awk -F'\t' "$TERMS" "$LEDGER")" || { echo "WINDOW GUARD: ledger unreadable or a TERMINAL row malformed; no ack"; exit 3; }
fi
REGV='  # every registry row valid (8 fields, ack-grammar reserve), no id twice; else exit 1 (awk exits 2 if unreadable)
    NF != 8 || $1 !~ /^[0-9]+$/ || $2 !~ /^[a-z0-9_]+$/ || $3 !~ /^ACK-COV2D-[A-Za-z0-9-]+$/ || $4 !~ /^[0-9a-f]+$/ ||
      length($4) != 64 || $7 !~ /^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$/ ||
      $6 !~ /^cpu=[0-9]+(\.[0-9]+)? gpu=[0-9]+(\.[0-9]+)? pscratch=[0-9]+(\.[0-9]+)? cfs=[0-9]+(\.[0-9]+)?$/ { bad = 1; exit }
    ($1 in seen) { bad = 1; exit }
    { seen[$1] = 1 }'
REG=""
if [ -e "$REGF" ] || [ -L "$REGF" ]; then
  REG=$(awk -F'\t' -v cut="$CUT" -v e="$ENDED_LEDGER" "$REGV"'
    $7 >= cut && index(e, " " $1 ":" $2 " ") == 0 { printf "%s%s:%s", (n++ ? " " : ""), $1, $2 }
    END { exit bad }' "$REGF") || { echo "WINDOW GUARD: registry $REGF malformed or unreadable; no ack"; exit 3; }
fi
[[ $REG =~ $PAIR_RE ]] || { echo "WINDOW GUARD: registry pairs malformed: '$REG'; no ack"; exit 3; }
echo "registry pairs: ${REG:-none}"
# r4: OUT is made as a new regular file and never reopened by name for writing: a temp file in its directory, opened
# on fd 7, hard-linked to OUT (link(2) fails if any entry, a FIFO or symlink included, appeared there meanwhile).
# Every write goes to fd 7; before OUT is read back its inode must still be the temp file's.
OTMP=$(mktemp "$OUTDIR/.cov2d-out.XXXXXXXX") || { echo "WINDOW GUARD: cannot make a temp file in $OUTDIR; no ack"; exit 3; }
exec 7>>"$OTMP" 8<"$OTMP" || { rm -f "$OTMP"; echo "WINDOW GUARD: cannot open $OTMP; no ack"; exit 3; }   # final: read back through fd 8
OINO=$(stat -f %i "$OTMP") || { rm -f "$OTMP"; echo "WINDOW GUARD: cannot stat $OTMP; no ack"; exit 3; }
out_same() { [ -f "$OUT" ] && [ ! -L "$OUT" ] && [ "$(stat -f %i "$OUT" 2>/dev/null)" = "$OINO" ]; }
ln "$OTMP" "$OUT" 2>/dev/null && out_same || { rm -f "$OTMP"; echo "WINDOW GUARD: cannot create $OUT exclusively; no ack"; exit 3; }
rm -f "$OTMP"; OTMP=""
echo "local start $(now)" >&7
if [ "$TEST" = 1 ]; then
  bash "$STUB" "" "$REG" < "$GUARD" >&7 2>&1 &
else
  /usr/bin/ssh -o ControlPath=none -o BatchMode=yes -o ConnectTimeout=20 -o ServerAliveInterval=10 \
    -o ServerAliveCountMax=3 saul.nersc.gov bash -s "''" "'$REG'" < "$GUARD" >&7 2>&1 &
fi
pid=$!
( sleep 120 & sp=$!; trap 'kill $sp 2>/dev/null; exit 0' TERM   # final: the sleep ends with the watchdog
  wait $sp; kill -0 "$pid" 2>/dev/null && { echo "LOCAL WALL: killed ssh after 120 s" >&7; kill "$pid"; } ) >/dev/null 2>&1 &
wd=$!
wait "$pid"; rc=$?
kill "$wd" 2>/dev/null; wait "$wd" 2>/dev/null
pid=""; wd=""   # ssh and watchdog are done; nothing for on_exit to stop
echo "ssh rc $rc; local end $(now)" >&7
out_same || { echo "WINDOW GUARD: $OUT is no longer the file this wrapper wrote; no ack"; exit 3; }
OUTTXT=$(cat <&8) || { echo "WINDOW GUARD: cannot read back the guard output; no ack"; exit 3; }   # one read, by fd
printf '%s\n' "$OUTTXT"

# 4. CLEAR and the reservations fit -> HELD; anything else removes my block.
gutc=$(printf '%s\n' "$OUTTXT" | sed -n 's/^guard host=[^ ]* utc=\([0-9TZ:-]*\) .*/\1/p' | head -1)
if ! { [ "$rc" = 0 ] && [ "$(printf '%s\n' "$OUTTXT" | /usr/bin/grep -cx 'GUARD CLEAR')" = 1 ] && ! printf '%s\n' "$OUTTXT" | /usr/bin/grep -q '^LOCAL WALL' \
       && [[ $gutc =~ $ISO ]]; }; then
  echo "WINDOW GUARD NOT CLEAR (rc $rc, guard utc '${gutc}'); no ack"
  exit 3
fi
LB1=$(plus1h "$gutc") || { echo "WINDOW GUARD: cannot compute launch_by from '$gutc'"; exit 3; }
LB=$(capped "$LB1")
RESL=$(/usr/bin/grep -x 'resource cpu=[0-9.]* gpu=[0-9.]* pscratch_gib=[0-9.]* cfs_gib=[0-9.]* cfs_quota_gib=[0-9.]*' <<< "$OUTTXT")
[ "$(printf '%s\n' "$RESL" | /usr/bin/grep -c .)" = 1 ] || { echo "WINDOW GUARD: no single resource line; no ack"; exit 3; }
# Each passed pair must come back as exactly one exempt row; collect the terminal ones.
TERM_RE='^sacct exempt: ([0-9]+)\|([a-z0-9_]+)\|(BOOT_FAIL|CANCELLED|COMPLETED|DEADLINE|FAILED|NODE_FAIL|OUT_OF_MEMORY|PREEMPTED|TIMEOUT)( .*)?$'
ENDED=" "
for e in $REG; do
  n=$(/usr/bin/grep -c "^sacct exempt: ${e%%:*}|${e#*:}|" <<< "$OUTTXT")
  [ "$n" = 1 ] || { echo "WINDOW GUARD: registry pair $e came back as $n exempt rows (want 1); no ack"; exit 3; }
done
while IFS= read -r l; do
  [[ $l =~ $TERM_RE ]] || continue
  case " $REG " in *" ${BASH_REMATCH[1]}:${BASH_REMATCH[2]} "*) ENDED="$ENDED${BASH_REMATCH[1]}:${BASH_REMATCH[2]} " ;; esac
done <<< "$OUTTXT"
mutex_take || { echo "WINDOW GUARD: mutex held at the sum; no ack"; exit 3; }
for e in $ENDED; do  # under the mutex: TERMINAL once per pair
  awk -F'\t' -v p="$e" '$2 == "TERMINAL" && $4 == p { f = 1 } END { exit !f }' "$LEDGER" 2>/dev/null; r=$?
  case $r in   # final: 0 = already TERMINAL, 1 = not yet; a read error refuses (it would append a duplicate row)
    0) ;;
    1) printf '%s\t%s\t%s\t%s\n' "$(now)" TERMINAL - "$e" >> "$LEDGER" || { mutex_drop; echo "WINDOW GUARD: ledger TERMINAL append failed; no ack"; exit 3; } ;;
    *) mutex_drop; echo "WINDOW GUARD: ledger unreadable at the TERMINAL check (awk rc $r); no ack"; exit 3 ;;
  esac
done
OTH=$(others "$PEND") || { mutex_drop; echo "WINDOW GUARD: lock malformed at the sum; no ack"; exit 3; }
# One reserve per registering token while any of its jobs is not known terminal, from fresh reads of the ledger and the
# registry under the mutex: a row registered after the guard ran (so not passed to it) is counted (r3). A read error or
# a malformed row refuses (r4): an unread registry would under-count.
regular "$LEDGER" && regular "$REGF" || { mutex_drop; echo "WINDOW GUARD: $LEDGER or $REGF is not a regular file at the sum; no ack"; exit 3; }
LTERM=" $(awk -F'\t' "$TERMS" "$LEDGER")" || { mutex_drop; echo "WINDOW GUARD: ledger unreadable at the sum; no ack"; exit 3; }
JOBRES=""
if [ -e "$REGF" ] || [ -L "$REGF" ]; then
  # (every pair this guard showed terminal was appended as TERMINAL above, so the ledger read covers it)
  JOBRES=$(awk -F'\t' -v cut="$CUT" -v l="$LTERM" "$REGV"'
    $7 >= cut && !index(l, " " $1 ":" $2 " ") && !($3 in t) { t[$3] = 1; print "job " $6 }
    END { exit bad }' "$REGF") || { mutex_drop; echo "WINDOW GUARD: registry unreadable or malformed at the sum; no ack"; exit 3; }
fi
SUM=$( { printf '%s\n' "$RESL"; printf 'mine %s\n' "$RESERVE"; printf '%s\n' "$OTH" | sed -n 's/^reserve=/held /p'
         printf '%s\n' "$JOBRES"; } | awk \
  -v fc="$FLOOR_CPU" -v fg="$FLOOR_GPU" -v fp="$FLOOR_PSCRATCH" -v ff="$FLOOR_CFS_FRAC" '
  function kv(s, k,  n, a, i, b) { n = split(s, a, " "); for (i = 1; i <= n; i++) { split(a[i], b, "="); if (b[1] == k) return b[2] }
                                  bad = 1; return 0 }
  $1 == "resource" { bc = kv($0, "cpu"); bg = kv($0, "gpu"); bp = kv($0, "pscratch_gib"); bf = kv($0, "cfs_gib"); qf = kv($0, "cfs_quota_gib"); r++; next }
  $1 == "mine" || $1 == "held" || $1 == "job" {
    line = $2 " " $3 " " $4 " " $5
    if (NF != 5 || line !~ /^cpu=[0-9]+(\.[0-9]+)? gpu=[0-9]+(\.[0-9]+)? pscratch=[0-9]+(\.[0-9]+)? cfs=[0-9]+(\.[0-9]+)?$/) { bad = 1; next }
    c += kv(line, "cpu"); g += kv(line, "gpu"); p += kv(line, "pscratch"); f += kv(line, "cfs"); n[$1]++
    if ($1 == "mine") mz = (kv(line, "cpu") + kv(line, "gpu") + kv(line, "pscratch") + kv(line, "cfs") == 0)
    next }
  NF { bad = 1 }
  END { if (bad || r != 1 || n["mine"] != 1) { print "malformed"; exit 2 }
        printf "sum cpu=%.2f gpu=%.2f pscratch=%.2f cfs=%.2f (held %d, registry %d) vs balance cpu=%.1f gpu=%.1f pscratch=%.1f cfs=%.1f\n", c, g, p, f, n["held"], n["job"], bc, bg, bp, bf
        e = 1e-6   # tolerance only for the binary representation of decimal inputs
        if (bc - c < fc - e) { printf "short: cpu %.2f < floor %s\n", bc - c, fc; s = 1 }
        if (bg - g < fg - e) { printf "short: gpu %.2f < floor %s\n", bg - g, fg; s = 1 }
        if (bp - p < fp - e) { printf "short: pscratch %.2f < floor %s\n", bp - p, fp; s = 1 }
        if (bf - f < ff * qf - e) { printf "short: cfs %.2f < floor %.2f\n", bf - f, ff * qf; s = 1 }
        # final (director 2026-12-09, from Joseph): a STATUS-ONLY window (reserve all zero: sacct/squeue, no reads, no
        # submits, as its fence shows) uses nothing, so the floors do not refuse it; they bind the windows that reserve
        if (s && mz) { print "status-only window (zero reserve): the floors are not applied to it"; s = 0 }
        exit s }'); src=$?
printf '%s\n' "$SUM"
if [ "$src" != 0 ]; then mutex_drop; echo "WINDOW GUARD: reservations do not fit (rc $src); no ack"; exit 3; fi
SIGS=''; quiet   # r4: from here to exit 0 INT/TERM/HUP are ignored: no signal can leave a HELD block behind a non-0 exit
/usr/bin/grep -qx "token=$PEND" "$LOCK" || { mutex_drop; echo "WINDOW GUARD: my PENDING block is gone; no ack"; exit 3; }
ledger HELD "launch_by=$LB" || { mutex_drop; echo "WINDOW GUARD: ledger HELD append failed; no ack"; exit 3; }
write_lock "$OTH" "$(block "$TOKEN" "$ISSUED" "$LB")" || { mutex_drop; echo "WINDOW GUARD: lock rewrite failed; no ack"; exit 3; }
HELD=1
mutex_drop
echo "WINDOW HELD: token $TOKEN lane $LANE launch_by $LB reserve '$RESERVE' fence $FSHA; release at END: cov2d-window-release.sh $TOKEN"
exit 0
