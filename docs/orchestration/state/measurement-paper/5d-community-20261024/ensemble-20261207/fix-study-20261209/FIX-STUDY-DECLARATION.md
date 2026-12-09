# FIX-STUDY DECLARATION, rev 0 (DRAFT): a stabilised estimator for version 2, entering as a later code version

**Status: DRAFT for one independent read. Nothing has run, and nothing runs before the director's GO.**
No step is bound. Each step's code is written and bound after this design is read.

Drafted by limitation-resolver for the director, 2026-12-09. Citations are to origin/main `00eda69e` unless a line names
another commit or an open PR.

**Authority and scope.**
- `DECISION-20261207c-joseph-limitations-choices.md` item 2 (O2): both fixes are tested in parallel with the base
  production. On 2026-12-11 Joseph decides whether version 2 uses either. If he says yes, the affected production
  reruns with it.
- The director's brief of 2026-12-09:
  - version 2 runs on the CURRENT estimator;
  - this study runs beside it and enters later as a code version under ENSEMBLE §0.1, before the GPU allocation
    expires (about one month);
  - gates first, then (ii) to (v), a backup arm, and a price per step.
- ENSEMBLE §0.1 (`ENSEMBLE-DECLARATION.md:133-138`): an estimator fix is a new code version with no saved reference.
  It gets its own validation package (§7 item 7, `:717`). C-SAMECODE then takes that package as its reference
  (`:144`).

**CITABLE FOR:** the design, gates, decisions and price of the study, as declared.

**NOT CITABLE FOR:**
- any result;
- any statement about the real data's rounding spread beyond what a gate below measures;
- any change to version 2's estimator, to any note or paper wording, or to the records of RS1, ENS1, FD-STAB, s5e or
  PILOT-FB. An outcome goes to Joseph through the director as an option.

**Inputs read for this draft:**
- ibu-chi's memo, draft PR #1906 at `651e236b` (`ensemble-20261207/memos-20261209/ESTIMATOR-MEMO.md`);
- REPORT-10, the fact-check of that memo (`~/codex-lane-b/factcheck-memo2/REPORT-10.md`, outside the repo);
- the outside reviews (`~/director-tools/hub/from-desk/estimator-reviews-20261209.md`). These are INFORMATION ONLY.
  §11 lists every claim used here, with its check against the repo, or a flag where none was made.

## 0. A fact the director should see before the gates: version 2's base already has candidate R

The memo and the 12-07 choice sheet describe "candidate R" as a fix still to test (limitations row B20). On main,
version 2's writers already run it:
- the central, stat, seed, lateral and C_resp classes run `s5p_numerics.main` (ENSEMBLE §2's writer table,
  `ENSEMBLE-DECLARATION.md:211-216`);
- `s5p_numerics.py:125` allows only `--config R`, which is also the default, and `:158` installs it
  (`s5e_candidate.install`);
- the s5p record found that every refinement classifier carries R's 400/31 at random_state 45, with 0 violations over
  628 products (`RECORD-20260927-s5p-stage2-exit.md`, "Row-order and estimator checks").

So "candidate R" is configuration (e) (`registry/ESTIMATORS.tsv` row `e-R-joint-test`). R was not *adopted* for the
5D paper: s5e's assessment read A_FAIL on A3 (`OUTCOME-20260926-…:87`). But for version 2's s5p-family writers it is
the base, not a candidate.

**What this changes in the design.**
- The R factor of the 2×2 (§4) is still meaningful. Its two levels are:
  - B0: the refinement at the F2 parameters, 100 trees and 8 leaves (configuration (d));
  - R: the refinement at 400 trees and 31 leaves (configuration (e)).
- The question for version 2 becomes "does R's background-bias repair survive the tie fix?" rather than "add R".
- **Open item O1 for the director:** confirm which refinement level each version-2 writer class runs. The F0 rows run
  `s5e_candidate.main`, which also installs R (`:218`). `pvl_unfold` and `ll5d_b` are not checked here.
  <!-- absence-ok: scope of this draft's check, naming the classes it did not inspect -->

## 1. The gates, and the decision each one triggers (step (i))

Each gate has one time, one owner of the reading, and one named outcome per branch. They are adopted, not inherited.
The memo's precedents (FD-STAB's 0.3/1.0 bars, "no worse at any F0b truth", pseudo-data only) become bound gates here
only through this declaration's binding. Each states its source.

**The fixed estimator.** Every gate grades a configuration fixed before any data read:
- T1 = PILOT-FB's E1 policy (`max_bin` 255, q_i = i/(n+1)), with the edges built from simulation only (§3);
- R = 400/31;
- the OmniFold estimators at F2 (100/8, deterministic, `bin_construct_sample_cnt` = all rows;
  `s5c_unfold.py:54-60`).

Nothing is tuned on data. A data read (G5, G6) measures only the numerical spread of an already-fixed configuration,
as s5e's A3 did (`contract-amendment-3-…json`, `criteria.A3`).

| gate | when | what must hold | if it holds | if it fails |
|---|---|---|---|---|
| **G0, the null pair** | step (ii), first | two runs of the current estimator (T0,R), same input, same seed, separate processes, are bitwise equal at every stage traced (bins, model text, raw scores, log-weights) | (ii)'s divergence readings are valid | **STOP: REPEAT BROKEN.** C-REPEAT's premise fails before any estimator question. Report to the director; nothing else in this study runs |
| **G1, the first divergence** | step (ii) | a reading, not a pass: the stage at which a jittered run first differs from its base, per half-iteration (§2) | **BINS-FIRST** or **SCORES-FIRST** (the K1 channel, at training or at prediction): (iii) runs as declared | **SPLITS-FIRST** (bins equal, trees differ) or **WEIGHTS-FIRST** (scores equal, log-weights differ): fixed bins cannot be the whole fix. (iii) still runs, since it is cheap and bound. The backup arm (§6) opens in parallel, and (iv) waits for the director |
| **G2, fixed bins remove the spread** | step (iii), PILOT-FB-S | PILOT-FB's own §5.2 outcome, read unchanged, on the sim-built edges: OPTION A or B (S1 band R: at most 10% of (e)'s spread, and S2 STAB_PASS) | T1 enters the 2×2 | OPTION C or D (REDUCED): T1 enters the 2×2, and the backup arm opens. NOT A REMEDY or NOT AN OPTION: the backup arm replaces T1 in the 2×2. Any PILOT-FB gate outcome (INFEASIBLE, NOT REPRODUCED, PREMISE FAILED …): the director decides |
| **G3, stability on the 2×2's input** | step (iv) | for each T1 cell: FD-STAB's statistic (25 disjoint jitter pairs, mean median ≤ 0.3 and mean max ≤ 1.0 pseudo-σ; `FD-STAB-DECLARATION.md` §4.3) | the cell may be adopted | the cell is NOT ADOPTABLE |
| **G4, bias no worse, and R's repair survives** | step (iv) | (a) no worse at all 17 F0b truths than (T0,R), version 2's base, by FD-STAB §5.2's measured floor; (b) for the (T1,R) cell: s5e's A1, which is C3 on the 40 fresh nominal background-inclusive experiments (`criteria.A1`, `criteria.C3`) | the cell may be adopted | (a) fails: NOT ADOPTABLE. (b) fails with (a) passing: **R's repair does not survive T1.** The cell is reported; adopting it would trade B20's bias for stability, which is Joseph's call |
| **G5, the rounding spread on data** | after G3 and G4 pass for (T1,R) | s5e's A3 data clause, unchanged: the edge-safe float32-ulp jitter moves the 153 functionals by ≤ 0.3 data-σ (median) and ≤ 1.0 (max) (`criteria.A3`). R read 0.78 and 2.58; B0 read 0.80 and 2.48 (`OUTCOME-20260926-…:81,92-93`). The 16 cells' V1 (A3R16) is reported beside it | **ADOPTABLE**: the candidate goes to its validation package (G7) and to Joseph's choice | **NOT ADOPTABLE.** Version 2 stays on the current estimator, and A9 stays a stated limitation |
| **G6, the variance decomposition's control** | step (v) | the nested estimate of the numerical share for (T0,R) reproduces s5p's absorbed share on J (about 37%, `RECORD-20260927-s5p-stage2-exit.md:45`) within its own 90% interval | the decomposition's readings for (T1,R) are reported | **INVALID**: the decomposition is not trusted, and no σ-reduction figure goes to Joseph |
| **G7, the validation package** | before any production with the fix | ENSEMBLE §0.1: C-REPEAT on every writer, every internal control, and the declared comparison with the unfixed result, which is a measurement, not a gate (`ENSEMBLE-DECLARATION.md:133-138`, `:146`) | the fix's production may be launched on the director's GO | no production with the fix |

**The 2026-12-11 decision, by what will exist then.**
- **If G5 has not read ADOPTABLE by 12-11** (the likely case; §8 has the calendar): the record supports only "not yet".
  Version 2 starts on the current estimator. A candidate that later reads ADOPTABLE and passes G7 enters as its own
  code version under §0.1, before the GPU allocation expires. This is ibu-chi's suggested default (memo, "Director's
  recommendation slot").
- **If G5 has read ADOPTABLE by 12-11:** the choice is Joseph's, with G4(b)'s reading and G6's σ figure beside it.

**What no gate here decides:** coverage, the bias term (row A3), and model dependence on data. G4 compares the fixed
cell with the present one at the F0b truths, but it does not re-grade the paper's closure. ENSEMBLE's coverage and
closure families run on whichever code version production uses.

## 2. Step (ii): the DIVERGENCE test

**The question:** for a pair of runs whose inputs differ only by the protocol's rounding jitter, where does the result
first diverge? The stages, in each half-iteration, are bins → splits → scores → log-weights.

**The half-iterations.** Per OmniFold iteration k = 1…5:
- step 1: clf1, then the regressor;
- step 2: clf2.

The refinement runs once, before the loop. These are the four roles of PILOT-FB §2 item 1
(`PILOT-FB-DECLARATION.md`), traced in the order the loop calls them.

**The pairs, on RS1's pseudo-experiment** (FD-STAB's GiBUU-like stability truth, pseudo-seed 990000, configuration
(e), 32 threads):
- **the null pair** (G0): the float32 base, run twice in separate processes;
- **three jitter pairs:** the base against protocol jitters 1, 2 and 3 (`s5e_trace.py:358-368`, through
  `s5p_numerics.jittered`, as RS1's A0).

That is 5 unfolds. RS1's A0 base and jitters 1–3 are pinned (`receipts/full-a1/read/runs-SHA256SUMS`). The traced
runs must reproduce them bitwise in `xsec_flat`, which checks that the tracer is a pass-through, as RS1's G3 did.

**What is traced, per role and half-iteration.** Each item is a sha256 plus a difference measure:

| stage | what is read | its hash | its difference measure |
|---|---|---|---|
| bins | the fitted Dataset's per-feature `bin_upper_bound` and each fit and scored row's bin index (PILOT-FB's G3 dump route, `fb_pilot_probe.py` at code bound `378f0bed`) | per feature | the count of rows whose bin index changed, per feature |
| splits | the model text at `{:.17g}` (`tree.cpp:351-352`): split feature, threshold, `decision_type`, leaf values | per tree | the first tree and node that differ, and whether the feature or threshold differs or only a leaf value |
| scores | the raw score (logit) on the fit and scored rows | per role | RMS and max of the raw-score difference; the count of scored rows that cross a stored threshold |
| log-weights | the pushed log-weight per row after the half-iteration | per half-iteration | RMS and max of Δ log w; the weight quantiles (p50, p99, p99.9, max); Kish N_eff = (Σw)²/Σw² |

**The reading (G1),** for each jitter pair: the first (iteration, half, role, stage) whose hash differs. The pair's
label is that stage: BINS-FIRST, SPLITS-FIRST, SCORES-FIRST or WEIGHTS-FIRST. The study's reading is the label shared
by all three pairs. If they disagree, it is MIXED, and the director decides.

**Readouts, with no criterion:**
- whether the first divergence is in the refinement or in the loop. RS1 established only that the refinement is a
  sufficient entry (K5). Joining K1 and K5 was not a declared reading there (RS1 outcome, "Not a declared reading").
  This test reads it directly;
- the per-iteration growth of the log-weight difference, beside RS1's per-iteration spread (1.00 → 1.35);
- the regressor's scored rows that cross a threshold: the channel PILOT-FB names for V's 10⁻⁶ residual
  (PILOT-FB §5.3).

**A cost saving, if it holds.** RS1's run recorded each fit's model dump (`RS1-DECLARATION.md:436`). If those dumps
survive on pscratch and verify against RS1's receipt, the splits stage of the three jitter pairs can be read from them
with no unfold. Bins and scores still need the new tracer, so the plan prices the full 5 unfolds.

**Price:** see §8, row (ii).

## 3. Step (iii): PILOT-FB-S, fixed bins built from simulation

**What is bound:** PILOT-FB (declaration rev 3 at M_PFB `522ac0b6`; code at M_PFBC `378f0bed`; approved by Joseph,
`DECISION-20261117b-joseph-note-plan.md` item 3). It is unrun.

**What this step changes,** as an addendum to PILOT-FB and to nothing else: **the edges are built from simulation
rows only.**
- PILOT-FB §3 builds each role's edges from U, the role's fit column together with its scored column. For clf1 and
  the refinement, the fit matrix contains the observed rows (`omnifold_nn_core.py:251`; `s5n_pseudo.py:226`).
  So on data, PILOT-FB's own §9 says, "the edges would come from the data's own unperturbed inputs".
- **PILOT-FB-S:**
  - F and U are restricted to simulation rows:
    - clf1: `MCreco[pass_reco]`;
    - the regressor and clf2: their `MCgen` rows, unchanged;
    - the refinement: the template rows `tmpl[ok_t]`;
  - the admissibility (rules 1–5) and placement (rule 6) are PILOT-FB's, unchanged, applied to these columns.

**Why simulation and not data.**
- The edges become a pinned input of the code version, the same for every member that shares the simulation. They do
  not move with the data version.
- A bootstrap does not condition on a data-dependent preprocessing choice. Outside review #3 raises this ("If the
  reference map is estimated from measured data …"); here it is a design choice, not a verified claim.
- The data bootstrap weights rows by Poisson draws (set A's writer, `s5p_numerics.py:11`; also `bootstrap_nd.py:50-51`). LightGBM's bins do not read weights
  (PILOT-FB §2 item 2). So whether replicas already share bins depends on whether any path drops zero-weight rows.
  That is not checked here: it is open item O2, and step (v)'s tracer reads it.

**The new risk, and its reading: data straddlers.**
- With sim-built edges, an observed value can lie within its own ½-spacing envelope of an edge. A jitter or a real
  rounding difference can then move it across.
- On pseudo-data, the observed rows are drawn from MC rows (`fd_1b_toys.py:14-17`; `s5n_pseudo.build_data`), so their
  values are simulation values. The count is expected to be zero there, and the pseudo-data pilot cannot measure
  this risk.
- **Reading D-STRAD, on data,** before G5: per role and feature, the count of observed rows whose envelope
  [u − ½s(u), u + ½s(u)] contains an edge.
  - It reads only the observed coordinates and the edge files, and runs no unfold.
  - It is a readout, not a gate. G5 is the gate that measures the consequence.
  - If the count is non-zero, G5's reading carries it beside the result.
- **Members with different simulation coordinates** (laterals and universes that shift reco values) get edges built
  from their own simulation, by the same rule. One edge set per distinct simulation digest is pinned in the code
  version's manifest.

**Gates:** PILOT-FB's §5.1 gates G4, G0, G1, J, G2, G3 and identity, unchanged, with G0 evaluated on the sim-only
columns. **Outcome:** PILOT-FB's §5.2, unchanged. That outcome is this study's G2 (§1).

**The verified LightGBM behaviour this rests on** (PILOT-FB §2 item 3, read at v4.6.0 source, `bin.cpp:157-235`):
- forced bounds are inserted;
- the rest of the budget is refilled greedily from the data;
- an unopenable file is ignored with only a warning.

So forced bins do not fix the bins by themselves. PILOT-FB's G3 reads the boundaries the fitted model uses. This agrees
with outside reviews #2 and #3 ("verify the actual constructed bins in your installed version"). **Open item O3:**
the production environment's LightGBM version must equal the version PILOT-FB's G3 tests ran on (4.6.0,
`code*/tests_lightgbm.txt`), or G3 is re-run on it.

**Price:** see §8, row (iii).

## 4. Step (iv): the 2×2, tie-preserving × R, on paired pseudo-data

**The factors:**
- T ∈ {T0: LightGBM's adaptive bins, the present estimator; T1: PILOT-FB-S edges};
- R ∈ {B0: refinement 100/8; R: refinement 400/31}.

| cell | is | products |
|---|---|---|
| (T0, B0) | configuration (d), `d-N-B0` | new: stability input; F0b closures; background-inclusive closures reused from s5e's B0 arm if pinned (O4) |
| **(T0, R)** | **configuration (e), version 2's base** (§0) | stability input and closures reused from FD-STAB's control (pinned, `fd/receipts-stab-a1r/`); s5e's 40 fresh R experiments reused if pinned (O4) |
| (T1, B0) | new | all new |
| **(T1, R)** | **the candidate** | all new |

**Paired.** All four cells run:
- the same pseudo-experiments (FD-STAB's stability input, its 17 distinct F0b truths, s5e's 40 fresh nominal
  experiments);
- the same pseudo-seeds and the same jitter seeds 1–51.

So every contrast is a paired difference. A reused product enters only if it reproduces bitwise, which is RS1's G1
pattern: one rerun per reused family.

**Readings per cell:** G3 (stability) and G4(a) (bias, against (T0,R)); G4(b) (C3) for the R cells.

**The contrasts, as readouts with no criterion:**
- **R's repair under each T.** The paired change in the KNOWN_ISSUES 75 joint cells' background bias (J85–J107), from
  B0 to R, at T0 and at T1. s5e measured a fall of more than 80% at T0 (KNOWN_ISSUES 75). The interaction is the
  difference of the two falls.
- **T's stability gain under each R.** FD-STAB's statistic, from T0 to T1, at B0 and at R.
- **The shift.** Each T1 cell's base against its T0 cell's base, median and max over the 153 functionals in pseudo-σ.
  On one pseudo-experiment this is a shift, not a bias (PILOT-FB §6).

**The floor where T1 removes the spread.** FD-STAB §5.2 builds Δ from both arms' rounding SDs,
Δ = 3 × 1.20 × √(s_c² + s_control²). With T1, s_c may be near 0, but s_control, from (T0,R), is not. So Δ stays
positive, and FD-STAB's "zero floor is INVALID" branch arises only if both SDs are 0 at a truth. That branch is kept
unchanged.

**Price:** see §8, row (iv).

## 5. Step (v): a nested repeat × bootstrap variance decomposition

**The model.** θ is a reported functional, B a data-bootstrap replica, and U the numerical perturbation, here the
protocol's jitter:

Var(θ) = Var_B(E_U[θ | B]) + E_B[Var_U(θ | B)],

that is, between-replica variance plus within-replica numerical variance. Outside reviews #2 and #3 both propose it.
It is a standard identity, and the variance components below are estimated from it.

**The design, on data, numerical only:**
- **(T0, R):** the 50 committed stat replicas b1–b50 (ENSEMBLE §2's set A) as U = 0, plus 3 jitters each = 150 new
  unfolds. Reusing the 50 requires that they reproduce bitwise, which is set A's C-BIND, already part of version 2.
- **(T1, R):** the same 50 replica seeds, at U = 0 and 3 jitters = 200 unfolds.
- **Paired by replica:** both arms use the same Poisson draws, so the per-functional σ ratio, T1 against T0, is a
  paired estimate.

**Part of (T0,R) may already be on record.** The writer takes a bootstrap seed and a jitter seed together (`s5p_numerics.py:9-13`). s5p measured the rounding spread inside replicas: σ_num,rep / σ_num,base has median 1.02 on J (`RECORD-20260927-…:41-44`). If those jittered-replica products are pinned and reproduce, they replace (T0,R)'s 150 new unfolds, and (v) costs 200. **Open item O8.**

**Estimators.** E_B[Var_U] is the mean over replicas of the within-replica SD² (ddof 1, 4 values: about 150 degrees
of freedom). Var_B(E_U) is the SD² of the replica means, minus E_B[Var_U]/4. Both carry 90% bootstrap-over-replicas
intervals. They are computed:
- per functional, and summarized as the median over the 153;
- on the 16 cells' full covariance: both component matrices, their eigenvalues, and the share of the leading
  eigenvector. Review #3 notes that coherent numerical distortions can matter beyond the per-functional variance.

**G6 (the control).** For (T0,R), the J-median share E_B[Var_U]/Var(θ) must contain s5p's 37% in its 90% interval.

**Readouts, with no criterion** (they go to Joseph beside G5):
- the share under (T1,R);
- the paired σ ratio per functional;
- the implied error-bar reduction.

At a share f removed entirely, with the between part unchanged, the reduction is 1 − √(1 − f). At f = 0.37 that is
20.6%. That arithmetic is review #3's and is correct as arithmetic. Whether the between part is unchanged is exactly
what the paired ratio measures, so the figure is not assumed.

**The caveat on interpretation (review #3, accepted).** The jitter is a declared stress perturbation, not a
measured distribution of real rounding differences. So E_B[Var_U] is a sensitivity measure. The s5p reading that the
data bootstrap already absorbs it (`RECORD-20260927-…:38-45`) is what makes its share a variance share.

**Price:** see §8, row (v).

## 6. The backup arm, if the tie fix fails: a smooth classifier

**When it opens:** G1 reads SPLITS-FIRST or WEIGHTS-FIRST; or G2 reads REDUCED, NOT A REMEDY or NOT AN OPTION; or
G3, G4 or G5 fails for (T1,R).

**Where it replaces LightGBM, first:** the refinement only, a hybrid. RS1's K5 makes the refinement a sufficient entry
for the spread. R's background repair is a refinement-capacity effect (KNOWN_ISSUES 75; s5e scope, `decision.scope_of_R`).
Replacing only that stage is the smallest change with evidence behind it. Review #3 suggests the same hybrid; here
it rests on K5, not on the review. Replacing the loop's classifiers too is a second step, declared only if the
hybrid's G3 fails.

**The candidates,** in order:
1. **S-RFF: fixed-basis logistic regression.**
   - Random Fourier features, with the frequency matrix drawn ONCE from a pinned seed and stored as a pinned input.
     D ∈ {64, 128, 256}, selected on pseudo-data development only.
   - The model is weighted logistic regression with L2 regularization. With non-negative weights and λ > 0 the
     objective is strictly convex, so the optimum is unique.
   - The solver is deterministic L-BFGS or Newton, in float64, on CPU, with a fixed thread count.
   - The refinement's weights are signed (Stay-Positive refines negative weights). So the convexity statement holds
     for the classifier the refinement trains on its class labels with non-negative sample weights. **Open item O5:**
     confirm that `refine_stay_positive`'s classifier sees only non-negative sample weights; if not, convexity is not
     claimed.
2. **S-SPL: an additive and pairwise B-spline logistic model** on the five axes. The same solver, with knots fixed
   from simulation quantiles and pinned.
3. **S-MLP: a small MLP**, as the OmniFold-precedent reference: 2–3 hidden layers, 32–128 wide, SiLU, AdamW, BCE with
   logits. These are review #2's suggestions, not tested here.

**C-REPEAT for this arm.** C-REPEAT requires a repeat to equal the first run bit for bit, on another node
(`ENSEMBLE-DECLARATION.md:146`).
- **S-RFF and S-SPL** can meet C-REPEAT as written, if the solver's reductions are deterministic for a fixed thread
  count and BLAS library on the node class. That is a property to measure, not to assume. Their first pilot runs
  C-REPEAT exactly as LightGBM's did (`gpu-timing-20261023/REPORT.md`, K-T1 bitwise 16 of 16).
- **S-MLP on GPU is not bitwise reproducible by default.** Floating-point atomics and algorithm selection in GPU
  libraries make repeated training differ in the last bits. Deterministic modes exist, for example PyTorch's
  `torch.use_deterministic_algorithms(True)` with `CUBLAS_WORKSPACE_CONFIG`. They are slower, and they do not promise
  equality across GPU models or library versions. This is general knowledge, not verified in this repo (§11). The MLP
  is also non-convex: it trades the rounding spread for initialization and optimization spread.

**What replaces C-REPEAT for S-MLP:**
- **(a) C-REPEAT-DET, preferred.** Train in the library's deterministic mode, pinned to one GPU model, driver and
  library version. C-REPEAT then stays bitwise, per node class, and its pilot measures it. If it holds, nothing below
  is needed.
- **(b) C-REPLAY plus C-SPREAD, if (a) fails.**
  - **C-REPLAY:** each trained model's parameters are saved and hashed. Re-applying the saved model to the same rows
    must reproduce the column bit for bit, on CPU, in float64. So the product is reproducible from the model, though
    not from retraining.
  - **C-SPREAD:** a retrain at the same seed, on another node, may differ by at most band R of the current
    estimator's measured rounding spread (10% of the (T0,R) spread per functional, S1's band). The retraining spread
    is then measured by step (v), with U = training seeds, and enters the error budget as a component.
  - C-SAMECODE and C-INPUT are unchanged. C-BIND, which binds to saved references, has no reference to bind to for a
    new code version (§0.1).
- **The cost of (b):** C-REPEAT's "every node's output has a repeat witness" becomes "every node's model replays".
  The retrain-equality guarantee is replaced by a measured tolerance. This is a weaker reproducibility claim, and the
  note would have to say so.

**Gates for the arm:** G3, G4 and G5, unchanged, on the hybrid (T0 loop, smooth refinement) in the R-factor's place.
G4(b) asks whether the smooth refinement keeps R's background repair (C3).

**What is not claimed:** that any smooth model meets G4(b). Review #2's argument that fixed-basis models suit a
repeated-reweighting workload is an expectation, untested here.
<!-- absence-ok: scope of the backup arm's claims, not a statement that a result is missing -->

**The feature-cache size, by this analysis's row count:** 32,849,103 truth-passing simulated events
(`appD_reproducibility.tex:28`). One float32 RFF cache is 32,849,103 × D × 4 B: 8.4 GB at D = 64, 16.8 GB at
D = 128, 33.6 GB at D = 256. The refinement's rows are the background-template and observed rows, far fewer. **Open
item O6:** the refinement's row count, which sets the real cache.

**Price:** see §8, row (vi).

## 7. Data use, stated once

- (ii), (iii), (iv) and the backup arm's development use pseudo-data only. No hyperparameter is chosen on data. The
  RFF D and the spline knots are chosen on pseudo-data development.
- G5, D-STRAD and step (v) read the real data, and measure only the numerical spread of a configuration fixed before
  the read. This is s5e's A3 data clause and A3R16's precedent (A3R16 README, "Authority": Joseph's yes, 2026-11-28).
  **Open item O7:** whether Joseph's 12-07 O2 yes covers these data reads, or each needs its own yes, as A3R16 had.
  The director decides, by the reserved-acts rule.
- No outcome changes any printed number or wording.

## 8. Price per step

**Units:**
- CPU pseudo-data unfold: 0.022828 CPU node-h, 657 s of one of 8 lanes (`FD-STAB-DECLARATION.md` §7; measured
  about 408 s, so the unit is conservative, `RS1-DECLARATION.md:356-358`).
- Data unfold on a GPU node's CPUs, packed 4 × 32: 0.028559 GPU node-h at seconds_unfold, 411.25 s median
  (`ENSEMBLE-DECLARATION.md:533`). Step wall is 507–528 s.
- Allowances: +10% for tracers (RS1's), +15% for dataset dumps (PILOT-FB's).

**Lane-h** are this lane's estimates, with no measured basis for these step types on record. Each covers: code,
tests, a mutation run, one independent read and its dispositions. **Wait** is queue plus gate time. The one measured
queue is the first pilot's GPU jobs: 200 s and 598 s from submit to start (memo, from PR #1910's sacct). No CPU-regular
queue wait is measured here (RS1's sacct row does not carry Submit).
<!-- absence-ok: what this draft measured, not a claim that a record is missing elsewhere -->

| step | unfolds | CPU node-h | GPU node-h | lane-h (est.) | wait (est.) |
|---|---:|---:|---:|---:|---|
| (i) gates (this draft) | 0 | 0 | 0 | 3 (draft) + 1 (dispositions) | one read, about 1 h wall |
| (ii) divergence | 5 | 0.13 at unit+10%; **0.25 charged** (one exclusive node, about 15 min) | 0 | 6 | one queue + fence acks |
| (iii) PILOT-FB-S | 24 | 0.63 expected, **cap 0.9** (PILOT-FB §7, unchanged) | 0 | 5 (addendum, code delta, tests, read) | one queue |
| D-STRAD (data count) | 0 | 0.05 (one compute-node read; CFS reads off the login node) | 0 | 2 | data fence + director GO |
| (iv) 2×2 | 3 new cells × 70 = 210, plus 2 × 40 C3 experiments = 290 | 6.62 at unit; **7.6 at +15%; cap 10** | 0 | 10 | one queue; wall about 2.5 h on 3 nodes (about 12 unfolds per lane) |
| G5, A3 on data | 1 base + 2 jitters = 3 (s5e's design) | 0 | 0.09 at unit; **0.5 charged** (one node, 4 × 32 packing) | 3 | data fence + director GO |
| (v) nested | 150 + 200 = 350 | 0 | 10.0 at unit; 12.3–12.9 at step wall | 6 | one array; wall about 1.3 h on 8 nodes (about 11 unfolds per lane) |
| (vi) backup arm, if opened | development 40 + G3–G5 as (iv) for one cell, about 110 | about 2.5 | about 2 for an S-MLP pilot | 25–35 (new estimator code, its tests and read) | days |
| **G7 validation package** | per ENSEMBLE §7 item 7 | — | priced in its own declaration | 8 | — |
| **production rerun with the fix** | all three ENSEMBLE families | — | **471.8** at seconds_unfold, 581.6–605.8 at step wall (memo; `ENSEMBLE-DECLARATION.md:545-548`) | — | the campaign's own |

**Totals, the main path (ii)–(v) without the backup arm:** about 8.5 CPU node-h (caps 11.2), about 12.8 GPU node-h,
and about 36 lane-h. Its GPU node-h are under 3% of the rerun's 471.8 that it would justify.

**Calendar, on the main path, from a GO:**
- (ii) and (iii) can share one connect window;
- (iv) waits on G2;
- G5 waits on G3 and G4;
- (v) can run beside (iv) for its (T0,R) arm.

With same-day reads, G5 reads at the earliest about two working days after the GO. So a GO on 12-09 makes 12-11 tight,
and "not yet" is the likely 12-11 reading (§1).

## 9. Predictions, stated before anything runs (expectations, not criteria)

- G0 holds: C-BIND and K-T1 measured bitwise reruns.
- G1 reads BINS-FIRST, with the first divergence in the refinement, from K1 and K5. There is no evidence yet for where
  the first divergence sits.
- G2 reads OPTION A (PILOT-FB §5.3's own prediction), with D-STRAD non-zero on data.
- G4(b): no expectation. Whether R's capacity is the same capacity that exploits the broken ties is exactly the
  2×2's interaction.
- G5: no expectation. The data's spread is 7× the nominal pseudo-data spread at the GiBUU departure (s5p record).
  Whether straddlers carry it is D-STRAD's question.

## 10. Open items for the read and the director

| # | item | who |
|---|---|---|
| O1 | the refinement level of each version-2 writer class (§0) | director, from the ENSEMBLE roster |
| O2 | whether any bootstrap path drops zero-weight rows (bins per replica) | step (v)'s tracer; a code read first |
| O3 | the LightGBM version of the production environment against PILOT-FB's G3 tests | the G7 package |
| O4 | whether s5e's B0 and R assessment products are pinned and reproducible for reuse | this lane, from `state/s5e/` receipts |
| O5 | the sign of the refinement classifier's sample weights (convexity of S-RFF) | the backup arm's design |
| O6 | the refinement's row count (the backup arm's cache) | the backup arm's design |
| O7 | whether the data reads (D-STRAD, G5, (v)) need their own yes from Joseph | director |
| O8 | whether s5p's jittered bootstrap replicas are pinned and reproducible, to reuse for (v)'s (T0,R) arm | this lane, from `state/s5p/` receipts |

## 11. The outside reviews: what this draft used, and how each claim was checked

| claim (review) | used where | checked against | status |
|---|---|---|---|
| forced bins can still be refilled greedily; verify the effective bins (#2, #3) | §3 | PILOT-FB §2 item 3 (`bin.cpp:157-235` at v4.6.0) and its G3 | **VERIFIED** by PILOT-FB's source reading; G3 tests it end to end |
| `deterministic`, `force_row_wise`, `bin_construct_sample_cnt` = all rows (#3) | §1 | `s5c_unfold.py:54-60` | **VERIFIED**: already in the deterministic configuration |
| bins depend on values and counts, not weights | §3 | PILOT-FB §2 item 2 (`bin.cpp:338-391`) | **VERIFIED** by that reading |
| the nested decomposition Var_B(E_U) + E_B(Var_U) (#2, #3) | §5 | the law of total variance | standard; used as a definition |
| 1 − √(1 − 0.37) ≈ 20.6% (#3) | §5 | arithmetic, recomputed: 0.2063 | correct as arithmetic; its premise is measured, not assumed |
| a single-stage perturbation localizes the entry (#3) | §2 | RS1's S-ref and S-omni already did this (K5) | **already on record**; (ii) refines it per stage |
| the 2 × 2 × 2 factorial with a fixed-binning factor (#3) | §4 | — | adapted: fixed bins ARE the tie-preserving fix here (§3), so T has two levels |
| GPU MLP training is not bitwise reproducible by default; deterministic modes exist (#2; the director) | §6 | not checked in this repo | **FLAGGED**: general knowledge; S-MLP's pilot measures it |
| RFF and spline logistic models with L2 are convex with a unique optimum (#2) | §6 | standard for non-negative weights and λ > 0 | stated with O5's condition |
| `Dataset(reference=…)` reuses bin mappers (#2) | not used | the production code uses the sklearn API (`omnifold_nn_core.py:144-148`) | **NOT USED**: not checked |
| uLSIF direct density-ratio estimation (#2) | not used | — | not adopted: it changes the objective and needs positivity handling (the review's own caveats) |
| proposed targets "numerical share below 5%" and others (#3) | not used | — | not adopted: G5 keeps s5e's bound A3 bars, which R failed, so the fix is graded on the test that failed |
| a high-capacity classifier reduces background bias (#3) | §4 | KNOWN_ISSUES 75; s5e outcome | **VERIFIED** for the refinement's 400/31 at T0; the 2×2 tests it at T1 |
