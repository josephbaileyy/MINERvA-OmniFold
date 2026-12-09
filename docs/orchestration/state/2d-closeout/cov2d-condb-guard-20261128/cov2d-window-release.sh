#!/bin/bash
# Release one cov2d window at END (rev 11, parallel windows): remove TOKEN's HELD block from ~/.cov2d/window.lock
# under the mutex; the lock goes when no block is left. With --register, the window's submitted jobs are also recorded
# as fenced (the director, 2026-12-09, condition (A)): only then may the guard exempt them while they run.
# Usage: cov2d-window-release.sh TOKEN
#        cov2d-window-release.sh TOKEN --register 'ID:NAME[ ID:NAME...]' --fence FENCE_OUT_FILE --out COMMIT:PATH
# A PENDING block (token=PENDING-...) is never released here: only its own wrapper removes it.
# --register refuses (nothing written, the block kept) unless:
#   FENCE_OUT_FILE is a regular file with exactly one "RESULT:" line, that line is "RESULT: CLEAR", and its sha256 is
#   the block's fence= sha (the fence the window was acked on); COMMIT is 40 hex, reachable from a remote-tracking ref
#   after a fetch, PATH is [A-Za-z0-9._/@+-]+, and COMMIT:PATH is a blob with, for every ID:NAME, one line holding
#   both ID and NAME as whole words; no ID is already in the registry or repeated (names may repeat).
# These evidence checks run before the mutex is taken. Under the mutex, in this order (each failure leaves the
# audit conservative: a job's reserve is never in neither the lock nor the registry): ledger REGISTER rows; the
# registry rows; the lock rewrite; ledger RELEASE (r4: the registry before the lock). Signals are ignored from the
# first write to the exit.
# Each job gets one registry row (8 tab-separated fields): id, name, token, fence sha256, COMMIT:PATH, the block's
# reserve, registered_utc, fence path. The guard sums one reserve per token while any of its jobs is not terminal.
# Exit: 0 released; 1 no lock; 2 refused (nothing changed); 5 the lock changed but a later record failed (fix by hand).
# Test mode: COV2D_TEST=1 with COV2D_TEST_HOME and COV2D_TEST_REPO (as cov2d-window-guard.sh).
set -u
export LC_ALL=C
die() { echo "RELEASE REFUSED: $*"; exit 2; }
late() { echo "RELEASE INCOMPLETE: $*"; exit 5; }
TOKEN=${1:-}
[[ $TOKEN =~ ^ACK-COV2D-[A-Za-z0-9-]+$ ]] || die "bad token '$TOKEN'"
shift
JOBS=""; FENCE=""; OUTREF=""
if [ $# -gt 0 ]; then
  [ $# -eq 6 ] && [ "$1" = --register ] && [ "$3" = --fence ] && [ "$5" = --out ] \
    || die "usage: cov2d-window-release.sh TOKEN [--register 'ID:NAME ...' --fence FILE --out COMMIT:PATH]"
  JOBS=$2; FENCE=$4; OUTREF=$6
  [[ $JOBS =~ ^[0-9]+:[a-z0-9_]+( [0-9]+:[a-z0-9_]+)*$ ]] || die "jobs '$JOBS' are not 'ID:NAME[ ID:NAME...]'"
fi
if [ "${COV2D_TEST:-}" = 1 ]; then D=${COV2D_TEST_HOME:?}; REPO=${COV2D_TEST_REPO:-/nonexistent}; else
  [ -z "$(env | /usr/bin/grep '^COV2D_TEST')" ] || die "COV2D_TEST_* set without COV2D_TEST=1"
  D=$HOME/.cov2d; REPO=/Users/josephbailey/local-research/MINERvA-OmniFold; fi
LOCK=$D/window.lock; MUTEX=$D/window.mutex; REGF=$D/fenced-jobs.tsv; LEDGER=$D/window-ledger.tsv
TMP=$D/window.lock.$$.tmp
now() { date -u +%FT%TZ; }
reg_has() {  # 0 = id $1 is in the registry, 1 = not (or no registry); a read error refuses (r4)
  [ -e "$REGF" ] || [ -L "$REGF" ] || return 1
  [ -f "$REGF" ] && [ ! -L "$REGF" ] || die "the registry $REGF is not a regular file"   # final: awk reads a directory as empty
  local r; awk -F'\t' -v i="$1" '$1 == i { f = 1 } END { exit !f }' "$REGF"; r=$?
  [ "$r" -le 1 ] || die "cannot read the registry $REGF (awk rc $r)"
  return $r
}
ledger() { printf '%s\t%s\t%s\t%s\n' "$(now)" "$1" "$TOKEN" "$2" >> "$LEDGER"; }
MINE=0
MUTEX_TRIES=60; [ "${COV2D_TEST:-}" = 1 ] && MUTEX_TRIES=${COV2D_TEST_MUTEX_TRIES:-60}
[[ $MUTEX_TRIES =~ ^[1-9][0-9]*$ ]] || die "mutex tries '$MUTEX_TRIES' not an integer"
quiet() { trap '' INT TERM HUP; }
loud() { trap 'exit 130' INT TERM HUP; }
mutex_take() {  # as cov2d-window-guard.sh: atomic mkdir + owner file, never broken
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
mutex_drop() {
  quiet
  if [ "$MINE" = 1 ] && [ "$(cat "$MUTEX/owner" 2>/dev/null)" = "$$" ]; then rm -f "$MUTEX/owner" && rmdir "$MUTEX"; fi
  MINE=0
  loud
}
trap mutex_drop EXIT
loud
VALID='BEGIN { RS = ""; FS = "\n" }
  { if (NF != 6 || $1 !~ /^token=(PENDING-)?ACK-COV2D-[A-Za-z0-9-]+$/ || $2 !~ /^lane=[a-z0-9-]+$/ ||
        $3 !~ /^issued_utc=/ || $4 !~ /^launch_by_utc=/ ||
        $5 !~ /^reserve=cpu=[0-9]+(\.[0-9]+)? gpu=[0-9]+(\.[0-9]+)? pscratch=[0-9]+(\.[0-9]+)? cfs=[0-9]+(\.[0-9]+)?$/ ||
        $6 !~ /^fence=[0-9a-f]+$/ || length($6) != 70) { bad = 1; exit }'
read_block() {  # sets BLOCK (my HELD block) and OTH (every other block); fails if malformed or mine is absent
  OTH=$(awk -v t="token=$TOKEN" "$VALID"'
      if ($1 != t) printf "%s\n\n", $0 }
    END { exit bad }' "$LOCK") || { echo "$LOCK is malformed"; return 1; }
  BLOCK=$(awk -v t="token=$TOKEN" 'BEGIN { RS = "" } $1 == t' "$LOCK")
  [ "$(printf '%s\n' "$BLOCK" | /usr/bin/grep -cx "token=$TOKEN")" = 1 ] || { echo "the lock holds no HELD block for token $TOKEN"; return 1; }
}
[ -f "$LOCK" ] || { echo "RELEASE: no lock at $LOCK"; exit 1; }
r=$(read_block) || die "$r"
read_block
printf '%s\n' "$BLOCK"
RES=$(printf '%s\n' "$BLOCK" | sed -n 's/^reserve=//p')
BFS=$(printf '%s\n' "$BLOCK" | sed -n 's/^fence=//p')

# Evidence, before the mutex.
ROWS=""
if [ -n "$JOBS" ]; then
  [[ $FENCE =~ ^/[A-Za-z0-9._/@+-]+$ ]] || die "fence path '$FENCE' is not an absolute path of [A-Za-z0-9._/@+-] (it goes in a TSV row)"
  [ -f "$FENCE" ] && [ ! -L "$FENCE" ] || die "fence output $FENCE is not a regular file"
  [ "$(/usr/bin/grep -c '^RESULT:' "$FENCE")" = 1 ] && [ "$(/usr/bin/grep -cx 'RESULT: CLEAR' "$FENCE")" = 1 ] \
    || die "fence output $FENCE has no single 'RESULT: CLEAR' line"
  FSHA=$(shasum -a 256 "$FENCE" | cut -d' ' -f1) && [[ $FSHA =~ ^[0-9a-f]{64}$ ]] || die "fence sha256"
  [ "$FSHA" = "$BFS" ] || die "fence output $FENCE is $FSHA, not the block's fence $BFS"
  C=${OUTREF%%:*}; P=${OUTREF#*:}
  [[ $C =~ ^[0-9a-f]{40}$ ]] && [[ $P =~ ^[A-Za-z0-9._/@+-]+$ ]] && [ "$C:$P" = "$OUTREF" ] \
    || die "out '$OUTREF' is not COMMIT(40 hex):PATH([A-Za-z0-9._/@+-]+)"
  git -C "$REPO" fetch -q origin || die "git fetch origin failed"
  [ -n "$(git -C "$REPO" branch -r --contains "$C" 2>/dev/null)" ] || die "commit $C is on no remote-tracking ref"
  [ "$(git -C "$REPO" cat-file -t "$C:$P" 2>/dev/null)" = blob ] || die "$C:$P is not a committed file"
  BODY=$(git -C "$REPO" show "$C:$P") || die "cannot read $C:$P"
  U=$(now); SEEN=" "
  for e in $JOBS; do
    id=${e%%:*}; nm=${e#*:}
    case "$SEEN" in *" $id "*) die "job id $id repeats in --register" ;; esac
    SEEN="$SEEN$id "
    printf '%s\n' "$BODY" | awk -v i="$id" -v n="$nm" '
      function w(s, x,  k, p, b, a) { k = 0   # every occurrence, at its position in the WHOLE line (r3)
        while ((p = index(substr(s, k + 1), x)) > 0) {
          p += k; b = p > 1 ? substr(s, p - 1, 1) : ""; a = substr(s, p + length(x), 1)
          if (b !~ /[A-Za-z0-9_]/ && a !~ /[A-Za-z0-9_]/) return 1
          k = p }
        return 0 }
      w($0, i) && w($0, n) { f = 1 } END { exit !f }' || die "$C:$P has no line naming both job id $id and name $nm"
    ! reg_has "$id" || die "job $id is already registered"
    ROWS="$ROWS$id	$nm	$TOKEN	$FSHA	$OUTREF	$RES	$U	$FENCE
"
  done
fi

# Under the mutex: the block again (it must be unchanged), then the four writes in order.
mutex_take || die "the mutex $MUTEX stayed held (or could not be taken)"
B0=$BLOCK
[ -f "$LOCK" ] || die "the lock vanished before the mutex"
r=$(read_block) || die "$r"
read_block
[ "$BLOCK" = "$B0" ] || die "my block changed between the checks and the mutex"
if [ -n "$ROWS" ]; then
  for e in $JOBS; do
    ! reg_has "${e%%:*}" || die "job ${e%%:*} was registered meanwhile"
  done
fi
quiet; trap '' INT TERM HUP   # r4: no signal between the writes below (mutex_drop's loud() is not called until EXIT)
loud() { :; }
if [ -n "$ROWS" ]; then
  for e in $JOBS; do ledger REGISTER "$e" || die "ledger REGISTER append failed: $LEDGER (lock and registry unchanged)"; done
  printf '%s' "$ROWS" >> "$REGF" && chmod 600 "$REGF" \
    || die "the registry append to $REGF failed: the block is kept (the ledger has REGISTER rows: the audit counts them)"
  echo "REGISTERED: $JOBS (fence $FSHA, out $OUTREF, reserve '$RES')"
fi
if [ -z "$OTH" ]; then
  rm -f "$LOCK" && [ ! -e "$LOCK" ] || { [ -n "$ROWS" ] && late "jobs registered but $LOCK not removed: the block is kept; release again WITHOUT --register"; die "cannot remove $LOCK (the block is kept)"; }
else
  printf '%s\n' "$OTH" > "$TMP" && mv -f "$TMP" "$LOCK" || { rm -f "$TMP"; [ -n "$ROWS" ] && late "jobs registered but the lock rewrite failed: the block is kept; release again WITHOUT --register"; die "lock rewrite failed (the block is kept)"; }
fi
ledger RELEASE "-" || late "the block is gone but ledger RELEASE failed: the audit shows token $TOKEN open"
echo "RELEASED $(now): token $TOKEN"
exit 0
