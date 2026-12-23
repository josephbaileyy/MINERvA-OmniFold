# #2581 (the run periods' fix, periodsfix and periods139r): 164 named mutants (2026-12-22, ibu-chi)

**164 named (the approved 162, and the two set A ones): 158 KILLED, 6 SURVIVED.** No timeout and no undecided result. The
3 controls survived in every arrays-a part, as they should, and the wrapper's baseline passed (28 tests, rc 0). No survivor can change a periodsfix result, and none is a fault in the code.

| part | head | mutants | killed |
|---|---|---|---|
| the wrapper `ens_period_fix.py` (`wrapper-out.txt`) | `63683e1d03a3331f43fb058a607cb1997574db0b` | 37 | 37 |
| per81a-1 | `63683e1d03a3331f43fb058a607cb1997574db0b` | 42 | 39 |
| per81b-1 | `63683e1d03a3331f43fb058a607cb1997574db0b` | 31 | 30 |
| per81late-1, per81late-2 | `74beabe1d6e8d3b932fe5611bbddffe8b3a55ae4` (#2581's head) | 54 | 52 |

- `results.tsv`: the 127 of the arrays-a runner, each with its result, head, part, mutated file and the first test that failed.
  `wrapper-out.txt` has the other 37, run by `../../periods139-ki113-20261222/mutants_periodfix.py`.
- The 127 were scored from the logs by `mutreceipt.py`, which refuses a missing mutant, an unfinished control, a runner
  other than the head's, or a result that differs from the runner's own line. They ran through `mutfast.py`
  (sha256 `f1d4d972a7fec59344e14627506be484ff79c405849f573638689d46d5855013`), which never counts a timeout or an import
  error as a kill.
- **Every result holds at #2581's head.** The merge from `63683e1d` to `74beabe1` changed 9 files, all in `verify-arrays-20261211/`,
  `sparse-deploy-20261220/` and the manifest: nothing in `arrays-a-20261210/` or `nd-unfolding/`. The runner is the same file
  at both (sha256 `e09fbf49ae2b09926a1b535251fff91c1f52fb521f60a93e2ee634dd72ba5561`).

## The 6 survivors

| mutant | why | reaches periodsfix? |
|---|---|---|
| `P139R-chk-tables-any` | A test gap. It drops the comparison of periods139r's table steps with periods139's. Eight edits were tried: a renamed step, reordered steps, or another replica of the same dump listed first get through, and all three make the same tables. A changed command, path or file, and a dropped or moved replica, are still refused. | no |
| `P139R-ft-mrec-dropped` | A test gap (the review's D17). Despite its name it takes **periodsfix** off the fetch script's line 54, which lists the classes whose member records (`run.json`, `SHA256SUMS`, `ensemble_data.done`) are fetched; no Fetch test asks for them. The committed line has periodsfix. With the mutant the fetch would only lack the records, and the periods139r table builder refuses such a fetch (`ft-mrec-direct.txt`: all three missing, or any one). | **yes, its fetch**; it cannot change a result |
| `P139R-lg-producer-one-class` | Caught by an existing test that the runner does not run for this file: `Pins.test_the_login_names_the_seeds_tables_producer` passes as committed and fails with the mutant (`lg-producer-one-class-direct.txt`). In a run it would stop the login, because the table names another producer commit. | no, periodsfix keeps its line |
| `P139R-cm-ensemble-dropped` | A test gap: no class-manifest test covers periods139r. The hook would print the DEF 135 verifier's command, and that verifier refuses `--class periods139r`. | no |
| `P139R-ck-table-steps-dropped` | A test gap: no packing test covers periods139r. The checker would expect one table step in its debug job instead of three, and refuse a good debug (`a table step among the member steps`). It cannot make a bad one pass. | no, it has its own tag and one table step |
| `XR2521-D1-hex-any` | Equivalent: in `EXPECTED_SURVIVORS`, with its reason in `../setA-mutants-20261222/README.md`. | no |

The first five get tests in the PR that adds periods139r's table, and each test must kill its mutant. periods139r can't run
before then: its table is PENDING, and the driver, the login and the pin filler refuse it.

## The agreement the run is judged against

**Corrected 2026-12-22:** this section first said "1e-9" and gave the numbers of another check, C-F (1.7735e-10 and 8.5645e-11, whose
limit is 1e-9). The comparison is C-BIND's, and its limit is 1e-12 relative (`nd-unfolding/ensemble/fixval/ens_identity.py`).
Committed runs of that same comparison, with the maxima recomputed from the files:

| file | result |
|---|---|
| `../fetch-20261219T185937Z/s.out` (seeds135) | 80 of 80 members within 1e-12; largest 6.7766e-16 |
| `../fetch-20261222T052153Z/s.out` (set A's validation) | 1 of 1; 5.9958e-16 |
| `../periodsfix-fetch-20261222T135445Z/s.out` (periodsfix itself, run after this was written) | 1 of 1; 6.0762e-16 |
| `../periods139-production-verdict.txt` | 33 of 33 members PASS |
