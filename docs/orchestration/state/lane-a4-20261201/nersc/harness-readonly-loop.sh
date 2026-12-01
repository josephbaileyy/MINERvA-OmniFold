#!/bin/bash
# Harness for nersc-remote.sh's checkout loop, run on its own bytes under a stand-in root (no NERSC access).
set -u
H=$(cd "$(dirname "$0")" && pwd); W=$(mktemp -d); export GIT_CONFIG_GLOBAL=$W/gitconfig GIT_CONFIG_NOSYSTEM=1
git config --global user.name harness; git config --global user.email harness@invalid
P=/pscratch/sd/j/josephrb; ROOT=$W/root
mt() { python3 -c 'import os,sys; print(os.stat(sys.argv[1]).st_mtime_ns)' "$1"; }
pass=0; fail=0; chk() { if [ "$2" = 0 ]; then echo "PASS $1"; pass=$((pass+1)); else echo "FAIL $1"; fail=$((fail+1)); fi; }
row() { grep -F "$1"$'\t' "$2"; }
mk() { d=$ROOT/$1; mkdir -p "$d/nd-unfolding/pet/runtime_runs" "$d/other"; git -C "$d" init -q
  echo a > "$d/nd-unfolding/pet/runtime_runs/x.txt"; echo b > "$d/other/y.txt"
  git -C "$d" add -A; git -C "$d" commit -qm init; sleep 1.1; touch "$d/nd-unfolding/pet/runtime_runs/x.txt" "$d/other/y.txt"; }
# stand-ins: the shared checkout (with its untracked protected dirs) and the frozen gate5 worktree
mk MINERvA-OmniFold; mk gate5-data-only-frozen-377c713
S=$ROOT/MINERvA-OmniFold; mkdir -p "$S/2d-unfolding/baseline_flux" "$S/nd-unfolding/bank_sweep_5d_bkgaware"
echo p > "$S/2d-unfolding/baseline_flux/f"; echo p > "$S/nd-unfolding/bank_sweep_5d_bkgaware/f"
# an untracked directory under an A4 pathspec: a status that lists untracked files would show it as a "??" row
mkdir -p "$S/nd-unfolding/pet/runtime_runs/untracked_dir"; echo u > "$S/nd-unfolding/pet/runtime_runs/untracked_dir/f"
# protected roots holding a .git, unreadable: a stat inside would fail and change the row from skipped-protected
for t in ll5d-pilot-r1 cov2d-run-20261104/inner; do mkdir -p "$ROOT/$t"; git -C "$ROOT/$t" init -q; done
chmod 000 "$ROOT/ll5d-pilot-r1" "$ROOT/cov2d-run-20261104"
I=$S/.git/index; m0=$(mt $I); s0=$(shasum $I | cut -d' ' -f1)
bash "$H/nersc-remote.sh" --loop-only "$ROOT" "$W/out.tsv" "$P/ll5d-pilot-r1" "$P/cov2d-run-20261104/inner"; rc=$?
chk "loop exits 0 ($rc)" $rc
[ "$(mt $I)" = "$m0" ] && [ "$(shasum $I | cut -d' ' -f1)" = "$s0" ]; r=$?; chk "shared checkout's .git/index untouched" $r
[ ! -e "$S/.git/index.lock" ]; r=$?; chk "no index.lock" $r
row "$P/MINERvA-OmniFold" $W/out.tsv | grep -q $'\tchecked\t.*\t0\tcontains-protected=6$'; r=$?; chk "shared checkout checked, 0 changes, contains 6 protected ($(row $P/MINERvA-OmniFold $W/out.tsv | cut -f2-))" $r
row "$P/gate5-data-only-frozen-377c713" $W/out.tsv | grep -q $'\tchecked\t.*\t0\t'; r=$?; chk "frozen gate5 stand-in checked, 0 changes" $r
row "$P/ll5d-pilot-r1" $W/out.tsv | grep -q $'\tskipped-protected\t'"$P/ll5d-pilot-r1"; r=$?; chk "protected root holding a .git is skipped before any stat" $r
row "$P/cov2d-run-20261104/inner" $W/out.tsv | grep -q $'\tskipped-protected\t'"$P/cov2d-run-20261104"; r=$?; chk "a checkout under a protected root is skipped" $r
[ "$(grep -c $'\tnot-a-checkout\t' $W/out.tsv)" -ge 20 ]; r=$?; chk "listed paths absent from the stand-in are reported, not scanned ($(grep -c $'\tnot-a-checkout\t' $W/out.tsv))" $r
chmod 755 "$ROOT/ll5d-pilot-r1" "$ROOT/cov2d-run-20261104"
# negative controls on the same tree: plain status lists the untracked dir and rewrites the stale index
n=$(git -C "$S" status --porcelain -- nd-unfolding/pet/runtime_runs | grep -c '^??'); [ "$n" -ge 1 ]; r=$?; chk "negative control: plain status lists the untracked directory ($n)" $r
[ "$(mt $I)" != "$m0" ]; r=$?; chk "negative control: plain status rewrites the index" $r
# positive control: a tracked change under an A4 path is counted
echo changed > "$S/nd-unfolding/pet/runtime_runs/x.txt"; m3=$(mt $I)
bash "$H/nersc-remote.sh" --loop-only "$ROOT" "$W/out2.tsv"
row "$P/MINERvA-OmniFold" $W/out2.tsv | grep -q $'\tchecked\t.*\t1\t'; r=$?; chk "positive control: a tracked A4-path change is counted" $r
[ "$(mt $I)" = "$m3" ]; r=$?; chk "index untouched with a dirty tree" $r
# refusal control: a copy whose pathspecs include a path above a protected one must refuse
sed 's#^A4_PATHS=(docs/orchestration/runs #A4_PATHS=(2d-unfolding docs/orchestration/runs #' "$H/nersc-remote.sh" > $W/overlap.sh
bash $W/overlap.sh --loop-only "$ROOT" "$W/out3.tsv" > $W/out3.txt; rc=$?
[ "$rc" = 16 ] && grep -q 'REMOTE-REFUSED: pathspec 2d-unfolding overlaps protected' $W/out3.txt; r=$?; chk "refusal control: an overlapping pathspec refuses (rc $rc)" $r
rm -rf "$W"; echo "harness: $pass passed, $fail failed"; [ $fail = 0 ]
