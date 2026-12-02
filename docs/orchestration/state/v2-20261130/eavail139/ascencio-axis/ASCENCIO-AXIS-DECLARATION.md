# ASCENCIO-AXIS DECLARATION (draft r2, 2026-12-02): an indicative comparison with MINERvA low recoil on its own definition

**By** ibu-chi (the axis, the grid and the readings) and tier3-design (the covariance, §5 and §6's statistics), on
the director's GO (2026-12-02, ruling 3). **It authorizes nothing.** Each run needs its own binding, the director's GO
and cov2d's ack.

**r2 history.** r2 answers the two-family read of r1b (`b8992ef2…`):
- Grok 1.0.92 (grok-4.7, high): NOT READY, 7 MAJOR;
- codex-school (gpt-6.2-sol, high): NOT READY, 15 MAJOR.
Every finding is accommodated, and `reads-r1b/DISPOSITIONS.txt` (beside this file) maps each one to its section here.

**The reference:**
- Ascencio et al., arXiv:2110.13372 (PRD 106, 032001). The e-print was fetched on 2026-12-02. tier3-design records
  its tarball sha as `7b5d4638…` and Analysis.tex as `3d6696bb…`.
- Its supplemental file is byte-identical to ours, `3d-unfolding/genie/ascencio_2110.13372_supplemental.txt`:
  - the 44 cells are Table II, at `:134-184`;
  - the total 44 × 44 covariance is Table III, with its matrix rows from `:187`.
- tier3-design's numerical checks are in PR #1631 (`scoping-20261202/receipts/tier3-design-cond/`):
  - `asc_cov_cond.py` `f3366469…`, with output `7ef382f6…`;
  - `asc_flux_k.py` `0ea0b46e…`, with output `769a353b…`.

## 1. What it adds, and what it doesn't

- **It adds** a hidden truth column, E_avail^Asc, on the refined 4D's MCgen and truth-denominator rows.
  - The unfold's features stay as they are: truth (pT, p∥, E_avail, q3), reco calorimetric.
  - Only the readout binning uses E_avail^Asc. This is the FPS hidden-variable precedent, job `54326695`.
- **It yields** our cross section on Ascencio's 44 (q3, E_avail^Asc) cells, with an indicative, scenario-conditional
  χ² bracket (§6).
- **It doesn't change** our reported E_avail (139.57, closed list), any reported product or any covariance.
- **It isn't:**
  - a combination of the two results;
  - a test of MINERvA's shared systematics;
  - a goodness-of-fit claim;
  - a measured probability of agreement. A χ² tail area under a modelled covariance describes that scenario only.
- **Words.** "PASS" is used only for named technical controls, never for the comparison.

## 2. The definition of E_avail^Asc, fixed here

**The source text** is §III ("Event Selection"), `Analysis.tex:375-379` of the arXiv source. The equation is
E_avail = Σ T_proton + Σ T_π± + Σ E_particle, and the text after it reads in full:

> "where T_proton is the proton kinetic energy, and T_π is the charged pion kinetic energy, and E_particle is the
> total energy of any other final state particles except neutrons. The definition excludes a nucleon mass from
> strange baryons. The reconstructed quantity input for E_avail comes only from hadronic system activity in the
> tracker and ECAL regions of the MINERvA detector, which improves the resolution at these lower hadronic
> energies. For unfolding we want a truth-level quantity that is measured by this reconstructed quantity. The choice
> for E_avail is the same as energy transfer. It does not account for neutron kinetic energy or missing energy from
> unbinding nucleons. These produce little to no energy in the detector. …"

Line 313 calls available energy "the energy that would be visible in the detector".

**The basis codes:**
- **Q:** the text states the rule.
- **O:** the rule follows from the open clause ("any other final state particles except neutrons") applied
  literally to the generator's final-state record.
- **I:** an interpretation, where the text gives no rule or number.

**The director's rule (2026-12-02):** where the paper doesn't say, the primary takes the paper's literal wording, and
the interpretive choice is a reported variant.

**The rows are applied in this order, and the first match wins.** The last row is the residual. `pdg` is the entry's
PDG code in MP-2's S1 `fs_pdg`, and E is its `fs_E` in MeV.

| # | entries | primary contribution | basis |
|---|---|---|---|
| 1 | **the primary CC muon:** exactly one entry per row with pdg = 13 and fs_E equal, bitwise, to `mc_primFSLepton`'s E, in the same detector frame as the list (`mp2_s1_dump.py:317-329`) | 0 | **I**: the literal "any other" doesn't exclude it. The text's "hadronic system activity" and "the same as energy transfer" (`:379`) do. Zero or more than one match in any row is a STOP (C-MU) |
| 2 | p (2212) | E − 938.27 | **Q** "proton kinetic energy". The mass is **I** (the paper states none; ours is `CVUniverse.h:365,371`) |
| 3 | π± (±211) | E − 139.57 | **Q** "charged pion kinetic energy". The mass is **I** (the PDG charged-pion mass; the paper states none) |
| 4 | n (2112) | 0 | **Q** "except neutrons"; "does not account for neutron kinetic energy" |
| 5 | strange baryons: pdg > 0 with pdg // 1000 = 3 and pdg < 10000 (Λ, Σ, Ξ, Ω and their excited states) | E − 938.27 | the subtraction is **Q** ("excludes a nucleon mass from strange baryons"). The operand E, the value 938.27 and the PDG predicate are **I**. The rule applies to the entries the list holds; no parent is reconstructed from decay products |
| 6 | strange antibaryons: pdg < 0 with the same predicate | E (total) | **O**: they aren't "strange baryons" literally. Variant (v3) subtracts 938.27 |
| 7 | n̄ (−2112) | E (total) | **O**: an antineutron isn't a "neutron" literally. Variant (v5) gives 0 |
| 8 | nuclear fragments and remnants: \|pdg\| ≥ 10⁹ | E (total) | **O**. A non-zero count is a STOP (C-FRAG) |
| 9 | neutrinos (±12, ±14, ±16) | E (total) | **O**. A non-zero count is a STOP (C-NU). Variant (v4) gives 0, per "visible in the detector" (`:313`) |
| 10 | residual: every other entry, including γ, π0, e±, μ± other than row 1, K±, K0, K0_L, K0_S, η and p̄ | E (total) | **O**. p̄ is treated as an "other" particle. Variant (v1) puts p̄ at E + m_p, as `kEAvail` does (`docs/EAVAIL_DEFINITION.md:64`; not in the paper) |

**Variants (v1)-(v5)** are computed in the same pass and reported beside the primary. They never replace it.

**The STOP rules (C-FRAG, C-NU) are frozen now.** A non-zero count stops the comparison under this declaration, and
nothing is read out. Any change of convention needs a new declaration, frozen before the affected readout.

**Eq. (1) is not their extraction's simulated quantity.**
- Ascencio's unfolding model, MnvTune-v3, subtracts 25 MeV from both true and reconstructed E_avail in CC resonance
  events with at least one proton (`Analysis.tex:502-509`). Its GENIE v2 QE removal energy is a separate treatment
  (`:597`).
- **The primary implements bare Eq. (1)** on the stored particles, with no zero clamp, since the text states none.
- The tune difference is disclosed in the result as a definition difference between their extraction and their
  stated Eq. (1). No tune-matching variant is declared.

## 3. The inputs and the join controls

**The source.** MP-2's S1 dumps, `/pscratch/sd/j/josephrb/measurement-paper/phase1/mp2/s1/s1_<pl>.npz`: 12 files,
13.7 GB.
- The shard shas are pinned from `s1_receipt.json` `playlists/<pl>/sha256` (1A `edb1f615…` … 1P `bb333f5d…`).
- They hold 178,060,474 particles in total, with per-playlist counts.
- **cov2d's fence check is CLEAR** (2026-12-02): they are neither protected nor atime-listed. Each connect still
  takes cov2d's per-connect ack.

**Binding 3's pre-pass COPIES the 12 files first** (the director, 2026-12-02):
- into a fresh namespace, whose destination cov2d fences at binding;
- each copy is sha-checked against its pinned shard sha in the same pass;
- under the usual live quota check, with no override.

**If the quota check refuses the copy,** every read of the originals finishes before 12-18. The skipped copy is
recorded. Binding 3 carries both branches. An O_NOATIME read leaves the 10-24 atime in place, so only a copy protects
the content past the purge eligibility around 12-19.

**The pre-pass** writes one row-aligned vector of E_avail^Asc and the variants (v1)-(v5), float64 in MeV, with their
shas, plus the per-species tallies below. Analogue: MP-2 S1 job `60045652`, 0.064 node-h.

**The controls.** Each is fail-closed, and a missing operand is a failure:
- **C-SHARD.**
  - All 12 shard shas match the receipt.
  - Each shard's per-row offsets are monotone and end at its recorded particle count.
  - The row counts sum to 32,849,103, and the particles to 178,060,474.
- **C-ROW,** the event identity of the column:
  - **The anchor.** Re-run MP-2's C1 against A1's MCgen: all five coordinates, w_truth POT-scaled and pass_truth,
    bitwise, with the 2,801 sentinel rows NaN-aware (1,327 in q3 and 1,474 in W; `s1_receipt.json` C1).
  - **The pre-patch anchor.** It uses the pre-patch 135 MeV MCgen E_avail column, `of_inputs_5d.npz` `07fccc1a…`.
  - **The consumer check.** In each consumer (binding 3's amended A1 npz and A2 `cv.npz`), row i of the attached
    column sits beside the MCgen row whose five 135 coordinates equal S1 row i's, bitwise. This is checked in the
    consumer, not only in the pre-pass.
- **C-REPRO,** whether the lists are the ones MAT summed:
  - **At 135:** the closed list summed sequentially in list order, in float64 MeV as `CVUniverse.h:361-374` does,
    equals the stored `MC_eavail` bitwise on every row.
  - **At 139.57:** with n_list the per-row count of π± entries with E − 139.57 > 0, the closed list at 139.57 equals
    `MC_eavail` − 4.57 × n_list (MeV) to 1e-9 MeV on every row.
  - **The premise:** n_list equals the count of all π± entries, so no π± has E ≤ 139.57. This is checked, not assumed.
- **C-RULE,** whether the new sum follows the §2 table:
  - For every row, E_avail^Asc − E_ours,139.57 equals the sum, over the entries outside {primary μ, p, π±, n, γ, π0},
    of their §2 contributions. Those six species contribute identically to both sums. It is computed two ways in
    independent code, and must agree to 1e-9 MeV.
  - A unit fixture with hand-built lists covering every row of the table, including the STOP rows, has expected
    values fixed in the test.
  - Per-species tallies (count, ΣE) are reported per Ascencio cell. A column that copies `MC_eavail` fails C-RULE.
- **C-MU:** every row has exactly one row-1 match (`s1_receipt.json` C3 records ≥ 1 match on 32,849,103 rows). Zero or
  several matches is a STOP.
- **C-FRAG and C-NU:** the counts cover all 178,060,474 particles, checked against C-SHARD's total. An incomplete scan
  fails.
- **C-PERM,** the truth-denominator bijection onto MCgen rows:
  - **The tuple:** the pre-patch (`MC`, `MC_pz`, `MC_eavail` at 135, `MC_q3`, `MC_W`, `w_truth` raw, n_π±). n_π±
    is `MC_npip` on the denominator side and n_list on the MCgen side.
  - **Exact float64 equality,** with NaN sentinels equal only to NaN in the same field.
  - **It must be a bijection:** equal multiplicities per tuple, every source and target row used once, and no
    unmatched row.
  - **Collision groups:** within a group of identical tuples, every value to be attached must be identical (the
    primary, every variant and the tallies). This is checked on the sources before copying. A group that differs is a
    STOP.
  - **Downstream:** the bank's `{tag}_tdw` arrays, indexed in denominator order, take the column through the same
    bijection.
- **C-LAT,** for each of the 10 lateral endpoints, independently:
  - its `mc_signal_reco` and `mc_truth_denom` truth-tuple multisets equal the CV's, NaN-aware;
  - then a C-PERM bijection onto the CV rows.
  Lateral shifts act on reconstructed quantities, so the truth tuple is expected to be invariant. An endpoint whose
  truth multiset differs is a STOP.
- **The carrier** is binding 3, an amendment to the `eavail139_patch.py` family, with its own review, mutant and
  Linux-guard cycle. It adds the column to A1's npz, A2's `cv.npz`, A3's denominators and A4's laterals. Binding 1's
  bytes don't change.

## 4. The grid, the gate and the product

- **The headline grid** is Ascencio's 44 cells, in Table II's index order (cells 0-43):
  - in (q3, E_avail^Asc), in the table's density units, per nucleon;
  - half-open intervals [lo, hi) on both axes;
  - an event outside every cell of its q3 column counts in no cell.
- **The continuity grid** is the 2 super-cells, E_avail^Asc < 0.4 GeV at q3 [0.4, 0.6) and [0.6, 1.2).
  - They are built by `compare_ascencio_fullcov.py`'s area-weighted map (`:153-174`), applied identically to both
    central values, to every covariance block, and to K.
  - **They are reported, but no reading is made on them.** The historical 1.68/2 used another definition, gate and
    covariance, so it is a historical reference only.
- **The truth gate** follows Ascencio's quoted selection: "The event selection requires θ_μ < 20° and
  1.5 < p_μ < 20.0 GeV" (`Analysis.tex:367`), and "q3 < 1.2 GeV" (`:372`). It is applied at truth:
  - θ_μ = atan2(pT, p∥) < 20°, decided as `mp2_s1_dump.py:74-84` does;
  - 1.5 < p_μ = √(pT² + p∥²) < 20.0 GeV;
  - q3 finite and in [0, 1.2) GeV.
  The paper applies these cuts to reconstructed muons and treats acceptance as efficiency (`:520`). Applying them at
  truth is our declared comparison choice, and the result says so.
<!-- absence-ok: a declared reporting label for a pre-registered branch, not a claim that a result is missing -->
- **The overlap of the two phase spaces.**
  - **Ours** is the S1 admission box: inclusive edges lo ≤ pT ≤ hi and lo ≤ p∥ ≤ hi from the committed edges, plus
    θ_μ < 20° (`mp2_s1_dump.py:74-84`). The binding fixes the edge constants from the committed edge arrays.
  - **Their gate admits two regions outside our box:**
    - p∥ ≤ 1.5 GeV with p_μ > 1.5 (possible only near 20°, where p∥ ≥ p_μ cos 20°);
    - pT above our top edge at p_μ < 20.
  - **The missing support** is measured per Ascencio cell as the Tune v1 truth cross-section fraction f_c in their
    gate but outside our box. The input is the CV omnifile's `mc_truth_denom` **before the box cut**, after checking
    that the tree holds out-of-box events.
  - **The rules:**
    - A cell with f_c > 1 % is flagged. χ² is reported both on all supported cells and on the cells with f_c ≤ 1 %.
      The headline is the second.
    - If the tree holds no out-of-box events, so the overlap can't be measured, no χ² is reported. Central values are
      reported, labelled "acceptance overlap unmeasured".
- **Support:**
  - A cell with zero truth-denominator weight, or no estimator support (no training events in the cell), is
    excluded and listed. ndf is reduced by one per excluded cell.
  - This is decided from counts alone, **before** any cross-section value is read.
- **The normalization:**
  - per nucleon, with both fiducial nucleon counts and both fiducial-volume definitions stated;
  - each analysis's own flux integral over its own range.
  - tier3-design measured the flux CV integrals at 6.265e-8 (theirs, 0-100 GeV, ±0.80 % from rounding) and
    6.2433e-8 (ours), a ratio of 0.9965 (PR #1631).
- **The product** is the refined 4D config-(e) unfold, with RE-1's P4 settings, read out on the hidden column.
  Under EAVAIL139-V1, the note's reported definition is 139.57, so §5.1's mass version is 139.57: RE-1's P4 rebuilt
  at 139.57, which is EAVAIL139-V1's row 2i. The binding names it. Our
  139.57-axis readout of the same unfold is the paired reference for the definition effect.
- **The marginal check** is C-JAC (§5.3).

## 5. Covariance (r2 text, tier3-design)

### 5.1 The estimator (frozen)

<!-- absence-ok: a frozen design choice (family B is not part of this estimator), not a claim about a study -->
**C_ours = C_J + C_L + C_N + C_S + C_M.** Each source enters exactly once. There is no block-sum, no inflation transfer
and no adoption step. **Family B is not run**: nothing in this declaration reads it, and this choice is frozen now,
before the pilot.

Every component is computed directly on the §4 grid's cell vector:
- Each unfold's per-event weights are binned on (E_avail^Asc, q3), within Ascencio's muon gate at truth.
- The 2 super-cells come from the linear merge map that `compare_ascencio_fullcov.py` uses, applied to both sides.
- No 4D → 44 projection matrix is used.

| comp. | what varies | executions | centring and divisor |
|---|---|---|---|
| **C_J** (vertical) | per throw j, g_b ~ N(0,1) for each of the 24 knob bands, plus one flux universe u_j (see 5.2). Composed per event on w_truth, w_reco and td_*, as `unified_throw_cov.py:10-26`. The data are the real data at count 1. The estimator seed is fixed. | 160 throws, throw seed 1000 | **CV-centred, 1/N:** C_J = (1/N) Σ_j (x_j − x_CV)(x_j − x_CV)ᵀ, which equals the mean-centred `uq_math.mat_covariance` plus s sᵀ, where s is the mean shift. The mean-centred covariance and ‖s‖ against √(Tr C)/√N are reported as diagnostics only. |
| **C_L** (lateral) | the 5 bands BeamAngleX, BeamAngleY, MuonResolution, Muon_Energy_MINERvA and Muon_Energy_MINOS, endpoints _0 and _1 (the 10 omnifiles of `active_universe_5d_standard_merged`). Each endpoint is unfolded once at the fixed seed, after a 4D dump plus the E_avail^Asc column. | 10 | MAT form per band: mean-centred, 1/N over that band's two endpoints, i.e. ¼ΔΔᵀ with Δ = x_b,1 − x_b,0. Summed over the 5 bands. |
| **C_N** (normalization) | a fully correlated normalization of 0.014, as in P6-4D's budget (`P6_4D_CORRECTED_STATUS.md`, pipeline step 3) | 0 | C_N = 0.014² x_CV x_CVᵀ |
| **C_S** (statistics) | `s5n_pseudo` bootstrap: data Poisson(k) per event, MC and template Poisson(1), refinement refit. The estimator seed is fixed. | 100 replicas, replica seeds 1..100 | mean-centred, 1/(N−1), as in `combine_cov_nd.py:48` |
| **C_M** (estimator) | the estimator seed only: s0 + k for k = 1..24, real data, everything else fixed | 24 | mean-centred, 1/(N−1) |

- **The background template** stays at CV weights in every component, labelled. The precedent is KNOWN_ISSUES #13:
  background-CV is under 0.3% in 5D, and P6-4D did the same.
- **The mass version is 139.57** (§4, EAVAIL139-V1).
  - Every component uses the 4D bank whose truth E_avail is patched to 139.57 by EAVAIL139's Route A
    (`eavail139_patch.py`, bank mode).
  - The central product is RE-1's P4 rebuilt at 139.57 (EAVAIL139-V1's row 2i), named with its sha in the binding
    before the pilot.
  - No 135 MeV component runs.

### 5.2 Flux universes (frozen)

- **Draws are constraint-weighted.** u_j ~ Categorical(p_u), with p_u = w_u / Σw, where w_u are our ν-e (FHC+RHC) +
  IMD constraint universe weights. This is the C04/VL175 construction (`re2c_rollup.py:29`, GetUnivWgts on the flux
  MnvH1D), combined across playlists the same way.
  - The existing driver draws u uniformly (`unified_throw_cov.py:16`, `:719`), so it ignores the weights. The new
    driver must not.
  - Where the weights are read from, and whether that source sits behind cov2d's fence, is named in the binding.
- **The divisor is per universe.** Throw j's cross section divides by universe u_j's own flux integral Φ_u (the J28
  repair: `flux_universe` ratio table, `_flux_for_universe`; slabs stamped `flux_normalized`). The CV divides by Φ_CV.
  The universe ids are 0..99, exactly the banked set (`check_slab_population`).

### 5.3 Controls (executable rules, each written before any number is read)

**The basis:** config (e) is the `deterministic` configuration (`s5c_unfold.py:18-19`, `:58-59`: `deterministic=True`,
`force_row_wise=True`, fixed `num_threads`). RE-1's K1-ND rerun reproduced P5's `xsec_flat` bit for bit in a separate
job (`RE1-REPORT-2.md:116`; declared bitwise, `RE1-AMENDMENT-DECLARATION.md`, D5). So every control below is exact.

- **C-CV.** The CV leg is run through the new driver.
  - It reproduces the reference's stored `xsec_flat`, all 10,976 4D bins including unreported ones, bit for bit
    (`tobytes` equal).
  - The reference is RE-1's P4 rebuilt at 139.57 (EAVAIL139-V1 row 2i): its stored `xsec_flat`, named with its sha in
    the binding.
  - The conditions are:
    - that rebuild's input digests: its patched `of_inputs_4d` and `bkg_4d`, named in the binding, not RE-1's
      135 MeV `a15cc690…` and `2c3cc1a8…`;
    - the same estimator seed, the same `num_threads` (P4: 32) and the same LightGBM version;
    - uncomposed arrays on the CV leg.
  - A unit test shows that the composition at every g_b = 0 with every flux ratio exactly 1.0 returns the weight arrays
    bit for bit.
  - Any difference is a **STOP** to the director. No throw output is read before it is resolved.
- **C-NULL.** The CV leg is executed **twice as separate processes**, with the same inputs, seed and threads, on the
  44-cell vector and on the 4D vector.
  - Rule: the two vectors are bit-for-bit equal.
  - The scale-clamped tolerance at `unified_throw_cov.py:1089-1138` is not used; that file itself records it as
    unable to fail.
  - A non-zero null is a **STOP**. No tolerance is introduced after the fact.
- **C-PSD.** Each of C_J, C_L, C_S, C_M, C_N and C_ours is symmetric to machine precision and has
  λ_min ≥ −1e-12·λ_max. The same holds for the joint block of every §6 scenario (see 6.3).
- **C-JAC.** The q3 marginal of the CV leg, summed over E_avail^Asc cells, equals the q3 marginal summed over our
  E_avail on the same q3 edges. Both are binned from the same events and weights, so the rule is equality to
  floating-point summation order: |Δ|/x ≤ 1e-12 per q3 bin.
- **C-BUMP**, a paired test on the §4 44 cells.
  - **Injection:** r(E) = 1 + 0.3·exp(−(E − 0.3 GeV)² / (2·(0.15 GeV)²)). It is applied per event to w_truth, w_reco
    and td_*, with no renormalization. The injected mean factor Σw·r/Σw over the gated truth signal is reported.
  - **Pseudo-data are noiseless:** the full signal MC reco weighted by w_reco·r, with no Poisson draw and no split, plus
    the background template at CV.
  - **Unfolding:** the full MC at CV, config (e), the fixed seed.
  - **Truth reference:** the reweighted MC truth on the same cells.
  - **V1:** the bump is defined in our E_avail, and both the unfold and the reference are binned on Ascencio's 44 edges
    using our E_avail.
  - **V2:** the bump is defined in E_avail^Asc and binned on E_avail^Asc.
  - **Deviation:** dev_k = x_unf,k / x_ref,k − 1.
  - **Cell mask:** x_ref,k > 0 and n_eff,k = (Σw)²/Σw² ≥ 100 MC truth events. Masked cells are listed and excluded from
    both the median and the max.
  - **PASS:** median|dev|(V2) ≤ max(0.5%, median|dev|(V1) + 0.25 pp) and max|dev|(V2) ≤ max(5%, max|dev|(V1) + 2 pp).
  - **If V1 itself exceeds 0.5% (median) or 5% (max):** the headline reading still stands, but carries the qualifier
    "estimator-limited (KNOWN_ISSUES 77)".
  - **If V2 fails its PASS rule:** no 44-cell reading is made. The numbers are reported descriptively, and 5.4
    applies.

### 5.4 Fallback (frozen now)

- **Trigger:** any STOP or failure among C-CV, C-NULL, C-PSD and C-BUMP (V2), or the bulk's products not complete by
  2026-12-10T23:59Z.
- **What is done:**
  - the adopted config-(a) 5D covariance, marginalized to 4D (`project_cov_nd.py`);
  - a truth-level MC migration E_avail → E_avail^Asc per q3 bin;
  - the (e) − (a) movement (RE-1 `movement_4d.tsv`) shown beside it.
- **Status:** descriptive only, labelled "not a covariance of the refined product". No reading is made from it.

## 6. The statistic, scenarios and readings (r2 text)

### 6.1 Inputs

- **Ascencio:** x_Asc from Table II (`supplemental.txt:138-181`) and C_A from Table III (`supplemental.txt:187-230`).
  - Parsed as `compare_ascencio_fullcov.py:parse_supplemental` does: exact symmetry required, no symmetrization.
- **Ours:** x_ours and C_ours from §5.
- d = x_ours − x_Asc on the §4 cells, in the same units per nucleon (§4's normalization check). ndf is the number of
  cells, unless 6.4 drops modes.
- A their-covariance-only χ² is never reported.

### 6.2 Scenarios (fixed; which ones govern is stated)

- **S0, K = 0.** Governing.
- **S1, K = K_flux** (flux normalization only, ρ_Φ = 1). Governing.
  - K_flux = c_o c_Aᵀ, with c_A = f_A·x_Asc, f_A = min(0.047, f_max) = 0.04611.
    - f_max = 1/√(x_Ascᵀ C_A⁻¹ x_Asc) is the largest fully coherent normalization C_A can contain.
    - Receipt `tier3-design-cond/asc_flux_k-output.txt` (sha256 769a353b…): f_max = 0.04611, and 0.04608–0.04612
      under rounding.
  - c_o = (σ_Φ/Φ_CV)·x_ours, where σ_Φ² is the constraint-weighted (5.2 weights), mean-centred second moment of our
    flux-universe integrals Φ_u over 0–100 GeV. Divisor Σw, the MAT weighted form.
  - **Both sides are normalization-only by construction, and labelled so.** Ascencio's response is modelled over
    0–100 GeV, the range of their Table I.
  - No match between the two flux predictions is claimed or needed.
    - Their constraint, as cited, is ν-e scattering on PPFX with thin-target hadron production (`Analysis.tex:358`,
      `:406`, `:544`).
    - Ours adds RHC ν-e and IMD.
    - Their text naming no IMD is not taken as evidence either way.
    - The bracket ρ_Φ ∈ {0 (= S0), 1 (= S1)} covers both possibilities.
  - **Context, not a reading:** the CV flux integrals agree. Their Table I gives 6.265e-8 /cm²/POT (±0.80% from
    rounding), ours is 6.2433e-8, so ours/theirs = 0.9965 (same receipt).
- **S2(ρ), the total-correlation sensitivity.** Reported only; it never changes the reading.
  - K(ρ) = ρ·C_o^{1/2} C_A^{1/2}, with symmetric principal square roots and C_o = C_ours.
  - Its marginals are exactly C_ours and C_A, so the joint is PSD for |ρ| ≤ 1. K_flux is **not** added on top: S1 and
    S2 are separate scenarios, so flux is never double-counted.
  - The fixed grid is ρ = 0.50 and 0.90. ρ = 0 is S0 and is not repeated.
  - ρ* comes from a fixed scan ρ ∈ {0.00, 0.01, …, 0.99}. Every crossing of p = 0.05 is reported: zero, one or several.
    It is descriptive.
- **V = C_ours + C_A − K − Kᵀ** in every scenario. K enters only as the cross term; no marginal is modified.
- **The direction is not fixed.** A positive shared correlation shrinks V along directions where the shared parts
  align. So χ² rises for a d along them (a coherent offset) and can fall otherwise. No scenario is called conservative
  or lenient.

### 6.3 The joint-block check

For S1 and every S2 point, the full 88×88 joint covariance [[C_ours, K], [Kᵀ, C_A]] must have
λ_min ≥ −1e-12·λ_max.
- For S1, this follows from containment, which is also checked:
  - C_A − c_A c_Aᵀ ⪰ 0 holds by the choice of f_A;
  - C_ours − c_o c_oᵀ ⪰ 0 is checked on our product.
- If our containment fails, S1 is reported as **invalid** (not repaired), and the reading uses S0 alone, with the
  qualifier "flux scenario invalid".

### 6.4 The χ² computation, floor and ndf

- Standardize: D = diag(V)^{1/2}, V_s = D⁻¹VD⁻¹, d_s = D⁻¹d. Then eigendecompose V_s.
- **Indefinite:** if λ_min(V_s) < −1e-10·λ_max(V_s), the scenario is **invalid**. It gets no χ² and no repair.
- **Floor:** modes with λ_k ≤ 1e-12·λ_max(V_s) are dropped.
  - The trigger is therefore cond(V_s) > 1e12, evaluated **per scenario**. cond(C_A) = 2.10e6 does not bound cond(V)
    once K is subtracted.
  - If no mode is dropped: χ² = d_sᵀ V_s⁻¹ d_s by Cholesky, with ndf = number of cells.
  - If modes are dropped: χ² = Σ_kept (u_kᵀ d_s)² / λ_k, with ndf = number kept. The dropped count and each dropped
    mode's (u_kᵀ d_s)² are reported.
- **p** is the χ²_ndf upper-tail probability. It is a scenario-conditional Gaussian tail, **not a measured
  probability**, and is worded that way.
- Per-eigenmode contributions (u_kᵀ d_s)²/λ_k are reported for S0 and S1 as a diagnostic, not a reading.

### 6.5 C-ROUND (printed-precision stability, applied to S0 and S1)

- **Perturbation:** each Table II entry and each Table III entry with i ≤ j gets δ ~ U(−h, +h), where h is half a
  unit of that entry's last printed digit.
  - The convention is `half_last_digit` in `tier3-design-cond/asc_cov_cond.py` (sha256 f3366469…).
  - Table III is mirrored to j < i, so it stays exactly symmetric with the diagonal included.
  - `numpy.random.default_rng(1)`, 500 draws.
- **Invalid draw:** a perturbed C_A that is not PSD, or a scenario V that is indefinite under 6.4. Invalid draws are
  counted and excluded.
- **χ²_0** is the scenario χ² with the tables as printed.
- **Rule:** a governing scenario is "rounding-limited" if any of these holds:
  - the 16–84% interval of p over valid draws contains 0.05;
  - (χ²_84 − χ²_16)/2 > 0.10·χ²_0;
  - more than 25 of the 500 draws are invalid.
- Reference measurements (`tier3-design-cond/asc_cov_cond-output.txt`, sha256 7ef382f6…): the smallest eigenvalue of
  C_A moves up to 22.5% at p95 under this perturbation. No draw went non-PSD.

### 6.6 Readings (governed by S0 and S1 on the 44-cell grid; written before any number)

- **"Consistent (indicative)":** p ≥ 0.05 in both S0 and S1.
- **"Tension (indicative)":** p < 0.05 in both.
- **"Correlation-dependent; undecided":** S0 and S1 disagree.
- **Qualifiers,** which attach to the headline and never replace it:
  - "rounding-limited" if either governing scenario is rounding-limited (6.5);
  - "estimator-limited (KNOWN_ISSUES 77)" if C-BUMP's V1 exceeds its bars (5.3);
  - "flux scenario invalid" if S1 is invalid (6.3), in which case S0 alone decides.
- **The 2-super-cell χ²** (continuity against 1.68/2) and S2 are descriptive. Neither governs.
- **Never used:** the words PASS or goodness of fit, or any combination or average of the two measurements. No
  statement about MINERvA's shared systematics is made beyond the flux-normalization scenario.

## 7. Timeline and order

- **Order (the director's ruling 5):** after binding 2 and the Option R chain. Its row 2i (RE-1 P4 at 139.57) must exist
  before the covariance pilot (C-CV).
- **The axis:**
  - the declaration and its reads, 12-02 – 12-03;
  - binding 3's code cycle, 12-03 – 12-05;
  - the pre-pass and the amended dumps, about 12-05.
- **The covariance:** a pilot about 12-05, the bulk 12-06, the readout about **12-07**.
- **Slips:** a 1-day slip gives 12-08; a 3-day slip gives 12-10.
- **If it can't land before the freeze** (EAVAIL139-V1's freeze instant), the note keeps CLAIMS L7's existing
  disclosure, and this result carries to the next update.
- **§5.4's fallback** (trigger: a control STOP, or the bulk not complete by 2026-12-10T23:59Z) is descriptive only.
  It is printed only if the director rules it in, labelled "not a covariance of the refined product".
- **The covariance cost after r2** drops family B: ≈ 14-41 CPU node-h, cap 60.
  - That is 302 unfolds at 0.042-0.13 node-h each, plus about 1-2 node-h for the dumps.
  - A bank re-dump, if the June/July banks were purged, adds 2-5 within the cap.
- **A dependency:** C-CV needs EAVAIL139-V1's row 2i (RE-1 P4 at 139.57) to exist before the covariance pilot.

## 8. CANNOT AUTHORIZE

- any run, connect or read of the S1 dumps (cov2d's fence, then a binding, then a GO);
- any change to our reported E_avail or its covariance;
- note wording (Joseph's);
- any reading other than §6.6's;
- any change of a frozen convention (§2's STOP rules, §5.1's B choice, §6's scenarios) without a new declaration.
