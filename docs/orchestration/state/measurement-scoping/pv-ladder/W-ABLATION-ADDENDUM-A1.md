# Addendum A1 to the W-ablation declaration: the expanded matched W study (tier3-design, 2026-12-15)

**DESIGN AND ESTIMATES ONLY.** The design was accepted, and §5's rules were BOUND, by DIR-RULING-W-ADDENDUM-A1-20261215 (the director, on this
file at `a3c8697a`). This addendum extends
[`W-ABLATION-DECLARATION.md`](W-ABLATION-DECLARATION.md) (#2197, BOUND by DIR-RULING-W-ABLATION-PREREG-20261214).
Nothing here runs without a director GO and a cov2d window (§6). Coverage tier 2 also needs Joseph's explicit word (§7).

**Source.** Joseph's request through codex-school2, written to director-note.REPLY.md on omnifold-hub at
2026-12-14 22:35Z (lines 641–655, which the director fetched and relayed to this lane verbatim on 2026-12-15). The
director assigned it to tier3-design as an extension of #2197, due 15T18:00Z. The request reads, in part: "This is NOT
authorization for spend, jobs, production changes, note changes or outside contact: design and estimates only."

**CANNOT AUTHORIZE:** any job, any spend, any change to v2 production or its pins, any note text, or any verdict.

**Production status (the request's last item; the director's answer, relayed 2026-12-15).** The LL5D debug rerun GO
is conditional on the cov2d restore install and Joseph's renewal. Nothing in this study touches it. This study changes
no byte of any v2 code set or launch package. It lives in `nd-unfolding/pv-ladder/`, which no ACTIVE or FROZEN row of
`login-pins.txt` names (re-checked for #2197 at origin/main 19469502; to re-check at the code PR's head).

**Exposure.** tier3-design is COVFIX-EXPOSED (DIR-RULING-TIER3-COVFIX-EXPOSURE-20261214). This addendum cites and uses
no COVFIX content, and none of its outputs go to the COVFIX lane or a COVFIX input. Coverage readouts (§5.5) stay inside
this lane.

## 1. Facts this design rests on (all from committed records)

| # | fact | source |
|---|---|---|
| F1 | Reco W is `sim_W` = `RecoW()`; reco q3 is `sim_q3`. They are the npz's reco W and q3 columns. | `nd-unfolding/unfold_nd_omnifold_unbinned.py:104-121` (EXTRA_AXES); `nn_dump_inputs.py:91-93` |
| F2 | Reco W² = (M̄+q0)² − q3² holds exactly, apart from the W² clamp, so **reco W is a deterministic function of reco (pT, p∥, q3)**. The max abs residual is 3.2e-7 MeV (sim) and 4.4e-8 MeV (data). The Q² clamp fired 0 times. | `stageF/methods/M4-W-RECORD.md`, "Reco check" |
| F3 | The W² clamp (W := 0 when W² < 0) fires for 316,227 of 20,498,013 passing sim rows (1.5 %) and 67,737 of 4,119,797 data rows (1.6 %). | same table |
| F4 | **Truth W is NOT an exact function of truth (pT, p∥, q3).** θμ is measured from a fixed beam axis tilted −58.87 mrad, and M is the struck-nucleon mass. Residual 68 % within about ±2 MeV; 0.25 % (weighted) change J W bin. W_pred is undefined for 49,754 events (0.15 %). | M4-W-RECORD.md Q1–Q2; note `sec2_datasets.tex` (sec:eavailw-axis) |
| F5 | `pvl_unfold.py --features` restricts **the same columns** at truth (MCgen) and reco (MCreco, data, template). | `pvl_unfold.py:14-16, 48-62, 128-137` |
| F6 | The pv-ladder arm e is configuration (e), s5e candidate R: deterministic LightGBM 100/8 with the Stay-Positive refinement 400/31, five iterations. It is the note's estimator for the sixteen-region result (the \EstMultiD row of Table tab:estimators-matrix). | `pvl_unfold.py:8-12`; note `sec_method.tex:102`, matrix row \EstMultiD |
| F7 | The sixteen regions R00–R15 are `h2_definition.py`'s reporting cells over the npz's fine cells. Fine-map sha256 (int32 LE) `930326a3a7c0852d4047b5468d8ea3b63d046b896e4a4de1557e29f95102e18c`, 16 reporting cells. | `nd-unfolding/pv-ladder/readouts/h2_definition.json`; note `sec2_datasets.tex:108` |
| F8 | In `of_inputs_5d.npz` the 1,474 undefined-truth-W rows (and 1,327 undefined-q3 rows) are pass_truth rows stored as the finite sentinel −9999. `fine_index < 0` keeps them out of every cell, but **they enter step 2's training as truth features at −9999**. | `state/sentinel-trace-20261210/README.md` §§2–4; `COSTING-v2-undefined-truth.md` §3 |
| F9 | The 1,474 W-group rows are ν_μ CC nucleus events: `mc_intType` QE 1,092, then codes 2 (190), 3 (133) and 8 (59). Experimenters' W² < 0. They are shares of two different weights: **5.55e-5 of the unfolded weight** (the OmniFold result), and **4.9e-5 of the simulated (prior) signal weight** (the CV `mc_truth_denom` tree after the `und:333-358` gate; this is the note's negative-radicand exclusion). They move no published bin by more than about 0.07 %. | unfolded: `COSTING-v2-undefined-truth.md` §0 and `sentinel-trace-20261210/README.md` §5 (MEASURED, `imd-query/run-20261210/VERDICT.md`); simulated: `2d-closeout/stageF/methods/M4-W-RECORD.md` Q2 (1,474 rows, "a 4.9e-5 weight fraction") and `docs/analysis-note/sec2_datasets.tex:91` |
| F10 | v2 treats them by option (a): exclude from the cells and disclose. That is the director's ruling of 2026-12-10 (no 5D signal-definition change, no catch bin). | sentinel-trace README "Director's ruling"; COSTING §4 |
| F11 | The generators' predictions use fixed M_n and **W = 0 when W² ≤ 0**; the analysis gives NaN (excluded). Under the analysis convention 29 (GENIE CV) and 37 (NuWro) events are NaN. The convention moves J-cell predictions by 0.13 % / 0.087 % median. | M4-W-RECORD.md Q3 |
| F12 | Configuration (e) is deterministic: `deterministic=True` + `force_row_wise`, no bagging or feature fraction, so the seed cannot change a tree. | #2197 readout 4 (`s5c_unfold.py:61-62`; `omnifold_nn_core.py:145-147`) |
| F13 | RS1 listed the W² clamp as mechanism K6, "NOT TESTABLE". | `OUTCOME-20261108-rs1-rounding-mechanism.md:45,77` |

F13 does not apply here. RS1 tested rounding mechanisms by jittering inputs, and the clamp has no jitter knob. This
study tests the clamp a different way, by replacing the clamped feature with the raw W² it was computed from (F2).

## 2. Arms (matched conditions throughout)

**Matched in every arm:** the same npz and bkg (`of_inputs_5d.npz` `07fccc1a…`, `bkg_dump.npz` `2addac8f…`, as #2197
§1), truth selection (pass_truth, including the F8 rows), reco selection (pass_reco), normalization (denom_nd, flux,
POT, nucleons), configuration (e) with estimator seed 42 and five iterations, the same reweights and ratios, and the
same readout cells: **the 16 regions (F7)**, plus the 109 J and 39 EW cells and the 205 (pT, p∥) projection, as in #2197.
The pv-ladder path has no cross-fitting folds (`train_frac=1.0`), so "same folds" means the single deterministic fit in
every arm. Every arm reports on the **stored truth W grid**. Only what the classifiers see changes.

| arm | truth (step 2) features | reco (step 1, data, template) features | the request's item |
|---|---|---|---|
| **A1** | pT, p∥, E_avail, q3 | pT, p∥, E_avail, q3 | (1) 4 inputs. #2197's L-5D-noW. |
| **A2** | pT, p∥, E_avail, q3, W | pT, p∥, E_avail, q3, W | (2) the current 5. #2197's L-5D-PV. |
| **A3** | …, W_der (truth formula, M̄) | …, W_der (reco formula, clamped) | (3) W derived solely from the other inputs |
| A3r | …, W (stored) | …, W_der (reco formula, clamped) | (3), the reco half alone: the equivalence control |
| **A4c** | …, W (stored) | …, **max(0, W²)** | the clipping isolation's reference |
| **A4** | …, W (stored) | …, **signed raw W²** | (4) signed, unclipped reco W² |
| A2-R | as A2, with the 1,474 W-group rows' truth W := 0 | as A2 | the 1,474-row retention scenario (§4), not an arm of the comparison |

**Derived features (computed in study code from the npz's own float32 columns).**
- **Reco.** Eμ = √(pT² + p∥² + mμ²) with mμ = 105.6583 MeV (as `GetEmu`). q0 is the positive root of
  q3² = Q² + q0², with Q² = 2(Eμ+q0)(Eμ−p∥) − mμ² (the note's eq. for Q²_reco; the Q² clamp never fires, F2). Then
  W² = M̄² + 2M̄q0 − Q² with M̄ = (1.5 M_n + M_p)/2.5. W_der = √max(0, W²). The same transform applies to MC reco, data
  and the background template.
- **Truth.** Eν = p∥ + √(q3² − pT²) (M4's physical root), q0 = Eν − Eμ, Q² = q3² − q0², and W² as above with M̄.
  - W_der is NaN where q3² < pT² (49,754 rows, F4), and for the 1,327 q3-sentinel rows (q3 = −9999).
  - NaN goes to LightGBM's native missing-value branch, and the record states this.
  - The 1,474 W-group rows get whatever the formula gives from their finite (pT, p∥, q3). The count of rows with
    W² < 0 is reported.
- **Control C-DER (fails closed, INCONCLUSIVE if it fails).** On MC reco and on data, the reco W_der must match the
  stored `sim_W` / `measured_W` to max abs ≤ 1e-3 GeV. The clamp indicator (W² < 0) must agree with (stored W == 0) on
  all rows except at most 1e-5 of them; float32 rounding near W² = 0 is the only allowed cause, and the count is
  reported. Both counts and the max are printed.

**Code change this needs (study-local).** F5 means one `--features` list cannot give A3r, A4c, A4 or A2-R. The code PR
adds per-level column specs and the declared transforms to `pvl_unfold.py`/`pvl_lib.py` (RUNGS gains truth and reco
feature tuples). A2's path stays byte-for-byte the current one (`cols is None`), checked by #2197's C1.

## 3. What each comparison isolates: TRAINING benefit vs new DETECTOR information

**By F2, no arm can add detector information at reco.** Reco W, max(0, W²) and raw W² are each a deterministic function
of reco (pT, p∥, q3), which every arm already gives the classifier. So any reco-level difference between arms is a
**training (representation) benefit**: the trees' ability to use a quantity they could, in principle, build from the
other inputs. New detector information would need a reco quantity outside σ(pT, p∥, E_avail, q3). None is in this
request, and none of these comparisons can show it. The only data-side probe here is the profile (§4.1), which reads
how well the simulation models the clamped population, not information content.

| comparison | what differs | isolates | expected |
|---|---|---|---|
| A3r vs A2 | reco W recomputed from the reco inputs | **nothing** (control: F2 says the two features are equal up to float32) | equal, within E-3 |
| **A1 vs A3** | an explicit W built only from the other inputs, at both levels | **the TRAINING benefit at fixed information.** A3's W_der carries no information A1's inputs lack. | the study's main training readout |
| A3 vs A2 (truth half) | truth W_der vs stored truth W | the **truth-level information** in W beyond (pT, p∥, q3): the ν-direction tilt and the struck-nucleon mass (F4). This is generator information, **not detector information.** | small (F4's 0.25 % J-bin change) |
| A1 vs A2 | #2197's comparison: both effects together | training + truth-level information | #2197 R1–R4 |
| **A4 vs A4c** | the clamp alone, reco only | **the clipping effect** (training/representation; the clamp discards W²'s sign and size for 1.5–1.6 % of rows, but those are still recoverable from (pT, p∥, q3)) | the clipping-isolation readout |
| A4c vs A2 | W vs max(0, W²): a monotone transform | representation only. Trees are invariant to monotone transforms up to LightGBM's histogram binning. | equal, within E-4 |
| A4 vs A2 | unclipped W² vs the clamped W | the request's arm (4), read through the two rows above | — |
| A2-R vs A2 | 1,474 rows' truth W −9999 → 0 | §4.2's retention scenario | ≤ the F9 share |

**A confound to disclose (F8).** A2, A3r, A4c and A4 train step 2 on the 1,474 W-group rows at W = −9999. A1 does not
see W, and A3 sees W_der in its place. So A1 vs A2 and A3 vs A2 also differ in how step 2 sees those rows. Their unfolded-weight
share is 5.55e-5 (F9). A2-R measures the size of that difference directly, so the confound is measured rather than
assumed small.

## 4. Diagnostics (before any unfold)

### 4.1 The negative-W² (clamped) events, data vs MC

Reads only (no unfold). Inputs: the npz's reco columns for MC and data. Interaction types come from the S1 dumps' `mc_intType`, the source
the IMD query read (`imd-query/run-20261210/`). S1's rows equal the npz's MCgen rows bitwise (S0-S1 C1, cited in the
sentinel-trace README §3), so the join is by global row index, as that query did.

- **Counts and shares:** clamped rows and weight, data vs MC at data POT, overall and per region (16), per J reco cell
  and per (E_avail, W) cell. Data/MC ratio of the clamped fraction per region, with Poisson errors.
- **Interaction types (MC):** `mc_intType` shares among clamped vs unclamped signal. The background template's rows are
  not in S1's dump, which is the signal sample (S0-S1 C1). Their types are reported only if a committed dump carries
  them, and otherwise are marked UNMEASURED.
  <!-- absence-ok: UNMEASURED is the label this study will print on a readout it cannot fill; it claims no result is missing -->
- **Kinematics:** pT, p∥, E_avail, q3 and raw W² for clamped rows, data vs MC, area-normalized and absolute.
- **Bin migrations (MC):** for clamped rows, the truth-region → reco-region matrix (16 × 16, plus unreported). The truth W
  distribution (J W bins) of rows whose reco W is clamped to the lowest bin. The fraction of each truth region's
  reco-passing signal that is clamped.
- **Influence:**
  - each region's reco-signal share from clamped rows;
  - the per-region shift A4 − A4c (from §5);
  - the step-1 per-event weight distribution of clamped vs unclamped rows in A2, A4c and A4 data unfolds. This needs one
    float32 per-event weight column per unfold (131 MB each), kept on pscratch.
- **Feeds §5:** the median truth W of MC rows whose reco is clamped (MC only, no data) fixes injection I2's centre
  before any unfold runs.

### 4.2 The 1,474 undefined-truth-W rows

What is already measured, not repeated (F8–F11): what they are (QE-dominated ν_μ CC with experimenters' W² < 0), their
weight, their effect on published bins, the v2 choice (exclude and disclose), and the cost of the alternatives
(COSTING §2).

What this study adds, without changing v2:
- **Masks.** Today they are pass_truth rows outside every cell (F8). Retaining them under the generators' convention
  (W := 0, F11) puts them in the lowest truth-W fine cell. Report which regions and J cells gain them, by count and prior
  weight. All of them, or how many, sit in the first W bin [0, 1.1) GeV is a direct count.
- **Normalization.** The denominator `denom_nd` comes from the truth tree's collector, which drops non-finite rows
  (`unfold_nd_omnifold_unbinned.py:383-386`; `nn_dump_inputs.py:96-97`), so these rows are outside it too (consistent
  today). Under retention they enter both the unfolded numerator and the denominator. Report the per-region
  change of the denominator and of the efficiency.
- **Generator comparisons.** The predictions already put W² ≤ 0 events at W = 0 (F11), while the measurement excludes
  them. So today's comparison has a convention mismatch on these rows. Report the per-region size of that mismatch from
  the generator samples (GENIE CV, NuWro: M4's 29 and 37 events, flux-fix weighted), and whether retention under W := 0
  removes it.
- **Reporting.** A2-R vs A2 per region gives what retention does to the unfolded result. It also bounds F8's training
  confound (§3).
- **What retention would NOT fix:** the experimenters' W is not the physical hadronic mass for these rows (COSTING §1).
  W := 0 is a convention, not a measurement.

## 5. Readouts per arm

All readouts are reported on the 16 regions first, then the 109 J and 39 EW cells. #2197's readouts 1–4 and R1–R4 stay
BOUND for A1 vs A2. The rules for the new comparisons below are **BOUND** by DIR-RULING-W-ADDENDUM-A1-20261215.

1. **Closure.**
   - Nominal: the noise-free, signal-only closure at r = 1 (#2197 readout 1), and the NuWro closure (pv-ladder's
     closure_nuwro).
   - **W-localized injections**, each a per-event truth weight on the closure truth, unfolded with the nominal prior. C3
     positive control on each: injected truth-pass mean factor ≥ 1.01.
     - I1: OUTCOME-20261013's Δ bump, +30 % Gaussian at 1.23 GeV, σ 0.15.
     - I2: +30 % Gaussian at the clamped population's MC truth-W median (§4.1), σ 0.10.
     - I3: +30 % Gaussian at 1.52 GeV, σ 0.10 (the 1.4–1.8 J W bin).
     - I4: the DIS tail, +20 % × min(1, (W − 2.2)/0.8) for W > 2.2 GeV.
   - Reported per injection: the W-marginal `bottom_line_ratio` (#2197 readout 2's instrument) and per-region residuals.
2. **Prior sensitivity.** The same three vertex reweights (GENIE+MEC, NuWro, GiBUU with its domain rule), as #2197
   readout 3, on data.
3. **Seed stability.** By F12 the seed changes nothing in configuration (e).
   - **The premise is tested, not assumed:** one extra unfold per arm at estimator seed 43 must equal seed 42 bitwise in
     `xsec_flat`. If it does not, that is a finding, and a 10-seed readout per arm becomes a declared follow-on.
   - The spread itself is measured with #2197 readout 4's rounding instrument (10 replicas, half-ulp float32
     perturbations, seeds 0–9; R4's bound for A1 vs A2).
4. **Convergence.** omnifold_loop keeps no per-iteration history, and the study does not edit it. So: nested
   deterministic runs at K = 1, 2, 3, 5, 8 (19 iteration-units ≈ 3.8 unfolds per input; on two inputs, 7.6 per arm). Reported: d_K = max over regions
   |x̂_K / x̂_K' − 1| between successive K, on the nominal closure and on data.
5. **Coverage (in-lane only).**
   - **Tier 1:** 100 Poisson pseudo-data per truth (tune v1 and NuWro closures), arms A1, A2 and A4 (plus A3 if E-3 or
     the A1/A3 readout shows a difference). Reported: per-region bias/σ_toy and the bias χ² over the 16 regions against
     the toy covariance.
   - **Tier 2 (only under the trigger below, and only with Joseph's explicit word, §7):** 50 bootstrap unfolds per toy
     for 100 toys, tune v1 truth, the same three arms. Reported: per-region empirical coverage of the 68 % interval.
   - **Tier-2 trigger (declared here, before any tier-1 toy exists).** Tier 2 runs only if tier 1 shows, for some pair
     of the tier-1 arms (A1, A2, A4, and A3 if included) on either truth, (a) or (b):
     - (a) some region with |bias_A − bias_B| / σ_toy > 0.5. Here bias is the mean over the 100 toys of x̂ − truth, and
       σ_toy is the larger of the two arms' toy standard deviations in that region.
     - (b) a bias χ² over the 16 regions (each arm against its own toy covariance, as reported above) that differs
       between the two arms by more than 4.
     - If neither fires, tier 2 does not run, and that is reported.
   - **Basis of the trigger** (computed by `w_addendum_a1_cost.py`):
     - One arm's 100-toy mean bias has standard deviation 0.1 σ_toy. A difference of two has at most 0.141 σ_toy (the
       value for independent toys; shared pseudo-data only lowers it). So 0.5 σ_toy is z = 3.54.
     - Toy noise alone gives 96 comparisons × 4.1e-04 = 0.04 expected triggers (16 regions × 3 pairs × 2 truths).
     - A 0.5 σ_toy bias moves a 68 % interval's coverage from 68.3 % to 62.5 %: 5.8 points. Tier 2's per-region
       binomial standard error on 100 toys is 4.7 points, so a smaller bias difference would sit below what tier 2
       resolves region by region.
     - (b) is the same 0.5 σ_toy scale spread over all 16 regions in the whitened basis (16 × 0.5² = 4). It catches a
       coherent shift that no single region shows.
   - Numbers only. No grade words in any summary that leaves this lane.
6. **v2-estimator test.** F6 already makes the readouts' estimator configuration (e). A further test runs A1, A2 and A4
   (nominal closure and data) through v2's own entry code at its deploy pin, on v2's inputs.
   - The columns are restricted by a study-local wrapper; no pinned file is edited.
   - Its C1 analogue: the A2 wrapper product must equal v2's own product bitwise.
   - Feasible. It needs the fs4 code owner's read and fs4's fence, and it runs only after v2 production's fetches.

**BOUND rules for the new comparisons (DIR-RULING-W-ADDENDUM-A1-20261215):**
- **D (the rounding floor).** D_X is arm X's rounding-replica p95 spread, with #2197 readout 4's instrument: the 95th
  percentile, over the 16 regions and 109 J cells, of the standard deviation of x̂ over X's 10 replicas divided by x̂.
  The director: "A bare 1e-4 can fail on float32 noise alone", and the rules should not report a finding that is really
  the rounding floor.
- **E-3 (A3r ≡ A2):** max over the 16 regions and 109 J cells of |x̂_A3r / x̂_A2 − 1| ≤ max(1e-4, 2·D_A2), on nominal
  closure and data. If it fails, it is reported as a finding ("the derived feature is not equivalent at reco"), not a
  verdict.
- **E-4 (A4c ≡ A2):** the same with ≤ max(1e-3, 2·D_A2). LightGBM's histogram bins are quantiles, so they move slightly
  under W → W².
- **CLIP (A4 vs A4c), two-sided:** "the clamp matters" if any of #2197's R1–R3 summaries (median/p90 of |b|, the I1–I4
  bottom-line ratios, the prior-shift h) differ by more than max(10 %, 0.002 absolute, 2·D) in EITHER direction, with
  D the larger of D_A4 and D_A4c. Otherwise "the clamp does not matter at this precision". The question is whether
  clipping changes anything, not whether one side is better. This is R3's shape in DIR-RULING-W-ABLATION-PREREG-20261214
  (ratio slack 10 %, absolute floor 0.002), plus the 2·D rounding floor that E-3 and E-4 use, so no comparison reports
  rounding noise as a finding (the director's corrected binding, 2026-12-15). Correction: the director's earlier
  "max(10 %, 5·D + 0.002)" was a misreading of R3, whose "the 5D arm's + 0.002" (#2197's W-ABLATION-DECLARATION.md:76
  at f60abebe) names the 5D arm, not 5·D.
- **TRAIN (A1 vs A3):** #2197's R1–R4, with A3 in A2's place (BOUND as proposed).

## 6. Order

1. **Code PR, then tests and mutants.** Fleet, under an ops slot; baseline with a skip census first. Then LR's owner
   read. (§5's rules are already bound.)
2. **§4 diagnostics.** Reads only.
3. **Clipping isolation FIRST** (the request): A2, A4c and A4 on data, both closures and I1–I4. Then CLIP and E-4 are
   read before anything else runs.
4. **The rest of the core set:** A1, A3, A3r and A2-R, plus every arm's priors, seed check, rounding replicas and
   convergence.
5. **Coverage tier 1**, then tier 2 only if §5.5's trigger fires and Joseph gives his explicit word (§7).
6. **The v2-estimator test,** after v2 production's fetches.

Every NERSC step reads the cov2d-protected `of_inputs_5d.npz`. So it needs a cov2d window with this lane's job families,
cov2d's fence, a director GO, and a status check at submit + 10 min. Per DIR-RULING-W-ABLATION-STUDY-20261214 it sits
behind set-A, C-SAMECODE, S3 and the CN/FT campaign.

## 7. Cost (hours: machine, gates, waiting)

**Bases (MEASURED):**
- **GPU:** one configuration (e) unfold is 0.028559 GPU node-h on `seconds_unfold`, packed 4 × 32 on a GPU node's 128 CPUs (the tasks ran on the CPUs; the node is billed in GPU node-h)
  (`state/gpu-timing-20261023/REPORT.md:22-23,70`). Step wall is 507–528 s, so **0.0367 GPU node-h per unfold** is used here.
- **CPU:** J5 ran five concurrent L-5D-PV unfolds on one node in 811 s, 0.2253 node-h (pv-ladder REPORT §8, LEDGER
  job 60206336): **0.0451 CPU node-h per unfold**. S1's denser packing measured 0.0228.

**Unfold counts:**
- All figures below are computed by `w_addendum_a1_cost.py` from these counts; its `--check` fails if this section
  disagrees.
- Per arm, the core set is 28.6: data 1 + 2 closures + 4 injections + 3 priors + 10 rounding + 1 seed check + 7.6
  convergence (3.8 on each of the nominal closure and data, §5.4).
- 6 arms (A1, A2, A3, A3r, A4c, A4) = 171.6, plus A2-R (2) and C1 (1): **174.6.**

| block | unfolds | GPU node-h | machine wall | lane-hours (gates) | waiting |
|---|---:|---:|---|---|---|
| Code, tests, mutants | — | — | mutants ≈ 1.5 h on the fleet | 12–16 code + tests; LR read 2–3 | ops slot; LR queue; director binding |
| §4 diagnostics | 0 | 0 (≈ 0.1 CPU, one debug job, as pv-ladder prep's 0.0883) | ≈ 10 min | 3 | window + GO |
| Step 3, clipping isolation | 21 | 0.77 | 6 batches × 528 s ≈ 53 min on 1 node | 2 | window + GO; queue (UNMEASURED) |
| Step 4, rest of the core set | 153.6 | 5.64 | 39 batches ≈ 5.7 h on 1 node, 1.5 h on 4 | 4 | as above |
| Coverage tier 1 | 600 | 22.0 | 150 batches ≈ 5.6 h on 4 nodes, 1.5 h on 16 | 3 | as above |
| Coverage tier 2 (only under §5.5's trigger) | 15,000 | 550.5 | 3,750 batches ≈ 17 h on 32 nodes | 4 | trigger; **Joseph's explicit word**; allocation; GO |
| v2-estimator test | 6 | 0.22 | 2 batches ≈ 18 min | 4 (wrapper + identity check) | fs4 fence; after v2 fetches |
| **Total without tier 2** | **780.6** | **28.6** | | **≈ 30–35** | |
| **Total with tier 2** | **15,780.6** | **579.1** | | **≈ 35–40** | |
<!-- absence-ok: UNMEASURED labels the queue-wait cost term, for which this addendum uses no figure; it claims no result is missing -->

- **CPU alternative** for the core set: 174.6 × 0.0451 = 7.9 CPU node-h. Coverage tier 1 on CPU: 27.1.
- **Coverage tier 2 needs Joseph's explicit word before it runs**, even if §5.5's trigger fires: his request reserved
  spend ("This is NOT authorization for spend"). Every other block runs under the usual director GO and a cov2d window.
- **Waiting is the dominant term.** This addendum uses no queue-wait figure for these qos, so it claims none. The order
  in §6 puts every NERSC step behind four other items.
  <!-- absence-ok: a scoping statement about this estimate's own inputs, not a claim that a measurement does not exist -->
- None of this changes v2 production's own budget.

## 8. What this addendum does not do

- It changes no v2 code set, input, pin or launch package, and no note text.
- It does not reopen the 1,474-row choice (F10). §4.2 only describes what retention would mean.
- It claims no verdict. The verdict wording stays #2197's (NOT WORSE / WORSE on <list> / INCONCLUSIVE) for A1 vs A2.
  The new comparisons use the rules §5 binds.
