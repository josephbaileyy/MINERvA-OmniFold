#!/bin/bash
# test_connect_nersc_delete_dry.sh [connect]: fake lock, fake files, fake remote (bash -s with stubbed host tools); no ssh.
set -u
C=${1:-$(dirname "$(readlink -f "$0")")/connect_nersc_delete_dry.sh}
T=$(mktemp -d /tmp/nsdel-test.XXXXXX) || exit 2
trap 'rm -rf -- "${T:?}"' EXIT
pass=0; fail=0
ok() { if eval "$2"; then pass=$((pass+1)); echo "ok   $1"; else fail=$((fail+1)); echo "FAIL $1"; fi; }
mkdir -p $T/lhome/.cov2d $T/nhome $T/bin $T/pkg
TOK=ACK-COV2D-NSDELDRY-20261219T210000Z
lock() { printf 'token=%s\nlane=cov2d\nreserve=cpu=0 gpu=0 pscratch=0 cfs=0\nfamilies=%s\n' "$TOK" "${1:-pscratch_delete}" > $T/lhome/.cov2d/window.lock; }
cat > $T/pkg/stub_delete.sh <<'S'
echo "$@" > "$HOME/stub-argv.txt"
echo "# stub"; printf 'path\tbefore_bytes\tbefore_inodes\tresult\n'; printf '/x/a\t10\t5\t%s\n' "${STUB_RESULT:-would-delete}"
S
printf '/pscratch/sd/j/josephrb/a\n' > $T/pkg/list.txt; printf '/pscratch/sd/j/josephrb/k\n' > $T/pkg/keep.txt
LS=$(sha256sum < $T/pkg/list.txt | cut -d' ' -f1)
printf 'count-only\nPROTECTED-CHECK PASS list_sha256=%s\n' "$LS" > $T/pkg/receipt.txt
for t in hostname squeue showquota; do :; done
printf '#!/bin/bash\necho login07\n' > $T/bin/hostname; printf '#!/bin/bash\nexit 0\n' > $T/bin/squeue; printf '#!/bin/bash\necho quota\n' > $T/bin/showquota; chmod +x $T/bin/*
printf '#!/bin/bash\nHOME=%s PATH=%s:$PATH STUB_RESULT=${STUB_RESULT:-} bash -s\n' "$T/nhome" "$T/bin" > $T/remote.sh
env_base() {
  echo NSDEL_TEST=1 NSDEL_TEST_HOME=$T/lhome NSDEL_TEST_REMOTE=$T/remote.sh NSDEL_TEST_EXP_HOME=$T/nhome NSDEL_TEST_HOSTRE='^login[0-9][0-9]$' \
    NSDEL_TEST_SCRIPT=$T/pkg/stub_delete.sh NSDEL_TEST_SCRIPT_SHA=$(sha256sum < $T/pkg/stub_delete.sh | cut -d' ' -f1) \
    NSDEL_TEST_LIST=$T/pkg/list.txt NSDEL_TEST_LIST_SHA=$LS NSDEL_TEST_KEEP=$T/pkg/keep.txt \
    NSDEL_TEST_KEEP_SHA=$(sha256sum < $T/pkg/keep.txt | cut -d' ' -f1) NSDEL_TEST_RECEIPT=$T/pkg/receipt.txt
}
run() { env $(env_base) "$@" bash "$C" "$TOK" "$OD" ${CO:-}; }
lock
OD=$T/out0; out=$(CO=--check-only run 2>&1); rc=$?
ok "--check-only passes all local checks, rc 0, no OUTDIR, no remote" '[ $rc -eq 0 ] && grep -q "CHECK-ONLY OK" <<<"$out" && [ ! -e $T/out0 ] && [ ! -e $T/nhome/stub-argv.txt ]'
OD=$T/out1; out=$(run 2>&1); rc=$?
ok "full run rc 0, NSDEL-DRY OK" '[ $rc -eq 0 ] && grep -q "NSDEL-DRY OK" <<<"$out"'
ok "the remote nersc_delete saw --dry as its LAST argument (6 args)" '[ "$(wc -w < $T/nhome/stub-argv.txt)" -eq 6 ] && [ "$(awk "{print \$NF}" $T/nhome/stub-argv.txt)" = "--dry" ]'
ok "dry-stdout.tsv decoded locally with the measured row" 'grep -qP "^/x/a\t10\t5\twould-delete$" $T/out1/dry-stdout.tsv'
ok "the shipped dir is gone on the remote and the OUT says absent-after OK" 'grep -qx "== absent-after OK" $T/out1/console.txt && [ -z "$(ls -A $T/nhome | grep nsdel)" ]'
OD=$T/out2; out=$(STUB_RESULT=deleted run 2>&1); rc=$?
ok "a remote row saying deleted makes the connect exit 3 (IMPOSSIBLE)" '[ $rc -eq 3 ] && grep -q IMPOSSIBLE <<<"$out"'
rm -f $T/lhome/.cov2d/window.lock; OD=$T/out3; out=$(run 2>&1); rc=$?
ok "no window lock: refused rc 2 before any remote" '[ $rc -eq 2 ] && [ ! -e $T/out3 ]'
lock other_family; OD=$T/out4; out=$(run 2>&1); rc=$?
ok "a lock block without families=pscratch_delete refuses rc 2" '[ $rc -eq 2 ] && grep -q families <<<"$out"'
lock; printf '\ntoken=X\nlane=other\n' >> $T/lhome/.cov2d/window.lock; OD=$T/out5; out=$(run 2>&1); rc=$?
ok "a second lock block refuses rc 2 (EXCLUSIVE)" '[ $rc -eq 2 ] && grep -q EXCLUSIVE <<<"$out"'
lock; cp $T/pkg/receipt.txt $T/r.bak; printf 'PROTECTED-CHECK PASS list_sha256=%064d\n' 0 > $T/pkg/receipt.txt; OD=$T/out6; out=$(run 2>&1); rc=$?
ok "a receipt whose PASS names another list sha refuses rc 2" '[ $rc -eq 2 ] && grep -q "receipt" <<<"$out"'
cp $T/r.bak $T/pkg/receipt.txt
OD=$T/out7; out=$(env $(env_base) NSDEL_TEST_SCRIPT_SHA=$(printf '%064d' 0) bash "$C" "$TOK" "$OD" 2>&1); rc=$?
ok "a script sha off its pin refuses rc 2" '[ $rc -eq 2 ] && grep -q "nersc_delete.sh is not" <<<"$out"'
printf '#!/bin/bash\necho cori01\n' > $T/bin/hostname; OD=$T/out8; out=$(run 2>&1); rc=$?
ok "a remote host that is not loginNN refuses rc 4" '[ $rc -eq 4 ]'
printf '#!/bin/bash\necho login07\n' > $T/bin/hostname
mkdir -p $T/bin2; printf '#!/bin/bash\nexit 0\n' > $T/bin2/rm; chmod +x $T/bin2/rm
printf '#!/bin/bash\nHOME=%s PATH=%s:%s:$PATH bash -s\n' "$T/nhome" "$T/bin2" "$T/bin" > $T/remote2.sh
OD=$T/out10; out=$(env $(env_base) NSDEL_TEST_REMOTE=$T/remote2.sh bash "$C" "$TOK" "$OD" 2>&1); rc=$?
ok "a shipped dir still present after the run (absent-after FAILED) is NOT reported OK" '[ $rc -ne 0 ] && grep -qx "== absent-after FAILED" $T/out10/console.txt && ! grep -q "NSDEL-DRY OK" <<<"$out"'
ok "static: exactly one nersc_delete.sh invocation, ending in a literal --dry" '[ "$(grep -c "bash \"\$T/nersc_delete.sh\"" "$C")" -eq 1 ] && grep -q "bash \"\$T/nersc_delete.sh\" .* --dry > " "$C"'
ok "static: no mode argument or delete mode word reaches the remote" '! grep -qE "MODE|mode=delete|\\\$3 *=" "$C"'
OD=$T/out9; out=$(env NSDEL_TEST_HOME=$T/lhome bash "$C" "$TOK" "$OD" 2>&1); rc=$?
ok "test variables without NSDEL_TEST=1 refuse rc 2" '[ $rc -eq 2 ]'
echo "---"; [ $fail -eq 0 ] && echo "NSDEL-DRY CONNECT TESTS PASS ($pass/$pass)" || { echo "NSDEL-DRY CONNECT TESTS FAIL ($fail failed, $pass passed)"; exit 1; }
