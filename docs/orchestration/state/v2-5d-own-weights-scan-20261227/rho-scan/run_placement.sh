#!/usr/bin/env bash
# placement.py, once, into placement/. EXPLORATORY: decided after the scan's result was known; it changes no declared set.
# It refuses unless everything here is committed, the programs it imports have the bytes with which the scan ran, and no output was ever committed.
set -euo pipefail
here=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd); repo=$(git -C "$here" rev-parse --show-toplevel); rel=${here#"$repo"/}
py=/Users/josephbailey/miniconda3/bin/python3; zen=nd-unfolding/v2_run_zen.py; v1=docs/orchestration/state/2d-closeout/ref7-rho-scan-receipt-20261208
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_CORETYPE=Zen
stop() { echo "STOP: $*" >&2; exit 3; }
cd "$repo"
[ -z "$(git status --porcelain -- "$rel" "$v1" nd-unfolding)" ] || stop "uncommitted changes"
ran=$(git show "HEAD:$rel/scan/commit.txt")
git diff --quiet "$ran" -- "$rel/rho_scan_139.py" "$rel/fifty_digits.py" "$v1/rho_lib.py" $zen || stop "a program has changed since the scan ran at $ran"
[ -z "$(git log --oneline -1 HEAD -- "$rel/placement")" ] && [ ! -e "$here/placement" ] || stop "an output exists already"
out=$here/placement; mkdir "$out"; git rev-parse HEAD > "$out/commit.txt"; date -u +%FT%TZ > "$out/when.txt"; rc=0
"$py" -I -B $zen "$here/placement.py" --pins "$here/pins.json" --blocks "$here/blocks/blocks.npz" --rho0 "$here/rho0.json" --run "$here/scan/out/run.txt" --scan "$here/scan/out/scan.tsv" \
  --out-tsv "$out/placement.tsv" > "$out/run.txt" 2> "$out/err.txt" || rc=$?
echo "rc $rc" | tee "$out/rc.txt"; date -u +%FT%TZ >> "$out/when.txt"
(cd "$out" && sha256sum ./*); exit $rc                          # nothing else is shown: the output is committed before anyone reads it
