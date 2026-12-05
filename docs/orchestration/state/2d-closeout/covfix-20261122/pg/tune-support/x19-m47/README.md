# x19's M47: the classifier fix and M47's rerun alone

The director's ruling, 2026-12-05: fix mutrun's classifier, and do not record M47 as a stated limit.

## What happened

In x19's rerun at ed97b890 (receipts 2c387c1d), the tune-support set was 150 of 151 killed, 0 survived, and 1 INVALID:
`M47 INVALID (an import or collection error: test_loader_and_shell_hooks_refuse): r4: compressed objects not
inflated [3d-unfolding/genie/pg_lib.py]`.

`m47_probe.py` applies M47 alone in mutrun's own `sandbox()` and runs the generate suite. Its output is
`m47_probe.out`:
- rc 1, `FAILED (failures=40, errors=74)`;
- no `_FailedTest`, and no ImportError, ModuleNotFoundError or SyntaxError line;
- every ERROR is the mutated code's own refusal in setUp: `pg_lib.Refusal: root-streamer: a byte count runs past its
  record`.

Under the KILL RULE, that is a kill: FAILs with a non-zero exit, and an error raised by the mutated code is detectable
behaviour.

The classifier read it as INVALID because of `collect = [n for n, c in errs if "_FailedTest" in c or "loader" in c]`.
Python 3.12+ prints `ERROR: name (module.Class.name)`, so `c` holds the test's own name. The test
`test_loader_and_shell_hooks_refuse` holds "loader".

## The fix

The fix is one line in `../../mutrun.py`:
`collect = [n for n, c in errs if c.startswith("unittest.loader.")]`.
This matches unittest's loader class (for example `unittest.loader._FailedTest`) and never a test's name.

`../../test_mutrun.py` tests the classifier on lines recorded in committed logs, not lines typed by hand:
- M47's ERROR line, from `m47_probe.out`, must classify as KILLED.
- A real `_FailedTest` import error must classify as INVALID, both as its line alone and as its whole block. The line
  is `ERROR: test_branch_select (unittest.loader._FailedTest.test_branch_select)`, from
  docs/orchestration/state/next-preparation-20261009/selective-io/logs/full/frozen-at-head-a35b1a3f/sb1-prep_test_branch_select.txt:3.

The test was checked against the classifier in both directions, in copies:
- the old classifier fails the M47 test;
- a classifier with no loader check fails the `_FailedTest` test.

## Why M47 alone is enough (the director's condition 4)

The new condition is narrower than the old one. Any `c` that starts with `unittest.loader.` holds "loader", so the
new `collect` is a subset of the old one. The ImportError line rule is unchanged. The change can therefore only turn
an INVALID into a kill or a survivor. It cannot change a KILLED or a SURVIVED verdict.

In round 19's x19 rerun, M47 was the only INVALID across both sets: install 194 of 194 killed with 0 invalid, and
tune-support 150 of 151 killed with 1 invalid (M47). So M47, rerun alone through the fixed runner, is the only
verdict the change can move.

## The rerun

The rerun is `mutants-m47.log`. It ran through the runner (`R.main` on M47 alone, whose sandbox baseline runs first),
at nice 10 with BLAS and OMP set to 1. It was committed before it was read (ce45c54f), and its verdict is
`1 of 1 killed; 0 invalid; 0 survived`.

## Why the log's "M01" is x19's M47

mutrun numbers each mutant by its 1-based place in the list it is given (`enumerate(mutants, 1)`, mutrun.py:133). The
number therefore depends on the selection:
- x19chain.sh selects `[x for x in m.M if x[0].endswith(("/pg_lib.py", "/pg_replay.sh"))]`, which is 151 of 689;
- the rerun selects `[x for x in m.M if x[3] == "r4: compressed objects not inflated"]`, which is 1 of 689.

The command output below came from tune-support/mutants.py at 056bb93a:
- the description matches exactly one mutant in all of mutants.py;
- that mutant's 1-based place in x19's selection is [47];
- `x19[46] is alone[0]` is True.

The mutant:
- file `3d-unfolding/genie/pg_lib.py`, suite `generate`;
- anchor `                if objlen > len(data):                        # compressed: inflate every block`;
- new `                if False:`.

| run | log line |
|---|---|
| x19 rerun (mutants-r19.log:51) | `M47 INVALID (…): r4: compressed objects not inflated [3d-unfolding/genie/pg_lib.py]` |
| alone (mutants-m47.log) | `M01 KILLED by …: r4: compressed objects not inflated [3d-unfolding/genie/pg_lib.py]` |
