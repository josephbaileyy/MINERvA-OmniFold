# Portable copies of the V_F p2 mutation runners (rewrite-helper, 2026-12-10)

**Status (compute-director ruling, 2026-12-10):** `mutants_fixes.py` and `mutants_fixes_round3.py` here are the **current version**: use them for every future run.
`../mutants_fixes.py` and `../mutants_fixes_round3.py` are the **historical record** of how the committed outputs beside them were made. They are kept byte-identical and are not used for new work
(the laptop check below runs them once, only as the comparison baseline).

**Inputs gone (ops-director, 2026-12-10):** the originals' mirror inputs (`~/s2r-wt`, `~/vf-p2-fetch-20261126`) no longer exist on the laptop, so the historical outputs cannot be rerun as recorded; the laptop check below cannot run either, and the compute-director accepted a static diff of each original against its copy instead.

For the compute-director's pull-forward (ops-director brief, 2026-12-10). The originals `../mutants_fixes.py` and
`../mutants_fixes_round3.py` (blobs at `d87d484d6f189de802dbc481ebf375f1adab6745`: 234a48ac6ef67e5deab980fbf0cff82444ac5424, 406a8681d11adc9a625c7e0c5992a65755b5b00c) are
MANIFEST `immutable yes` records and are **unchanged**. They already ran pytest with `sys.executable`. The copies here take
`VF_P2_FETCH` from the environment (required, fails closed; it was `/Users/josephbailey/vf-p2-fetch-20261126`), and the
worktree from `MUT_WT` (default `~/s2r-wt`, as before). Nothing else changed ([`diff-vs-original.txt`](diff-vs-original.txt)).

**VM dry runs** ([`vm-dryrun-mutants_fixes.txt`](vm-dryrun-mutants_fixes.txt),
[`vm-dryrun-mutants_fixes_round3.txt`](vm-dryrun-mutants_fixes_round3.txt)): the original fails (no `~/s2r-wt` on the VM), and
the copy with `VF_P2_FETCH` unset refuses (KeyError, rc 1). The copy on a partial copy of the worktree starts only
`/home/agent/venv-parity/bin/python` (16 and 7 processes) and leaves its copy restored. The fetch is laptop-only and the copy is
partial, so the KILLED lines there are **not** a mutation result. At `d87d484d6f189de802dbc481ebf375f1adab6745`, mutants_fixes.py's mutant "weakening allowed"
no longer matches its anchor in vf_readings.py, and the run stops there. It was written at bccf31b5163f846950e9f3207c51f6f4e241c661
(its last commit).

**Laptop command** (ops-director; the original and the copy on the same worktree and fetch, outputs diffed):
```
R=/Users/josephbailey/local-research/MINERvA-OmniFold; B=rh/portable-mutant-runners-20261210
P=docs/orchestration/state/measurement-paper/5d-community-20261024/fd/receipts-vf/p2/mutation; git -C $R fetch -q origin
git -C ~/s2r-wt rev-parse HEAD; git -C ~/s2r-wt status --short | head
O=$(mktemp -d)
for n in mutants_fixes mutants_fixes_round3; do
  git -C $R show origin/$B:$P/$n.py > $O/$n-orig.py; git -C $R show origin/$B:$P/portable-20261210/$n.py > $O/$n-copy.py
  /Users/josephbailey/miniconda3/bin/python3 $O/$n-orig.py > $O/$n-orig.txt 2>&1; echo "$n orig rc=$?"
  VF_P2_FETCH=/Users/josephbailey/vf-p2-fetch-20261126 /Users/josephbailey/miniconda3/bin/python3 $O/$n-copy.py > $O/$n-copy.txt 2>&1; echo "$n copy rc=$?"
  diff <(sed -E 's/ in [0-9.]+s.*//' $O/$n-orig.txt) <(sed -E 's/ in [0-9.]+s.*//' $O/$n-copy.txt) && echo "$n :: SAME"; tail -1 $O/$n-copy.txt
done
```
(The sed drops pytest's timing. If `~/s2r-wt` is past bccf31b5, mutants_fixes.py stops at "weakening allowed", in both the
original and the copy.)
