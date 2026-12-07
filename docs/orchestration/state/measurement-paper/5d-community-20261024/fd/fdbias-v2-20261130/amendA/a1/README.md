# A1, the toy driver (package v3, after read a1-2; DRAFT, NOT BOUND)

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
   - It reads the inputs itself, ONCE: the npz streams into a private copy while hashed, the sha256 must equal the pin
     before decoding, and the loader decodes the copy. So the digest is derived, never supplied, and the bytes hashed are
     the bytes decoded.
   - It opens the truth's scope (`open_bound` plus `adapted`, with adapter (i), (ii) or (iii), or none for a native
     truth).
   - It writes `r_<truth>.npy` (float64 LE) and `r_<truth>.json`. The record holds the truth, k, the bound commit, the
     ratio pin, the inputs pin, the row count, the ordered-row digest (`rows_sha256`, MCgen's float64 LE bytes in row
     order), `r_sha256`, `applied_vector_sha256`, the zero count, `external_npz`, the ρ npz sha for fine truths, the
     code shas of every module it ran (each must be its repository file, and every module `code_required(truth)` names
     must have run), and the read set.
   - It refuses if `ll5d` or `fd_1b_c2` is loaded.
2. **The toy-stage** runs LL5D's unchanged path and never imports the core.
   - `prepare()` is exactly `ll5d_b.run_unfold`'s setup (`ll5d_b.py:296-298`).
   - `toy_preflight()` runs C-BLIND and installs the C-ALLOW hook. It requires nd-unfolding and A1's directory clean,
     with HEAD equal to the records' bound commit, which pins the bound LL5D / FD-1B modules by commit. It then runs the
     denominator identities as a STOP, with D1 recomputed by `ll5d.load_tdw_ref` (the sf1 manifest's digest and the six
     GEANT tdw), never taken from the caller, and the world's tdw_ref must be the array D1 read. It returns a token.
   - **The token (read a1-2 fix 3).** `toy_stage`, `central_stage` and `capture` refuse without a token that
     `toy_preflight` issued in this process, with the C-ALLOW hook installed and HEAD unchanged since. A token built by
     hand, or one from before HEAD moved, refuses before any file is touched.
   - `toy_stage` and `central_stage` take ONLY the r files and get r through `load_r`. `load_r` checks schema, truth,
     k, bound_commit == HEAD, and the ratio pin: the pin the bound ratio manifest at that commit names (`bound_ratio`,
     read with `git show`; the manifest must hash to `fdbias_core.MANIFEST_SHA256`). It also checks a non-empty read
     set; `code_sha256` naming every required module, each equal to the file now; for a fine truth, `external_npz` =
     "A0-N" and the ρ sha of the bound ratio file (itself in the core's `REAL_RHO`), and neither for any other truth;
     the inputs pin, the rows and the ordered-row digest against the world; the file sha256 before decoding; dtype,
     shape, finiteness and r ≥ 0, each alone; the applied-vector sha256; an optional binding pin on the record file (see
     the stated limits); and A0 coverage: r > 0 on every required (reco- or truth-passing) row, as the director ruled
     on 2026-12-06.
   - `toy_stage` refuses a U that is not S1's functional (S1 by path, below).
   - **Staleness pins.** Every product's meta carries `writer_pins`: the applied vector and its record file, this
     module, LL5D's config, iterations and threads, the input, background, pins and flux-table digests, tdw_ref, and
     LL5D's code digests. The central and seed-45 products carry the same pins. On resume, a product is kept only if
     every pin matches, and a refusal names the keys that differ.

### The toy item

The toy item is `ll5d_b.run_item`'s toy branch (`ll5d_b.py:261-274`) with r_k in place of `ll5d.truths_r`. To that it
adds the ledger's seed check and LL5D's U·T ≤ 0 STOP per toy and reading.

The capture applies `ll5d_b.toy_errors`' arithmetic:
`E = surrogate(U x̂, draws, deltas, f, X_T) − U T_{t,g}`.
- S1 is read by its path and sha (`load_s1`): the bytes once, through `fd_1b_mc.via_noatime`, and
  `fd_1b_score.load_s1` on them, which refuses unless they hash to `S1_NPZ_SHA256`. U must be S1's functional. The
  capture's result names S1's path and sha.
- N must be the declared N: 300 (rev 2 §8), or 100 only with the director's ruling named (`declared_n`).
- BOTH readings must hold exactly the declared products, whichever reading is captured (rev 2 §2: N natures per truth,
  each unfolded in both readings, seeds shared).
- X_T comes from truth k's central and seed-45 products, through the seed check. Each is read once: its meta and
  its array come from one open.
- The central product must be made by this capture's code (LL5D's code digests and this module); the seed-45 product
  and every toy must carry the central's pins.
- The deltas come from S1's lateral blocks, by `ll5d_b.remade`'s own lines (`:444-449`).
- The seeds are the declared ones, in order.
- Every product's meta must name this truth, reading, seed and applied vector, and partials refuse in either reading.
- The covariance rank is reported against 16 (`cov_full_rank` both ways is tested). C_T is not rebuilt.

### C-NODRAW and 5b

C-NODRAW runs the toy path, `fd_1b_mc.toy_experiment`, with no universe drawn (the nominal MC as the nature). That
path covers build_full's pseudo-data, `with_mc`, and set A's MC and template Poisson(1) streams. Every Poisson is
set to its mean (`MeanStream`), the pseudo-data's and the bootstrap's Poisson(1) streams alike.

With every Poisson at its mean, C-NODRAW checks:
- the truth against `mean_experiment`'s, under the comparison rule (and on the 16 integrals, with X_T finite and
  positive);
- the pseudo-data against `mean_experiment`'s, exactly;
- that all bootstrap weights equal 1.

**Unfolds are not compared, because §7 names the central truth and the two paths use different estimator seeds.**
5b is therefore not an unfold-level closure (the director's ruling, 2026-12-07).

## Controls and their tests

| control | test(s) |
|---|---|
| the local C-REPLAY analogue | `test_replay_equals_ll5d_b_run_item_bitwise`: arrays and meta bit for bit, both readings. `test_capture_equals_ll5d_b_toy_errors_bitwise`: E, the truths and the draws |
| §2's central unfold and seed-45 check | `test_central_and_seed_items_equal_ll5d_b_run_item_bitwise` (bit for bit with `run_item`'s central and seed roles); `test_seed_check` (equal passes, a differing seed 45 refuses) |
| C-REPLAY itself | NERSC, a separate package (80 toy unfolds, about 2.5 node-h). Its inputs are cov2d-protected, so it needs staged copies or HPSS |
| C-NODRAW | `test_no_draw_check` (passes; a 1e-6 bump fails, with and without U); `test_no_draw_norm_separates_from_the_bins`; `test_no_draw_masks_separate_from_the_bins`; `test_no_draw_poisson_at_mean` (5b: the pseudo-data exactly and the Poisson(1) streams all ones; one ulp in a count, a weight of 2, and real draws each fail) |
| paired band removal | `test_paired_band_removal`: the oracle is rev 2 §2's literal pair {GEANT_Neutron, GEANT_Proton}, not `ll5d.REMOVED` |
| denominator identities | `test_denominator_identities`: D1 recomputed (one ulp in a GEANT tdw fails it), a world tdw_ref that is not D1's array, D2 (denom_nd off by 1% in one cell), and a corrupted detector universe's D3 |
| the preflight token | `test_writers_and_capture_require_a_preflight_token` (None, a forged token, a string, HEAD moved, and no C-ALLOW hook, for each of the three) |
| S1 by path, U is S1's | `test_s1_by_path_and_u_is_s1s_functional_in_toy_stage` |
| load_r provenance | `test_provenance_fields` (actual pin; code required, current and known; fine and non-fine; ordered rows; bound_ratio's own pins); `test_dtype_alone_and_shape_alone`; `test_each_record_field`; `test_coverage_required_zero_refuses_zero_elsewhere_passes` (and a negative r on a non-required row) |
| staleness pins | `test_staleness_pins_on_resume_and_at_capture`; `test_toy_stage_meta_and_resume`; `test_capture_refusals` |
| declared N, both readings | `test_capture_needs_the_declared_n_and_both_readings` |
| read once | `test_inputs_are_read_once`; the centrals in `capture` (one open each) |
| finite, positive U·T | `test_ut_stop`, `test_ut_stop_on_a_zero_cell`, `test_ut_stop_refuses_a_nonfinite_cell`; a non-finite toy truth: `test_toy_truth_must_be_finite` |
| routes and ranges | `test_every_truth_has_its_route` (A0-L v1's verdicts; FAMILY is removed); `test_every_other_range_is_s9s` |
| r-stage guards | `test_fd_1b_c2_alone_refuses`, `test_unprepared_refuses`, `test_r_for_refuses_a_nonfinite_r` |
| clipping order | inherited unchanged from `ll5d_b.nature_inputs` (LL5D's own `test_compose_order_and_each_tree_clipped_on_its_own_composite`); A1 does not reimplement it |
| exact inventory | `test_inventory_refusals` (missing, extra, partial) |
| covariance rank | `cov_full_rank` False with 3 toys (`test_capture_equals_ll5d_b_toy_errors_bitwise`) and True with 17 (`test_capture_full_rank_is_flagged_true`) |
| C-ALLOW | `test_c_allow_primary_refuses_second_entry_needs_an_ancestor_commit`; `test_every_tracked_copy_of_a_table_has_a_guarded_name` (by content) |
| C-BLIND | `test_c_blind` (rev 2 `105d826a…`, (b1) `00e934e5…` and the (b1) amendment 1 `f896693f…`, bound 2026-12-07) |
| C-SIGN, F3's disposition | `test_c_sign`: PASS; INVALID on a 1e-11 miss, 1 + σ ≤ 0, a NaN, UT or X_Tk ≤ 0, a shape mismatch, a non-finite σ (X_0 = 0), and a non-finite lhs. The tolerance is anchored to the stored r with A0's floor: 1e-12·\|r\| + 1e-15·max\|r\|, a prospective choice ruled 2026-12-06. The floor itself: a stored zero with lhs at half the floor passes and at twice the floor misses (read a1-2, Sonnet) |
| the split | `test_r_stage_never_loads_cov2d`, `test_r_stage_refuses_where_ll5d_is_loaded`, `test_load_r_refuses_a_wrong_inputs_sha_truth_or_file`, `test_r_stage_record`, `test_load_r_round_trip` |

## Stated limits (the director's B list, read a1-2)

- **2b, the record pin.** `load_r`'s `expected_record_sha256` is optional in the function, so a self-consistent forged
  pair passes an unpinned call. In the driver path it is MANDATORY: A3's driver passes each record file's sha256 from
  the binding, and a call without it is not a production call.
- **3d, other §9 streams.** `OTHER_RANGES` closes V3-CAL (§9: 4,815,000 + i, no upper end) at the V3 reserve,
  4,899,999. Valid A1 seeds end below V3-CAL either way. LL5D's calibration seeds are checked only when supplied:
  A3's driver must call `ledger_check` with `extra_occupied` = the full seed lists in LL5D's committed calibration
  receipts, before the bulk (§9's control).
- **6a, a renamed table copy.** C-ALLOW guards by basename. The content test covers tracked `.npz` files, so an
  untracked copy of a build-row table under another name would open with the hook installed. This is a limit of the
  hook, stated, not closed.
- **6b, the freeze identity.** `second_entry(freeze_commit, pinned_freeze)` requires the two to be equal, a commit, and
  HEAD's ancestor. Two equal wrong commits (for example HEAD~1 twice) pass. `pinned_freeze` must therefore be pinned
  at freeze, from A4's binding record, never chosen by the caller.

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
- So A1 runs the toys of the truths it is given. The truth list is a parameter (`ledger(n, truths)`; ruling B,
  2026-12-07): until (b1) amendment 1 is bound or refused, nothing in A1 assumes 11 retained truths. k stays §2's
  index, so a retained subset keeps its seeds (`test_ledger_takes_a_retained_subset`). The pair becomes one slot only
  through §3's signed partition record, never in A1.
- A1's r record carries `applied_vector_sha256`: the sha256 of the canonical float64 LE bytes in row order, which is
  the operand the partition record holds (`:94-96`).

## Mutants

`mutants_a1_toys.py` applies rev 2 §7 A1's own-target rule: each of its mutants (119 in v3) names its target
test(s), and it counts as killed only if a target test FAILS. An ERROR in a target (a crash before the assertion) is never a kill
(the director, 2026-12-07, after read a1-2 found an ERROR-counted kill; runner fixed at 4e5e8262). The dispatch
subprocess records every step's failure, rather than aborting `setUpClass`.

The scored record for v2 is `receipts/mutants-a1-toys-6.txt`: **63 of 66 killed by a target FAIL**. It re-scores
receipt 5's mutants on the same code. Three of receipt 5's kills were ERROR-only in their target: `coverage-all-rows`,
`stage-record-check-off` and `c-sign-shape-off`. Receipt 5 (66 of 66 under the old count) is SUPERSEDED and kept
as history; see `receipts/SUPERSEDED.md`. Receipts 1–4 are on superseded code and are not re-scored (the director).

v3 makes those three targets FAIL rather than ERROR: `must_refuse` and `no_raise` turn any other exception, or a
missing refusal, into a test failure. Each new control has its own mutant. The v3 receipt is the scored record for v3.

## Reads

- Round 1 (`reads/a1-1/`): codex-school2 said NOT READY and Sonnet 5.5 said READY AFTER FIXES. The director
  accepted all the fixes (Sonnet's nine and codex's list overlap), and v2 implements them.
- Round 2 (`reads/a1-2/`), the closure check by each family on its own items: codex-school2 said NOT CLOSED, and
  Sonnet 5.5 said CLOSED AFTER FIXES ("no path to a wrong array"). v3 takes the director's A list and both reports'
  blockers. Round 3 is the closure on the open items; then the director's closure review stands in for round 4.
