# Portable copies of the reference-free mutant runners (rewrite-helper, 2026-12-10)

**Status (compute-director ruling, 2026-12-10):** `mutants-delta/{run.sh,spot.sh}` and `mutants-read1/{run.sh,spot.sh}` here are the **current version**: use them for every future run.
`../mutants-delta/{run.sh,spot.sh}` and `../mutants-read1/{run.sh,spot.sh}` are the **historical record** of how the committed outputs beside them were made. They are kept byte-identical and are not used for new work
(the laptop check below does not run them: they need the old session scratch directories).

**Inputs gone (ops-director, 2026-12-10):** the originals' mirror inputs (`~/local-research/wt-ens-refree`) no longer exist on the laptop, so the historical outputs cannot be rerun as recorded; the laptop check below cannot run either, and the compute-director accepted a static diff of each original against its copy instead.

For the compute-director's pull-forward (ops-director brief, 2026-12-10). The originals
`../mutants-delta/{run.sh,spot.sh}` and `../mutants-read1/{run.sh,spot.sh}` (blobs at `d87d484d6f189de802dbc481ebf375f1adab6745`:
016626c01022a77fb32acee9b550df7b68820659, 56f254a5826acd7d48ac23362498bd2532db6cce,
59dce2d472e6360a8fda3769ace4195f540f82d1, d37c99a2fe222d01df03e899870f511f2c95d397) are MANIFEST
`immutable yes` records and are **unchanged**. The copies here take, from the environment:
- `PY` (default: the first `python3` on PATH), replacing `/Users/josephbailey/miniconda3/bin/python3`;
- `MUT_DIR` (required, fails closed), the scratch directory holding `mutants.py` and `spot.sh`, replacing
  `/private/tmp/claude-501/s/598715867534/scratchpad/mut-refree3` (delta) and `…/mut-refree2` (read1);
- `MUT_WT` (required, fails closed), replacing `/Users/josephbailey/local-research/wt-ens-refree`.

run.sh exports PY and MUT_DIR to spot.sh. Nothing else changed ([`diff-vs-original.txt`](diff-vs-original.txt)).
As before, run.sh prints `DONE` and exits 0 even when its python is missing; that is the original's behaviour, kept.

**VM proofs** ([`vm-proof-mutants-delta.txt`](vm-proof-mutants-delta.txt), [`vm-proof-mutants-read1.txt`](vm-proof-mutants-read1.txt)):
the original fails on the laptop python. The copy with `MUT_DIR` unset refuses (rc 1). The copy run with a baseline-only
`mutants.py` fixture (the committed list's `__BASELINE__` entries, shown in the receipt) starts only
`/home/agent/venv-parity/bin/python3`: 6 processes per family. Baselines: refree and code_guard / ll5d_b PASS; ensemble_data
FAILs on the VM (the same environment dependence as the guard suite). At `d87d484d6f189de802dbc481ebf375f1adab6745`, 5 of read1's 39 anchors no longer
match (they would print UNAPPLIED), so read1 must run on the worktree it was written for.

**Laptop command** (ops-director). The originals need the old session scratch directories, so the check runs the COPIES with
today's values and compares each with the committed result:
```
R=/Users/josephbailey/local-research/MINERvA-OmniFold; B=rh/portable-mutant-runners-20261210
P=docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/reference-free-20261209
W=/Users/josephbailey/local-research/wt-ens-refree; git -C $W rev-parse HEAD; git -C $R fetch -q origin
for fam in mutants-delta mutants-read1; do
  M=$(mktemp -d); git -C $R show origin/$B:$P/$fam/mutants.py > $M/mutants.py
  git -C $R show origin/$B:$P/portable-20261210/$fam/spot.sh > $M/spot.sh; chmod +x $M/spot.sh
  git -C $R show origin/$B:$P/portable-20261210/$fam/run.sh > $M/run.sh
  PY=/Users/josephbailey/miniconda3/bin/python3 MUT_DIR=$M MUT_WT=$W bash $M/run.sh > $M/out.txt 2>&1; echo "$fam rc=$?"
  ref=$P/$fam/mutants-delta-run1.txt; [ $fam = mutants-read1 ] && ref=$P/$fam/mutants-refree-run2.txt
  diff <(git -C $R show origin/$B:$ref) $M/out.txt && echo "$fam :: SAME as $ref"; echo "$fam out: $M/out.txt"
done
```
(If `wt-ens-refree` has moved since those runs, a difference can come from the code under test, not the runner; the
printed `rev-parse HEAD` says which.)
