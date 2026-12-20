#!/bin/bash
# Fix study step (iv) T1 W-T1a-d receipts at a committed head, in a clean clone: the entry's, members' and runner's
# tests under a venv with LightGBM 4.6.0 and under the laptop python, their three mutation checks, the S1 inventory
# test, T0's path test (STEP4-T0 test 3, over every step (iv) file), the queue's sums at the GO's root, and the
# syntax checks (bash -n on the job; the Python files parsed at the 3.9 grammar).
#   receipts.sh <head sha> <source repo or worktree> <venv python with LightGBM 4.6.0> <out dir>
# Off macOS (omni-fleet): T1C_TMP names a short private temp base (0700, <= 54 characters) in place of
# DARWIN_USER_TEMP_DIR, and T1C_PY the plain python (no LightGBM) in place of the laptop's miniconda.
# T1C_NO_MUTATION=1 skips the three mutation checks (see mutation-fleet.sh).
HEADSHA=${1:?head}; SRC=${2:?source}; V=${3:?venv python}; O=${4:?out dir}
[ ! -e "$O" ] || { echo "refusing: $O exists" >&2; exit 2; }
TT=${T1C_TMP:-$(getconf DARWIN_USER_TEMP_DIR 2>/dev/null)}; TT=${TT%/}
[ -z "${T1C_TMP:-}" ] || [ "$(stat -c %a "$TT" 2>/dev/null || stat -f %Lp "$TT")" = 700 ] || { echo "refusing: T1C_TMP $TT is not mode 0700" >&2; exit 2; }
[ -d "$TT" ] && [ "${#TT}" -le 54 ] || { echo "refusing: TMPDIR $TT is missing or longer than 54 characters" >&2; exit 2; }
PY=${T1C_PY:-/Users/josephbailey/miniconda3/bin/python3}
[ -x "$PY" ] || { echo "refusing: python $PY is not executable" >&2; exit 2; }
W=$(mktemp -d "$TT/t1c-rcpt.XXXXXX") || exit 2
trap 'rm -rf "$W"' EXIT
C=$W/clone
mkdir -p "$O" || exit 2
git clone -q --no-hardlinks "$SRC" "$C" || exit 2
git -C "$C" -c advice.detachedHead=false checkout -q "$HEADSHA" || exit 2
cd "$C" || exit 2
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 TMPDIR=$TT
FILES="fs4_t1_entry.py fs4_t1_members.py fs4_t1_queue.py fs4_t1_queue.sha256 sbatch_fs4_t1.sh sbatch_fs4_t0.sh tests/fs4_t1_derived.py tests/test_fs4_t1_entry.py tests/fs4_t1_entry_mutation.py tests/test_fs4_t1_members.py tests/fs4_t1_members_mutation.py tests/test_fs4_t1_runner.py tests/fs4_t1_runner_mutation.py tests/s1_neither_inventory.tsv tests/test_uq_remediation.py"
hdr() { echo "# HEAD $(git -C "$C" rev-parse HEAD)"; echo "# clean clone, $1, $(date -u +%FT%TZ)"
  echo "# which python3: $(command -v python3)"  # the job's own env check calls bare python3 (LR's read, 2026-12-14)
  (cd "$C/nd-unfolding" && shasum -a 256 $FILES | sed 's/^/# /'); }
ver() { "$1" -c 'import sys, numpy
try:
    import lightgbm; l = "lightgbm " + lightgbm.__version__
except ImportError:
    l = "no lightgbm"
print("Python %s, numpy %s, %s" % (sys.version.split()[0], numpy.__version__, l))'; }
for pair in "lightgbm:$V" "laptop:$PY"; do
  n=${pair%%:*}; p=${pair#*:}
  { hdr "$(ver "$p") ($p)"; echo "# command: python3 -B -W ignore -m unittest -v test_fs4_t1_entry test_fs4_t1_members test_fs4_t1_runner (in nd-unfolding/tests)"
    (cd nd-unfolding/tests && "$p" -B -W ignore -m unittest -v test_fs4_t1_entry test_fs4_t1_members test_fs4_t1_runner 2>&1); echo "# exit $?"; } > "$O/tests_$n.txt"
done
{ hdr "$(ver "$PY")"; echo "# command: python3 -B -W ignore -m unittest -v nd-unfolding/tests/test_uq_remediation.py"
  "$PY" -B -W ignore -m unittest -v nd-unfolding/tests/test_uq_remediation.py 2>&1; echo "# exit $?"; } > "$O/tests_s1_inventory.txt"
{ hdr "$(ver "$PY")"; echo "# command: (cd nd-unfolding/tests && python3 -B -W ignore -m unittest -v test_fs4_t0.T3Paths)"
  (cd nd-unfolding/tests && "$PY" -B -W ignore -m unittest -v test_fs4_t0.T3Paths 2>&1); echo "# exit $?"; } > "$O/tests_t0_paths.txt"
# T1C_NO_MUTATION=1: the mutation receipts come from mutation-fleet.sh under an ops slot instead (erratum 4's fleet run)
if [ -z "${T1C_NO_MUTATION:-}" ]; then
for m in entry members runner; do
  { hdr "$(ver "$PY"), nice 19, BLAS threads 1"; echo "# command: nice -n 19 python3 -B nd-unfolding/tests/fs4_t1_${m}_mutation.py"
    nice -n 19 "$PY" -B "nd-unfolding/tests/fs4_t1_${m}_mutation.py" 2>&1; echo "# exit $?"; } > "$O/mutation_$m.txt"
done
fi
{ hdr "$(ver "$PY")"; echo "# command: python3 nd-unfolding/fs4_t1_queue.py --root /pscratch/sd/j/josephrb/fs4-t1-20261210 --out <tmp> --sums <tmp>.sha256 && diff against the committed fs4_t1_queue.sha256"
  Q=$W/queue; "$PY" -B nd-unfolding/fs4_t1_queue.py --root /pscratch/sd/j/josephrb/fs4-t1-20261210 --out "$Q" --sums "$Q.sha256" 2>&1 && diff "$Q.sha256" nd-unfolding/fs4_t1_queue.sha256 && echo "the committed sums are the generator's at the GO's root"; echo "# exit $?"; } > "$O/queue.txt"
{ hdr "bash $(bash --version | head -1)"
  echo "# command: bash -n on the job && the Python files parsed at the 3.9 grammar"
  bash -n nd-unfolding/sbatch_fs4_t1.sh && "$PY" -c 'import ast, sys
for f in sys.argv[1:]:
    ast.parse(open(f).read(), f, feature_version=(3, 9))
print("parsed", len(sys.argv) - 1, "files at 3.9")' nd-unfolding/fs4_t1_entry.py nd-unfolding/fs4_t1_members.py \
    nd-unfolding/fs4_t1_queue.py nd-unfolding/tests/fs4_t1_derived.py nd-unfolding/tests/test_fs4_t1_entry.py \
    nd-unfolding/tests/fs4_t1_entry_mutation.py nd-unfolding/tests/test_fs4_t1_members.py \
    nd-unfolding/tests/fs4_t1_members_mutation.py nd-unfolding/tests/test_fs4_t1_runner.py \
    nd-unfolding/tests/fs4_t1_runner_mutation.py; echo "# exit $?"
  echo "# clone status: $(git -C "$C" status --porcelain | wc -l | tr -d ' ') lines"; } > "$O/syntax.txt"
echo "# __pycache__ dirs in the clone after the runs: $(find "$C" -name __pycache__ -not -path '*/.git/*' | wc -l | tr -d ' ')" > "$O/pycache.txt"
