#!/bin/bash
# PILOT-FB-S code 2 (the stage copy pair, STEP3-INTERFACE-SPEC-ERRATUM-2.md) receipts at a committed head, in a clean
# clone (code1/receipts.sh with the copy pair added: its two derived files, and the parent's tests/test_pfb_copy.py). The tests
# and the mutation check under a venv with LightGBM 4.6.0, the tests under the laptop python (the LightGBM test
# skipped there), and the syntax of the derived job scripts and the new modules. The bound PILOT-FB suite runs too,
# in both, to show the bound files' own tests still pass beside the new ones.
#   receipts.sh <head sha> <source repo or worktree> <venv python with LightGBM 4.6.0> <out dir>
HEADSHA=${1:?head}; SRC=${2:?source}; V=${3:?venv python}; O=${4:?out dir}
[ ! -e "$O" ] || { echo "refusing: $O exists" >&2; exit 2; }
# The tests' TMPDIR is the per-user private DARWIN_USER_TEMP_DIR itself (48 characters here), and SHORT: two bound
# smoke tests (test_fb_pilot Rev3) fail when TMPDIR is longer (measured 2026-12-09: pass at 54 characters, fail at 56).
TT=$(getconf DARWIN_USER_TEMP_DIR); TT=${TT%/}
[ -d "$TT" ] && [ "${#TT}" -le 54 ] || { echo "refusing: TMPDIR $TT is missing or longer than 54 characters" >&2; exit 2; }
W=$(mktemp -d "$TT/pfbs-rcpt.XXXXXX") || exit 2
trap 'rm -rf "$W"' EXIT
C=$W/clone
mkdir -p "$O" || exit 2
git clone -q --no-hardlinks "$SRC" "$C" || exit 2
git -C "$C" -c advice.detachedHead=false checkout -q "$HEADSHA" || exit 2
cd "$C" || exit 2
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 TMPDIR=$TT
NEW="fb_pilot_s.py fb_pilot_s_analyze.py sbatch_pfb_s.sh pfb_s_smoke_prep.sh pfb_s_copy_remote.py pfb_s_copy_launch.sh tests/test_fb_pilot_s.py tests/fb_pilot_s_derived.py tests/fb_pilot_s_mutation.py"
BOUNDF="fb_pilot_edges.py fb_pilot_gates.py fb_pilot_probe.py fb_pilot_analyze.py sbatch_pfb.sh pfb_smoke_prep.sh tests/test_fb_pilot.py tests/fb_pilot_mutation.py pfb_copy_remote.py pfb_copy_launch.sh tests/test_pfb_copy.py"
hdr() { echo "# HEAD $(git -C "$C" rev-parse HEAD)"; echo "# clean clone, $1, $(date -u +%FT%TZ)"
  (cd "$C/nd-unfolding" && shasum -a 256 $NEW $BOUNDF | sed 's/^/# /'); }
VV="$("$V" -c 'import sys, numpy, lightgbm, sklearn; print("Python %s, numpy %s, lightgbm %s, scikit-learn %s" % (sys.version.split()[0], numpy.__version__, lightgbm.__version__, sklearn.__version__))')"
PY=/Users/josephbailey/miniconda3/bin/python3
PYV="Python $($PY -c 'import sys; print(sys.version.split()[0])'), numpy $($PY -c 'import numpy; print(numpy.__version__)'), no lightgbm"
{ hdr "$VV"; for t in test_fb_pilot_s test_fb_pilot test_pfb_copy; do echo "# command: python -B -W ignore -m unittest -v nd-unfolding/tests/$t.py"
  "$V" -B -W ignore -m unittest -v "nd-unfolding/tests/$t.py" 2>&1; echo "# exit $?"; done; } > "$O/tests_lightgbm.txt"
{ hdr "$PYV"; for t in test_fb_pilot_s test_fb_pilot test_pfb_copy; do echo "# command: python3 -B -W ignore -m unittest -v nd-unfolding/tests/$t.py"
  "$PY" -B -W ignore -m unittest -v "nd-unfolding/tests/$t.py" 2>&1; echo "# exit $?"; done; } > "$O/tests_laptop.txt"
{ hdr "$VV, nice 19"; echo "# command: nice -n 19 python -B nd-unfolding/tests/fb_pilot_s_mutation.py --jobs 1"
  nice -n 19 "$V" -B nd-unfolding/tests/fb_pilot_s_mutation.py --jobs 1 2>&1; echo "# exit $?"; } > "$O/mutation.txt"
{ hdr "bash $(bash --version | head -1)"
  echo "# command: bash -n on the three derived scripts && a compile of the new Python && the copy remote parsed as Python 3.6 (no bytecode kept)"
  bash -n nd-unfolding/sbatch_pfb_s.sh && bash -n nd-unfolding/pfb_s_smoke_prep.sh && bash -n nd-unfolding/pfb_s_copy_launch.sh \
    && "$PY" -c 'import sys; [compile(open(f).read(), f, "exec") for f in sys.argv[1:]]' nd-unfolding/fb_pilot_s.py \
       nd-unfolding/fb_pilot_s_analyze.py nd-unfolding/tests/test_fb_pilot_s.py nd-unfolding/tests/fb_pilot_s_derived.py \
       nd-unfolding/tests/fb_pilot_s_mutation.py nd-unfolding/pfb_s_copy_remote.py \
    && "$PY" -c 'import ast, sys; ast.parse(open(sys.argv[1]).read(), feature_version=(3, 6))' nd-unfolding/pfb_s_copy_remote.py 2>&1; echo "# exit $?"
  echo "# clone status: $(git status --porcelain --untracked-files=all | wc -l | tr -d ' ') lines"; } > "$O/syntax.txt"
echo done
