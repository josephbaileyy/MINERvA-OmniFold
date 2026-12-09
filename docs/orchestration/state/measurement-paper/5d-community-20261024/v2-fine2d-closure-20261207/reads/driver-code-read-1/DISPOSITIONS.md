# V2-F2D driver code read 1: dispositions

Read: codex-school, gpt-6.2-sol, session 01a25968-c682-77d3-9e11-a82fcaa59c01, on the packet of 2026-12-09
(`report.txt`, 13,378 B, rc 0). Verdict REVISE with 10 BLOCKERs. Every BLOCKER is answered below: FIXED (with the
test or mutant that would catch its return), REBUTTED (with the declaration text), or DEFERRED (with the bound work
that closes it). Tests and mutants were measured on the fix commits; the counts are in `mutants.txt`.

## Binding interfaces

1. **The phase driver can certify an empty run.** FIXED. `REQUIRED` names the keys each phase's result must carry
   (support: control_1a, control_2, support_receipt, ledger, stream_roots; prepare: roster, control_11, step5,
   skipped; score: control_7, verdicts); an empty, partial or non-dict result is refused and nothing is recorded.
   The exists check now runs before the body, so a second invocation never runs it. Tests:
   `test_an_empty_or_partial_result_is_refused`, `test_a_non_dict_result_holding_every_key_is_refused`,
   `test_records_are_written_once_and_the_body_never_runs_twice` (counts body calls). The key check is presence,
   not content: what each key holds is the phase body's, and the bodies are built with the adapter (item 10).
2. **A missing digest disables the commit chain.** FIXED. `_cited` requires a complete link (path, a 64-hex
   sha256, 40-hex head and blob); `previous()` walks the chain back to support and refuses a support record with a
   predecessor; each record is parsed from the bytes the gate authenticated (`_committed_record`, which also refuses
   bytes that differ from the gated sha256). The read's case (digest dropped, support replaced by non-JSON, both
   committed) is `test_a_link_without_its_digest_is_refused`; an incomplete link with an intact predecessor is
   `test_an_incomplete_link_is_refused_with_its_predecessor_intact`; other bytes than the gated ones,
   `test_bytes_other_than_the_gated_ones_are_refused`.
3. **Failure rule (i) has no authentication path.** FIXED IN PART, rest DEFERRED to item 10. `classify` now takes
   the accepted and the rejected attempts per member and returns conflicts: an attempt both accepted and rejected,
   or a rejected list that is not a set, sets nothing aside for that member (its records stay with its owner, for
   the failure rule's outcome); receipts for members the mapping does not hold are a STOP. The docstring states
   the precondition: only members whose receipt was authenticated (the manifest by its pin, the receipt by the
   manifest's sha256) may appear. Establishing that precondition is the adapter's, which needs the bound pin
   manifest (ORDER ruling: bound before the final same-code pilot). Tests: `test_conflicting_attempt_evidence_sets_
   nothing_aside`, `test_a_receipt_for_an_unmapped_member_stops`.
4. **Failure rules (ii)-(v) can be bypassed at freeze.** FIXED. `resolve_block` STOPs before the model-spread
   PASS, on a second call, and with no checks; `freeze` STOPs while a block is unresolved; NuWro members come from
   the mapping (`kind_members`), never from the caller, and the mapping must hold 0 or 2 reruns and exactly 2 saved
   files (`__post_init__`). Tests: `test_resolution_order_and_inputs`, `test_freeze_order_and_digest` (C_PL5D
   unresolved: refused), `test_the_mapping_holds_two_reruns_or_none_and_two_saved_files`,
   `test_the_checks_run_on_the_mapping_members`. The read's mutant (weakened pair-size checks) is killed. The tests
   still plant failures through check callbacks: the real checks (listing, receipt, side file) are each tested in
   their own modules, and wiring them into admission is the prepare body's (item 10).

## Inputs and support

5. **Control 1 (a) cannot use the revision's ownership and path inventory.** FIXED. Step 1 checks `STEP1_ROLES`
   (USED_ROLES without CAL-DESCRIPTIVE); the 2 saved NuWro files' staged copies are handed to step 3 unhashed. The
   whole stage is walked: every file is a step-1 row's `saved/` file or in the mapping's paths (`mapped`), else a
   STOP; a mapped record in `saved/` goes to step 3, not to a global STOP; no symlink or special file anywhere. A
   location neither `repo:` nor `hpss:` is refused, for step-1 and deferred rows alike. Tests: the read's two cases
   (bogus scheme; extra staged record), `test_a_file_listed_twice_with_the_counts_unchanged_is_refused`,
   `test_a_size_only_mismatch_is_refused`, and the real INPUTS.tsv's 2,128 step-1 and 2 deferred rows.
6. **Side-file conservation can pass a forbidden split.** FIXED. `cf_check` (grader) now requires every daughter
   of a zero parent to be exactly zero, not their sum. The 16-cell check is `v2_f2d_grade.c16_side_check` (to 1e-12
   of the largest absolute cell) and runs in `read_side` on each union array; the lateral re-sum is
   `v2_f2d_grade.lateral_resum_check` (C-LAT, Δ_b^∪ with the MINOS pair rescaled at each union bin's parent fine pT
   bin, against control 5's Δ_b), called at step 3 once Δ_b is formed. Tests: the read's ±1 split, in the grader
   and in `read_side`; a signed product whose parents cancel inside each cell, with daughters moved by 5e-13 of each
   parent (conservation passes, the 16-cell bound fails); C-LAT against an independent fine-grid route with the
   endpoint order, swapped or missing MINOS factors and a missing band each refused. C-UNION (b), the producer's
   published-bin histogram, is not the grader's to recompute (§6 control 10: "the grader verifies its PASS in the
   receipt"): its verdict is in the receipt's verdict set, which the pin manifest binds (item 10).
7. **Side-file metadata cannot be bound by mode or writer.** FIXED. `read_side` takes the member's `mode`, the
   meta values the inputs revision pins for it (`expect`), the product's metadata member (`meta_field`) and the
   checked 16-cell map. `code_sha256` must be a non-empty map of full sha256s; `input_manifest_sha256` is required
   in reference-free mode and refused in saved-reference mode (§3.4); `input_npz_sha256` and `table_sha256`, where
   present, are full sha256s; every pinned key must equal its pin. The period-truth identity parses `meta_json`,
   removes the per-run fields and keeps `npz` (§3.5). Cross-lane: `ensemble_common.product_identity_sha256` (main
   and ens-build's union-b branch) hashes `meta_json` as a raw array, so every period-truth side file would fail
   C-LINK here (fail-closed). ens-build answered on 2026-12-09: the declaration's text stands, and ensemble_common
   gains `meta_field` with the same recipe (tag `b"meta\0"` for every metadata member, parsed, `strip_per_run`,
   `sort_keys`, compact separators), with a test that it equals `v2_f2d_side.product_identity` on a `meta_json`
   product. The pin-manifest draft rev 3 records it (comparator, (5)).
8. **Support can certify an unauthenticated or invalid reproduction.** FIXED. `stage1_inspect.json` is pinned by
   sha256 (`STAGE1_SHA256`, equal to the committed file's; a test holds them equal) and parsed from the hashed bytes;
   control 2's maps (the fine map's digest against `s1_assemble.FINE_MAP_SHA256`) run before the reproduction; the
   grader's `support_reproduction` refuses a non-finite box (the read's NaN beside a 75% miss). The tests' expected
   H2 sums are now computed row by row in plain Python, independently of `grid_index`, `coarse_map` and `s1.sums`.
   Added: exact-1000 fixtures on each sum, rows on Omega's cuts and on edges against a by-hand assignment, the full
   ledger and all four bounds, a by-hand family count, and every stream-root entry from `SeedSequence` directly.
9. **Coverage can freeze a joint family absent from the ledger.** FIXED. The count gate is derived
   (`g.coverage_joint_exists(N, K)`), not passed in (the read's K = 19, N = 50 case is a test). `bound_freeze` takes
   K, N and the root from the committed support receipt: its ledger must agree with the count gate and the root's
   state digest with the receipt's entry; K = 0 is skipped with nothing drawn; a C_T of another size is a STOP.
   `record` gives the strict JSON the driver commits (NaN as null; infinity or an unknown object a STOP). Tests: each
   matrix gate alone (rank-deficient with a well-conditioned correlation; full rank with a low eigenvalue ratio); a
   gradable bin's zero simulated diagonal (its divisor drops by one); a simulated matrix failing only its joint gate
   (the joint divisor drops by one); the receipt bindings; the record through the driver's writer.
   REBUTTED in part: "runs step 4 before step 3" and "computes marginal contents for ungradable bins before masking
   them". §4.6 step 4: "q(T) is formed only if both pass, from the same draws as step 3", so the gates must be known
   before step 3's single draw; they are properties of C_T and draw nothing, and the record states step 3 first.
   Step 3: "pi_m(T) is kept for the gradable bins only". The masked values never leave the function, and the
   diagnostic's leak check STOPs on any ungradable content before it is recorded.
10. **The production driver needs a manifest adapter.** DEFERRED, as the read says. The adapter needs the bound pin
    manifest (the draft is with ens-build, LR and ibu-chi, all three answered; the director binds). Each module
    now takes what the adapter will supply: `classify(accepted, rejected)`, `control_1a(mapped)`,
    `read_side(mode, expect, meta_field)`, `bound_freeze(support)`. The ORDER ruling puts the binding before the
    final same-code pilot, so no graded input is read before the adapter lands.

## Changes outside the read's list

- `v2_f2d_grade.py` changed (`support_reproduction`, `cf_check`, new `c16_side_check` and `lateral_resum_check`).
  It is the merged grader, so its new sha goes to the director before anything runs on it.
- The support tests held two LL5D seed-range tokens since 7659a6ae8 (the census failed on this branch). They are now
  built at runtime; `tests/test_ll5d.py` Seeds passes.
- Equivalent mutants, recorded in `mutants.txt`: the stage walk's `followlinks` flag and the `saved/` directory check
  (lstat refuses the links first); the admission and 16-cell checks that became redundant were removed instead.
