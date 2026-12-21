# FIX-STUDY-DECLARATION.md rev 1.1, erratum 2: G5's operand set (180), and the σ of the seed and permutation clause

**By:** the tier3-design lane, 2026-12-21. **Ruled by** the director as **FSD-ERRATUM2-1221** on 2026-12-21. It was
ruled before any G5 product existed for any candidate, and before any per-entry data σ was examined for this purpose,
so the set could not be chosen after a result. The limitation-resolver found the conflict, and the director and
tier3 each re-measured it at origin/main `2d4f3e6c299d6bd7a20a5b19a5a3733a9c189cb2`.

The declaration (sha256 `1ac714959105b9fa…`) is not edited; this file amends it. It goes to Joseph in the director's
next milestone. It changes an operand set and pins a σ source. It changes no bar, gate order, population or
witness.

## Item A: G5's data clause grades 180 entries

### The conflict

- FSD §1.4 (:128-146) grades A3's bars on s5p's J (109), H2 (32) and EW (42): 183 entries in the receipt's order.
  Every one must have a finite base F_j ≠ 0, finite jittered values, and σ_boot_rel,j finite and > 0, "otherwise
  INVALID before any d_j is formed" (:144-146).
- In the pinned receipt `docs/orchestration/state/s5p/stage2/stage2_receipt.json` (sha256
  `0daa7cd8a677a38a9a489d033f5052e5a78d05b52abc3e968228131d462c2846`), `study_N.N1_data.H2` is 0.0 at indices 2, 10
  and 14 in all six per-entry arrays: `sigma_boot_rel`, `sigma_num_base_rel`, `sigma_num_rep_rel`,
  `sigma_smooth_sq_rel`, `absorption_ratio` and `consistency_ratio`.
- All 109 J entries and all 42 EW entries are > 0. In total, 180 of 183 are > 0, and all 183 are finite.
- So, as written, G5 read INVALID for every candidate.

### Why: the three cells are empty in the simulation

- `docs/orchestration/state/s5p/stage1/stage1_inspect.json` (sha256 `def4c67cfb59f5ae917f86d2745416b172be6aca3764eba11f3d116db4621d9d`)
  gives `mc.H2.truth_denominator`, `truth_selected` and `mc_neff_truth` = 0.0 at H2 cells 2, 10 and 14.
- These are the only cells with `truth_denominator` = 0 in any of the three families: H2 → [2, 10, 14], J → [], EW →
  [].
- With no simulated truth weight, every unfolded cross section in such a cell is identically 0 for every candidate,
  since the unfolding only reweights simulated events. s5p's `overlap()` divides by its fallback 1.0 there
  (`nd-unfolding/s5p_stage2_analyze.py:188`), which gives 0 for every spread.
- So these entries fail F_j ≠ 0 as well as σ > 0. No reading can grade them, and excluding them makes no computable
  reading easier.
- The producer's names (`s5p_stage2_analyze.py:64-65`) are **H2_2, H2_10, H2_14**.

### Precedent considered

- s5e's A3 (`nd-unfolding/s5e_analyze_candidate.py:89-156`) graded `s5c_coverage.reported_functionals`
  (`nd-unfolding/s5c_coverage.py:33-62`). That is 153 functionals: EW0..EW41 (all 42), EW_all_ones, the 109
  s5c-supported J cells, and total_integrated. H2 enters G5 only through FSD §1.4's substitution.
- s5e kept all 42 EW cells, including EW11, EW36 and EW37, which s5p's Stage 1 does not report.
- Two alternatives were therefore not adopted:
  - Stage 1's reporting set (175: J 109, H2 27, EW 39) drops computable entries, and departs from s5e on EW.
  - s5c's support rule applied to H2 (178) also drops computable entries (H2_6, H2_17).
  - Either would make G5 easier after the σ existed.

### The ruling (option (i))

> FSD §1.4's data clause grades **180** entries: s5p's J (109), H2 (29) and EW (42), in the receipt's order, minus
> **H2_2, H2_10 and H2_14** (indices 2, 10 and 14 of `study_N.N1_data.H2`).
>
> An entry is excluded if, and only if, its Stage-1 `truth_denominator` is 0.0 (`stage1_inspect.json`
> `def4c67c…`). On the pinned receipts that is exactly these three, which are exactly the σ = 0 entries of
> `0daa7cd8…`.
>
> Every other rule of :139-146 holds on the 180, unchanged:
> - the base F_j is finite and ≠ 0;
> - each jittered F_j is finite;
> - σ_boot_rel,j is finite and > 0;
> - otherwise the clause reads INVALID.
>
> The bars stay at median ≤ 0.3 and max ≤ 1.0.

**Why the bars need no change.** They are per-entry bars, independent of set size: s5e applied them to 153, and FSD
§1.4 to 183. Removing three entries that can have no d_j cannot raise the max. It moves the median by at most 1.5
ranks, toward a d_j that exists under either set.

**Disclosed, not acted on.** H2_6 stays graded. Stage 1 gives it `truth_denominator` 0.168 and `mc_neff_truth` 1.0,
which is one simulated event. Its F_j is not structurally 0. It may drive the max.

### How the code enforces it (the G5 readout, M5-READ)

- `EXCLUDED = ("H2_2", "H2_10", "H2_14")`, with the reason "FSD erratum 2: zero simulated truth weight".
- The readout reads `stage1_inspect.json` at its pinned sha256. It refuses unless the names with
  `truth_denominator == 0.0` equal EXCLUDED exactly, and the receipt's `sigma_boot_rel` is 0.0 at exactly those
  entries and > 0 at all 180.
- On each of the 3 data products, F_j at each excluded name must be exactly 0.0. A nonzero value is a failed premise:
  the clause reads INVALID and names the cell. The three values are reported.
- **Tests:**
  - EXCLUDED equals the Stage-1 zero-truth set;
  - a planted fourth zero-truth cell refuses;
  - a planted nonzero F_j at an excluded name reads INVALID;
  - no excluded name enters the median or the max.
- **Mutants the tests kill:**
  - the exclusion widened to Stage 1's unreported set;
  - the F_j = 0 check dropped.

## Item B: the seed and permutation clause uses A3's own absolute σ (B-literal)

This is a ruled reading. It adds no new text to §1.4, and it is recorded here so that the readout cannot drift from it.

- FSD §1.4 (:156-159) binds the clause on experiment 800000: each probe moves every functional by ≤ 0.05 σ, "σ is
  s5e's committed pseudo-data σ (`assess_receipt.json` `sigma_rel_pct`, `84266e30…`), as A3 used it".
- **A3 used an absolute σ.** In `s5e_analyze_candidate.py:145` the statistic is max_j |f_p − f_base| / sig_j. There,
  sig is `sigma_from`'s bootstrap SD over the K5 replicas `dev/sigma/boot_b{1..100}` (`:36-38`, `:103`).
- The receipt `docs/orchestration/state/s5e/cand/assess_receipt.json` (sha256
  `84266e309d1aae0d2db1db315750b8164413a7d0125fcaa4a6c9b25834261a2c`; 153 entries, no zeros) holds
  `sigma_rel_pct = 100 · sig / |mean of the replicas|` (`:106`).
- A relative form, |f_p / f_base − 1| / (sigma_rel_pct/100), equals A3's statistic times |mean_reps,j| / |f_base,j|.
  That factor is near 1 but not equal to 1, so it would be a different statistic.

**The ruling.**
- The clause's σ is A3's absolute σ, recomputed by s5e's own `s5e_analyze_candidate.sigma_from` on the same 100
  replica files.
- The recomputed `sigma_rel_pct` must equal `84266e30…`'s bit for bit, or the clause reads INVALID.
- The statistic is A3's: max_j |(U x_p)_j − (U x_base)_j| / sig_j over s5e's 153 functionals
  (`s5c_coverage.reported_functionals`), with names equal to the receipt's `functional_names`. The bar is
  `seed_movement_max_sigma` (0.05).
- **Code:** reuse the step (iv) T1 readout's recompute (`nd-unfolding/fs4t1_readout.py:301-320`, the tie at
  `:317`) by import, not by copy.
- **Fence:** the 100 paths are the ones already on cov2d's fence list for T1
  (`step4/t1-go/README.md`, "Reads for cov2d's fence"), read the same way.

## Records updated with this erratum

- `FIX-STUDY-INTEGRATION-PLAN-20261221.md`, row M5: "183 functionals" becomes "180 functionals (erratum 2)", and the
  σ source of the seed/permutation clause is named.
- The limitation-resolver's hub draft `c1-g5-prep-20261221/C1-G5-PREP-DRAFT.md` (outside the repository) is updated
  by its owner.

## What this erratum does not change

- A3's bars: 0.3, 1.0 and 0.05.
- The seed/permutation population (800000, estimator seed 43, row permutations 1 and 2).
- The witnesses and the gate order.
- G5's limit of at most one trial per candidate.
- Any other gate.
