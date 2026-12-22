# setA139 batch 1: its ten mutants at the launch commit (ibu-chi, 2026-12-22)

**Result: 10 of 10 killed,** each by a named failing test; the 3 no-change controls survived; none undecided.

- **Commit:** 8f1d2a6b48f0ab10083a4d5a9cfa97ca2d952d6c, the merge of #2576 that batch 1's debug and production ran from.
- **What they are:** the ten mutants #2576 added or changed (`names.txt`).
- **Baselines:** 0 failing tests and 0 skips, in the mutant copy and in the live tree.
- **Runner:** the package's own `tests/mutants_arrays_a.py` at that commit, unchanged (sha256 in the first line of
  `progress.jsonl`), called through `mutfast.py` (sha256 f1d4d972a7fec59344e14627506be484ff79c405849f573638689d46d5855013).

## Why the wrapper

The runner scores a suite that hits its time limit, or that never reaches its "Ran N tests" line, as KILLED. The wrapper
never does: such a mutant is UNDECIDED and the run ends with exit code 4 (the director's rule, 2026-12-22). It also runs
the quickest suites first and stops at the first new failure, so `progress.jsonl` names the failing tests of that one
suite; a survivor still runs every suite.

## Earlier attempts

Three earlier starts were stopped before any mutant was scored: one with the plain runner, two with the wrapper in its
baseline. Nothing here comes from them.

- `out.txt`: the runner's output
- `progress.jsonl`: one line per suite selection, with times and failing tests
