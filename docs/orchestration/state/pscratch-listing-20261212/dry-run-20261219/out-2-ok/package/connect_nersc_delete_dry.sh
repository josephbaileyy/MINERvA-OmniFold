#!/bin/bash
# connect_nersc_delete_dry.sh -- ONE ssh to a saul login node that runs nersc_delete.sh --dry (measure only).
# Based on connect_pscratch_delete.sh 9c7b53ee (round 4). DIR-GO-NERSC-DELETE-DRY-20261219 / DIR-RULING-NERSC-LISTING-MASK-1219
# / DIR-RULING-NERSC-KEEPLIST-PROT-1219 (ops 2026-12-19).
#
# DRY IS HARD-CODED: the remote command line is fixed text ending in "--dry"; there is no mode argument and no flag
# that can reach nersc_delete.sh's rm (test_connect_nersc_delete_dry.sh checks the text and the argv the remote sees).
# Refuses locally (exit 2, before any ssh) unless:
#   - the cov2d window lock holds exactly ONE block: this token's, lane=cov2d, zero reserve, families=pscratch_delete;
#   - nersc_delete.sh, the list and the keep list match their pinned sha256;
#   - cov2d's PROTECTED-CHECK receipt is a regular local file whose content has the exact line
#     "PROTECTED-CHECK PASS list_sha256=<the pinned list sha>".
# --check-only: every local check above, then exit 0 before mkdir, pipes or ssh.
# Remote: refuses unless host is loginNN and HOME is the expected home; records squeue/sacct (record only: the dry
# deletes nothing); writes the 4 files into a NEW private dir under HOME (mode 077), re-checks their sha256, runs
#   bash nersc_delete.sh <list> <list_sha> <receipt> <keep> <keep_sha> --dry
# niced, streams its stdout/stderr back base64, then removes the dir and prints "== absent-after OK" only if it is gone.
# Local OUT: OUTDIR/console.txt (everything the remote printed, plus local lines), OUTDIR/dry-stdout.tsv and
# OUTDIR/dry-stderr.txt (decoded). The OUT is committed unread by cov2d's rule; ops reads only dry-stdout.tsv's numbers.
#
# Usage: connect_nersc_delete_dry.sh TOKEN OUTDIR [--check-only]
# Exit: 0 dry fetched; 2 refused locally; 3 connect/remote failure; 4 remote host/HOME refused; 6 shipped sha mismatch.
set -u
export LC_ALL=C
die() { echo "NSDEL-DRY REFUSED: $*"; exit 2; }
[ $# -eq 2 ] || { [ $# -eq 3 ] && [ "$3" = "--check-only" ]; } || die "usage: connect_nersc_delete_dry.sh TOKEN OUTDIR [--check-only]"
TOKEN=$1; OUTDIR=$2; CHECK=0; [ $# -eq 3 ] && CHECK=1
[[ $TOKEN =~ ^ACK-COV2D-[A-Z0-9-]+$ ]] || die "token '$TOKEN' malformed"
HERE=$(cd "$(dirname "$0")" && pwd -P) || die "cannot resolve the package dir"
SCRIPT_SHA=246976df7156bbcfc5ec44390ba0a1bd9993d31797fd2e4b2a842839ea2697e4
LIST_SHA=0174fda4c1829bf62c9f527e95024bf6fc01ce2cdf23c9e2afc753da362034c9
KEEP_SHA=16d948980c7854fd5ac9a35f4f41f008686d57893f34f64a6233d83936ab0a0e
SCRIPT=$HERE/nersc_delete.sh; LISTF=$HERE/dry-list-20261219.txt; KEEPF=$HERE/keep-list.txt
RECEIPT=$HERE/protected-check-cov2d-20261219.txt
TEST=${NSDEL_TEST:-0}
if [ "$TEST" = 1 ]; then
  HOMED=${NSDEL_TEST_HOME:?}; REMOTE=${NSDEL_TEST_REMOTE:?}; WALL=${NSDEL_TEST_WALL:-60}
  EXP_HOME=${NSDEL_TEST_EXP_HOME:?}; HOSTRE=${NSDEL_TEST_HOSTRE:?}
  SCRIPT_SHA=${NSDEL_TEST_SCRIPT_SHA:-$SCRIPT_SHA}; LIST_SHA=${NSDEL_TEST_LIST_SHA:-$LIST_SHA}; KEEP_SHA=${NSDEL_TEST_KEEP_SHA:-$KEEP_SHA}
  SCRIPT=${NSDEL_TEST_SCRIPT:-$SCRIPT}; LISTF=${NSDEL_TEST_LIST:-$LISTF}; KEEPF=${NSDEL_TEST_KEEP:-$KEEPF}; RECEIPT=${NSDEL_TEST_RECEIPT:-$RECEIPT}
else
  env | /usr/bin/grep -q '^NSDEL_TEST_' && die "test variables set without NSDEL_TEST=1"
  HOMED=$HOME; WALL=1800; EXP_HOME=/global/homes/j/josephrb; HOSTRE='^login[0-9][0-9]$'
fi
LOCK=$HOMED/.cov2d/window.lock
lock_why() {   # OK only if the lock holds exactly ONE block and it is this token's cov2d zero-reserve pscratch_delete window
  local n b
  [ -f "$LOCK" ] && [ ! -L "$LOCK" ] || { echo "no window lock"; return; }
  n=$(awk 'BEGIN { RS = "" } END { print NR }' "$LOCK") || { echo "cannot read the lock"; return; }
  [ "$n" = 1 ] || { echo "EXCLUSIVE: the lock holds $n blocks"; return; }
  b=$(awk -v t="token=$TOKEN" 'BEGIN { RS = "" } { n = split($0, l, "\n"); if (l[1] == t) { print; c++ } } END { exit c != 1 }' "$LOCK") \
    || { echo "EXCLUSIVE: the one block is not token $TOKEN"; return; }
  [ "$(printf '%s\n' "$b" | /usr/bin/grep -cx 'lane=cov2d')" = 1 ] || { echo "token $TOKEN is not a cov2d window"; return; }
  [ "$(printf '%s\n' "$b" | /usr/bin/grep -cx 'reserve=cpu=0 gpu=0 pscratch=0 cfs=0')" = 1 ] || { echo "token $TOKEN is not zero-reserve"; return; }
  [ "$(printf '%s\n' "$b" | /usr/bin/grep -cx 'families=pscratch_delete')" = 1 ] || { echo "token $TOKEN does not declare families=pscratch_delete"; return; }
  echo OK
}
why=$(lock_why); [ "$why" = OK ] || die "$why"
for f in "$SCRIPT" "$LISTF" "$KEEPF" "$RECEIPT"; do [ -f "$f" ] && [ ! -L "$f" ] || die "$(basename "$f") is not a regular file"; done
[ "$(sha256sum < "$SCRIPT" | cut -d' ' -f1)" = "$SCRIPT_SHA" ] || die "nersc_delete.sh is not $SCRIPT_SHA"
[ "$(sha256sum < "$LISTF" | cut -d' ' -f1)" = "$LIST_SHA" ] || die "the list is not $LIST_SHA"
[ "$(sha256sum < "$KEEPF" | cut -d' ' -f1)" = "$KEEP_SHA" ] || die "the keep list is not $KEEP_SHA"
/usr/bin/grep -qxF "PROTECTED-CHECK PASS list_sha256=$LIST_SHA" "$RECEIPT" || die "the receipt has no PROTECTED-CHECK PASS line for list $LIST_SHA"
RCPT_SHA=$(sha256sum < "$RECEIPT" | cut -d' ' -f1)
case $OUTDIR in /*) ;; *) die "OUTDIR is not absolute" ;; esac
[[ $OUTDIR =~ ^[A-Za-z0-9._/@+-]+$ ]] || die "OUTDIR has characters outside [A-Za-z0-9._/@+-]"
case "/$OUTDIR/" in */./*|*/../*) die "OUTDIR has a . or .. component" ;; esac
{ [ -e "$OUTDIR" ] || [ -L "$OUTDIR" ]; } && die "OUTDIR exists"
if [ $CHECK = 1 ]; then echo "NSDEL-DRY CHECK-ONLY OK: lock $TOKEN, script $SCRIPT_SHA, list $LIST_SHA, keep $KEEP_SHA, receipt $RCPT_SHA (no ssh)"; exit 0; fi
mkdir "$OUTDIR" || die "cannot create OUTDIR"
OUT=$OUTDIR/console.txt; set -o noclobber; : > "$OUT" || die "cannot create console.txt"
b64() { base64 < "$1" | tr -d '\n'; }
B_S=$(b64 "$SCRIPT"); B_L=$(b64 "$LISTF"); B_K=$(b64 "$KEEPF"); B_R=$(b64 "$RECEIPT")
for b in "$B_S" "$B_L" "$B_K" "$B_R"; do [[ $b =~ ^[A-Za-z0-9+/=]+$ ]] || die "a shipped file did not encode to plain base64"; done
# The remote body is FIXED TEXT: the only nersc_delete.sh invocation below ends in a literal --dry.
REMOTE_BODY='set -u
unset PYTHONPATH PYTHONHOME
h=$(hostname -s); echo "nsdel-dry host=$h utc=$(date -u +%FT%TZ)"
[[ $h =~ $HOSTRE ]] || { echo "REMOTE REFUSED: host is not a login node"; exit 4; }
[ "$HOME" = "$EXP_HOME" ] || { echo "REMOTE REFUSED: HOME is not the expected home"; exit 4; }
echo "== squeue (record only)"; squeue -h -u josephrb -o "%i|%j|%T" < /dev/null 2>&1; echo "== squeue rc $?"
umask 077
T=$(mktemp -d "$HOME/.nsdel-dry.XXXXXX") || { echo "REMOTE REFUSED: mktemp"; exit 6; }
trap "rm -rf -- \"$T\"" EXIT
printf "%s\n" "$B_S" | base64 -d > "$T/nersc_delete.sh" || exit 6
printf "%s\n" "$B_L" | base64 -d > "$T/list.txt" || exit 6
printf "%s\n" "$B_K" | base64 -d > "$T/keep.txt" || exit 6
printf "%s\n" "$B_R" | base64 -d > "$T/receipt.txt" || exit 6
sums=$(sha256sum "$T/nersc_delete.sh" "$T/list.txt" "$T/keep.txt" "$T/receipt.txt" | cut -c1-64 | paste -sd" " -)
echo "== shipped $sums"
[ "$sums" = "$WANT_SUMS" ] || { echo "REMOTE REFUSED: shipped sha256 mismatch"; exit 6; }
echo "== showquota"; showquota < /dev/null 2>&1; echo "== showquota rc $?"
nice -n 19 bash "$T/nersc_delete.sh" "$T/list.txt" "$WANT_LIST" "$T/receipt.txt" "$T/keep.txt" "$WANT_KEEP" --dry > "$T/stdout" 2> "$T/stderr"
echo "== nersc_delete --dry rc $?"
for f in stdout stderr; do echo "== file $f"; base64 < "$T/$f" | tr -d "\n"; echo; echo "== end $f"; done
rm -rf -- "$T"; trap - EXIT
if [ -e "$T" ]; then echo "== absent-after FAILED"; else echo "== absent-after OK"; fi
echo "== end"'
REMOTE_SCRIPT="nsdel_main() {
B_S='$B_S'
B_L='$B_L'
B_K='$B_K'
B_R='$B_R'
WANT_SUMS='$SCRIPT_SHA $LIST_SHA $KEEP_SHA $RCPT_SHA'
WANT_LIST='$LIST_SHA'
WANT_KEEP='$KEEP_SHA'
EXP_HOME='$EXP_HOME'
HOSTRE='$HOSTRE'
$REMOTE_BODY
}
nsdel_main; exit \$?"
echo "local start $(date -u +%FT%TZ) token=$TOKEN mode=dry(hard-coded)" >> "$OUT"
if [ "$TEST" = 1 ]; then
  printf '%s\n' "$REMOTE_SCRIPT" | timeout "$WALL" bash "$REMOTE" >> "$OUT" 2>&1; rc=$?
else
  printf '%s\n' "$REMOTE_SCRIPT" | timeout "$WALL" /usr/bin/ssh -o ControlPath=none -o BatchMode=yes -o ConnectTimeout=20 \
    -o ServerAliveInterval=10 -o ServerAliveCountMax=3 saul.nersc.gov bash -s >> "$OUT" 2>&1; rc=$?
fi
echo "connect rc $rc; local end $(date -u +%FT%TZ)" >> "$OUT"
[ "$rc" = 4 ] && { echo "NSDEL-DRY REMOTE HOST/HOME REFUSED: $OUT"; exit 4; }
[ "$rc" = 6 ] && { echo "NSDEL-DRY SHIPPED SHA MISMATCH: $OUT"; exit 6; }
for f in stdout stderr; do
  awk -v s="== file $f" -v e="== end $f" '$0 == s { on = 1; next } $0 == e { on = 0 } on' "$OUT" | base64 -d > "$OUTDIR/dry-$f.tmp" 2>/dev/null \
    || echo "decode failed: $f" >> "$OUT"
done
mv "$OUTDIR/dry-stdout.tmp" "$OUTDIR/dry-stdout.tsv" 2>/dev/null; mv "$OUTDIR/dry-stderr.tmp" "$OUTDIR/dry-stderr.txt" 2>/dev/null
ok=1
[ "$rc" = 0 ] || ok=0
[ "$(/usr/bin/grep -cx '== end' "$OUT")" = 1 ] || ok=0
[ "$(/usr/bin/grep -cx '== nersc_delete --dry rc 0' "$OUT")" = 1 ] || ok=0
[ "$(/usr/bin/grep -cx '== absent-after OK' "$OUT")" = 1 ] || ok=0
/usr/bin/grep -q 'would-delete\|absent$' "$OUTDIR/dry-stdout.tsv" 2>/dev/null || ok=0
/usr/bin/grep -qP '\tdeleted$' "$OUTDIR/dry-stdout.tsv" 2>/dev/null && { echo "NSDEL-DRY IMPOSSIBLE: a row says deleted: $OUT"; exit 3; }
[ $ok = 1 ] && { echo "NSDEL-DRY OK: $OUTDIR"; exit 0; }
echo "NSDEL-DRY FAILED (connect rc $rc): $OUT"; exit 3
