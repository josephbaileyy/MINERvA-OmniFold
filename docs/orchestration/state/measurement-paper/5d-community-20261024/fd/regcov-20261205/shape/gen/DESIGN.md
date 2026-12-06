# REGCOV v1.4 design: generator comparisons in the REGCOV regions, (b) split at W = 2.2, and a mode-decomposition price (2026-12-05)

**By** limitation-resolver, for the director to bind. **Item:** the director's items 2 and 3 of 12-05, as one note
(ruled). They are queued after v1.3 and use committed inputs only. rewrite-helper's codex-school2 scoping read
(`~/codex-reports/note-measurement/reads-20261205/scope-claims/SUMMARY.md`) lists the inputs.

**No v1.4 number exists.** The predictions were inspected only for keys, shapes and metadata.

## 1. The predictions (committed; analysis convention)

| id | file | generator | support |
|---|---|---|---|
| TUNE | `fetch/run-1/out-rcf.ugPCte/files/mnvtune_v1_xsec5d.npz` (v1.1's) | MINERvA Tune v1 (analysis MC truth) | full |
| GCV | `phase1/mp2/s2-receipts/harm_a/harmonized_genie_cv.npz` | GENIE 2.12.10, CH, no MEC | E_ν 0–100 GeV |
| GMEC | `phase1/mp2/s2-receipts/harm_a/harmonized_genie_mec.npz` | GENIE 2.12.10 + Valencia MEC, CH | E_ν 0–100 GeV |
| NUH | `phase1/mp2/s2-receipts/harm_a/harmonized_nuwro_ch.npz` | NuWro 21.09, CH | E_ν 0.5–100 GeV |
| GIB | `phase1/mp2/s2-receipts/harm_b/harmonized_gibuu_ch.npz` | GiBUU, CH | E_ν 0–20 GeV: **support-limited** |

- **The pins** are in `ben-b-20261124/codex-school-sweep.md:32–35` (commit `dac42a094`). Each file is checked against
  its pin before it is read. The committed GiBUU file is the earlier `harm_b` version (`:28`); a later
  re-harmonization has a separate receipt and is not used here.
- **The analysis convention** is MP-2's frozen feature contract (`phase1/mp2/FEATURE-CONTRACT-DRAFT.md:101–125`):
  - a drawn analysis ν direction, with the whole event rotated;
  - W with the struck-nucleon mass and the beam-axis θ (`GetTrueExperimentersW`);
  - MAT's E_avail;
  - the phase-space decision on the rotated muon.
  - So NUH, unlike v1.1's NuWro file, is in the analysis definitions. This is shown from the producer, which the
    director made the condition for NuWro in (b) (12-05):
    - **The producer:** `measurement-paper/phase1/mp2/mp2_s2_harmonize.py` at `dac42a094`. Its sha256 is `3e1ad6e2…`,
      the code sha recorded in `harm_a/s2_harmonize.controls.json` `code.__main__`. It is committed in the same commit
      as the grids.
    - **The muon:** `harmonize()` draws the analysis-MC ν direction (`:169–170`) and rotates the lepton by it (`:171`).
      pT and p∥ come from the rotated muon (`:172`), and the phase-space cut is applied to them (`:173–176`). The angle
      is therefore measured in the analysis frame, not the generator's ν axis.
    - **W:** `W = G5.w_struck(enu, lE, pzl, pmu, hit)` (`:178`), on the rotated p∥. `w_struck` is
      `CVUniverse::GetTrueExperimentersW` with the struck-nucleon mass, and NaN where W² < 0
      (`3d-unfolding/genie/gen_to_xsec5d.py:123–130` at `dac42a094`).
    - **NuWro's struck nucleon:** `in[1].pdg` for one initial nucleon. Two struck nucleons (2p2h) and one take the
      default mass (`:341–342`), as the contract states (`FEATURE-CONTRACT-DRAFT.md:119–120`).
    - **The grid is the analysis-convention binning, not the frozen one.** Control N reproduces the frozen
      generator-definition product only by histogramming on the frozen readers' native scalars (`:9–12`;
      `S2-IMPLEMENTATION.md:24`). The committed harmonized NuWro grid itself differs from v1.1's frozen
      `nuwro_CH_xsec5d_full.npz`: the maximum cell relative difference is 590 and the zero-cell patterns differ
      (checked on the predictions only, 12-05).
    - **So NuWro joins (b), with NUH,** under the director's condition (§6, Choice 1).
- **No edges.** The harmonized files carry `xsec_flat`, `sumw2_flat`, `nevt_flat`, `xsec_H_part`, `shape` and
  `meta_json`, but no `edges_*` keys, so v1.1's `prediction()` cannot read them. A local loader checks the pin, the
  `shape` field equal to `fine_shape()` with no `int()` truncation, length 65,856, finiteness and sumw2 ≥ 0. It takes
  the grid from the pin and the contract, since the file carries none.
- **GiBUU** covers E_ν < 20 GeV only. Its total and its shares miss the high-energy part, which matters most in (b). It
  is printed with "support-limited (E_ν < 20 GeV)" and never decides wording.

## 2. The regions

v1.3's rows, unchanged, are (a), (b), (a1), (a2) and T. Added:
- **(b1)** E_avail ≥ 1.5 GeV, W ∈ [1.8, 2.2), and **(b2)** E_avail ≥ 1.5 GeV, W ≥ 2.2: (b) split at the W = 2.2 fine
  edge (item 3);
- **recoil controls next to (a)**, which are FINE unions:
  - **(c1)** E_avail ∈ [0.4, 0.8), q3 ∈ [0.4, 1.2), the next E_avail band up;
  - **(c2)** E_avail < 0.4, q3 ∈ [1.2, 2.0), the next q3 band up. **Choice 2:** the controls.
- C-REGION adds literal cell counts and the checks (b1) + (b2) = (b), and every row ≤ T.

## 3. The covariance and the readout

- **The same combined covariance as v1.3**, built on the extended rows: field-standard (v1.1's `blocks_on`) plus V_resp
  (build_cresp's recipe).
- **C-PREV3:** the first five rows reproduce v1.3's V5 + V_resp, r, ρ and z to 1e-12. The added rows change nothing
  already published.
- **For each region and each prediction g** ∈ {TUNE, GCV, GMEC, NUH, GIB}:
  - **raw:** f_R/g_R and z_raw = (f_R − g_R)/√(V_RR + V_g,RR), with the combined covariance;
  - **normalization-free:** ρ_g = g_R/g_T and z_shape,combined against r_R, as in v1.3;
  - the totals f_T/g_T for each g.
- **The MINERvA-style 2p2h comparison in (a), (a1), (a2), (c1) and (c2)** (item 2):
  - GMEC − GCV is the Valencia MEC contribution in each region, raw and as a share, with its MC σ;
  - beside it, the data's excess over GCV and over Tune v1.
  - Printed only. No "multinucleon" wording is formed. The scoping ceiling, "consistent with additional 2p2h strength in
    that model", is a note-text decision for JE and the director, and inclusive data cannot identify 2p2h events.
- **The (b1)/(b2) split** (item 3): the share contrasts against each generator, and their correlation. Printed only.
  No "DIS" wording; the scoping ceiling is "an excess in kinematics where simulations predict DIS dominance".

## 4. Controls

- **C-IN:** every pin, before it is read. regresp.py, regshape.py and build_cresp.py are imported unchanged and
  sha-checked.
- **C-REGION.**
- **C-PREV3.**
- **C-PRED-H:** each harmonized file's shape, finiteness and sumw2 ≥ 0. Its g_T must be positive, and for GIB the share
  of g_T above E_ν 20 GeV is stated as unavailable, not zero.
- **C-PSD and C-NORM** as in v1.3.
- **Tests and mutants** on copies, with a baseline.

## 5. The mode decomposition (item 3): a price only

- **What is committed:** `3d-unfolding/genie/gen5d_mode_components.py` gives E_avail marginals only, which cannot be
  projected onto (b), (b1) or (b2).
- **Where the mode tags are:** GST has `mec` and the scattering flags, and the MP-2 dump has `mc_intType`. Both are on
  NERSC.
- **What it would take:**
  - one NERSC job reweighting the GENIE CV and MEC GST samples by mode on the fine grid, then projecting onto the
    regions;
  - the scoping cites about 39 core-s per GENIE pass (estimate);
  - with packaging, a cov2d fence on the full read set, an ack and a GO on AC, about 0.05 node-h plus a session of
    setup.
  - Tune v1's own modes would need the MCgen `mc_intType` dump, which is a larger read.
- **Not built** unless the director orders it. Note too that the NERSC cert expires 12-06 06:24Z.

## 6. For the director (recommendation, then default)

1. **NuWro in (b): ruled YES by the director (12-05), on the condition §1 now meets** (the producer lines for W and
   the muon angle).
   - Labelled "NuWro 21.09 on hydrocarbon, analysis convention (MP-2 harmonized)".
   - v1.1's NuWro file stays out of (b).
   - It never decides wording.
2. **The recoil controls: ruled YES (12-05), as context only.** They never decide a wording class.
3. **(b1) and (b2):** the combined (field + response) share σ, under the signed rule. There is no region-specific
   wording unless the combined z_shape is ≥ +2 or ≤ −2 (ruled 12-05).
4. **Wording.** None from v1.4 without a JE round. The signed rule and "not a calibrated significance" apply to any z
   quoted.

**Price:** 0 node-h for the local build, one laptop pass, about a minute.

**Order:** design binding, then code, tests and mutants, then shas, the GO, one run, the record committed unread, and a
one-round read (codex-school2 + Sonnet 5.5).

**MEASURES:** generator contrasts, raw and normalization-free, in the REGCOV regions, the (b) split and the recoil
controls, with v1.3's combined uncertainty.

**CANNOT AUTHORIZE:** note text; channel identification; GiBUU above 20 GeV.

## v1.4.1 (2026-12-05): the director's ruling on read r1

The director ruled D1–D7 from read r1 (`reads/r1/`, triage of 2026-12-05) to be patched now. The patch changes no
existing number or class. It writes `run-2/`, and `run-1/` stays as committed.

- **D1 GiBUU's charm.** `harm_b` leaves charm hadrons undecayed in events carrying 7.90e-3 of GiBUU's in-grid rate.
  The other predictions decay them (MP-2 `S2-IMPLEMENTATION.md:225-235`). The decayed `harm_c` grid is not committed
  (`:650-680`).
  - GiBUU's label states this.
  - `gib_support` records it, with a per-region bound `gib_charm_bound_rel` = 7.91e-3 × g_T/g_R. That is "an upper
    bound, not measured".
  - Until a record carries this disclosure, GiBUU is quoted nowhere (director).
- **D2.** `gib_support` states that the share of g_T above E_ν 20 GeV is unavailable, not zero, as §4 C-PRED-H requires.
- **D3.** C-PSD also runs on the propagated share covariance V_r. Its rank is at most 6, because (a) = (a1) + (a2) and
  (b) = (b1) + (b2).
- **D4.** C-PREV3 also compares Tune v1's share ρ for (a), (b), (a1) and (a2) with v1.2's `rho_tune`.
- **D5.** `valencia_mec.sigma_mc_share` is the MC σ of the share difference. GCV and GMEC are treated as independent
  samples, as `sigma_mc` treats them.
- **D6.**
  - The NuWro note names v1.3 as a frozen-grid user too.
  - `nuwro_frozen_vs_harmonized` records v1.2's frozen-grid share against the harmonized NUH share in (a), (b), (a1)
    and (a2).
  - The Tune v1 label names its target.
- **D7 tests:**
  - the non-Tune predictions are shaped, so their z_shape is not zero;
  - every other prediction, GiBUU included, crosses ±2 in (b1) and (b2) while the class follows Tune v1;
  - the signed rule is asserted literally at ±2 and just inside;
  - SHARE-BELOW is asserted through the readout;
  - (c1) has a negative case;
  - an `assemble()` success path covers the stage's wiring (V_c = V_f + V_resp, both C-PSD, C-NORM, C-RUN1).
- **C-RUN1.**
  - Every field of run-1's `gen.json` (sha256 `f132d35a…`) must be reproduced exactly (==, same type), except the
    declared changes: `label`, `nuwro_note` and `c_prev3`.
  - New fields may be added.
  - The declared changes found are recorded.
- **The split.** `split_information_beyond_tune_prior` is "UNVERIFIED" on (b1), (b2) and the record. It stays so until
  the FD-PRR A7 projection is fetched and read (director, 2026-12-05).
