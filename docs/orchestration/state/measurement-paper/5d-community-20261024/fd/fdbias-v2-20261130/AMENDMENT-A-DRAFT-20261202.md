# FDBIAS Amendment A (DRAFT 4, 2026-12-02; for the round-4 confirming read, then the director's binding; a plan, before any run)

**By** limitation-resolver, at the director's GO of 2026-12-02 ("local draft only"). It amends FDBIAS-DECLARATION rev 1
(`1c59e3ca…`) in three places: §2 (step 1), §4.2's bias definition and grading units, and §5's adoption inputs.
- It follows the bound check (d′), which returned **PERSISTS** (`o4/`, record 6ebf8cfec).
- It follows D1, which returned **A** (`d1/`, record aeaa6bc32).
- It changes no threshold of §1, §4.2 or §5.
- Numbers quoted from records are computed from committed records. The tolerances in §7 are **prospective choices made
  here**, each stated with its reason.
- Every script named here is bound by sha before it runs.

**Reads.** Each draft had one read by each family: Grok 4.7 high and codex-school gpt-6.2-sol high.
- Draft 1: `reads/amendA-1/`.
- Draft 2: `reads/amendA-2/`.
- Draft 3: `reads/amendA-3/`.

All six returned READY AFTER FIXES. §12 maps every finding to its answer. Draft 4 is the last draft under the
director's four-round cap.

## 1. Why step 1 changes, and what D1 does and does not license

- **(d′) PERSISTS.** At both held-out tunes and both readings, LL5D's nuisance-drawn mean error and F1's mean bias
  disagree far beyond their noise.
  - The statistic used F1's truth integrals and the **sum** of the two lanes' mean covariances, including F1's full
    contribution.
  - χ² was 396–610, against a null 99th percentile of 37–40.
  - p_boot was at its floor, 1/20,001, at all four evaluations.
- **D1 selects A.** In D1's exact three-term split, carried by LL5D's truth X_T, the draws term is the largest at all
  four evaluations: χ²(T_draw) 443–737 against χ²(T_cons) 18–86.
  - The terms are correlated, so this is a comparison of magnitudes, not a test.
  - T_draw includes LL5D's own Poisson component.
  - D1 also records a separate effect of F1's Poisson mean at G18.
  - D1 read the held-out F1 table's closure rows at both tunes and the Poisson rows (mean r_F1), and pinned the whole
    F1 table. O-4 read only the held-out rows.
- **What the draws move** (D1's `rel` field), as the shift of LL5D's mean error from its own noise-free point:

  | cell | shift (percentage points) |
  |---|---|
  | R13 | 1.9–2.0 |
  | R15 (G18) | 1.2 |
  | R11 | 0.9–1.0 |
  | R08 | 0.5 (AR23), 0.9 (G18) |

- **What this licenses:** changing the draw law of the build residuals, so the term is built on the kind of random
  variable that V3 grades (LL5D's nuisance-drawn error, §4.2). It does not show that the build term generalizes. That
  is still V3's test.
- **V2 stays as declared.**
  - Its F1 arm grades F1's Poisson-only biases, a different construction. It is a labelled, non-gating diagnostic.
  - Its LL5D arm's scatter reading stays circular (REGRADE-VF §5).
  - Its bias reading is descriptive, because those two tunes informed this amendment.
- **What is replaced is not one construction.** F0b's legacy residuals are (FD-F0-DECLARATION §4, control 2):
  - rows 1–2: Poisson pseudo-seed unfolds;
  - row 3: one deterministic closure (b = r, N = 0);
  - row 4: expectation-mode generator samples (B = 16, seeds 970000–970015, no nuisance draw).

## 2. The build residual and its map to V3's units (binds)

**The build set and families are unchanged** (§2.1, O-6). The 11 members:
- GENIE: nominal, A7_mnvtune, W2, A7_genie_mec, A7_genie_cv;
- NuWro: W1, W3, A7_nuwro, closure_nuwro;
- GiBUU: stage0c_gibuu, A7_gibuu.

**The toys** follow LL5D's composition at each build truth k:
- each toy is drawn by `fd_1b_toys.draw_for_seed`, with one S1 unfold per toy and reading (LL5D §3.2–§3.5);
- each nature and reading has its own clipped truth **T_{t,g}**. The readings differ in composition: minus2 drops
  GEANT_Neutron and GEANT_Proton, and detector contributions enter `wt`, so T_{t,g} is indexed by reading (LL5D §3.2,
  §3.4);
- the error is taken after LL5D's lateral surrogate and normalization draw (LL5D §3.5);
- the lateral surrogate uses truth k's central unfold x̂_T;
- there are N natures per truth, each unfolded in both readings, with seeds shared across the readings (LL5D §3.6).

Of LL5D's 227 per-truth unfolds (LL5D §4), the central unfold and the seed-45 check are kept. The other 225, the
rebuilt blocks, are omitted, as is LL5D's large-sample gate: the build truths are not graded against their own C_T.
LL5D's receipt (run as A3's pre-bulk prepass), its composite-weight STOP and LL5D's clipcheck are kept as gates (§7 A3).

**The estimand** (one definition, D1's):
- e_{t,g} = U x̂_{t,g} − U T_{t,g}, the stored LL5D error;
- **r_{t,g} = e_{t,g} / X_{T,k}**, with X_{T,k} = U T_k the noise-free central integrals of truth k. The divisor is
  fixed, the same in both readings, and must be finite and positive in all 16 cells (A0);
- **b_{k,g} = mean_t r_{t,g}**;
- **N_{k,g} = cov_t(r_{t,g}) / N**, sample covariance at **ddof = 1**, so that E[b bᵀ − N] = μμᵀ.

**One adoption candidate.**
- C_bias is built from the reading **all**, in the build's relative units, which are relative to each truth's own X_T.
- The minus2-built term is S-M2, a printed sensitivity on §5's prohibition list.

**The map to V3's units (binds the §4.2 gate).** §4.2's statistics are computed in LL5D's absolute units, on the
capture's E.
- **C_bias(T) = diag(X_T) · C_bias · diag(X_T)**, with X_T = U T, the V3 truth's noise-free central integrals.
  - This is the congruence for a residual defined as r = e/X_T, so it carries the build's relative moment to T's
    absolute error units.
  - That the pooled, clipped relative moment transfers to another truth's X_T is the **transfer assumption** the term
    makes. V3 tests it; this amendment does not claim it.
- **The baseline C_rep(T, g)** is the matrix step 0 and rev 1 use: REGRADE-VF rule (i) at T and reading g (rev 1 §1),
  computed by REGRADE-VF's pinned code.
  - Its V_prior part is C_model_abs(T) = diag(x̂_T) C_model diag(x̂_T), in LL5D's own scaling (LL5D §4).
  - **C_new(T, g) = C_rep(T, g) − C_model_abs(T) + C_bias(T)** removes exactly the matrix rule (i) put in.
  - The two absolute terms use different scaling vectors (x̂_T and X_T) because they describe different quantities.
    S-SPAN and the per-cell print of (x̂_T/X_T)² show where that matters (up to about 20% in R11, from D1's noise-free
    points).
- **The gating statistics, exactly as rev 1 §4.2:**
  - b̂ = mean(E), absolute (ERRATA-2);
  - Ŝ = cov(E)/300, at ddof 1;
  - **G1** uses b̂ᵀ (C_bias(T) + Ŝ)⁻¹ b̂;
  - **z_c** uses b̂_c / √(C_bias(T) + Ŝ)_cc;
  - **β̂** uses C_new(T, g);
  - G3–G7, the projections and the width rules use C_new(T, g), with C_rep(T, g) paired.
- V3-CAL is rev 1 §4.2's, unchanged. The simulation law is b ~ N(0, C_bias(T)) shared by the 300 draws, plus LL5D's
  scatter vectors from `fd_1b_null.null_contents` at T (the reading's bands' centred discrete laws plus one Gaussian for
  stat and normalization), with C_model_abs's per-draw Gaussian removed. The grading matrix is C_new(T, g), via LL5D's
  readout code unchanged. The simulated scatter is NOT forced to equal C_rep(T, g) − C_model_abs(T). The only
  calibration control is rev 1's C-CAL, which checks LL5D's own law (its k_J under LL5D's independent-draw null).
- **Both readings grade this one C_bias(T),** and adoption needs both to pass (rev 1 §5).
  - The minus2 toys drop two bands, so an all-built term may be wider or narrower than minus2's errors and can move
    minus2's statistics either way.
  - S-M2 stays off the primary.

**closure_nuwro** is LL5D's estimator at the closure ratio of `L-5D-PV_e_closure_nuwro.npz` (`fff9030e…`), with
N_k > 0 and equal member weight. A0-L resolves, by file name in `pv-ladder/prep-SHA256SUMS`, which of `38e47eb6` and
`13bb1eae` is that product's ratio, and records it. F0's signal-only
closure row stays a control, C-CLOSE. C-CLOSE runs only after the primary freeze (§7 A4). Its residual never substitutes
for the toy member.

**Everything after the residual is rev 1's:**
- M_f^raw = (1/n_f) Σ_k (b_k b_kᵀ − N_k);
- the per-family PSD clip and the clipped-fraction gate (0.20);
- C_bias = Σ_f M_f;
- the printed shares and overlaps.

**Degenerate cases, bound now:**
- tr(C_bias) = 0 means there is no term: step 1 stops and nothing is adopted;
- if a member-share denominator tr M_f^raw ≤ 1e-12 · tr(C_rep/(f fᵀ)) (the reported relative covariance, reading all,
  in the same relative units as M_f), the share prints "undefined" and is not used to judge dominance.

## 3. What replacement does and does not guarantee (replaces §2.2's "already contains the prior shift")

- **The exact per-toy identity, with the fixed divisor.** Write X̂(·; π) for the estimate **after** LL5D's lateral
  surrogate and normalization draw (the same operand that enters e, LL5D §3.5). Then, cell by cell,
  r_{t,g} = (U T_{t,g} / X_{T,k}) · [(1 + ρ_{t,g}) / (1 + σ_{t,g}) − 1], with:
  - σ_{t,g} = X̂(d_{t,g}; π_k) / X̂(d_{t,g}; π_0) − 1;
  - ρ_{t,g} = X̂(d_{t,g}; π_k) / U T_{t,g} − 1.
- **Averaging is exact; the approximation comes later.** The mean of the displayed expression is exactly b_{k,g}. The
  first-order step is the further collapse to ρ̄ − σ̄. The outer product of the mean also differs from the mean of the
  per-draw outer products. To first order the mean prior contribution is −mean_t[(U T_{t,g}/X_{T,k}) σ_{t,g}]. So
  b_k b_kᵀ carries that term squared and its cross terms, which can cancel. It does not carry the variance of
  draw-dependent prior shifts, and it is not the data-derived s_j s_jᵀ.
- **The accounting statement this amendment makes, and no more:** removing V_prior avoids adding the old prior term
  beside an end-to-end mean-error moment that already includes the mean prior shift. It does **not** guarantee that
  C_new covers span(s_j).
- **R-add** (rev 1 §2.3) is re-described: it can overlap the mean prior term. A double count would need a correspondence
  between that term and the data-derived s_j, which this amendment does not establish. R-add stays a bracket only.
- **S-SPAN (printed, non-gating):** for each j, the variance of C_new and of C_rep along s_j in the C_rep⁻¹ metric, and
  their ratio. A ratio below 0.80 is flagged.
- **C-SIGN, restated (runs in A4, after A3):**
  - **The truth:** the first non-GENIE truth that A0 passes, in the order W1, W3, A7_nuwro, stage0c_gibuu, A7_gibuu,
    closure_nuwro.
  - **The toys:** its first 10 A3 natures, in both readings. Their π_0 estimates already exist, so only the π_k
    unfolds are added: 20 items, 0.626 node-h. Each π_k unfold carries the same draw's lateral surrogate and
    normalization.
  - **The check:** the identity above holds per toy and cell to 1e-12 relative, and the left side equals the stored
    r_{t,g}.
  - **When it is INVALID:** if 1 + σ ≤ 0, or any operand is non-finite, C-SIGN is INVALID and reported.
  - **If no non-GENIE truth passes A0,** a family is empty and the amendment has already stopped (§7).
  - C-SIGN's unfolds feed no estimate.

## 4. The common mode (printed split, S-COMMON)

D1 saw the same cells move at both GENIE tunes. If the draws add a shift o common to all 11 build residuals, each
family's M_f carries o oᵀ, and the primary's sum carries about three copies, by design (rev 1's sum convention).
S-COMMON shows how much that matters.

**S-COMMON:**
- **Weights:** w_k = 1/(3 n_f) for member k of family f, so each family carries weight 1/3.
  - ô = Σ_k w_k b_k;
  - N_ô = Σ_k w_k² N_k.
- **Centred members:** c_k = b_k − ô, with N_{c_k} = N_k + N_ô − 2 w_k N_k.
- **The split term:** M_f^c = PSD((1/n_f) Σ_{k∈f} (c_k c_kᵀ − N_{c_k})) and C_bias^common = Σ_f M_f^c + PSD(ô ôᵀ − N_ô).
- **What it measures:** sensitivity to centring. ô also holds generator and construction effects common to the
  families, not only a draw shift.
- **How it is reported:** printed beside the primary with tr and the 16 widths of both. It is on §5's prohibition list.

## 5. §5's inputs and the prohibition list (rebinds)

- **§5's condition** "N_k is the full ensemble covariance (§2.4)" now reads **"N_k is this amendment's §2 N_{k,all}"**.
- **The prohibition list gains S-POIS, S-M2 and S-COMMON**, beside R-add, S-mean, S-6, S-Q, S-P, S-N and S-CLIP. No
  sensitivity substitutes for the primary, and none is adopted after V3 is seen.
- **S-POIS** is the **legacy comparator**: rev 1's residuals from the committed F0b table, each row with its own legacy
  estimator.
  - rows 1–2: mean and cov/B at ddof 1;
  - row 3: b = r, N = 0;
  - row 4: mean and cov/16 at ddof 1, rank at most 15.

  It is not a bracket, and it mixes three constructions. It is computed only after the primary C_bias is frozen and
  committed, through C-ALLOW's second entry point (§7). Against 139.57 toys it is labelled cross-version.
- **S-N:** N_k = D_k^{1/2} ρ_e D_k^{1/2}, with **D_k = diag(N_{k,all})** (the mean's variance, matching rev 1's
  noise_sigma² role). **ρ_e is the correlation matrix of C_e^infl** in `with-vf/block/vf_block.npz`, as rev 1 §1 pins it.
- **S-6, S-Q and S-P** need q3 and the six P-truths, which A3 does not run. They are bound as **legacy diagnostics on
  the F0b table**, computed with S-POIS after the freeze. Running them on the nuisance scale is priced in §8 as an option.

## 6. ERRATA, folded in

- **ERRATA-1:** §1(b) reads "b̄ = mean(E)".
- **ERRATA-2 (new):** §4.2's gating bias "b̂ = mean(E) − X_T" reads **"b̂ = mean(E)"**, in LL5D's absolute units. §2's
  map supplies C_bias(T) in the same units. The capture's E already holds error vectors (ERRATA-1's reason).
- **O-4's change of source:** the extraction connect is dropped. The committed tables (`7384c651…`, `997c7dae…`) feed
  only S-POIS and the legacy diagnostics.
- **Build rows:** no build-truth row of either table has been read by this lane. C-ALLOW makes that hold in A4's code.

## 7. Steps and controls (each by sha to the director first; NERSC steps under a cov2d ack)

**What may run before the director's written release (§10):** only A0-L, A0-N (truth arrays only), A1's code and its
C-REPLAY on LL5D's held-out G18/AR23 captures, which this lane has already read. A2 reads build-truth toys, so it comes
after the release, as do the pilot, A3 and A4.

**A0, the truth adapter (decides feasibility).** The committed tables hold relative residuals only (FD-F0 ruling 6).

*A0-L (local).* A schema check of each pinned ratio artifact against `fd_1b_toys.truth_ratio`'s loader:
- W1–W3;
- nominal (r = 1, a defined file);
- Stage 0c (`c001dce8`);
- the closure (`38e47eb6`, `13bb1eae`);
- the five A7 hypothesis files under `state/s5p/ratios/null{sJ,sF}/`.

It reports accepted or rejected, with the reason, and opens no residual.

*A0-N (NERSC, read-only, truth arrays only).* A key allow-list reads only `xtrue_flat` and the truth-side arrays. It
never reads `xsec_flat` or any `r_*`, and the harness has a case for each.
- **The products per truth** (FD-F0 §1, its inventory):
  - row 1 (inventory `267c6c7c…`): nominal 40, and W1, W2 and W3 20 each;
  - row 2: Stage 0c 20 (`e7148c9d…`);
  - row 3: `closure_nuwro` is the single product `L-5D-PV_e_closure_nuwro.npz` (`fff9030e…`). The tune_v1 file is the
    closure **floor**, not a member;
  - row 4: 16 split products per A7 truth (seeds 970000–970015).
- **The reference per truth:**
  - the product with the lowest seed or index in F0's manifest order, named in A0-N's package;
  - **every** other product of that truth must agree with it under the comparison rule. **If any does not, that truth
    FAILS**, and A0-N makes no choice among them;
  - the closure has one product, and it is its own reference.
- **The comparison rule** (anchored to the reference; a = the array under test), per bin i of the 65,856:
  - |a_i − ref_i| ≤ 1e-9 · |ref_i| + 1e-15 · max_i |ref_i|, with the maximum taken over the reference's `xtrue_flat`;
  - this applies to every bin, small and zero bins included;
  - **masks:** the support masks (ref_i > 1e-15 · max) are **exactly equal**;
  - **normalization:** |Σa − Σref| ≤ 1e-9 · Σref;
  - the same rule applies to the 16 integrals, and X_{T,k} must be finite and positive in all 16 cells.
- **Row alignment,** checked independently: the adapter's per-row truth-weight vector is recomputed from the ratio file
  and the bank's row identifiers. The sha256 of the ordered row-identifier list must equal the bank's pinned list, and
  the two weight vectors must agree to 1e-12 relative. A same-seed replay on misaligned rows cannot pass this.
- **Why these tolerances (prospective):** 1e-9 relative is far below the smallest physics shift in play (D1's 0.5
  percentage points, 5e-3) and above the reduction noise of double precision summed over 65,856 bins. The 1e-15 floor
  makes zero and near-zero bins comparable.
- **Ratio coverage:** finite, strictly positive ratios on every required reco-passing **and** truth-passing row.
- **No-draw path:** with every Poisson at its mean, the path reproduces the central truth under the comparison rule.
- **One paired draw** (seed 4,814,000), truth side only, before the release:
  - the denominator and flux weight are checked against an independent recomputation with LL5D's own functions on the
    same seed, to 1e-12 relative;
  - the clip mask must be **exactly** equal;
  - the reporting truths must be finite and positive.

  The lateral surrogate needs an unfold, so before the release it is checked only on the G18 fixture, against LL5D's
  committed capture. The build truths' lateral path is checked in A3's pilot, after the release.
- **139.57 references:**
  - the production A0-N run compares against the same-convention 139.57 products pinned in A3's package;
  - where no same-convention 139.57 product exists, a bound mapping from the legacy F0 product is required;
  - otherwise that truth fails.

*The failure rule* (bound now, applied before any build residual exists):
- a failing truth is reported, never approximated;
- **if a family loses every member, the amendment stops**;
- if a family loses some members:
  - the survivors take equal shares;
  - the loss is recorded;
  - **the director rules before A3** on whether the reduced family still stands for its V_prior row;
  - surviving reweights do not stand in for a generator-prior row automatically;
- a per-truth adapter is a separately priced package;
- the inventory and price (§8) scale to the truths retained.

**A1, the toy driver (local code).** LL5D's toy path, with `fd_1b_toys` and `ll5d_b` imported unchanged. It adds a
truth list, the seed ledger (§9) and a capture.

Its controls:
- **C-REPLAY:** at THREADS = 1 (LL5D §9), it reproduces LL5D's committed G18 and AR23 captures bit for bit for the first
  20 toys (toy truth, error, reading and seed);
- C-NODRAW;
- paired band removal between readings;
- denominator identities;
- finite, positive reporting truths;
- clipping order;
- LL5D's U·T ≤ 0 STOP per toy and reading;
- exact inventory;
- covariance rank;
- **C-ALLOW:** the primary path cannot open F0b's build rows; the second entry point opens only after the freeze commit
  exists;
- C-BLIND on this amendment's bound sha.

Its harness gives every case an expected value, and every mutant must be killed by its own target case.

**A2, the GPU repro test (m3246_g), after the release.**
- **The CPU reference** is the production environment at THREADS = 1.
- **The cases:**
  - one truth per available truth form among the A0 passes (row 1, row 2, row 4), choosing within a form the truth with
    the smallest minimum reporting-cell X_T;
  - if a form is absent, the next-smallest truth from any form;
  - 20 paired natures each, seeds 4,813,000 onward, plus each truth's central unfold;
  - so 60 paired natures, which is 120 toy unfolds plus 3 central unfolds = **123 per backend, 246 in all**, on the
    139.57 inputs.
- **The pass rule (prospective numbers), every case:**
  - (i) per unfold, on the 16 integrals in both readings and on each truth's central unfold:
    |x_GPU − x_CPU| ≤ 1e-6 · |x_CPU| + 1e-12 · max_c |x_CPU|;
  - (ii) the clip and finite-value masks are equal;
  - (iii) the mean: |b_GPU − b_CPU|_c ≤ 1e-3 · √(S_CPU/20)_cc, with S_CPU the CPU arm's own 20-toy sample covariance
    at ddof 1;
  - (iv) the covariance: ‖S_GPU − S_CPU‖_F ≤ 1e-3 · ‖S_CPU‖_F;
  - (v) the moment, as a matrix: ‖B_GPU − B_CPU‖_F ≤ 1e-3 · max(‖B_CPU‖_F, tr(S_CPU)/20), with B = b bᵀ − S/20 for the
    20 toys. The floor tr(S_CPU)/20 keeps the rule defined when B_CPU is near 0. Each sealed ratio is reported against
    that same denominator.
- **Why these numbers:** 1e-6 relative is about 5,000 times below D1's smallest shift. The 1e-3 rules keep a
  backend difference under a thousandth of the statistical error it would hide in.
- Seed-42/45 agreement is an estimator-seed check on CPU, not CPU against GPU, so it is not used.
- **Sealing:** A2 prints only pass/fail and, per rule, the maximum ratio of a difference to its tolerance. The
  residual values are written to a sealed file, not printed and not read, until A3's N is bound.
- If A2 fails, A3 can run on CPU, at THREADS = 1, only if the CPU balance covers §8's price. Otherwise the term stays
  pending.

**A3, the toys (NERSC), after the release.**
- **The pre-bulk prepass**, on a compute node (the per-row composites need about 270 GiB, LL5D §5.1):
  - LL5D's receipt is run in float64, in compose's order, over **every declared nature of both readings** at the bound
    N and seeds, with no unfolds;
  - it applies the denominator controls (D1)–(D3), N1 and the T ≤ 0 STOP, and records §3.4's counts, masses and
    clipped fractions;
  - it supplies clipcheck's mean of |λ⁻| over the declared draws and its truth side, τ_c.
  - **Price:** LL5D's receipt allowance per truth, 1,333.9 s one-off plus 2 × (N/20) blocks at 99.23 s (LL5D §9). That
    is 4,310.8 s = 1.197 node-h per truth at N = 300 (13.17 for 11 truths), or 0.646 (7.11) at N = 100.
- **The pilot** follows:
  - 3 items per truth: one paired toy and the central unfold;
  - each truth's 2 clipmean unfolds, which are counted once, in §8's 2N + 4;
  - the build truths' lateral-path check.

  Pilot residuals are sealed like A2's.
- **Gates before the bulk, inherited from LL5D:**
  - **clipcheck** (LL5D §5.3): |o_c| ≥ 0.667 in any cell, in either reading, gives LL5D's verdict `TO_JOSEPH`. A3 stops
    and the case goes to Joseph through the director before any bulk. Here o_c
    is scaled by LL5D's own pre-bulk proxy, S1's reported σ at the data (`fd_1b_score.reported_matrix`, LL5D §5.3).
    A3 does not rebuild C_T, so there is no final recomputation with C_T, and the record says the proxy is final here.
  - **the composite-weight STOP** (LL5D §5.1's N1: any per-row composite above 10 × the largest single-universe
    magnitude on that row), with §5.1's T ≤ 0 STOP, on the composites of A3's declared draws.
- **The bulk:**
  - 11 truths × N natures, both readings, plus the per-truth seed-45 check;
  - run in whole blocks of 20, on §9's seeds;
  - output committed before any number is read;
  - retries rerun the same seeds under a frozen rule, capped at 5% of items.

**A4, step 1 (local), after the release:**
1. The primary: rev 1's estimator on b_{k,all} and N_{k,all}.
2. S-M2, S-COMMON, S-SPAN and S-CLIP.
3. **Freeze and commit.**
4. Only then, through C-ALLOW's second entry point:
   - S-POIS, and the legacy S-6, S-Q and S-P;
   - C-CLOSE: from FD-F0's pinned closure and floor products (`fff9030e…`, `eb3e2188…`), the closure's 16-cell bias
     reproduces `cmodel_5d.json`'s recorded value to 1e-12 (F0 control 5). The floor's max |bias| equals the recorded
     `closure_floor_max_abs` = 3.2179640496732276e-05 to 1e-12 (F0 control 6).
   - C-SIGN (§3).
5. The first V3-CAL (§4.2, unchanged rules) on 139.57 inputs, for G18 and AR23, pinned in A4's package.
6. A seed-resampling print: the clipped fraction and the 16 widths over 20 bootstrap resamples of each truth's toys.
   It is printed only and chooses nothing.
7. **C-EINFL:** from REGRADE-VF's record, A4's package cites whether C_e^infl was fitted to centred draws, with the
   mean removed.
   - If it was, the term and C_e^infl do not overlap in the mean.
   - If C_e^infl absorbs a mean-error part, the package reports it to the director before any adoption reading.

**F-CLIP, a pre-spend forecast** (local, before A3's binding, descriptive only):
- From LL5D's committed G18 and AR23 captures, already read by this lane, it computes the ratio tr(N)/(b·b) per tune
  and reading at N = 300 and N = 100. Here b and N are the capture's mean error and its covariance/N, in relative form.
- That ratio is the proxy for how much of b bᵀ − N is negative off b. It shows the director whether §5's 0.20 clip gate
  is likely to bind before 207 node-h are spent.
- It changes no threshold.

## 8. Price, and the account

LL5D's measured rate is 0.031298 node-h per item (§4.3). Items per truth are 2N toys plus 4: the central unfold, the
seed-45 check, and 2 clipmeans.

| N per reading | items per truth | node-h per truth | 11 truths | CPU (m3246) | GPU (m3246_g) |
|---:|---:|---:|---:|---:|---|
| 300 (primary) | 604 | 18.904 | 6,644 items | **207.94 node-h** | 6,644 × A2's measured GPU cost per item |
| 100 (fallback) | 204 | 6.385 | 2,244 items | **70.23 node-h** | 2,244 × A2's GPU cost per item |

- **Pre-bulk prepass:** 13.17 node-h at N = 300, or 7.11 at N = 100, on a compute node (CPU; §7 A3).
- **Pilot:** 33 items, 1.03 node-h (or the GPU equivalent). The clipmeans are already in 2N + 4.
- **C-SIGN:** 20 items, 0.63 node-h.
- **A2:** 246 unfolds across both backends, priced in its package.
- **Reserved cap at A3's binding:** the expected cost × 1.25, plus retries capped at 5% of items.
- **A0-N and A2 are priced in their own packages.**
- **Not included:**
  - LL5D's large-sample gate at 11 truths, 117.48 node-h, omitted by design;
  - the 7 extra truths for nuisance-scale S-6, S-Q and S-P, 132.33 node-h at N = 300, an option only.
- **The account: A3 runs on m3246_g**, gated on A2. Joseph approved GPU and Delta use with a repro test on 2026-11-29,
  as FDBIAS records, and the director reports a further ruling on 2026-11-30.
  - The director last reported the m3246 CPU balance at about 141.6 node-h, below 207.94.
  - CPU also cannot carry the fallback plus V3: 70.23 + 77 = 147.23 node-h.
  - The director last reported the m3246_g balance at about 23,032.
  - Neither balance figure is in these records. Both are re-read by the bound balance package (`balance-20261202/`)
    before A3's binding, and A3's GPU price is filled in from A2's record.
- **The fallback, bound now:** N = 100 only for funding, only on the director's ruling, only if V3 (two families at 300
  draws, about 77 node-h) is still fundable, and fixed in A3's binding before any residual is read. If neither the build
  nor V3 fits, the term stays pending.

## 9. Seeds (bound now)

**LL5D's occupied integers:**
- G18: 4,751,000–4,759,999;
- AR23: 4,761,000–4,769,999;
- 4,770,100–4,770,600;
- the calibration replicates that LL5D §3.6 starts "from 4,770,500" and "from 4,770,600", to the extent recorded in
  LL5D's committed calibration receipts.

**Amendment A:**

| purpose | seeds |
|---|---|
| truth k (k = 1…11, §2's order) | 4,800,000 + 1,000·k + t, for t = 0…N−1; the same seed in both readings |
| pilot | 4,812,000–4,812,099 |
| A2 | 4,813,000–4,813,999 |
| A0-N paired draw | 4,814,000–4,814,099 |
| V3-CAL stream seeds | 4,815,000 + i, where i indexes each (T, reading, C) evaluation in A4's package. Each stream seed s drives rev 1's ≥ 20,000 simulated ensembles through `default_rng([s, j])`, j = 0, 1, … |

C-SIGN uses A3's own seeds (§3), so it has no range of its own.

**Reserved now for V3:** 4,900,000–4,999,999, in 20,000-integer family blocks.
- The first block, 4,900,000–4,919,999, is V3-early's G18_02b (Amendment V3E).
- Each block holds a family's 300 declared draws and its gate sample. The gate sample is shared by the two readings,
  as in LL5D §3.6, and is at most 9,000.

**V3c** reuses COVFIX's samples and their seeds after COVFIX's blind read (rev 1 §4.1). Fresh integers from the V3 range
are assigned only to any additional V3c streams.

A3's package carries the exact manifest, with stream IDs and truth slots. A control checks it against every range
above and against the full seed lists in LL5D's committed calibration receipts, read before A3's binding. LL5D's salts
and streams are unchanged.

## 10. Ordering: the 139.57 transition and the release from STOP (bound)

**The 139.57 transition:**
- A3 runs **only on 139.57 inputs**, after EAVAIL139's code lands. Its package pins the 139.57 products, adapters, cell
  map and covariance inputs by sha.
- **A0-N and A2 are repeated on the production inputs** before A3's binding, for the exact set of truths retained.
- So A3 is one spend, on the release V3 uses.
- O-1's 207.9 node-h is the separate F0b/A7 rebuild. Under this amendment it is needed only for a same-version S-POIS,
  and it is not priced here.
- V2's 135 MeV LL5D captures and S-POIS are labelled as legacy-convention descriptive readouts, never pooled with
  139.57 results.

**The release from STOP.** Step 1 was stopped by (d′) PERSISTS. It is released only by the director's **written
release**, citing:
- (a) this amendment's bound sha;
- (b) step 0's recorded GO under its D50 STOP rule: record d473df563, Σβ > 0, and D50 bias-dominated at all four
  evaluations;
- (c) the **production** A0-N pass (139.57) for the exact retained set, under §7's failure rule.

Before that release only §7's pre-release steps run. No A2, pilot, A3 or A4 runs.

**V3-early** is Amendment V3E's G18_02b family (bound `c2d4e9b0`, on main). Its draws stay sealed. C_new and V3-CAL
are frozen before its reading.

## 11. Reads

- Draft 4 gets round 4, the last confirming read under the director's cap, from both families before 2026-12-05.
- If a blocker survives round 4, the term stays pending and the director rules.
- A0-N, A1, A2 and A3 each get their own code read before binding.

**CANNOT AUTHORIZE:** any run, a bias term, a change to the reported covariance, or note wording.

## 12. Findings and where draft 3 answers them

**Draft 1** (`reads/amendA-1/`; codex finding numbers, Grok B/M):

| finding | where |
|---|---|
| codex 1 / Grok B1: estimand, readings, §4.2's second subtraction | §2, §6 |
| codex 3 / Grok B2: prior-shift claim | §3 |
| Grok B3: S-POIS, §5's N_k | §5 |
| codex 6: sensitivities need inputs; S-N | §5 |
| codex 7 / Grok B4, M7: A0 executable; fine bins; no-draw and paired paths | §7 A0 |
| Grok M8: legal primary after A0 failures | §7 failure rule |
| codex 8 / Grok M9: price scope, pilot | §2, §7 A3, §8 |
| codex 10 / Grok M12: 139.57, STOP release | §10 |
| codex 2 / Grok M1: D1's inference, V2 | §1 |
| codex 4 / Grok M2, M3: ddof, clip, zero denominators, stability, pre-spend clip check | §2, §7 A4, F-CLIP |
| Grok M4: common mode | §4 |
| codex 5 (MINOR) / Grok M5: closure as a control | §2, §7 A4 C-CLOSE |
| Grok M6: per-toy ratio tail | §2 |
| codex 9 / Grok M10, M11: N fixed first; seeds; THREADS; U·T ≤ 0 | §7, §8, §9 |
| codex 11: blinding; GPU numbers | §7 |
| Grok M13: "Poisson-only" | §1 |
| codex 12 / Grok m1–m3 | §1, §5, §6 |

**Draft 2** (`reads/amendA-2/`):

| finding | where |
|---|---|
| codex B / Grok A: the V3 grading map and divisor; reading-indexed toy truth | §2 (map), §6 |
| codex B: the scaled prior-shift identity and C-SIGN's operands; R-add | §3 |
| codex B / Grok B: A0's authoritative product; 139.57 references; acceptance rule | §7 A0-N |
| Grok C: tolerance at small and zero bins; paired-draw agreement; support and normalization numbers | §7 A0-N |
| codex M / Grok D: S-COMMON's weights and corrections; S-N's exact operands | §4, §5 |
| codex M / Grok E: A2's CPU reference, the N_k in rule (iii), central, covariance and moment checks, count, case choice, prospective numbers | §7 A2 |
| codex M / Grok F: build-row exposure before the release (A2, C-CLOSE) | §7 (pre-release list; C-CLOSE after freeze; A2 sealed) |
| Grok G / codex M: clipcheck STOP and its σ proxy; the composite-weight STOP | §7 A3 |
| codex M / Grok H: seed ledger (A0, calibration, V3/V3c), LL5D calibration extent | §9 |
| codex M: pilot and retry cap; inventory after A0; CPU fallback + V3 > balance; balance provenance | §8 |
| codex M / Grok J: D1's reads; production A0 in the release; 139.57 V3-CAL inputs; C_e^infl check | §1, §7 A4, §10 |
| Grok I: S-N's D_k; ddof in S-POIS | §5 |
| Grok J: "227 omitted"; the V3E reference | §2, §10 |

**Draft 3** (`reads/amendA-3/`):

| finding | where |
|---|---|
| codex B: G1 and z_c use C_bias(T) + Ŝ; the exact C_rep(T, g) baseline; V3-CAL's matching null; minus2 can move either way | §2 (map) |
| codex B / Grok M: C-SIGN on the post-surrogate estimates; zero divisor; fallback order; π_k unfolds only; the averaging statement; R-add | §3 |
| codex B / Grok B: rows 1–3 have many products; per-truth reference and agree-or-fail; closure_nuwro's file; exact masks; row alignment; lateral check on a fixture before the release | §2, §7 A0-N |
| codex B: the full pre-bulk prepass over every declared nature, priced; TO_JOSEPH through the director | §7 A3, §8 |
| Grok M: X_T against x̂_T scaling; the transfer assumption | §2 (map) |
| codex M / Grok m: A2 rule (v) as a matrix with a floor; ddof; central unfolds counted; CPU fallback at THREADS = 1 | §7 A2, §8 |
| codex M / Grok m: V3-CAL stream IDs; V3c reuses COVFIX's seeds; V3-early's block; the gate sample is shared; LL5D's calibration lists read | §9 |
| codex m / Grok m: the share cutoff's units; C-CLOSE's pinned products and exact control-6 value | §2, §7 A4 |
| Grok m: the pilot's clipmeans counted once; the prepass priced | §7 A3, §8 |
