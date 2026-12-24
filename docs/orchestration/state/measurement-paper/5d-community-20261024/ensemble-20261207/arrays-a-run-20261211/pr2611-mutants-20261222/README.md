# #2611 (the tables of set A's batches b2, b3 and b4): 18 named mutants (2026-12-22, ibu-chi)

**18 named: 18 KILLED, 0 survived.** No timeout and no undecided result. The 3 no-op controls survived in both parts, as they should.

| part | head | mutants | killed |
|---|---|---|---|
| m2611-1, m2611-2 | `cd5c16cedf5127829ca693b8bf5e14bfb5a13141` (#2611's head, merged as `9a61ac61e52052be80f1fa7af31ea56bcf5b5864`) | 9 + 9 | 9 + 9 |

- **Which 18.** Comparing the runner at `cd5c16ce` (1,206 mutants) with the one at #2581's merge `594de24e` (1,201): the 5 that are
  new, the 10 whose definition changed, and the 3 known gaps from #2560. None was removed. The other 1,188 keep their definitions, and
  this run did not repeat them.
- **The 3 gaps from #2560 are closed**, each by a named test:

| mutant | killed by |
|---|---|
| `B139-cm-class-wrong` | `test_each_roster_class_is_an_A_class_named_by_its_roster` |
| `B139-ft-class-dropped` | `test_every_class_is_fetched` |
| `B139-tab-producer-argv-kept` | `test_a_batch_differs_from_setA139_in_the_named_fields_only` |

- `results.tsv`: each mutant with its result, part, mutated file and the first test that failed. `mutreceipt.py` scored it from the
  logs (`*-progress.jsonl`, `*-out.txt`) with `spec2611.json`. It refuses a missing mutant, a control that did not survive, a runner other than
  the head's, or a result that differs from the runner's own line. The run used `mutfast.py` (sha256
  `f1d4d972a7fec59344e14627506be484ff79c405849f573638689d46d5855013`), which never counts a timeout or an import error as a kill.
- **It holds at the merge commit:** no file in `arrays-a-20261210/` differs between `cd5c16ce` and `9a61ac61`.
- Run from a clean clone at that head, 12:57:05Z to 13:42:27Z, both parts rc 0.
