# B2 + C5: a chi-square graded against its own simulated null (limitation-resolver, 2026-12-08)

The director approved this reference implementation on 2026-12-08. It implements rows B2 and C5 of Joseph's
2026-12-07 (c) choice sheet (`DECISION-20261207c-joseph-limitations-choices.md`; `../LIMITATIONS-TABLE.md` rows B2, C5).
The rule: *grade every χ² at a declared binning against its own simulated null, print each binning's condition
number, and claim coverage only at declared binnings.*

It is a module and its tests. It reads no product, runs nothing on NERSC and binds nothing.

## Where it binds, and where it does not (tier3-design, 2026-12-08)

- **Not in V2-F2D.** V2-F2D rev 16 already binds B2's content for its own binnings: joint coverage against a fixed-C_T
  simulated reference, plus a printed estimation-noise diagnostic (its DECLARATION.md §4.3). Adding a second statistic
  to that grader would change a bound declaration. tier3 relabels V2-F2D's printed χ²·(N−K−2)/(N−1) as "guide only
  (block sum)" and changes nothing else.
- **In a later declaration.** That is the 5D rerun's closure-and-coverage declaration, or the generator χ² of row A16.
  For a data-against-prediction χ², T_obs = Δᵀ Ĉ⁻¹ Δ graded against its own null is the piece that was missing.
  The binding is tier3's.
- The interface below is tier3's, so its driver can call the module without an adapter. The module does not import
  `v2_f2d_grade`.

## The statistic and its null

    T_obs = Δᵀ C⁻¹ Δ,    C = C_rest + C_stat

Here C_stat is a sample covariance of N replicas (ddof 1), and C_rest is the sum of the blocks held fixed. Under the
null **stated by the caller**, each of n_null draws forms

    Δ* = draw(rng₀, m) row,    C* = C_rest + cov(N vectors from N(0, C_stat), ddof 1),    T* = Δ*ᵀ C*⁻¹ Δ*.

T* is the same formula as T_obs, uncorrected. This is REF-G1's R1 null (`DECISION-20261104-joseph-g1-r1-calibrated-bars.md`
item 2, `nd-unfolding/ref_g1/ref_g1_read.py:162-188`), generalised to any binning and any fixed block.

- **p-value:** p_emp = (1 + #{T* ≥ T_obs}) / (1 + n_null), with p_se = √(p(1−p)/n_null). Quantiles of T* are given at
  0.68, 0.95 and 0.99.
- **The χ²:** `fd_1b_null.chi2_nonnull`'s, with LL5D's rank cut. Its ndf must equal K, or the call is refused.
- **Exact rescaling.** Before any eigendecomposition, each matrix is multiplied by an exact power of 4 (and Δ and the
  draws by the matching power of 2) so that its largest entry is O(1). The statistic, the cuts and the ratios are
  invariant under this rescaling, and it is exact in floating point, so tiny or large binnings neither underflow nor
  overflow (a test checks that scales 2⁻⁵⁰⁰ and 2²⁰⁰ give an identical result). Each χ² row is also brought to
  O(1) by its own exact power of two around LL5D's call and scaled back, so a statistic is exact whenever it is
  representable in float64 (2⁻¹⁰⁶² and 2¹⁰²³ are both tested). The self-check gets C_stat at its own scale, so a
  large C_rest cannot erase it.
- **C_stat's modes: one definition.** A mode is an eigenvalue above roundoff(K) = 32·√K·ε times C_stat's largest
  |eigenvalue|. That is a fixed tolerance, not the caller's rank_rel. The basis is a measurement: in rank-deficient
  sample covariances (K = 3 to 600, N from 2 up), the null-space eigenvalues stayed below about 3·ε·λ_max at every
  K, so the tolerance has a margin of at least 30 (32.9 at K = 3, larger at larger K). At K = 200 it is 1.0e-13, ten times below LL5D's own 1e-12 rank
  cut, so no mode LL5D would keep is ever discarded as roundoff. Eigenvalues at roundoff level are set to zero,
  and when any is, the observed C uses the cleaned C_stat too, so the observed statistic and the simulation see the
  same covariance. `C_stat_rank` records the number of modes.
- **Conditioning (C5), printed for every binning:**
  - the rank (eigenvalues above rank_rel·λ_max);
  - cond = λ_max/λ_min;
  - the correlation matrix's eigenvalue ratio.

  A binning is *conditioned* when it has rank K and that ratio is at least eig_ratio. Otherwise no p-value, quantile
  or substitute is formed, as in V2-F2D §4.3.
- **Hartlap's factor (N−K−2)/(N−1):** printed only when C_rest is exactly zero, a pure Gaussian sample covariance
  (OI-137; `BRIEF-20260822-oi137-finite-N-precision-bias-exposure.md:168-170`). Otherwise it is printed as "not
  applicable (block sum)". It is never applied: the simulated null is the grade.
- **Self-check (per binning):**
  - The stat-only limit: Δ ~ N(0, C_stat), independent of the re-estimated C_stat*, with C_rest ignored. Then
    T ~ (N−1)K/(N−K)·F(K, N−K) (Hotelling).
  - The empirical CDF at each law quantile must lie within z binomial standard errors of its level, or the verdict is
    "fail".
  - It is "skipped", with the reason, when N − K ≤ 0, when C_stat has fewer than K modes, or when its rank at the
    caller's rank_rel is below K.
  - It is "refused" when LL5D's rank cut refuses one of its draws, when any of its eigendecompositions fails, or when
    one of its statistics is not finite. It never raises, so it cannot stop the binning's own result.
- **What the self-check does not do.** A verdict of "fail", "skipped" or "refused" can accompany a p-value. The check
  validates only the stat-only limit of the procedure. It does not validate the caller's draw law, its match to the
  fixed and statistical blocks, or whether independent Gaussian replica resampling suits the production estimator.
  **The binding declaration must state how each verdict gates a claim**, and it may claim coverage only at the binnings
  it grades.
- **What the binding declaration must also state** (tier3-design's notes on PR #1886, 2026-12-08; none changes the
  module):
  1. *Its own clean-up of block sums before the call.* The module refuses a covariance whose negative eigenvalues are
     beyond roundoff(K), and that is the right fail-closed behaviour. Block sums built from published texts will trip
     it. On Ref. [7]'s 205 bins, the text release's component blocks and its text Total − Stat "have negative
     eigenvalues, down to −3.3e-8·λmax", which is "consistent with the rounding and has not been checked at ROOT
     precision" (`docs/orchestration/state/2d-closeout/ref7-rho-scan-20261208/DECLARATION.md:95-97`). That is about
     3.2 × 10⁵ × roundoff(205) = 1.02e-13. The declaration must therefore fix its own rule before the call. The ρ-scan
     (rev 3) is one model: it accepts a source block as PSD to working precision if λmin ≥ −τ_n·λmax, with
     τ_n = 10·n·ε, and sets the eigenvalues inside that band to 0 (same file, :79 and :111-113). The text components
     fail that test, and the scan does not clean them: it uses only the components the ROOT file holds at full
     precision (:95-98).
  2. *A fresh root per binning.* A used root is accepted and its `spawn_offset` recorded, but the declaration should
     require `spawn_offset` 0, and its driver should check it, so that the declared seed tree is the one that replays.
  3. *What C_stat is.* The bound "modes ≤ N − 1" is a consistency check only while C_stat is the N-replica sample
     covariance or a projection of it, so the declaration must say that it is. It must also print every binning whose
     self-check is skipped (fewer than K modes, or rank below K at rank_rel), because the Hotelling check does not
     cover that binning.
- **Cost model.** The B2 row priced the null draws as re-weightings of existing replicas. This module instead draws
  fresh Gaussian vectors for C_stat* and eigendecomposes each C*. Its measured cost is given below.

## Interface (tier3-design's)

```python
chi2_null(delta, C_rest, C_stat, N, *, draw, n_null, root, rank_rel, eig_ratio, self_check_n, self_check_z) -> dict
```

**Inputs:**
- `delta` (K,), `C_rest` (K, K) and `C_stat` (K, K) are float64 and already on the binning. The projection, the Ω mask
  and the volume weights stay with the caller.
- `C_rest` is one array: the sum of the fixed blocks.
- `draw(rng, m) -> (m, K)` is the null generator. It is **required**, and none is defaulted.
  - For V2-F2D's additive model it is `lambda rng, m: fd_1b_null.simulate(laws, gauss, m, rng)`.
  - It is called in chunks of `fd_1b_null.CHUNK`.
  - Its output may be any real numeric dtype (float or integer, not bool or complex) whose conversion to float64 is
    exact. It is converted; an inexact conversion (an int64 above 2⁵³, say) is refused.
- `root` is the caller's `numpy.random.SeedSequence`. The module spawns exactly 3 children, in this order:
  0 the Δ* vectors, 1 the C_stat* matrices, 2 the self-check. Do not pass a `v2_f2d_grade.stream_root`.
  - A root that has already spawned children is accepted. The record's `spawn_offset` is read from the children
    actually spawned, so it is right even when another caller spawns from the same root at the same time; then
    `SeedSequence(entropy, spawn_key=…, pool_size=…)`, `spawn(spawn_offset)`, replays the result. Three children that
    are not consecutive are refused.
  - The entropy is recorded as a copy taken on entry, so a callback cannot rewrite it.
- `n_null`, `self_check_n`, `self_check_z`, `rank_rel` and `eig_ratio` have no defaults. The binding declaration fixes
  them. V2-F2D's own cuts are 1e-12 and 1e-10.

**Return:**
- The schema is `chi2-null/1`, with these keys:
  - `T_obs`, `K`, `N`, `n_null`;
  - `rank`, `cond`, `corr_eig_ratio`, `conditioned`, `C_stat_rank`;
  - `p_emp`, `p_se`, `quantiles`, `p_convention`;
  - `hartlap`, `self_check`, `root` (entropy, spawn_key, pool_size, spawn_offset, children).
- When the binning is not conditioned, `T_obs`, `p_emp`, `p_se` and `quantiles` are None, and `reason` says why.

**Refusals:** `Chi2NullRefusal(RuntimeError)`, raised before anything is graded. The cases:
- **Arguments:**
  - an omitted argument (every argument, positional ones included, is refused by name; nothing is defaulted);
  - a non-callable `draw`;
  - a non-positive count, or a bool;
  - a cut or z that is not positive and finite.
- **The seed root:** a `root` that is not a SeedSequence.
- **Inputs:**
  - a non-float64, ragged, misshaped or non-finite input;
  - an entry above `MAX_ABS` = 1e150 in magnitude (in Δ, either block or a draw). There is no lower limit: the exact
    rescaling handles tiny values, down to subnormal ones.
  - an asymmetric covariance;
  - a covariance whose smallest eigenvalue is below −roundoff(K) times its largest absolute eigenvalue, where
    roundoff(K) = 32·√K·ε (ε is float64's machine epsilon). It is never clipped.
  - N < 2;
  - C_stat of rank above N − 1 at that same roundoff(K) tolerance (it cannot then be a sample covariance of N
    replicas).

  Neither the positive-semidefinite test nor the rank bound uses the caller's rank_rel. A loose conditioning cut
  cannot admit a negative eigenvalue or hide a real mode, and a tight one cannot count a roundoff mode.
- **The draws:**
  - a `draw` output that cannot be read as an array (ragged), is not real numeric, is not of shape (m, K), or has a
    non-finite value;
  - a non-finite T_obs or T*;
  - a χ² that LL5D's rank cut reduces below K, on the observed or a simulated matrix;
  - an eigendecomposition failure anywhere in the call (outside the self-check, which records it as "refused").

  Errors raised inside the caller's `draw` itself propagate unchanged.
- **Copies.** The inputs are copied on entry, so a callback that changes the caller's arrays cannot change the grade.

**Cost:** measured on this laptop (arm64, 1 thread, nice 19):
- about 14 ms per null draw at K = 205 and N = 2,000, so 10⁵ draws take about 23 min;
- 0.06 ms per draw at K = 16 and N = 50.

The time is the per-draw sample covariance and the eigendecomposition in `chi2_nonnull`.

## Tests and mutants

`test_chi2_null.py` → `test-chi2-null.out.txt`: 71 tests, all with known answers.
- **Laws:**
  - With C_rest = 0, T_obs is Δᵀ C_stat⁻¹ Δ itself (no factor).
  - The pure null reproduces Hotelling's law at each quantile within 5 binomial SE. At N = 20 and K = 6, its 0.95
    quantile is more than 1.5× χ²(6)'s.
  - A dominant fixed block gives χ²(K).
  - p is uniform under the null (KS over 150 experiments; Hotelling's T is pivotal, so the plug-in null is exact).
  - The p convention, including ties, and p_se.
- **Hartlap:**
  - The pure sample covariance gives the factor.
  - A block sum, even 1e-9·I, gives "not applicable".
  - N − K − 2 ≤ 0 is undefined.
  - E[S⁻¹] = (N−1)/(N−K−2)·C⁻¹ by Monte Carlo.
- **Conditioning:**
  - cond and the rank are printed.
  - The correlation-ratio rule and the rank rule each refuse alone.
  - A near-singular or rank-deficient binning gets no p.
- **Self-check:**
  - It passes, and records the law quantiles.
  - It fails against a wrong law.
  - It ignores C_rest, and it is child 2.
  - It is skipped at N ≤ K and at a rank-deficient C_stat.
  - Its observed fractions equal a replay of child 2's stream (eigh, np.cov, solve) against scipy's F law.
  - A non-finite statistic (K = 1, C_stat = 3e307) and an eigensolver failure are recorded as "refused".
- **Streams:**
  - The result is reproducible from the root.
  - The self-check cannot move the main draws.
  - draw sees child 0's vectors.
  - Draws come in CHUNK-sized pieces, and the vectors across 4 chunks are one child-0 draw.
  - A used root is accepted, and its record replays the result; the recorded entropy is a copy.
  - T_obs equals `chi2_nonnull`'s.
- **Mixed-block oracle:** comparable, non-commuting blocks, and known draw rows served across a forced chunk
  boundary. The expected T* are computed independently (eigh, np.cov, solve) from child 1's stream. The test asserts
  T_obs, an interior tail count (p exactly), the exact set of quantile keys, and every quantile.
- **More checks:**
  - the correlation ratio exactly at the cut;
  - the contract strings;
  - exactly 3 children spawned;
  - z and the self-check's observed fractions;
  - N ≤ K at equality and below;
  - a self-check refused or skipped without stopping the grade;
  - LL5D's rank refusal through the public call, on the observed matrix and on a simulated one;
  - a subnormal scalar block (1e-320) is conditioned.
- **Refusals:** every case listed above, including the reader's reproductions:
  - an indefinite C_stat;
  - a complex draw;
  - Δ of order 1e200;
  - N = 1, and N = 2 at rank 2;
  - a callback that mutates C_rest;
  - from round 2: a loose cut (0.6) with a negative eigenvalue; a loose cut (0.2) hiding a real mode at N = 2; a
    valid rank-one sample with a roundoff mode at a tight cut (5e-18), which is accepted; float32 and integer
    draws, which are accepted as their float64 values; bool and ragged draws; and the magnitude limit;
  - from round 3: roundoff-level eigenvalues of C_stat (±1e-15) giving exactly the result of the cleaned C_stat; no
    silent underflow (Δ = 1e-162 on C = 1e-320); exact scale invariance (2⁻⁵⁰⁰, 2²⁰⁰; the self-check down to
    subnormal 2⁻¹⁰⁷⁰); an eigensolver failure in the self-check's rank call and factor, and in the main path's
    conditioning, observed and simulated χ²; an inexact int64 draw; a root spawned from concurrently (the offset is
    still right) and non-consecutive children (refused);
  - from round 4 (class Round4): a real 1e-12 mode at K = 200 kept; the tolerance covering measured roundoff; the
    caller's own LinAlgError and ValueError propagating unchanged; 2⁻¹⁰⁶² and 2¹⁰²³ statistics exact; per-row χ²
    rescaling exact; the self-check at C_stat's own scale under a 2⁴⁰⁰ C_rest; a cleaned C_stat skipping the
    self-check.

**The second read** (codex-school, gpt-6.2-sol, high) ran twice, and each report is committed unread with a
DISPOSITIONS.txt beside it:
- round 1: `reads/codex-school-20261208T212915Z/`, verdict REVISE;
- round 2: `reads/codex-school-r2-20261208T214749Z/`, verdict REVISE;
- round 3: `reads/codex-school-r3-20261208T221150Z/`, verdict REVISE;
- round 4: `reads/codex-school-r4-20261208T223658Z/`, verdict REVISE. Its one finding reachable by a physics binning
  (the tolerance against LL5D's cut) and its four numerical-extreme findings are fixed.

`mutants_chi2_null.py` → `mutants-chi2-null.txt`: 72 mutants. 71 are killed, and 1 is declared equivalent: C41, the
copy on entry, which the round-3 rescaling made redundant, since every use of the caller's arrays now precedes the
first callback. C27–C34 are the round-1 reader's proposals, C35–C45 cover the round-1 fixes, C46–C61 the round-2
fixes, C62–C67 the round-3 fixes and C68–C72 the round-4 fixes. Each runs in a temp copy
at the module's own depth, with `nd-unfolding/` symlinked, after a baseline.

```
python3 -B test_chi2_null.py > test-chi2-null.out.txt
python3 -B mutants_chi2_null.py > mutants-chi2-null.txt
```
