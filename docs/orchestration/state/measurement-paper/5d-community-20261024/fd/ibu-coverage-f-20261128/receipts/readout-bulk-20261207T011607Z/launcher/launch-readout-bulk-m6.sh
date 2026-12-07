#!/bin/bash
# IBUCOV-F bulk readout (IBUCOV-F-DECLARATION.md section 7; BINDING-3 amendment 5, Order step 6).
# LOCAL ONLY: no NERSC contact, nothing written in the repo. The record and its nulls go to OUTDIR under
# ~/ibucov-data (tune-generator's read ban); nothing is committed before the director's routing ruling.
# Runs the bound readout (fa0317ec) at M6 from the clean ~/ibucovf-M6, on the fetch-bulk OUT as committed in #1785.
set -euo pipefail
REPO=/Users/josephbailey/ibucovf-M6
M=6eff18d03b2749779cb8c8da7e7108c4598f3003
BRANCH=mut/ibucovf-m6-20261206
PY=/Users/josephbailey/miniconda3/bin/python3
P=docs/orchestration/state/measurement-paper/5d-community-20261024/fd/ibu-coverage-f-20261128
FB=/Users/josephbailey/ibucov-data/connects/fetch-bulk-20261206T235621Z
BLOCKS=/Users/josephbailey/ibucov-data/in
SCALE=$REPO/docs/orchestration/state/2d-closeout/c04-repair/products/minos_rescaled.npz
FROZEN=$REPO/$P/receipts/binding-20261129/freeze/of_grade_r.json.txt
FROZEN_SHA=195143e6af4f07343583d780c2e3401d872e824f95ff3fb9e57f733feca85506
READOUT_SHA=fa0317ec8705f239ca94c987f832f948cd67064c89323affd5770f011fd78433
CORE_SHA=f5534316e02b9b2a3c2cd38576907f73cb866fe4186eb3471f0650067f885f6f
SCALE_SHA=8912376ef2a6cfce8bed515cc945d9d5778cf5c838154a685435c3c7ce25416d
BLOCKS_AR23_SHA=c060cb40232e0112ec440951f94841e87fc98b542a165eed2c8242898508a70a
BLOCKS_G18_SHA=55ad7cc4faa4680b49391a9d68f52fcaa707150bd1300915063d66a16be9bfbe
RECEIPT_COMMIT=229c00a8988e1d8735ec038a195361f8a9e799fc
RECEIPT_SUMS=$P/receipts/connects-20261206/fetch-bulk-20261206T235621Z/SHA256SUMS
RECEIPT_SUMS_SHA=e77b21f74a791298c9c416b4133c701ead2cb2309b0c3b323c5c55fe55e14357
N_UNITS_FILES=3397
CHECK=0
case "${1:-}" in "") ;; --check-only) CHECK=1 ;; *) echo "REFUSED: usage: [--check-only]"; exit 2 ;; esac

die() { echo "REFUSED: $*"; exit 3; }
sha() { /usr/bin/shasum -a 256 "$1" | /usr/bin/awk '{print $1}'; }

# 1. the checkout: M6, its branch, clean (untracked included)
[ "$(git -C "$REPO" rev-parse HEAD)" = "$M" ] || die "HEAD of $REPO is not M6"
[ "$(git -C "$REPO" symbolic-ref --short HEAD)" = "$BRANCH" ] || die "$REPO is not on $BRANCH"
st=$(git -C "$REPO" status --porcelain --untracked-files=all) || die "git status failed"
[ -z "$st" ] || die "$REPO is not clean"
# 2. the code and inputs, by sha
[ "$(sha "$REPO/$P/ibucov_f_readout.py")" = "$READOUT_SHA" ] || die "readout sha"
[ "$(sha "$REPO/$P/ibucov_f_core.py")" = "$CORE_SHA" ] || die "core sha"
[ "$(sha "$SCALE")" = "$SCALE_SHA" ] || die "scale sha"
[ "$(sha "$FROZEN")" = "$FROZEN_SHA" ] || die "frozen record sha"
[ "$(sha "$BLOCKS/blocks_g2r_AR23.npz")" = "$BLOCKS_AR23_SHA" ] || die "blocks AR23 sha"
[ "$(sha "$BLOCKS/blocks_g2r_G18.npz")" = "$BLOCKS_G18_SHA" ] || die "blocks G18 sha"
# 3. the environment of the frozen record (amendment 2: no thread variable set)
for v in OMP_NUM_THREADS OPENBLAS_NUM_THREADS MKL_NUM_THREADS VECLIB_MAXIMUM_THREADS; do
  [ -z "${!v+x}" ] || die "$v is set"
done
ver=$("$PY" -I -B -c 'import sys,numpy,scipy;print(sys.version.split()[0],numpy.__version__,scipy.__version__)') || die "python"
[ "$ver" = "3.12.2 1.26.4 1.15.2" ] || die "python/numpy/scipy is $ver, not the frozen record's 3.12.2 1.26.4 1.15.2"
# 4. load and disk
load=$(/usr/sbin/sysctl -n vm.loadavg | /usr/bin/awk '{print int($2)}')
[ "$load" -lt 12 ] || die "load $load >= 12"
free=$(/bin/df -g /System/Volumes/Data | /usr/bin/awk 'NR==2{print $4}')
[ "$free" -ge 25 ] || die "free disk $free GB < 25"
# 5. the read set equals the merged #1785 receipt, file for file
[ "$(cat "$FB.rc")" = "0" ] || die "fetch-bulk rc"
TS=$(date -u +%Y%m%dT%H%M%SZ)
OUTDIR=/Users/josephbailey/ibucov-data/readout-bulk-$TS
[ "$CHECK" = 0 ] || OUTDIR=/Users/josephbailey/ibucov-data/readout-bulk-check-only-$TS
[ ! -e "$OUTDIR" ] || die "$OUTDIR exists"
mkdir "$OUTDIR"
git -C "$REPO" cat-file -e "$RECEIPT_COMMIT^{commit}" || die "receipt commit missing (git fetch)"
git -C "$REPO" show "$RECEIPT_COMMIT:$RECEIPT_SUMS" > "$OUTDIR/receipt-SHA256SUMS" || die "receipt sums"
[ "$(sha "$OUTDIR/receipt-SHA256SUMS")" = "$RECEIPT_SUMS_SHA" ] || die "receipt sums sha"
/usr/bin/grep -E '  \./OUT/(x/units/|bound\.json$)' "$OUTDIR/receipt-SHA256SUMS" > "$OUTDIR/readset.raw" || die "readset grep"
/usr/bin/sed 's#  \./OUT/#  ./#' "$OUTDIR/readset.raw" > "$OUTDIR/readset-SHA256SUMS"
n=$(/usr/bin/wc -l < "$OUTDIR/readset-SHA256SUMS")
[ "$n" -eq $((N_UNITS_FILES + 1)) ] || die "read set has $n lines"
nfs=$(/usr/bin/find "$FB/x/units" -type f | /usr/bin/wc -l)
[ "$nfs" -eq "$N_UNITS_FILES" ] || die "x/units holds $nfs files, not $N_UNITS_FILES"
( cd "$FB" && /usr/bin/shasum -a 256 -c --quiet "$OUTDIR/readset-SHA256SUMS" ) > "$OUTDIR/readset-check.txt" 2>&1 \
  || die "read set differs from the receipt (see $OUTDIR/readset-check.txt)"
echo "local gates passed: M $M, readout $READOUT_SHA, core $CORE_SHA, frozen $FROZEN_SHA, read set $n files = #1785"
if [ "$CHECK" = 1 ]; then echo "check-only: stop before the readout; OUTDIR=$OUTDIR"; exit 0; fi

# 6. the readout
date -u +%Y-%m-%dT%H:%M:%SZ > "$OUTDIR/start_utc.txt"
set +e
/usr/bin/caffeinate -i /usr/bin/nice -n 10 "$PY" -I -B "$REPO/$P/ibucov_f_readout.py" readout \
  --repo "$REPO" --blocks-dir "$BLOCKS" --units "$FB/x/units" --scale "$SCALE" \
  --frozen "$FROZEN" --frozen-sha "$FROZEN_SHA" --bound "$FB/bound.json" \
  --out "$OUTDIR/ibucov_f.json" > "$OUTDIR/stdout.txt" 2> "$OUTDIR/stderr.txt"
rc=$?
set -e
date -u +%Y-%m-%dT%H:%M:%SZ > "$OUTDIR/end_utc.txt"
echo "rc=$rc" > "$OUTDIR/rc.txt"
/usr/bin/tail -n 1 "$OUTDIR/stdout.txt"
echo "OUTDIR=$OUTDIR rc=$rc"
exit "$rc"
