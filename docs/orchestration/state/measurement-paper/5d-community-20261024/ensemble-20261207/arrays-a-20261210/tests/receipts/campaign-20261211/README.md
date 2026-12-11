# §7(A) arrays-a mutant campaign receipts (eav139, 2026-12-11)

Runner: `tests/mutants_arrays_a.py --rev REV [names]`. It works on a `git archive REV` copy, so the source tree is never
written. Each run used miniconda python 3.12.2, nice 19 and BLAS/OMP threads 1. Every result below is the scorer's
verbatim output in the named file, which also records its start and end UTC.

| file | rev | TMPDIR | result |
|---|---|---|---|
| `full-4404e2ad.txt` | 4404e2ad (ibu-chi 3b0b01a1 + eav139 tests) | under /private/tmp (drwxrwxrwt) | controls survived 3 of 3; killed 321 of 332 |
| `rerun-4404e2ad-private-tmpdir.txt` | 4404e2ad | `$(getconf DARWIN_USER_TEMP_DIR)e139`, drwx------ | the 11 not killed: 4 killed, 7 survive |
| `targeted-9ac7d468.txt` | 9ac7d468 (+ the closing tests) | the same 0700 dir | controls survived 3 of 3; killed 11 of 11 |

All 7 baselines (python, sbatch, login, connect, fetch, check_packing, class_manifest) ran with 0 FAIL/ERROR lines in
both private-TMPDIR runs. In the full run, the connect baseline had 6 FAIL/ERROR lines (listed in its file).

## The 11 not killed by the full run

**5 were masked by the run's TMPDIR, not by a test gap.** The TMPDIR was under /private/tmp, which is mode drwxrwxrwt.
The launcher's safe-dir gate refused there, so 6 Launcher tests failed in the baseline. The launcher's own output,
reproduced in a copy of 4404e2ad with that TMPDIR (rc 3):

    REFUSED: /private/tmp is not a plain directory of root or ours without group/other write

With a private 0700 TMPDIR, the connect baseline is clean. 4 of the 5 are killed by the existing tests; CN-tape-off
is a real gap (below).

| mutant | killed by (private TMPDIR) |
|---|---|
| CN-self-sha-off | `test_arrays_a_scripts.Launcher.test_gates` |
| CN-snapcheck-off | `test_arrays_a_scripts.Launcher.test_gates` |
| CN-lock-off | `test_arrays_a_scripts.Launcher.test_gates` |
| CN-blind-sha-off | `test_arrays_a_scripts.Launcher.test_blinding` |

**7 were real test gaps, each closed by a new test at 9ac7d468:**

| mutant | why it survived | the test that now kills it |
|---|---|---|
| R-blind-member-off | json_named excepts a relocation map's KEYS, so only the frozen check_blinding sees a key naming the tape | `test_run_arrays_a.Reads.test_a_relocation_key_naming_the_tape_refuses_by_the_frozen_rule` |
| R-blind-table-off | the same, for the table step | the same test (its table-step half) |
| GT-table-regular-off | a symlinked table is also caught by the resolve() comparison; only a hard link isolates regular() | `test_run_arrays_a.Plan.test_a_table_or_plan_with_a_second_link_refuses_before_any_read` |
| GT-plan-regular-off | the same, for the plan | the same test (its plan half) |
| CK-tol-wider | every packing test was written relative to TOL_S | `test_check_packing_arrays_a.Binding.test_the_start_tolerance_is_the_readmes` (TOL_S = the README's "start within 5 s") |
| CM-bound-hash-off | a readable file at another sha was refused later, by another check | `test_class_manifest_arrays_a.Hook.test_the_table_and_plan_are_rehashed` (now refused AT the re-hash) |
| CN-tape-off | a changed bound file always failed its bound-sha check first | `test_arrays_a_scripts.Launcher.test_a_tape_line_in_a_bound_file_at_its_bound_sha_refuses` (the login binds the new sha and SL_SHA is re-pinned, so only the scan refuses, rc 6) |

No full campaign was run at 9ac7d468. That commit adds tests only, and the targeted run covers the 11 mutants it
concerns (ibu-chi, 2026-12-11).
