#!/bin/bash
# Package v2.3 full receipts: every test suite and mutant runner of the package, at one head, in a separate clean
# worktree, nice 10, one thread. Output outside the tree; committed afterwards. Run only after the card-read campaign.
# Integrity (closure read v23-2, findings 8 and 9; the director's ruling): git status's own exit code is checked at launch
# and at the end; a step whose directory or file is missing refuses; every step's return code is recorded and enforced;
# the end gate writes ALL-DONE only if HEAD is still EXPECTED_HEAD, the tree is clean and every step returned 0, else
# INVALID with exit 1.
set -u
S=/private/tmp/claude-501/-Users-josephbailey-local-research-MINERvA-OmniFold/7e3f49f7-e8e4-452d-b380-399d4f6c529e/scratchpad
W=$S/wtV23run
A=$W/docs/orchestration/state/measurement-paper/5d-community-20261024/fd/fdbias-v2-20261130/amendA
O=$S/v23-full-receipts-r3   # a fresh directory for each run
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
mkdir "$O" || { echo "REFUSED: $O already exists or cannot be made (the output must be fresh)" >&2; exit 2; }
LOAD1=$(sysctl -n vm.loadavg | awk '{print $2}')   # the 1-minute load at launch (the director: under 12)
[[ "$LOAD1" =~ ^[0-9]+(\.[0-9]+)?$ ]] || { echo "REFUSED: the 1-minute load '$LOAD1' is not a number" > "$O/DONE"; exit 2; }
awk -v l="$LOAD1" 'BEGIN { exit !(l < 12) }' || { echo "REFUSED: 1-minute load $LOAD1 is not under 12" > "$O/DONE"; exit 2; }
EXPECTED_HEAD=817bae3873a19d64e4ab0cfd21da646039b3092e   # the head the director GOes
H=$(git -C "$W" rev-parse HEAD) || { echo "REFUSED: git rev-parse failed in $W" > "$O/DONE"; exit 2; }
[ "$H" = "$EXPECTED_HEAD" ] || { echo "REFUSED: $W is at $H, not EXPECTED_HEAD $EXPECTED_HEAD" > "$O/DONE"; exit 2; }
ST=$(GIT_OPTIONAL_LOCKS=0 git -C "$W" status --porcelain) || { echo "REFUSED: git status failed in $W" > "$O/DONE"; exit 2; }
[ -z "$ST" ] || { echo "REFUSED: $W is not clean" > "$O/DONE"; exit 2; }
failed=""
for spec in \
  "manifest test_make_ratio_manifest.py tests-gen-v2.3.txt" \
  "manifest test_readset.py tests-v2.3.txt" \
  "manifest test_mutant_runners.py runner-tests-v2.3.txt" \
  "adapters test_adapter_iii.py harness-iii-v2.3.txt" \
  "adapters test_adapters.py harness-v2.3.txt" \
  "adapters test_mutant_runners.py runner-tests-v2.3.txt" \
  "a0l test_a0l.py tests-v2.3.txt" \
  "a0l test_mutant_runner.py runner-tests-v2.3.txt" \
  "closure-fetch test_mutants_cnf_runner.py runner-tests-cnf.txt" \
  ". test_mutant_verdicts.py mutant-verdicts-tests-v2.3.txt" \
  "manifest mutants_make_ratio_manifest.py mutants-gen-v2.3.txt" \
  "manifest mutants_readset.py mutants-v2.3.txt" \
  "adapters mutants_adapter_iii.py mutants-iii-v2.3.txt" \
  "a0l mutants_a0l.py mutants-v2.3.txt" \
  "adapters mutants_adapters.py mutants-v2.3.txt"; do
  set -- $spec
  [ -d "$A/$1" ] && [ -f "$A/$1/$2" ] || { echo "REFUSED: step $1/$2 is missing in $W" > "$O/DONE"; exit 2; }
  mkdir -p "$O/$1" || { echo "REFUSED: cannot make $O/$1" > "$O/DONE"; exit 2; }
  f="$O/$1/$3"
  { echo "# head $H; cd amendA/$1; nice -n 10 python3 -I -B $2; $(date -u +%FT%TZ)"
    echo "# TMPDIR=${TMPDIR-unset}; free: $(df -k "$W" | tail -1); load at launch (1-minute) $LOAD1; now: $(sysctl -n vm.loadavg)"; } > "$f"
  ( cd "$A/$1" || exit 97; nice -n 10 python3 -I -B "$2" ) >> "$f" 2>&1
  rc=$?
  echo "RC=$rc" >> "$f"
  [ "$rc" = 0 ] || failed="$failed $1/$2:rc=$rc"
done
HEND=$(git -C "$W" rev-parse HEAD); hrc=$?
ST2=$(GIT_OPTIONAL_LOCKS=0 git -C "$W" status --porcelain); src=$?
DIRTY=$(printf '%s' "$ST2" | grep -c .)
TAIL="load-at-launch=$LOAD1 load-at-end=$(sysctl -n vm.loadavg | awk '{print $2}') end $(date -u +%FT%TZ)"
if [ "$hrc" = 0 ] && [ "$src" = 0 ] && [ "$HEND" = "$EXPECTED_HEAD" ] && [ -z "$ST2" ] && [ -z "$failed" ]; then
  echo "ALL-DONE head-at-end $HEND dirty=0 every-step-rc=0 $TAIL" > "$O/DONE"
else
  echo "INVALID head-at-end $HEND (rev-parse rc $hrc) status-rc=$src dirty=$DIRTY failed-steps:${failed:- none} $TAIL" > "$O/DONE"
  exit 1
fi
