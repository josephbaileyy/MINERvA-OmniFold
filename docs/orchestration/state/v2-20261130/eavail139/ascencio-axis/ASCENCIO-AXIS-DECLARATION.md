# ASCENCIO-AXIS DECLARATION (draft r4, 2026-12-02): an indicative comparison with MINERvA low recoil on its own definition

**By** ibu-chi (the axis, the grid and the readings) and tier3-design (the covariance, §5 and §6's statistics), on
the director's GO (2026-12-02, ruling 3). **It authorizes nothing.** Each run needs its own binding, the director's GO
and cov2d's ack.

**r4 history.** r4 answers round 3 of the scoped verification of r3 (`a2995dae…`), both families.
`reads-r3/DISPOSITIONS.txt` maps each item. Every DISPOSITIONS path here is in the committed tree, beside this file.
**Round 4, the last read** (both families, on 55dac041), is answered here too. `reads-r4/DISPOSITIONS.txt` maps every
item and lists what is left open for the director's ruling. There is no round 5.

**r3 history.** r3 answers the round-2 scoped verification of r2 (`f63b4f80…`): Grok, 0 OPEN, 8 PARTLY, 5 new MAJOR;
codex-school2, 0 OPEN, 21 PARTLY, 10 new MAJOR. `reads-r2/DISPOSITIONS.txt` maps each item.

**r2 history.** r2 answers the two-family read of r1b (`b8992ef2…`):
- Grok 1.0.92 (grok-4.7, high): NOT READY, 7 MAJOR;
- codex-school (gpt-6.2-sol, high): NOT READY, 15 MAJOR.
Every finding is accommodated, and `reads-r1b/DISPOSITIONS.txt` (beside this file) maps each one to its section here.

**The reference:**
- Ascencio et al., arXiv:2110.13372 (PRD 106, 032001). The e-print was fetched on 2026-12-02. tier3-design records
  its tarball sha as `7b5d4638…` and Analysis.tex as `3d6696bb…`.
- Its supplemental file is byte-identical to ours, `3d-unfolding/genie/ascencio_2110.13372_supplemental.txt`:
  - the 44 cells are Table II: its header at `:134`, the 44 entries at `:138-181`;
  - the total 44 × 44 covariance is Table III, from `:184`, with its matrix rows at `:187-230`.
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
- **Caveats travel with the headline.** Any excerpt of the reading, in the note, CLAIMS L7 or a talk, carries:
  - "indicative";
  - the truth-level gate;
  - the phase-space overlap (f_c and H);
  - the particle convention (bare Eq. (1); the variants);
  - the governing scenario;
  - that the shared ME FHC data correlation isn't modelled;
  - that only the flux-normalization cross term is modelled (S1); S2 is a sensitivity only;
  - that the paired 139.57-axis movement (§4) depends on the estimator and the simulation;
  - that C_S omits the truth denominator's finite-MC statistics (the adopted bootstrap convention, §5.1).

## 2. The definition of E_avail^Asc, fixed here

**The source text** is §III ("Event Selection"), `Analysis.tex:375-379` of the arXiv source. The equation is
E_avail = Σ T_proton + Σ T_π± + Σ E_particle, and the text after it, the whole of `:379`, reads:

> "where T_proton is the proton kinetic energy, and T_π is the charged pion kinetic energy, and E_particle is the
> total energy of any other final state particles except neutrons. The definition excludes a nucleon mass from
> strange baryons. The reconstructed quantity input for E_avail comes only from hadronic system activity in the
> tracker and ECAL regions of the MINERvA detector, which improves the resolution at these lower hadronic
> energies. For unfolding we want a truth-level quantity that is measured by this reconstructed quantity. The choice
> for E_avail is the same as energy transfer. It does not account for neutron kinetic energy or missing energy from
> unbinding nucleons. These produce little to no energy in the detector. The quantity E_avail, defined like this,
> minimizes model dependence while still being easy for neutrino event generators to predict."

Line 313 calls available energy "the energy that would be visible in the detector".

**The basis codes:**
- **Q:** the text states the rule.
- **O:** the rule follows from the open clause ("any other final state particles except neutrons") applied
  literally to the generator's final-state record.
- **I:** an interpretation, where the text gives no rule or number.

**The director's rule (2026-12-02):** where the paper doesn't say, the primary takes the paper's literal wording, and
the interpretive choice is a reported variant.

**An unknown-code pre-check runs first, on every entry, before any row.** (Binding 3 names the table's Review of
Particle Physics edition, its committed path and its sha256, and the pre-pass refuses a table at any other sha.) A
code absent from the PDG Monte Carlo
numbering-scheme table, committed with binding 3's code by sha, is a STOP (C-FRAG), whatever row it would match. That
fixes the STOP set before the pre-pass runs. The pdg histogram (below) is a report. It is not the check.

**The rows are applied in this order, and the first match wins.** The last row is the residual. `pdg` is the entry's
PDG code in MP-2's S1 `fs_pdg`, and E is its `fs_E` in MeV.

| # | entries | primary contribution | basis |
|---|---|---|---|
| 1 | **the primary CC muon:** exactly one entry per row with pdg = 13 whose four-vector (fs_E, fs_px, fs_py, fs_pz) equals `mc_primFSLepton`'s (E, px, py, pz), bit for bit, in the list's detector frame, before the beam rotation (that frame: `mp2_s1_dump.py:317-322`, where S1 rotates `mc_primFSLepton` only for its C2 comparison; the four-vector test is new, C-MU) | 0 | **I (interpreted, basis :379)**, confirmed by the director (2026-12-02). Zero or more than one match in any row is a STOP (C-MU) |
| 2 | p (2212) | E − 938.27 | **Q** "proton kinetic energy". The mass is **I** (the paper states none; ours is `CVUniverse.h:365,371`) |
| 3 | π± (±211) | E − 139.57 | **Q** "charged pion kinetic energy". The mass is **I** (the PDG charged-pion mass; the paper states none) |
| 4 | n (2112) | 0 | **Q** "except neutrons"; "does not account for neutron kinetic energy" |
| 5 | strange baryons: pdg > 0 with a = pdg < 10⁷, n = a mod 10000, n // 1000 = 3 and (n // 100) mod 10 ≥ 1 (Λ, Σ, Ξ, Ω, and excited states such as Σ(1385) 3224 and Λ(1405) 13122). Baryons led by a heavier quark fall to row 10 | E − 938.27 | the subtraction is **Q** ("excludes a nucleon mass from strange baryons"). The operand E, the value 938.27 and the PDG predicate are **I**. The rule applies to the entries the list holds; no parent is reconstructed from decay products |
| 6 | strange antibaryons: pdg < 0 whose \|pdg\| satisfies row 5's predicate | E (total) | **O**: they aren't "strange baryons" literally. Variant (v3) subtracts 938.27 |
| 7 | n̄ (−2112) | E (total) | **O**: an antineutron isn't a "neutron" literally. Variant (v5) gives 0 |
| 8 | nuclear fragments, remnants and generator pseudo-particles: \|pdg\| ≥ 10⁹ (PDG nuclear codes and GENIE's 2000000xxx) | E (total) | **O** for fragments. The predicate is **I**. A non-zero count is a STOP (C-FRAG) |
| 9 | neutrinos (±12, ±14, ±16) | E (total) | **O**. A non-zero count is a STOP (C-NU) |
| 10 | residual: every other entry, including γ, π0, e±, μ± other than row 1, K±, K0, K0_L, K0_S, η and p̄ | E (total) | **O**. p̄ is treated as an "other" particle. Variant (v1) puts p̄ at E + m_p, as `kEAvail` does (`docs/EAVAIL_DEFINITION.md:65`; not in the paper) |

**Why the primary muon is excluded.** This is the director's ruling of 2026-12-02, an exception to the literal-primary
rule. `Analysis.tex:379` describes E_avail as a hadronic quantity: "The reconstructed quantity input for E_avail comes only
from hadronic system activity", and "The choice for E_avail is the same as energy transfer", apart from the stated
exclusions. The primary lepton isn't part of the hadronic system. A literal reading that added the muon's total energy
would contradict that sentence and add several GeV per event, which is meaningless as a comparison. So it is not
carried as a variant.

**The variants:** (v1), (v3) and (v5) are computed in the same pass and reported beside the primary. They never replace
it.
- (v2), fragments at their kinetic energy, and (v4), neutrinos at 0, are **retired**. Each could differ from the
  primary only on an event that triggers its STOP, so no admitted sample carries a difference.
- (v6), the muon's total energy, is **dropped by the director's ruling** (above). It would change every admitted row
  by several GeV, so it isn't a meaningful comparison. The C-MU STOP has nothing to do with dropping it.
- The pre-pass also reports the complete histogram of pdg codes over all 178,060,474 particles, as counts only,
  before any readout.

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

**The pre-pass** writes one row-aligned vector of E_avail^Asc and the variants (v1), (v3) and (v5), float64 in MeV, with their
shas, plus the per-species tallies below. Analogue: MP-2 S1 job `60045652`, 0.064 node-h.

**The controls.** Each is fail-closed, and a missing operand is a failure:
- **C-SHARD.**
  - All 12 shard shas match the receipt.
  - Each shard's per-row offsets are monotone and end at its recorded particle count.
  - The row counts sum to 32,849,103, and the particles to 178,060,474.
- **C-ROW,** the event identity of the column:
  - **The anchor:** re-run MP-2's C1 against the PRE-PATCH A1, `of_inputs_5d.npz` `07fccc1a…`, **in A1's
    representation, exactly as coded**:
    - the five coordinates: each shard's stored `g2_<c>` fields go through MP-2's `cast` (`mp2_s1_dump.py:209-213`:
      non-finite → −9999.0, then float32), and are compared with A1's float32 MCgen by `np.array_equal(...,
      equal_nan=True)` (`:215-216`), in the recorded playlist order. No float32 value is promoted and compared as
      float64;
    - w_truth: `w_truth_raw × pot_scale` equals A1's w_truth bitwise (MP-2's form, `:237-238`); pass_truth is equal;
      there are 2,801 sentinel rows, 1,327 in q3 and 1,474 in W (`s1_receipt.json` C1).
  - **The consumer check.** Each consumer is compared with its **own** pre-patch file, bytewise, so no map between
    representations is needed:
    - binding 3's amended A1 npz: its four untouched MCgen columns (pT, p∥, q3, W, float32 with the legacy −9999
      sentinels) equal pre-patch `of_inputs_5d.npz` `07fccc1a…`'s, byte for byte;
    - the amended A2 `cv.npz`: its untouched columns (with NaN sentinels) equal pre-patch `cv.npz` `072643e1…`'s, byte
      for byte;
    - in both, the patched E_avail column equals the pre-patch value − 0.00457 × n_list(i), computed in that file's
      dtype exactly as the patch tool does;
    - the attached payload (the primary and every variant) at row i equals the pre-pass vector's row i, bit for bit.
    - The S1 → A1 row identity itself is C1's (the anchor above). The consumer check adds only that no row moved after
      it.
  - **The S1 → A2 row link** is checked directly, not through A2's own bytes:
    - pre-patch `cv.npz` `072643e1…`'s MCgen, through MP-2's `cast` (non-finite → −9999.0, then float32), equals
      pre-patch A1's MCgen bitwise on **all** 32,849,103 rows, the 2,801 sentinel rows included;
    - its MCreco, pass_reco, pass_truth and measured equal A1's, the fields of `s5p_universe.check_alignment`
      (`:64-80`). That function alone allows truth-coordinate differences on the sentinel rows, so it isn't
      enough by itself;
    - so A2 row i is A1 row i, which C1 makes S1 row i. Any miss is a STOP.
  - Denominator-ordered arrays are checked the same way through C-PERM's π.
- **C-REPRO,** whether the lists are the ones MAT summed:
  - **At 135:** the closed list is summed sequentially in list order, in float64 MeV, as `CVUniverse.h:361-374` does.
    The finished sum is divided by 1000.0, and the result equals the stored `MC_eavail` (GeV) bitwise on every row.
    This is MP-2's own operation (`mp2_s1_dump.py:324-326`).
  - **At 139.57:** with n_list the per-row count of π± entries with E − 139.57 > 0, the sequential closed sum at
    139.57, divided by 1000.0, equals `MC_eavail` − 0.00457 × n_list (GeV) to 1e-9 GeV on every row.
  - **The premise:** n_list equals the count of all π± entries, so no π± has E ≤ 139.57. This is checked, not assumed.
- **C-RULE,** whether the new sum follows the §2 table:
  - For every row, E_avail^Asc − E_ours,139.57 equals the sum, over the entries outside {primary μ, p, π±, n, γ, π0},
    of their §2 contributions. Those six species contribute identically to both sums. It is computed two ways in
    independent code, and must agree to 1e-9 MeV.
  - A unit fixture with hand-built lists covering every row of the table, including the STOP rows, has expected
    values fixed in the test.
  - Per-species tallies (count, ΣE) are reported per Ascencio cell. A column that copies `MC_eavail` fails C-RULE.
- **C-MU:** every row has exactly one row-1 match. This is new. `s1_receipt.json` C3 records only that every one of
  the 32,849,103 rows has ≥ 1 pdg-13 entry whose **energy** equals `mc_primFSLepton`'s (`mp2_s1_dump.py:328-329`),
  not a four-vector match. Zero or
  several matches is a STOP.
- **C-FRAG and C-NU:** the counts cover all 178,060,474 particles, checked against C-SHARD's total. An incomplete scan
  fails.
- **C-PERM,** the truth-denominator bijection onto MCgen rows:
  - **Its domain** is the CV omnifile's `mc_truth_denom`, the in-box sample (§4). The G2 FPS trees used for f_c (§4)
    never enter C-PERM, the column or any product.
  - **The tuple:** the pre-patch (`MC`, `MC_pz`, `MC_eavail` at 135, `MC_q3`, `MC_W`, `w_truth` raw, n_π±). n_π±
    is `MC_npip` on the denominator side and n_list on the MCgen side.
  - **Exact float64 equality,** with NaN sentinels equal only to NaN in the same field.
  - **It must be a bijection:** equal multiplicities per tuple, every source and target row used once, and no
    unmatched row.
  - **Collision groups:** within a group of identical tuples, every value to be attached must be identical (the
    primary, every variant and the tallies). This is checked on the sources before copying. A group that differs is a
    STOP.
  - **Downstream:** the bank's `{tag}_tdw` arrays, indexed in denominator order, take the column through the same
    bijection. Each consumer row's payload equals the source value at π(i), bit for bit (C-ROW's consumer check).
- **C-LAT,** for each of the 10 lateral endpoints, independently:
  - its `mc_signal_reco` and `mc_truth_denom` truth-tuple multisets equal the CV's, NaN-aware;
  - then a C-PERM bijection onto the CV rows.
  - Lateral shifts act on reconstructed quantities, so the truth tuple is expected to be invariant. An endpoint whose
    truth multiset differs is a STOP.
  - The bijection is carried through the endpoint dump's own row filtering and dtype casts (`s5p_input_dumps.py:154-185`)
    into both its signal and its denominator consumers.
  - At each consumer, the signal rows' payload equals the mapped source, bit for bit.
  - The endpoint's denominator is stored as a histogram (`denom_nd`, `s5p_input_dumps.py:170`). Its rebuilt Ascencio-grid
    histogram must equal an independent re-histogram of the mapped denominator rows with the same weights, to
    floating-point summation order: |a − b| ≤ 1e-12·max(|a|, |b|) per bin, where two exact zeros pass and a one-sided
    zero fails.
- **The carrier** is binding 3, an amendment to the `eavail139_patch.py` family, with its own review, mutant and
  Linux-guard cycle. It adds the column to A1's npz, A2's `cv.npz`, A3's denominators and A4's laterals. Binding 1's
  bytes don't change.

## 4. The grid, the gate and the product

- **The headline grid** is Ascencio's 44 cells, in Table II's index order (cells 0-43):
  - in (q3, E_avail^Asc), in the table's density units, per nucleon;
  - half-open intervals [lo, hi) on both axes;
  - an event outside every cell of its q3 column counts in no cell.
- **The continuity grid** is the 2 super-cells, E_avail^Asc < 0.4 GeV at q3 [0.4, 0.6) and [0.6, 1.2).
  - **Each super-cell is a width-weighted merge of Table II cells.** It is S = Σ_{c ∈ S} x_c ΔE_c Δq3_c / (ΔE_S Δq3_S),
    taken over the Table II cells whose E_avail upper edge is ≤ 0.4 GeV in the q3 columns that tile [0.4, 0.6) and
    [0.6, 1.2).
  - With A the 2 × 44 matrix of these weights, a super-cell is formed only if all its constituents are in H (§6.1).
    - A_H is A's rows for the formed super-cells, with its columns restricted to H. It is applied as A_H x_H,
      A_H C_H A_Hᵀ and A_H K A_Hᵀ, since K exists only on H.
    - Because every constituent is in H, those rows of A are zero outside H, so A_H x_H equals the same rows of
      A x on all 44 cells exactly.
    - A super-cell with a constituent outside H has no row.
  - This replaces the historical T and O operators of `compare_ascencio_fullcov.py:153-174`. Those were needed only
    while our E_avail axis wasn't bin-identical to theirs.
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
    - p∥ below our lower edge with p_μ > 1.5. Since p∥ ≥ p_μ cos θ, this needs p_μ close to 1.5 or θ near 20°;
    - pT above our top edge at p_μ < 20.
  - **The missing support.** The CV omnifile's `mc_truth_denom` is the in-box sample: 32,849,103 rows, the same
    multiset as MCgen (#622 §7.5). So off-box events come from the **G2 FPS per-playlist signal trees**,
    `nd-unfolding/g2_fullevent/final/runEventLoopOmniFold_G2_FPS_<pl>.root`, tree `mc_signal_reco` (`mp2_s1_dump.py:89`), pinned by the shas in `s1_receipt.json`.
    - These hold the signal entries beyond our kinematic box: per playlist, `g2_signal_entries` exceeds
      `g2_in_kinematic_ps`.
    - **cov2d's fence check is CLEAR** (2026-12-02): the 12 files and `final/` are neither protected nor atime-listed.
      Its conditions:
      - the reader opens the 12 files **by exact literal path only**, bound in binding 3 with their shas;
      - no glob, walk, readdir, find, du or ls at `nd-unfolding/`, `MINERvA-OmniFold/` or above, since both contain
        protected paths. Path resolution through them is fine, and a listing of `final/` itself is fine;
      - output goes to a fresh top-level namespace (`/pscratch/sd/j/josephrb/<new-ns>/`), which cov2d fences at binding;
      - each connect still takes cov2d's per-connect ack and whole-set fence pre-check.
    - **Weight:** each entry's w_truth, POT-scaled as MP-2's admission does.
    - **Cell assignment:** both the in-box and the off-box entries are placed on one **proxy axis**: the G2 tree's
      stored MC_eavail (the 135 closed list), with the exact q3 and gate.
    - **The fraction:** f_c = W_off(c) / (W_off(c) + W_in(c)), where W_off and W_in are the summed weights of entries in
      Ascencio's gate and in proxy cell c, respectively outside and inside our box.
    - f_c is labelled "proxy assignment". It is used only to set H, and corrects no value.
    - A counts-only check first establishes that the G2 trees hold off-box entries in Ascencio's gate. If they hold
      none, f_c = 0 for every cell, which is a measured zero, and is stated.
    - **A cell with W_off(c) + W_in(c) = 0** has an undefined f_c, whatever its support on the other binnings. It is
      **excluded from H** and listed as "overlap unmeasured in this cell". This is decided with the rest of H, before
      any unfold output.
    - The coordinates are float64, and the comparisons are exactly as written.
  - **The rules:**
    - **The headline cell set H** = the supported cells with f_c ≤ 1 % that pass C-BUMP's MC mask in both binnings
      (§5.3). It is fixed from MC counts, f_c and that mask before any cross-section, unfold output or χ² is read.
      §6.6's readings govern on H. **If |H| < 10, there is no headline reading** (§5.4).
    - The all-supported-cell statistic (§6.1: S0 only) is reported, as descriptive.
    - If the G2 trees can't be read (a missing file, a failed sha, or cov2d's fence), the overlap is unmeasured. Then
      no χ² is reported, and central values are reported, labelled "acceptance overlap unmeasured".
- **Support:**
  - A cell with zero truth-denominator weight, or no estimator support (no training events in the cell), is
    excluded and listed. ndf is reduced by one per excluded cell.
  - **A zero q3 column:** a column whose gated CV signal-MC truth weight Σ w_truth over our E_avail is 0 has all its
    cells unsupported. This is a pre-unfold MC operand. C-JAC (§5.3) never changes H.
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

## 5. Covariance (tier3-design's r2 text, with its r3 blocks R3-1 to R3-12 and r4 blocks R4-1 to R4-4)

### 5.1 The estimator (frozen)

<!-- absence-ok: a frozen design choice (family B is not part of this estimator), not a claim about a study -->
**C_ours = C_J + C_L + C_N + C_S + C_M.** Each source enters exactly once. There is no block-sum, no inflation transfer
and no adoption step. **Family B is not run**: nothing in this declaration reads it, and this choice is frozen now,
before the pilot.

Every component is computed directly on the §4 grid's cell vector:
- Each unfold's per-event weights are binned on (E_avail^Asc, q3), within Ascencio's muon gate at truth.
- The 2 super-cells are §4's width-weighted merge A (2×44), applied to both sides: A x, A C Aᵀ, A K Aᵀ.
- No 4D → 44 projection matrix is used.

| comp. | what varies | executions | centring and divisor |
|---|---|---|---|
| **C_J** (vertical) | per throw j, g_b ~ N(0,1) for each of the 24 knob bands, plus one flux universe u_j (see 5.2). Composed per event on w_truth, w_reco and td_*, as `unified_throw_cov.py:10-26`. The data are the real data at count 1. The estimator seed is fixed. | 160 throws, throw seed 1000 | **CV-centred, 1/N:** C_J = (1/N) Σ_j (x_j − x_CV)(x_j − x_CV)ᵀ, which equals the mean-centred `uq_math.mat_covariance` plus s sᵀ, where s is the mean shift. The mean-centred covariance and ‖s‖ against √(Tr C)/√N are reported as diagnostics only. |
| **C_L** (lateral) | the 5 bands BeamAngleX, BeamAngleY, MuonResolution, Muon_Energy_MINERvA and Muon_Energy_MINOS, endpoints _0 and _1 (the 10 omnifiles of `active_universe_5d_standard_merged`). Each endpoint is unfolded once at the fixed seed, after a 4D dump plus the E_avail^Asc column. | 10 | MAT form per band: mean-centred, 1/N over that band's two endpoints, i.e. ¼ΔΔᵀ with Δ = x_b,1 − x_b,0. Summed over the 5 bands. |
| **C_N** (normalization) | a fully correlated normalization of 0.014, as in P6-4D's budget (`P6_4D_CORRECTED_STATUS.md`, pipeline step 3) | 0 | C_N = 0.014² x_CV x_CVᵀ |
| **C_S** (statistics) | Exactly `s5n_pseudo.bootstrap_replica` (`s5n_pseudo.py:207-219`), unchanged. Replica b draws three independent multiplicity streams: `default_rng(b)` for data, `b + 10,000,000` for MC, `b + 20,000,000` for the template. (i) Each observed data event i has count k_i, and k_i = 1 for every real-data event, so its replica count is Poisson(k_i) = Poisson(1). (ii) Each unfolding-MC row draws one multiplicity m ~ Poisson(1), which multiplies both its w_truth and its w_reco. (iii) Each template row draws t ~ Poisson(1), which multiplies its **base** template weight. The refinement is refit on each replica's signed sample, and the estimator seed is fixed. | 100 replicas, b = 1..100 | mean-centred, 1/(N−1), as in `combine_cov_nd.py:48` |
| **C_M** (estimator) | the estimator seed only: s0 + k for k = 1..24, real data, everything else fixed | 24 | mean-centred, 1/(N−1) |

- **C_N** is the 1.4% target-nucleon normalization: MINERvA's "Normalization" group, a rank-1 flat band
  (`2d-unfolding/uq/analyze_universes.py:85-89`; `re2c_rollup.py:33`, NORM = 0.014 at :100).
  - It is not part of the flux universes. Flux enters only through C_J's universe draws, and in §6's S1 cross term.
- **Execution count:** 294 component unfolds (C_J 160, C_L 10, C_S 100, C_M 24) plus 4 control unfolds, giving 298:
  - the CV leg;
  - C-NULL's second execution;
  - C-BUMP's V1;
  - C-BUMP's V2.
- **Base template weights:** the background template's base weights are the CV weights from the 139.57 rebuild's
  `bkg_4d` dump (§5.1's mass version). No component reweights them by a universe, a knob or a lateral shift. That is
  the KNOWN_ISSUES #13 precedent (background-CV under 0.3% in 5D; P6-4D did the same), and it is labelled.
- **The only exception is C_S,** whose replicas multiply each base weight by a Poisson(1) multiplicity (R3-1 iii). That
  multiplicity is a statistical resampling, not a change of the base weights.
- **The truth denominator in a C_S replica stays at CV.**
  - `bootstrap_replica` copies the experiment dict (`s5n_pseudo.py:213`, `rep = dict(exp)`) and then replaces only
    `obs_counts`, `w_truth`, `w_reco` and `tmpl_w` (`:214-218`).
  - `denom_nd` is a pre-binned CV histogram, not a per-event array, so it carries no multiplicity. The replica path
    passes it into the unfold unchanged (`s5n_pseudo.py:324-325`, then `:330` calls `s5c_unfold.unfold`). There every
    replica divides by the same CV denominator (`s5c_unfold.py:140-143`) before the cross-section normalization
    (`:144-145`). The pseudo-truth reference uses the same fixed denominator (`s5n_pseudo.py:180-183`).
  - The adopted 4D bootstrap does the same: its multiplicity scales `w_truth`/`w_reco` (`bootstrap_nd.py:51-52`) and
    `denom_nd` stays fixed (`:59`).
- **This declaration does the same for the 44-cell truth denominator (§4):** it is built once from the CV weights, and
  every C_S replica uses it unchanged. No denominator event inherits a multiplicity.
- **Consequence (labelled):**
  - Per cell, the replica's completeness numerator and its unfolded count carry the same multiplicity m. So the
    completeness-corrected yield is (Σ m·ν·w)/(Σ m·w) × the CV denominator, which is then normalized (bin width, flux,
    nucleons, POT) exactly as the CV is. Here ν is the unfolded per-event weight and w the CV w_truth.
  - C_S's MC term therefore measures the response's finite-MC statistics through the unfold and the refinement. The
    truth denominator's finite-MC statistics are **not** in C_S.
  - This is the adopted bootstrap's convention, labelled as a known omission. It is not corrected here.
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
job (`RE1-REPORT-2.md:116`; declared bitwise, `RE1-AMENDMENT-DECLARATION.md`, D5). That was a different product
(5D, 135), so it motivates the exact rules but doesn't prove them for the 139.57 4D rebuild. C-NULL tests determinism
on this product directly, and the controls below are exact.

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
- **C-PSD (a STOP control).**
  - **Components:** each of C_J, C_L, C_S, C_M, C_N and C_ours, on all 44 cells, must be:
    - symmetric to machine precision;
    - λ_min ≥ −1e-12·λ_max;
    - every diagonal entry ≥ 0.
    - A zero diagonal entry is legal in a component, for example C_N where the CV is zero.
  - **Strictly positive diagonals** are required only of C_ours,H and of S0's V on H (§6.1). A zero there is a STOP.
  - A failure is a STOP, and §5.4 applies.
  - C-PSD does **not** cover S1 or S2. Their failures follow §6.3 and §6.4: the scenario is invalid and carries a
    qualifier.
- **C-JAC (two parts; failing either is a C-JAC failure, and §5.4 applies).**
  - **Stage:** both parts act on the CV leg's binned **per-event unfolded truth weights** (ν·w_truth on the
    `pass_truth` rows). This is before the completeness correction and before the bin-width, flux and nucleon
    division.
  - **Tolerance:** |a − b| ≤ 1e-12·max(|a|, |b|) for each compared entry. Two exact zeros pass.
  - **(a) Column totals:** for each of Ascencio's q3 columns, two sums agree:
    - the column's E_avail^Asc cells **plus** its out-of-cell remainder (events in that q3 column whose E_avail^Asc
      lies outside the column's cells, §4);
    - the same column summed over our E_avail on the same q3 edges, including underflow and overflow.
    - Both are the column's total weight from the same events, so (a) tests conservation, not physics.
    - Every column is tested, a zero-total one included (two exact zeros pass). A one-sided zero is a C-JAC failure
      (§5.4). C-JAC never changes H: a zero column's support is set before the unfold, from Σ w_truth (§4).
      OmniFold's ν is a positive reweighting factor, so ν·w_truth sums to zero in a column exactly when Σ w_truth
      does, barring signed weights that cancel. So the two agree in normal running, and a one-sided zero signals a
      binning or code fault.
  - **(b) Independent re-histogram:**
    - Separate code bins the same per-event weights on Table II's (E_avail, q3) edges, using the E_avail^Asc column.
    - Its result must equal the driver's 44-cell vector entry by entry.
    - "Separate code" is a standalone function in the C-JAC checker. It shares no binning routine with the driver,
      and its cell lookup uses `numpy.searchsorted` with the left-closed edges of Table II.
    - This is C-LAT's denominator form, applied to the numerator.
    - It catches the failure that (a) cannot see: weight moved between cells of one q3 column, or between a cell and
      the remainder.
  - **One binning path:** the driver bins every leg (CV, C_J, C_L, C_S, C_M, controls) with the same function. C-JAC
    tests that function on the CV leg.
- **C-BUMP**, a paired test on H (§6.1).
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
  - **Cell set:** C-BUMP is evaluated on H (§6.1). H already contains only cells that pass this test's MC mask in **both**
    binnings, so V1 and V2 share one cell set.
    - The mask, an input to H, uses MC quantities only and is computed before any unfold output is read:
      - x_ref,k > 0 in V1's binning (our E_avail) and in V2's binning (E_avail^Asc);
      - n_eff,k ≥ 100 in both binnings, where n_eff,k = (Σ w)² / Σ w², summed over the gated CV signal-MC truth events
        in cell k, with w = the CV w_truth. That is the unbumped weight, so the mask does not depend on the injection.
    - Cells failing the mask are listed with their n_eff.
  - **PASS:** over the cells of H,
    - median|dev|(V2) ≤ max(0.5%, median|dev|(V1) + 0.25 pp), and
    - max|dev|(V2) ≤ max(5%, max|dev|(V1) + 2 pp).
  - **If V1 itself exceeds 0.5% (median) or 5% (max):** the headline carries the qualifier "estimator-limited
    (KNOWN_ISSUES 77)".
  - **If V2 fails:** there is no reading on H. The numbers are descriptive, and §5.4 applies.
  - **If |H| < 10:** there is no C-BUMP decision and no headline reading (§6.1), and §5.4 applies descriptively.

### 5.4 Fallback (frozen now)

- **Trigger:** any of:
  - a STOP from C-CV, C-NULL or C-PSD;
  - a C-JAC failure;
  - C-BUMP's V2 failing;
  - |H| < 10;
  - S0 invalid under §6.4;
  - the bulk's products not complete by 2026-12-10T23:59Z.
- An invalid S1 or S2 is **not** a trigger (§6.3).
- **What is done:**
  - the adopted config-(a) 5D covariance, marginalized to 4D (`project_cov_nd.py`);
  - a truth-level MC migration E_avail → E_avail^Asc per q3 bin;
  - the (e) − (a) movement (RE-1 `movement_4d.tsv`) shown beside it.
- **Status:** descriptive only, labelled "not a covariance of the refined product". No reading is made from it.

## 6. The statistic, scenarios and readings (tier3-design's r2 text, with its r3 blocks and r4 blocks R4-4 to R4-6)

### 6.1 Inputs

- **Ascencio:** x_Asc from Table II (`supplemental.txt:138-181`) and C_A from Table III (`supplemental.txt:187-230`).
  - Parsed by `compare_ascencio_fullcov.py:parse_supplemental`, which checks the dimensions and prints the asymmetry
    (`:71-78`).
  - **This declaration adds** the rule that the printed asymmetry must be exactly 0. The receipt
    `asc_cov_cond-output.txt` measured 0.0e+00. No symmetrization is applied.
- **Ours:** x_ours and C_ours from §5, built on all 44 cells.
- **The governing cell set H** is §4's set, fixed from MC counts and f_c and the C-BUMP MC mask (R3-5) before any
  cross-section, unfold output or χ² is read:
  - supported cells,
  - with f_c ≤ 1%,
  - passing the C-BUMP MC mask in both binnings.
  - **|H| < 10 means no headline reading.**
- **Slicing:** every vector and matrix is built on all 44 cells and then restricted to H by principal submatrices. x_H,
  C_ours,H, C_A,H, and so on, and d_H = x_ours,H − x_Asc,H. ndf = |H| unless §6.4 drops modes.
- **Super-cells:** a 2-super-cell continuity value is reported only if every constituent of that super-cell is in H.
  It uses §4's A_H: A_H x_H, A_H C_H A_Hᵀ, and A_H K A_Hᵀ for the cross term. It stays descriptive.
- **The all-supported-cell statistic** is computed only when the supported set differs from H.
  - It uses S0 only: V = C_ours + C_A, principal submatrices on the supported set.
  - §6.4's rules apply (diagonal, standardize, indefinite, floor, ndf).
  - It gets no S1, no S2 and no C-ROUND.
  - It is labelled "descriptive (all supported cells; S0 only)". It never enters §6.6's labels or qualifiers.
- A χ² from their covariance alone is never reported.

### 6.2 Scenarios (fixed; which ones govern is stated)

- **S0, K = 0.** Governing.
- **S1, K = K_flux,H** (flux normalization only, ρ_Φ = 1). Governing.
  - K_flux,H = c_o,H c_A,Hᵀ, with c_A,H = f_A,H·x_Asc,H and f_A,H = min(0.047, f_max,H).
  - f_max,H = 1/√(x_Asc,Hᵀ C_A,H⁻¹ x_Asc,H) is recomputed on H, not taken from the 44-cell value. On a principal
    submatrix, f_max,H ≥ f_max,44.
  - For reference, the receipt `tier3-design-cond/asc_flux_k-output.txt` (sha256 769a353b…) gives f_max,44 = 0.04611.
    The 2.5–97.5% range of a covariance-only rounding perturbation there is 0.04608–0.04612. That is not C-ROUND's
    range.
  - c_o,H = (σ_Φ/Φ_CV)·x_ours,H, where σ_Φ² is the constraint-weighted (§5.2 weights), mean-centred second moment of our
    flux-universe integrals Φ_u over 0–100 GeV. The divisor is Σw, the MAT weighted form.
  - **Both sides are normalization-only by construction, and labelled so.** Ascencio's response is modelled over
    0–100 GeV, Table I's range. No match between the two flux predictions is claimed or needed.
  - **Their flux, in their words:** a GEANT4 beam simulation "constrained with thin-target hadron production
    measurements [ref.] and an in-situ neutrino electron scattering constraint" (`Analysis.tex:358`; a citation sits
    where "[ref.]" stands). The ν-e measurement
    reduces it by 12% (`:406`). Its 4.7% uncertainty comes from NA49 hadron production, focusing effects and the ν-e
    constraint (`:544`).
  - Ours adds the RHC ν-e and IMD constraints. Their text naming no IMD is not taken as evidence either way. The
    bracket ρ_Φ ∈ {0 (= S0), 1 (= S1)} covers both possibilities.
  - **Context, not a reading:** the CV flux integrals agree to ours/theirs = 0.9965. Their Table I gives
    6.265e-8 /cm²/POT, ±0.80% from rounding; ours is 6.2433e-8. Same receipt.
- **S2(ρ), the total-correlation sensitivity.** Reported only; it never changes the reading.
  - K_H(ρ) = ρ·C_ours,H^{1/2} C_A,H^{1/2}, with symmetric principal square roots **of the sliced matrices**, not a slice
    of a 44-cell K. Its marginals are exactly C_ours,H and C_A,H, so the joint is PSD for |ρ| ≤ 1.
  - K_flux is not added: S1 and S2 are separate scenarios.
  - The fixed grid is ρ = 0.50 and 0.90.
  - ρ* comes from a fixed scan ρ ∈ {0.00, 0.01, …, 0.99}. Every crossing of p = 0.05 is reported: zero, one or several.
- **V = C_ours,H + C_A,H − K − Kᵀ** in every scenario. K enters only as the cross term; no marginal is modified.
- **The direction is not fixed.** A positive shared correlation shrinks V along directions where the shared parts
  align. So χ² rises for a d along them (a coherent offset) and can fall otherwise. No scenario is called conservative
  or lenient.

### 6.3 The joint-block check

For S1 and every S2 point, the full 2|H|×2|H| joint covariance [[C_ours,H, K], [Kᵀ, C_A,H]] must satisfy
λ_min ≥ −1e-12·λ_max of that joint matrix.
- **For S1, both containments are also checked, with the same rule:**
  - λ_min(M) ≥ −1e-12·λ_max(M), for M = C_A,H − c_A,H c_A,Hᵀ;
  - and for M = C_ours,H − c_o,H c_o,Hᵀ.
  - The λ_max is that of M itself.
- **Why this rule:** when the cap binds (f_A,H = f_max,H), C_A,H − c_A,H c_A,Hᵀ is singular in exact arithmetic. Its
  smallest computed eigenvalue then sits at rounding level, of either sign. A scale-relative bound accepts it; a strict
  sign test would not.
- **A failure makes that scenario invalid. It is not repaired, and it is not a STOP.**
  - If S1 is invalid, S0 alone decides (§6.6).
  - If an S2 point is invalid, it is reported as invalid. S2 never affects the reading.
- §6.5's per-draw checks use exactly these rules.

### 6.4 The χ² computation, floor and ndf

- **Diagonal:** if any diagonal entry of V is ≤ 0, the scenario is **invalid** and gets no χ².
- **Standardize:** D = diag(V)^{1/2}, V_s = D⁻¹VD⁻¹, d_s = D⁻¹d_H. Then eigendecompose V_s.
- **Indefinite:** if λ_min(V_s) < −1e-10·λ_max(V_s), the scenario is **invalid**. It gets no χ² and no repair.
- **Floor:** one inequality. A mode is dropped if and only if λ_k ≤ 1e-12·λ_max(V_s); it is kept if
  λ_k > 1e-12·λ_max(V_s).
  - This is evaluated per scenario. cond(C_A) = 2.10e6 does not bound cond(V) once K is subtracted.
  - If no mode is dropped: χ² = d_sᵀ V_s⁻¹ d_s by Cholesky, with ndf = |H|.
  - If modes are dropped: χ² = Σ_kept (u_kᵀ d_s)² / λ_k, with ndf = the number kept. The dropped count and each
    dropped mode's (u_kᵀ d_s)² are reported.
- **p** is the upper tail of χ²_ndf under the Gaussian residual model. It is scenario-conditional, not a measured
  probability, and is worded that way.
- Per-eigenmode contributions (u_kᵀ d_s)²/λ_k are reported for S0 and S1 as a diagnostic, not a reading.

### 6.5 C-ROUND (printed-precision stability, applied to S0 and S1)

- **Perturbation:** for each draw, every Table II entry and every Table III entry with i ≤ j gets δ ~ U(−h, +h), where
  h is half a unit of that entry's last printed digit.
  - The convention is `half_last_digit` in `tier3-design-cond/asc_cov_cond.py` (sha256 f3366469…).
  - Table III is mirrored to j < i, so it stays exactly symmetric with the diagonal included.
  - `numpy.random.default_rng(1)`, 500 draws. The perturbed tables are then sliced to H.
- **S1 in a draw is rebuilt from the perturbed tables:**
  - f_max,H^(d) from the perturbed C_A,H and x_Asc,H;
  - f_A,H^(d) = min(0.047, f_max,H^(d));
  - c_A,H^(d) = f_A,H^(d)·x_Asc,H^(d), and K_flux,H^(d) from that.
  - c_o,H is ours and is not perturbed.
- **Invalid draw,** for a scenario: any of
  - a perturbed C_A,H that is not PSD (λ_min < −1e-12·λ_max);
  - a diagonal entry of V ≤ 0;
  - V indefinite under §6.4;
  - for S1 only, the 2|H|×2|H| joint check or either containment check of §6.3 failing.
  - Invalid draws are counted per scenario and excluded.
- **χ²_0** is the scenario χ² with the tables as printed.
- **Rule:** a governing scenario is "rounding-limited" if any of these holds:
  - the 16–84% interval of p over its valid draws contains 0.05;
  - (χ²_84 − χ²_16)/2 > 0.10·χ²_0;
  - more than 25 of the 500 draws are invalid for it.
- Reference measurements (`tier3-design-cond/asc_cov_cond-output.txt`, sha256 7ef382f6…): the smallest eigenvalue of
  C_A moves up to 22.5% at p95 under this perturbation. No draw went non-PSD.

### 6.6 Readings (governed by S0 and S1 on H; written before any number)

**Order of evaluation:**
1. The §5.3 STOP controls (C-CV, C-NULL, C-PSD), C-JAC and C-BUMP's V2. Any failure means §5.4.
2. |H| ≥ 10, or §5.4.
3. S0 valid under §6.4, or §5.4.
4. Is S1 valid under **both** §6.3 and §6.4?
   - If yes, both scenarios govern: use table A.
   - If no, S0 alone governs: use table B, with the qualifier "flux scenario invalid".
5. C-ROUND's qualifiers for each governing scenario (§6.5).
6. The reading.

**Table A, both S0 and S1 valid:**

| p_S0 | p_S1 | Headline label |
|---|---|---|
| ≥ 0.05 | ≥ 0.05 | "Consistent (indicative)" |
| < 0.05 | < 0.05 | "Tension (indicative)" |
| one ≥ 0.05, the other < 0.05 | | "Correlation-dependent; undecided" |

**Table B, S0 alone (S1 invalid):**

| p_S0 | Headline label |
|---|---|
| ≥ 0.05 | "Consistent (indicative; S0 only)" |
| < 0.05 | "Tension (indicative; S0 only)" |

**Qualifiers** attach to the headline and never replace it:
- "rounding-limited" if any **governing** scenario is rounding-limited (§6.5). Under table B, that means S0 only.
- "estimator-limited (KNOWN_ISSUES 77)" if C-BUMP's V1 exceeds its bars (§5.3).
- "flux scenario invalid" when table B is used.

**Descriptive only:**
- The 2-super-cell χ² (continuity against 1.68/2), only when all its constituents are in H (§6.1).
- S2 and its ρ* scan.
- The all-supported-cell statistic (§6.1).
- None of them governs.

**Never used:**
- the words PASS or goodness of fit;
- any combination or average of the two measurements;
- any statement about MINERvA's shared systematics beyond the flux-normalization scenario.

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
- **§5.4's fallback** (its full trigger list is §5.4's: a STOP from C-CV, C-NULL or C-PSD; a C-JAC failure; C-BUMP's
  V2 failing; |H| < 10; S0 invalid under §6.4; or the bulk not complete by 2026-12-10T23:59Z) is descriptive only.
  It is printed only if the director rules it in, labelled "not a covariance of the refined product".
- **The covariance cost after r2** drops family B: ≈ 14-41 CPU node-h, cap 60.
  - That is 298 unfolds (294 component + 4 control; §5.1) at 0.042-0.13 node-h each, plus about 1-2 node-h for the dumps.
  - The CV leg also writes its per-event ν·w_truth and the E_avail^Asc column, for C-JAC (b): the CV event payload
    only, in the CV unfold's own job, inside the cap. No other leg writes one.
  - A bank re-dump, if the June/July banks were purged, adds 2-5 within the cap.
- **A dependency:** C-CV needs EAVAIL139-V1's row 2i (RE-1 P4 at 139.57) to exist before the covariance pilot.

## 8. CANNOT AUTHORIZE

- any run, connect or read of the S1 dumps (cov2d's fence, then a binding, then a GO);
- any change to our reported E_avail or its covariance;
- note wording (Joseph's);
- any reading other than §6.6's;
- any change of a frozen convention (§2's STOP rules, §5.1's B choice, §6's scenarios) without a new declaration.
