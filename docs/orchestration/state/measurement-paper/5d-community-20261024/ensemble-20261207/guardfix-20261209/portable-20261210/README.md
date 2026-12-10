# Portable copy of mutants_guard.py (rewrite-helper, 2026-12-10)

**Status (compute-director ruling, 2026-12-10):** [`mutants_guard.py`](mutants_guard.py) is the **current version**: use it for every future run.
[`../mutants_guard.py`](../mutants_guard.py) is the **historical record** of how the committed outputs beside it were made. It is kept byte-identical and is not used for new work
(the laptop check below runs it once, only as the comparison baseline).

**Inputs gone (ops-director, 2026-12-10):** the originals' mirror inputs (`~/ensemble-guardfix-mirror-wt`) no longer exist on the laptop, so the historical outputs cannot be rerun as recorded; the laptop check below cannot run either, and the compute-director accepted a static diff of each original against its copy instead.

For the compute-director's pull-forward (ops-director brief, 2026-12-10). The original
[`../mutants_guard.py`](../mutants_guard.py) (blob `29e790d17c42c6632b287df1eb822dad3822286e` at `d87d484d6f189de802dbc481ebf375f1adab6745`) is a
MANIFEST `immutable yes` record and is **unchanged**. [`mutants_guard.py`](mutants_guard.py) here differs only in the
interpreter: `PY = sys.executable` instead of `PY = "/Users/josephbailey/miniconda3/bin/python3"`
([`diff-vs-original.txt`](diff-vs-original.txt)). Usage is unchanged: `mutants_guard.py <mirror worktree> <out.txt>`.

**VM proof** ([`vm-proof.txt`](vm-proof.txt)): with `/home/agent/venv-parity/bin` first on PATH, the original
fails (`FileNotFoundError` for the laptop python), and the copy starts `/home/agent/venv-parity/bin/python` for itself and for
the suite (a sitecustomize probe logs every python process). On the VM the guard suite's own baseline fails, by a count
that varied between runs (47-53 failures, 2 errors), so the copy stops at "BASELINE FAILED: no mutant run" as designed. That
is the suite's environment dependence, not the interpreter, and it is outside this change. The laptop run below is the
behavioural check.

**Laptop command** (ops-director; it runs the original and the copy on the same mirror and diffs their outputs):
```
R=/Users/josephbailey/local-research/MINERvA-OmniFold; B=rh/portable-mutant-runners-20261210
P=docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/guardfix-20261209
MIR=/Users/josephbailey/ensemble-guardfix-mirror-wt   # the mirror named in ../mutants-guard.txt; it must exist
O=$(mktemp -d); git -C $R fetch -q origin
git -C $R show origin/$B:$P/mutants_guard.py > $O/orig.py; git -C $R show origin/$B:$P/portable-20261210/mutants_guard.py > $O/copy.py
/Users/josephbailey/miniconda3/bin/python3 $O/orig.py $MIR $O/orig.txt; echo "orig rc=$?"
/Users/josephbailey/miniconda3/bin/python3 $O/copy.py $MIR $O/copy.txt; echo "copy rc=$?"
git -C $MIR rev-parse HEAD; diff $O/orig.txt $O/copy.txt && echo "GUARD :: SAME"; cat $O/copy.txt
```
