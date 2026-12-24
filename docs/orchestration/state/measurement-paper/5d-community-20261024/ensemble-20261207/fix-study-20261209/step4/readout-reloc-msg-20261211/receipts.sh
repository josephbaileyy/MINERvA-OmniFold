#!/bin/bash
# fs4-readout's receipts for the relocation-message fix (2026-12-11), at a committed head, in a clean clone: the
# readout half of ../t0-fix/receipts.sh, with the same header (head, interpreter, file sha256s). The mutation part is
# change-only (ops-director's SLOT GO, the director, 2026-12-11): the 8 mutants of opened_problems, the function the
# fix touches, after the runner's own unmutated baseline; then the touched line reverted to the old message, in this
# throwaway clone, must fail the test that pins the message.
#   receipts.sh <tests|mutation> <head sha> <source repo or worktree> <out dir>
PART=${1:?tests or mutation}; HEADSHA=${2:?head}; SRC=${3:?source}; O=${4:?out dir}
case "$PART" in tests) F=tests_readout.txt;; mutation) F=mutation_readout.txt;; *) echo "refusing: part $PART" >&2; exit 2;; esac
[ -d "$O" ] || { echo "refusing: $O is not a directory" >&2; exit 2; }
O=$(cd "$O" && pwd -P) || exit 2
[ ! -e "$O/$F" ] || { echo "refusing: $O/$F exists" >&2; exit 2; }
TT=$(getconf DARWIN_USER_TEMP_DIR); TT=${TT%/}
[ -d "$TT" ] && [ "${#TT}" -le 54 ] || { echo "refusing: TMPDIR $TT is missing or longer than 54 characters" >&2; exit 2; }
W=$(mktemp -d "$TT/rr-rcpt.XXXXXX") || exit 2
trap 'rm -rf "$W"' EXIT
C=$W/clone
git clone -q --no-hardlinks "$SRC" "$C" || exit 2
git -C "$C" -c advice.detachedHead=false checkout -q "$HEADSHA" || exit 2
[ "$(git -C "$C" rev-parse HEAD)" = "$HEADSHA" ] || { echo "refusing: clone HEAD is not $HEADSHA" >&2; exit 2; }
cd "$C" || exit 2
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 TMPDIR=$TT
FILES="fs4_readout.py fs4_manifest.py tests/test_fs4_readout.py tests/fs4_readout_mutation.py"
RR=docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/fix-study-20261209/step4/t0-fix/ratio-relocation.json
PY=/Users/josephbailey/miniconda3/bin/python3
ver() { "$PY" -c 'import sys, numpy; print("Python %s, numpy %s" % (sys.version.split()[0], numpy.__version__))'; }
hdr() { echo "# HEAD $(git -C "$C" rev-parse HEAD)"; echo "# clean clone, $1, $(date -u +%FT%TZ)"
  (cd "$C/nd-unfolding" && shasum -a 256 $FILES | sed 's/^/# /'); (cd "$C" && shasum -a 256 "$RR" | sed 's/^/# /'); }
if [ "$PART" = tests ]; then
  { hdr "$(ver)"; echo "# command: python3 -B -W ignore -m unittest -v nd-unfolding/tests/test_fs4_readout.py"
    "$PY" -B -W ignore -m unittest -v nd-unfolding/tests/test_fs4_readout.py 2>&1; echo "# exit $?"
    echo "# clone status: $(git status --porcelain --untracked-files=all | wc -l | tr -d ' ') lines"; } > "$O/$F"
else
  { hdr "$(ver), nice 19, one worker, BLAS threads 1"
    echo "# command: nice -n 19 python3 -B nd-unfolding/tests/fs4_readout_mutation.py --jobs 1 --only 'opened:'"
    nice -n 19 "$PY" -B nd-unfolding/tests/fs4_readout_mutation.py --jobs 1 --only 'opened:' 2>&1; m=$?; echo "# exit $m"
    echo "# the touched line reverted to the old message: test_a_file_opened_outside_the_map_fails must FAIL"
    "$PY" - <<'REV'
import pathlib
p = pathlib.Path("nd-unfolding/fs4_readout.py"); t = p.read_text()
new = 'else "not a relocation.json or ratio-relocation.json entry"'
assert t.count(new) == 1, t.count(new)
p.write_text(t.replace(new, 'else "not a relocation.json entry"'))
REV
    r=$?; echo "# revert applied: rc $r"
    nice -n 19 "$PY" -B -W ignore -m unittest -v nd-unfolding/tests/test_fs4_readout.py -k test_a_file_opened_outside_the_map_fails 2>&1; v=$?
    git checkout -q -- nd-unfolding/fs4_readout.py; echo "# reverted run: rc $v (must be 1); clone restored"
    [ $m -eq 0 ] && [ $r -eq 0 ] && [ $v -eq 1 ]; echo "# exit $?"
    echo "# clone status: $(git status --porcelain --untracked-files=all | wc -l | tr -d ' ') lines"; } > "$O/$F"
fi
last=$(grep '^# exit ' "$O/$F" | tail -1); echo "$F: $last"; [ "$last" = "# exit 0" ]
