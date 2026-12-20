#!/bin/bash
# test_connect_nersc_delete_real.sh [connect]: fake lock, fake files, fake remote (bash -s with stubbed host tools), a stub
# nersc_delete that really removes paths under a /tmp fake root; no ssh, nothing outside the test dir is touched.
set -u
C=${1:-$(dirname "$(readlink -f "$0")")/connect_nersc_delete_real.sh}
T=$(mktemp -d /tmp/nsdel-rtest.XXXXXX) || exit 2
trap 'rm -rf -- "${T:?}"' EXIT
pass=0; fail=0
ok() { if eval "$2"; then pass=$((pass+1)); echo "ok   $1"; else fail=$((fail+1)); echo "FAIL $1"; fi; }
mkdir -p $T/lhome/.cov2d $T/nhome $T/bin $T/pkg $T/other
TOK=ACK-COV2D-NSDELREAL-20261219T230000Z
NB=20261219T200000Z
lock() { printf 'token=%s\nlane=cov2d\nreserve=cpu=0 gpu=0 pscratch=0 cfs=0\nfamilies=%s\n' "$TOK" "${1:-pscratch_delete}" > $T/lhome/.cov2d/window.lock; }
cat > $T/pkg/stub_delete.sh <<'S'
echo "$@" > "$HOME/stub-argv.txt"
echo "# stub"; printf 'path\tbefore_bytes\tbefore_inodes\tresult\n'
while IFS= read -r p; do
  [ -e "$p" ] || { printf '%s\t0\t0\tabsent\n' "$p"; continue; }
  i=$(du -s --inodes -- "$p" | cut -f1)
  if [ -n "${STUB_DRY:-}" ]; then printf '%s\t1\t%s\twould-delete\n' "$p" "$i"; continue; fi
  [ -n "${STUB_KEEP_ONE:-}" ] && [ "$p" = "$STUB_KEEP_ONE" ] || /bin/rm -rf -- "$p"
  printf '%s\t1\t%s\tdeleted\n' "$p" "$i"
done < "$1"
S
mk_tree() { rm -rf $T/nhome/scr; mkdir -p $T/nhome/scr/a/x $T/nhome/scr/b; touch $T/nhome/scr/a/x/f1 $T/nhome/scr/a/f2 $T/nhome/scr/b/f3; }
printf '%s\n' $T/nhome/scr/a $T/nhome/scr/b $T/nhome/scr/c > $T/pkg/list.txt; printf '%s\n' $T/nhome/scr/k > $T/pkg/keep.txt
LS=$(sha256sum < $T/pkg/list.txt | cut -d' ' -f1)
RNAME=union-protected-check-cov2d-20261219T220000Z.txt
receipt() { # receipt NAME [list_sha] [result]
  printf 'rows 3\nRESULT: %s\nPROTECTED-CHECK PASS list_sha256=%s\n' "${3:-CLEAR}" "${2:-$LS}" > $T/pkg/$1; }
receipt $RNAME
printf '#!/bin/bash\necho login07\n' > $T/bin/hostname; printf '#!/bin/bash\nexit 0\n' > $T/bin/squeue; printf '#!/bin/bash\necho quota\n' > $T/bin/showquota; chmod +x $T/bin/*
printf '#!/bin/bash\nHOME=%s PATH=%s:$PATH STUB_DRY=${STUB_DRY:-} STUB_KEEP_ONE=${STUB_KEEP_ONE:-} bash -s\n' "$T/nhome" "$T/bin" > $T/remote.sh
env_base() {
  echo NSDEL_TEST=1 NSDEL_TEST_HOME=$T/lhome NSDEL_TEST_REMOTE=$T/remote.sh NSDEL_TEST_EXP_HOME=$T/nhome NSDEL_TEST_HOSTRE='^login[0-9][0-9]$' \
    NSDEL_TEST_SCRIPT=$T/pkg/stub_delete.sh NSDEL_TEST_SCRIPT_SHA=$(sha256sum < $T/pkg/stub_delete.sh | cut -d' ' -f1) \
    NSDEL_TEST_LIST=$T/pkg/list.txt NSDEL_TEST_LIST_SHA=$LS NSDEL_TEST_KEEP=$T/pkg/keep.txt \
    NSDEL_TEST_KEEP_SHA=$(sha256sum < $T/pkg/keep.txt | cut -d' ' -f1) NSDEL_TEST_RECEIPT_DIR=$T/pkg NSDEL_TEST_NOT_BEFORE=$NB
}
R=$T/pkg/$RNAME
run() { env $(env_base) "$@" bash "$C" "$TOK" "$OD" "$R" ${CO:-}; }
gone() { [ ! -e $T/nhome/scr/a ] && [ ! -e $T/nhome/scr/b ]; }
intact() { [ -e $T/nhome/scr/a/x/f1 ] && [ -e $T/nhome/scr/b/f3 ]; }
lock; mk_tree
OD=$T/out0; out=$(CO=--check-only run 2>&1); rc=$?
ok "--check-only passes all local checks, rc 0, no OUTDIR, no remote" '[ $rc -eq 0 ] && grep -q "CHECK-ONLY OK" <<<"$out" && [ ! -e $T/out0 ] && [ ! -e $T/nhome/stub-argv.txt ] && intact'
OD=$T/out1; out=$(run 2>&1); rc=$?
ok "full run rc 0, NSDEL-REAL OK, listed paths gone" '[ $rc -eq 0 ] && grep -q "NSDEL-REAL OK" <<<"$out" && gone'
ok "the remote nersc_delete saw 5 args and no --dry" '[ "$(wc -w < $T/nhome/stub-argv.txt)" -eq 5 ] && ! grep -q -- "--dry" $T/nhome/stub-argv.txt'
ok "real-inodes.tsv: header + 3 rows; a=4 before 0 after deleted; c absent" 'grep -qP "^$T/nhome/scr/a\t4\t0\tdeleted$" $T/out1/real-inodes.tsv && grep -qP "^$T/nhome/scr/c\t0\t0\tabsent$" $T/out1/real-inodes.tsv && [ "$(wc -l < $T/out1/real-inodes.tsv)" -eq 4 ]'
ok "the squeue gate line is in the OUT and the shipped dir is gone (absent-after OK)" 'grep -q "^== squeue-gate rc 0 lines 0 " $T/out1/console.txt && grep -qx "== absent-after OK" $T/out1/console.txt && [ -z "$(ls -A $T/nhome | grep nsdel)" ]'
# planted live job
mk_tree; rm -f $T/nhome/stub-argv.txt; printf '#!/bin/bash\necho "123|ll5d|PENDING"\n' > $T/bin/squeue
OD=$T/out2; out=$(run 2>&1); rc=$?
ok "PLANTED LIVE JOB: rc 5, nersc_delete never ran, nothing deleted, job text not in the OUT" '[ $rc -eq 5 ] && [ ! -e $T/nhome/stub-argv.txt ] && intact && ! grep -q ll5d $T/out2/console.txt'
printf '#!/bin/bash\necho "slurm down" >&2; exit 1\n' > $T/bin/squeue
mk_tree; OD=$T/out3; out=$(run 2>&1); rc=$?
ok "squeue failing (rc 1, no lines) is NOT a clear queue: rc 5, nothing deleted" '[ $rc -eq 5 ] && [ ! -e $T/nhome/stub-argv.txt ] && intact'
printf '#!/bin/bash\nexit 0\n' > $T/bin/squeue
# stale receipts
mk_tree; receipt union-protected-check-cov2d-20261219T190000Z.txt; R=$T/pkg/union-protected-check-cov2d-20261219T190000Z.txt
OD=$T/out4; out=$(run 2>&1); rc=$?
ok "STALE RECEIPT (name stamp before NOT_BEFORE): rc 2 before any remote" '[ $rc -eq 2 ] && grep -q STALE <<<"$out" && [ ! -e $T/out4 ] && intact'
receipt union-protected-check-cov2d-20261219T230000Z.txt; R=$T/pkg/union-protected-check-cov2d-20261219T230000Z.txt; touch -d '2026-12-19 19:00:00 UTC' $R
OD=$T/out5; out=$(run 2>&1); rc=$?
ok "STALE RECEIPT (new name, old mtime): rc 2" '[ $rc -eq 2 ] && grep -q "STALE.*mtime" <<<"$out" && intact'
R=$T/pkg/$RNAME
receipt $RNAME $LS STOP; OD=$T/out6; out=$(run 2>&1); rc=$?
ok "a union receipt without RESULT: CLEAR refuses rc 2" '[ $rc -eq 2 ] && grep -q "RESULT: CLEAR" <<<"$out"'
receipt $RNAME $(printf '%064d' 0); OD=$T/out7; out=$(run 2>&1); rc=$?
ok "a union receipt whose PASS names another list sha refuses rc 2" '[ $rc -eq 2 ] && grep -q "PROTECTED-CHECK PASS" <<<"$out"'
receipt $RNAME
cp $T/pkg/list.txt $T/list.bak; printf '%s\n' $T/nhome/scr/k >> $T/pkg/list.txt; OD=$T/out8; out=$(run 2>&1); rc=$?
ok "LIST-SHA MISMATCH (list edited after pinning): rc 2 before any remote" '[ $rc -eq 2 ] && grep -q "the list is not" <<<"$out" && [ ! -e $T/out8 ] && intact'
cp $T/list.bak $T/pkg/list.txt
cp $T/pkg/$RNAME $T/other/$RNAME; OD=$T/out9; out=$(env $(env_base) bash "$C" "$TOK" "$OD" "$T/other/$RNAME" 2>&1); rc=$?
ok "a union receipt outside the package dir refuses rc 2" '[ $rc -eq 2 ] && grep -q "not in the package dir" <<<"$out"'
rm -f $T/lhome/.cov2d/window.lock; OD=$T/out10; out=$(run 2>&1); rc=$?
ok "no window lock: refused rc 2 before any remote" '[ $rc -eq 2 ] && [ ! -e $T/out10 ]'
lock other_family; OD=$T/out11; out=$(run 2>&1); rc=$?
ok "a lock block without families=pscratch_delete refuses rc 2" '[ $rc -eq 2 ] && grep -q families <<<"$out"'
lock; printf '\ntoken=X\nlane=other\n' >> $T/lhome/.cov2d/window.lock; OD=$T/out12; out=$(run 2>&1); rc=$?
ok "a second lock block refuses rc 2 (EXCLUSIVE)" '[ $rc -eq 2 ] && grep -q EXCLUSIVE <<<"$out"'
lock
printf '#!/bin/bash\necho cori01\n' > $T/bin/hostname; mk_tree; OD=$T/out13; out=$(run 2>&1); rc=$?
ok "a remote host that is not loginNN refuses rc 4, nothing deleted" '[ $rc -eq 4 ] && intact'
printf '#!/bin/bash\necho login07\n' > $T/bin/hostname
mk_tree; OD=$T/out14; out=$(STUB_KEEP_ONE=$T/nhome/scr/b run 2>&1); rc=$?
ok "a path still present after (after_inodes > 0) is NOT OK: rc 3" '[ $rc -eq 3 ] && grep -q INCOMPLETE <<<"$out" && grep -qP "^$T/nhome/scr/b\t2\t2\tdeleted$" $T/out14/real-inodes.tsv'
mk_tree; OD=$T/out15; out=$(STUB_DRY=1 run 2>&1); rc=$?
ok "a would-delete row (a dry ran) is IMPOSSIBLE: rc 3" '[ $rc -eq 3 ] && grep -q IMPOSSIBLE <<<"$out"'
mkdir -p $T/bin2; printf '#!/bin/bash\nexit 0\n' > $T/bin2/rm; chmod +x $T/bin2/rm
printf '#!/bin/bash\nHOME=%s PATH=%s:%s:$PATH bash -s\n' "$T/nhome" "$T/bin2" "$T/bin" > $T/remote2.sh
mk_tree; OD=$T/out16; out=$(env $(env_base) NSDEL_TEST_REMOTE=$T/remote2.sh bash "$C" "$TOK" "$OD" "$R" 2>&1); rc=$?
ok "a shipped dir still present after the run (absent-after FAILED) is NOT OK" '[ $rc -ne 0 ] && grep -qx "== absent-after FAILED" $T/out16/console.txt && ! grep -q "NSDEL-REAL OK" <<<"$out"'
ok "static: exactly one nersc_delete.sh invocation, with no --dry" '[ "$(grep -c "bash \"\$T/nersc_delete.sh\"" "$C")" -eq 1 ] && ! grep "bash \"\$T/nersc_delete.sh\"" "$C" | grep -q -- "--dry"'
ok "static: the squeue gate refusal comes before the nersc_delete invocation" 'g=$(grep -n "exit 5; }" "$C" | head -1 | cut -d: -f1); d=$(grep -n "bash \"\$T/nersc_delete.sh\"" "$C" | cut -d: -f1); [ -n "$g" ] && [ "$g" -lt "$d" ]'
OD=$T/out17; out=$(env NSDEL_TEST_HOME=$T/lhome bash "$C" "$TOK" "$OD" "$R" 2>&1); rc=$?
ok "test variables without NSDEL_TEST=1 refuse rc 2" '[ $rc -eq 2 ]'
echo "---"; [ $fail -eq 0 ] && echo "NSDEL-REAL CONNECT TESTS PASS ($pass/$pass)" || { echo "NSDEL-REAL CONNECT TESTS FAIL ($fail failed, $pass passed)"; exit 1; }
