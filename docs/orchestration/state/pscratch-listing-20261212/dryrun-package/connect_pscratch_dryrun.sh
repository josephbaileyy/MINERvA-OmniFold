#!/bin/bash
# cov2d's read-only pscratch cleanup DRY RUN connect (ops, under the director's GO; Option B and atime terms as for the
# listing). ONE ssh to a saul login node. The remote side refuses unless the host is loginNN and HOME is exactly the
# expected home dir, then runs the job gates (squeue --all, and sacct for any unended job of ours: either refuses), then
# writes prober.py + the pinned candidate TSV + the prot list (shipped inside this script's stdin, base64) into a NEW
# private dir under HOME, re-checks their sha256, runs the prober niced (90 min cap, a per-root timeout), streams its
# outputs back base64, and removes the dir. Nothing is deleted, fetched or written outside that dir. cov2d never reads
# the NERSC cert: an expired cert fails the BatchMode ssh closed. The final verdicts come from finalize.py, run on the
# laptop afterwards (it fetches origin and checks each HEAD).
#
# Usage: connect_pscratch_dryrun.sh TOKEN OUTDIR
#   TOKEN   a HELD rev 11+ window whose block reserves nothing (every reserve field 0)
#   OUTDIR  a new absolute local directory
# Exit: 0 = probe fetched; 2 = refused locally before the connect; 3 = connect/remote failure (OUTDIR kept);
#       4 = the remote host/HOME gate refused; 5 = the remote job gate (squeue --all or sacct) refused.
set -u
export LC_ALL=C
die() { echo "PSDRY REFUSED: $*"; exit 2; }
[ $# -eq 2 ] || die "usage: connect_pscratch_dryrun.sh TOKEN OUTDIR"
TOKEN=$1; OUTDIR=$2
[[ $TOKEN =~ ^ACK-COV2D-[A-Z0-9-]+$ ]] || die "token '$TOKEN' malformed"
HERE=$(cd "$(dirname "$0")" && pwd -P) || die "cannot resolve the package dir"
PROBER_SHA=56049d4aef7f7c6f818acac4b0d560682095299bb9af6ff66f96f105ccb514e3
TSV_SHA=5012b10300b41cae1f5ab9705c964d01033908e12109b12df0eb6b2428f4f547
PROT_SHA=9de02274bd834d11e7113c92c101492dc0e5b7e9a5dd5e4b7c9e7dcc2cc96847
TEST=${COV2D_TEST:-0}
if [ "$TEST" = 1 ]; then
  HOMED=${COV2D_TEST_HOME:?}; REMOTE=${COV2D_TEST_REMOTE:?}; WALL=${COV2D_TEST_WALL:-60}
else
  { [ -n "${COV2D_TEST_HOME:-}" ] || [ -n "${COV2D_TEST_REMOTE:-}" ] || [ -n "${COV2D_TEST_WALL:-}" ]; } && die "test variables set without COV2D_TEST=1"
  HOMED=$HOME; WALL=6000   # the prober's 5400 s cap + 600 s for connect, gates, outputs, fetch, cleanup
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
for f in prober.py delete-candidates-slice-20261217.tsv prot.txt; do
  [ -f "$HERE/$f" ] && [ ! -L "$HERE/$f" ] || die "$HERE/$f is not a regular file"
done
[ "$(shasum -a 256 "$HERE/prober.py" | cut -d' ' -f1)" = "$PROBER_SHA" ] || die "prober.py is not $PROBER_SHA"
[ "$(shasum -a 256 "$HERE/delete-candidates-slice-20261217.tsv" | cut -d' ' -f1)" = "$TSV_SHA" ] || die "the TSV is not $TSV_SHA"
[ "$(shasum -a 256 "$HERE/prot.txt" | cut -d' ' -f1)" = "$PROT_SHA" ] || die "prot.txt is not $PROT_SHA"
mkdir "$OUTDIR" || die "cannot create $OUTDIR"
OUT=$OUTDIR/console.txt
set -o noclobber
: > "$OUT" || die "cannot create $OUT"

B_PROBER=$(base64 < "$HERE/prober.py" | tr -d '\n') || die "base64 prober"
B_TSV=$(base64 < "$HERE/delete-candidates-slice-20261217.tsv" | tr -d '\n') || die "base64 TSV"
B_PROT=$(base64 < "$HERE/prot.txt" | tr -d '\n') || die "base64 prot"
for b in "$B_PROBER" "$B_TSV" "$B_PROT"; do [[ $b =~ ^[A-Za-z0-9+/=]+$ ]] || die "a shipped file did not encode to plain base64"; done
REMOTE_BODY='set -u
unset PYTHONPATH PYTHONHOME
echo "psdry host=$(hostname -s) utc=$(date -u +%FT%TZ)"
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
T=$(mktemp -d "$HOME/.psdry.XXXXXX") || { echo "REMOTE REFUSED: mktemp"; exit 6; }
trap "rm -rf -- \"$T\"" EXIT
printf "%s\n" "$B_PROBER" | base64 -d > "$T/prober.py" || exit 6
printf "%s\n" "$B_TSV" | base64 -d > "$T/candidates.tsv" || exit 6
printf "%s\n" "$B_PROT" | base64 -d > "$T/prot.txt" || exit 6
sums=$(sha256sum "$T/prober.py" "$T/candidates.tsv" "$T/prot.txt" | cut -c1-64 | paste -sd" " -)
echo "== shipped $sums"
[ "$sums" = "$WANT_SUMS" ] || { echo "REMOTE REFUSED: shipped sha256 mismatch"; exit 6; }
nice -n 19 /usr/bin/python3 -I -B "$T/prober.py" --root /pscratch/sd/j/josephrb --tsv "$T/candidates.tsv" \
    --tsv-sha "$WANT_TSV" --prot "$T/prot.txt" --cap-s 5400 --per-root-s 300 --run-dir "$T" --out "$T/out" \
    > "$T/prober.stdout" 2> "$T/prober.stderr"
echo "== prober rc $?"
for f in prober.stdout prober.stderr out/probe.json out/probe.txt; do
  echo "== file $f"; [ -f "$T/$f" ] && base64 < "$T/$f" | tr -d "\n"; echo; echo "== end $f"
done
echo "== end"'
REMOTE_SCRIPT="B_PROBER='$B_PROBER'
B_TSV='$B_TSV'
B_PROT='$B_PROT'
WANT_SUMS='$PROBER_SHA $TSV_SHA $PROT_SHA'
WANT_TSV='$TSV_SHA'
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
[ "$rc" = 4 ] && { echo "PSDRY REMOTE HOST/HOME REFUSED: $OUT"; exit 4; }
[ "$rc" = 5 ] && { echo "PSDRY JOB GATE REFUSED: $OUT"; exit 5; }
for f in prober.stdout prober.stderr out/probe.json out/probe.txt; do
  b=$(awk -v s="== file $f" -v e="== end $f" '$0 == s { on = 1; next } $0 == e { on = 0 } on' "$OUT")
  printf '%s\n' "$b" | base64 -d > "$OUTDIR/$(basename "$f")" 2>/dev/null || echo "decode failed: $f" >> "$OUT"
done
ok=1
[ "$rc" = 0 ] || ok=0
/usr/bin/grep -q '^LOCAL WALL' "$OUT" && ok=0
[ "$(/usr/bin/grep -cx '== end' "$OUT")" = 1 ] || ok=0
[ "$(/usr/bin/grep -cx '== prober rc 0' "$OUT")" = 1 ] || ok=0
[ "$(/usr/bin/grep -cx '== squeue rc 0' "$OUT")" = 1 ] || ok=0
[ "$(/usr/bin/grep -cx '== sacct rc 0' "$OUT")" = 1 ] || ok=0
for f in probe.json probe.txt; do [ -s "$OUTDIR/$f" ] || ok=0; done
if [ "$ok" = 1 ]; then echo "PSDRY OK: $OUTDIR (next: finalize.py)"; exit 0; fi
echo "PSDRY FAILED (connect rc $rc): $OUT"; exit 3
