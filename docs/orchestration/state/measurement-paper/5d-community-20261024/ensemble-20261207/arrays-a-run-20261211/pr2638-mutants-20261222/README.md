# #2638 (periods139r's table and the ten items of #2581's review): 33 named mutants (2026-12-22, ibu-chi)

**33 named: 33 KILLED, 0 survived.** No timeout and no undecided result. The 3 no-op controls survived in both parts, as they should.

| part | head | mutants | killed |
|---|---|---|---|
| mp39r-1, mp39r-2 | `4f69788f7e1615a6d2ab9456279b76312b9ee2e2` (#2638 before main was merged in) | 17 + 16 | 17 + 16 |

- **Which 33.** Comparing the runner at `4f69788f` (1,220 mutants) with the one at #2611's merge `9a61ac61` (1,206): the 16 that are new, the 12
  whose definition changed, and 5 gaps from #2581's review: `P139R-chk-tables-any`, `P139R-ck-table-steps-dropped`, `P139R-cm-ensemble-dropped`,
  `P139R-ft-mrec-dropped` and `P139R-lg-producer-one-class`. Two were removed (`SA139-pending-dropped`, `SA139-fill-pending-dropped`). The other 1,187
  keep their definitions, and this run did not repeat them.
- **One test could not count.** `Landed.test_the_driver_passes_the_committed_table_on_the_committed_files` already fails in the mutant copy's baseline: the
  copy list lacks periodsfix's fetch, which that test reads (D7 of the Codex review of #2638). In the live tree it passes. A test that fails in the baseline can hide a
  kill but cannot make one, and nothing survived, so no mutant needs a rerun for it. The missing line goes into the follow-up PR.
- `results.tsv`: each mutant with its result, part, mutated file and the first test that failed. `mutreceipt.py` scored it from the logs
  (`*-progress.jsonl`, `*-out.txt`) with `spec2638.json`. The run used `mutfast.py` (sha256
  `f1d4d972a7fec59344e14627506be484ff79c405849f573638689d46d5855013`), which never counts a timeout or an import error as a kill.
- **It holds at #2638's reviewed head** `0ddb037b80ac60df7b8a6d4b8bfb1915ad8ae095`: in `arrays-a-20261210/` only `binding-delta.txt` differs, and no test or runner
  there reads it. #2645 changes `class_manifest_arrays_a.py` on top; its own mutants cover that change.
- Run from a clean clone at that head, 14:22:01Z to 15:51:26Z, both parts rc 0.
