# Limitations of the one-measurement plan: what it fixes, what it could fix, what no rerun removes (2026-12-07)

**By** limitation-resolver (Claude Opus 5.5), at the director's request of 2026-12-07 ~20:50Z. The request followed
Joseph's question "shouldn't we try to iron all of the possible limitations out?". Paper only: 0 node-h, no NERSC
contact. No result file was opened; only records, the note's TeX and the code that the records cite.

**At** main `54d8374f`. The note's TeX on main (`docs/analysis-note/`) is byte-identical to the Overleaf head
`7dbe5cbb` that the codex read used. All seven files were compared by sha256: main_note, sec2–sec6 and appD. So the
read's line numbers hold on main, and every note line below was re-opened on main.

**CITABLE FOR:**
- where each limitation is stated in the records;
- which ones the plan as written removes;
- what each fix would cost under the estimate rule, with the record that prices it or "not on record".

**NOT CITABLE FOR:**
- any physics claim;
- a decision. Every status and every "yes/no" line is this lane's proposal. Joseph chooses what to fix.

## The plan under review

These are the director's words of 2026-12-07 and the plan as the codex read's prompt states it
(`reads/codex-limits-read-20261207/prompt.txt`):

1. ONE reported measurement, the five-observable result; the 2D-only result becomes a cross-check.
2. Per-event weights saved for every data-side unfold. That is about 1,000 statistical replicas plus every systematic
   unfold.
3. Every pseudo-experiment is rerun:
   - the 8,545 F0 closure toys;
   - the LL5D like-for-like toys;
   - about 2,000 more for joint coverage at 205 muon bins.

   Each pseudo-experiment also writes a histogram on a union muon grid holding both our pT edges (0.07/0.33/0.47) and
   MINERvA's (0.075/0.325/0.475). Pseudo-experiment per-event weights are not stored; they can be regenerated from the
   seeds.
4. Control: a same-seed rerun must reproduce its saved fine-grid result exactly.
5. Closure and coverage are declared at three sets of binnings:
   - the 16 cells;
   - the 205-bin fine muon grid;
   - the five 1D projections.
6. Per-fine-bin support information is published.
7. Inputs that exist only on scratch are copied to permanent storage.

## Cost basis (the estimate rule: machine and node-hours; lane-hours; waiting on Joseph)

- **B1, per unfold, measured.** 0.0236 CPU node-h per unfold (`S1-REPORT.md:8,145`: 256 unfolds took 6.04167 node-h).
  The prompt's 0.036 node-h per replica on GPU is **not on record**.
- **B0, the plan's own pricing.** `ensemble-20261207/ENSEMBLE-DECLARATION.md` (DRAFT FOR BINDING, commit f792d67f, not on main) §4 (:166-186). It gives:
  - the rates of record: a data unfold on a GPU node's CPUs at 0.028559 GPU node-h (`state/gpu-timing-20261023/REPORT.md:22`,
    bitwise for all 16 products, :30, as B0 cites them); A7 `s5p_nullexp` at 0.0250 CPU node-h per product; LL5D `ll5d_b` at 0.0305;
  - EST totals: (A) 1,310 capture unfolds at N = 1,000 = 37.4 GPU node-h; held-out-tune replicas 2N = 57.1;
    (B) 10,207 pseudo-experiment reruns ≈ 291.5, an assumption until the pilot measures the GPU-account rate;
  - the CPU account at 86.4 node-h at the 12-05 read, so the plan runs on `m3246_g`.
- **B2, per toy, measured.** 0.0305 node-h per LL5D product (B0, from `fd/receipts-ll5d/bulk/run/sacct-bulk-utc.txt`).
  So a 300-toy truth costs 9.2 node-h (my arithmetic).
- **B3, generator truths, measured.** GENIE v3 truth samples for G18 and AR23, with their 42 product unfolds, cost
  1.3275 node-h in all (`FD-F1-REPORT.md:143`). The gevgen job alone took 0.31 (`:136`).
- **B4, the FDBIAS bias term, priced.** A3 is priced at 207.94 node-h (`fd/fdbias-v2-20261130/AMENDMENT-A-DRAFT-20261202.md:384`).
  It runs on GPU because the CPU balance the director reported (about 141.6) is below that (`:398`).
- **B5, per-event storage, my arithmetic.**
  - Each weight vector covers the 32,849,103 truth-selected simulated events (`appD_reproducibility.tex:28`;
    `sec3_strategy.tex:12`). At float32 that is 131.4 MB per unfold.
  - 1,242 data-side unfolds come to 163.2 GB. The data-side count is 1,000 bootstrap, 1 CV, 175 universes, 10
    lateral endpoints, 12 C_resp, 38 C_PL,5D and 6 model-spread unfolds, from `release-finegrid-20261207/RELEASE-TOTALS.tsv`;
    the 80 seed files are dropped, see A9. The prompt says about 172 GB.
- **The base campaign, my arithmetic.**
  - 1,242 data-side unfolds;
  - 10,207 existing pseudo-experiments (RELEASE-TOTALS: LL5D 1,200 + 454 + 8; F0 8,545);
  - 2,000 new toys;
  - total 13,449 unfolds.
  - Cost: 317 node-h at B1 and 484 at the prompt's 0.036. B0's EST is 386.0 GPU node-h for (A), the held-out-tune
    replicas and (B). The 2,000 new joint-coverage toys add 61.0 at B2, for 447 (my arithmetic). Joseph's decision of
    2026-12-07 quotes the lane's earlier estimate of about 320 CPU node-h and 0.8–1.4 TB
    (`DECISION-20261207-joseph-fine-grid-replica-release-scope.md:49`).
  - The CPU balance cannot carry it. GPU (m3246_g) or Delta needs a reproducibility test (Joseph, 2026-11-29 and
    11-30; `AMENDMENT-A-DRAFT-20261202.md:396-397`).
- **Lane-hours** are my estimates, not measured, unless a record is named. The reference times measured on 12-07
  (in the estimate-rule memo) are: a code PR with gates, median 1.2 h from review to merge (maximum 4.5 h); a decision
  record, about 1 h; a NERSC GO to a verified result, about 20 min.

**Status words.**
- RESOLVED: the plan as written removes it.
- PARTLY: the plan removes part of it, and the rest is stated.
- FIXABLE: a stated fix outside the plan as written.
- INHERENT: no rerun or design removes it, with the reason.

**Belongs** says whose limitation it is:
- **5D**: the five-observable result.
- **2D**: the 2D-only result. It leaves the paper when 2D becomes a cross-check.
- **both**.

The **Joseph line** is one yes/no question per fixable or partly fixed row.

## A. The codex read's 17 rows, verified on main

The read is `reads/codex-limits-read-20261207/report.txt` (sha256 `0d132744…`; prompt `5776750f…`). Its verdict:
**the plan does not resolve the note's joint bias, undercoverage and numerical instability; per-event replicas give
access to propagated uncertainties in new binnings.** I agree. Every row's lines were re-opened on main. Where my
status differs from the read's, both are given.

| # | Limitation | Note lines on main (verified) | Status (read → mine) | What remains, the fix, its cost and record | Belongs | Joseph line |
|---|---|---|---|---|---|---|
| A1 | The 5D release gives central values only; the muon headline is a separate result | sec3_strategy:33-34; sec5_xsec:159; appD_reproducibility:25-28 (the per-event weights are CV only) | RESOLVED → RESOLVED for access | Per-event weights for all 1,242 data-side unfolds let a user form the propagated covariance in any binning that is a union of events. "Propagated" is not "validated" (A3). Cost: in the base. 1,000 replicas take 23.6 node-h at B1; the read's 36 node-h uses the prompt's unrecorded 0.036. Storage 131.4 GB for the replicas (B5). | 5D | Save per-event weights for all ~1,242 data-side unfolds (1,000 bootstrap replicas)? |
| A2 | The 2D result's shifted-edge error bars are borrowed; all closure uses our grid | sec5_xsec:11-18,159; sec4_closure:9 ("All closure and coverage tests use our analysis grid") | PARTLY → PARTLY | The union histogram gives exact projections onto both grids. The plan's item 5 declares only our 205-bin grid, so MINERvA's grid must be declared too, or nothing grades it. Cost: 0 node-h beyond the base; 1–2 lane-h in the declaration. The old 2D benchmark keeps its caveat. | 5D (the 2D part leaves) | Declare closure and coverage on MINERvA's published grid as well as ours? |
| A3 | Joint undercoverage; coherent offsets; bins, projections and integral unvalidated; the 2D statistical term has no separate test; no bias term | sec3_strategy:79 (tab:validity), 230, 299; sec4_closure:15-22, 78-83; sec5_xsec:118-131; sec6_conclusions:21. Values on main: 16 cells contain the truth in 1–14 of 300 draws; 2D in 0 of 300 at both tunes; 2D bias alone χ²/ndf 13.5 and 21.8 | FIXABLE → PARTLY FIXABLE | **The rerun alone reproduces the failure:** same estimator, same covariance. Fix, in three parts: **(a)** the FDBIAS v2 bias term (B4: 207.94 node-h priced; held until a general amendment is bound, `DECISION-20261207-fdbias-a7nuwro-coverage-fail.md` rulings 5-6). **(b)** Toys that draw every block the covariance holds (A4). **(c)** Grading on fresh truths not used to set the inflation or the bias term (sec3_strategy:299: the inflation is fitted at the same two tunes it is graded at). Costs: (a) B4; (b) inside the base; (c) about 9.2 node-h per 300-toy truth at B2, plus B3 for each new GENIE v3 truth. Lane-hours not on record; my estimate 30–50. **Success is not assured:** Amendment A states that the bias term does not guarantee coverage of span(s_j) (`AMENDMENT-A-DRAFT-20261202.md:148-149`). | both (the 2D part leaves) | (a) Finish and include the FDBIAS bias term? (b) Grade coverage only on truths not used to build the covariance? <!-- absence-ok: restates the cited record's own statement, quoted or paraphrased in this row --> |
| A4 | The sum of blocks assumes linearity and zero cross-block correlations; learner, regularization and response omitted | sec3_strategy:230 ("assumes zero cross-covariances … and a linear response"), 286, 294-299; sec4_closure:78 (toys omit run-period, energy-response and n/p transport) | FIXABLE → PARTLY FIXABLE | Toys that draw all blocks together test additivity in the declared binnings. Today's toys already draw statistics, flux, interaction and detector weights jointly (sec4_closure:78). Adding run-period, C_resp and transport, as surrogates or event weights, costs about 0 extra node-h inside the base; 4–6 lane-h. A learner-family term is **not on record**. FD-STAB's cross-fitting and regularization probe read NONE_PASS for stability (`OUTCOME-20261105-fd-stab-none-pass.md`). The block model itself stays a model (INHERENT). | both | Should every coverage toy draw every block in the covariance (run-period, C_resp, transport added), with additivity tested? |
| A5 | Run-period step: cause unknown; possible pooling bias; the term is post hoc and holds by construction | sec3_strategy:268-275, 305-307; sec6_conclusions:21-23; appD_reproducibility:122-123 ("containment holds by construction") | FIXABLE → INHERENT (cause, post hoc term) + FIXABLE (scale check) | The data have been seen (FD-1B-DECLARATION.md:32), so no rerun makes the term prespecified. The scale check that sec6_conclusions:21 asks for can be declared: independent period controls and paired before/after tests. Period unfolds cost about 0.024 node-h each (B1). A period-aware estimator is **not on record**. 4–8 lane-h. | both | Run a declared, paired run-period scale check? |
| A6 | Marginal, rate and quadrant agreement can hide joint bias; the (E_avail, W) injection fails locally | sec4_closure:28, 36-52 (W marginal meets its criterion; joint peak cells 2.2–9.4% low at :38); sec5_xsec:157; sec6_conclusions:15, 32 | PARTLY → PARTLY | The plan's binnings (16 cells, muon grid, 1D projections) include no hadronic joint projection. Fix: declare (E_avail, W) and the other hadronic pairs, and rerun the injection closures. Noise-free closures cost about 0.024 node-h each (B1); 3–5 lane-h. The W failure is INHERENT to the inputs: reconstructed W is fixed by the other inputs (sec6_conclusions:15). | 5D | Add the joint (E_avail, W) and other hadronic 2D projections to the declared closure binnings? |
| A7 | Prior retention; shape-only priors give no bias bound; missed-event transfer unvalidated; classifier attribution tentative | sec3_strategy:12, 283; sec4_closure:44-57 (ρ 0.125 and 0.179; "No tested change … brings either bias below the criteria", :56); sec6_conclusions:17, 29 | PARTLY → mostly INHERENT for this estimator | Retention is a property of the estimator and its inputs: no tested change of inputs, capacity, statistics or iterations removed it (sec4_closure:56; `KNOWN_ISSUES.md` 77). Fixable part: a declared acceptance-transfer closure. About 9.2 node-h per 300-toy truth at B2 (my arithmetic); 6–10 lane-h. Its size enters the bias term (A3a). | both | Run a declared missed-event (acceptance-transfer) closure test? |
| A8 | IBU and OmniFold disagree, and neither wins across truths; full-sample training; fixed regularization | sec3_strategy:12, 286; sec4_closure:61-65 ("The reported covariance excludes this algorithm dependence"); sec5_xsec:39 (2D) | FIXABLE → PARTLY | Cross-fitting is on record (FD-STAB B2, 2-fold): 0.53/4.22 against a 0.3/1.0 bar, worse at three truths (`OUTCOME-20261105-fd-stab-none-pass.md`). An algorithm term, IBU against OmniFold on the declared binnings, can be reported beside the covariance. Its price is **not on record**; IBU is binned and cheap, my estimate under 5 node-h; 4–6 lane-h. Which method is closer stays INHERENT: the tests show it depends on the truth (sec4_closure:61). | both | Report an IBU-vs-OmniFold algorithm term beside the covariance? |
| A9 | Rounding tolerances failed; averaging worsened closure; deterministic seeds give zero spread | sec3_strategy:266 (2D seed term), 294; sec4_closure:72 (median 0.80, max 1.43 stat σ; at most 0.054 of the reported σ); appD_reproducibility:135-136 | FIXABLE → PARTLY FIXABLE | A candidate is on record. RS1 found that a tie-preserving jitter removes the spread (K1) and that the refinement alone is a sufficient entry (K5), on one GiBUU-like pseudo-experiment (`OUTCOME-20261108-rs1-rounding-mechanism.md`). It is not adopted, and the estimator change is not priced (**not on record**; FD-STAB's probe was projected at 4.804 node-h at that scale, CATALOG.md:517). Any estimator change needs recovery and rounding retested before the rerun. The zero seed spread is INHERENT to the deterministic configuration (`release-finegrid-20261207/README.md:227-234`). Drop the 80 seed unfolds (saves 1.9 node-h). | 5D | Declare and test a stabilised estimator (tie-preserving inputs) before the rerun? |
| A10 | Closure is detector-conditioned and specific to shape and amplitude; one-period signal tests; accepted-signal extrapolation; background checks limited | sec3_strategy:94, 178-206; sec4_closure:9-13 ("use the same detector simulation"), 41-44, 83 | PARTLY → PARTLY | One simulated detector is INHERENT. Fixable part: draw C_resp and transport in the toys (A4). Add a recoil-energy-scale band, which the hybrid tests lack (sec3_strategy:83): 2 shifted unfolds, about 0.05 node-h at B1; 4–8 lane-h. | both | Add a dedicated recoil-energy-scale band? |
| A11 | Observable definitions: fiducial cuts, calorimetric proxies, omitted species, the pion convention, W redundant, invalid radicands | sec2_datasets:21-28, 51-97; sec5_xsec:54 | INHERENT → INHERENT, except one item | The charged-pion constant is FIXABLE in the rerun: Joseph decided 139.57 MeV for v2 (`DECISION-20261130-joseph-eavail-139-for-v2.md`; EAVAIL139 is in production under its own bindings). It costs nothing extra if the rerun starts from those products, but it orders the campaign after them. | 5D | Start the rerun from the 139.57 MeV E_avail products? |
| A12 | Unsupported boxes, migration, finite sample, overflow, completeness | sec2_datasets:103-111; sec3_strategy:59 (19 of 224 muon cells unreported); appD_reproducibility:28 (2,801 events outside), 77 | PARTLY → PARTLY | The plan's item 6 covers support (`README.md:256-261`: never applied to single fine bins). Add masks, flows and migration diagnostics. One read job, my estimate ≤ 0.5 node-h; 3–5 lane-h with its fence and GO. | 5D | Publish per-fine-bin support, masks and migration diagnostics? |
| A13 | The comparison with MINERvA shares its inputs; no cross-covariance; ill-conditioning | sec3_strategy:256-262, 281; sec5_xsec:36-41, 159 | PARTLY → PARTLY | The dependence is INHERENT. A calibrated difference test needs MINERvA's matched universes, which are **not on record**. Asking for them is outside contact, which is Joseph's act. | both | Ask MINERvA for matched universes? (outside contact: Joseph's) |
| A14 | Unexplained flux gap, muon shape, high-momentum tracks and low-recoil excess; the low-recoil benchmark has different cuts | sec2_datasets:12-17, 37; sec5_xsec:11, 24, 36-39, 65, 85; sec6_conclusions:23 | FIXABLE → FIXABLE as investigation, not by the rerun | Whether an investigation explains them is **not on record**, nor is its cost. | both | Open an investigation of the three unexplained features (outcome not guaranteed)? |
| A15 | Legacy 3D/4D and purity results lack covariance and recovery; regional shares omit blocks; generator comparisons are descriptive | sec3_strategy:37, 61, 79-83; sec5_xsec:105, 163, 172-184; appD_reproducibility:77 | PARTLY → PARTLY | Per-event replicas give 5D projections a propagated covariance; calibrating it is A3. The legacy results stay descriptive or leave: a scope choice, 0 node-h. | both | Remove the legacy 3D/4D/purity results from the paper, or keep them labelled descriptive? |
| A16 | Hybrid generator tests: null rejection unmeasured; no recoil-scale variation; target and energy mismatch; joint power unestablished | sec3_strategy:83; sec5_xsec:172, 190; sec6_conclusions:21 (each rejection is also found in a matched coarse projection) | FIXABLE → FIXABLE (null, recoil) + INHERENT (joint power) | Null and power ensembles: **not on record**; my estimate 9–20 node-h at B2; 6–10 lane-h. Recoil band: A10. Target: `KNOWN_ISSUES.md` 97. Energy domain: GiBUU stops at E_ν ≈ 20 GeV (`KNOWN_ISSUES.md` 82). The post hoc check already found no rejection beyond coarse projections. That is a statement about the information in the inputs, which no rerun changes. | 5D | Measure the hybrid tests' false-rejection rate with a null ensemble? <!-- absence-ok: restates the cited record's own statement, quoted or paraphrased in this row --> |
| A17 | Data-informed grading; limited replay | main_note:47 (the deposit snapshot is pending), 134-140; appD_reproducibility:8, 22, 73, 95-145 | PARTLY → PARTLY | Choices made after the results are INHERENT for this data set. A declaration before the rerun's products are read fixes every new choice. Replay: plan items 4 and 7. 2–4 lane-h. | both | Declare every grading rule before any rerun product is read? |

## B. Additions: the director's first-pass rows, Joseph's model-block row, and rows the records add

For each director row, the last column says CONFIRMED, CORRECTED, STRUCK or ADDED.

| # | Limitation | Record line | Status, fix and cost (or why inherent) | Belongs | Joseph line | vs first pass |
|---|---|---|---|---|---|---|
| B1 | The covariance is singular above 16 cells today | `README.md:235-250`: rank ≤ 205 (201 for these files) at any binning | **PARTLY by the plan.** With 1,000 replicas, C_stat has rank ≤ 999 and the total ≤ 1,151 (my arithmetic). A sum of positive semidefinite blocks is nonsingular wherever C_stat has full rank, so any binning of ≤ 999 bins can be invertible. The 65,856-bin grid stays singular (INHERENT at any feasible N). Cost: in the base; 950 extra replicas take 22.4 node-h at B1. | 5D | (in A1) | CORRECTED |
| B2 | A sampled covariance's inverse is biased and noisy unless bins ≪ replicas; no debiasing is implemented | `docs/OPEN_ITEMS.md:232` (OI-137); `BRIEF-20260822-oi137-finite-N-precision-bias-exposure.md:31` ("no Hartlap-style debiasing factor implemented anywhere"); the limitations register n61 and Q20 ("No finite-ensemble correction") | **FIXABLE by design, with a residual.** For Gaussian replicas E[Ĉ⁻¹] = (N−1)/(N−p−2)·C⁻¹ (Hartlap et al. 2007). At N = 1,000 that is 1.26 at 205 bins, 1.38 at 272 and 2.01 at 500 (my arithmetic). "Usable up to about N/2" is a rule of thumb (a factor of 2), not a record. It guarantees neither conditioning nor coverage (C5). Fix: declare the factor or a shrinkage, and print the condition number per binning. 0 node-h; 2–3 lane-h. | 5D | Declare a finite-sample correction (or shrinkage) and a condition-number report for every declared binning? | CORRECTED |
| B3 | The systematic blocks have a fixed small rank | `README.md:238-246`: bands ≤ 137 (175 universes), laterals 1 each, C_norm 1, C_model ≤ 3, C_resp ≤ 4, C_PL ≤ 2 | **PARTLY FIXABLE.** More statistical replicas do not change it. At 205 bins the systematic part spans at most 152 directions, so at least 53 directions carry statistical uncertainty only (my arithmetic). Bands that are sampled can take more universes: the flux band uses the first 100 entries of its constraint file (`README.md:173`), at about 0.024 node-h per universe (B1). Two-point and lateral bands are rank 1 by their input model (INHERENT). | both | Throw more universes for the sampled bands (flux first)? | CONFIRMED |
| B4 | **The model block has rank 3** (Joseph's row) | `README.md:180-188`; `nd-unfolding/pv-ladder/build_cmodel5d.py:5-10` (k over GENIE+MEC, NuWro, GiBUU against MnvTune v1); GiBUU applied only for p∥ < 10 GeV (`:67-69`) | **What it means at 205 bins:** model uncertainty lives in only 3 of 205 directions. A generator whose shape difference from MnvTune v1 lies outside them gets no model uncertainty there, so a χ² can reject it on shape alone. **Could more models raise the rank?** Yes, one direction per added model, at three costs. **(1) New generator truths.** GENIE v3 samples cost little compute: B3 measured 1.33 node-h for two tunes with their unfolds. Each new tune then costs 1 unfold (0.024 node-h) in the block. Lane-hours: F1 took two amendments (`FD-F1-REPORT.md`); my estimate 6–10 lane-h per tune. NEUT has no install on record (the note's records name it only as a refinement, `records_r06_limitations.tex:114`); its cost is **not on record**. **(2) G18 and AR23 exist already.** Adding them costs 2 unfolds and a rebuild, but removes the only two held-out truths from coverage testing. Both overlap the GENIE+MEC direction (`FD-F1-DECLARATION.md:292-296`). Do this only after new held-out truths exist. **(3) Reweighting families within one generator.** FDBIAS's 11 build truths exist (`AMENDMENT-A-DRAFT-20261202.md` §2: 5 GENIE, 4 NuWro, …). The v2 bias term built from them replaces the prior term with a block of rank ≤ 11, at B4's price and under the hold in A3a. Reweights span sub-directions inside each generator, not new physics models. **This campaign or later?** New GENIE v3 tunes in C_model fit this campaign: trivial compute, 6–10 lane-h each. G18/AR23 wait for replacement held-out truths. NEUT and the FDBIAS replacement are later studies (FDBIAS is v2 and held). | both (each result's own block) | Add one or two further GENIE v3 tunes (not G18/AR23) to the model block in this campaign? | ADDED (Joseph) |
| B5 | No estimator-seed spread, by construction | `README.md:227-234`; `S1-REPORT.md:478-482` | **INHERENT** to the adopted deterministic estimator: all rows are histogram-binned, with bagging and feature subsampling off. A rerun returns the same zero. The numerical variability is A9, and the bootstrap already carries it (`KNOWN_ISSUES.md` 80: about 37% of its variance). | 5D | (drop the seed unfolds, A9) | CONFIRMED |
| B6 | Coverage is shown only against the truths tested | sec4_closure:15; `FD-1B-DECLARATION.md:45` ("cannot speak to GiBUU-like or q3-tilt truths; another detector response"); Q37 (the GENIE v3 tunes share a QE model) | **INHERENT:** coverage at an untested truth cannot be measured. More truths narrow the gap, never close it. | both | — | CONFIRMED <!-- absence-ok: restates the cited record's own statement, quoted or paraphrased in this row --> |
| B7 | Finite data | sec6_conclusions:11 ("does not by itself overcome the information limits of the measured inputs") | **INHERENT.** | both | — | CONFIRMED |
| B8 | Same-data correlation with MINERvA's published result | sec3_strategy:79 (tab:validity, 2D row) | See A13. It also applies to the 5D projection on the union grid when compared with the published result. | both | (A13) | CONFIRMED |
| B9 | The weights are tied to this simulated sample | appD_reproducibility:28; FDBIAS A0: A7_nuwro has 4 of 32,849,103 required rows with a ratio of exactly 0 (`DECISION-20261207-fdbias-a7nuwro-coverage-fail.md`, "The result") | **INHERENT:** weights act on these simulated events. A truth outside the sample's support cannot be reached by reweighting; only a new simulated sample could. | 5D | — | CONFIRMED |
| B10 | The detector simulation | sec4_closure:9; Q38 ("The simulated detector response is not probed") | **INHERENT** for the model itself. The fixable parts are in A4 and A10. | both | (A10) | CONFIRMED |
| B11 | No per-bin support information | `README.md:256-261` | See A12. | 5D | (A12) | CONFIRMED |
| B12 | The within-cell correction at the three shifted edges | `ensemble-20261207/ENSEMBLE-DECLARATION.md` (DRAFT FOR BINDING, commit f792d67f, not on main) §3 :156-157: each row's union-grid contribution is φ_f · w_unfolded,r, with one φ_f per fine cell ("Each row thus carries its own fine cell's correction") | **A limitation the plan introduces; its size is not on record.** A fine cell split at a shifted edge gives both slivers the same correction φ_f. The split therefore assumes the correction is uniform inside the cell. C-UNION (b) checks only that the published-grid projection equals the per-row sum, for the pilot's data replica (:210). It tests the arithmetic, not the uniformity. Fix: in the pilot, print φ_f's change between neighbouring pT cells. In one pseudo-experiment, compare each sliver pair's unfolded/true ratio with its unsplit cell's. 0 node-h beyond the pilot; 1–2 lane-h. | 5D | Have the pilot measure the within-cell correction's effect at the three shifted edges before the rerun? | CORRECTED (the record exists, as a draft) |
| B13 | Closure and coverage only at 16 cells | `README.md:251-254` | **RESOLVED by the plan's item 5** for the declared binnings. Add MINERvA's grid (A2) and the hadronic pairs (A6). | 5D | (A2, A6) | CONFIRMED |
| B14 | No test on MINERvA's pT edges | `README.md:255`; `state/ibu-chi2-20261123/edges/README.md:1-12`; `KNOWN_ISSUES.md` 103 (2D χ² values still on our edges) | **RESOLVED** for the 5D projection if MINERvA's grid is declared (A2). KNOWN_ISSUES 103's printed 2D values belong to 2D. | 5D; KI 103 2D | (A2) | CONFIRMED |
| B15 | Like-for-like joint coverage at 205 bins | the 2D result: COV2D, 0 of 300 at both tunes (sec4_closure:17; values on main) | **CORRECTED:** the 205-bin like-for-like record is the 2D result's and leaves with it. For the 5D projection at 205 bins no test exists yet (B13). Its joint test needs B1 and B2. | 2D (record); 5D (new test) | (A3) | CORRECTED <!-- Search: (closure|coverage) within 80 characters of (205-bin|205 bins|fine-2D|fine 2D|fine muon|union grid), either order (docs/orchestration/CATALOG.md, OUTCOME*, DECISION-*.md) @ 54d8374f: 3 lines (CATALOG.md:286, DECISION-20261207-joseph-fine-grid-replica-release-scope.md:44,46), all saying no such test exists or planning it for v2 --> |
| B16 | Model dependence of the efficiency correction | sec6_conclusions:29 ("relies on extrapolation at very low acceptance"; the transfer "has not been validated") | See A7. | both | (A7) | CONFIRMED <!-- absence-ok: restates the cited record's own statement, quoted or paraphrased in this row --> |
| B17 | Model dependence of the hadronic observables | sec6_conclusions:15; sec4_closure:38 | See A6 and A11. | 5D | (A6) | CONFIRMED |
| B18 | Usable binning at most about half the replica count | — | See B2: a rule of thumb, not a record. | 5D | (B2) | CORRECTED |
| B19 | Our efficiency differs from the published one at high p∥: 0.747 against 0.861 at true p∥ 40–60 | `state/ibu-chi2-20261123/resp/README.md:6`; `state/ibu-chi2-20261123/README.md:58` (EFF-DIFF; reco overflow explains about half, descriptive) | **FIXABLE as investigation, not by the rerun.** The rerun uses the same simulation's efficiency. Cost **not on record**. | both (p∥ 4.5–60 cells) | Diagnose the high-p∥ efficiency difference? | ADDED |
| B20 | About 1% residual background bias of the negative-weight refinement in some joint cells | `KNOWN_ISSUES.md` 75; Q27 | **FIXABLE by design at the rerun.** Candidate R (400 trees, 31 leaves) cuts the bias by more than 80%. Its assessment failed on the estimator's numerical floor (A9), so it is tied to the stabilised estimator. Cost: inside the base, plus about 60 assessment experiments, about 1.8 node-h at B2 (my arithmetic); 6–10 lane-h. | 5D | Re-assess the higher-capacity refinement R together with the stabilised estimator? | ADDED |
| B21 | Generator-prediction defects, on the comparison side | `KNOWN_ISSUES.md` 82 (GiBUU stops at E_ν ≈ 20 GeV; C_model applies GiBUU only for p∥ < 10 GeV), 97 (NuWro/GiBUU on C12 against CH), 81 (GENIE+MEC (E_avail, W) normalization 2.87% low; not the 5D predictions), 102 (GiBUU charm undecayed, 7.9e-3), 101 (52 NuWro events) | **FIXABLE, outside the unfolding.** GiBUU's energy range needs new GiBUU generation, cost **not on record**. The others are prediction corrections (lane-hours). They affect generator comparisons and C_model's GiBUU domain. | both | Regenerate GiBUU above 20 GeV? | ADDED |
| B22 | 2D-only rows that leave the paper with the 2D result | `KNOWN_ISSUES.md` 85 (data-statistics band about 1.6× wide), 91, 92, 93, 94, 104; Q21, Q22, Q23; sec3_strategy:256 (300 Poisson replicas; square-root trace 0.407 of the published statistical term) | Mixed statuses. None applies to the five-observable result, which uses its own blocks; the flux block uses the constraint weights (`KNOWN_ISSUES.md` 104 detail). Cost 0 if 2D becomes a cross-check. | 2D | — | ADDED |

## C. New risks from the plan, each with the control that covers it

| # | Risk | Control on record, or "none yet" | Proposed control (one line for Joseph) |
|---|---|---|---|
| C1 | **GPU or single-precision drift.** The estimator is unstable at rounding level: a float32 half-ulp input change moves cells by a median 0.80 statistical σ (sec4_closure:72). So any non-bitwise device or precision change can move results by that much, and earlier gradings would not carry over. | **Proposed, not bound:** B0 §5's C-DRIFT. C-BIND and C-RERUN run bitwise on the account and node type the campaign uses (:205-206). The data unfolds run on the GPU nodes' CPUs, where 16 products were bitwise (:171). Storage precision: the measured float32 effect is 5.50e-8 per fine cell and 3.08e-11 in the 16 cells (:206, `receipts/f32/`). No GPU-account rate or bitwise result for the pseudo-experiment writers is on record yet (:180); the pilot measures it. | Bind C-DRIFT as written: no production run until the pilot is bitwise on the production nodes? |
| C2 | **Row misalignment** of saved per-event weights against the event list | **Proposed, not bound:** C-ROW (row count and `entry` sha256 checked on every read) and C-KEY (row set by the sorted keys), B0 :207-209. Residual: C-F's fine-grid reproduction cannot see a swap inside one fine cell, so only C-ROW/C-KEY's keying guards that. | Bind C-ROW and C-KEY, plus a test that permutes rows inside one fine cell and must FAIL? |
| C3 | **Fine-grid equality does not verify the shifted-edge sums** (union slivers are not unions of fine bins) | **Proposed, not bound:** C-UNION (a) (pair sums equal the fine grid) and (b) (the published-grid projection equals the per-row sum), B0 :210. (b) runs only for the pilot's data replica, and neither part tests B12's uniformity. | Extend C-UNION (b) to one pseudo-experiment, and add B12's check? |
| C4 | **No arbitrary-grid prescription for the 16-cell inflation:** factors per eigenvalue band on 16 cells (sec3_strategy:299) | **None yet** | Declare either an inflation rule for any binning, or drop the inflation in favour of the bias term (A3a)? |
| C5 | **N/2 guarantees neither conditioning nor coverage** | **None yet** (OI-137 records the hazard) | See B2: a finite-sample correction or shrinkage, a printed condition number, and coverage claimed only at tested binnings. |
| C6 | **Archive capacity** for about 163–172 GB of replica weights (B5), plus 13.1 GB of union side files (B0 §3), with pseudo-experiment weights regenerable | B0's submit gate checks scratch quota (`myquota`, :197). A permanent home (HPSS or CFS) for this set and the deposit host's limits are **not on record**. CFS copies of three other sets were decided (`DECISION-20261207-cfs-copy-three-sets.md`). | Confirm a permanent home (HPSS or CFS) and its quota before the rerun writes anything? |
| C7 | Users treating unfolded events as independent in a likelihood (sec6_conclusions:21: "can understate uncertainty because the fit correlates their weights") | The release README states usage rules for the binned set only. **None yet** for per-event replicas. | Put the correlated-weights rule and a worked covariance example in the usage README? |

## D. The bias term's coverage record: what this campaign changes and what it does not

- **The record.** FDBIAS's A0 ratio coverage checked 11 truths in job 62792852: 10 PASS and A7_nuwro FAIL (4 zero ratios).
  - That FAIL holds production A0-N, the partition and every step that assumes 11 truths. The hold lasts until a
    general amendment to (b1) §3–§4 is bound (`DECISION-20261207-fdbias-a7nuwro-coverage-fail.md`, rulings 1-6).
  - A7_genie_cv passes with r_min 1.73e-11; it is listed as an open item.
- **Not changed by this campaign:** ratio coverage is a property of the simulated sample and the truth models. More
  replicas, a union grid or rerun toys leave it as it is (B9).
- **Changed if designed in:**
  - The bias term exists only at the 16 cells. It can be built at the declared binnings if its build residuals are
    written there: the residuals come from toy unfolds, so the union histogram goes into A1's capture. 2–4 lane-h.
  - The term's generalization is still untested. Only V3 on fresh families tests it (`AMENDMENT-A-DRAFT-20261202.md:44-46`). <!-- absence-ok: restates the cited record's own statement, quoted or paraphrased in this row -->
  - (d′) PERSISTS: LL5D's nuisance-drawn mean error and F1's mean bias disagree far beyond noise, at χ² 396–610
    against a null 99th percentile of 37–40 (`:24-30`).
  - V3's cost is **not on record** in the files read.
- **Joseph line:** build the bias term at the declared binnings, with V3 on fresh families as its test (v2, after the
  hold)?

## Searches behind the "not on record" entries (at 54d8374f)

- The 0.036 node-h per replica: not found in the records named above.
- The cost of a learner-family term, a period-aware estimator, null and power ensembles, NEUT, GiBUU regeneration,
  V3, and the deposit host's capacity: `git grep -i` over docs/orchestration/CATALOG.md, DECISION-*.md and the 5D folder
  for node-h lines near those names; none found.
- The within-cell efficiency approximation: see B12.

## Estimate against actual

- **Estimate:** first 3 lane-hours (20:50Z), revised to 6 lane-hours after the codex read and Joseph's row were added.
  0 machine; 0 waiting on Joseph.
- **Actual:** filled in at the PR (see the message to the director).
