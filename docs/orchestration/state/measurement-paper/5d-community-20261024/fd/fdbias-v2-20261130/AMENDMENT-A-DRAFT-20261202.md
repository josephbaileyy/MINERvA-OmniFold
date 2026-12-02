# FDBIAS Amendment A (DRAFT 1, 2026-12-02; for reads and then the director's binding; a plan, before any run)

**By** limitation-resolver, at the director's GO of 2026-12-02 ("local draft only"). It amends FDBIAS-DECLARATION rev 1
(`1c59e3ca…`) §2 (step 1) after the bound check (d′) returned **PERSISTS** (`o4/`, record 6ebf8cfec) and D1 returned
**A** (`d1/`, record aeaa6bc32). It also folds in ERRATA-1 and O-4's change of source. It changes no threshold of §1,
§4.2 or §5. Every number below is computed from committed records. Every script it names is bound by sha before it runs.

## 1. Why step 1 changes

- **(d′) PERSISTS.** At both held-out tunes and both readings, LL5D's nuisance-drawn mean error and F1's Poisson-only mean
  bias disagree far beyond their noise. Under F1's full noise covariance: χ² 396–610 against a null 99th percentile of
  37–40; p_boot is at its floor, 1/20,001, at all four.
- **D1 says the draws carry it.** Split exactly into draws, construction and F1 Poisson terms, the draws term dominates at
  all four (χ²(T_draw) 443–737 against χ²(T_cons) 18–86). The noise-free biases of the two lanes agree within 0.9
  percentage points per cell. The nuisance draws move LL5D's mean error 1–2 points away from its own noise-free point in
  R08, R11, R13 and R15 (D1 README, "What the record shows").
- **So rev 1's step 1 would build the wrong object.** It forms M_f from F0b's Poisson-only residuals b_k (§2.2, §2.4),
  but V2 and V3 grade against nuisance-drawn errors (LL5D's construction, §4.2). By (d′), Poisson-only residuals do not
  predict nuisance-drawn ones at the same truth. A term built from them would be graded on a different random variable
  from the one it was built on.

## 2. The change: build M_f from nuisance-drawn residuals at the 11 build truths

**Build set and families: unchanged** (§2.1, O-6). The 11 members are:
- GENIE: nominal, A7_mnvtune, W2, A7_genie_mec, A7_genie_cv;
- NuWro: W1, W3, A7_nuwro, closure_nuwro;
- GiBUU: stage0c_gibuu, A7_gibuu.

Weights, the P-truth exclusion and the sensitivities S-6, S-Q, S-P are as rev 1.

**The residual (replaces §2.2's source, keeps its convention).** For build truth k, run LL5D's nature-drawn toys at
truth k, exactly as LL5D runs them at G18 and AR23:
- `fd_1b_toys.draw_for_seed`, then one S1 unfold per toy (LL5D-DECLARATION §3.2, §3.6);
- N toys per reading, both readings;
- seeds disjoint from LL5D's and V3's ranges, checked by a control.

Then:
- **b_k** = mean over truth k's N toys of the relative error, in F0's convention (estimate over truth − 1). This is the
  same quantity as LL5D's mean(E)/X_T, with ERRATA-1's b̄ = mean(E).
- **N_k** = (sample covariance of those N relative errors) / N, full 16 × 16. This replaces §2.4's Poisson table.

Two consequences:
- **closure_nuwro is no longer noise-free.** Under nuisance draws it has N_k > 0 like every other member. Its "one
  member" weight is unchanged.
- **The prior-shift identity of §2.2 still holds.** b_k is still estimate over truth with Tune v1's prior, so its
  second moment still holds σ_kσ_kᵀ, and replacing V_prior by Σ_f M_f still does not count the prior shift twice.

**Everything after the residual is unchanged:** M_f^raw, the PSD clip, the clipped-fraction gate, C_bias = Σ_f M_f,
C_new = C_rep − V_prior + C_bias, and the printed shares, overlaps and sensitivities (§2.2, §2.3).

**New sensitivity S-POIS:** rev 1's Poisson-only b_k and N_k from the committed F0b table (§3). It is printed beside
the primary, never adopted, and it shows directly how much the change of residual moves C_bias.

## 3. O-4's change of source, recorded

Rev 1 §2.4 planned an extraction connect for F0's per-experiment table. O-4 found both tables already committed and
byte-equal to the retention pins:
- `ben-b-20261124/selection-20261124/record/selection/fd_f0b_experiments.npz` (`7384c651…`);
- `…/fd_f1_experiments.npz` (`997c7dae…`).

The connect is dropped. Under this amendment the F0b table feeds only S-POIS. Its rows for the build truths have not
been read by this lane: O-4 read only F1's held-out rows, and D1 read F1's closure row.

## 4. ERRATA-1, folded in

§1(b)'s "b̄ = mean(E) − X_T" reads **"b̄ = mean(E)"**, as ERRATA-1 states and the bound step-0 code implements
(`step0/fdbias_step0.py:97`). The same definition is used for b_k in §2 here.

## 5. Steps, each by sha to the director first

- **A0, the truth adapter (local; it decides feasibility).** LL5D defines a truth as a ratio applied to the nominal MC
  (`s5n_pseudo.truth_weight("ratio_nd", …)`; LL5D-DECLARATION §3.1). F0's build truths take four forms
  (FD-F0-DECLARATION §4, its truth table):
  - row 1 reweights: W1, W2, W3, nominal;
  - row 2: Stage 0c GiBUU;
  - row 3: the noise-free closure;
  - row 4: A7 generator samples.

  A0 checks, from committed inputs only, that each of the 11 has a truth-ratio form that `fd_1b_toys.truth_ratio` accepts,
  and that its noise-free point reproduces F0b's truth integrals X_k (relative tolerance fixed in A0's package). A
  truth with no ratio form is reported, not approximated. If any fails, the amendment returns to the director: either a
  smaller build set, which changes §2.1, or a per-truth adapter, which needs its own price.
- **A1, the toy driver (local code).** It is LL5D's toy path with a truth list, a seed map and an output capture, and
  nothing else changed:
  - `fd_1b_toys`, `ll5d_b` imported unchanged;
  - a harness with an expected value per case;
  - mutants, each killed by its own target;
  - controls:
    - at G18 and AR23 the driver reproduces LL5D's committed captures bit for bit for the first k toys (k fixed in the package);
    - the seeds are disjoint from LL5D's and V3's;
    - r_T > 0 on every row.
- **A2, the GPU repro test (NERSC; m3246_g; Joseph 2026-11-29 and 2026-11-30).** It runs a fixed set of toys at one build
  truth on CPU and on GPU and compares the unfolds. The pass rule, fixed before the run, is max relative difference per
  cell ≤ a tolerance set from LL5D's seed-45 bitwise check and the known thread-count sensitivity of ill-conditioned
  eigensolves (shifts of about 1e-8; its record is cited in A2's package). GPU is used for A3 only if A2 passes; otherwise A3 runs on CPU at the price below.
  LL5D's large-sample gate stays on CPU in any case (LL5D §9).
- **A3, the toys (NERSC).** 11 truths × 2N toys, in whole blocks of 20, with output committed before any number is read.
- **A4, step 1 (local).** It runs rev 1's estimator on A3's b_k and N_k, plus S-POIS and the other sensitivities, and the
  first V3-CAL on C_new (§4.2, unchanged rules).

## 6. Price (from LL5D's measured charges, §4.3: 0.031298 node-h per item)

Toys only; no rebuilt blocks are needed, since the build truths are not graded against their own C_T.

| N per reading | items per truth (2N) | node-h per truth | 11 truths |
|---:|---:|---:|---:|
| 300 (primary) | 600 | 18.779 | **206.57** |
| 100 (fallback) | 200 | 6.260 | **68.86** |

- **Plus the pilot** (LL5D's: about 0.4 expected, 1.0 reserved) and A2's repro test (a few node-h, priced in its
  package).
- **If the build truths' own C_T blocks are later wanted** (227 unfolds per truth, LL5D §4), each truth adds 7.105
  node-h, or 78.2 for all 11. They are not part of this amendment.
- **GPU:** not priced until A2 measures a per-toy cost.
- **The fallback rule, fixed now:** N = 100 is used only if the director rules that 206.57 CPU node-h (or A2's GPU price)
  cannot be bought before the arXiv window. The record then states N, and §5's adoption rule is unchanged. With N = 100,
  N_k is 3 times larger, and the clipped-fraction gate (§2.2, 0.20) may bind sooner. That is reported, not tuned.

## 7. Ordering (for the director)

- **EAVAIL139 first.** Rev 1 §0 lets steps 0–2 use today's 135 MeV products. But A3 is a 69–207 node-h spend, and O-1
  (a rebuild on 139.57 at adoption) would repeat it. I propose that A3 runs on 139.57 inputs, after EAVAIL139's code
  lands, so it is spent once. A0–A2 can proceed now.
- **V3-early is independent.** Its draws stay sealed under V3E and need C_new only at its step 5. Nothing here waits on it.

## 8. Reads

- **Grok** (adversarial, design) before 2026-12-05, while Joseph's Grok quota lasts, from a directory of copied inputs
  only, with stderr checked for "sandbox could not be applied".
- **codex-school** as the second model family (the director's ruling).

The prompt asks for:
- whether nuisance-drawn build residuals are the right object, given (d′) and D1;
- the A0 feasibility test;
- the S-POIS bracket;
- the fallback's effect on the clip gate;
- the EAVAIL139 ordering.

**CANNOT AUTHORIZE:** any run, a bias term, a change to the reported covariance, or note wording.
