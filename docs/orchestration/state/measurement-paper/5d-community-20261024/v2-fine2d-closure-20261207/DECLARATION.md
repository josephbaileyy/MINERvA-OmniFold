# DECLARATION V2-F2D: closure and coverage of the five-observable result projected onto the fine muon grid (DRAFT, 2026-12-07)

**By** the five-observable lane (tier3-design), on the director's word under item 4 of
[`DECISION-20261207-joseph-fine-grid-replica-release-scope.md`](../../../DECISION-20261207-joseph-fine-grid-replica-release-scope.md).
For a second-family read, then the director's binding.

**Status.** This is the first version-2 study. Joseph asked how long it would take and is willing to start. He may
still stop it.

**MEASURES:** nothing.
- No NERSC contact was made for this draft.
- Nothing was staged.
- No pseudo-experiment file was opened or summarized.
- None of the 296 release files in the repository was opened. No projected value was computed.
- The only arrays computed were the cell map's (§2.2, from `h2_definition.json`) and the role table (§3, from the
  release manifest's text).

**CANNOT AUTHORIZE:**
- any connect, staging or run: each needs its own package, the director's binding and a GO (§7);
- any sentence in the note, the paper or the deposit README, including a sentence saying such a test is under way
  (the decision's "What this does not do");
- the wording "passes closure" or "validated" for any result;
- a change to the reported 16-cell covariance, the estimator or any reported number.

**CITABLE FOR:**
- what will be tested, on which files, by which statistics and rules, all fixed before any number is read;
- the rank statement of §4.3;
- the searches of §9.

**NOT CITABLE FOR:**
- any closure or coverage result at any binning: none exists;
- any statement that the fine-binned projection has an uncertainty.

## 0. Summary

- **What is tested.** The five-observable result is summed over its three hadronic observables into the cells of
  its own fine muon grid: 14 bins of pT by 16 bins of p∥, 224 cells. The test asks two questions at that binning:
  - **closure:** does the unfolding return the true cross section, on average, in each muon cell?
  - **coverage:** does the reported one-standard-deviation band contain the truth as often as it should, cell by
    cell?
- **Which cells.** Only cells that pass the analysis's support rule are tested (§2). The rule is computed from the
  simulation alone, before any pseudo-experiment file is opened.
- **Which pseudo-experiments.**
  - At **calibration truths** (the analysis's own generators and reweightings): 220 F0 pseudo-experiments, for
    closure only.
  - At the two **held-out truths** (GENIE v3 tunes G18 and AR23): the 1,200 LL5D toys, for closure and coverage.
  - 8,323 of the 8,545 F0 files enter no test. Their nuisance draws move the pseudo-data while the saved truth stays
    fixed, so their mean is not the estimator's bias (§3.2).
- **The rank question.** The covariance that can be built from the release files has rank at most 201 at any
  binning. Rebuilt at a held-out truth, it has rank at most 195. **No joint coverage statistic of either covariance
  is defined at this binning** (§4.3). What is tested instead: per-cell coverage (§4.4), and a joint closure
  statistic that uses the toys' own covariance (§4.2).
- **Outcomes.** Each test family ends PASS, FAIL or INCONCLUSIVE by rules fixed here (§4.6). A FAIL is reported as a
  FAIL.
- **Cost.** One staging connect for about 2.1 GB from tape. No compute-node hours. About an hour of laptop time to
  grade. My estimate is 3 to 4.5 million tokens for the whole study (§8).

## 1. Terms

| term | meaning here |
|---|---|
| fine grid | the 65,856-bin grid on which every unfold was saved: pT 14 × p∥ 16 × E_avail 7 × q3 7 × W 6 bins (`nd-unfolding/s5p_stage1_inspect.py:37-43`) |
| muon cell | one (pT, p∥) bin of the fine grid. There are 224 |
| Ω | the reported domain of the 16-cell result: the 63,168 fine bins that the cell map assigns to a cell (`nd-unfolding/s1_assemble.py:103-115`) |
| projection | a muon cell's value: the sum, over the fine bins of that muon cell inside Ω, of each bin's content `x_f × vol_f` |
| pseudo-experiment (PE), toy | an unfold of pseudo-data drawn from a known truth. Its file holds the unfolded result (`xsec_flat`) and the truth (`xtrue_flat`), both on the fine grid |
| calibration truth | a truth built from the analysis's own simulation or from the generators that define its model spread |
| held-out truth | G18_10a_02_11b or AR23_20i_00_000, two GENIE v3 tunes held out of the analysis (`FD-1B-DECLARATION.md:38-39`) |
| C_T | the covariance rebuilt at a held-out truth T by the reported recipe (LL5D's construction, `LL5D-DECLARATION.md:282-303`) |
| reported band | at a muon cell, the square root of the diagonal entry of the reported covariance built by the release recipe (§4.5) |
| family | one set of tests that ends in one verdict (§4.6) |

## 2. The binning

### 2.1 The muon cells and the published grid

- The muon cells are the fine grid's pT and p∥ bins, unchanged.
  - pT edges (GeV): 0, 0.07, 0.15, 0.25, 0.33, 0.4, 0.47, 0.55, 0.7, 0.85, 1.0, 1.25, 1.5, 2.5, 4.5.
  - p∥ edges (GeV): 1.5, 2.0, 2.5, 3.0, 3.5, 4.0, 4.5, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 15.0, 20.0, 40.0, 60.0.
- **Three pT edges differ from MINERvA's published two-dimensional grid**
  (`docs/orchestration/state/ibu-chi2-20261123/edges/README.md:1-10`):
  - 0.07 GeV here, 0.075 GeV published;
  - 0.33 GeV here, 0.325 GeV published;
  - 0.47 GeV here, 0.475 GeV published.
- The p∥ edges are the same.
- So the six pT bins on either side of those three edges (96 muon cells) are not the published bins. This test says
  nothing about the published bins.
- No muon cell is merged, split or re-edged.

### 2.2 The projection is restricted to Ω

- The 16-cell result is defined on Ω only. Four of the 32 coarse boxes are unreported
  (`nd-unfolding/pv-ladder/readouts/h2_definition.json`, key `unreported_boxes`: boxes 2, 6, 10 and 14).
- Together they are the fine bins with pT < 0.7 GeV, q3 ≥ 2.0 GeV and W < 1.8 GeV: 2,688 fine bins.
- So each of the 128 muon cells with pT < 0.7 GeV loses 21 of its 294 fine bins (7 E_avail × 1 q3 × 3 W). No muon
  cell lies wholly outside Ω.
  - Computed from `h2_definition.json` (sha256 `b6790761…`) with `s1_assemble.fine_map`'s construction; the map's
    sha256 matched `930326a3…`.
- **The projection sums only the fine bins inside Ω.** It is the reported result summed over its hadronic
  observables. It is not a muon-only cross section over the whole hadronic phase space.
- A comparison of this projection with the 2D result would differ by that corner. No such comparison is part of
  this test.

### 2.3 The support rule, and where the support numbers come from

- **The rule** is the one every reported partition passed: a cell is kept only if its expected reconstructed signal
  and its truth-selected weight, at the data POT, are both at least 1000 (`nd-unfolding/s5p_stage1_inspect.py:49`,
  applied at `:269-276`).
- The rule was applied to cells, never to single fine bins. Here it is applied to the 224 muon cells, each restricted
  to Ω as in §2.2.
- **No per-muon-cell support numbers exist in the records** (§9, search 3).
  - V-HALF-R declared a (pT, p∥) candidate on fine cells (candidate C6), but only its w_truth precondition ran
    (`docs/orchestration/state/2d-closeout/valid-region-20261107/v-half-r/code/receipts/wtruth-20261111/README.md`).
    That receipt is not citable for any binning.
  - The printed 2D result uses 205 bins of this grid (`docs/analysis-note/sec3_strategy.tex:180`). That selection is
    the 2D analysis's own and is not used here.
- **Where they will come from.** The two sums are computed per muon cell from the 5D simulation file
  `of_inputs_5d.npz`:
  - sha256 `07fccc1abc7204bc29349b4ba96850986fe91e909e83fc54e8d1a6b3922a649f`, 1,548,438,020 B;
  - on tape in the `shared_inputs` group of `mnv-at-risk-20261111`, tar-verified
    (`fd/retention-20261110/hpss-20261111/README.md:65`, `:76`);
  - read with `s5p_stage1_inspect.mc_properties` unchanged, with a cell map that sends each fine bin inside Ω to its
    muon cell and every other fine bin to −1.
- **A reproduction control comes first.** The same code with the coarse-box map must reproduce `expected_reco_signal`
  and `truth_selected` for all 32 boxes in the committed `docs/orchestration/state/s5p/stage1/stage1_inspect.json`
  (inputs `07fccc1a…`, `2addac8f…`), to a relative 1e-9. Otherwise STOP.
- **Cells that fail the rule** are excluded from every statistic. They are listed by (pT bin, p∥ bin) with their two
  sums. They are not merged with neighbours, because a merge would change the binning under test.
- **The tested set is fixed before any pseudo-experiment file is opened.** The support receipt (the list of K tested
  cells and the 224 pairs of sums) is committed first. K is not known now.

## 3. The inputs

Every input is a row of the release manifest,
[`release-finegrid-20261207/RELEASE-MANIFEST.tsv`](../release-finegrid-20261207/RELEASE-MANIFEST.tsv), except the
simulation file of §2.3.
- [`INPUTS.tsv`](INPUTS.tsv) gives each of the 10,580 manifest rows its role, with its manifest line, file name,
  sha256, bytes, location and verification.
- [`make_inputs.py`](make_inputs.py) writes it from the manifest's text alone, and stops unless the role counts below
  hold. `python3 -I make_inputs.py --check` re-derives it.
- Every staged file is hashed against its manifest sha256 when it is staged, and again when the tool opens it.

### 3.1 The roles

| role | files | bytes | what they are | which test |
|---|---:|---:|---|---|
| CAL-CLOSURE | 220 | 40,489,025 | F0 rows 1, 2 and 4: s5e nominal (40), W1, W2, W3 and q3 (20 each); Stage 0c GiBUU (20); A7 `f4` at five truths (16 each) | per-cell closure at calibration truths (§4.1) |
| CAL-DESCRIPTIVE | 2 | 376,987 | F0 row 3: the noise-free NuWro closure and its Tune v1 floor | printed only (§4.7) |
| HELDOUT-TOY | 1,200 | 421,937,891 | LL5D toys: 300 per reading per held-out tune | closure (§4.1, §4.2) and coverage (§4.4) at held-out truths |
| HELDOUT-NULL | 454 | 76,233,291 | LL5D null roles: the 227 unfolds per tune that rebuild C_T | C_T at the muon cells (§4.4) |
| BAND | 254 | 24,624,773 | central (1), C_stat (50), universes (175), laterals (10), C_resp species unfolds (8), C_PL,5D period CVs and truths (6), the four C_model unfolds (4) | the reported band (§4.5), and C_model and the carried laterals inside C_T |
| NOT-USED | 8,450 | 1,552,984,302 | A7 calibration (7,176) and power (1,147); LL5D extras (8); C_seed (80); C_resp cross-talk, zero shift and built matrix (4); C_PL,5D ALL and period bootstrap replicas (32); model-spread closure files and built matrix (3) | none (§3.2) |

Of the used files, 543,245,218 B are on tape. With the simulation file, the staging volume is 2,091,683,238 B.

### 3.2 The truths, and which sets are calibration and which held out

**Calibration truths** (F0's table, `FD-F0-DECLARATION.md:279-288`; FD-PLAN's table, `FD-PLAN.md:140-148`):

| set | n | truth | pseudo-data |
|---|---:|---|---|
| s5e nominal | 40 | the simulation's own truth (MnvTune v1) | Poisson, with background and the refinement; no nuisance draws; MC half A unfolds, half B makes pseudo-data |
| s5e W1 | 20 | NuWro/GENIE reweighting in E_avail | as above |
| s5e W2 | 20 | GENIE MEC/CV reweighting in (E_avail, W) | as above |
| s5e W3 | 20 | NuWro/GENIE reweighting in (pT, p∥, E_avail) | as above |
| s5e q3 | 20 | a synthetic q3 tilt within (E_avail, W), amplitude 0.3 | as above |
| Stage 0c GiBUU | 20 | GiBUU/GENIE shape in E_avail | as above |
| A7 `f4` × 5 | 16 each | MnvTune v1; GENIE 2.12.10 CV; GENIE MEC; NuWro 21.09; GiBUU 2019. Each is a hybrid: the generator's fine-grid shape and rate on the 109 supported J cells, MnvTune v1 elsewhere | expectation mode: no Poisson and no nuisance draws; 16 MC half splits per truth |
| NuWro closure, floor | 1 each | the full-5D NuWro/GENIE-CV shape; the Tune v1 truth | noise-free signal-only, all of the MC |

**Held-out truths** (`LL5D-DECLARATION.md`, §1 and §3):

| set | n | truth | pseudo-data |
|---|---:|---|---|
| G18, reading `minus2` | 300 | each toy's own truth: a nature drawn about G18 under the systematic model, without GEANT_Neutron and GEANT_Proton | Poisson on the nature's arrays; unfolded with the nominal simulation, all of the MC (`LL5D-DECLARATION.md:240-248`) |
| G18, reading `all` | 300 | the same, with every band drawn | as above |
| AR23, `minus2` and `all` | 300 each | the same at AR23 | as above |

- Each toy's `xtrue_flat` is its own nature's truth (`nd-unfolding/ll5d_b.py`, the `toy` role of `run_item`). So a toy's
  error is taken against the truth it was drawn from.
- The two readings share their seeds and draw streams, so they are correlated (`LL5D-DECLARATION.md:89-94`).
- `minus2` is the primary reading, as in LL5D (decision item 1 there). `all` is graded beside it.

**Why the A7 calibration and power sets are not used** (8,323 files).
- They carry nuisance draws on the pseudo-data source with the truth held fixed in every fine bin: one flux universe,
  every interaction band at one universe, four detector bands at ±1 (`nd-unfolding/s5p_nullexp.py:11-30`).
- So their mean residual against the saved truth is the estimator's bias plus an offset from those draws. The record
  puts that offset at several percent, which is not estimator bias (`FD-PLAN.md:243-252`, an inference there).
- F0 used them only for an offset control, never as bias (`FD-PLAN.md:146`, last column).
- A joint closure statistic on them would grade that offset. A coverage test on them would compare them with a
  covariance not rebuilt at their truth, which LL5D's precheck showed is an unlike comparison
  (`LL5D-DECLARATION.md`, §2).
- **So the director's premise that each calibration truth gives over 1,300 pseudo-experiments for a joint closure
  does not hold for closure.** The nuisance-free calibration sets have at most 40 pseudo-experiments, fewer than the
  cells. No joint closure statistic is defined at any calibration truth (§4.2).
- An option for the director, not in this draft: carry F0's offset construction to the muon cells for the six power
  alternatives (§10, item 1).

**Other files not used.**
- LL5D extras (8): clipped-mean and procedure-control unfolds, internal checks of the LL5D machinery.
- C_seed (80): bitwise equal to the seed-42 files, so C_seed is zero (§5).
- The C_resp cross-talk and zero-shift unfolds are not summed into C_resp (`nd-unfolding/build_cresp.py:15-16`).
- The C_PL,5D ALL unfold and truth, and the 30 period bootstrap replicas, are not in P_rel
  (`nd-unfolding/fd_ct_periods.py:328-340`, `:411-426`).
- The two 16-cell built matrices (`cresp.npz`, `cmodel_5d.npz`) are not needed at the muon cells.

## 4. The statistics

**Notation.**
- m indexes the K tested muon cells.
- U is the K × 65,856 matrix whose entry (m, f) is `vol_f` when fine bin f lies in muon cell m and inside Ω, and 0
  otherwise. For a file's `x`, X = U x is its projection.
- For pseudo-experiment i, X_i = U x_i(`xsec_flat`) and T_i = U x_i(`xtrue_flat`).
  - For the toys, X_i first gets LL5D's lateral and normalization surrogate, exactly as LL5D's grader applies it,
    with the draws recorded in each toy's meta (`nd-unfolding/ll5d_b.py:593-614`, `fd_1b_score.surrogate`), on this U.
- The relative residual is r_i,m = X_i,m / T_i,m − 1.
- A tested cell with T_i,m ≤ 0 in any pseudo-experiment is a STOP (as F0's control 8).

### 4.1 Per-cell closure

For each set of §3.2 with n pseudo-experiments, in each tested cell m:
- b_m = the mean of r_i,m over i: the bias.
- s_m = the standard deviation of r_i,m over i (ddof 1): the pseudo-experiment spread.
- d_m = b_m / s_m: **the bias in units of the pseudo-experiment spread.** It is printed.
- z_m = √n · b_m / s_m: the bias in units of its own standard error. Under no bias it follows Student's t with
  n − 1 degrees of freedom (assuming normal residuals). Its two-sided p-value is p_m.
- **The test:** Holm's step-down procedure over the K cells, at a family-wise error rate of 0.01. A cell is
  rejected when Holm rejects it.
- **The resolution:** δ_m = t* · s_m / √n, where t* is the t quantile with n − 1 degrees of freedom at 0.01 / (2K).
  It is the bias the test detects with probability about one half in that cell.
  - A cell is **resolved** if δ_m is at most the reported relative band at that cell: ρ_m = σ_m / F_m at a
    calibration truth (§4.5), and ρ_T,m = σ_T,m / X̂_T,m at a held-out truth (§4.4).
  - At K = 224, t*/√n is 1.42 for n = 16, 1.18 for n = 20, 0.73 for n = 40 and 0.24 for n = 300 **(arithmetic)**.
- **The sets:** the 11 CAL-CLOSURE sets, and at each held-out tune each reading (four sets of 300).
- For the A7 `f4` sets the spread is that of 16 MC half splits in expectation mode. It is not a data-like spread. A
  FAIL there means the bias exceeds the half-MC estimator's split-to-split scatter.
- For the s5e and Stage 0c sets the spread is Poisson plus half-MC scatter, with no systematic draws.
- For the toys the spread includes the drawn systematics.

### 4.2 Joint closure, with the pseudo-experiments' own covariance

- **The statistic** is Hotelling's T² = n · b̄ᵀ S⁻¹ b̄, where b̄ is the K-vector of b_m and S the K × K sample
  covariance of r_i over the n pseudo-experiments (ddof 1).
- Under no bias and normal residuals, F = (n − K) / (K (n − 1)) · T² follows an F distribution with K and n − K
  degrees of freedom. Its p-value is p_joint.
- **The conditioning rule.** T² is computed only if both hold:
  - n − K ≥ 30;
  - the sample correlation matrix of r has its smallest eigenvalue at least 1e-10 times its largest.
  - Otherwise the family is INCONCLUSIVE. No regularized or reduced substitute is computed.
- **Where it is defined.** Only the toys have n > K + 29: n = 300, so n − K is at least 76 **(arithmetic)**.
  - The CAL-CLOSURE sets have n ≤ 40, below K + 30 for any K above 10. **No joint closure statistic is defined at
    any calibration truth.**
- **The test:** FAIL if p_joint < 0.01.

### 4.3 The rank question: no joint coverage statistic is defined at this binning

- A covariance built from N vectors by a mean-centred formula has rank at most N − 1. One built from one vector has
  rank 1 (`release-finegrid-20261207/README.md:236-250`).
- **The reported covariance** built from the release files has rank at most 201 at any binning: C_e at most 192
  (C_stat 49, the 38 bands 137, the laterals 5, C_norm 1, C_seed 0), plus C_model 3, C_resp 4 and C_PL,5D 2 (same
  README, `:247`).
- **C_T at a held-out truth** has rank at most 195 at any binning: C_stat(T) 49, flux 99, the 33 interaction bands
  34, the 4 detector bands 4, the carried laterals 5, C_norm 1, and C_model 3 **(arithmetic, from the unfold counts
  at `LL5D-DECLARATION.md:282-303`)**. In the `minus2` reading it is at most 193.
- So for any K above 201 (or 195) the matrix is singular. For K at or below those numbers it may be invertible, but
  its smallest eigenvalues rest on a handful of replicas. A χ² would be dominated by those directions.
- A χ² at this binning would need a regularization chosen at this binning. That would be a new procedure, not the
  reported one.
- **So no joint coverage statistic of the reported covariance, or of C_T, is defined at this binning, for any K.**
  None is computed.
- **What is tested instead:**
  - per-cell coverage of the band at each held-out truth (§4.4);
  - joint closure with the toys' own covariance, which has rank K (§4.2). It tests whether the estimator is unbiased
    at that truth. It does not test the reported covariance.
- The joint coverage of the 16 cells is on record from LL5D and is not repeated here.

### 4.4 Per-cell coverage at the held-out truths

- **The band is like-for-like.** At each held-out tune T, C_T is rebuilt at the muon cells from the 227 null-role
  unfolds by LL5D's recipe (`LL5D-DECLARATION.md:282-303`), with this U:
  - X̂_T: the central unfold at T;
  - flux: the 100 flux-universe unfolds, weighted by the flux constraint;
  - interaction and detector: one block per band over that band's universe unfolds;
  - stat: the sample covariance (ddof 1) of the 50 stat-replica unfolds;
  - normalization: (0.014 X̂_T)(0.014 X̂_T)ᵀ;
  - C_model_abs(T) = diag(X̂_T) C_model diag(X̂_T), with C_model the fractional block at the muon cells (§4.5);
  - laterals carried: Δ_b(T) = Δ_b ∘ (X̂_T / F), and C_lat,b(T) = ¼ Δ_b(T) Δ_b(T)ᵀ (`LL5D-DECLARATION.md:274-280`).
  - `minus2` is graded against C_T without the GEANT_Neutron and GEANT_Proton blocks. `all` is graded against the
    full C_T.
- **The statistic.** For toy i and cell m, t_i,m = (X_i,m − T_i,m) / σ_T,m, with σ_T,m = √(C_T)_mm. The toy is
  covered in cell m if |t_i,m| ≤ 1. The count of covered toys is c_m out of n = 300.
- **The test.** In each cell, the one-sided binomial p-value of under-coverage is P(Binomial(300, 0.6827) ≤ c_m).
  Holm's procedure over the K cells, at a family-wise error rate of 0.01.
  - At K = 224 a cell is rejected at the strictest Holm step if c_m ≤ 171, a covered fraction of 0.57 or less
    (exact binomial, **arithmetic**).
- **Over-coverage** is printed but carries no verdict.
- A tested cell whose σ_T,m is not positive and finite cannot be graded. It is listed.
- C_resp and C_PL,5D are not in C_T, because the toys do not draw them (`LL5D-DECLARATION.md:268-272`).

### 4.5 The reported band at the muon cells

- The reported covariance is built at the muon cells by the release README's recipe with this U
  (`release-finegrid-20261207/README.md`, §5): C_e + C_model_abs + C_resp + C_PL,5D, with F = U x(central).
  - The MINOS lateral factor is applied per fine pT bin before U.
  - C_model's ratios need U x_0 > 0, and C_PL,5D's need U T_P > 0, in every tested cell. A tested cell that fails
    is a STOP before any pseudo-experiment file is opened.
- **It enters only:** the resolution of §4.1 at calibration truths (ρ_m = σ_m / F_m), and the printed ratios of
  §4.7.
- It is not a reported uncertainty. No number from it is reported anywhere.

### 4.6 Verdicts and multiplicity

**Each family ends in one verdict:**
- **FAIL:** a cell is rejected (§4.1, §4.4), or p_joint < 0.01 (§4.2).
- **INCONCLUSIVE:** no FAIL, and at least one of these: a tested cell is unresolved (§4.1); a tested cell cannot be
  graded (§4.4); the conditioning rule is not met (§4.2).
- **PASS:** neither.
- **A FAIL is reported as a FAIL.** It is not softened, re-binned, re-run or explained away in the readout. Any
  later look at its cause is a separate, declared study.

**The families:**

| | families | verdicts |
|---|---|---:|
| primary | per-cell closure at the 11 calibration sets | 11 |
| primary | per-cell closure, joint closure and per-cell coverage, at G18 and AR23, reading `minus2` | 6 |
| beside | the same three at G18 and AR23, reading `all` | 6 |

- Within a family the error rate is controlled at 0.01 by Holm's procedure. Holm's procedure holds under any
  dependence between cells.
- Across families nothing is corrected. Each verdict is read as its own.
- If every primary null hypothesis were true, the chance of at least one false FAIL among the 17 primary families
  would be at most 0.17 (the union bound, **arithmetic**).
- With two held-out truths there is no coverage rate (`LL5D-DECLARATION.md:88`).

### 4.7 Printed beside, with no verdict

- per set and cell: b_m, s_m, d_m, and b_m / ρ_m (the bias in units of the reported band);
- the NuWro closure and its floor: b_m and b_m / ρ_m;
- per held-out set: the covered fraction at |t| ≤ 2 against 0.9545, the pull mean and the pull standard deviation;
- per held-out set: the coverage of the data's reported band (σ_m from §4.5) instead of σ_T,m. This is an unlike
  comparison (the band belongs to the data, not to T) and is printed only;
- per toy: LL5D's clipped masses (`clip_reco_fine`, `clip_truth_wt_fine`, `clip_tdw_fine`) projected onto the muon
  cells;
- the rank and condition number of the reported covariance and of each C_T at the muon cells;
- the support receipt (§2.3).

## 5. What the test cannot show

<!-- absence-ok: each item states the scope of this test's own design (what it will not test), not that a result elsewhere does not exist -->
- **No per-event weights.** No replica kept them. The test covers only this binning of whole fine bins.
- **Nothing finer than the fine grid,** and no binning whose bins are not unions of fine bins. The published pT bins
  next to the three differing edges are not tested (§2.1).
- **The seeds carry no spread.** The 80 seed files are bitwise equal to the seed-42 files
  (`S1-REPORT.md:34`). Every unfold here uses one estimator seed. So no spread from the estimator seed is in any
  pseudo-experiment spread or in any band.
- **No joint coverage** at this binning (§4.3).
- **No coverage at the calibration truths,** because no covariance was rebuilt there (§3.2).
- **No coverage rate,** with two held-out truths.
- **C_resp and C_PL,5D are not tested,** and the lateral block is carried, not drawn (`LL5D-DECLARATION.md:268-280`).
- **The calibration sets use half of the MC** to unfold (`FD-PLAN.md:137-138`). The data result uses all of it. Their
  bias includes the half-MC part.
- **The toys draw pseudo-data from the rows of the same simulation that unfolds them** (`LL5D-DECLARATION.md:242-246`).
  So the simulation's own statistical fluctuations are common to pseudo-data and response, and do not appear in the
  toys' spread **(inference)**.
- **The four unreported boxes are outside Ω** (§2.2). The test says nothing about them.
- **A PASS at these truths says nothing about other truths,** and nothing about the data's true cross section.

## 6. Controls and stops

The tool refuses, writing nothing, on any of these. Each refusal is a STOP, reported unrepaired to the director.

1. **Inputs.** Each file's sha256 equals its INPUTS.tsv row. The counts per set equal §3.2. No file is missing,
   repeated or unlisted.
2. **The cell map.** Ω's fine map has sha256 `930326a3…`. The muon-cell U sums to the 16-cell U when its rows are
   grouped by cell.
3. **Support reproduction** (§2.3).
4. **Truths.** Every truth projection is positive in every tested cell (§4).
5. **The 16-cell reproductions.** The same code with the 16-cell U must reproduce the record before any muon-cell
   number is formed:
   - the data covariance: the reported 16 × 16 matrix in `fd/with-cpl/data-product/` (named in
     `supplement-covariances.json`), to the CSV's printed precision;
   - C_T and C_T without the two GEANT bands, at each tune: the matrices in
     `fd/receipts-ll5d/readout/node/readout-<tune>.json`, to a relative 1e-10;
   - the F0 relative residuals of every CAL-CLOSURE set: the per-experiment table F0 wrote (`FD-F0-DECLARATION.md:332`),
     to a relative 1e-12.
   - These reproduce numbers already on record. They read no new 16-cell quantity.
6. **Denominators** of C_model and C_PL,5D (§4.5).
7. **The order.** The support receipt and the matrices of §4.4 and §4.5 are written and hashed before the first
   pseudo-experiment file is opened.

## 7. The plan after binding

### 7.1 The staging connect, its own fenced package

- **What:** the 1,917 used release files that are on tape, and `of_inputs_5d.npz`: 1,918 files, 2,091,683,238 B
  **(arithmetic, from INPUTS.tsv and §2.3)**.
  - From `mnv-at-risk-20261111`: F0 rows 1, 2 and 4 out of `f0b.tar`; `central.tar`; 30 of `cstat.tar`; 6 of
    `cpl.tar`; `of_inputs_5d.npz` out of `shared_inputs`. These groups are tar-verified, not member re-read.
  - From `mnv-ll5d-unfolds-r2-20261116`: `toys.tar` and `null_roles.tar`, every member re-read.
  - From `mnv-rsn-inputs-20261111`: the six model-spread unfolds, every member re-read. The two F0 NuWro-closure
    files are taken from here.
- **How:** htar extracts to scratch, never to CFS. Each staged file is hashed against its pin before it leaves NERSC
  and again on arrival.
- **Fence:** cov2d's fence and ack, and the director's GO, before the connect.
- **Its package** holds the driver, its tests, a second-family read and the sha sent to the director before it runs.

### 7.2 The grading tool

- `nd-unfolding/v2_f2d_grade.py`, with tests on synthetic fixtures:
  - a planted bias above the resolution gives FAIL; a null fixture gives PASS at the declared rate;
  - planted under-coverage gives FAIL; a non-positive σ gives INCONCLUSIVE;
  - the conditioning rule triggers INCONCLUSIVE when n − K < 30;
  - Holm's procedure matches an independent implementation; the F and binomial p-values match scipy;
  - the support rule's boundary at 1000; Ω's corner; each control's refusal.
- Mutants: each rule dropped or loosened must be killed by a test.
- A second-family read of the code. The code's sha goes to the director before it runs.
- A separate support script (§2.3) runs first, on the simulation file only.

### 7.3 The read-out order

1. The support receipt and the matrices (§6, item 7), committed.
2. One run of the grading tool. Its output is committed unread.
3. **The director reads first:** the control lines, then the table of the 23 verdicts.
4. A second-family reader checks the readout against this declaration.
5. Only then are the per-cell numbers and the printed-beside outputs read.
6. Any wording is Joseph's decision. Nothing goes into the note before it.

## 8. Cost

- **Connects:** one staging connect (§7.1), possibly in two sessions (stage and hash, then fetch) under one GO.
- **NERSC compute:** 0 node-hours. htar and hashing only.
- **Laptop:** support from 32.8 million simulation rows, a few minutes; the matrices, minutes; grading about 1,900
  files of 0.5 MB each, under an hour. The mutation campaign is a few hours, and goes to the director first.
- **Disk:** about 2.1 GB staged, plus the outputs.
- **Tokens (my estimate):**
  - this declaration and its read: 0.4 million;
  - the tool, tests, mutants and read: 1.5 to 2.5 million;
  - the staging package and connect: 0.8 to 1.2 million;
  - the read-out: 0.2 million;
  - **in all: about 3 to 4.5 million.**
- **Elapsed:** about three to five working days of lane time, set mostly by the binding, the fence and the GO.

## 9. Searches

All at main `c539875867909e222510852ed131d202ec67ba0a`.

1. **A completed or declared test of this kind**, in `docs/orchestration/CATALOG.md`, `OUTCOME*` and `DECISION-*.md`
   (289 files): (closure|coverage) within 80 characters of (fine-2D|fine 2D|fine two-dimensional|205 cells|224
   cells|14 × 16|65,856|fine grid|fine-grid|fine muon|fine-binned|projection|projected), either order: 10 lines.
   - CATALOG.md:286 and DECISION-20261207-joseph-fine-grid-replica-release-scope.md:7, :44-46: the decision, which
     says no such test exists.
   - CATALOG.md:577, :700, :701: a projected wall time or node-hour figure.
   - DECISION-PACKET-20260918-scalar5d-publication-blockers.md:37, :517: what an earlier covariance did not license.
   - None is a completed or declared closure or coverage test at this binning.
   - Search: (closure|coverage) within 80 characters of (fine-2D|fine 2D|fine two-dimensional|205 cells|224 cells|14 × 16|65,856|fine grid|fine-grid|fine muon|fine-binned|projection|projected) (CATALOG.md, OUTCOME*, DECISION-*.md) @ c539875867909e222510852ed131d202ec67ba0a: 10 lines, none such a test.
2. **The same pattern in the note** (`docs/analysis-note/**/*.tex`, 56 files): 13 lines.
   - `sec5_xsec.tex:159` says such a projection "has not been tested for closure at that binning".
   - `sec3_strategy.tex:180` and `records_noteapp_statmethods.tex:336` are the 2D result's 205 bins.
   - The others are other studies' projections (16-cell, (E_avail, W), PET) or the results index.
   - None is a test of this kind.
   - Search: the same pattern (docs/analysis-note/**/*.tex) @ c539875867909e222510852ed131d202ec67ba0a: 13 lines, none such a test.
3. **Support numbers per fine muon cell**, same files plus the note (345 files): (support|supported|
   expected_reco_signal|truth_selected|truth_sel) within 100 characters of (fine muon|14 × 16|224|C6|fine-2D|205
   bins|205 cells), either order: 2 lines, CATALOG.md:463 and :476, the V-HALF-R design. Its build did not run (§2.3).
   - Search: (support|supported|expected_reco_signal|truth_selected|truth_sel) within 100 characters of (fine muon|14 × 16|224|C6|fine-2D|205 bins|205 cells) (CATALOG.md, OUTCOME*, DECISION-*.md, docs/analysis-note/**/*.tex) @ c539875867909e222510852ed131d202ec67ba0a: 2 lines, the V-HALF-R design only.

## 10. Left to the director

1. **The A7 power alternatives** (1,147 files, plus the 7,176 calibration files they need). F0's offset construction
   could be carried to the muon cells: b_T = b̃_T − O_ref, with O_ref from the calibration and `f4` sets
   (`FD-PLAN.md:254-266`). It would be per-cell only, since the `f4` noise has rank 15. It adds 1.5 GB of staging and
   F0's offset control at the muon cells. **I recommend leaving it out:** the correction is first-order and rests on
   an inference.
2. **A CATALOG row.** None is added, because the decision bars any statement that the test is under way. The
   director decides whether a row for a draft declaration fits that bar.
3. **Who reads the verdict table first** (§7.3): the director, unless the director names another reader.
