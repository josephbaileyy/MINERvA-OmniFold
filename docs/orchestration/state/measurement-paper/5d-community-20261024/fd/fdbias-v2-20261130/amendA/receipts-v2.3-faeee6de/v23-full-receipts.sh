#!/bin/bash
# Package v2.3 full receipts: every test suite and mutant runner of the package, at one head, in a separate clean
# worktree, nice 10, one thread. Output outside the tree; committed afterwards. Run only after the card-read campaign.
set -u
S=/private/tmp/claude-501/-Users-josephbailey-local-research-MINERvA-OmniFold/7e3f49f7-e8e4-452d-b380-399d4f6c529e/scratchpad
W=$S/wtV23run
A=$W/docs/orchestration/state/measurement-paper/5d-community-20261024/fd/fdbias-v2-20261130/amendA
O=$S/v23-full-receipts-r2   # a fresh directory: the pre-check's output stays as it was
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
EXPECTED_HEAD=faeee6dee68cf7714688ddcfc46fed02d035b3c2   # the head the director GOes
H=$(git -C "$W" rev-parse HEAD)
[ "$H" = "$EXPECTED_HEAD" ] || { echo "REFUSED: $W is at $H, not EXPECTED_HEAD $EXPECTED_HEAD" > "$O/DONE"; exit 2; }
[ -z "$(GIT_OPTIONAL_LOCKS=0 git -C "$W" status --porcelain)" ] || { echo "REFUSED: $W is not clean" > "$O/DONE"; exit 2; }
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
  "manifest mutants_make_ratio_manifest.py mutants-gen-v2.3.txt" \
  "manifest mutants_readset.py mutants-v2.3.txt" \
  "adapters mutants_adapter_iii.py mutants-iii-v2.3.txt" \
  "a0l mutants_a0l.py mutants-v2.3.txt" \
  "adapters mutants_adapters.py mutants-v2.3.txt"; do
  set -- $spec
  mkdir -p "$O/$1"
  ( cd "$A/$1" && { echo "# head $H; python3 -I $2; $(date -u +%FT%TZ)"; echo "# TMPDIR=${TMPDIR-unset}; free: $(df -k "$W" | tail -1)"; nice -n 10 python3 -I -B "$2" 2>&1; echo "RC=$?"; } > "$O/$1/$3" )
done
echo "ALL-DONE head-at-end $(git -C "$W" rev-parse HEAD) dirty=$(GIT_OPTIONAL_LOCKS=0 git -C "$W" status --porcelain | wc -l | tr -d ' ') end $(date -u +%FT%TZ)" > "$O/DONE"
