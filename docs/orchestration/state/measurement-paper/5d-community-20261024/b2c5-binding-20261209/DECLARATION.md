# DECLARATION B2C5: every version-2 χ² at a declared binning is graded against its own simulated null (DRAFT rev 2, 2026-12-09)

**By** the five-observable lane (tier3-design), on the director's assignment of 2026-12-09. For the director's
binding. **It authorizes nothing.** It runs nothing, reads no product and changes no bound declaration.

**What it implements.** Rows B2 and C5 of Joseph's choice sheet, taken at their defaults
(`DECISION-20261207c-joseph-limitations-choices.md:63`; `limitations-one-measurement-20261207/LIMITATIONS-TABLE.md`
rows B2 and C5). The rule is to grade every χ² at a declared binning against its own simulated null, print each
binning's condition number, and claim coverage only at declared binnings.

**The module it binds.** limitation-resolver's `chi2_null`, merged as PR #1886 at `73225afa0`:
- `limitations-one-measurement-20261207/b2c5-chi2-null-20261208/chi2_null.py`, sha256
  `93a9146979c06faf3618def1a8a44983ce427f3c246f71519b3bb448967b663b`;
- its tests `test_chi2_null.py`, sha256 `facda7c4c4fc28d53a58b01895629018856ebdd3060d3efc517be583bdb7d7db`, with 71
  tests, and 71 of its 72 mutants killed (1 declared equivalent);
- its README, sha256 `e5e8c193f708de3b5b0b145822bdf190a12a1694c058fa5b5522a4fd79211709`.

The interface is tier3-design's (the README's "Interface"). This declaration fixes everything the module leaves to its
binding: the README's "What the binding declaration must also state" and "how each verdict gates a claim".

## 0. Summary

- **Scope (§1).** Every χ² that a version-2 readout prints between the measurement and a prediction, at a binning on
  V2-F2D's declared list (17 binnings). It is graded by `chi2_null`, and the χ²(K) p-value is not reported.
- **Not in scope.** V2-F2D's own toy statistics, which are bound there with their own null (§4.3 of that
  declaration). Version 1's printed χ², which stays as published in version 1.
- **The covariance (§2).** C = C_rest + C_stat at that binning. C_stat is the sample covariance (ddof 1) of the N =
  2,000 statistical-replica unfolds, projected by U. C_rest is every other block of the version-2 covariance at that
  binning. A binning missing any block gets no p.
- **The null (§3).** Under the null, the prediction is the truth, and the measurement's error follows the additive
  model of its covariance:
  - each band that is a finite set of shifts (universes, laterals, response species, run periods) is a centred
    discrete law;
  - one Gaussian carries stat, normalization, C_model_abs and the prediction's own block;
  - `fd_1b_null.check_matched` must hold at 1e-12 against the covariance the module actually grades.
  The stat block is re-estimated from N vectors in every draw. §3 states the assumptions under which this is a
  parametric bootstrap, and what it does not cover.
- **Counts and cuts (§4).** These are fixed here, with no defaults:
  - n_null = 10,000;
  - self_check_n = 2,000 and self_check_z = 5;
  - rank_rel = 1e-12 and eig_ratio = 1e-10, V2-F2D's cuts.
  There is one fresh SeedSequence root per (binning, prediction).
- **Gating (§5).**
  - A p-value is printed only when both calls of §3 are conditioned and their shared self-check is "pass" or
    "skipped". Otherwise neither call's p, T_obs or quantiles is printed or written anywhere.
  - "Disfavoured at α" is decided by Holm's procedure on the margined values p⁺ = p_emp + 3·p_se, over a fixed
    family of binnings, where every withheld binning counts with p⁺ = 1.
  - This binding makes no coverage claim. A readout that mentions coverage cites V2-F2D's verdicts within their own
    scope (§5, C5).

## 1. Scope

**In scope:** each pair (B, P), where B is a binning of V2-F2D §2.4's final list and P is a prediction for which a
version-2 readout prints a χ² against the measurement at B.
- The list of predictions is not fixed here. The readout that prints them declares it before any data χ² is formed,
  and cites this declaration for the grading. For each P the list states two facts, each yes or no, with its source:
  - (a) **shared events:** whether P's Monte Carlo shares events with the unfolding's simulation or with the data;
  - (b) **overlapping tuning:** whether P was fitted, tuned or selected using data that overlap this measurement's
    data.
  §5 says what each "yes" changes.
- A hybrid generator test (row A16) is in scope for its χ² at each binning. Its false-rejection rate and power are
  row A16's own study, not this one's.
- The binnings and their K are V2-F2D's (§2.4 there: C16, M224, M224-pub, P-pT, P-p∥, P-Eav, P-q3, P-W, and the
  nine joint projections J-*), after V2-F2D's support rule. The support sums come from the simulation file, not from
  the data (V2-F2D §2.3), so each K is fixed before any data χ². A binning with K = 0 has no χ².

**Out of scope:**
- V2-F2D's closure and coverage statistics. They are bound in that declaration (the director's record
  DECISION-20261209a, PR #1892), with its own fixed-C_T reference and estimation-noise diagnostic.
- Any binning not on that list, including a user's own binning of the released per-event weights. See §5 (C5).
- Version 1's numbers and wording.

**A use this binding adds.** V2-F2D builds a data band at each binning by the release block recipe, as an internal
diagnostic only (V2-F2D §4.5). This binding builds the measurement's covariance at the same binnings, by the same
recipe, and uses it to grade a printed χ². That use is this binding's. It does not make V2-F2D's diagnostic band a
reported uncertainty, and V2-F2D's own statistics do not read this binding's matrices.

## 2. The inputs at binning B

- **Δ = U f − U x_P.** f is the version-2 data central value and x_P the prediction, both on the fine grid (the union
  grid for M224-pub), projected by B's U (V2-F2D §2, inside Ω). K is B's number of bins.
- **C_stat** is the sample covariance (ddof 1) of the N statistical-replica unfolds of the version-2 measurement,
  each projected by U. Their production is pinned by ibu-chi's measurement declaration, as cited by V2-F2D §4.5. Under
  this condition the module's bound "rank ≤ N − 1" is a consistency check (README, binding note 3). **N = 2,000.**
- **C_rest** is the sum of every other block of the version-2 covariance at B. Each block is built by the release
  block recipe (`release-finegrid-20261207/README.md:159-206`) with B's U, from the measurement's own products:
  - the flux block, from the 100 flux-universe unfolds with their constraint weights;
  - one block per interaction and detector band, over that band's universe unfolds;
  - one lateral block per band, d_b d_bᵀ with d_b = (U x_b(+1σ) − U x_b(−1σ)) / 2. For the MINOS muon-energy band,
    each endpoint is first multiplied per fine pT bin by its recorded factor, before U;
  - normalization (0.014 f)(0.014 f)ᵀ, with f = U x(central);
  - C_model_abs = diag(f) C_model diag(f);
  - C_resp, the four primary species' d_s d_sᵀ;
  - C_PL,5D = diag(f) P_rel diag(f).
  These are the data-side blocks. V2-F2D's ε_b signs and its vanished-band rule belong to the held-out toys'
  surrogate (V2-F2D §4.4) and are not used here: a centred two-point law is the same for either sign.
  - **The prediction's own block.** It is added only when P's Monte Carlo is independent of the measurement (§1
    fact (a) is "no"). The hypothesis is then about P's parent spectrum, and the block is P's Monte Carlo
    statistical covariance at B. When (a) is "yes", no block is added and §5's label is printed. When P has no
    Monte Carlo error on record, its omission is printed with the χ².
- **A missing block.** The grading needs every block above at B. A binning where any of them is not available
  gets no p. An example is M224-pub when V2-F2D §3.5's optional C_resp or C_PL,5D reruns are not produced. The χ² at
  that binning is withheld (§5) and the missing block is named. A block is never left out of C_rest while it stays
  in the draw, or the reverse.
- **Symmetry, before anything else.** Each block X, and C_stat, is built in float64. The driver requires
  max|X − Xᵀ| ≤ 1e-12 · max|X|. Otherwise it is a STOP for (B, P). Then it replaces X by (X + Xᵀ) / 2. That is the
  only change made to any block, and it is at roundoff. C_rest is the sum of the symmetrized blocks in the order
  listed above, so it is exactly symmetric, as the module requires (`chi2_null.py:243-254`, `np.array_equal`).
- **PSD, block by block.** With λ the eigenvalues of a symmetrized block X, X is accepted as PSD to working
  precision if λ_min ≥ −τ_K·λ_max, where τ_K = 10·K·ε and ε = 2.22e-16. That is the ρ-scan's rule
  (`2d-closeout/ref7-rho-scan-20261208/DECLARATION.md:79`, `:111-113`). A block outside it is a STOP for (B, P). It
  is never clipped and never replaced. An accepted block is passed as built, not re-assembled from its
  eigendecomposition.
- **Which test applies where.** The module tests C_rest and C_stat itself at roundoff(K) = 32·√K·ε
  (`chi2_null.py:243-254`). Its rule is looser than τ_K for K ≤ 10 and tighter for K ≥ 11 (τ_10/roundoff(10) = 0.988,
  τ_11/roundoff(11) = 1.036, τ_224/roundoff(224) = 4.677, **arithmetic**):
  - **C_stat** goes to the module as it is, so its preflight IS the module's test: the driver applies roundoff(K) to
    it, not τ_K.
  - **C_rest's blocks** are tested at τ_K. Their sum is then tested by the module. A sum of accepted blocks that the
    module still refuses is a STOP, reported with both numbers.
  - **The Gaussian's covariance G** (§3) is tested as a whole at τ_K before sampling, after each of its blocks is
    accepted.
  Every block here is built by this analysis in float64, as a sample covariance or a sum of outer products. None is
  read from a published text at three significant figures, so the ρ-scan's text-release case (`:95-98`) does not
  arise. A future block read from text needs an amendment.

## 3. The null and its draw

**The null hypothesis:** P is the true spectrum, and the measurement's error is distributed as the additive model of
its covariance at B.

**The assumptions that make the p-value a parametric bootstrap.** The reported p is exact only if all of them hold:
1. Under the null, the measurement's error at B is centred. Any bias of the unfolding at P's spectrum is inside the
   covariance's model term, not a mean offset.
2. The 2,000 replica unfolds behave like N independent draws from a Gaussian, so that their sample covariance is
   Wishart. The module simulates C_stat's estimation noise under this law only.
3. Every other block is fixed: its own estimation noise is not simulated. The flux block in particular comes from 100
   universes.
4. When P's own Monte Carlo block is added, P's Monte Carlo is independent of the measurement (§2).

Stat enters once in the numerator's covariance and once, re-estimated, in the denominator. Nothing is counted twice.
With mixed blocks the p is approximate even under 1–4. At K = 1, with fixed variance a and stat variance s,
T = (a + s) Z² / (a + s U), with U ~ χ²_{N−1} / (N − 1). So the null depends on the unknown ratio a / s, which the
draw replaces by its estimate. The self-check validates only the independent, full-rank, stat-only case with N > K,
by Hotelling's law (README, "What the self-check does not do"). It does not validate assumptions 1–4.

**The draw** passed to `chi2_null` is `lambda rng, m: fd_1b_null.simulate(laws, gauss, m, rng)`. The laws are bound
as follows, with U applied to every member before the law is formed:

| block | law | probabilities |
|---|---|---|
| flux | `Discrete.centred(X, p)`, the rows of X the 100 flux-universe unfolds | the constraint weights normalized, p = w / Σw (`s1_assemble.py:133-144`) |
| each interaction or detector band | `Discrete.centred(X, p)` over its universe unfolds | uniform, 1/n for n universes |
| each lateral band | `Discrete.two_point(2·d_b)`, which gives ±d_b | 1/2 each |
| each C_resp species | `Discrete.two_point(2·d_s)`, which gives ±d_s | 1/2 each |
| C_PL,5D | `Discrete.centred(Y, e)`, with row P of Y equal to √k · f ∘ g_P, for PA, PB and PC | the exposure shares e_P |

- The factor 2 in `two_point` is required because `Discrete.two_point(δ)` puts ±δ/2 (`fd_1b_null.py:73-77`).
- The C_PL,5D law's covariance is k Σ e_P (f ∘ g_P)(f ∘ g_P)ᵀ = diag(f) P_rel diag(f), because Σ e_P g_P = 0 by the
  construction of m̄ (README recipe). `centred` subtracts a weighted mean that is zero to roundoff.
- `gauss` = C_stat,eff + normalization + C_model_abs, plus P's own block when §2 adds it. C_model_abs stays in the
  Gaussian, as in LL5D's null (V2-F2D §4.4, "the additive model").
- `fd_1b_null.simulate` samples the Gaussian by `multivariate_normal(..., method="eigh")`, which takes the square
  root of each eigenvalue's absolute value. So an eigenvalue of G accepted at −τ_K·λ_max adds at most 2τ_K·λ_max to
  that mode's variance. The driver runs every draw with numpy's warnings raised as errors. The sampler's
  "not symmetric positive-semidefinite" warning is then a STOP for (B, P).

**One effective stat block for everything.** The module zeroes C_stat's eigenvalues at or below roundoff(K) times
its largest (`stat_modes`, `chi2_null.py:106-114`), and then grades against C_rest + C_stat,eff (`:330-335`). The
driver computes the same C_stat,eff with the bound module's own `stat_modes`:
- if nothing is cleaned, C_stat,eff = C_stat;
- otherwise C_stat,eff is ldexp(sym(L Lᵀ), −2e_s), from `stat_modes`' L and e_s, with sym(A) = (A + Aᵀ)/2.

This is the module's matrix up to its exact power-of-two scale. C_stat,eff is the stat block of `gauss`, and the
matched target is C_eff = C_rest + C_stat,eff. The raw sum is not used.

**`check_matched(laws, gauss, C_eff)`** must pass at its 1e-12 tolerance before the call. The driver also requires
max|C_eff| > 0 and a finite returned value, so an all-zero target, or a NaN, is a STOP rather than a pass.

**Inside the module,** each draw also re-estimates C_stat from N Gaussian vectors (ddof 1) of C_stat,eff's modes. T*
is formed against that draw's C* = C_rest + C_stat*. This is REF-G1's R1 null (README, "The statistic and its
null").

**The reference is not conditioned on the gate.** The observed matrix must pass both of the module's conditioning
cuts, rank and correlation eigenvalue ratio, or no p is formed. Each simulated C* is checked only for numerical rank,
and one rank failure refuses the whole call (`chi2_null.py:123-150`, `:342-373`). So the p-value's reference
includes simulated matrices that would fail the correlation cut. Near that cut the reference and the gate differ
most. The second read's example: at N = 2,000, C_rest = [[1, 1], [1, 1]] and C_stat = 1.01e-10·[[1, −1], [−1, 1]],
the observed matrix passes, and 38 % of simulated matrices fall below the correlation cut. So:
- a binning whose corr_eig_ratio lies in [eig_ratio, 100·eig_ratio) is printed with the label "near the conditioning
  cut: the null's reference includes matrices the gate would refuse";
- it is not called disfavoured (§5).

**Printed beside, with no gating of its own:** the same call with a Gaussian draw, N(0, C_eff), and the same root.
It shows how far the discrete band laws move p from the Gaussian answer. It shares the additive call's gate (§5).

**What the null does not cover:**
- assumptions 1–4 above;
- the estimator's response: the additive model is a model of the covariance. Equal covariances do not make the tail
  probabilities equal (V2-F2D §4.4);
- the prediction's Monte Carlo error when it shares events with the measurement (§1 fact (a) "yes");
- a prediction chosen with data that overlap this measurement (§1 fact (b) "yes").

## 4. Counts, cuts and seeds

| argument | value | why |
|---|---|---|
| n_null | 10,000 | p_se ≤ 0.005 everywhere, and 0.00099 at p = 0.01. The 0.99 quantile rests on about 100 exceedances |
| self_check_n | 2,000 | Hotelling's law tested at its 0.68, 0.95 and 0.99 quantiles |
| self_check_z | 5 | as the module's own law tests |
| rank_rel | 1e-12 | LL5D's numerical-rank cut, as V2-F2D |
| eig_ratio | 1e-10 | V2-F2D's correlation-eigenvalue cut |
| N | 2,000 | the statistical replicas (§2) |

The self-check runs once per (B, P), on root child 2. The Gaussian-draw call of §3 uses the same root, so it repeats
the identical check on the same child. It is a replay, not a second check. The driver requires the two calls'
`self_check` records to be equal, or it is a STOP.

**Seeds.**
- The root for binning index i (its row in V2-F2D §2.4's final table, from 0) and prediction index j (its row in the
  readout's declared list, from 0) is `numpy.random.SeedSequence(entropy=[17160722210429480793, i, j])`.
- The first entry is the first 16 hex digits of sha256(`"B2C5-BINDING-20261209"`) as an integer. It is computed by
  `int(hashlib.sha256(b"B2C5-BINDING-20261209").hexdigest()[:16], 16)`, not typed.
- Every root is fresh, built by the driver immediately before its call. This is a driver check: the module cannot
  see whether a root was used before. The driver requires the record's `root.spawn_offset` to be 0 and its
  `root.entropy` to be the triple above, and otherwise STOPs (README, binding note 2).
- The Gaussian-draw call of §3 uses the same triple, in a root rebuilt fresh.

## 5. What is printed, and how each verdict gates a claim

**The order for each (B, P).**
1. Preflight: §2's symmetry, PSD and missing-block rules, and §3's `check_matched`.
2. The additive call, then its root check.
3. The Gaussian-draw call, then its root check, and the equality of the two `self_check` records.
4. The gate below, applied to both records together.
5. Only then is anything written.

A STOP or a `Chi2NullRefusal` at any step ends (B, P). Any record already returned is discarded unprinted.

**The gate:**

| state | what is reported |
|---|---|
| a STOP of §2, §3 or §4 (seeds), or a `Chi2NullRefusal` from either call | no χ², no p, no quantile for either call. The STOP or refusal is printed unrepaired |
| either record not conditioned | no χ², no p, no quantile for either call. "Ill-conditioned at B" with cond, rank and the correlation ratio. Nothing about P is claimed at B |
| conditioned, self-check "pass" | both calls' T_obs, p_emp ± p_se and quantiles |
| conditioned, self-check "skipped" | as "pass", labelled with the module's skip `reason` |
| conditioned, self-check "fail" or "refused" | no χ², no p, no quantile for either call. The self-check record is printed (its `rows` on "fail", its `reason` on "refused"), and the lane reports it to the director before any wording |

- **Withheld means withheld everywhere.** Where the gate withholds, the driver writes T_obs, p_emp, p_se and
  quantiles as `{"withheld": <the gate row>}` in the receipt and the readout, and keeps the module's values nowhere.
- **A field the module never returned,** after a refusal or a STOP, is written as `{"unavailable": <reason>}`.
- **Printed for every (B, P), whatever the gate says:**
  - K and N;
  - the preflight numbers: each block's max|X − Xᵀ| / max|X|, λ_min / λ_max and τ_K, C_stat's at roundoff(K), and
    the `check_matched` value;
  - the root triple;
  - where a record exists: its rank, cond, corr_eig_ratio, conditioned, C_stat_rank, `hartlap` and root record.
    The module prints "not applicable (block sum)" for `hartlap` here, since C_rest is not zero. It is never applied;
  - the self-check verdict, with its `rows` or its `reason`;
  - the labels of §2, §3 and below that apply.

**"Disfavoured."** For one P, its family is every binning of V2-F2D §2.4's final list with K > 0. The family is
fixed before any data χ² (§1).
- Each binning's value is p⁺ = p_emp + 3·p_se, the additive call's p with a margin of 3 Monte Carlo standard
  errors. The factor 3 is the same as LL5D's `SE_MARGIN` (`fd_1b_null.py:49`); there it margins an estimated
  coverage content, here a p-value.
- A binning whose p is withheld, or that carries the near-cut label of §3, stays in the family with p⁺ = 1. It is
  never rejected, and it keeps the family size m fixed.
- Holm's step-down procedure runs on the p⁺ values at the α the readout declares. With p⁺ sorted ascending,
  p⁺₍₁₎ ≤ … ≤ p⁺₍ₘ₎, binning (k) is rejected if p⁺₍ⱼ₎ < α / (m − j + 1) strictly for every j ≤ k. The procedure
  stops at the first j that fails. Ties are taken in V2-F2D §2.4's table order.
- P is "disfavoured at B at level α" exactly when binning B is rejected. The margin is applied before Holm, never as
  a separate check after it.
- There is no correction across predictions: each P's statement is its own.
- A p printed outside this procedure is labelled "nominal, no multiplicity adjustment".
- **§1 fact (a) "yes":** the χ² and p are printed with the label "P's Monte Carlo error, correlated with the
  measurement's, is not in C". P is not called disfavoured at any binning.
- **§1 fact (b) "yes":** the p is printed with the label "P was chosen using overlapping data: the null's level does
  not hold". P is not called disfavoured at any binning.
- Any wording is Joseph's.

**C5, coverage claims.** This binding makes no coverage claim, at any binning.
- A readout that mentions coverage cites V2-F2D's verdicts as they are. Those are per-cell and joint tests of the
  fixed held-out C_T, for V2-F2D's sampled natures, readings and surrogates, at its binnings and in its families
  (V2-F2D §4.3, §4.4). In its branch 50 there is no joint family for K > 18.
- C_T omits C_resp and C_PL,5D, because the toys do not draw them (V2-F2D §4.4). The joint coverage of the
  reported data covariance itself is outside V2-F2D's test.
- A PASS there means only that no under-coverage was detected, at that level and resolution, against the additive
  model, for that C_T.
- No coverage statement is made at any binning V2-F2D does not grade. In particular, "usable up to about N/2 bins"
  is not a coverage claim (LIMITATIONS-TABLE rows B2, B18).
- For a binning of the user's own, the release offers `chi2_null` and this declaration's recipe as the way to grade
  a χ². That is a grading tool, not a coverage statement. Its README wording is Joseph's.

## 6. The driver and its tests

The readout of each in-scope χ² calls `chi2_null` through one driver function of this lane. It goes in the version-2
readout package, with the module imported by its bound sha256. The driver:
- passes exactly §4's values, never a default;
- builds the fresh root of §4 and checks the record's spawn offset and entropy;
- runs §2's symmetry, PSD and missing-block rules and §3's `check_matched` against C_eff before the call;
- runs §5's order and gate, and prints or writes no withheld value;
- writes §5's printed fields for every (B, P), including those with no p;
- runs Holm on p⁺ over the fixed family.

**Its tests, on synthetic inputs:**
- each of §4's values, captured at the call boundary by a stand-in for `chi2_null` that records its keyword
  arguments. rank_rel and eig_ratio are not in the record, so the record cannot be the test;
- a used root refused, and an entropy other than §4's refused;
- an asymmetry above 1e-12 relative is a STOP; one below it is symmetrized and passed;
- a C_rest block at λ_min = −2τ_K·λ_max is a STOP, and one at −0.5τ_K·λ_max passes unchanged. The test is run at
  K = 224, where the module would refuse the same block if it were passed as C_stat;
- a C_stat between roundoff(K) and τ_K is a STOP at the preflight;
- a cleaned C_stat: `check_matched` is run against C_eff, and the second read's case (C_rest = diag(0.01, 1.02e-12),
  C_stat = diag(1, 8e-15)) is matched on C_stat,eff, not on the raw sum;
- an all-zero target, or a NaN match, is a STOP;
- a draw whose laws miss C_eff by more than 1e-12 is a STOP;
- each law of §3's table reproduces its block, with the factor 2 of `two_point`;
- a missing block withholds the binning;
- the sampler's PSD warning is a STOP;
- an ill-conditioned binning prints no p for either call;
- "fail" and "refused" self-checks print no p for either call and write `{"withheld": …}`. "fail" prints `rows`,
  "refused" prints `reason`;
- a "skipped" self-check prints p with its `reason`;
- a refusal in the Gaussian call after a successful additive call prints neither p;
- unequal `self_check` records in the two calls are a STOP;
- the near-cut label, and its exclusion from "disfavoured";
- "disfavoured" exactly at the Holm boundary, with the margin;
- Holm on p⁺ against an independent implementation, with withheld binnings at p⁺ = 1. The second read's pair (p
  near 0.023 and 0.040 at α = 0.05, family of 2) must give the margined answer: neither rejected;
- facts (a) and (b) "yes" print their labels and block "disfavoured".

Every gate dropped or loosened must be killed by a mutant. The driver's sha256 goes to the director before it runs.

## 7. Cost

- **Machine.** The README's measured rate is about 14 ms per null draw at K = 205 and N = 2,000, on one laptop core.
  At K = 16 and N = 50 it is 0.06 ms. The two benchmarks change N as well as K, so they establish neither a scaling
  law nor an upper bound.
- **The estimate assumes a draw's time is linear in K** at N = 2,000, at 14 ms × K / 205 **(arithmetic, from that
  rate)**.
  - Each call makes n_null + self_check_n = 12,000 draws. The self-check's draws cost about as much as the null's.
  - Over the 17 binnings, K sums to 1,247. So one call over all binnings takes about 17 min: 6.1 for M224 and M224-pub,
    10.0 for the nine joint projections, 0.9 for the rest.
  - With the Gaussian-draw call, it is about 34 min per prediction.
- This is an estimate under the assumed scaling, not a bound. The driver measures each call's time and prints it. It
  needs no node-hours.
- **Lane-hours:** 4 to 5 for the driver, its tests and mutants, plus one read.

## 8. Searches

- Search: `chi2_null|B2C5|graded against its own simulated null` (`git grep -l -E`; docs/orchestration/**/*.md,
  docs/orchestration/**/*.py, nd-unfolding/**/*.py) @ 6ed069ba66f9cc38341a490faf4c588f012bf850. It found 5 files:
  `LIMITATIONS-TABLE.md`, and #1886's README, `chi2_null.py`, `test_chi2_null.py` and `mutants_chi2_null.py`. None
  of them is a binding of the module.

## 9. Left to the director, with defaults

| question | default |
|---|---|
| n_null | 10,000 (§4); 100,000 would give p_se ≈ 0.0003 at p = 0.01, at 10 × the machine time |
| the margin for "disfavoured" | 3 p_se, applied before Holm (§5) |
| the Gaussian-draw print | printed beside, with no gating of its own (§3) |
| the near-cut band | [eig_ratio, 100·eig_ratio) (§3) |
| facts (a) and (b) "yes" | printed with a label, never "disfavoured" (§5) |

## 10. Revisions

- Rev 1 (2026-12-09). First draft, for one full read.
- Rev 2 (2026-12-09). After the full read (codex-school, gpt-6.2-sol, high: REVISE, two BLOCKERs and six MAJORs;
  answers in `DISPOSITIONS-rev1.md`):
  - one gate for both calls, with withheld values written nowhere (§5);
  - Holm on the margined p⁺, over a fixed family with withheld binnings at p⁺ = 1 (§5);
  - the bootstrap's assumptions, and facts (a) and (b) for each prediction (§1, §3);
  - the reference not conditioned on the correlation gate, and the near-cut label (§3);
  - one effective stat block for the matching and the draw (§3);
  - the symmetry rule, and which PSD test applies to which matrix (§2);
  - the laws bound by block, with the data-side lateral rule and no partial blocks (§2, §3);
  - C5 limited to V2-F2D's own verdicts, and the new use named (§1, §5);
  - the tests at the call boundary, and a cost with self-checks and a stated model (§6, §7).
