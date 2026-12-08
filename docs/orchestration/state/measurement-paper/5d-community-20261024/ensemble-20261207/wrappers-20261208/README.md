# ENSEMBLE (B) wrappers: `ll5d_b`, `s5n_pseudo`, `s5p_nullexp`, `pv-ladder/pvl_unfold`

**By** limitation-resolver, 2026-12-08. The wrappers that rerun each ENSEMBLE (B) class and write its union-grid side
files. They are stacked on ibu-chi's writer, #1851 (`nd-unfolding/ensemble/ensemble_common.py`, blob `170b6ce7`). The
code is now tracked, but it is still a **draft against the declaration**: each module's docstring names the
ENSEMBLE-DECLARATION.md revision it was written against. Nothing here binds a run until the declaration's binding and
A2 say so. Launching the reruns is a separate, fenced step.

Interface: ibu-chi's rev 4 (2026-12-08):
- side files record `product_identity_sha256` (not a raw `product_sha256`), read back through
  `ec.check_product_link` (C-LINK);
- `definition` ∈ {`135`, `139`};
- every `run` requires `--definition` and `--producer-repo`;
- the writer modules are imported FROM the producer checkout (`ens_capture.producer_first`), and each module's
  origin is checked.

C-ROW (`check_row` / `check_entry`) applies to weight columns only (ibu-chi, 2026-12-08), so these side-file wrappers
correctly leave it uncalled.

## Files

| file | what |
|---|---|
| `nd-unfolding/ensemble/ens_capture.py` | The shared capture: an unfold hook (default `s5c_unfold.unfold`, with `onc.omnifold_loop` replaced per call, and exactly one loop per unfold required), a truth hook (default `s5n_pseudo.true_xsec`) and the `s5n_pseudo.write_product` hook. Also: matching by value; C-READBACK, C-IDX, C-UNION (a), C-LINK; side and STOP files; C-COMPLETE; C-RERUN per product; the per-reference code guard |
| `nd-unfolding/ensemble/ens_ll5d_b.py` | `run -- unfold <argv>`, `rerun-check` (with A3 §6's comparator rules); A2's scoped override |
| `nd-unfolding/ensemble/ens_ll5d_lat.py` | `ll5d_b`'s laterals on the union grid: the Δ_b^∪ builder and C-LAT (C-SURR is the grader's) |
| `nd-unfolding/ensemble/ens_s5n_pseudo.py` | `run -- <argv>`, `rerun-check`; negweight-refined only, dev flags refused |
| `nd-unfolding/ensemble/ens_s5p_nullexp.py` | `run -- <argv>`, `rerun-check`; default hooks; dev flags allowed and recorded (F0 row 4 is expectation mode) |
| `nd-unfolding/ensemble/ens_pvl_unfold.py` | `run -- <argv>`, `rerun-check`; hooks `pvl_unfold.unfold` (+ `pvl_unfold.onc`) and `pvl_lib.closure_inputs` |
| `nd-unfolding/ensemble/overlay_check.py` | proof that a CODE_PIN deploy's overlay is inert (the director's condition 2) |
| `nd-unfolding/tests/test_ens_*.py`, `test_overlay_check.py`, `test_code_guard.py` | 114 tests in 7 files; `tests-out.txt` |
| `mutants_wrappers.py` → `mutants-wrappers-out.txt` | 95 hand mutants on a temp copy, baseline first |

Run the tests from the checkout: `python3 -B nd-unfolding/tests/<file>.py`. `test_ens_ll5d_lat.py` extracts the
producer modules from ONE commit, `40112a3e7`, with `git archive` into a temporary directory, and checks the grader's
blob (`2fa3c637`) before importing anything. It finds the repository through `git rev-parse --show-toplevel`, or
through `LR_REPO` if that is set.

## Decisions

1. **Matching by value.** A side file is made only if the captured unfold's `xs` equals the product's `xsec_flat` bit
   for bit. Where the product has `xtrue_flat`, the captured truth must equal it bit for bit too. Exactly one unfold
   is allowed since the previous product, with exactly one OmniFold loop inside it.
2. **C-READBACK**: the checks run on the product as written to disk. C-LINK re-hashes the product after the side
   write.
3. **C-IDX**: the fine index reproduces `np.histogramdd`'s unweighted counts per cell exactly.
4. **What C-UNION (a) cannot see.** φ_f is defined so that the union re-sums to the fine grid, so (a) holds for ANY
   row weights, and a constant factor on every row's weight cancels in φ_f. Only the within-cell SHAPE of the row
   weights (wpush, r) reaches the union histogram. A test checks the union values against an independent formula.
5. **Row weights.**
   - Result: `wpush · w_truth` over the unfold's `pass_truth` rows (`s5c_unfold.py:138`; pvl: `pvl_unfold.py:72`).
   - Truth: `2 · w_truth · r` over `is_b & pass_truth` for `true_xsec` (`s5n_pseudo.py:177-180`), and
     `w_truth · r` over `pass_truth` for `pvl_lib.closure_inputs` (`pvl_lib.py:261-263`).
6. **Side files**: `<out>/ensemble-union/<stem>.union.npz`. The meta holds only fields that a same-seed repeat
   reproduces (`ens_capture.py:234-242`): schema, writer, product name, definition, `product_identity_sha256`, the
   union and fine edge digests, `code_sha256`, and the writer's `input_npz_sha256` where it has one. Control verdicts, row counts and the job id go in the
   run record (`RUN-*.json`).
7. **C-RERUN is strict** on threads, numpy_version and every other meta field except `PER_RUN` (the director's
   ruling, 12-07). Input paths follow §5 C-BIND (ii): `s5p_nullexp`'s `hypothesis.path` / `alternative.path` and
   `pvl_unfold`'s `ratio_file` are excluded, but only where the reference meta records the sha256 beside them, and
   that sha256 is then compared. Otherwise the path stays strict.
8. **A2** (ll5d_b): `STAT_REPLICAS = 1..2,000`, only for stat at g18/ar23 and only during the call; it is restored in
   `finally`.
9. **Writer exits**: an exception or a `SystemExit` (argparse error) inside the writer is recorded in the run record
   (rc 9) and does not escape it. ll5d_b's atime rc 8 with complete products passes through as 8.
10. **Entry for s5n_pseudo** is through `s5e_candidate.main` (`--candidate R -- …`), as the task tables and §1 say. A
    bare s5n argv is refused, because candidate R would then be missing from the product and its code_sha256.
11. **Code identity per reference** (§0.1 rev 3, CODE_PIN): each class reruns from a clean clone at the commit equal
    to its references' code record, with `nd-unfolding/ensemble/` added as an overlay. `overlay_check.py` proves the
    overlay inert, and `run --code-reference F` checks THAT reference's recorded file digests against the deploy
    before the writer runs (`ens_capture.code_guard`). Tracking these files on main changes only where the overlay's
    bytes come from: each CODE_PIN is an older commit, at which no `nd-unfolding/ensemble/` path is tracked.
12. **Union-grid laterals** (tier3-design's split, 2026-12-08): `ens_ll5d_lat.py` builds Δ_b^∪. For MINOS, each
    endpoint is rescaled by its PARENT fine pT bin's X01 factor before the difference. It runs C-LAT at 1e-12 against
    LL5D's 16-cell Δ_b. C-SURR stays in the grader (`v2_f2d_grade` at 40112a3e7: `lateral_signs`, `surrogate_union`,
    `surrogate_c16_check`). The test hands Δ_b^∪ to it against `fd_1b_score.surrogate`, including the negative pivot
    and a vanished band.

13. **ll5d_b's rerun check carries A3 rev 4.1 §6's two comparator rules** (tier3-design, 2026-12-08).
    `ensemble_common.check_rerun` at main 4aeab4b6 (blob `170b6ce7`) enforces neither rule. The executable statement
    used here is the grader's `v2_f2d_grade.compare_rerun` at 40112a3e7, whose per-run list equals
    `ensemble_common.PER_RUN` (test at e14f9bf78). `ens_capture.rerun_check` gains both rules as options, and
    `ens_ll5d_b rerun-check` turns both on:
    - (1) **symmetric presence**: each PER_RUN key (dotted `refinement.seconds` included) present on either side must
      be present on both. Their values stay free.
    - (2) **the pins pair**: the saved meta's `pins_sha256` must be exactly `--pins-old` (A3: `5adcd576…`), the
      rerun's exactly `--pins-new`, and only with `--relocation-verdict PASS`. The pair is then removed, and every
      other meta field stays strict. The pair must be two distinct lowercase full sha256s, or the check refuses.
      The three flags are required. The verdict is passed as a string, as in the grader; where it comes from (the
      relocation receipt) is the launch package's job.

    ibu-chi's pending change (branch `writer/ensemble-rerun-presence-20261208` @ a6dca3e9, blob `1ff8b777`, not merged)
    adds rule (1) to `check_rerun` for every class, using the same dotted walk. Rule (2) stays here only. The 113
    tests pass under both blobs (`170b6ce7` and `1ff8b777`, each run in a temp copy, 2026-12-08). Once that change
    merges, the wrapper's own rule (1) becomes redundant with `check_rerun`'s, and M79/M80 will survive as
    equivalents. The mutant record below is against main's blob.

    Update (2026-12-08): that change merged (#1859, 5595b73e); main's `ensemble_common.py` is now blob `1ff8b777`.
    Against it, the wrapper's rule (1) is redundant with `check_rerun`'s, so M79/M80 are equivalent survivors there.
    The mutant record below was run against the earlier blob `170b6ce7` and has not been re-run.

    A3 rev 4.1 (merged, #1863 at 8ac7ba06), §6, re-checked on 2026-12-08: its symmetric presence over ENSEMBLE §5's six
    per-run keys is `per_run_symmetric` over `ec.PER_RUN` (the same six); its exact pins pair (old `5adcd576…` → the
    bound new sha256, only after the relocation check passes) is `pins_pair` with `relocation_verdict == "PASS"`. They
    match. The old sha256 is an argument (`--pins-old`), so the launch package must bind it to `5adcd576…` in full.

14. **Each attempt's node** (ibu-chi, from tier3-design's report, 2026-12-08). C-REPEAT ("on ANOTHER node") and
    V2-F2D §3.4 need it. Every run record (`RUN-*.json`) and every STOP file carries `node` (`SLURMD_NODENAME`; null
    off Slurm, and the class verifier refuses a null one) and `hostname`. These are the same two keys as ibu-chi's
    `ensemble_data` record (`writer/ensemble-run-node-20261208` @ 08ca9b7c), through one helper,
    `ens_capture.attempt_node`. Side files never carry them (decision 6; `test_happy_path` pins the side meta's keys).
15. **No LL5D seed is restated.** `test_ens_ll5d_b.py` reads `ll5d.STAT_SEED` from the checkout's `ll5d.py` by AST,
    because LL5D's seed range is LL5D's alone (`test_ll5d.py Seeds`; ci_local at 6e8b3226 failed on the restated
    pair).

## Mutants

95 hand mutants (M79–M88 are A3 §6's rules; M89–M95 the attempt's node), run by `mutants_wrappers.py`. The equivalent survivors, declared in the runner:
- M15: `refused is None` is redundant with `rc`.
- M20, M21: the truth's constant factor, by φ_f's scale invariance.
- M33: `and`→`or` on the null parent; the differing `alternative` still fails the strict meta comparison.
- M68: the MINOS `scale is None` refusal; the shape check that follows refuses the same call.

Result (`mutants-wrappers-out.txt`, against main's `ensemble_common` blob `170b6ce7`): baseline PASS; 95 mutants,
90 killed, 5 declared survivors, 0 undeclared, 0 not applied (run at af09d830).

## Evidence and what is ahead

The evidence so far is code reading at main plus fakes of the writer modules. lightgbm is not on the laptop, and the
inputs are on NERSC. The pilot is the first run on the real modules: one ll5d_b ar23 toy (its seed is in
`ll5d.TOY_SEEDS["ar23"]`, `ll5d.py:80`) and one A7 product, including the capture's peak RSS. The launch packages (ll5d_b
first, then F0's rows 1–6) and the input staging (`../staging-20261208/`) are separate PRs.
