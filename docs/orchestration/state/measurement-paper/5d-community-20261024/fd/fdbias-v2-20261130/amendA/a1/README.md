# A1, the toy driver (package v2, after read a1-1; DRAFT, NOT BOUND)

**By** limitation-resolver. Design: `A1-DESIGN-DRAFT-20261206.md`, accepted by the director on 2026-12-06, with the
two-process split approved the same day. Rev 2 §7 A1 (`../../AMENDMENT-A-DRAFT-20261202.md:277-295`), §2 (`:56-73`),
§3 (`:135-165`) and §9 (`:407-438`) bind it. Everything here is local and 0 node-h. C-REPLAY is a separate NERSC
package, low priority.

## Files

| file | role |
|---|---|
| `a1_toys.py` | the driver: truth list, §9 seed ledger, r-stage / toy-stage, toy item, capture, controls |
| `test_a1_toys.py` | the harness (LL5D's own test world for the toy-stage; a fresh interpreter for the r-stage) |
| `mutants_a1_toys.py` | mutants on a copy outside the repository (A1_TOYS_PATH, A1_TOYS_REPO), with a baseline first |
| `receipts/` | test and mutant receipts, committed unread |

## What A1 does

- **Truths:** k = 1…11 in §2's listing (the director's answer 1):
  - GENIE: nominal, A7_mnvtune, W2, A7_genie_mec, A7_genie_cv;
  - NuWro: W1, W3, A7_nuwro, closure_nuwro;
  - GiBUU: stage0c_gibuu, A7_gibuu.
  - The replay truths g18 and ar23 are C-REPLAY's only.
- **Seeds:** 4,800,000 + 1,000·k + t, the same seed in both readings. `ledger_check()` refuses a duplicate, an
  off-formula row, any other §9 range, and any extra occupied seed (for example, LL5D's calibration seeds, supplied by
  A3's package).

### Two processes per truth

LL5D's path imports `fd_1b_c2`, which imports `2d-unfolding/cov2d/cov2d.py` (`ll5d.py:62`, and `ll5d.code_digests`
hashes it at `:554`). That module is on the bound core's denylist, so the core refuses any scope in a process that has
LL5D's path loaded. The director approved the split, with no denylist exception.

1. **The r-stage** imports only the core, the adapters, `fd_1b_toys`, `s5e_candidate` and `s5c_unfold`.
   - It runs `prepare_r()` (`s5e_candidate.install(fd_1b_toys.CONFIG)`, which installs `ratio_nd`).
   - It reads the inputs itself: their sha256 must equal the pin before decoding, so the digest is derived, never
     supplied.
   - It opens the truth's scope (`open_bound` plus `adapted`, with adapter (i), (ii) or (iii), or none for a native
     truth).
   - It writes `r_<truth>.npy` (float64 LE) and `r_<truth>.json`. The record holds the truth, k, the bound commit, the
     ratio pin, the inputs pin, the row count, `r_sha256`, `applied_vector_sha256`, the zero count, `external_npz`, the
     ρ npz sha for fine truths, the code shas of every module it runs, and the read set.
   - It refuses if `ll5d` or `fd_1b_c2` is loaded.
2. **The toy-stage** runs LL5D's unchanged path and never imports the core.
   - `prepare()` is exactly `ll5d_b.run_unfold`'s setup (`ll5d_b.py:296-298`).
   - `toy_preflight()` runs C-BLIND and installs the C-ALLOW hook. It requires nd-unfolding and A1's directory clean,
     with HEAD equal to the records' bound commit, which pins the bound LL5D / FD-1B modules by commit. It then runs the
     denominator identities as a STOP.
   - `toy_stage` and `central_stage` take ONLY the r files and get r through `load_r`. `load_r` checks schema, truth,
     k, bound_commit == HEAD, the ratio pin, a non-empty read set, the inputs pin and rows against the world, the
     file sha256 before decoding, the applied-vector sha256, an optional binding pin on the record file, and A0
     coverage: r > 0 on every required (reco- or truth-passing) row, as the director ruled on 2026-12-06.
   - The products' meta carries the shas the call computed and LL5D's writer digests. A product whose provenance
     differs is refused as stale on resume.

### The toy item

The toy item is `ll5d_b.run_item`'s toy branch (`ll5d_b.py:261-274`) with r_k in place of `ll5d.truths_r`. To that it
adds the ledger's seed check and LL5D's U·T ≤ 0 STOP per toy and reading.

The capture applies `ll5d_b.toy_errors`' arithmetic:
`E = surrogate(U x̂, draws, deltas, f, X_T) − U T_{t,g}`.
- U must be S1's functional.
- X_T comes from truth k's central and seed-45 products, through the seed check.
- The deltas come from S1's lateral blocks, by `ll5d_b.remade`'s own lines (`:444-449`).
- The seeds are the declared ones, in order.
- Every product's meta must name this truth, reading, seed and applied vector, and partials refuse in either reading.
- The covariance rank is flagged against 16. C_T is not rebuilt.

## Controls and their tests

| control | test(s) |
|---|---|
| the local C-REPLAY analogue | `test_replay_equals_ll5d_b_run_item_bitwise`: arrays and meta bit for bit, both readings. `test_capture_equals_ll5d_b_toy_errors_bitwise`: E, the truths and the draws |
| §2's central unfold and seed-45 check | `test_central_and_seed_items_equal_ll5d_b_run_item_bitwise` (bit for bit with `run_item`'s central and seed roles); `test_seed_check` (equal passes, a differing seed 45 refuses) |
| C-REPLAY itself | NERSC, a separate package (80 toy unfolds, about 2.5 node-h). Its inputs are cov2d-protected, so it needs staged copies or HPSS |
| C-NODRAW | `test_no_draw_check` (passes; a 1e-6 bump fails); `test_no_draw_norm_separates_from_the_bins` |
| paired band removal | `test_paired_band_removal` |
| denominator identities | `test_denominator_identities` (D1, and a corrupted detector universe's D3) |
| finite, positive U·T | `test_ut_stop`, `test_ut_stop_on_a_zero_cell` |
| clipping order | inherited unchanged from `ll5d_b.nature_inputs` (LL5D's own `test_compose_order_and_each_tree_clipped_on_its_own_composite`); A1 does not reimplement it |
| exact inventory | `test_inventory_refusals` (missing, extra, partial) |
| covariance rank | reported and flagged in the capture (`cov_full_rank`) |
| C-ALLOW | `test_c_allow_primary_refuses_second_entry_needs_an_ancestor_commit`; `test_every_tracked_copy_of_a_table_has_a_guarded_name` (by content) |
| C-BLIND | `test_c_blind` (rev 2 `105d826a…` and (b1) `00e934e5…`) |
| C-SIGN, F3's disposition | `test_c_sign`: PASS; INVALID on a 1e-11 miss, 1 + σ ≤ 0, a NaN, UT or X_Tk ≤ 0, a shape mismatch, and a non-finite lhs. The tolerance is anchored to the stored r with A0's floor: 1e-12·\|r\| + 1e-15·max\|r\|, a prospective choice ruled 2026-12-06 |
| the split | `test_r_stage_never_loads_cov2d`, `test_r_stage_refuses_where_ll5d_is_loaded`, `test_load_r_refuses_a_wrong_inputs_sha_truth_or_file`, `test_r_stage_record`, `test_load_r_round_trip` |

## A7_mnvtune: r ≡ 1 (the director asked for this in the package)

**The finding.** Through the bound dispatch, A7_mnvtune's r is identically 1.
- Its null, `null-mnvtune_v1-J.json`, has numerator == denominator (the same sha), and all 243 ρ values are 1.0.
- So its toys are nominal-truth toys under a different seed block (k = 2, not 1).
- `test_same_law_pair_has_equal_applied_vectors` shows the two applied vectors have equal canonical sha256 on synthetic
  inputs, and W1's does not.

**It changes neither count, and it is already (b1)'s premise.**
- (b1) §1 states it: "MnvTune v1 over itself. Its `rho` has 243 entries, all 1.0". It adds that "the same-law premise
  holds for production only once §3's check passes" (`../../AMENDMENT-A-BUILDSET-DRAFT-20261202.md:14-19`).
- (b1) §3's check "covers all 11 build truths", and "the only passing partition is {nominal, A7_mnvtune} plus nine
  singletons" (`:90, :93`; the retained-set memo repeats both at `RETAINED-SET-MEMO-20261203.md:46-50`).
- So A1 runs all 11 truths' toys. The pair becomes one slot only through §3's signed partition record, never in A1.
- A1's r record carries `applied_vector_sha256`: the sha256 of the canonical float64 LE bytes in row order, which is
  the operand the partition record holds (`:94-96`).

## Mutants

`mutants_a1_toys.py` applies rev 2 §7 A1's own-target rule: each of its 66 mutants names its target test(s), and it
counts as killed only if a target test FAILS. An ERROR in a target (a crash before the assertion) is never a kill
(the director, 2026-12-07, after read a1-2 found an ERROR-counted kill; runner fixed at 4e5e8262). The dispatch
subprocess records every step's failure, rather than aborting `setUpClass`.

The scored record for v2 is `receipts/mutants-a1-toys-6.txt`: **63 of 66 killed by a target FAIL**. It re-scores
receipt 5's mutants on the same code. Three of receipt 5's kills were ERROR-only in their target: `coverage-all-rows`,
`stage-record-check-off` and `c-sign-shape-off`. Receipt 5 (66 of 66 under the old count) is SUPERSEDED and kept
as history; see `receipts/SUPERSEDED.md`. Receipts 1–4 are on superseded code and are not re-scored (the director).

## Reads

- Round 1 (`reads/a1-1/`): codex-school2 said NOT READY and Sonnet 5.5 said READY AFTER FIXES. The director
  accepted all the fixes (Sonnet's nine and codex's list overlap), and v2 implements them.
- Round 2 (`reads/a1-2/`), the closure check by each family on its own items: codex-school2 said NOT CLOSED, and
  Sonnet 5.5 said CLOSED AFTER FIXES ("no path to a wrong array"). v3 takes the director's A list and both reports'
  blockers. Round 3 is the closure on the open items; then the director's closure review stands in for round 4.
