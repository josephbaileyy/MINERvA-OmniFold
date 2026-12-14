#!/bin/bash
# Affected-test receipts after the 0.60 cap commit: test_fs4_t0 (both interpreters) + the T0 mutation check, clean clone.
HEADSHA=${1:?head}; SRC=${2:?source}; V=${3:?venv python}; O=${4:?out dir}
[ ! -e "$O" ] || { echo "refusing: $O exists" >&2; exit 2; }
TT=$(getconf DARWIN_USER_TEMP_DIR); TT=${TT%/}
W=$(mktemp -d "$TT/t0-cap.XXXXXX") || exit 2
trap 'rm -rf "$W"' EXIT
C=$W/clone; mkdir -p "$O" || exit 2
git clone -q --no-hardlinks "$SRC" "$C" && git -C "$C" -c advice.detachedHead=false checkout -q "$HEADSHA" || exit 2
cd "$C" || exit 2
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 TMPDIR=$TT
PY=/Users/josephbailey/miniconda3/bin/python3
hdr() { echo "# HEAD $(git -C "$C" rev-parse HEAD)"; echo "# clean clone, $1, $(date -u +%FT%TZ); affected-test rerun after the smoke CAP_LEFT 0.60 commit (the director's ruling: rerun only the affected tests)"
  (cd "$C/nd-unfolding" && shasum -a 256 tests/test_fs4_t0.py tests/fs4_t0_mutation.py sbatch_fs4_t0.sh | sed 's/^/# /'); }
for pair in "lightgbm:$V" "laptop:$PY"; do n=${pair%%:*}; p=${pair#*:}
  { hdr "$("$p" -c 'import sys; print("Python", sys.version.split()[0])') ($n)"; echo "# command: python3 -B -W ignore -m unittest -v nd-unfolding/tests/test_fs4_t0.py"
    "$p" -B -W ignore -m unittest -v nd-unfolding/tests/test_fs4_t0.py 2>&1; echo "# exit $?"; } > "$O/tests_$n.txt"
done
{ hdr "nice 19, one worker, BLAS threads 1"; echo "# command: nice -n 19 python3 -B nd-unfolding/tests/fs4_t0_mutation.py --jobs 1"
  nice -n 19 "$PY" -B nd-unfolding/tests/fs4_t0_mutation.py --jobs 1 2>&1; echo "# exit $?"; } > "$O/mutation.txt"
echo done
