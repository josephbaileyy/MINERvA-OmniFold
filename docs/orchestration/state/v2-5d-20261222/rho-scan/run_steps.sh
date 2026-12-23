#!/usr/bin/env bash
# The steps of DECLARATION.md section 8 that this lane runs, one per call. Each refuses to start unless the declaration is on main as bound and the folder's
# files are committed, and refuses to overwrite an output.
#   run_steps.sh old-inputs OUT Q_R.npz     step 3: the old script twice, the new script, comparisons 0, I and II (in this order; it stops at the first FAIL)
#   run_steps.sh blocks     OUT             step 4: the blocks of the projection's covariance, checks 1 to 5
#   run_steps.sh scan       OUT             step 6: the scan, once
set -euo pipefail
here=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd); repo=$(git -C "$here" rev-parse --show-toplevel); rel=${here#"$repo"/}
py=/Users/josephbailey/miniconda3/bin/python3; zen=$repo/nd-unfolding/v2_run_zen.py; old=$repo/docs/orchestration/state/2d-closeout/ref7-rho-scan-receipt-20261208
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_CORETYPE=Zen
step=$1; mkdir -p "$2"; out=$(cd "$2" && pwd)
stop() { echo "STOP: $*" >&2; exit 3; }
[ -z "$(git -C "$repo" status --porcelain -- "$rel" "$old" "$repo/nd-unfolding")" ] || stop "uncommitted changes"
bound=0bd7dec17a7c7e9378b40e7da63c0c4d0e6e76e95adf7f5df2176b8e5927fe89
[ "$(git -C "$repo" show "origin/main:$rel/DECLARATION.md" | sha256sum | cut -c1-64)" = $bound ] || stop "the bound declaration is not on main"
[ "$(sha256sum < "$old/rho_scan.py" | cut -c1-64)" = eed9b48315654410737bdd91526fd6f124f34ea1763cd3b4dcdef260ebfaf71b ] || stop "not version 1's script"
new() { [ ! -e "$out/$1" ] || stop "$out/$1 exists"; mkdir "$out/$1"; }
go() { # NAME PROGRAM ARGS: run.txt holds standard output only, err.txt the kernel's name and any error
  local name=$1 rc=0; shift; new "$name"
  "$py" -I -B "$zen" "$@" --out-tsv "$out/$name/scan.tsv" > "$out/$name/run.txt" 2> "$out/$name/err.txt" || rc=$?
  echo "rc $rc" > "$out/$name/rc.txt"; [ $rc = 0 ] || stop "$name: rc $rc, see $out/$name/err.txt and the last lines of run.txt"
}
compare() { local n=$1 rc=0; shift; "$py" -I -B "$here/compare_old.py" "$n" "$@" > "$out/compare-$n.txt" || rc=$?; tail -1 "$out/compare-$n.txt"; [ $rc = 0 ] || stop "comparison $n"; }
echo "$step at $(git -C "$repo" rev-parse HEAD), $(date -u +%FT%TZ), $("$py" -I -c 'import sys, numpy, scipy; print("python", sys.version.split()[0], "numpy", numpy.__version__, "scipy", scipy.__version__)')" | tee "$out/$step.when.txt"
case $step in
  old-inputs) qr=$3; release=$repo/docs/orchestration/state/precharge-20261125/inputs/replay/release.root
    go first "$old/rho_scan.py" --qr "$qr" --release "$release"
    go second "$old/rho_scan.py" --qr "$qr" --release "$release"
    compare 0 "$out/first" "$out/second"
    go new "$here/rho_scan_139.py" --old-2d "$qr"
    compare I "$out/first" "$out/new"
    compare II "$out/first" "$old" "$out/new" ;;
  blocks) [ ! -e "$out/blocks.npz" ] || stop "$out/blocks.npz exists"
    "$py" -I -B "$zen" "$here/write_blocks.py" "$repo/docs/orchestration/state/v2-5d-20261222/projection/inputs.json.txt" \
      999441db8acc5aac75c6f8cdd77c572404b7ce6844c0043952a4d64258e1705d "$out/blocks.npz" 2>&1 | tee "$out/blocks.txt" ;;
  scan) # nothing of it is shown: the output is committed before anyone reads it
    git -C "$repo" cat-file -e "HEAD:$rel/old-inputs/compare-II.txt" || stop "comparisons 0, I and II are not committed"
    go scan "$here/rho_scan_139.py" --blocks "$here/blocks/blocks.npz" --rho0 "$here/rho0.json"
    sha256sum "$out"/scan/* ;;
  *) stop "unknown step $step" ;;
esac
echo "done, $(date -u +%FT%TZ)" | tee -a "$out/$step.when.txt"
