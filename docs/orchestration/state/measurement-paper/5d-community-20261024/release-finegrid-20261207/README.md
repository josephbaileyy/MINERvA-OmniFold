<!-- INTERNAL STATUS (removed before deposit). DRAFT rev 3, 2026-12-07, under
docs/orchestration/DECISION-20261207-joseph-fine-grid-replica-release-scope.md. Rev 1 was read by agy
(gemini-4-hydrogen-high), verdict REVISE with 8 fixes; rev 2 made them. agy's re-read of rev 2 was ACCEPT WITH MINOR (3 fixes); rev 3
makes them. Nothing has been uploaded; publishing the
deposit is Joseph's act alone. 10,284 of the files are on HPSS tape only; staging them is a later fenced connect with
its own GO, and a file staged from a tar-verified group is hashed against its pin when it is staged. -->

# Fine-grid per-replica files of the MINERvA five-observable cross section: usage

## 1. What this set is

The measurement unfolds the charged-current muon-neutrino cross section in five observables at once:
- the muon's transverse momentum pT;
- its momentum along the beam p∥;
- the available hadronic energy E_avail;
- the three-momentum transfer q3;
- the hadronic invariant mass W.

All are in GeV, with c = 1. The result is reported as a cross section in 16 cells, R00–R15. The 16 cells are made of
32 coarse boxes, on the edges pT {0, 0.7, 4.5}, p∥ {1.5, 4.5, 60}, E_avail {0, 0.8, 100}, q3 {0, 2.0, 100} and
W {0, 1.8, 100} (`nd-unfolding/s5p_stage1_inspect.py:47-48`). The box-to-cell map is
`nd-unfolding/pv-ladder/readouts/h2_definition.json` (sha256 `b6790761…`, `nd-unfolding/s1_assemble.py:43`).

**How the covariance was built.** The covariance of those 16 numbers was built by repeating the unfolding many times:
- on resampled data;
- with each systematic shifted;
- with other estimator seeds;
- on pseudo-data for closure and coverage tests.

Every such repetition was saved one step before the sum into the 16 cells, on a fine five-dimensional grid of 65,856
bins (§4). This set is those files. Each file holds one repetition's unfolded cross section on that grid. Section 3
lists the few files that are something else.

**What the set does not hold:**
- **No per-event weights.** No repetition's per-event weights were ever kept. Every writer saved only the binned
  result:
  - `nd-unfolding/s5p_numerics.py:214` (data replicas, universes, laterals, seeds);
  - `nd-unfolding/s5p_nullexp.py:352` and `nd-unfolding/s5n_pseudo.py:427-430` (pseudo-data);
  - `nd-unfolding/ll5d_b.py:273` (the coverage toys);
  - the unfold itself fills the fine histogram with the per-event weights and keeps only the histogram
    (`nd-unfolding/s5c_unfold.py:138`).
- **Nothing finer than the fine grid.** A binning whose bins are not unions of fine bins cannot be formed from these
  files.

## 2. Terms

| term | meaning here |
|---|---|
| unfold | one run of the unfolding: data or pseudo-data in, a cross section on the fine grid out |
| CV, central | the nominal unfold of the real data, with every systematic at its central value |
| bootstrap replica | an unfold of a resampled copy of the data. Here each is refit, and each also changes the unfolding's numerical jitter seed (set A) |
| universe | an unfold with one systematic parameter shifted to one sampled value. A band is the set of universes for one systematic |
| lateral band | a systematic given as two shifted unfolds (−1σ and +1σ), not as sampled universes |
| estimator seed | the random seed of the machine-learning classifiers inside the unfolding |
| species response (C_resp) | unfolds with one particle species' calorimetric response shifted by ±1σ (proton, meson, EM, other; plus cross-talk, and a zero shift) |
| run periods (C_PL,5D) | unfolds of three subsets of the data taken in different running periods (PA, PB, PC), and of all of it (ALL), each against its own MC truth prediction |
| model spread (C_model,5D) | unfolds of fake data generated with other neutrino event generators (GENIE with MEC, NuWro, GiBUU), against the default tune (MnvTune v1) |
| pseudo-experiment, toy | an unfold of a pseudo-data sample drawn from a known truth, used to test closure (does the unfold return the truth?) and coverage (do the error bars cover it at the stated rate?) |
| G18, AR23 | two GENIE v3 tunes held out of the analysis, G18_10a_02_11b and AR23_20i_00_000 (`docs/orchestration/state/measurement-paper/5d-community-20261024/FD-1B-DECLARATION.md:38-39`). Each is used as the true model of a set of coverage pseudo-experiments |
| like-for-like | the coverage test in which the covariance is rebuilt at each of those two truths, by the same recipe, before the toys are graded (`docs/orchestration/state/measurement-paper/5d-community-20261024/LL5D-DECLARATION.md`, its title and the COV2D design it cites) |
| F0, A7, s5e, Stage 0c, LL5D, L-5D-PV, MP-1, 5B | internal names of the studies that made each set. They carry no physics meaning here; they are kept only so that each file can be traced to its record (§8) |
| P5 | only the records' name for one file, `k1_p5_rerun.npz` (§7) |
| POT | protons on target, the data exposure |
| MAT `CalcCovMx` | the MINERvA Analysis Toolkit's covariance of a band of universes (§5) |
| HPSS | NERSC's tape archive. A file "on tape" is in a tar there, and must be staged before use |

## 3. The files, and how each copy was verified

[`RELEASE-MANIFEST.tsv`](RELEASE-MANIFEST.tsv) has one row per file, with these columns:
- `ensemble`, `set` and `replica_id`. For the 1,200 LL5D toys, `replica_id` is `see file_name`: a toy is
  identified by the seed of its pseudo-data, which its file name carries;
- `content`: `fine-grid unfold`, `fine-grid MC truth prediction` or `16-cell built matrix`;
- `file_name`, `sha256` and `bytes`;
- `location`: `repo:<path>` in the MINERvA-OmniFold repository, or `hpss:<tar>#<member>`, where the member is the
  original path without its leading `/`;
- `verification`;
- `pin`: the committed record line that pins the sha256;
- `bytes_record`: where the size comes from.

[`RELEASE-TOTALS.tsv`](RELEASE-TOTALS.tsv) gives the totals.

**The verification column has three values:**
- **in git:** the file is in the repository, and its sha256 equals its pin (hashed when the manifest is made).
- **on tape, every member re-read:** the archive's record re-read every member from tape and compared it with its pin.
  This covers `mnv-rsn-inputs-20261111`, whose record reads "ARCHIVE PASS: all three groups archived, hash-verified and
  every member re-read from HPSS"
  (`docs/orchestration/state/measurement-paper/5d-community-20261024/fd/referee-sensitivity-20261111/hpss/run-20261112/README.md:7`),
  and `mnv-ll5d-unfolds-r2-20261116`
  (`docs/orchestration/state/measurement-paper/5d-community-20261024/fd/receipts-ll5d/hpss-u/README.md:41`).
- **on tape, tar-verified with one member re-read:** the archive `mnv-at-risk-20261111` checked each tar (htar CRC
  verify, then hsi hashverify) and retrieved, per group, the manifest and the one smallest file
  (`docs/orchestration/state/measurement-paper/5d-community-20261024/fd/retention-20261110/hpss-20261111/README.md:50-53`).
  It is "NOT CITABLE FOR ... a full retrieval test" (`:96-98`). Any file staged from such a group is hashed against its
  pin when it is staged.

None of the tape records is a tested restore to disk.

| ensemble | files | bytes | content | verification | what it is |
|---|---:|---:|---|---|---|
| C_stat set A | 50 | 4,703,135 | fine-grid unfold | 20 in git (b1–b20); 30 tar-verified (`mnv-at-risk-20261111/cstat.tar`) | 50 refit bootstrap replicas of the data. b1–b20 are also the seed-42 member of C_seed |
| central (CV) result | 1 | 95,564 | fine-grid unfold | tar-verified (`central.tar`) | the nominal data unfold. Its sha256 is pinned at `nd-unfolding/s1_assemble.py:49` |
| universes | 175 | 16,814,645 | fine-grid unfold | in git | 38 systematic bands: 36 with 2 universes, one with 3, the flux band with 100 |
| laterals | 10 | 955,693 | fine-grid unfold | in git | 5 lateral bands × 2 endpoints |
| C_seed | 80 | 7,527,539 | fine-grid unfold | in git | estimator seeds 45, 48, 51 and 54 × bootstrap replicas 1–20. **Each is bitwise equal to the seed-42 file of the same replica** (§6) |
| C_resp | 12 | 1,064,159 | 11 fine-grid unfolds; 1 16-cell built matrix | 11 in git; `cresp.npz` tar-verified (`s1_cmodel_cresp_tables.tar`) | species response: 5 species × ±1, plus the zero shift; and the built 16 × 16 block |
| C_PL,5D | 38 | 3,898,100 | 34 fine-grid unfolds; 4 fine-grid MC truth predictions | tar-verified (`cpl.tar`) | ALL's CV (1 file), and for each of PA, PB and PC its CV plus 10 bootstrap replicas (33 files), plus 4 MC truths (ALL, PA, PB, PC) |
| LL5D toys | 1,200 | 421,937,891 | fine-grid unfold | every member re-read (`mnv-ll5d-unfolds-r2-20261116/toys.tar`) | like-for-like coverage pseudo-experiments: 600 per truth (G18, AR23) |
| LL5D null roles | 454 | 76,233,291 | fine-grid unfold | every member re-read (`null_roles.tar`) | the unfolds that rebuild the covariance at each of the two truths, 227 per truth |
| LL5D extras | 8 | 1,135,872 | fine-grid unfold | every member re-read (`extras.tar`) | internal checks of the LL5D machinery: 4 clipped-mean unfolds (`nd-unfolding/ll5d_b.py:275-281`) and 4 procedure-control unfolds (`ll5d_b.py:223-231`) |
| closure and coverage (F0, 8,545) | 8,545 | 1,581,514,109 | fine-grid unfold | tar-verified (`f0b.tar`) | the pseudo-experiments the 16-cell closure and coverage grading used: A7 calibration 7,176, A7 power 1,147, A7 f4 80, s5e 120, Stage 0c GiBUU 20, NuWro closure 2 (`docs/orchestration/state/measurement-paper/5d-community-20261024/FD-F0-DECLARATION.md`) |
| model spread | 7 | 766,271 | 6 fine-grid unfolds; 1 16-cell built matrix | the 6 re-read member by member (`mnv-rsn-inputs-20261111/pvl_products.tar`); `cmodel_5d.npz` tar-verified (`s1_cmodel_cresp_tables.tar`) | the six generator fake-data unfolds (`nd-unfolding/pv-ladder/build_cmodel5d.py:54-60`), and the built fractional 16 × 16 C_model,5D |
| **all rows** | **10,580** | **2,116,646,269** | | 296 in git (28,230,953 B); 1,668 every member re-read (500,067,369 B); 8,616 tar-verified (1,588,347,947 B) | |
| **distinct files** | **10,578** | **2,116,269,282** | | | the two NuWro-closure files appear in both F0 and the model spread |

**Left out:** LL5D's 97 access-time sidecar JSON files. They are on the same archive but hold no cross section.

## 4. What a file holds

**The grid** (`nd-unfolding/s5p_stage1_inspect.py:37-43`) has its axes in the order pT, p∥, E_avail, q3, W:

| axis | bins | edges (GeV) |
|---|---:|---|
| pT | 14 | 0, 0.07, 0.15, 0.25, 0.33, 0.4, 0.47, 0.55, 0.7, 0.85, 1.0, 1.25, 1.5, 2.5, 4.5 |
| p∥ | 16 | 1.5, 2.0, 2.5, 3.0, 3.5, 4.0, 4.5, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 15.0, 20.0, 40.0, 60.0 |
| E_avail | 7 | 0, 0.1, 0.2, 0.4, 0.8, 1.5, 3.0, 100 |
| q3 | 7 | 0, 0.2, 0.4, 0.6, 0.8, 1.2, 2.0, 100 |
| W | 6 | 0, 1.1, 1.4, 1.8, 2.2, 3.0, 100 |

- **Flattening and units.** Arrays are flattened in C order: index = (((i_pT × 16 + i_p∥) × 7 + i_E) × 7 + i_q3) × 6 + i_W.
  The values are differential cross sections, per unit of the five observables.
- **Bin contents.** A bin's content is `x_f × vol_f`, where `vol_f` is the product of its five widths. The last
  E_avail, q3 and W bins run up to the edge 100 GeV, which is how their widths are computed
  (`nd-unfolding/s5p_stage1_inspect.py:105-111`).
- **Cells.** A cell is the sum of its fine bins' contents (`nd-unfolding/s1_assemble.py:119-122`).

**The keys.** These are listed from each writer's code. The 296 committed files (the first two rows) were loaded: each
has exactly `xsec_flat` (65,856 float64), `shape` and `meta`. The files on tape were not opened.

| files | keys |
|---|---|
| data replicas, central, laterals, seeds, C_resp unfolds, C_PL,5D unfolds (`s5p_numerics.py:214`; for C_PL,5D, `fd_ct_periods.py:164-165`) | `xsec_flat` (65,856 float64), `shape` (`[14 16 7 7 6]`), `meta` (a JSON string) |
| universes (`s5p_universe.py:238`) | `xsec_flat`, `shape`, `meta` |
| model-spread unfolds (`pv-ladder/pvl_unfold.py:198-201`) | `xsec_flat`, `shape`, `meta`; the two closure files also `xtrue_flat` |
| A7 pseudo-experiments (`s5p_nullexp.py:352`) | `xsec_flat`, `xtrue_flat` (the truth on the same grid), `meta`; no `shape` |
| pseudo-data written by `s5n_pseudo.py:427-430` | `xsec_flat`, `shape`, `xtrue_flat`, `meta` |
| LL5D toys, 1,200 (`ll5d_b.py:273`) | `xsec_flat`, `xtrue_flat`, `clip_reco_fine`, `clip_truth_wt_fine`, `clip_tdw_fine` (`ll5d_b.py:173-175`), `meta`; no `shape` |
| LL5D central, seed and block unfolds, 354 (`ll5d_b.py:251`), and clipped-mean unfolds, 4 (`:281`) | `xsec_flat`, `xtrue_flat`, `meta`; no `shape` |
| LL5D stat replicas, 100 (`ll5d_b.py:259`), and procedure controls, 4 (`:231`) | `xsec_flat`, `meta` only: **no `xtrue_flat`** and no `shape` |
| C_PL,5D MC truths (`s5p_mc_truth_pred.py:56-58`) | `xsec_flat`, `sumw2_flat`, `nevt_flat`, `shape`, `edges_<axis>`, `meta_json` |
| `cresp.npz` (`build_cresp.py:196`, `:205`) | `C_resp`, `C_total_resp`, one `C_resp_<species>` per species, `meta`: 16 × 16 matrices on R00–R15 |
| `cmodel_5d.npz` (`pv-ladder/build_cmodel5d.py:254`) | `C_model` (fractional), `C_abs`, `S` (the shift vectors s_k), `x` (the nominal cell integrals), `cells`: on R00–R15 |

**The pT edges are not the published ones.** The pT and p∥ axes are this analysis's own two-dimensional muon grid.
- It differs from MINERvA's published two-dimensional grid at three pT edges: here 0.07, 0.33 and 0.47 GeV; published
  0.075, 0.325 and 0.475 GeV (`docs/orchestration/state/ibu-chi2-20261123/edges/README.md:1-10`).
- The p∥ edges are the same.
- So the published pT bins on either side of those three edges cannot be formed exactly from these files.

## 5. How the 16-cell covariance is built from these files

**Notation.**
- `x` is a file's `xsec_flat`.
- `U` is the 16 × 65,856 matrix whose entry (c, f) is `vol_f` when fine bin f lies in cell c, and 0 otherwise
  (`nd-unfolding/s1_assemble.py:103-122`). `U x` is then the file's 16 cell values.
- `f = U x(central)` (`s1_assemble.py:313`).

The blocks:
- **C_stat** = the sample covariance (ddof 1) of `U x(b)` over the 50 bootstrap replicas (`s1_assemble.py:316-321`).
- **Each universe band** with universes `x_1 … x_N` and weights `w_i`:
  - μ = Σ w_i U x_i / Σ w_i, and C_band = Σ w_i (U x_i − μ)(U x_i − μ)ᵀ / Σ w_i (`s1_assemble.py:125-130`, applied
    at `:323-329`).
  - All weights are 1 except in the flux band. There they are the ν-e scattering and inverse-muon-decay constraint
    weights, the first 100 `Flux` entries of the constraint file (`s1_assemble.py:133-144`).
- **Each lateral band:** the same formula over its two endpoints. With two endpoints it equals d dᵀ, where
  d = (U x(+1σ) − U x(−1σ)) / 2 (`s1_assemble.py:331-341`). For the MINOS muon-energy band only, each endpoint's `x`
  is first multiplied, per fine pT bin, by a recorded factor (`s1_assemble.py:152-161`, applied at `:338`).
- **C_norm** = (0.014 f)(0.014 f)ᵀ (`s1_assemble.py:343`, `:50`).
- **C_seed** = the sample covariance (ddof 1) over the five seeds of each seed's mean of `U x` over bootstrap replicas
  1–20 (`s1_assemble.py:344-352`). For these files it is exactly zero (§6).
- **C_e** = C_stat + Σ C_band + Σ C_lateral + C_norm + C_seed (`s1_assemble.py:353`).
- **C_model,5D**, fractional (`nd-unfolding/pv-ladder/build_cmodel5d.py:5-10`, `:159-161`):
  - s_k = (U x_k) / (U x_0) − 1, cell by cell, for k = GENIE+MEC, NuWro and GiBUU, where x_0 is the MnvTune v1
    unfold. Then C_model = Σ_k s_k s_kᵀ.
  - The two closure files of the model-spread set do not enter it. They feed two of the builder's checks
    (`build_cmodel5d.py:174-194`): the positive control, which compares the NuWro shift with the bias of the NuWro
    closure unfold (NuWro fake data unfolded and compared with its own truth); and the closure floor, the largest
    cell bias of the MnvTune v1 closure unfold against its own truth.
  - GiBUU's shape is applied only for p∥ < 10 GeV (`build_cmodel5d.py:67-69`).
  - The absolute block is C_model_abs = diag(f) C_model diag(f) (`s1_assemble.py:251-252`, used at `:361`).
- **C_total** = C_e + C_model_abs (`s1_assemble.py:365`).
- **C_resp** = Σ over the four primary species (proton, meson, EM, other) of d_s d_sᵀ, where
  d_s = (U x_s(+1) − U x_s(−1)) / 2 (`nd-unfolding/build_cresp.py:108-114`, `:181-187`).
  - The cross-talk species is built but not summed.
  - The zero-shift unfold enters only a descriptive curvature ratio (`build_cresp.py:15-16`, `:129-132`, `:186`).
- **C_PL,5D**, relative (`nd-unfolding/fd_ct_periods.py:411`, `:422-426`):
  - For each period P in PA, PB and PC: r_P = (U x_P) / (U T_P), from its CV unfold x_P and its MC truth T_P.
  - m̄ = Σ e_P r_P; g_P = r_P / m̄ − 1; V2 = Σ e_P²; k = V2 / (1 − V2); then P_rel = k Σ e_P g_P g_Pᵀ.
  - The exposure shares e_P come from each period's data POT times its mean flux (`fd_ct_periods.py:392-396`). They
    were recorded as e_PA = 0.5334, e_PB = 0.2945 and e_PC = 0.1721, with k = 0.6691
    (`docs/orchestration/state/measurement-paper/5d-community-20261024/FD-CT-5B-REPORT.md:143`;
    `docs/orchestration/state/measurement-paper/5d-community-20261024/fd/readout/fd_ct_5b_periods.json`).
  - The period bootstrap replicas give only the noise reference: the scatter the period comparison would show from
    bootstrap noise alone (`fd_ct_periods.py:328-340`). They do not enter P_rel.
  - The absolute block is diag(f) P_rel diag(f) (`nd-unfolding/fd_cpl_addition.py:196`, `:201`).
- **The reported 16-cell matrix** = C_e + C_model_abs + C_resp + C_PL,5D
  (`nd-unfolding/fd_supplement_covariances.py:42-43`).

**Inputs that are not release files**, all in the repository:
- the cell map, `nd-unfolding/pv-ladder/readouts/h2_definition.json` (sha256 `b6790761…`);
- the flux constraint weights,
  `docs/orchestration/state/ben-b-20261124/blocks5d-20261124/run-20261124/session/records/fetch-b5d/sorted_NuEConstraint_FHC_RHC_IMD.txt`
  (`e38ad7d2…`);
- the MINOS factors, `docs/orchestration/state/2d-closeout/c04-repair/products/minos_rescaled.npz` (`8912376e…`);
- the exposure shares, in `fd_ct_5b_periods.json`.

These three sha256s are the pins at `s1_assemble.py:43`, `:45` and `:46`.

**Using another binning.** Use the formulas above with your own `U`: one row per bin of yours, holding `vol_f` for
each fine bin inside it, where each bin is a union of whole fine bins (§4).
- Apply the MINOS factor to `x` before `U`.
- The ratios in C_model,5D and C_PL,5D need every bin's denominator, (U x_0) and (U T_P), to be positive.
- Do not run the scripts on another binning. `s1_assemble.py`, `build_cresp.py`, `build_cmodel5d.py` and
  `fd_ct_periods.py` are fixed to the 16 cells and refuse other definitions.

## 6. Limits a user must know

1. **The estimator-seed files carry no seed spread.** The `xsec_flat` of all 80 seed files is bitwise equal to the
   seed-42 file of the same bootstrap replica, so C_seed is exactly zero in every cell
   (`docs/orchestration/state/measurement-paper/5d-community-20261024/S1-REPORT.md:34`, §7 at `:310-330`). The record
   finds the zero is by construction: every classifier's histogram bins are built from all rows, with bagging and
   feature subsampling off (`S1-REPORT.md:478-482`). It leaves the interpretation open. For a user:
   - these files cannot estimate an estimator-seed uncertainty at any binning;
   - the 16-cell covariance contains no seed term;
   - the seed files add nothing to the rank of a covariance built from the set.
2. **The covariance at fine binnings is singular, and at coarser ones it can be singular or badly conditioned.** A
   block built from N vectors by a mean-centred covariance has rank at most N − 1. A block built from one vector has
   rank 1. So:
   - C_stat ≤ 49 (50 replicas);
   - the 38 bands ≤ 137 in all (175 universes − 38; the weighted flux band too);
   - the five laterals ≤ 1 each;
   - C_norm = 1;
   - C_seed ≤ 4 by construction, and 0 for these files;
   - C_model,5D ≤ 3 (three shifts);
   - C_resp ≤ 4 (four species);
   - C_PL,5D ≤ 2 (three periods with Σ e_P g_P = 0).

   **(arithmetic)** So C_e has rank at most 196 (192 for these files), and the full reported form at most 205 (201),
   at any binning. Any binning with more than 205 bins gives a singular matrix: the 65,856-bin grid, and the 224 cells
   of the 14 × 16 muon grid alone. With fewer bins it can still be badly conditioned. A χ² at such a binning needs a
   stated regularization (shrinkage, for example) or more replicas. Neither is provided here.
3. **Closure and coverage were tested only at the 16 cells.** The grading of the 8,545 F0 pseudo-experiments and the
   LL5D like-for-like coverage toys were both done on R00–R15. No closure or coverage test has been done at any finer
   binning, the fine two-dimensional muon grid included.
   <!-- INTERNAL (removed before deposit). Search: (closure|coverage) within 80 characters of (fine-2D|fine 2D|205 cells|14 x 16|65,856|fine grid|fine-grid), either order (docs/orchestration/CATALOG.md, OUTCOME*, DECISION-*.md) @ 976e879b: 4 lines (CATALOG.md:286 and DECISION-20261207-joseph-fine-grid-replica-release-scope.md:44-46), all saying no such test exists. -->
4. **The three pT edges** differ from the published grid (§4).
5. **Low-support bins.** Every partition the analysis reported passed a support rule: a cell is kept only if its
   expected reconstructed signal and its truth-selected weight at the data POT are both at least 1000
   (`nd-unfolding/s5p_stage1_inspect.py:49`, applied at `:269-276`).
   - The rule was applied to cells, never to single fine bins.
   - Fine bins with little simulated support are in these files.
   - A user's binning should be checked against the same rule. The per-bin support numbers are not part of this set.
6. **No per-event weights and no finer binning** (§1).

## 7. Re-running the C_model,5D build

`nd-unfolding/pv-ladder/build_cmodel5d.py` reads two inputs:
- **The six fake-data unfolds** (§3).
- **P5**, `k1_p5_rerun.npz` (sha256 `e36f3b25459e068cec9dba941f7b3aea8f48c6e22c931fde7c9d315e7b1e8de2`, 95,311 B).
  - It is in the repository at
    `docs/orchestration/state/measurement-paper/5d-community-20261024/fd/receipts-f1/run/cluster/f1b3/prep/k1_p5_rerun.npz`.
  - Its cell integrals enter the builder's absolute C_model, through the nominal control (the builder's check that P5
    and the MnvTune v1 unfold give the same cell integrals), and must equal the MnvTune v1
    unfold's bitwise (`build_cmodel5d.py:216-223`).
  - They do not enter the fractional C_model.

## 8. How the manifest was made

[`make_release_manifest.py`](make_release_manifest.py) runs from the repository root and reads committed records
only:
- the S1 assembly's `SHA256SUMS`;
- MP-1's `unfold_verify.json`;
- the archives' `SHA256SUMS.<group>` and stat records;
- the retention stat run (`docs/orchestration/state/measurement-paper/5d-community-20261024/fd/retention-20261110/receipts/session.txt`, the sizes for the at-risk groups, taken before
  archiving);
- LL5D's pin list (`hpss_ll5d_u_list.tsv`);
- the pins in `build_cmodel5d.py` and `s1_assemble.py`.

**Which sha256s are checked against what:**
- Repository files are hashed and must equal their pins.
- For the central result, the LL5D products and the six fake-data unfolds, the archive's sha256 must also equal an
  independent committed pin.
- For the other at-risk groups (cstat, cpl, f0b, `cresp.npz`, `cmodel_5d.npz`), the archive's manifest is the pin.

**It stops, writing nothing, if:**
- a repository file differs from its pin;
- a tape file has no size record, or its record is in another group;
- any path, member or key is repeated;
- the S1 or C_resp directories hold a file that is not pinned;
- a count differs from the records: 20 + 30 C_stat, 1 central, 175 universes, 10 laterals, 80 seeds, the 11 named
  C_resp unfolds and 1 `cresp.npz`, 38 C_PL,5D split 1/11/11/11/4, 1,200 + 454 + 8 LL5D, 8,545 F0 with its six-way
  split, the 6 pinned fake-data unfolds, and 1 `cmodel_5d.npz`.

The sizes of tape files are the sizes their records give. They were not re-measured.
