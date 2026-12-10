#!/bin/bash
# Step (iv) T1, W-T1e (fs4t1_manifest.py and fs4t1_readout.py): receipts at a committed head, in a clean clone, in the
# pattern of ../t0-readout-code/receipts.sh. The tests under the laptop python (verbose, none skipped), the line and
# branch coverage of the two modules under the same tests, the mutation check, and the syntax of the four new files
# (compiled, and parsed as Python 3.9, the oldest Python the cluster environment could hold).
# No test here runs an unfold or fits a LightGBM model, so there is no second run under a LightGBM environment.
#   receipts.sh <head sha> <source repo or worktree> <out dir>
HEADSHA=${1:?head}; SRC=${2:?source}; O=${3:?out dir}
[ ! -e "$O" ] || { echo "refusing: $O exists" >&2; exit 2; }
# TMPDIR: the per-user private DARWIN_USER_TEMP_DIR itself, short (AF_UNIX and safe_dir rules of the other suites).
TT=$(getconf DARWIN_USER_TEMP_DIR); TT=${TT%/}
[ -d "$TT" ] && [ "${#TT}" -le 54 ] || { echo "refusing: TMPDIR $TT is missing or longer than 54 characters" >&2; exit 2; }
FREE=$(df -k "$TT" | awk 'NR==2 {print int($4 / 1048576)}')
[ "${FREE:-0}" -ge 10 ] || { echo "refusing: under 10 GB free at $TT" >&2; exit 2; }
W=$(mktemp -d "$TT/fs4t1-rcpt.XXXXXX") || exit 2
trap 'rm -rf "$W"' EXIT
C=$W/clone
mkdir -p "$O" || exit 2
git clone -q --no-hardlinks "$SRC" "$C" || exit 2
git -C "$C" -c advice.detachedHead=false checkout -q "$HEADSHA" || exit 2
cd "$C" || exit 2
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 TMPDIR=$TT
NEW="fs4t1_manifest.py fs4t1_readout.py tests/test_fs4t1_readout.py tests/fs4t1_readout_mutation.py"
BOUNDF="fs4_manifest.py fs4_readout.py tests/test_fs4_readout.py fb_pilot_s.py fb_pilot_probe.py fb_pilot_edges.py fb_pilot_gates.py s5e_analyze_candidate.py estimator_stability_analyze.py estimator_stability_probe.py s5e_candidate.py s5n_pseudo.py s5p_numerics.py s5p_nullexp.py s5c_coverage.py"
PY=/Users/josephbailey/miniconda3/bin/python3
PYV="Python $($PY -c 'import sys; print(sys.version.split()[0])'), numpy $($PY -c 'import numpy; print(numpy.__version__)'), no lightgbm"
T=nd-unfolding/tests/test_fs4t1_readout.py
hdr() { echo "# HEAD $(git -C "$C" rev-parse HEAD)"; echo "# clean clone, $1, $(date -u +%FT%TZ)"
  (cd "$C/nd-unfolding" && shasum -a 256 $NEW $BOUNDF | sed 's/^/# /'); }
{ hdr "$PYV"; echo "# command: python3 -B -W ignore -m unittest -v $T"
  "$PY" -B -W ignore -m unittest -v "$T" 2>&1; echo "# exit $?"; } > "$O/tests_laptop.txt"
{ hdr "$PYV, coverage $($PY -m coverage --version | head -1)"
  echo "# command: python3 -B -W ignore -m coverage run --branch --include=<the two modules> -m unittest $T; coverage report -m"
  COVERAGE_FILE="$W/.coverage" "$PY" -B -W ignore -m coverage run --branch \
    --include='nd-unfolding/fs4t1_manifest.py,nd-unfolding/fs4t1_readout.py' -m unittest "$T" 2>&1 | tail -4; echo "# exit ${PIPESTATUS[0]}"
  COVERAGE_FILE="$W/.coverage" "$PY" -m coverage report -m 2>&1; echo "# exit $?"; } > "$O/coverage.txt"
{ hdr "$PYV, nice 19"; echo "# command: nice -n 19 python3 -B nd-unfolding/tests/fs4t1_readout_mutation.py --jobs 1"
  nice -n 19 "$PY" -B nd-unfolding/tests/fs4t1_readout_mutation.py --jobs 1 2>&1; echo "# exit $?"; } > "$O/mutation.txt"
{ hdr "$PYV"
  echo "# command: a compile of the four new files && each parsed as Python 3.9 (no bytecode kept)"
  "$PY" -c 'import sys; [compile(open(f).read(), f, "exec") for f in sys.argv[1:]]' $(for f in $NEW; do echo "nd-unfolding/$f"; done) \
    && "$PY" -c 'import ast, sys; [ast.parse(open(f).read(), feature_version=(3, 9)) for f in sys.argv[1:]]' \
       $(for f in $NEW; do echo "nd-unfolding/$f"; done) 2>&1; echo "# exit $?"
  echo "# clone status: $(git status --porcelain --untracked-files=all | wc -l | tr -d ' ') lines"; } > "$O/syntax.txt"
echo done
