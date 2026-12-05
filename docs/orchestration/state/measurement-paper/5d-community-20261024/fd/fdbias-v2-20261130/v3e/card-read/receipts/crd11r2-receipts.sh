#!/bin/bash
# Package (b) v1.1 round-2 receipts: harness and mutants at one head, in the separate clean worktree wtCRrun, nice 10,
# one thread. Each receipt records `ls -d /tmp/crd-harness.* | wc -l` before and after its step (the director's canary
# condition: 0 leftover directories). Output outside the tree; committed afterwards.
set -u
S=/private/tmp/claude-501/-Users-josephbailey-local-research-MINERvA-OmniFold/7e3f49f7-e8e4-452d-b380-399d4f6c529e/scratchpad
W=$S/wtCRrun
T=$W/docs/orchestration/state/measurement-paper/5d-community-20261024/fd/fdbias-v2-20261130/v3e/card-read
O=$S/crd11r2-receipts
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
unset TMPDIR    # as in the mutant runner's harness environment: the harness's mkdtemp must land in /tmp
EXPECTED_HEAD=00bfc8565355cc6305f3c79f12d108fe6782121f   # the head the director GOes
H=$(git -C "$W" rev-parse HEAD)
[ "$H" = "$EXPECTED_HEAD" ] || { echo "REFUSED: $W is at $H, not EXPECTED_HEAD $EXPECTED_HEAD" > "$O/DONE"; exit 2; }
[ -z "$(GIT_OPTIONAL_LOCKS=0 git -C "$W" status --porcelain)" ] || { echo "REFUSED: $W is not clean" > "$O/DONE"; exit 2; }
left() { ls -d /tmp/crd-harness.* 2>/dev/null | wc -l | tr -d ' '; }
for spec in "harness-crd.py harness-v1.1-r2.txt" "test_mutants_crd_runner.py runner-tests-v1.1-r2.txt" "mutants-crd.py mutants-v1.1-r2.txt"; do
  set -- $spec
  ( cd "$T" && { echo "# head $H; python3 -I $1; $(date -u +%FT%TZ)"; echo "# leftover /tmp/crd-harness.* before: $(left)";
      echo "# TMPDIR=${TMPDIR-unset}; tempfile.gettempdir()=$(python3 -I -c 'import tempfile; print(tempfile.gettempdir())')";
      nice -n 10 python3 -I -B "$1" 2>&1; echo "RC=$?"; echo "# leftover /tmp/crd-harness.* after: $(left)"; } > "$O/$2" )
done
echo "ALL-DONE head-at-end $(git -C "$W" rev-parse HEAD) dirty=$(GIT_OPTIONAL_LOCKS=0 git -C "$W" status --porcelain | wc -l | tr -d ' ') leftover=$(left) end $(date -u +%FT%TZ)" > "$O/DONE"
