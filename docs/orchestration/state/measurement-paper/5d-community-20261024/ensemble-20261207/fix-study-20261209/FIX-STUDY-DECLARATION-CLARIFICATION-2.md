# Fix study, clarification 2: C3′'s knots, basis and boundary (§6.2), and the second read of C3′ v3

**By:** the tier3-design lane, 2026-12-20, for ops' freeze-read request under DIR-RULING-C3PV3-ROUTE-1220. It follows
clarification 1 (#2460, C2), and DIR-OK-C2-CLARIFICATION-ROUTE-1220 accepted that route.

**Applies to:** `FIX-STUDY-DECLARATION.md` rev 1.1 (sha256 `1ac714959105b9fa…`), §6.2, candidate C3′ (S-SPL).
**Code read:** branch `lane/c3pv3-spl-20261220` at `d8c751740be0dbf7f591a75c8a9efcb01b6a069e` (base main `976bc4dc`):
- `2d-unfolding/spl_refine.py`, sha256 `23c952bafb610ec043b143a8912603011e6d92bb4e78db6080d3faa12a61116f`;
- `2d-unfolding/test_spl_refine.py`, sha256 `4ebee4fcb2aac56bddac026e778f7afa847c358f21311dfc9d5c9792a44dfaf8`.

**Written before any C3′ development run, G3 read or result.** It changes no gate, grid, tie rule, refusal or
C-REPEAT premise.

## 1. What §6.2 leaves open, and the binding reading

§6.2 says: "The knots are at simulation-template quantiles (8 per axis), pinned. The tensor-product pairs use 4 knots
per axis. Same solver, penalties, refusals and selection rule. λ is selected from the same grid."

§6.2 does not say whether "8 per axis" counts the boundary knots, where the quantiles sit, or what a row outside the
knot range gets. Each choice fixes a different model, so the reading binds before the freeze. The code fixes them
as follows (`spl_refine.py:60-76`, `:116-145`), and this reading binds:

1. **"8 per axis" counts all 8 knot values, boundaries included.**
   - They are the template's linear quantiles (`numpy.quantile`, `method="linear"`) at the 8 evenly spaced
     probabilities 0, 1/7, …, 1. The first and last are the template's minimum and maximum, each with
     multiplicity four, and the other 6 are interior.
   - That gives **10 cubic B-splines per axis**.
   - The alternative reading, 8 interior knots and 12 splines per axis, is a different model, and it is not C3′.
2. **The pairs use the same construction with 4 knot values** (probabilities 0, 1/3, 2/3, 1).
   - That gives 6 cubic B-splines per axis and all **36 tensor products per pair** i < j.
   - The design is an intercept plus 10·d plus 36·C(d, 2) columns: **411 for the five axes**.
3. **A row outside the knot range takes the boundary's basis values.** Each coordinate is clamped to the template's
   minimum or maximum on that axis, so g is constant beyond the template's range on each axis. That applies to
   observed rows the simulation template does not cover.
4. **"Same penalties" is the C2 objective, read literally:**
   - Σ_i v_i · logloss_i + (λ/2)‖β‖², ridge on every B-spline coefficient, with the intercept unpenalized;
   - v_i = |w_i| / mean|w|, as in clarification 1 §2.
   - It is not a difference (P-spline) penalty. λ is taken from the same grid, {10⁻⁴, 10⁻³, 10⁻²} × N_rows.
5. **The pinned inputs are the two knot arrays,** axis_knots (8 × 5) and pair_knots (4 × 5), each built by
   `template_knots` from the simulation template rows. Both are hashed in C3′'s frozen configuration (§1.1;
   Amendment 1 item 1: "edge or knot files … frozen and hashed").
   - Knots must be strictly increasing on every axis; the module refuses otherwise.
   - If a template axis has tied quantiles, the knot file cannot be built. That is a STOP to the director. Knots are
     not de-duplicated or moved silently.

**Why this is a clarification and not an amendment.**
- Every reading above is a literal reading of §6.2's words: quantiles of the template, 8 and 4 knots, cubic,
  additive plus pairwise, the same penalties and grid.
- None changes a gate, the grid, the tie rule, a refusal, the convexity argument or C-REPEAT.
- Convexity: the Hessian is XᵀWX + λ·diag(0, I). For a direction (d₀, d_β) its quadratic form is ‖W^½ X d‖² + λ‖d_β‖².
  That vanishes only when d_β = 0 and d₀·1 = 0. So the objective is strictly convex even though each axis's splines
  sum to the intercept column.

## 2. Conditions on C3′'s use (integration, not this module)

These are the same as clarification 1 §3 for C2:
- zero-weight rows are dropped before the call (the module refuses them, `spl_refine.py:229-230`);
- the refinement transform is T0's `refine_stay_positive` transform: g clipped to [10⁻⁶, 1 − 10⁻⁶], w̃ = |w|·max(0,
  2g − 1), and frac_clipped = the share of rows with 2g − 1 < 0 (`:253-255`);
- each of OMP_NUM_THREADS, OPENBLAS_NUM_THREADS and MKL_NUM_THREADS must equal str(threads) exactly;
- a fit refuses at nit ≥ max_iter;
- C-REPEAT is measured at G7 on every node class (§6.3).

## 3. The second read of C3′ v3 at d8c75174: PASS for freeze

- **§6.2 item by item.**
  - Cubic B-splines, additive plus pairwise tensor products, with 8 and 4 knots per axis read as in §1: matches.
  - Weighted logistic regression, labels signed_w > 0 with weights |signed_w|, unpenalized intercept, ridge (λ/2):
    matches.
  - Refusals of a nonpositive λ or tol, an empty class, non-overlapping class hulls (HiGHS LP, re-checked on the
    original equalities), non-finite or non-float64 inputs, non-increasing knots, and wrong shapes: match.
  - L-BFGS in float64 on CPU, with fixed ftol, gtol and an iteration cap, and a refusal at the cap: matches.
  - The fixed thread count is enforced exactly.
- **Commit 2 (d8c75174), read line by line:**
  - `x`/`fun` are read via `getattr`, so a missing value refuses;
  - tol ≤ 0 refuses;
  - the converted `threads` is assigned back;
  - a docstring note;
  - the new test assertions.
  The fit logic is unchanged.
- **Re-run (tier3, omni-fleet).** From `git archive d8c75174`, both shas re-hashed as above. Python 3.12.16, numpy
  1.26.4, scipy 1.15.2, all three thread variables = 1, nice 19: "Ran 29 tests in 1.922s / OK", rc 0. This agrees
  with ops' host run.
- **The discrimination point: the sub-interval mass.**
  - Re-derived. ∫₀^0.5 (1 + 1.75x) dx = 0.5 + 1.75/8 = 0.71875. A flat fit scales |w| by 1.875/4.125 everywhere,
    and |w| on [0, 0.5] integrates to 1.78125, so it gives 0.80966. The two are 0.09 apart, against a tolerance of
    10⁻³.
  - The total-mass assertion is forced by the unpenalized intercept when nothing is clipped, so it alone could not
    tell the two apart. The new assertion can.
  - Probe: with λ multiplied by 10⁴ inside the fit, the sub-interval sum is 0.80563 and the assertion fails.
- **Other mutants (scratch copy), each caught:**

  | mutant | failing tests |
  |---|---|
  | a consistent 2λ | the gradient test, which checks the loss against the declared (λ/2) formula to 5e-13 |
  | a penalized intercept | the gradient test |
  | raw weights (no mean-one) | the density test and scale invariance |
  | no pair terms | 3 tests |
  | pair knots taken from the axis knots | 2 tests |
  | a quadratic basis | the basis test |

**Verdict:** C3′ v3 at `d8c75174` may be frozen with the two shas above, under the reading in §1. The conditions in
§2 bind the integration step, not this module.
