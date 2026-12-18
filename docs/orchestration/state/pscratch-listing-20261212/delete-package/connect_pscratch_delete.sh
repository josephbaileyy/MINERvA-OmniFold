#!/bin/bash
# cov2d's pscratch cleanup DELETE connect (ops, under the director's DELETE GO). ONE ssh to a saul login node.
# EXCLUSIVE IN CODE: it refuses unless ~/.cov2d/window.lock holds exactly ONE block (HELD or PENDING blocks of any lane
# count), and that block is this token's own, lane cov2d, zero reserve, families=pscratch_delete. The remote side
# refuses unless the host is loginNN and HOME is exactly the expected home dir, then runs the job gates (squeue --all
# empty, and sacct with no unended job of ours: either refuses), then writes deleter.py + the pinned delete list + the
# listing roots + the prot list (shipped inside this script's stdin, base64) into a NEW private dir under HOME,
# re-checks their sha256, runs the deleter niced (self-deadline 4200 s), streams its outputs back base64, and removes
# the dir. MODE dry runs every gate and check and deletes nothing. cov2d never reads the NERSC cert.
# LOCAL GATE (director ruling 2a): before the ssh, local_gate.py (pinned) must pass: no recently changed origin/main
# file under docs/ or nd-unfolding/ names a shared/borrowing clone.
# EXCLUSIVE DURING THE RUN (director ruling 1): the remote script goes in over the ssh's stdin as ONE function that
# bash parses whole before it runs, so the rest of stdin is the deleter's. Before EACH root it may delete, the deleter
# prints "ASK <n> <path>"; this script re-reads the lock and answers GO only if the lock still holds exactly our one
# block and <n> <path> is that row of the delete list; else STOP (sticky). On STOP the deleter starts no further root
# and writes its receipt; this script fetches it and exits 7: release the window and report.
#
# Usage: connect_pscratch_delete.sh TOKEN OUTDIR MODE
#   TOKEN   the HELD rev 13 window (FAMILIES pscratch_delete, zero reserve), the only block in the lock
#   OUTDIR  a new absolute local directory
#   MODE    dry | delete | fixup-dry | fixup   (the fix-up modes ship fixup-list-16.tsv in place of the delete list)
# Exit: 0 = run fetched; 2 = refused locally before the connect; 3 = connect/remote failure (OUTDIR kept);
#       4 = the remote host/HOME gate refused; 5 = the remote job gate (squeue --all or sacct) refused;
#       7 = STOPPED by the EXCLUSIVE re-check during the run (outputs fetched; release the window and report);
#       8 = STOP-ON-FIRST: a root was INCOMPLETE (or, in a fix-up mode, not DELETED/FIXUP-DRY-OK); the deleter started
#           no further root (outputs fetched; release the window and report). ANY REFUSED row also exits 8, in every
#           mode, the borrowed-by-unknown and borrow-cycle pre-pass refusals included: such a run never reads as OK.
# showquota (NERSC, read-only) runs on the remote once before the deleter and once after; both outputs are streamed
# into console.txt and extracted to OUTDIR/showquota.txt.
set -u
export LC_ALL=C
die() { echo "PSDEL REFUSED: $*"; exit 2; }
[ $# -eq 3 ] || die "usage: connect_pscratch_delete.sh TOKEN OUTDIR MODE"
TOKEN=$1; OUTDIR=$2; MODE=$3
[[ $TOKEN =~ ^ACK-COV2D-[A-Z0-9-]+$ ]] || die "token '$TOKEN' malformed"
case $MODE in dry|delete|fixup-dry|fixup) ;; *) die "MODE '$MODE' is not dry, delete, fixup-dry or fixup" ;; esac
HERE=$(cd "$(dirname "$0")" && pwd -P) || die "cannot resolve the package dir"
DELETER_SHA=06a46dbddbdf7e8002d42b95823a5826c6f5ca8d75f0bedec1b869412eb17c02
GATE_SHA=ebc393680701a8b5c866b043eeb50996c7cb63c68f12a77fb03ba82e77885fb7
LIST_SHA=3af7b1e42b09fd99f3441896899801691f94331634bf9c144604085add321d0e
ROOTS_SHA=8283dbdd8792a6e16af6b019ee1603477130d0a83bf69d604c07d9654edec251
PROT_SHA=9de02274bd834d11e7113c92c101492dc0e5b7e9a5dd5e4b7c9e7dcc2cc96847
FIX_SHA=0b557a7b57c22d61d24d7d7eb9fa5ba6bef6b6038166b7fccace7ad13e50a532
TRACKED_SHA=a57edc94a110ad2ad010838f0224d2678fef054a3e5c5c590898fd58dfcc80ba
TEST=${COV2D_TEST:-0}
if [ "$TEST" = 1 ]; then
  HOMED=${COV2D_TEST_HOME:?}; REMOTE=${COV2D_TEST_REMOTE:?}; WALL=${COV2D_TEST_WALL:-60}; REPO=${COV2D_TEST_REPO:?}
else
  { [ -n "${COV2D_TEST_HOME:-}" ] || [ -n "${COV2D_TEST_REMOTE:-}" ] || [ -n "${COV2D_TEST_WALL:-}" ] || [ -n "${COV2D_TEST_REPO:-}" ]; } \
    && die "test variables set without COV2D_TEST=1"
  HOMED=$HOME; WALL=5100   # the deleter's 4200 s self-deadline + one 600 s rm + 300 s for connect, gates and fetch
  REPO=$(cd "$HERE/../../../../.." && pwd -P) || die "cannot resolve the repo top"
fi
LOCK=$HOMED/.cov2d/window.lock
lock_why() {   # prints OK only if the lock holds exactly ONE block and it is this token's cov2d zero-reserve pscratch_delete window
  local n b
  [ -f "$LOCK" ] && [ ! -L "$LOCK" ] || { echo "no window lock"; return; }
  n=$(awk 'BEGIN { RS = "" } END { print NR }' "$LOCK") || { echo "cannot read $LOCK"; return; }
  [ "$n" = 1 ] || { echo "EXCLUSIVE: $LOCK holds $n blocks; the delete runs only when its window is the only one open"; return; }
  b=$(awk -v t="token=$TOKEN" 'BEGIN { RS = "" } { n = split($0, l, "\n"); if (l[1] == t) { print; c++ } } END { exit c != 1 }' "$LOCK") \
    || { echo "EXCLUSIVE: the one block in $LOCK is not token $TOKEN"; return; }
  [ "$(printf '%s\n' "$b" | /usr/bin/grep -cx 'lane=cov2d')" = 1 ] || { echo "token $TOKEN is not a cov2d window"; return; }
  [ "$(printf '%s\n' "$b" | /usr/bin/grep -cx 'reserve=cpu=0 gpu=0 pscratch=0 cfs=0')" = 1 ] \
    || { echo "token $TOKEN is not a zero-reserve window"; return; }
  [ "$(printf '%s\n' "$b" | /usr/bin/grep -cx 'families=pscratch_delete')" = 1 ] \
    || { echo "token $TOKEN does not declare FAMILIES pscratch_delete"; return; }
  echo OK
}
why=$(lock_why)
[ "$why" = OK ] || die "$why"
case $OUTDIR in /*) ;; *) die "OUTDIR '$OUTDIR' is not absolute" ;; esac
[[ $OUTDIR =~ ^[A-Za-z0-9._/@+-]+$ ]] || die "OUTDIR '$OUTDIR' has characters outside [A-Za-z0-9._/@+-]"
case "/$OUTDIR/" in */./*|*/../*) die "OUTDIR '$OUTDIR' has a . or .. component" ;; esac
[ -e "$OUTDIR" ] || [ -L "$OUTDIR" ] && die "OUTDIR $OUTDIR exists"
PROT=$HERE/../dryrun-package/prot.txt
case $MODE in fixup-dry|fixup) LISTF=$HERE/fixup-list-16.tsv; LIST_PIN=$FIX_SHA ;; *) LISTF=$HERE/delete-list.tsv; LIST_PIN=$LIST_SHA ;; esac
for f in "$HERE/deleter.py" "$HERE/local_gate.py" "$HERE/delete-list.tsv" "$HERE/fixup-list-16.tsv" "$HERE/fixup-tracked.tsv" \
         "$HERE/listing-roots.tsv" "$PROT"; do
  [ -f "$f" ] && [ ! -L "$f" ] || die "$f is not a regular file"
done
[ "$(shasum -a 256 "$HERE/deleter.py" | cut -d' ' -f1)" = "$DELETER_SHA" ] || die "deleter.py is not $DELETER_SHA"
[ "$(shasum -a 256 "$HERE/delete-list.tsv" | cut -d' ' -f1)" = "$LIST_SHA" ] || die "the delete list is not $LIST_SHA"
[ "$(shasum -a 256 "$HERE/fixup-list-16.tsv" | cut -d' ' -f1)" = "$FIX_SHA" ] || die "the fix-up list is not $FIX_SHA"
[ "$(shasum -a 256 "$HERE/fixup-tracked.tsv" | cut -d' ' -f1)" = "$TRACKED_SHA" ] || die "the tracked list is not $TRACKED_SHA"
[ "$(shasum -a 256 "$LISTF" | cut -d' ' -f1)" = "$LIST_PIN" ] || die "the $MODE list is not $LIST_PIN"
[ "$(shasum -a 256 "$HERE/listing-roots.tsv" | cut -d' ' -f1)" = "$ROOTS_SHA" ] || die "the listing roots are not $ROOTS_SHA"
[ "$(shasum -a 256 "$PROT" | cut -d' ' -f1)" = "$PROT_SHA" ] || die "prot.txt is not $PROT_SHA"
[ "$(shasum -a 256 "$HERE/local_gate.py" | cut -d' ' -f1)" = "$GATE_SHA" ] || die "local_gate.py is not $GATE_SHA"
NROWS=$(awk 'END { print NR - 1 }' "$LISTF") || die "cannot count the list"
gate_out=$(/usr/bin/python3 -I -B "$HERE/local_gate.py" --repo "$REPO" 2>&1); grc=$?
printf '%s\n' "$gate_out"
[ "$grc" = 0 ] && [ "$(printf '%s\n' "$gate_out" | tail -n 1 | cut -c1-14)" = "LOCAL GATE OK:" ] || die "the local gate (rc $grc) did not pass"
mkdir "$OUTDIR" || die "cannot create $OUTDIR"
OUT=$OUTDIR/console.txt
set -o noclobber
: > "$OUT" || die "cannot create $OUT"

B_DEL=$(base64 < "$HERE/deleter.py" | tr -d '\n') || die "base64 deleter"
B_LIST=$(base64 < "$LISTF" | tr -d '\n') || die "base64 list"
B_TRK=$(base64 < "$HERE/fixup-tracked.tsv" | tr -d '\n') || die "base64 tracked"
B_ROOTS=$(base64 < "$HERE/listing-roots.tsv" | tr -d '\n') || die "base64 roots"
B_PROT=$(base64 < "$PROT" | tr -d '\n') || die "base64 prot"
for b in "$B_DEL" "$B_LIST" "$B_TRK" "$B_ROOTS" "$B_PROT"; do [[ $b =~ ^[A-Za-z0-9+/=]+$ ]] || die "a shipped file did not encode to plain base64"; done
REMOTE_BODY='set -u
unset PYTHONPATH PYTHONHOME
echo "psdel host=$(hostname -s) utc=$(date -u +%FT%TZ) mode=$MODE"
case "$(hostname -s)" in login[0-9][0-9]) ;; *) echo "REMOTE REFUSED: host $(hostname -s) is not loginNN"; exit 4 ;; esac
[ "$HOME" = /global/homes/j/josephrb ] || { echo "REMOTE REFUSED: HOME is not the expected home"; exit 4; }
echo "== squeue"
q=$(squeue --all -h -u josephrb -o "%i|%j|%T" 2>&1 < /dev/null); qrc=$?
printf "%s\n" "$q"
echo "== squeue rc $qrc"
[ "$qrc" = 0 ] || { echo "REMOTE REFUSED: squeue failed"; exit 5; }
[ -z "$q" ] || { echo "REMOTE REFUSED: a job of ours is pending or running"; exit 5; }
echo "== sacct"
since=$(date -d "14 days ago" +%Y-%m-%dT%H:%M:%S) || { echo "REMOTE REFUSED: date"; exit 5; }
sa=$(sacct -X -n -P -u josephrb -S "$since" -E now -o JobID,JobName,State 2>&1 < /dev/null); src=$?
printf "%s\n" "$sa"
echo "== sacct rc $src"
[ "$src" = 0 ] || { echo "REMOTE REFUSED: sacct failed"; exit 5; }
s=$(printf "%s\n" "$sa" | awk -F"|" "\$3 ~ /^(PENDING|RUNNING|REQUEUED|RESIZING|SUSPENDED|CONFIGURING|COMPLETING|SIGNALING|STAGE_OUT)/")
echo "== sacct unended: $(printf "%s" "$s" | awk "END { print NR }")"
[ -z "$s" ] || { echo "REMOTE REFUSED: sacct shows an unended job of ours"; exit 5; }
umask 077
T=$(mktemp -d "$HOME/.psdel.XXXXXX") || { echo "REMOTE REFUSED: mktemp"; exit 6; }
trap "rm -rf -- \"$T\"" EXIT
printf "%s\n" "$B_DEL" | base64 -d > "$T/deleter.py" || exit 6
printf "%s\n" "$B_LIST" | base64 -d > "$T/delete-list.tsv" || exit 6
printf "%s\n" "$B_ROOTS" | base64 -d > "$T/listing-roots.tsv" || exit 6
printf "%s\n" "$B_PROT" | base64 -d > "$T/prot.txt" || exit 6
printf "%s\n" "$B_TRK" | base64 -d > "$T/tracked.tsv" || exit 6
sums=$(sha256sum "$T/deleter.py" "$T/delete-list.tsv" "$T/listing-roots.tsv" "$T/prot.txt" "$T/tracked.tsv" | cut -c1-64 | paste -sd" " -)
echo "== shipped $sums"
[ "$sums" = "$WANT_SUMS" ] || { echo "REMOTE REFUSED: shipped sha256 mismatch"; exit 6; }
echo "== showquota before"
showquota < /dev/null 2>&1
echo "== showquota before rc $?"
nice -n 19 /usr/bin/python3 -I -B "$T/deleter.py" --root /pscratch/sd/j/josephrb --list "$T/delete-list.tsv" \
    --list-sha "$WANT_LIST" --roots "$T/listing-roots.tsv" --roots-sha "$WANT_ROOTS" --prot "$T/prot.txt" \
    --tracked "$T/tracked.tsv" --tracked-sha "$WANT_TRACKED" \
    --run-dir "$T" --out "$T/out" --cap-s 4200 --mode "$MODE" 2> "$T/deleter.stderr"
echo "== deleter rc $?"
echo "== showquota after"
showquota < /dev/null 2>&1
echo "== showquota after rc $?"
for f in deleter.stderr out/delete-receipt.tsv out/deleter.json; do
  echo "== file $f"; [ -f "$T/$f" ] && base64 < "$T/$f" | tr -d "\n"; echo; echo "== end $f"
done
echo "== end"'
REMOTE_SCRIPT="psdel_main() {
B_DEL='$B_DEL'
B_LIST='$B_LIST'
B_ROOTS='$B_ROOTS'
B_PROT='$B_PROT'
B_TRK='$B_TRK'
WANT_SUMS='$DELETER_SHA $LIST_PIN $ROOTS_SHA $PROT_SHA $TRACKED_SHA'
WANT_LIST='$LIST_PIN'
WANT_ROOTS='$ROOTS_SHA'
WANT_TRACKED='$TRACKED_SHA'
MODE='$MODE'
$REMOTE_BODY
}
psdel_main; exit \$?"
TO=$OUTDIR/.to-remote; FROM=$OUTDIR/.from-remote
mkfifo -m 600 "$TO" "$FROM" || die "cannot make the pipes"
echo "local start $(date -u +%FT%TZ) token=$TOKEN mode=$MODE" >> "$OUT"
if [ "$TEST" = 1 ]; then
  bash "$REMOTE" < "$TO" > "$FROM" 2>&1 &
else
  /usr/bin/ssh -o ControlPath=none -o BatchMode=yes -o ConnectTimeout=20 -o ServerAliveInterval=10 \
    -o ServerAliveCountMax=3 saul.nersc.gov bash -s < "$TO" > "$FROM" 2>&1 &
fi
pid=$!
( sleep "$WALL" & sp=$!; trap 'kill $sp 2>/dev/null; exit 0' TERM
  wait $sp; kill -0 "$pid" 2>/dev/null && { echo "LOCAL WALL: killed the connect after $WALL s" >> "$OUT"; kill "$pid"; } ) >/dev/null 2>&1 &
wd=$!
trap '' PIPE
exec 7>"$TO" 8<"$FROM"
printf '%s\n' "$REMOTE_SCRIPT" >&7
stop=""; asks=0
while IFS= read -r line <&8; do
  printf '%s\n' "$line" >> "$OUT"
  case $line in
    "ASK "*)
      asks=$((asks + 1)); n=${line#ASK }; n=${n%% *}; p=${line#ASK "$n" }
      if [ -z "$stop" ]; then
        why=$(lock_why)
        [ "$why" = OK ] || stop="$why"
      fi
      if [ -z "$stop" ] && ! awk -F'\t' -v n="$n" -v p="$p" 'NR > 1 && $1 == n && $3 == p { f = 1 } END { exit !f }' "$LISTF"; then
        stop="ASK $n $p is not that row of the delete list"
      fi
      [ -z "$stop" ] && [ "$asks" -gt "$NROWS" ] && stop="more ASKs ($asks) than delete-list rows ($NROWS)"
      if [ -z "$stop" ]; then
        echo GO >&7; echo "LOCAL ASK $n GO $(date -u +%FT%TZ)" >> "$OUT"
      else
        echo STOP >&7; echo "LOCAL ASK $n STOP $(date -u +%FT%TZ): $stop" >> "$OUT"
      fi ;;
  esac
done
exec 7>&- 8<&-
wait "$pid"; rc=$?
kill "$wd" 2>/dev/null; wait "$wd" 2>/dev/null
rm -f -- "$TO" "$FROM"
echo "connect rc $rc; asks $asks; local end $(date -u +%FT%TZ)" >> "$OUT"
[ "$rc" = 4 ] && { echo "PSDEL REMOTE HOST/HOME REFUSED: $OUT"; exit 4; }
[ "$rc" = 5 ] && { echo "PSDEL JOB GATE REFUSED: $OUT"; exit 5; }
for f in deleter.stderr out/delete-receipt.tsv out/deleter.json; do
  b=$(awk -v s="== file $f" -v e="== end $f" '$0 == s { on = 1; next } $0 == e { on = 0 } on' "$OUT")
  printf '%s\n' "$b" | base64 -d > "$OUTDIR/$(basename "$f")" 2>/dev/null || echo "decode failed: $f" >> "$OUT"
done
ok=1
[ "$rc" = 0 ] || ok=0
/usr/bin/grep -q '^LOCAL WALL' "$OUT" && ok=0
[ "$(/usr/bin/grep -cx '== end' "$OUT")" = 1 ] || ok=0
[ "$(/usr/bin/grep -cx '== deleter rc 0' "$OUT")" = 1 ] || ok=0
[ "$(/usr/bin/grep -cx '== squeue rc 0' "$OUT")" = 1 ] || ok=0
[ "$(/usr/bin/grep -cx '== sacct rc 0' "$OUT")" = 1 ] || ok=0
for f in delete-receipt.tsv deleter.json; do [ -s "$OUTDIR/$f" ] || ok=0; done
awk '$0 == "== showquota before" { on = 1 } on { print } $0 ~ /^== showquota before rc / { on = 0 }
     $0 == "== showquota after" { on2 = 1 } on2 { print } $0 ~ /^== showquota after rc / { on2 = 0 }' "$OUT" > "$OUTDIR/showquota.txt"
first=$(awk -F'\t' 'NR > 1 && ($3 == "INCOMPLETE" || $3 == "REFUSED" || ($3 == "NOT-STARTED" && index($4, "STOP-ON-FIRST:") == 1)) { c++ } END { print c + 0 }' "$OUTDIR/delete-receipt.tsv" 2>/dev/null)
if [ "${first:-0}" != 0 ] || /usr/bin/grep -q '"stop_kind": "first"' "$OUTDIR/deleter.json" 2>/dev/null; then
  echo "PSDEL STOP-ON-FIRST ($MODE; $first INCOMPLETE/REFUSED/stopped row(s); outputs fetched: $ok): $OUT; release the window and report"; exit 8
fi
if [ -n "$stop" ]; then echo "PSDEL STOPPED ($MODE, EXCLUSIVE: $stop; outputs fetched: $ok): $OUT; release the window and report"; exit 7; fi
if [ "$ok" = 1 ]; then echo "PSDEL OK ($MODE): $OUTDIR"; exit 0; fi
echo "PSDEL FAILED ($MODE, connect rc $rc): $OUT"; exit 3
