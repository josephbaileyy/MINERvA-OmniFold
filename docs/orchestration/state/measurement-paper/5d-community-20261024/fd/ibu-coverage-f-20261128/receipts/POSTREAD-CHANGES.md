# IBUCOV-F: every change after the independent Grok read (2026-11-28)

The read was of the code under review in `reads/grok-code-20261128/`. Each finding below is mapped to its change and
the test that now fails without it. The full diff is `postread.diff`, from the read's sources to the final ones.

<!-- absence-ok: this table lists the code-review findings on IBUCOV-F's own code under review (defects that were then fixed), not claims that a result or study is absent -->
| finding | change | test that kills its absence |
|---|---|---|
| B1: C-NULLU did not exist; reprice had no rule 3 | `ibucov_f_readout.pilot_check`: the six pilot units verified like any unit, C-NULLU (NormDISCC:0 against the central ≤ 1e-8 per cell at K = 10, 5), C-X01, C-SEED45, C-MAP. `ibucov_f_jobs.reprice(…, pilot_controls_pass)`, rule 3 | `Readout.test_pilot_check`; `Jobs.test_reprice` (r3) |
| B2: no fetch verifier; self-signed products; empty control map passed | `verify_fetch`: O_NOFOLLOW reads at node-SHA256SUMS digests, listing equal to the files, `.done` set equal to the declared units. `read_unit`: the declared control set per kind with every pass True; `.root` at its digest; meta job and deploy equal to the marker's; C-DATA's `dataFileSha256` equal to the pinned realization. The map is pinned (`MAP_SHA`), not taken from the bound file | `test_verify_fetch`, `test_empty_controls_fail`, `test_missing_declared_control_fails`, `test_another_realization_fails`, `test_meta_job_differs_from_marker`, `test_root_digest_checked`, `test_non_pass_marker_fails` |
| M3: nulls not fixed before grading | the nulls are built and handed to `null_sink` (written, sha printed) before `errors` and `score` | `test_nulls_are_written_before_any_grade_and_deltas_are_ibus` |
| M4: OmniFold's committed full grade and grade R's R3 missing | `of_grade_F_committed` and `of_label_F` (with the carried-C_model tail), `of_R3_R` | `Orchestration.test_freeze_then_readout` |
| M5: gate passed on an empty list; no fence in the submit path; reprice skipped unmeasured kinds; sbatch kept only the last status | `attempts_from` (sacct plus the submission log; an unlogged `ibucovf_` id refuses; logged-but-missing ids priced at their limit); `submit_ok` (fence, then gate); `reprice` requires all four kinds and takes `lanes_allowed` (MaxRSS); sbatch checks the deploy head and that the tree is clean, waits on every pid, and exits 1 on any failure | `Jobs.test_attempts_and_submit`, `Jobs.test_reprice`, `Jobs.test_sbatch` |
| M6: undeclared markers ignored | in `verify_fetch` | `test_verify_fetch` |
| m7: grade-F INVALID dropped the tail; detail lacked flags | `label` returns `"INVALID" + tail`; the comparison detail lists flagged cells | `Core.test_labels` |
| m8: `write` erased good tunes; an IBU failure dropped OmniFold's grade | per-tune C-FINITE; OmniFold's results kept on an IBU failure | `Orchestration.test_an_ibu_failure_keeps_the_omnifold_side` |
| m9: thread refusal only in `main`; `n_mc` | kept in the CLI, the only path that runs real data; the record carries `n_mc_override` (tests only) | `Readout.test_cli_refuses_a_set_thread_variable` |
| m10: sbatch used `python` on PATH and did not check the deploy | `$IBUCOVF_PYTHON`; deploy head and porcelain checks | `Jobs.test_sbatch` |
| live mutants `ro-verdict-off`, `ro-grade-r-full`, `ro-null-red-full`, `ro-surrogate-of-deltas` | each now has a killing test | `test_non_pass_marker_fails`; `test_grades_use_their_own_matrices` (×2); the order/deltas spy test |
| SIGMA_W never locked | — | `Core.test_declared_flux_constants` |

**Mutants:** 67 at the read. 2 were re-pinned (their code changed) and 23 were added for the new code, giving 90. Every
text occurs exactly once.
