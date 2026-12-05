#!/bin/bash
# Package (b) v1.1 round-3 receipts: harness, runner tests and mutants at one head, in the separate clean worktree
# wtCRrun, nice 10, one thread. Each step gets a TMPDIR this script allocates (mktemp -d under the output directory);
# the receipt records its entries after the step, which must be 0, and the script removes it only if empty (rmdir).
# The mutant runner allocates its own per-run parents inside it. Output outside the tree; committed afterwards.
set -u
S=/private/tmp/claude-501/-Users-josephbailey-local-research-MINERvA-OmniFold/7e3f49f7-e8e4-452d-b380-399d4f6c529e/scratchpad
W=$S/wtCRrun
T=$W/docs/orchestration/state/measurement-paper/5d-community-20261024/fd/fdbias-v2-20261130/v3e/card-read
O=$S/crd11r3-receipts
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
mkdir "$O" || { echo "REFUSED: $O already exists or cannot be made (the output must be fresh)" >&2; exit 2; }
LOAD1=$(sysctl -n vm.loadavg | awk '{print $2}')   # the 1-minute load at launch (the director: under 12)
[[ "$LOAD1" =~ ^[0-9]+(\.[0-9]+)?$ ]] || { echo "REFUSED: the 1-minute load '$LOAD1' is not a number" > "$O/DONE"; exit 2; }
awk -v l="$LOAD1" 'BEGIN { exit !(l < 12) }' || { echo "REFUSED: 1-minute load $LOAD1 is not under 12" > "$O/DONE"; exit 2; }
EXPECTED_HEAD=971dff3ebdfadd9ec208ced5be22dc76b45189f1   # the head the director GOes
H=$(git -C "$W" rev-parse HEAD)
[ "$H" = "$EXPECTED_HEAD" ] || { echo "REFUSED: $W is at $H, not EXPECTED_HEAD $EXPECTED_HEAD" > "$O/DONE"; exit 2; }
[ -z "$(GIT_OPTIONAL_LOCKS=0 git -C "$W" status --porcelain)" ] || { echo "REFUSED: $W is not clean" > "$O/DONE"; exit 2; }
left_total=0
for spec in "harness-crd.py harness-v1.1-r3.txt" "test_mutants_crd_runner.py runner-tests-v1.1-r3.txt" "mutants-crd.py mutants-v1.1-r3.txt"; do
  set -- $spec
  D=$(mktemp -d "$O/tmp.$1.XXXXXX") || { echo "REFUSED: mktemp failed" > "$O/DONE"; exit 2; }
  ( cd "$T" && export TMPDIR="$D" && {
      echo "# head $H; cd card-read; TMPDIR=$D nice -n 10 python3 -I -B $1; $(date -u +%FT%TZ)"
      echo "# tempfile.gettempdir()=$(python3 -I -c 'import tempfile; print(tempfile.gettempdir())')"
      echo "# load at launch (1-minute) $LOAD1; now: $(sysctl -n vm.loadavg)"
      nice -n 10 python3 -I -B "$1" 2>&1; echo "RC=$?"; } > "$O/$2" )
  n=$(ls -A "$D" | wc -l | tr -d ' ')
  echo "# runner-dir entries after: $n" >> "$O/$2"
  left_total=$((left_total + n))
  [ "$n" = 0 ] && rmdir "$D"
done
echo "ALL-DONE head-at-end $(git -C "$W" rev-parse HEAD) dirty=$(GIT_OPTIONAL_LOCKS=0 git -C "$W" status --porcelain | wc -l | tr -d ' ') runner-dir-entries=$left_total load-at-launch=$LOAD1 load-at-end=$(sysctl -n vm.loadavg | awk '{print $2}') end $(date -u +%FT%TZ)" > "$O/DONE"
