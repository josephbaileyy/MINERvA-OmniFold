#!/bin/bash
# cov2d's pscratch cleanup DELETE connect (ops, under the director's DELETE GO). ONE ssh to a saul login node.
# EXCLUSIVE IN CODE: it refuses unless ~/.cov2d/window.lock holds exactly ONE block (HELD or PENDING blocks of any lane
# count), and that block is this token's own, lane cov2d, zero reserve, families=pscratch_delete. The remote side
# refuses unless the host is loginNN and HOME is exactly the expected home dir, then runs the job gates (squeue --all
# empty, and sacct with no unended job of ours: either refuses), then writes deleter.py + the pinned delete list + the
# listing roots + the prot list (shipped inside this script's stdin, base64) into a NEW private dir under HOME,
# re-checks their sha256, runs the deleter niced (self-deadline 4200 s), streams its outputs back base64, and removes
# the dir. MODE dry runs every gate and check and deletes nothing. cov2d never reads the NERSC cert.
#
# Usage: connect_pscratch_delete.sh TOKEN OUTDIR MODE
#   TOKEN   the HELD rev 13 window (FAMILIES pscratch_delete, zero reserve), the only block in the lock
#   OUTDIR  a new absolute local directory
#   MODE    dry | delete
# Exit: 0 = run fetched; 2 = refused locally before the connect; 3 = connect/remote failure (OUTDIR kept);
#       4 = the remote host/HOME gate refused; 5 = the remote job gate (squeue --all or sacct) refused.
set -u
export LC_ALL=C
die() { echo "PSDEL REFUSED: $*"; exit 2; }
[ $# -eq 3 ] || die "usage: connect_pscratch_delete.sh TOKEN OUTDIR MODE"
TOKEN=$1; OUTDIR=$2; MODE=$3
[[ $TOKEN =~ ^ACK-COV2D-[A-Z0-9-]+$ ]] || die "token '$TOKEN' malformed"
case $MODE in dry|delete) ;; *) die "MODE '$MODE' is not dry or delete" ;; esac
HERE=$(cd "$(dirname "$0")" && pwd -P) || die "cannot resolve the package dir"
DELETER_SHA=1cfa9646525a267e20473919d4e01a1af09c82409f17caa647a7cea4d298a3fe
LIST_SHA=3bb2f950246627d7955212295586a1cde2de8b6c042bbe01620687d8b29e49e0
ROOTS_SHA=8283dbdd8792a6e16af6b019ee1603477130d0a83bf69d604c07d9654edec251
PROT_SHA=9de02274bd834d11e7113c92c101492dc0e5b7e9a5dd5e4b7c9e7dcc2cc96847
TEST=${COV2D_TEST:-0}
if [ "$TEST" = 1 ]; then
  HOMED=${COV2D_TEST_HOME:?}; REMOTE=${COV2D_TEST_REMOTE:?}; WALL=${COV2D_TEST_WALL:-60}
else
  { [ -n "${COV2D_TEST_HOME:-}" ] || [ -n "${COV2D_TEST_REMOTE:-}" ] || [ -n "${COV2D_TEST_WALL:-}" ]; } && die "test variables set without COV2D_TEST=1"
  HOMED=$HOME; WALL=5100   # the deleter's 4200 s self-deadline + one 600 s rm + 300 s for connect, gates and fetch
fi
LOCK=$HOMED/.cov2d/window.lock
[ -f "$LOCK" ] && [ ! -L "$LOCK" ] || die "no window lock"
nblk=$(awk 'BEGIN { RS = "" } END { print NR }' "$LOCK") || die "cannot read $LOCK"
[ "$nblk" = 1 ] || die "EXCLUSIVE: $LOCK holds $nblk blocks; the delete runs only when its window is the only one open"
blk=$(awk -v t="token=$TOKEN" 'BEGIN { RS = "" } { n = split($0, l, "\n"); if (l[1] == t) { print; c++ } } END { exit c != 1 }' "$LOCK") \
  || die "EXCLUSIVE: the one block in $LOCK is not token $TOKEN"
[ "$(printf '%s\n' "$blk" | /usr/bin/grep -cx 'lane=cov2d')" = 1 ] || die "token $TOKEN is not a cov2d window"
[ "$(printf '%s\n' "$blk" | /usr/bin/grep -cx 'reserve=cpu=0 gpu=0 pscratch=0 cfs=0')" = 1 ] \
  || die "token $TOKEN is not a zero-reserve window"
[ "$(printf '%s\n' "$blk" | /usr/bin/grep -cx 'families=pscratch_delete')" = 1 ] \
  || die "token $TOKEN does not declare FAMILIES pscratch_delete"
case $OUTDIR in /*) ;; *) die "OUTDIR '$OUTDIR' is not absolute" ;; esac
[[ $OUTDIR =~ ^[A-Za-z0-9._/@+-]+$ ]] || die "OUTDIR '$OUTDIR' has characters outside [A-Za-z0-9._/@+-]"
case "/$OUTDIR/" in */./*|*/../*) die "OUTDIR '$OUTDIR' has a . or .. component" ;; esac
[ -e "$OUTDIR" ] || [ -L "$OUTDIR" ] && die "OUTDIR $OUTDIR exists"
PROT=$HERE/../dryrun-package/prot.txt
for f in "$HERE/deleter.py" "$HERE/delete-list.tsv" "$HERE/listing-roots.tsv" "$PROT"; do
  [ -f "$f" ] && [ ! -L "$f" ] || die "$f is not a regular file"
done
[ "$(shasum -a 256 "$HERE/deleter.py" | cut -d' ' -f1)" = "$DELETER_SHA" ] || die "deleter.py is not $DELETER_SHA"
[ "$(shasum -a 256 "$HERE/delete-list.tsv" | cut -d' ' -f1)" = "$LIST_SHA" ] || die "the delete list is not $LIST_SHA"
[ "$(shasum -a 256 "$HERE/listing-roots.tsv" | cut -d' ' -f1)" = "$ROOTS_SHA" ] || die "the listing roots are not $ROOTS_SHA"
[ "$(shasum -a 256 "$PROT" | cut -d' ' -f1)" = "$PROT_SHA" ] || die "prot.txt is not $PROT_SHA"
mkdir "$OUTDIR" || die "cannot create $OUTDIR"
OUT=$OUTDIR/console.txt
set -o noclobber
: > "$OUT" || die "cannot create $OUT"

B_DEL=$(base64 < "$HERE/deleter.py" | tr -d '\n') || die "base64 deleter"
B_LIST=$(base64 < "$HERE/delete-list.tsv" | tr -d '\n') || die "base64 list"
B_ROOTS=$(base64 < "$HERE/listing-roots.tsv" | tr -d '\n') || die "base64 roots"
B_PROT=$(base64 < "$PROT" | tr -d '\n') || die "base64 prot"
for b in "$B_DEL" "$B_LIST" "$B_ROOTS" "$B_PROT"; do [[ $b =~ ^[A-Za-z0-9+/=]+$ ]] || die "a shipped file did not encode to plain base64"; done
REMOTE_BODY='set -u
unset PYTHONPATH PYTHONHOME
echo "psdel host=$(hostname -s) utc=$(date -u +%FT%TZ) mode=$MODE"
case "$(hostname -s)" in login[0-9][0-9]) ;; *) echo "REMOTE REFUSED: host $(hostname -s) is not loginNN"; exit 4 ;; esac
[ "$HOME" = /global/homes/j/josephrb ] || { echo "REMOTE REFUSED: HOME is not the expected home"; exit 4; }
echo "== squeue"
q=$(squeue --all -h -u josephrb -o "%i|%j|%T" 2>&1); qrc=$?
printf "%s\n" "$q"
echo "== squeue rc $qrc"
[ "$qrc" = 0 ] || { echo "REMOTE REFUSED: squeue failed"; exit 5; }
[ -z "$q" ] || { echo "REMOTE REFUSED: a job of ours is pending or running"; exit 5; }
echo "== sacct"
since=$(date -d "14 days ago" +%Y-%m-%dT%H:%M:%S) || { echo "REMOTE REFUSED: date"; exit 5; }
sa=$(sacct -X -n -P -u josephrb -S "$since" -E now -o JobID,JobName,State 2>&1); src=$?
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
sums=$(sha256sum "$T/deleter.py" "$T/delete-list.tsv" "$T/listing-roots.tsv" "$T/prot.txt" | cut -c1-64 | paste -sd" " -)
echo "== shipped $sums"
[ "$sums" = "$WANT_SUMS" ] || { echo "REMOTE REFUSED: shipped sha256 mismatch"; exit 6; }
nice -n 19 /usr/bin/python3 -I -B "$T/deleter.py" --root /pscratch/sd/j/josephrb --list "$T/delete-list.tsv" \
    --list-sha "$WANT_LIST" --roots "$T/listing-roots.tsv" --roots-sha "$WANT_ROOTS" --prot "$T/prot.txt" \
    --run-dir "$T" --out "$T/out" --cap-s 4200 --mode "$MODE" > "$T/deleter.stdout" 2> "$T/deleter.stderr"
echo "== deleter rc $?"
for f in deleter.stdout deleter.stderr out/delete-receipt.tsv out/deleter.json; do
  echo "== file $f"; [ -f "$T/$f" ] && base64 < "$T/$f" | tr -d "\n"; echo; echo "== end $f"
done
echo "== end"'
REMOTE_SCRIPT="B_DEL='$B_DEL'
B_LIST='$B_LIST'
B_ROOTS='$B_ROOTS'
B_PROT='$B_PROT'
WANT_SUMS='$DELETER_SHA $LIST_SHA $ROOTS_SHA $PROT_SHA'
WANT_LIST='$LIST_SHA'
WANT_ROOTS='$ROOTS_SHA'
MODE='$MODE'
$REMOTE_BODY"
echo "local start $(date -u +%FT%TZ) token=$TOKEN mode=$MODE" >> "$OUT"
if [ "$TEST" = 1 ]; then
  bash "$REMOTE" <<< "$REMOTE_SCRIPT" >> "$OUT" 2>&1 &
else
  /usr/bin/ssh -o ControlPath=none -o BatchMode=yes -o ConnectTimeout=20 -o ServerAliveInterval=10 \
    -o ServerAliveCountMax=3 saul.nersc.gov bash -s <<< "$REMOTE_SCRIPT" >> "$OUT" 2>&1 &
fi
pid=$!
( sleep "$WALL" & sp=$!; trap 'kill $sp 2>/dev/null; exit 0' TERM
  wait $sp; kill -0 "$pid" 2>/dev/null && { echo "LOCAL WALL: killed the connect after $WALL s" >> "$OUT"; kill "$pid"; } ) >/dev/null 2>&1 &
wd=$!
wait "$pid"; rc=$?
kill "$wd" 2>/dev/null; wait "$wd" 2>/dev/null
echo "connect rc $rc; local end $(date -u +%FT%TZ)" >> "$OUT"
[ "$rc" = 4 ] && { echo "PSDEL REMOTE HOST/HOME REFUSED: $OUT"; exit 4; }
[ "$rc" = 5 ] && { echo "PSDEL JOB GATE REFUSED: $OUT"; exit 5; }
for f in deleter.stdout deleter.stderr out/delete-receipt.tsv out/deleter.json; do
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
if [ "$ok" = 1 ]; then echo "PSDEL OK ($MODE): $OUTDIR"; exit 0; fi
echo "PSDEL FAILED ($MODE, connect rc $rc): $OUT"; exit 3
