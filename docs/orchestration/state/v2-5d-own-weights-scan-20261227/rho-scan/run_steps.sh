#!/usr/bin/env bash
# The steps of DECLARATION.md section 8 (in ../../v2-5d-20261222/rho-scan/) once more with the covariance of 27 December, one per call. The outputs go to fixed folders beside this script.
#   run_steps.sh old-inputs Q_R.npz   step 3: the old script twice, the new script, comparisons 0, I and II (it stops at the first FAIL)   -> old-inputs/
#   run_steps.sh pins                 before step 4: the names and sha256 of the new projection's committed files, for both sets              -> pins.json, pins-without-scaling.json
#   run_steps.sh blocks               step 4: the blocks of the projection's covariance, checks 1 to 5                                    -> blocks/
#   run_steps.sh blocks-without-scaling   after it, committed: the second set's blocks                                                    -> blocks-without-scaling/
#   run_steps.sh scan                 step 6: the scan, once: first with the scaling (scan/out), then without it (scan/without-scaling)       -> scan/
# Both sets are ADDITION-2-main-uncertainty.md's (a09d60c4a50456db485a1bacdba1b0056d22343401fd15110d90f8c27fb904c2): one run, two readings, the same program and limits.
# Every step refuses unless the bound declaration is on main and everything here is committed, and never overwrites an output. The scan also refuses unless
# the three committed comparisons end in PASS, its programs have the bytes with which comparison I ran, and no scan was ever committed.
set -euo pipefail
here=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd); repo=$(git -C "$here" rev-parse --show-toplevel); rel=${here#"$repo"/}
py=/Users/josephbailey/miniconda3/bin/python3; zen=$repo/nd-unfolding/v2_run_zen.py; v1=docs/orchestration/state/2d-closeout/ref7-rho-scan-receipt-20261208; old=$repo/$v1
decl=docs/orchestration/state/v2-5d-20261222/rho-scan/DECLARATION.md; new=docs/orchestration/state/v2-5d-own-weights-20261227/projection; less=docs/orchestration/state/v2-5d-own-weights-20261227/without-scaling/projection
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_CORETYPE=Zen
step=$1
stop() { echo "STOP: $*" >&2; exit 3; }
cd "$repo"
[ -z "$(git status --porcelain -- "$rel" "$v1" nd-unfolding)" ] || stop "uncommitted changes"
bound=0bd7dec17a7c7e9378b40e7da63c0c4d0e6e76e95adf7f5df2176b8e5927fe89
[ "$(git show "origin/main:$decl" | sha256sum | cut -c1-64)" = $bound ] || stop "the bound declaration is not on main"
[ "$(sha256sum < "$old/rho_scan.py" | cut -c1-64)" = eed9b48315654410737bdd91526fd6f124f34ea1763cd3b4dcdef260ebfaf71b ] || stop "not version 1's script"
programs=("$rel/rho_scan_139.py" "$rel/fifty_digits.py" "$v1/rho_lib.py")
go() { # NAME PROGRAM ARGS: run.txt holds standard output only, err.txt the kernel's name and any error
  local name=$1 rc=0; shift; mkdir "$out/$name"
  "$py" -I -B "$zen" "$@" --out-tsv "$out/$name/scan.tsv" > "$out/$name/run.txt" 2> "$out/$name/err.txt" || rc=$?
  echo "rc $rc" | tee "$out/$name/rc.txt"; [ $rc = 0 ] || stop "$name ended with rc $rc. Commit the output before anyone reads it, then tell the director"
}
compare() { local n=$1 rc=0; shift; "$py" -I -B "$here/compare_old.py" "$n" "$@" > "$out/compare-$n.txt" || rc=$?; tail -1 "$out/compare-$n.txt"; [ $rc = 0 ] || stop "comparison $n"; }
passed() { [ "$(git show "HEAD:$rel/old-inputs/compare-$1.txt" 2>/dev/null | tail -1)" = "comparison $1: PASS" ] || stop "comparison $1 is not committed with PASS"; }
pin() { local folder=$1 to=$2 sep= f; shift 2      # FOLDER NAME FILES: the committed files' sha256
  { printf '{"folder": "%s/",\n "sha256": {' "$folder"
    for f in "$@"; do git cat-file -e "HEAD:$folder/$f" || stop "$f is not committed in $folder"
      printf '%s\n  "%s": "%s"' "$sep" "$f" "$(git show "HEAD:$folder/$f" | sha256sum | cut -c1-64)"; sep=,; done; printf '}}\n'; } > "$here/$to.tmp"
  mv "$here/$to.tmp" "$here/$to"; cat "$here/$to"; }
begin() { out=$here/$1; [ ! -e "$out" ] || stop "$1 exists"; mkdir "$out"
  git rev-parse HEAD > "$out/commit.txt"
  echo "$step, $(date -u +%FT%TZ), $("$py" -I -c 'import sys, numpy, scipy; print("python", sys.version.split()[0], "numpy", numpy.__version__, "scipy", scipy.__version__)')" | tee "$out/when.txt"; }
case $step in
  old-inputs) qr=$2; release=$repo/docs/orchestration/state/precharge-20261125/inputs/replay/release.root; begin old-inputs
    go first "$old/rho_scan.py" --qr "$qr" --release "$release"
    go second "$old/rho_scan.py" --qr "$qr" --release "$release"
    compare 0 "$out/first" "$out/second"
    go new "$here/rho_scan_139.py" --old-2d "$qr"
    compare I "$out/first" "$out/new"
    compare II "$out/first" "$old" "$out/new" ;;
  pins) [ ! -e "$here/pins.json" ] && [ ! -e "$here/pins-without-scaling.json" ] || stop "pins.json exists"
    pin "$new" pins.json inputs.json.txt projection/projection.npz projection/projection.json comparison/comparison.json
    pin "$less" pins-without-scaling.json projection/projection.npz projection/projection.json comparison/comparison.json; exit 0 ;;
  blocks) for f in pins.json pins-without-scaling.json; do git cat-file -e "HEAD:$rel/$f" || stop "$f is not committed"; done
    begin blocks; rc=0
    "$py" -I -B "$zen" "$here/write_blocks.py" "$here/pins.json" "$out/blocks.npz" > "$out/blocks.txt" 2>&1 || rc=$?
    echo "rc $rc" >> "$out/blocks.txt"; cat "$out/blocks.txt"; [ $rc = 0 ] || stop "the blocks were not written. Commit this folder and tell the director" ;;
  blocks-without-scaling) git cat-file -e "HEAD:$rel/blocks/digests.json" || stop "blocks/digests.json is not committed"
    begin blocks-without-scaling; rc=0
    "$py" -I -B "$zen" "$here/blocks_without_scaling.py" "$here/blocks/blocks.npz" "$here/pins-without-scaling.json" "$out/blocks.npz" > "$out/blocks.txt" 2>&1 || rc=$?
    echo "rc $rc" >> "$out/blocks.txt"; cat "$out/blocks.txt"; [ $rc = 0 ] || stop "the second set's blocks were not written. Commit this folder and tell the director" ;;
  scan)
    passed 0; passed I; passed II
    ran=$(git show "HEAD:$rel/old-inputs/commit.txt")
    git diff --quiet "$ran" -- "${programs[@]}" || stop "a program has changed since comparison I ran at $ran"
    [ -z "$(git log --oneline -1 HEAD -- "$rel/scan")" ] || stop "a scan is already committed"
    for f in rho0.json rho0-without-scaling.json; do git cat-file -e "HEAD:$rel/$f" || stop "$f is not committed"; done
    if git cat-file -e "HEAD:$rel/blocks/digests.json" 2>/dev/null; then
      git cat-file -e "HEAD:$rel/blocks-without-scaling/digests.json" 2>/dev/null || stop "the second set's blocks are not committed"
      with=(--blocks "$here/blocks/blocks.npz"); without=(--blocks "$here/blocks-without-scaling/blocks.npz")
    elif git show "HEAD:$rel/blocks/blocks.txt" | grep -Eq '^(STOP|refused: )'; then with=(--without-blocks); without=(--without-blocks); echo "the blocks were refused: families B and B' alone"
    else stop "blocks/ holds neither committed digests nor a committed refusal"; fi
    begin scan
    go out "$here/rho_scan_139.py" --pins "$here/pins.json" "${with[@]}" --rho0 "$here/rho0.json"
    go without-scaling "$here/rho_scan_139.py" --pins "$here/pins-without-scaling.json" "${without[@]}" --rho0 "$here/rho0-without-scaling.json"
    sha256sum "$out"/out/* "$out"/without-scaling/* ;;                                  # nothing else is shown: the output is committed before anyone reads it
  *) stop "unknown step $step" ;;
esac
echo "done, $(date -u +%FT%TZ)" | tee -a "$out/when.txt"
