# #2560 (set A's three added batches): 161 named mutants (2026-12-22, ibu-chi)

**161 named: 156 KILLED, 4 SURVIVED, 1 a no-op at this head.** No timeout, no undecided result, and all 3 controls
survived in every part, as they should. No survivor is a fault in the code.

| part | head | mutants | killed |
|---|---|---|---|
| ki2560-2, -3, -4, ki2560r1-1 | `82ebe502eff35c2e45db898815357b7faee8a324` | 148 | 144 |
| ki60last-1 | `6978fd5e582d91675be6a30e4e2ac7e7cf053de5` (#2560 with main merged) | 12, and 6 of the 148 again | 12, and the same result for the 6 |

- `results.tsv`: every mutant, its result, head, part, mutated file and the first test that failed. The parts' own
  output and logs are beside it. They were scored from the logs by `mutreceipt.py`, which refuses a missing mutant, an
  unfinished control, a runner other than the head's, or a result that differs from the runner's own line.
- Runner: `tests/mutants_arrays_a.py` at each head, through `mutfast.py`
  (sha256 `f1d4d972a7fec59344e14627506be484ff79c405849f573638689d46d5855013`). It stops at the first suite with a new
  failure. A timeout or an import error never counts as a kill.
- `ki2560r1-1` ended rc 1 after 28 mutants, on the no-op below. The mutants it had left are the 12 of ki60last-1.
- Eight mutants were killed only by an exception inside named tests (`ERROR`, not `FAIL`). Their suites ran to the end in
  3 to 29 s, so none of these is a timeout or an import error.
- **Login script, 53 mutants, all KILLED.** 47 were scored at `82ebe502`, each by a named test other than the job-name
  one. The merge of main to `6978fd5e` changed nothing in `arrays-a-20261210/`, so those results carry over. The other 6
  ran at `6978fd5e`.

## The 4 survivors

| mutant | why |
|---|---|
| `PL-tag-any` | Equivalent since `9954b9cc`: the next check requires the class's exact tag, so what this one lets through is refused there. |
| `B139-tab-producer-argv-kept` | A test gap. #2611 adds an assertion on `producer_argv` to the batch tables' test. |
| `B139-cm-class-wrong` | A test gap. With the batch tables in #2611, `test_each_roster_class_is_an_A_class_named_by_its_roster` fails on it (tried directly: 149 tests, clean as committed, 2 failures with the mutant). |
| `B139-ft-class-dropped` | A test gap. #2611 adds `test_every_class_is_fetched`. |

The three gaps count as survivors here. #2611's mutant run must kill each of them by a named test.

## The no-op

`FT-u39-dropped` changes nothing at this head, so it has no result here. #2581 gives it a real anchor and it was KILLED there
(`../pr2581-mutants-20261222/results.tsv`).
