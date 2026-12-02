# FDBIAS Amendment A (DRAFT 2, 2026-12-02; for confirming reads and then the director's binding; a plan, before any run)

**By** limitation-resolver, at the director's GO of 2026-12-02 ("local draft only"). It amends FDBIAS-DECLARATION rev 1
(`1c59e3ca…`) in three places: §2 (step 1), §4.2's bias definition, and §5's adoption inputs. It follows the bound
check (d′), which returned **PERSISTS** (`o4/`, record 6ebf8cfec), and D1, which returned **A** (`d1/`, record
aeaa6bc32). It changes no threshold of §1, §4.2 or §5. Every number below is computed from committed records. Every
script it names is bound by sha before it runs.

**Draft 2 answers draft 1's two reads** (`reads/amendA-1/`): Grok 4.7 high and codex-school gpt-6.2-sol high. Both
returned READY AFTER FIXES. §12 maps each of their findings to the section that answers it.

## 1. Why step 1 changes, and what D1 does and does not license

- **(d′) PERSISTS.** At both held-out tunes and both readings, LL5D's nuisance-drawn mean error and F1's mean bias
  disagree far beyond their noise.
  - The (d′) statistic used F1's truth integrals and the **sum** of the two lanes' mean covariances, with F1's full
    contribution.
  - χ² was 396–610, against a null 99th percentile of 37–40.
  - p_boot was at its floor, 1/20,001, at all four evaluations.
- **D1 selects A.** In D1's exact three-term split, carried by LL5D's truth X_T, the draws term is the largest at all
  four evaluations: χ²(T_draw) is 443–737, against χ²(T_cons) 18–86.
  - The three terms are correlated, so this compares magnitudes; it is not a test.
  - T_draw includes LL5D's own Poisson component.
  - D1 also records a separate effect of F1's Poisson mean at G18.
- **What the draws move** (D1's `rel` field): LL5D's mean error moves away from its own noise-free point by:
  - R13: 1.9–2.0 percentage points;
  - R15 at G18: 1.2;
  - R11: 0.9–1.0;
  - R08: 0.5 (AR23) and 0.9 (G18).
- **What this licenses:** changing the draw law of the build residuals, so the term is built on the same kind of
  random variable that V3 grades (LL5D's nuisance-drawn error, §4.2). It does not show that the build term
  generalizes. That is still V3's test.
- **V2 stays as declared.**
  - Its F1 arm grades F1's Poisson-only biases, a different construction. It remains a labelled, non-gating diagnostic.
  - Its LL5D arm's scatter reading stays circular (REGRADE-VF §5).
  - Its bias reading is descriptive, because those two tunes informed this amendment.
- **What is replaced is not one construction.** F0b's legacy residuals (FD-F0-DECLARATION §4 and its control 2) are:
  - rows 1–2: Poisson pseudo-seed unfolds;
  - row 3: one deterministic closure (b = r, N = 0);
  - row 4: expectation-mode generator samples (B = 16, no nuisance draw).

## 2. The build residual (binds the estimand)

**The build set and families are unchanged** (§2.1, O-6). There are 11 members:
- GENIE: nominal, A7_mnvtune, W2, A7_genie_mec, A7_genie_cv;
- NuWro: W1, W3, A7_nuwro, closure_nuwro;
- GiBUU: stage0c_gibuu, A7_gibuu.

**The toys.** At each build truth k, LL5D's nature-drawn toys run with LL5D's composition:
- each toy is drawn by `fd_1b_toys.draw_for_seed`;
- each nature has its own clipped truth T_t (LL5D §3.4);
- there is one S1 unfold per toy and reading (LL5D §3.5);
- the error is taken after LL5D's lateral surrogate and normalization draw (LL5D §3.5). The lateral surrogate needs
  truth k's central unfold x̂_T, which is one unfold per truth.

There are N natures per truth, each unfolded in both readings, with seeds shared across the readings as in LL5D §3.6.

**Omitted by design:** LL5D's 227 rebuilt blocks, its receipt and its large-sample gate. The build truths are
not graded against their own C_T, so "exactly as LL5D" does not apply to these parts. LL5D's clipcheck is kept (§7 A3).

**The estimand** (one definition, D1's):
- e_{t,g} = U x̂_{t,g} − U T_t, the stored LL5D error, for toy t and reading g;
- **r_{t,g} = e_{t,g} / X_{T,k}**, with X_{T,k} = U T_k the truth's noise-free central integrals, a fixed denominator;
- **b_{k,g} = mean_t r_{t,g}**;
- **N_{k,g} = cov_t(r_{t,g}) / N**, the sample covariance at **ddof = 1**, so that E[b bᵀ − N] = μμᵀ.

The fixed denominator avoids the per-toy ratio's tail at small truths (Grok M6). It is exactly D1's b_L = mean(E)/X_T.

**One adoption candidate.**
- C_bias is built from the reading **all**, the published form.
- C_new(g) = C_rep(g) − V_prior + C_bias. Both readings grade it at V3 (§4.2, unchanged).
- The minus2-built term, S-M2, is a printed sensitivity on §5's prohibition list. No reading gets its own fitted
  candidate.

**closure_nuwro** is now LL5D's estimator at the closure ratio, with N_k > 0 and equal member weight. F0's original
signal-only closure (row 3, `pvl-unfold/1`) stays as a **deterministic control** (C-CLOSE, §7). Its residual vector
never substitutes for the toy member.

**Everything after the residual is rev 1's:**
- M_f^raw = (1/n_f) Σ_k (b_k b_kᵀ − N_k);
- the per-family PSD clip and the clipped-fraction gate (0.20);
- C_bias = Σ_f M_f;
- the replacement C_rep − V_prior + C_bias;
- the printed member shares and overlaps.

**The degenerate cases are bound now:**
- If tr(C_bias) = 0, there is no term: step 1 stops and nothing is adopted.
- If a member-share denominator tr M_f^raw is ≤ 0, the share prints "undefined", and that family's shares are not used
  to judge dominance.

## 3. What replacement does and does not guarantee (replaces §2.2's "already contains the prior shift")

- **On one fixed pseudo-dataset** unfolded with Tune v1's prior, 1 + b = (1 + ρ)/(1 + σ) is exact (§2.2).
- **Under nuisance draws the identity holds per toy, not on average.**
  - The averaged residual equals (1 + ρ̄)/(1 + σ̄) − 1 only to first order.
  - The outer product of the mean differs from the mean of the per-draw outer products. So b_k b_kᵀ carries the mean
    prior shift squared and its cross terms, which can cancel.
  - It does not carry the variance of draw-dependent prior shifts, and it does not equal the data-derived s_j s_jᵀ.
- **The accounting statement this amendment makes, and no more:** removing V_prior avoids adding the old prior term
  alongside an end-to-end mean-error moment that already includes the mean prior shift. It does **not** guarantee that
  C_new covers span(s_j).
- **New printed diagnostic, S-SPAN (non-gating):** for each j, the variance of C_new and of C_rep along s_j in the
  C_rep⁻¹ metric, and their ratio.
  - It is printed beside rev 1's cos θ_j and overlap fractions.
  - A ratio below 0.80 is flagged in the record.
  - V3 remains the test.
- **C-SIGN** (rev 1 §6) is restated as the per-toy identity, on 10 toys at one truth, to 1e-12.

## 4. The common mode (new printed split, S-COMMON)

If the draws add a common shift o to all 11 build residuals, each family's M_f carries o oᵀ, and C_bias carries about
three copies. D1 saw the same cells move at both GENIE tunes.

**S-COMMON is pre-registered:**
- ô is the equal-family-weight mean of the 11 b_k.
- C_bias^common = Σ_f M_f(b_k − ô) + PSD(ô ôᵀ − N_ô), so o is counted once.
- It is printed beside the primary, with tr and the 16 per-cell widths of both.
- It is on §5's prohibition list, so it never substitutes for the primary after V3.

The primary keeps rev 1's sum convention.

## 5. §5's inputs and the prohibition list (rebinds)

- **§5's condition** "N_k is the full ensemble covariance (§2.4)" now reads **"N_k is this amendment's §2 N_{k,all}"**.
  §2.4's F0b-table covariance is no longer a legal primary input.
- **The prohibition list gains S-POIS, S-M2 and S-COMMON**, beside R-add, S-mean, S-6, S-Q, S-P, S-N and S-CLIP. No
  sensitivity substitutes for the primary, and none is adopted after V3 is seen.
- **S-POIS** is the **legacy comparator**: rev 1's residuals from the committed F0b table, each row with its own legacy
  estimator.
  - Estimators: rows 1–2, mean and cov/B; row 3, b = r and N = 0; row 4, mean and cov/16, of rank at most 15.
  - It is not a bracket, and it mixes three constructions.
  - It is computed **only after** the primary C_bias is frozen and committed. A4's code opens the F0b build rows
    through a separate, later entry point (C-ALLOW, §7).
  - If A3 runs on 139.57 inputs, S-POIS (135 MeV) is labelled cross-version.
- **S-N is restated:** N_k = D_k^{1/2} ρ_e D_k^{1/2}, with D_k the toy diagonals and ρ_e the correlation of C_e
  (`with-vf/block/vf_block.npz`). It stays on the list.
- **S-6, S-Q and S-P** need truths A3 does not run: q3 and the six P-truths.
  - They are bound as **legacy diagnostics on the F0b table**, with their scope stated.
  - They are computed together with S-POIS, after the primary is frozen.
  - Running them on the nuisance scale would need 7 more truths, priced in §8 only as an option.

## 6. ERRATA, folded in

- **ERRATA-1:** §1(b) reads "b̄ = mean(E)".
- **ERRATA-2 (new):** §4.2's gating bias, "b̂ = mean(E) − X_T", reads **"b̂ = mean(E)"**. The capture's E already holds
  error vectors, as ERRATA-1 explains. V3's bias statistic uses mean(E), in relative form where §4.2 is relative.
- **O-4's change of source:** the extraction connect is dropped. The committed tables (`7384c651…`, `997c7dae…`) feed
  only S-POIS and the legacy diagnostics.
- **Record precision:**
  - O-4 read only F1's held-out rows.
  - D1 read F1's closure rows at both tunes and pinned the whole F1 table.
  - No build-truth row of either table has been read by this lane. C-ALLOW (§7) makes that hold in A4's code.

## 7. Steps and controls (each by sha to the director first; NERSC steps under a cov2d ack)

**A0, the truth adapter, decides feasibility and reads truth arrays only.** The committed tables hold only relative
residuals, with no absolute integrals (FD-F0 ruling 6), so A0 cannot be purely local. It has two parts.

**A0-L (local):** a schema check of each pinned ratio artifact against `fd_1b_toys.truth_ratio`'s loader:
- the W1–W3 ratio pins;
- nominal: r = 1, a defined file;
- Stage 0c (`c001dce8`);
- the closure (`38e47eb6`, `13bb1eae`);
- the five A7 hypothesis files under `ratios/null{sJ,sF}/`.

For each truth it reports accepted or rejected, with the reason. No residual is opened.

**A0-N (NERSC, read-only, truth arrays only):** a key allow-list reads only `xtrue_flat` and the truth-side arrays of
each truth's F0 product. It never reads `xsec_flat` or any `r_*`; a harness case covers each. For each truth it checks:
- a pinned truth/adapter manifest, with bank and coordinates matching LL5D's;
- finite, strictly positive ratios on every required reco-passing signal row;
- support and normalization;
- agreement of the adapted truth with F0's truth at **fine-bin resolution** (all 65,856 bins of `xtrue_flat`) and on
  the 16 cells. The relative tolerance is 1e-9 per bin where both values are above 1e-12 of the maximum; elsewhere the
  zeros must match exactly.
- the no-draw path (every Poisson at its mean) reproduces the central truth;
- one paired nature draw passes through the denominator, flux, clipping and lateral-surrogate paths and ends with
  finite, positive reporting truths.

If F0's 16 split products give different central truths, the product named in F0's control 2 is authoritative.

**The failure rule** is bound now and applied before any build residual exists:
- A failing truth is reported, never approximated.
- **If any family loses every member, the amendment stops**, because that V_prior row would have nothing to replace it.
- If a family loses some members:
  - the survivors take equal shares (rev 1's within-family rule) and the loss is recorded;
  - **the director rules before A3** on whether the reduced family still stands for its V_prior row;
  - surviving reweights do not automatically stand in for a generator-prior row.
- A per-truth adapter is a separately priced package.

**A1, the toy driver (local code).** It reuses LL5D's toy path, importing `fd_1b_toys` and `ll5d_b` unchanged, and adds
a truth list, the seed ledger (§9) and an output capture. Its controls:
- **C-REPLAY:** at THREADS = 1 (LL5D §9's pin), the driver reproduces LL5D's committed G18 and AR23 captures bit for bit
  for the first 20 toys: toy truth, error, reading and seed.
- C-NODRAW: no-draw equality.
- Paired band removal between the readings.
- The denominator identities.
- Finite, positive reporting truths.
- Clipping order.
- LL5D's U·T ≤ 0 STOP, per toy and reading.
- Exact inventory.
- Covariance rank.
- **C-CLOSE:** F0's deterministic closure reproduces its committed residual.
- **C-ALLOW:** the primary path cannot open F0b's build rows.
- C-BLIND on this amendment's bound sha.

The harness gives every case an expected value, and each mutant must be killed by its own target case.

**A2, the GPU repro test (m3246_g).**
- **The pass rule, bound now as numbers:**
  - (i) per unfold, on all 16 reported integrals in both readings:
    |x_GPU − x_CPU| ≤ 1e-6 · |x_CPU| + 1e-12 · max_c|x_CPU|;
  - (ii) the clip masks and finite-value masks agree exactly;
  - (iii) per truth and reading, the impact on the mean: |b_GPU − b_CPU|_c ≤ 1e-3 · √(N_k)_cc in every cell.
- **The cases:** 20 paired toys at each of three truths, one per available truth form (nominal, Stage 0c and one A7
  truth, as A0 allows), on the production environment and the 139.57 inputs.
- **All cases must pass.**
- Seed-42/45 agreement tests estimator-seed sensitivity on CPU, not CPU against GPU, so it is not used here.
- If A2 fails, A3 runs on CPU only if the CPU balance covers §8's price. Otherwise the term stays pending.

**A3, the toys (NERSC):**
- 11 truths × N natures, both readings;
- per truth, also the central unfold, one estimator-seed check and 2 clipmeans (LL5D's clipcheck), with the clip offsets
  reported, not gated;
- run in whole blocks of 20 natures, on the seeds of §9;
- output committed before any number is read;
- retries rerun the same seeds under a frozen rule.

**A4, step 1 (local):**
1. Rev 1's estimator on b_{k,all}, N_{k,all}: the primary.
2. S-M2, S-COMMON, S-SPAN and S-CLIP.
3. Freeze and commit.
4. Only then S-POIS and the legacy S-6, S-Q and S-P, through C-ALLOW's second entry point.
5. Then the first V3-CAL (§4.2, unchanged rules), on 139.57.
6. A **seed-resampling stability print:** the clipped fraction and the 16 widths over 20 bootstrap resamples of each
   truth's toys. It is printed only, and never used to choose anything.

## 8. Price, and the account

The rate is LL5D's measured 0.031298 node-h per item (§4.3). Items per truth are 2N toys plus 4: the central unfold,
the seed check and 2 clipmeans.

| N per reading | items per truth | node-h per truth | 11 truths | CPU (m3246) | GPU (m3246_g) |
|---:|---:|---:|---:|---:|---|
| 300 (primary) | 604 | 18.904 | 6,644 items | **207.94 node-h** | 6,644 × A2's measured GPU cost per item |
| 100 (fallback) | 204 | 6.385 | 2,244 items | **70.23 node-h** | 2,244 × A2's GPU cost per item |

- **The A3 pilot:** 3 items per truth (one paired toy and the central unfold), so 33 items and **1.03 node-h** on CPU,
  or the GPU equivalent.
- **A0-N and A2** are priced in their own packages. A0-N is a login or DTN read. A2 is 120 paired toys plus the CPU arm.
- **Not included:** LL5D's large-sample gate at 11 truths (10.68 node-h each, 117.48 in total). It is not inherited, by
  design (§2).
- **The 7 extra truths** for nuisance-scale S-6, S-Q and S-P, if ever wanted: 7 × 18.904 = 132.33 node-h at N = 300.
- **The account: A3 runs on m3246_g.**
  - The last m3246 CPU balance read was about 141.6 node-h, below 207.94.
  - The m3246_g balance was about 23,032 at the last read.
  - The GPU run is gated on A2 (Joseph, 2026-11-29 and 2026-11-30: GPU and Delta with a repro test).
  - Both balances are re-read by the bound balance package before A3's binding.
  - A3's GPU price is filled in from A2's record before that binding.
- **The fallback, bound now:**
  - N = 100 is used only on the director's ruling;
  - only if V3 (two families at 300 draws, about 77 node-h) is still fundable;
  - with N fixed in A3's binding, before any residual exists.

  If neither the build nor V3 fits, the term stays pending.

## 9. Seeds (bound now)

- **LL5D's occupied ranges:**
  - G18: 4,751,000–4,759,999;
  - AR23: 4,761,000–4,769,999;
  - 4,770,100–4,770,600.
- **Amendment A:**
  - truth k (k = 1…11, in §2's order) uses 4,800,000 + 1,000·k + t, for t = 0…N−1, with the same seed in both readings;
  - the pilot uses 4,812,000–4,812,099;
  - A2 uses 4,813,000–4,813,999.
- **Reserved now for V3/V3c:** 4,820,000–4,829,999.
- A3's package carries the exact seed manifest, and a control checks it for collisions with every range above. LL5D's
  salts and streams stay as `fd_1b_toys` defines them.

## 10. Ordering: the 139.57 transition and the release from STOP (bound)

**The 139.57 transition:**
- A3 runs **only on 139.57 inputs**, after EAVAIL139's code lands. Its package pins the 139.57 products, adapters, cell
  map and covariance inputs by sha.
- A0-N's truth checks and A2 are **repeated on those production inputs** before A3's binding, or a bound check shows
  their equivalence to the 135 MeV runs. A0-L and A1 may proceed now.
- This makes A3 one spend, on the release V3 uses.
- O-1's 207.9 node-h is a separate job, the F0b/A7 rebuild. Under this amendment the adopted term needs that rebuild
  only if S-POIS is to be same-version, and it is not priced here.
- In the record, V2's existing 135 MeV LL5D captures and S-POIS are labelled legacy-convention descriptive readouts.
  They are never pooled with 139.57 results.

**Release from STOP.** (d′) PERSISTS stopped step 1. Only the director's **written release** restarts it, and the
release must cite all three of:
- (a) this amendment's bound sha;
- (b) step 0's recorded GO under its D50 STOP rule: record d473df563, Σβ > 0 and D50 bias-dominated at all four
  evaluations;
- (c) A0's pass under §7's failure rule.

No A3 binding precedes that release.

**V3-early is independent.** Its draws stay sealed under V3E, and it needs C_new only at its own step 5.

## 11. Reads

- Draft 2 gets a short confirming read by both families before 2026-12-05:
  - Grok, sandboxed, from copied inputs, with stderr checked;
  - codex-school.

  Each confirms that every finding in §12 is answered.
- A0-N, A1, A2 and A3 each get their own code read before binding.

**CANNOT AUTHORIZE:** any run, a bias term, a change to the reported covariance, or note wording.

## 12. Draft 1's findings, and where draft 2 answers them

| finding | where |
|---|---|
| codex B1 / Grok B1: the estimand, the readings, and §4.2's second subtraction | §2, §6 (ERRATA-2) |
| codex M3 / Grok B2: the prior-shift claim | §3 |
| Grok B3: S-POIS and §5's N_k | §5 |
| codex B6: sensitivities need inputs; S-N | §5 |
| codex B7 / Grok B4 / Grok M7: A0 not executable locally; fine-bin check; no-draw and paired paths | §7 A0 |
| Grok M8: what stays a legal primary after A0 failures | §7 failure rule |
| codex B8 / Grok M9: price scope (central unfold, seed check, clipmeans, gate) and the 11-truth pilot | §2, §7 A3, §8 |
| codex B10 / Grok M12: the 139.57 transition and the release from STOP | §10 |
| codex M2 / Grok M1: D1's inference; V2's status | §1 |
| codex M4 / Grok M2, M3: ddof, the clip, zero denominators, stability | §2, §7 A4 |
| Grok M4: the common mode | §4 |
| codex M5 / Grok M5: the closure as a deterministic control | §2, §7 C-CLOSE |
| Grok M6: the per-toy ratio's tail | §2 (fixed denominator) |
| codex M9 / Grok M10, M11: N fixed before residuals; seeds; THREADS = 1; the U·T ≤ 0 STOP | §8, §9, §7 A1 |
| codex M11: blinding of build rows; the GPU tolerance as numbers | §5 C-ALLOW, §7 A1, A2 |
| Grok M13: "Poisson-only" | §1 |
| codex m12 / Grok m1, m2, m3: record precision; S-N | §1, §5, §6 |
