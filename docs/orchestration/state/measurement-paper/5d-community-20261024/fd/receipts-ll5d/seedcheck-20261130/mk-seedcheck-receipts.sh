#!/bin/bash
# Receipts for the test-only seed-check change (cov2d's conditions, 2026-11-30): test_ll5d at PYTHONHASHSEED 0 and 17,
# test_ll5d_b at 0, and ll5d_a1a_mutation.py, from a clean detached checkout of $2. Writes to $1; never into the checkout.
set -u
OUT=$1; REV=$2; R=/Users/josephbailey/local-research/MINERvA-OmniFold
C=$(mktemp -d)/c; git -C "$R" worktree add -q --detach "$C" "$REV"; mkdir -p "$OUT"
P126=/Users/josephbailey/miniconda3/bin/python3
H=$(git -C "$C" rev-parse HEAD)
hdr() {
  echo "# $1"
  echo "# date $(date -u +%FT%TZ)  made at HEAD $H, a clean checkout (porcelain $(git -C "$C" status --porcelain | wc -l | tr -d ' '))"
  echo "# python $($P126 -c 'import sys,numpy;print(sys.version.split()[0], "numpy", numpy.__version__)')"
  (cd "$C/nd-unfolding" && shasum -a 256 ll5d.py ll5d_b.py fd_1b_c2.py tests/test_ll5d.py tests/test_ll5d_b.py tests/ll5d_a1a_mutation.py | sed 's/^/# /')
}
cd "$C/nd-unfolding"
T="OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1"
for s in 0 17; do
  f="$OUT/test_ll5d-numpy126-seed$s.txt"; { hdr "test_ll5d.py at PYTHONHASHSEED=$s, numpy 1.26" ; (cd tests && env PYTHONHASHSEED=$s $T $P126 -B test_ll5d.py) 2>&1; echo "# rc=$?"; } > "$f"
done
f="$OUT/test_ll5d_b-numpy126-seed0.txt"; { hdr "test_ll5d_b.py at PYTHONHASHSEED=0, numpy 1.26"; (cd tests && env PYTHONHASHSEED=0 $T $P126 -B test_ll5d_b.py) 2>&1; echo "# rc=$?"; } > "$f"
f="$OUT/ll5d_a1a_mutation.txt"; { hdr "ll5d_a1a_mutation.py"; env $T $P126 -B tests/ll5d_a1a_mutation.py 2>&1; echo "# rc=$?"; } > "$f.tmp"; echo "# killed $(grep -c '^MUTATION KILLED' "$f.tmp")" >> "$f.tmp"; mv "$f.tmp" "$f"
echo "porcelain_after= $(git -C "$C" status --porcelain | wc -l | tr -d ' ')"
cd /; git -C "$R" worktree remove --force "$C"
for f in "$OUT"/*.txt; do echo "$(basename "$f"): $(grep -E '^Ran |^OK|^FAILED|UNMUTATED|ALL-KILLED|MUTATION-CHECK FAILED|^# rc=' "$f" | tr '\n' ' ') killed=$(grep -c '^MUTATION KILLED' "$f")"; done
