#!/bin/bash
# connect_nersc_delete_real.sh -- ONE ssh to a saul login node that runs nersc_delete.sh in REAL mode (deletes the list).
# Drafted from connect_nersc_delete_dry.sh 90e89f99 under DIR-GO-NSDEL-REAL-PREP-1219 (ops 2026-12-19). It may run only
# under a director REAL GO that names this file's sha256 and list 0174fda4.
#
# REAL IS HARD-CODED: the remote command line is fixed text with NO --dry and there is no mode argument.
# Refuses locally (exit 2, before any ssh) unless:
#   - the cov2d window lock holds exactly ONE block: this token's, lane=cov2d, zero reserve, families=pscratch_delete;
#   - nersc_delete.sh, the list and the keep list match their pinned sha256;
#   - UNION_RECEIPT is a regular local file in this package dir named union-protected-check-cov2d-YYYYMMDDTHHMMSSZ.txt,
#     whose name stamp AND mtime are later than NOT_BEFORE (the time this draft was made, after the PREP GO), and whose
#     content has the exact lines "RESULT: CLEAR" and "PROTECTED-CHECK PASS list_sha256=<the pinned list sha>".
# --check-only: every local check above, then exit 0 before mkdir, pipes or ssh.
# Remote (one ssh): refuses unless host is loginNN and HOME is the expected home; writes the 4 files into a NEW private
# dir under HOME (mode 077) and re-checks their sha256; then, RIGHT BEFORE the delete,
#   squeue -u josephrb -h -t RUNNING,PENDING
# must exit 0 and print 0 lines, else exit 5 before any rm (only the line count is printed); then runs
#   bash nersc_delete.sh <list> <list_sha> <receipt> <keep> <keep_sha>
# niced; then measures every listed path again (after_inodes: 0 if absent); streams stdout/stderr/after back base64;
# removes the dir and prints "== absent-after OK" only if it is gone.
# Local OUT: OUTDIR/console.txt, real-stdout.tsv, real-stderr.txt, real-after.tsv (decoded) and real-inodes.tsv
# (path, before_inodes, after_inodes, result per path).
#
# Usage: connect_nersc_delete_real.sh TOKEN OUTDIR UNION_RECEIPT [--check-only]
# Exit: 0 every path deleted or absent and 0 after; 2 refused locally; 3 connect/remote failure or incomplete delete;
#       4 remote host/HOME refused; 5 a live job (RUNNING/PENDING) or squeue failure, nothing deleted; 6 shipped sha mismatch.
set -u
export LC_ALL=C
die() { echo "NSDEL-REAL REFUSED: $*"; exit 2; }
[ $# -eq 3 ] || { [ $# -eq 4 ] && [ "$4" = "--check-only" ]; } || die "usage: connect_nersc_delete_real.sh TOKEN OUTDIR UNION_RECEIPT [--check-only]"
TOKEN=$1; OUTDIR=$2; RECEIPT_ARG=$3; CHECK=0; [ $# -eq 4 ] && CHECK=1
[[ $TOKEN =~ ^ACK-COV2D-[A-Z0-9-]+$ ]] || die "token '$TOKEN' malformed"
HERE=$(cd "$(dirname "$0")" && pwd -P) || die "cannot resolve the package dir"
SCRIPT_SHA=246976df7156bbcfc5ec44390ba0a1bd9993d31797fd2e4b2a842839ea2697e4
LIST_SHA=266ea2bffac521cd8c85841b7c8cf886be065db0dbb6e40e3be0c479f2d78151
KEEP_SHA=16d948980c7854fd5ac9a35f4f41f008686d57893f34f64a6233d83936ab0a0e
NOT_BEFORE=20261219T213550Z
SCRIPT=$HERE/nersc_delete.sh; LISTF=$HERE/topup-list-20261219.txt; KEEPF=$HERE/keep-list.txt
TEST=${NSDEL_TEST:-0}
if [ "$TEST" = 1 ]; then
  HOMED=${NSDEL_TEST_HOME:?}; REMOTE=${NSDEL_TEST_REMOTE:?}; WALL=${NSDEL_TEST_WALL:-60}
  EXP_HOME=${NSDEL_TEST_EXP_HOME:?}; HOSTRE=${NSDEL_TEST_HOSTRE:?}; NOT_BEFORE=${NSDEL_TEST_NOT_BEFORE:-$NOT_BEFORE}
  SCRIPT_SHA=${NSDEL_TEST_SCRIPT_SHA:-$SCRIPT_SHA}; LIST_SHA=${NSDEL_TEST_LIST_SHA:-$LIST_SHA}; KEEP_SHA=${NSDEL_TEST_KEEP_SHA:-$KEEP_SHA}
  SCRIPT=${NSDEL_TEST_SCRIPT:-$SCRIPT}; LISTF=${NSDEL_TEST_LIST:-$LISTF}; KEEPF=${NSDEL_TEST_KEEP:-$KEEPF}
  HERE=${NSDEL_TEST_RECEIPT_DIR:-$HERE}
else
  env | /usr/bin/grep -q '^NSDEL_TEST_' && die "test variables set without NSDEL_TEST=1"
  HOMED=$HOME; WALL=3600; EXP_HOME=/global/homes/j/josephrb; HOSTRE='^login[0-9][0-9]$'
fi
[[ $NOT_BEFORE =~ ^[0-9]{8}T[0-9]{6}Z$ ]] || die "NOT_BEFORE is not set"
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
for f in "$SCRIPT" "$LISTF" "$KEEPF"; do [ -f "$f" ] && [ ! -L "$f" ] || die "$(basename "$f") is not a regular file"; done
[ "$(sha256sum < "$SCRIPT" | cut -d' ' -f1)" = "$SCRIPT_SHA" ] || die "nersc_delete.sh is not $SCRIPT_SHA"
[ "$(sha256sum < "$LISTF" | cut -d' ' -f1)" = "$LIST_SHA" ] || die "the list is not $LIST_SHA"
[ "$(sha256sum < "$KEEPF" | cut -d' ' -f1)" = "$KEEP_SHA" ] || die "the keep list is not $KEEP_SHA"
# The union receipt: in this package dir, named with a stamp, stamp and mtime both after NOT_BEFORE, CLEAR for this list.
RB=$(basename -- "$RECEIPT_ARG")
[[ $RB =~ ^union-protected-check-cov2d-([0-9]{8}T[0-9]{6}Z)\.txt$ ]] || die "the union receipt name is not union-protected-check-cov2d-<stamp>.txt"
RSTAMP=${BASH_REMATCH[1]}
RECEIPT=$HERE/$RB
[ "$(cd "$(dirname -- "$RECEIPT_ARG")" 2>/dev/null && pwd -P)/$RB" = "$RECEIPT" ] || die "the union receipt is not in the package dir"
[ -f "$RECEIPT" ] && [ ! -L "$RECEIPT" ] || die "the union receipt is not a regular file"
[[ "$RSTAMP" > "$NOT_BEFORE" ]] || die "STALE: the union receipt stamp $RSTAMP is not after $NOT_BEFORE"
nb_epoch=$(date -u -d "${NOT_BEFORE:0:4}-${NOT_BEFORE:4:2}-${NOT_BEFORE:6:2}T${NOT_BEFORE:9:2}:${NOT_BEFORE:11:2}:${NOT_BEFORE:13:2}Z" +%s) || die "bad NOT_BEFORE"
[ "$(stat -c %Y -- "$RECEIPT")" -gt "$nb_epoch" ] || die "STALE: the union receipt mtime is not after $NOT_BEFORE"
[ "$(/usr/bin/grep -cx 'RESULT: CLEAR' "$RECEIPT")" = 1 ] || die "the union receipt has no single RESULT: CLEAR line"
/usr/bin/grep -qxF "PROTECTED-CHECK PASS list_sha256=$LIST_SHA" "$RECEIPT" || die "the union receipt has no PROTECTED-CHECK PASS line for list $LIST_SHA"
RCPT_SHA=$(sha256sum < "$RECEIPT" | cut -d' ' -f1)
case $OUTDIR in /*) ;; *) die "OUTDIR is not absolute" ;; esac
[[ $OUTDIR =~ ^[A-Za-z0-9._/@+-]+$ ]] || die "OUTDIR has characters outside [A-Za-z0-9._/@+-]"
case "/$OUTDIR/" in */./*|*/../*) die "OUTDIR has a . or .. component" ;; esac
{ [ -e "$OUTDIR" ] || [ -L "$OUTDIR" ]; } && die "OUTDIR exists"
if [ $CHECK = 1 ]; then echo "NSDEL-REAL CHECK-ONLY OK: lock $TOKEN, script $SCRIPT_SHA, list $LIST_SHA, keep $KEEP_SHA, union receipt $RB $RCPT_SHA (no ssh)"; exit 0; fi
mkdir "$OUTDIR" || die "cannot create OUTDIR"
OUT=$OUTDIR/console.txt; set -o noclobber; : > "$OUT" || die "cannot create console.txt"
b64() { base64 < "$1" | tr -d '\n'; }
B_S=$(b64 "$SCRIPT"); B_L=$(b64 "$LISTF"); B_K=$(b64 "$KEEPF"); B_R=$(b64 "$RECEIPT")
for b in "$B_S" "$B_L" "$B_K" "$B_R"; do [[ $b =~ ^[A-Za-z0-9+/=]+$ ]] || die "a shipped file did not encode to plain base64"; done
# The remote body is FIXED TEXT: the live-job gate comes right before the one nersc_delete.sh invocation, which has no --dry.
REMOTE_BODY='set -u
unset PYTHONPATH PYTHONHOME
h=$(hostname -s); echo "nsdel-real host=$h utc=$(date -u +%FT%TZ)"
[[ $h =~ $HOSTRE ]] || { echo "REMOTE REFUSED: host is not a login node"; exit 4; }
[ "$HOME" = "$EXP_HOME" ] || { echo "REMOTE REFUSED: HOME is not the expected home"; exit 4; }
umask 077
T=$(mktemp -d "$HOME/.nsdel-real.XXXXXX") || { echo "REMOTE REFUSED: mktemp"; exit 6; }
trap "rm -rf -- \"$T\"" EXIT
printf "%s\n" "$B_S" | base64 -d > "$T/nersc_delete.sh" || exit 6
printf "%s\n" "$B_L" | base64 -d > "$T/list.txt" || exit 6
printf "%s\n" "$B_K" | base64 -d > "$T/keep.txt" || exit 6
printf "%s\n" "$B_R" | base64 -d > "$T/receipt.txt" || exit 6
sums=$(sha256sum "$T/nersc_delete.sh" "$T/list.txt" "$T/keep.txt" "$T/receipt.txt" | cut -c1-64 | paste -sd" " -)
echo "== shipped $sums"
[ "$sums" = "$WANT_SUMS" ] || { echo "REMOTE REFUSED: shipped sha256 mismatch"; exit 6; }
echo "== showquota before"; showquota < /dev/null 2>&1; echo "== showquota rc $?"
q=$(squeue -u josephrb -h -t RUNNING,PENDING < /dev/null 2>/dev/null); qrc=$?
qn=$(printf "%s" "$q" | grep -c .)
echo "== squeue-gate rc $qrc lines $qn utc=$(date -u +%FT%TZ)"
[ "$qrc" = 0 ] && [ "$qn" = 0 ] || { echo "REMOTE REFUSED: live job or squeue failure, nothing deleted"; exit 5; }
nice -n 19 bash "$T/nersc_delete.sh" "$T/list.txt" "$WANT_LIST" "$T/receipt.txt" "$T/keep.txt" "$WANT_KEEP" > "$T/stdout" 2> "$T/stderr"
echo "== nersc_delete real rc $?"
while IFS= read -r p; do
  case "$p" in ""|"#"*) continue;; esac
  if [ -e "$p" ] || [ -L "$p" ]; then i=$(du -s --inodes --one-file-system -- "$p" 2>/dev/null | cut -f1); else i=0; fi
  printf "%s\t%s\n" "$p" "${i:-?}"
done < "$T/list.txt" > "$T/after"
echo "== showquota after"; showquota < /dev/null 2>&1; echo "== showquota rc $?"
for f in stdout stderr after; do echo "== file $f"; base64 < "$T/$f" | tr -d "\n"; echo; echo "== end $f"; done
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
echo "local start $(date -u +%FT%TZ) token=$TOKEN real(hard-coded) union_receipt=$RB $RCPT_SHA" >> "$OUT"
if [ "$TEST" = 1 ]; then
  printf '%s\n' "$REMOTE_SCRIPT" | timeout "$WALL" bash "$REMOTE" >> "$OUT" 2>&1; rc=$?
else
  printf '%s\n' "$REMOTE_SCRIPT" | timeout "$WALL" /usr/bin/ssh -o ControlPath=none -o BatchMode=yes -o ConnectTimeout=20 \
    -o ServerAliveInterval=10 -o ServerAliveCountMax=3 saul.nersc.gov bash -s >> "$OUT" 2>&1; rc=$?
fi
echo "connect rc $rc; local end $(date -u +%FT%TZ)" >> "$OUT"
[ "$rc" = 4 ] && { echo "NSDEL-REAL REMOTE HOST/HOME REFUSED: $OUT"; exit 4; }
[ "$rc" = 5 ] && { echo "NSDEL-REAL LIVE-JOB GATE STOPPED (nothing deleted): $OUT"; exit 5; }
[ "$rc" = 6 ] && { echo "NSDEL-REAL SHIPPED SHA MISMATCH: $OUT"; exit 6; }
for f in stdout stderr after; do
  awk -v s="== file $f" -v e="== end $f" '$0 == s { on = 1; next } $0 == e { on = 0 } on' "$OUT" | base64 -d > "$OUTDIR/real-$f.tmp" 2>/dev/null \
    || echo "decode failed: $f" >> "$OUT"
done
mv "$OUTDIR/real-stdout.tmp" "$OUTDIR/real-stdout.tsv" 2>/dev/null; mv "$OUTDIR/real-stderr.tmp" "$OUTDIR/real-stderr.txt" 2>/dev/null
mv "$OUTDIR/real-after.tmp" "$OUTDIR/real-after.tsv" 2>/dev/null
# real-inodes.tsv: path, before_inodes (nersc_delete), after_inodes (re-measured), result
awk -F'\t' 'BEGIN { OFS = "\t"; print "path", "before_inodes", "after_inodes", "result" }
  FNR == NR { a[$1] = $2; next }
  NF == 4 && $1 != "path" && substr($1, 1, 1) != "#" { print $1, $3, ($1 in a ? a[$1] : "?"), $4 }' \
  "$OUTDIR/real-after.tsv" "$OUTDIR/real-stdout.tsv" > "$OUTDIR/real-inodes.tsv" 2>/dev/null
ok=1
[ "$rc" = 0 ] || ok=0
[ "$(/usr/bin/grep -cx '== end' "$OUT")" = 1 ] || ok=0
[ "$(/usr/bin/grep -cx '== nersc_delete real rc 0' "$OUT")" = 1 ] || ok=0
[ "$(/usr/bin/grep -cx '== absent-after OK' "$OUT")" = 1 ] || ok=0
[ "$(/usr/bin/grep -c '^== squeue-gate rc 0 lines 0 ' "$OUT")" = 1 ] || ok=0
nlist=$(/usr/bin/grep -cv -e '^#' -e '^$' "$LISTF")
[ "$(awk -F'\t' 'NR > 1 && ($4 == "deleted" || $4 == "absent") && $3 == "0"' "$OUTDIR/real-inodes.tsv" 2>/dev/null | wc -l)" = "$nlist" ] || ok=0
[ "$(awk 'END { print NR }' "$OUTDIR/real-inodes.tsv" 2>/dev/null)" = "$((nlist + 1))" ] || ok=0
/usr/bin/grep -qP '\twould-delete$' "$OUTDIR/real-stdout.tsv" 2>/dev/null && { echo "NSDEL-REAL IMPOSSIBLE: a row says would-delete (dry ran): $OUT"; exit 3; }
[ $ok = 1 ] && { echo "NSDEL-REAL OK: $OUTDIR"; exit 0; }
echo "NSDEL-REAL FAILED or INCOMPLETE (connect rc $rc): $OUT"; exit 3
