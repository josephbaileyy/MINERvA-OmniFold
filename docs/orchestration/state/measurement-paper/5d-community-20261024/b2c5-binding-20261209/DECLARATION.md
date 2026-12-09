# DECLARATION B2C5: every version-2 χ² at a declared binning is graded against its own simulated null (DRAFT rev 1, 2026-12-09)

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
  binning.
- **The null (§3).** Under the null, the prediction is the truth, and the measurement's error follows the additive
  model of its covariance:
  - each systematic band is a centred discrete shift;
  - one Gaussian carries stat, normalization and the continuous blocks;
  - `fd_1b_null.check_matched` must hold at 1e-12.
  The stat block is re-estimated from N vectors in every draw.
- **Counts and cuts (§4).** These are fixed here, with no defaults:
  - n_null = 10,000;
  - self_check_n = 2,000 and self_check_z = 5;
  - rank_rel = 1e-12 and eig_ratio = 1e-10, V2-F2D's cuts.
  There is one fresh SeedSequence root per (binning, prediction).
- **Gating (§5).**
  - A p-value is reported only for a conditioned binning whose self-check is "pass" or "skipped".
  - "Disfavoured at α" needs p_emp + 3·p_se < α, inside Holm over the declared binnings.
  - Coverage is claimed only where V2-F2D grades it.

## 1. Scope

**In scope:** each pair (B, P), where B is a binning of V2-F2D §2.4's final list and P is a prediction for which a
version-2 readout prints a χ² against the measurement at B.
- The list of predictions is not fixed here. The readout that prints them declares it before any data χ² is formed,
  and cites this declaration for the grading.
- A hybrid generator test (row A16) is in scope for its χ² at each binning. Its false-rejection rate and power are
  row A16's own study, not this one's.
- The binnings and their K are V2-F2D's (§2.4 there: C16, M224, M224-pub, P-pT, P-p∥, P-Eav, P-q3, P-W, and the
  nine joint projections J-*), after V2-F2D's support rule. A binning with K = 0 has no χ².

**Out of scope:**
- V2-F2D's closure and coverage statistics. They are bound in that declaration (the director's record DECISION-20261209a, PR #1892), with its own
  fixed-C_T reference and estimation-noise diagnostic.
- Any binning not on that list, including a user's own binning of the released per-event weights. See §5 (C5).
- Version 1's numbers and wording.

## 2. The inputs at binning B

- **Δ = U f − U x_P.** f is the version-2 data central value and x_P the prediction, both on the fine grid (the union
  grid for M224-pub), projected by B's U (V2-F2D §2, inside Ω). K is B's number of bins.
- **C_stat** is the sample covariance (ddof 1) of the N statistical-replica unfolds of the version-2 measurement,
  each projected by U. Their production is pinned by ibu-chi's measurement declaration, as cited by V2-F2D §4.5. So
  C_stat is the N-replica sample covariance projected by U. This is the condition under which the module's bound
  "rank ≤ N − 1" is a consistency check (README, binding note 3). **N = 2,000.**
- **C_rest** is the sum of every other block of the version-2 covariance at B, built by V2-F2D §4.5's recipe with U:
  - the flux block, from the weighted flux-universe unfolds;
  - one block per interaction and detector band;
  - the laterals carried;
  - normalization, C_model_abs, C_resp and C_PL,5D.
  Where a prediction has a Monte Carlo statistical covariance of its own, that block is added to C_rest. Where it
  has none, its omission is printed with the χ².
- **The clean-up before the call** (README, binding note 1). Each block X of C_rest, and C_stat, is checked separately
  in float64:
  - X must be symmetric to 1e-12 relative.
  - With λ the eigenvalues of X, X is accepted as PSD to working precision if λ_min ≥ −τ_K·λ_max, where
    τ_K = 10·K·ε and ε = 2.22e-16. That is the ρ-scan's rule (`2d-closeout/ref7-rho-scan-20261208/DECLARATION.md:79`,
    `:111-113`). A block outside it is a STOP for (B, P). It is never clipped and never replaced.
  - An accepted block is passed as built. It is not re-assembled from its eigendecomposition.
  - The module then applies its own test to the sum, at roundoff(K) = 32·√K·ε. τ_K is the looser of the two for
    K > 10. A sum of accepted blocks that the module still refuses is a STOP, reported with both numbers.
  Every block here is built by this analysis in float64, as a sample covariance or a sum of outer products. None is
  read from a published text at three significant figures, so the ρ-scan's text-release case (`:95-98`) does not
  arise. A future block that is read from text needs an amendment.

## 3. The null and its draw

**The null hypothesis:** P is the true spectrum, and the measurement's error is distributed as the additive model of
its covariance at B.

**The draw** passed to `chi2_null` is `lambda rng, m: fd_1b_null.simulate(laws, gauss, m, rng)`, with:
- `laws`: one centred discrete law per systematic band at B, whose support is that band's universe shifts. These are
  the flux universes with their constraint weights, and each interaction or detector band's universes, as in LL5D's
  null (`nd-unfolding/fd_1b_null.py:83-106`; V2-F2D §4.4, "the additive model"). Each lateral is a two-point law at
  ±v_b, with V2-F2D's pinned ε_b.
- `gauss`: one Gaussian with covariance C_stat + normalization + C_model_abs + C_resp + C_PL,5D, plus the
  prediction's own block if there is one.
- `fd_1b_null.check_matched(laws, gauss, C)` must pass at its 1e-12 tolerance before the call. Otherwise it is a STOP
  for (B, P).

**Inside the module,** each draw also re-estimates C_stat from N Gaussian vectors (ddof 1). T* is formed against that
draw's C*. This is REF-G1's R1 null (README, "The statistic and its null").

**Printed beside, with no gating:** the same call with a Gaussian draw, N(0, C), and the same root. It shows how far
the discrete band laws move p from the Gaussian answer.

**What the null does not cover:**
- Only C_stat's estimation noise is simulated. The flux block also comes from a finite set of universes, and its
  estimation noise is not simulated.
- The additive model is a model of the covariance, not of how the estimator responds. Equal covariances do not make
  the tail probabilities equal (V2-F2D §4.4).
- The self-check validates only the stat-only limit of the procedure (README, "What the self-check does not do").

## 4. Counts, cuts and seeds

| argument | value | why |
|---|---|---|
| n_null | 10,000 | p_se ≤ 0.005 everywhere, and 0.0010 at p = 0.01. The 0.99 quantile rests on 100 exceedances |
| self_check_n | 2,000 | Hotelling's law tested at its 0.68, 0.95 and 0.99 quantiles |
| self_check_z | 5 | as the module's own law tests. 17 binnings × the predictions × 3 levels are each checked once |
| rank_rel | 1e-12 | LL5D's numerical-rank cut, as V2-F2D |
| eig_ratio | 1e-10 | V2-F2D's correlation-eigenvalue cut |
| N | 2,000 | the statistical replicas (§2) |

**Seeds.**
- The root for binning index i (its row in V2-F2D §2.4's final table, from 0) and prediction index j (its row in the
  readout's declared list, from 0) is `numpy.random.SeedSequence(entropy=[17160722210429480793, i, j])`.
- The first entry is the first 16 hex digits of sha256(`"B2C5-BINDING-20261209"`) as an integer. It is computed by
  `int(hashlib.sha256(b"B2C5-BINDING-20261209").hexdigest()[:16], 16)`, not typed.
- Every root is fresh. The driver requires the record's `root.spawn_offset` to be 0 and its entropy to be the triple
  above, and otherwise STOPs (README, binding note 2).
- The Gaussian-draw call of §3 uses the same root, rebuilt fresh.

## 5. What is printed, and how each verdict gates a claim

**Printed for every (B, P), whether or not a p-value is formed:**
- K, N;
- the record's rank, cond, corr_eig_ratio, conditioned and C_stat_rank;
- `hartlap`: the module prints "not applicable (block sum)" here, since C_rest is not zero. It is never applied;
- the self-check verdict and its rows;
- the root record;
- §2's clean-up numbers: λ_min / λ_max of each block, and τ_K;
- §3's Gaussian-draw p.

**The gate:**

| record | what is reported |
|---|---|
| not conditioned | no χ², no p, no quantile. "Ill-conditioned at B" with cond, rank and the correlation ratio. Nothing about P is claimed at B |
| conditioned, self-check "pass" | T_obs, p_emp ± p_se and the quantiles |
| conditioned, self-check "skipped" | as "pass", labelled with the module's skip reason ("the Hotelling check does not apply") |
| conditioned, self-check "fail" or "refused" | no p is claimed. The record is printed, and the lane reports it to the director before any wording |
| any Chi2NullRefusal, or a STOP of §2 or §3 | no p. The refusal is printed unrepaired |

**"Disfavoured."** A readout may call P disfavoured at B at level α only if p_emp + 3·p_se < α. The margin of 3 Monte
Carlo standard errors follows V2-F2D's SE_MARGIN. Multiplicity: for one P, Holm's procedure runs over the binnings
where a p is reported, at the α that the readout declares. A p with no Holm adjustment is printed as nominal. Any
wording is Joseph's.

**C5, coverage claims.** Coverage of the version-2 covariance is claimed only at the binnings V2-F2D grades, and only
as its verdicts allow: PASS, FAIL or INCONCLUSIVE per family, for its sampled natures and its C_T. No coverage
statement is made at any other binning. In particular, "usable up to about N/2 bins" is not a coverage claim
(LIMITATIONS-TABLE rows B2, B18). For a binning of the user's own, the release offers `chi2_null` and this
declaration's recipe as the way to grade a χ². Its README wording is Joseph's.

## 6. The driver and its tests

The readout of each in-scope χ² calls `chi2_null` through one driver function of this lane. It goes in the version-2
readout package, with the module imported by its bound sha256. The driver:
- passes exactly §4's values, never a default;
- builds the root of §4 and checks the record's spawn offset and entropy;
- runs §2's clean-up and §3's `check_matched` before the call;
- writes §5's printed fields for every (B, P), including those with no p;
- applies §5's gate, and prints no p where the gate withholds one.

**Its tests, on synthetic inputs:**
- each of §4's values, read back from the record;
- a used root refused;
- an entropy other than §4's refused;
- a block at λ_min = −2τ_K·λ_max is a STOP, and one at −0.5τ_K·λ_max passes unchanged;
- a draw whose laws miss C by more than 1e-12 is a STOP;
- an ill-conditioned binning prints no p;
- a "fail" self-check prints no p;
- a "skipped" self-check prints p with its label;
- "disfavoured" exactly at the margin;
- Holm against an independent implementation;
- the Gaussian-draw p is printed and gates nothing.

Every gate dropped or loosened must be killed by a mutant. The driver's sha256 goes to the director before it runs.

## 7. Cost

- **Machine.** README's measured rate is about 14 ms per null draw at K = 205 and N = 2,000, on one laptop core.
  Below that it falls quickly: 0.06 ms at K = 16 and N = 50. Per prediction, at n_null = 10,000 **(arithmetic, from
  that rate)**:
  - the two binnings of K up to 224 (M224 and M224-pub) take about 5 min;
  - the nine joint projections, K 42 to 112, take at most about 9 more;
  - the rest (C16 and the five projections) take under a minute.
  So it is under 20 min per prediction, and the same again for the Gaussian-draw print. This is an estimate that
  scales the measured rate with K; the driver measures it. It needs no node-hours.
- **Lane-hours:** 3 to 4 for the driver, its tests and mutants, plus one read.

## 8. Searches

- Search: `chi2_null|B2C5|graded against its own simulated null` (`git grep -l -E`; docs/orchestration/**/*.md,
  docs/orchestration/**/*.py, nd-unfolding/**/*.py) @ 6ed069ba66f9cc38341a490faf4c588f012bf850. It found 5 files:
  `LIMITATIONS-TABLE.md`, and #1886's README, `chi2_null.py`, `test_chi2_null.py` and `mutants_chi2_null.py`. None
  of them is a binding of the module.

## 9. Left to the director, with defaults

| question | default |
|---|---|
| n_null | 10,000 (§4); 100,000 would give p_se ≈ 0.0003 at p = 0.01, at 10 × the machine time |
| the margin for "disfavoured" | 3 p_se (§5) |
| the Gaussian-draw print | printed beside, with no gating |

## 10. Revisions

- Rev 1 (2026-12-09). First draft, for one full read.
