# Declaration and prereg: the matched W-ablation study (tier3-design, 2026-12-14)

**BOUND by DIR-RULING-W-ABLATION-PREREG-20261214** (the director, on this file at `e0b8545e`). The binding fixed readout 4
and the tolerances below before any code or run.

Under DIR-RULING-W-ABLATION-STUDY-20261214. That ruling followed S19: v2 stays 5D and the LL5D GO is not blocked.

**What this study is.** It asks whether OmniFold's classifiers do at least as well WITHOUT truth/reco W as an input,
when W is still reported from the pushed weights. It is a study only:
- the new rung lives in `nd-unfolding/pv-ladder/pvl_lib.py` RUNGS;
- nothing in a v2 code set or launch package changes;
- pv-ladder is not in `login-pins.txt` (re-checked at origin/main 19469502, 2026-12-14: no ACTIVE or FROZEN row names it).

**CANNOT AUTHORIZE:**
- switching any version to four inputs;
- any claim or note text;
- any change to a v1/v2 number.

A "NOT WORSE" verdict is only the evidence a later version's decision would cite. That decision is Joseph's/the
director's.

**Exposure.** tier3-design is COVFIX-EXPOSED (DIR-RULING-TIER3-COVFIX-EXPOSURE-20261214). This study cites and uses no
COVFIX content. None of its outputs goes to the COVFIX lane or any COVFIX input.

## 1. Arms (one new rung; everything else is L-5D-PV's J5)

| arm | rung | npz axes | reweight axes | classifier features |
|---|---|---|---|---|
| 5D | L-5D-PV (exists) | pt, pz, eavail, q3, W | the same five | the same five |
| 4D+W-reported | **L-5D-noW (new)** | pt, pz, eavail, q3, W | the same five | **pt, pz, eavail, q3** |

- **The only difference** is `--features`, through `pvl_unfold.py`'s existing path (:14-16; enforced at :128-133). The per-event weights are
  still histogrammed on the full five-axis fine grid. So W is reported, and only the conditioning changes.
- **Arm e** for both: s5e candidate R, deterministic LightGBM 100/8, Stay-Positive refinement 400/31.
- **Inputs:** the same npz, bkg, ratios and seeds as L-5D-PV's J5. They are pinned by the sha256s in pv-ladder
  DECLARATION §1's L-5D-PV row: `of_inputs_5d.npz` `07fccc1a…`, `bkg_dump.npz` `2addac8f…` (J5 = job 60206336, REPORT).
- **Identical cells for every readout:**
  - the 109 supported J cells;
  - the 39 EW cells;
  - the projection onto the 205 (p_T, p_∥) cells.

  The cell sets are taken from the 5D arm's pilot record and applied unchanged to the 4D arm. So S19's Limit 2 (different
  headline cells per rung) does not arise.

## 2. Controls (a failure makes the study INCONCLUSIVE, never a verdict)

- **C1, integrity.** The L-5D-noW code with `--features all` reproduces the committed L-5D-PV nominal product to max
  relative difference < 1e-5 over the 109 J and 39 EW cells, as pv-ladder §3.1.
- **C2, the restriction binds.** Every 4D-arm estimator records `n_features_in_ == 4` in the `estimator_config`
  record. Every 5D-arm estimator records 5.
- **C3, positive control** of the injected bump (readout 2): the injected truth-pass mean weight factor is ≥ 1.01, as
  OUTCOME-20261013.

## 3. Readouts and prereg rules (written before any run; BOUND by DIR-RULING-W-ABLATION-PREREG-20261214)

Notation: x̂ = unfolded, x_T = truth. b_c = x̂_c / x_T,c − 1 per cell. Summaries are over the 109 J cells unless named.

1. **Nominal closure.** The noise-free, signal-only closure at r = 1, pv-ladder §3.2's closure floor, for each arm.
   - Reported: median, p90 and max |b_c| over the J cells and over the EW cells.
   - Rule R1 (BOUND as written): the 4D arm's median and p90 |b| are each ≤ 1.10 × the 5D arm's, or ≤ the 5D arm's + 0.002 absolute,
     whichever is larger.
2. **Injected W bump.** OUTCOME-20261013's bump (+30 % Gaussian in truth W at 1.23 GeV, σ 0.15 GeV), applied as a
   per-event truth weight to the closure's simulated truth. Both arms then unfold with the nominal prior
   (`pvl_unfold.py --closure`).
   - **The OUTCOME instrument:** the W-marginal `bottom_line_ratio` (`2d-unfolding/uq/bottom_line_test.py`), feature bins
     = |injected| above the injected RMS.
   - Reported: the ratio for each arm, and the joint (E_avail, W) residuals in the EW cells (descriptive, as OUTCOME's
     "not citable" list).
   - Rule R2 (BOUND as written): both arms ≤ 0.20 (OUTCOME's threshold), AND 4D ≤ 5D + 0.02 (OUTCOME's own distance to its threshold).
   - Note: neither arm is OUTCOME's estimator (production lgbm, 5 iterations), so OUTCOME's 0.180 is context, not a
     reference.
3. **Prior variation, same reweights.** The SAME three vertex reweights (GENIE+MEC, NuWro, GiBUU, pv-ladder §2.2, with
   GiBUU's domain rule) are applied to both arms.
   - Per vertex: the shift s_k,c = x̂_k,c / x̂_nominal,c − 1.
   - Reported: |s| median, p90 and max per vertex, and h_c = max_k |s_k,c| (median, p90, max), as pv-ladder §4.
   - Rule R3 (BOUND with R1's absolute floor): the 4D arm's h median and p90 are each ≤ max(1.10 × the 5D arm's, the
     5D arm's + 0.002). The readout is deterministic, but h can be small, and then a bare ratio would be decided by
     differences of no practical size.
   - Note: a 4D arm that moves LESS under prior variation is not worse here, because prior dependence is the cost being
     measured.
4. **Stability: rounding stability in place of seeds (ACCEPTED by the binding).** The study ruling's readout 4 was "seed
   stability, 10 seeds per arm".
   - In this configuration the seed changes nothing. `config_params("deterministic")` sets `deterministic=True` and
     `force_row_wise` (`nd-unfolding/s5c_unfold.py:61-62`). The estimators set no bagging or feature fraction
     (`omnifold_nn_core.py:145`), so `random_state` (:146-147) cannot change a tree. The internal records already say the seed term
     is zero in this configuration (the internal records document, section "Statistical methods and validation
     protocols"; `records_noteapp_statmethods.tex:62`).
   - 10 seeds would therefore give zero spread by construction.
   - **Bound:** the note's rounding-stability instrument instead (App. A; `appD_reproducibility.tex:29`). Make 10 replicas
     per arm, each perturbing the stored data inputs by up to half a float32 ulp with fixed declared seeds 0–9. Report
     the per-cell spread (sd/σ_stat) median, p90 and max.
   - Rule R4 (BOUND, changed from the proposed 1.10×): the 4D arm's median and p90 of sd/σ_stat are each
     ≤ max(1.5 × the 5D arm's, 0.10).
   - Why 1.5 and 0.10: a per-cell sd from 10 replicas has a relative sampling error of about 1/√(2·9) ≈ 0.24. So a
     ratio of two such sds scatters by about √2 × 0.24 ≈ ±0.33 at 1σ, and 1.10× would fail on noise alone. The
     0.10 σ_stat floor means "negligible against the statistics" in both arms.

**Verdict:**
- **NOT WORSE:** C1–C3 pass and R1–R4 all hold.
- **WORSE on <list>:** the controls pass and at least one rule fails.
- **INCONCLUSIVE:** any control fails, or any run is missing. A missing input never permits a substitute.

Each readout is also printed with its numbers, whatever the verdict.

**Why 1.10 (R1–R3):** a tolerance is needed because "at least as good" with zero slack is decided by noise-free
differences of no practical size. 10 % of the 5D arm's own figure is the smallest ratio visible on a
three-significant-figure readout. R1 and R3 also have the 0.002 absolute floor. R2 keeps OUTCOME-20261013's 0.20 and
+0.02. R4 is 1.5× with a 0.10 floor, for the sampling reason above. All four were bound before any run.

## 4. Code and tests (no run before the binding)

- `pvl_lib.RUNGS["L-5D-noW"] = (AXES5, AXES5, ("pt", "pz", "eavail", "q3"))`.
- The injected-bump weight goes in as a pvl-ratio-compatible per-event factor, with tests and a mutant set (fleet, under an ops slot, baseline with a skip census first).
- The pv-ladder suites `test_pvl.py` and `test_pvl_proj1d.py` must stay green. If the run touches `tasks.tsv` or
  `sbatch_pvl.sh`, a new sha goes to the director.

## 5. Compute and window

- (1)–(4) ≈ 0.5–1 CPU node-h for 2 arms, from the PV ladder's 1.2611 CPU node-h in all (REPORT) and the injected
  closure's 37.6 min on 52 CPUs for 2 arms (OUTCOME-20261013). Plus 20 rounding replicas ≈ 20 × the nominal unfold
  time; the pilot measures it.
- It reads of_inputs_5d, which is cov2d-protected. So it needs a cov2d window, cov2d's fence and a director GO.

## 6. Order

It sits behind the set-A GO request, C-SAMECODE, S3 and the CN/FT campaign (DIR-RULING-W-ABLATION-STUDY-20261214).
This declaration is due 15T12:00Z. The binding, the code and the run follow in that order.
