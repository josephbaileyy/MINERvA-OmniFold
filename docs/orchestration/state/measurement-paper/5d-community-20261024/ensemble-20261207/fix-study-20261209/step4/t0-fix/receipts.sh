#!/bin/bash
# Fix study step (iv) T0 FIX receipts (after job 62963719) at a committed head, in a clean clone: the T0 tests under a
# venv with LightGBM 4.6.0 and under the laptop python, fs4-readout's tests, both mutation checks, the syntax checks (bash -n on the job; the Python
# files parsed at the 3.9 grammar, the oldest the bound chain accepts), the S1 inventory test, and the generated
# queue's summary checked against the committed nd-unfolding/fs4_t0_queue.sha256.
#   receipts.sh <head sha> <source repo or worktree> <venv python with LightGBM 4.6.0> <out dir>
HEADSHA=${1:?head}; SRC=${2:?source}; V=${3:?venv python}; O=${4:?out dir}
[ ! -e "$O" ] || { echo "refusing: $O exists" >&2; exit 2; }
TT=$(getconf DARWIN_USER_TEMP_DIR); TT=${TT%/}
[ -d "$TT" ] && [ "${#TT}" -le 54 ] || { echo "refusing: TMPDIR $TT is missing or longer than 54 characters" >&2; exit 2; }
W=$(mktemp -d "$TT/t0-rcpt.XXXXXX") || exit 2
trap 'rm -rf "$W"' EXIT
C=$W/clone
mkdir -p "$O" || exit 2
git clone -q --no-hardlinks "$SRC" "$C" || exit 2
git -C "$C" -c advice.detachedHead=false checkout -q "$HEADSHA" || exit 2
cd "$C" || exit 2
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 TMPDIR=$TT
FILES="fs4_t0_entry.py fs4_t0_queue.py fs4_t0_queue.sha256 sbatch_fs4_t0.sh sbatch_fd_stab.sh fs4_readout.py fs4_manifest.py tests/test_fs4_t0.py tests/fs4_t0_derived.py tests/fs4_t0_mutation.py tests/test_fs4_readout.py tests/fs4_readout_mutation.py tests/s1_neither_inventory.tsv tests/test_uq_remediation.py"
RR=docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/fix-study-20261209/step4/t0-fix/ratio-relocation.json
hdr() { echo "# HEAD $(git -C "$C" rev-parse HEAD)"; echo "# clean clone, $1, $(date -u +%FT%TZ)"
  (cd "$C/nd-unfolding" && shasum -a 256 $FILES | sed 's/^/# /'); (cd "$C" && shasum -a 256 "$RR" | sed 's/^/# /'); }
PY=/Users/josephbailey/miniconda3/bin/python3
ver() { "$1" -c 'import sys, numpy
try:
    import lightgbm; l = "lightgbm " + lightgbm.__version__
except ImportError:
    l = "no lightgbm"
print("Python %s, numpy %s, %s" % (sys.version.split()[0], numpy.__version__, l))'; }
for pair in "lightgbm:$V" "laptop:$PY"; do
  n=${pair%%:*}; p=${pair#*:}
  { hdr "$(ver "$p") ($p)"; echo "# command: python3 -B -W ignore -m unittest -v nd-unfolding/tests/test_fs4_t0.py"
    "$p" -B -W ignore -m unittest -v nd-unfolding/tests/test_fs4_t0.py 2>&1; echo "# exit $?"; } > "$O/tests_$n.txt"
done
{ hdr "$(ver "$PY")"; echo "# command: python3 -B -W ignore -m unittest -v nd-unfolding/tests/test_fs4_readout.py"
  "$PY" -B -W ignore -m unittest -v nd-unfolding/tests/test_fs4_readout.py 2>&1; echo "# exit $?"; } > "$O/tests_readout.txt"
{ hdr "$(ver "$PY")"; echo "# command: python3 -B -W ignore -m unittest -v nd-unfolding/tests/test_uq_remediation.py"
  "$PY" -B -W ignore -m unittest -v nd-unfolding/tests/test_uq_remediation.py 2>&1; echo "# exit $?"; } > "$O/tests_s1_inventory.txt"
echo "# __pycache__ dirs in the clone after the direct test runs: $(find "$C" -name __pycache__ -not -path '*/.git/*' | wc -l | tr -d ' ')" > "$O/pycache.txt"
{ hdr "$(ver "$PY"), nice 19, one worker, BLAS threads 1"; echo "# command: nice -n 19 python3 -B nd-unfolding/tests/fs4_t0_mutation.py --jobs 1"
  nice -n 19 "$PY" -B nd-unfolding/tests/fs4_t0_mutation.py --jobs 1 2>&1; echo "# exit $?"; } > "$O/mutation.txt"
{ hdr "$(ver "$PY"), nice 19, one worker, BLAS threads 1"; echo "# command: nice -n 19 python3 -B nd-unfolding/tests/fs4_readout_mutation.py --jobs 1"
  nice -n 19 "$PY" -B nd-unfolding/tests/fs4_readout_mutation.py --jobs 1 2>&1; echo "# exit $?"; } > "$O/mutation_readout.txt"
{ hdr "bash $(bash --version | head -1)"
  echo "# command: bash -n on the job && the Python files parsed at the 3.9 grammar"
  bash -n nd-unfolding/sbatch_fs4_t0.sh \
    && "$PY" -c 'import ast, sys; [ast.parse(open(f).read(), feature_version=(3, 9)) for f in sys.argv[1:]]' \
       nd-unfolding/fs4_t0_entry.py nd-unfolding/fs4_t0_queue.py nd-unfolding/fs4_readout.py nd-unfolding/tests/fs4_t0_derived.py \
       nd-unfolding/tests/fs4_t0_mutation.py 2>&1; echo "# exit $?"
  echo "# clone status: $(git status --porcelain --untracked-files=all | wc -l | tr -d ' ') lines"; } > "$O/syntax.txt"
{ hdr "$(ver "$PY")"; echo "# command: python3 -B nd-unfolding/fs4_t0_queue.py --root /pscratch/sd/j/josephrb/fs4-20261210b --out <tmp>"
  "$PY" -B nd-unfolding/fs4_t0_queue.py --root /pscratch/sd/j/josephrb/fs4-20261210b --out "$W/q" 2>&1; echo "# exit $?"
  (cd "$W/q" && shasum -a 256 *.tsv)
  echo "# command: shasum -a 256 -c nd-unfolding/fs4_t0_queue.sha256, in the output dir"
  (cd "$W/q" && shasum -a 256 -c "$C/nd-unfolding/fs4_t0_queue.sha256" 2>&1); echo "# exit $?"; } > "$O/queue.txt"
echo done
