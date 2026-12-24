#!/bin/bash
# Fix study step (iv) T1 prep-cost probe receipts at a committed head, in a clean clone: the probe's tests under a
# venv with LightGBM 4.6.0 and under the laptop python, its mutation check, the S1 inventory test, T0's path test
# (STEP4-T0 test 3, over every step (iv) file), and the syntax
# checks (bash -n on the job; the Python files parsed at the 3.9 grammar).
#   receipts.sh <head sha> <source repo or worktree> <venv python with LightGBM 4.6.0> <out dir>
HEADSHA=${1:?head}; SRC=${2:?source}; V=${3:?venv python}; O=${4:?out dir}
[ ! -e "$O" ] || { echo "refusing: $O exists" >&2; exit 2; }
TT=$(getconf DARWIN_USER_TEMP_DIR); TT=${TT%/}
[ -d "$TT" ] && [ "${#TT}" -le 54 ] || { echo "refusing: TMPDIR $TT is missing or longer than 54 characters" >&2; exit 2; }
W=$(mktemp -d "$TT/t1p-rcpt.XXXXXX") || exit 2
trap 'rm -rf "$W"' EXIT
C=$W/clone
mkdir -p "$O" || exit 2
git clone -q --no-hardlinks "$SRC" "$C" || exit 2
git -C "$C" -c advice.detachedHead=false checkout -q "$HEADSHA" || exit 2
cd "$C" || exit 2
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 TMPDIR=$TT
FILES="fs4_t1_prep_probe.py sbatch_fs4_t1_prep_probe.sh tests/test_fs4_t1_prep_probe.py tests/fs4_t1_prep_probe_mutation.py tests/s1_neither_inventory.tsv tests/test_uq_remediation.py"
hdr() { echo "# HEAD $(git -C "$C" rev-parse HEAD)"; echo "# clean clone, $1, $(date -u +%FT%TZ)"
  (cd "$C/nd-unfolding" && shasum -a 256 $FILES | sed 's/^/# /'); }
PY=/Users/josephbailey/miniconda3/bin/python3
ver() { "$1" -c 'import sys, numpy
try:
    import lightgbm; l = "lightgbm " + lightgbm.__version__
except ImportError:
    l = "no lightgbm"
print("Python %s, numpy %s, %s" % (sys.version.split()[0], numpy.__version__, l))'; }
for pair in "lightgbm:$V" "laptop:$PY"; do
  n=${pair%%:*}; p=${pair#*:}
  { hdr "$(ver "$p") ($p)"; echo "# command: python3 -B -W ignore nd-unfolding/tests/test_fs4_t1_prep_probe.py -v"
    "$p" -B -W ignore nd-unfolding/tests/test_fs4_t1_prep_probe.py -v 2>&1; echo "# exit $?"; } > "$O/tests_$n.txt"
done
{ hdr "$(ver "$PY")"; echo "# command: python3 -B -W ignore -m unittest -v nd-unfolding/tests/test_uq_remediation.py"
  "$PY" -B -W ignore -m unittest -v nd-unfolding/tests/test_uq_remediation.py 2>&1; echo "# exit $?"; } > "$O/tests_s1_inventory.txt"
{ hdr "$(ver "$PY")"; echo "# command: (cd nd-unfolding/tests && python3 -B -W ignore -m unittest -v test_fs4_t0.T3Paths)"
  (cd nd-unfolding/tests && "$PY" -B -W ignore -m unittest -v test_fs4_t0.T3Paths 2>&1); echo "# exit $?"; } > "$O/tests_t0_paths.txt"
{ hdr "$(ver "$PY"), nice 19, BLAS threads 1"; echo "# command: nice -n 19 python3 -B nd-unfolding/tests/fs4_t1_prep_probe_mutation.py"
  nice -n 19 "$PY" -B nd-unfolding/tests/fs4_t1_prep_probe_mutation.py 2>&1; echo "# exit $?"; } > "$O/mutation.txt"
{ hdr "bash $(bash --version | head -1)"
  echo "# command: bash -n on the job && the Python files parsed at the 3.9 grammar"
  bash -n nd-unfolding/sbatch_fs4_t1_prep_probe.sh && "$PY" -c 'import ast, sys
for f in sys.argv[1:]:
    ast.parse(open(f).read(), f, feature_version=(3, 9))
print("parsed", len(sys.argv) - 1, "files at 3.9")' nd-unfolding/fs4_t1_prep_probe.py nd-unfolding/tests/test_fs4_t1_prep_probe.py \
    nd-unfolding/tests/fs4_t1_prep_probe_mutation.py; echo "# exit $?"
  echo "# clone status: $(git -C "$C" status --porcelain | wc -l | tr -d ' ') lines"; } > "$O/syntax.txt"
echo "# __pycache__ dirs in the clone after the runs: $(find "$C" -name __pycache__ -not -path '*/.git/*' | wc -l | tr -d ' ')" > "$O/pycache.txt"
