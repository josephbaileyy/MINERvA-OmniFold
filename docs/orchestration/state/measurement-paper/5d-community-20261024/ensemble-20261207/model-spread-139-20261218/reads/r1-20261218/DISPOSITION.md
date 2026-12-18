# Read r1 (2026-12-18): disposition

The reader was codex-school, gpt-6.2-sol at effort high, run through `outside_read.sh`. The packet was at head
`d1df4470`: its manifest is `packet-manifest.txt`, the prompt `PROMPT.txt` (sha `8c940510`). The first attempt's P01
filter refused it, so nothing was sent (`r1a-p01-filter-REFUSED.txt`). The resent packet passed (`p01-filter.txt`).
The run ended rc 0 with `VERDICT: NOT YET (4 blocking)` (`last.txt`, `run-header.txt`).

| Finding | Disposition |
|---|---|
| B1: the fetch's `rerun/` cache keeps a partial or stale result; a comparison that never completed exits 0 | FIXED. Each fetch reruns into a new `rerun/<UTC>/` and prints only that directory. A rerun rc other than 0 (PASS) or 9 (FAIL), or rc 0/9 without a record, is a FETCH-ERROR (rc 3). Tests: `test_a_second_fetch_recomputes_into_a_new_dir_and_leaves_the_first`, `test_a_product_that_changed_after_a_pass_is_compared_again`, `test_a_comparison_that_did_not_complete_is_a_fetch_error` |
| B2: the class gate takes PASS records with no `remade_sha256`, no `a3` and no listed main product | FIXED. Every row's record must name `remade_sha256` equal to the MANIFEST digest of `main/<att>/<product>`. It must carry an `a3` dict without `pins_pair` (as `ens_capture.validation_rerun`), and the receipt must hold exactly one `RERUN-CHECK <UTC>` section. Tests: `test_a_rerun_of_another_product_than_the_listed_one`, `..._without_remade_digest`, `..._without_a_comparator_record`, `..._that_accepted_a_pins_relocation`, `test_two_rerun_check_sections` |
| B3: the done-marker pin trusts a path pattern (another job) and an unverified digest | FIXED. The fetch prints each attempt's `main/<att>/RUN-*.done`. The pin needs the receipt's one `main job` in the marker name and exactly one main-pass marker per attempt. The marker's FILE section is verified like the reruns: ensemble-capture/1, verdict PASS, `run_record` is the marker's own, and its product and run-record digests are the MANIFEST's. Tests: `test_a_done_marker_of_the_repeat_job`, `..._no_file_section_carries`, `..._whose_verdict_is_fail`, `..._of_another_product`, `..._of_another_run_record`, `..._naming_another_run_record`, `..._beside_another_main_marker` |
| B4: the mutant clone's sparse set omits `nd-unfolding/evw5d/`, `nd-unfolding/ess_e/` | FIXED in `b3a1d953`, together with `/setup_salloc_env.sh`. The 07:55Z slot run had found the same thing and refused at its baseline. |
| MAJOR: `V_NO_RERUN_OK` raises KeyError; `NPZ_NOT_REBOUND` errors in a sibling test; the fixture leaves the tracked roster changed | FIXED. `V_NO_RERUN_OK` became `V_NO_RERUN_SKIPPED` (`continue`), with a test of a non-validation row. The wrapper-accept test turns a wrapper refusal into a FAIL. The build fixture restores every file it overwrote. |
| MINOR 1: the FILE header size goes unchecked; the header-digest mutant is killed only by a diagnostic | FIXED. `file_section` requires the header digest and size to equal the MANIFEST row and the bytes to hash to it at that size. New mutant `V_HEADER_ANY_DIGEST` changes only the header check. Tests: `test_a_file_header_digest_that_is_not_the_manifests`, `..._size_...` |
| MINOR 2: a doubled input argument (`--bkg=<old digest>`) passes `writer_argv` | FIXED. The `--opt=value` form is refused, and the old digest must occur exactly once. Tests: `test_a_135_row_with_a_second_input_in_the_equals_form`, `test_a_135_row_naming_an_input_digest_twice` |

No mutant covers the branch "rc 0/9 but no record". The tests drive the real wrapper, which always writes its
record before rc 0 or 9.
