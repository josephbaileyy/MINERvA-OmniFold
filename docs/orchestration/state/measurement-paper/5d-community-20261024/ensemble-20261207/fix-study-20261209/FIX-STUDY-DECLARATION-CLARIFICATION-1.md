# Fix study, clarification 1: C2's phase vector and fit conventions (§6.2), and the second read of C2 v3

**By:** the tier3-design lane, 2026-12-20. **Asked by:**
- DIR-OK-C2V2-POST-1220: "tier3 records the phase vector vs FSD 6.2 before C2 freeze";
- limitation-resolver: "phase vector = new pinned input; tier3 decides amendment vs clarification".

**Applies to:** `FIX-STUDY-DECLARATION.md` rev 1.1 (sha256 `1ac714959105b9fa…`), §6.2, candidate C2 (S-RFF).
**Code read:** branch `lane/c2v3-srff-20261220` at `9ead23c818035e80f8c86a14286e381cc242ea62` (base main `976bc4dc`):
- `2d-unfolding/srff_refine.py`, sha256 `0a27da869f4bc66d25bd372d15ab06797a5cfb1b199b8030f978774f8d40c140`;
- `2d-unfolding/test_srff_refine.py`, sha256 `c3b619cc843448748fc75fb9d730d541ffa7a09fa9aaea92fdf61598456b7d64`.

**Written before any C2 development run, G3 read or result.** It changes no gate, grid, tie rule, refusal or
C-REPEAT premise. Amendment 1 (#2456, open) leaves §6.2's model definition as written.

## 1. The phase vector: a clarification, not an amendment

**§6.2 says:**
- "The frequency matrix is drawn once from a pinned seed, with bandwidth ℓ = 1 in standardized units, and stored as
  a pinned input."
- "weighted logistic regression on the cos features, with an intercept".

It names no phase.

**The code** (`srff_refine.py:18-23`, `:184`, `:187`):
- `draw_frequencies(n_axes, D, seed)`: one `numpy.random.default_rng(seed)` draws `freq` (D × n_axes, standard
  normal) first, then `phase` (D,), uniform on [0, 2π).
- Features: φ_j(z) = √(2/D) · cos(freq_j · z + phase_j). `freq` and `phase` are both inputs; neither is computed from
  the rows.

**Why this is a clarification.** §6.2 names the model random-Fourier-feature logistic regression at bandwidth 1, and
the phase is part of that construction:
- **Without a phase, the basis is even.** cos(ω·z) = cos(−ω·z), so every fitted g would be symmetric under z → −z
  about the template mean. That is a different, narrower model, and it does not represent an asymmetric D/(D+B).
  C2 v1 (writer task 0008) was rejected for exactly this ("zero-phase cos even").
- **With a uniform phase on [0, 2π),** E_b[2 cos(ω·x + b) cos(ω·y + b)] = cos(ω·(x − y)). The features' inner
  product then estimates the shift-invariant kernel whose spectral density is the frequency distribution: the
  Gaussian kernel at ℓ = 1 for standard-normal ω. That is the "bandwidth ℓ = 1" §6.2 states.
- **The phase is pinned the way §6.2 pins the frequencies.** It comes from the same pinned seed and generator, drawn
  after the frequency matrix, and it is stored and hashed with it.

**The binding reading.** §6.2's "frequency matrix … stored as a pinned input" means the pair (freq, phase):
- both drawn from one `default_rng(seed)`, freq first;
- both stored as pinned inputs;
- both hashed in C2's frozen configuration (§1.1 and Amendment 1 item 1: "configuration, basis, λ … frozen and
  hashed").

A frozen C2 configuration that pins freq without phase, or draws phase from another generator, does not meet §6.2.

**Why no amendment is needed.**
- What G3, G4 and G5 grade is unchanged.
- The development grid (D ∈ {64, 128, 256}, λ ∈ {10⁻⁴, 10⁻³, 10⁻²} × N_rows) and its tie rule are unchanged.
- The convexity argument is unchanged. The features are fixed functions of z, so the objective stays strictly convex
  in the penalized coefficients for λ > 0.
- The pinned seed is still the only source of randomness.

## 2. Three conventions §6.2 leaves open, fixed here before the freeze

§6.2 states "L2 penalty λ on every coefficient but the intercept" and the λ grid "× N_rows", but does not write the
objective. The code fixes it as follows (`srff_refine.py:98-108`, `:167-175`, `:187`), and this reading binds:

1. **Objective:** Σ_i v_i · log(1 + exp(−y_i m_i)) + (λ/2) · ‖β‖², with the intercept excluded from the penalty.
   - The factor ½ is part of the definition of λ. The grid's values are read in this convention.
   - Test: `test_objective_loss_matches_the_declared_formula`. A 2λ mutant fails it (2fa5adf5's message).
2. **Fit weights normalized to mean one:** v_i = |w_i| / mean|w|, so Σ v = N_rows. §6.2's fit weights are |signed_w|.
   - The normalization rescales the loss only. With it, "λ × N_rows" is a per-row penalty that does not depend on
     the overall weight scale.
   - Test: `_check_density` refits at 7.25 × signed_w, and g agrees within 1e-6.
3. **Feature scale √(2/D).** It is a fixed constant per D. Together with the (λ/2) convention, it fixes which model
   each grid point names.

## 3. Conditions on C2's use (integration, not this module)

- **Zero-weight rows must be dropped before the call.** §6.2 says the caller does this (`signed_sample`); the module
  refuses a zero weight (`srff_refine.py:161-162`) rather than dropping it. The caller that wires C2 into the
  refinement must drop them first, or the fit refuses.
- **The refinement transform matches T0's.** g is clipped to [10⁻⁶, 1 − 10⁻⁶], and the refined weight is
  |w|·max(0, 2g − 1), with frac_clipped the share of rows where 2g − 1 < 0. This is
  `refine_stay_positive`'s transform (`unfold_2d_omnifold_unbinned.py:412`, main). Only the classifier is
  replaced, as §6.1's hybrid requires.
- **The threads rule:** OMP_NUM_THREADS, OPENBLAS_NUM_THREADS and MKL_NUM_THREADS must each equal str(threads)
  exactly. The overlap LP (HiGHS) is not governed by them, but it decides refusal only and never enters a fitted
  number. C-REPEAT is still measured on every node class at G7 (§6.3), as written.
- **The iteration-cap refusal is conservative.** The fit refuses at nit ≥ max_iter, so a fit that converges exactly
  at the cap also refuses. That is within "a fit that stops at the cap refuses".

## 4. The second read of C2 v3 at 9ead23c8: PASS for freeze

- **§6.2 item by item.** Standardization by pinned mean and SD: inputs, not computed from the rows. Bandwidth 1:
  standard-normal frequencies. Weighted logistic regression with an unpenalized intercept and L2 on β: matches.
  Labels signed_w > 0 with weights |signed_w|: matches. Refusal of a nonpositive λ, an empty class, non-overlapping
  classes (convex-hull LP plus a strict axial gap), non-finite inputs or a non-float64 input: matches. L-BFGS in
  float64 on CPU, with a fixed tolerance, an iteration cap and a refusal at the cap: matches. Fixed thread count:
  enforced exactly (7a).
- **Commits after v2:**
  - 2fa5adf5 adds docstrings, the 7a exact-string thread check and 7 tests, with the fit logic unchanged. I read the
    module diff line by line.
  - 9ead23c8 changes a test comment only. I checked it is correct: at the coincident-row fixture β = 0, so only a
    penalized intercept moves g, and the λ factor is covered by the formula test.
- **Re-run (tier3, omni-fleet).** From `git archive 9ead23c8`, both shas re-hashed as above. Python 3.12.16, numpy
  1.26.4, scipy 1.15.2, all three thread variables = 1, nice 19: "Ran 28 tests in 0.416s / OK", rc 0. This agrees
  with ops' host run.
- **The phase is test-bound.** Two mutants in a scratch copy each fail three tests: `test_asymmetric_density`,
  `test_two_axis_density` and `test_unmocked_clipping_fit`. The mutants are the phase dropped from the angles
  (`z @ freq.T + 0.0 * phase`) and the phase cancelled in the cosine (`cos(angles - phase)`). The suite would catch
  a zero-phase regression.

**Verdict:** C2 v3 at `9ead23c8` may be frozen with the two shas above, under the reading in §1 and the conventions
in §2. The conditions in §3 bind the integration step, not this module.
