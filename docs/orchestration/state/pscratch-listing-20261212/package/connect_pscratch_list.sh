#!/bin/bash
# cov2d's read-only pscratch listing connect (GO DIR-GO-PSCRATCHLIST-20261212; the director's ruling, Option B with
# conditions). ONE ssh to a saul login node. The remote side refuses unless the host is loginNN and HOME is exactly
# the expected home dir, then runs the squeue gate (condition (d): any pending/running job of ours refuses, its
# output kept), then writes lister.py + the prot list + the ancestor list (shipped inside this script's stdin, base64)
# into a NEW private dir under HOME, runs the lister niced with a 4800 s cap, streams its outputs back base64, and
# removes the dir. No pscratch file is opened by this script; it names no path but the user's pscratch dir and its home.
# cov2d never reads the NERSC cert:
# an expired cert fails the BatchMode ssh closed.
#
# Usage: connect_pscratch_list.sh TOKEN OUTDIR
#   TOKEN   a HELD rev 11+ window whose block reserves nothing (every reserve field 0)
#   OUTDIR  a new absolute local directory
# Exit: 0 = listing fetched; 2 = refused locally before the connect; 3 = connect/remote failure (OUTDIR kept);
#       5 = the remote squeue gate refused (a live job); 4 = the remote host/HOME gate refused.
set -u
export LC_ALL=C
die() { echo "PSLIST REFUSED: $*"; exit 2; }
[ $# -eq 2 ] || die "usage: connect_pscratch_list.sh TOKEN OUTDIR"
TOKEN=$1; OUTDIR=$2
[[ $TOKEN =~ ^ACK-COV2D-[A-Z0-9-]+$ ]] || die "token '$TOKEN' malformed"
HERE=$(cd "$(dirname "$0")" && pwd -P) || die "cannot resolve the package dir"
LISTER_SHA=ad8bb9c0113cd1a9a5b2bbb8589855289c3ef279f820d480fee814278cc4cbfe
PROT_SHA=9de02274bd834d11e7113c92c101492dc0e5b7e9a5dd5e4b7c9e7dcc2cc96847
ANC_SHA=9b3bc8c6fdf3dcc01edbbce8cc2c04f0b156dc0dadf9b8afd0b23f994b67fd82
TEST=${COV2D_TEST:-0}
if [ "$TEST" = 1 ]; then
  HOMED=${COV2D_TEST_HOME:?}; REMOTE=${COV2D_TEST_REMOTE:?}; WALL=${COV2D_TEST_WALL:-60}
else
  { [ -n "${COV2D_TEST_HOME:-}" ] || [ -n "${COV2D_TEST_REMOTE:-}" ] || [ -n "${COV2D_TEST_WALL:-}" ]; } && die "test variables set without COV2D_TEST=1"
  HOMED=$HOME; WALL=5400   # the lister's 4800 s cap + 600 s for connect, ancestor lstats, outputs, fetch, cleanup
fi
LOCK=$HOMED/.cov2d/window.lock
[ -f "$LOCK" ] && [ ! -L "$LOCK" ] || die "no window lock"
blk=$(awk -v t="token=$TOKEN" 'BEGIN { RS = "" } { n = split($0, l, "\n"); if (l[1] == t) { print; c++ } } END { exit c != 1 }' "$LOCK") \
  || die "token $TOKEN is not exactly one HELD block in $LOCK"
[ "$(printf '%s\n' "$blk" | /usr/bin/grep -cx 'reserve=cpu=0 gpu=0 pscratch=0 cfs=0')" = 1 ] \
  || die "token $TOKEN is not a zero-reserve window"
case $OUTDIR in /*) ;; *) die "OUTDIR '$OUTDIR' is not absolute" ;; esac
[[ $OUTDIR =~ ^[A-Za-z0-9._/@+-]+$ ]] || die "OUTDIR '$OUTDIR' has characters outside [A-Za-z0-9._/@+-]"
case "/$OUTDIR/" in */./*|*/../*) die "OUTDIR '$OUTDIR' has a . or .. component" ;; esac
[ -e "$OUTDIR" ] || [ -L "$OUTDIR" ] && die "OUTDIR $OUTDIR exists"
for f in lister.py prot.txt ancestors.txt; do
  [ -f "$HERE/$f" ] && [ ! -L "$HERE/$f" ] || die "$HERE/$f is not a regular file"
done
[ "$(shasum -a 256 "$HERE/lister.py" | cut -d' ' -f1)" = "$LISTER_SHA" ] || die "lister.py is not $LISTER_SHA"
[ "$(shasum -a 256 "$HERE/prot.txt" | cut -d' ' -f1)" = "$PROT_SHA" ] || die "prot.txt is not $PROT_SHA"
[ "$(shasum -a 256 "$HERE/ancestors.txt" | cut -d' ' -f1)" = "$ANC_SHA" ] || die "ancestors.txt is not $ANC_SHA"
mkdir "$OUTDIR" || die "cannot create $OUTDIR"
OUT=$OUTDIR/console.txt
set -o noclobber
: > "$OUT" || die "cannot create $OUT"

B_LISTER=$(base64 < "$HERE/lister.py" | tr -d '\n') || die "base64 lister"
B_PROT=$(base64 < "$HERE/prot.txt" | tr -d '\n') || die "base64 prot"
B_ANC=$(base64 < "$HERE/ancestors.txt" | tr -d '\n') || die "base64 ancestors"
for b in "$B_LISTER" "$B_PROT" "$B_ANC"; do [[ $b =~ ^[A-Za-z0-9+/=]+$ ]] || die "a shipped file did not encode to plain base64"; done
REMOTE_BODY='set -u
unset PYTHONPATH PYTHONHOME
echo "pslist host=$(hostname -s) utc=$(date -u +%FT%TZ)"
case "$(hostname -s)" in login[0-9][0-9]) ;; *) echo "REMOTE REFUSED: host $(hostname -s) is not loginNN"; exit 4 ;; esac
[ "$HOME" = /global/homes/j/josephrb ] || { echo "REMOTE REFUSED: HOME is not the expected home"; exit 4; }
echo "== squeue"
q=$(squeue -h -u josephrb -o "%i|%j|%T" 2>&1); qrc=$?
printf "%s\n" "$q"
echo "== squeue rc $qrc"
[ "$qrc" = 0 ] || { echo "REMOTE REFUSED: squeue failed"; exit 5; }
[ -z "$q" ] || { echo "REMOTE REFUSED: a job of ours is pending or running"; exit 5; }
umask 077
T=$(mktemp -d "$HOME/.pslist.XXXXXX") || { echo "REMOTE REFUSED: mktemp"; exit 6; }
trap "rm -rf -- \"$T\"" EXIT
printf "%s\n" "$B_LISTER" | base64 -d > "$T/lister.py" || exit 6
printf "%s\n" "$B_PROT" | base64 -d > "$T/prot.txt" || exit 6
printf "%s\n" "$B_ANC" | base64 -d > "$T/ancestors.txt" || exit 6
echo "== shipped $(sha256sum "$T/lister.py" "$T/prot.txt" "$T/ancestors.txt" | cut -c1-64 | paste -sd" " -)"
nice -n 19 /usr/bin/python3 -I -B "$T/lister.py" --root /pscratch/sd/j/josephrb --prot "$T/prot.txt" \
    --ancestors "$T/ancestors.txt" --cap-s 4800 --out "$T/out" > "$T/lister.stdout" 2> "$T/lister.stderr"
echo "== lister rc $?"
for f in lister.stdout lister.stderr out/listing.txt out/listing.json out/ancestors-atime.txt; do
  echo "== file $f"; [ -f "$T/$f" ] && base64 < "$T/$f" | tr -d "\n"; echo; echo "== end $f"
done
echo "== end"'
REMOTE_SCRIPT="B_LISTER='$B_LISTER'
B_PROT='$B_PROT'
B_ANC='$B_ANC'
$REMOTE_BODY"
echo "local start $(date -u +%FT%TZ) token=$TOKEN" >> "$OUT"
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
[ "$rc" = 4 ] && { echo "PSLIST REMOTE HOST/HOME REFUSED: $OUT"; exit 4; }
[ "$rc" = 5 ] && { echo "PSLIST SQUEUE GATE REFUSED: $OUT"; exit 5; }
# decode the streamed files
for f in lister.stdout lister.stderr out/listing.txt out/listing.json out/ancestors-atime.txt; do
  b=$(awk -v s="== file $f" -v e="== end $f" '$0 == s { on = 1; next } $0 == e { on = 0 } on' "$OUT")
  printf '%s\n' "$b" | base64 -d > "$OUTDIR/$(basename "$f")" 2>/dev/null || echo "decode failed: $f" >> "$OUT"
done
ok=1
[ "$rc" = 0 ] || ok=0
/usr/bin/grep -q '^LOCAL WALL' "$OUT" && ok=0
[ "$(/usr/bin/grep -cx '== end' "$OUT")" = 1 ] || ok=0
[ "$(/usr/bin/grep -cx '== lister rc 0' "$OUT")" = 1 ] || ok=0
[ "$(/usr/bin/grep -cx '== squeue rc 0' "$OUT")" = 1 ] || ok=0
for f in listing.txt listing.json ancestors-atime.txt; do [ -s "$OUTDIR/$f" ] || ok=0; done
if [ "$ok" = 1 ]; then echo "PSLIST OK: $OUTDIR"; exit 0; fi
echo "PSLIST FAILED (connect rc $rc): $OUT"; exit 3
