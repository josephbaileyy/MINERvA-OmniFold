# DECLARATION IBUCOV-F: the held-out-tune coverage test with binned IBU and a covariance built for IBU the way C_T′ is (rev 1; tier3-design, 2026-11-28)

**Under:** Joseph's "both" (2026-11-28, relayed by the director): IBU coverage (P) now, and (F) on this allocation
**instead of** CENTER2D-NOISE b1, which is deferred to the next allocation. This is (F). (P) is IBUCOV-P (#1458).

**Why:** an external reviewer of the 11-28 note asked whether the held-out-tune joint under-coverage is specific to
OmniFold. The reviewer wanted binned IBU (K = 10, and K = 5) on the same pseudo-data, with COV2D's joint and per-bin
criteria and a consistently built IBU covariance. This study is based on tier3-design's pricing note of 2026-11-28
(`pricing-ibu-coverage-20261128.md`, sha256 `2997688b…`, sent to the director and not committed).

**What this PR authorizes: nothing runs.** The steps after it, each needing its own approval:
1. a code PR, mutants (after the director's load check) and a read;
2. the director's binding;
3. the purge check (a stat-only connect, on a GO), **before** cov2d's ack;
4. cov2d's ack;
5. the re-stage (on a GO);
6. the pilot (on a GO);
7. the bulk (on a GO);
8. the readout (on a GO).

**Timing (director):** after COVFIX P1 W1's and PTMC's needs are clear. No connect before the pilot's GO except the
step-3 purge check and the step-5 staging, each on its own GO.

**This text is fixed before any number below is computed.** Its sha256 goes to the director, who reviews and merges
it. Nothing is tuned on the output.

**MEASURES:** at each held-out tune T ∈ {AR23, G18}, for IBU at K = 10 (primary) and K = 5:
- IBU's own covariance C_T^IBU, built block by block as C_T′ is;
- IBU's own nulls;
- COV2D's per-cell and joint grades of IBU's post-surrogate errors on COV2D's 600 toys.

Beside them, OmniFold's committed grades, and both methods' reduced-matrix grades (no C_model). All of it is
descriptive.

**CANNOT AUTHORIZE:**
- adopting IBU as an estimator, a bias correction or a covariance term (REF-C2C1 §3's admissibility rule and IBUB's
  NOT CITABLE FOR clause stand);
- any change to E_R, Q_R, C_model, COV2D's, G2R's or IBUB's records or verdicts;
- a coverage statement at the data's point;
- testing the quoted 2D statistical block on its own (KI 85 stays open);
- any note, paper or Overleaf text, which is Joseph's;
- any data access. No unfold here reads real data.

**Paths and blobs.** `fd/` paths are under `docs/orchestration/state/measurement-paper/5d-community-20261024/`. Every
committed file below was read at origin/main `0db5dd289a0f998ec4412ada6a66d58ea59cdb9e`. Each sha256 is of the file's
bytes, computed with `shasum -a 256`.

## 1. What is fixed

- **IBU** is REF-C2C1's c2 estimator, as IBUB ran it:
  - binned D'Agostini IBU (RooUnfoldBayes) in the seam of E_R's own driver;
  - every mechanism is `2d-unfolding/ref_c2c1/ref_c2c1.py`'s (`285dd138…`), imported unchanged;
  - E_R's response, prior, efficiency, Stay-Positive refinement and extraction;
  - K = 10 primary and K = 5 beside it. Both come from every unit's per-K npz rows (the scan 1, 2, 3, 4, 5, 10, 15, 20);
    nothing is chosen between them.
- **The toys are COV2D's 600, already unfolded with IBU by IBUB.** Their pre-surrogate IBU errors are committed:
  `fd/receipts-ibub/connect/readout-20261125/<T>/ibub_<T>_errors.npz`, with AR23 `f5fabeac…` and G18 `ea95ec81…`, so
  x̂_IBU = x_true + E_ibu. **No toy is unfolded again.**
- **The realization d̃_T** is COV2D's, the one C_T and C_T′ were built on, at seeds 5,721,000 (G18) and 5,731,000
  (AR23). Every IBU block at T uses that same realization, as COV2D's §4.4 rules.
- **The argv of every unit** is `cov2d_jobs.argv(kind, data_file, extra)` (`09bcc7b9…`, lines 46–59), imported. The
  universe units add G2R's `--miss-map $MAP` (`g2r_jobs.py:64`), exactly as C_T′'s universes did (`g2r_jobs.py:110-117`).
  The IBU seam replaces only the OmniFold call.

## 2. The IBU covariance at each tune (block by block as C_T′)

| block at T | IBU units per tune | how |
|---|---:|---|
| central x̂_T^IBU | 1 | `argv("central", d̃_T)` |
| universe, 38 bands | 175 | `argv("universe", d̃_T, "BAND:IDX") + --miss-map $MAP` |
| lateral, 5 bands | 10 | `argv("lateral", d̃_T, <omnifile>)`. These give IBU's own Δ_b(T), used in the block **and** in the toys' surrogate |
| statistical | 300 | `argv("replica", d̃_T, n)`, n = 1–300 (COV2D's seeds), three streams, sample covariance ddof 1 |
| normalization | 0 | (0.014 x̂_T^IBU)(0.014 x̂_T^IBU)ᵀ |
| **C08, REMADE** | 80 | see below |
| **C_model_abs, CARRIED** | 0 | see below |

**C08, REMADE.**
- **The units:** `argv("replica", d̃_T, n)` with `--seed s` for s ∈ {45, 48, 51, 54}, n = 1–20. The seed-42 column is
  the statistical block's n = 1–20.
- **The block:** C08^IBU = the sample covariance (ddof 1) over the 5 seeds of the per-seed mean of the 20 replicas.
  That is C08_R's definition (`re2c_rollup.py:34-36, 513-518`), applied to IBU.
- **Why remade, not zero and not carried:**
  - IBU's only seed path is E_R's in-process Stay-Positive refinement, so its seed block is neither OmniFold's nor
    surely zero.
  - Carrying OmniFold's would misstate it, and setting it to zero would assume that IBU's seed block vanishes.
  - It costs 80 central-shaped units per tune.

**C_model_abs, CARRIED.**
- **The block:** diag(x̂_T^IBU) C_model diag(x̂_T^IBU), with OmniFold's relative C_model: matrix sha256 `11fe6818…`,
  read through `cov2d_blocks.c_model` (`cmodel_2d.json` `aabc66d1…`).
- **Why carried:**
  - A matched C_model^IBU would need IBU unfolds of the **real data** at the PV-2D generator vertices. That is data
    access, and out of scope here.
  - **Every label that uses C_model says it is carried from OmniFold.**
  - The C_model-independent comparison is grade R, the reduced-matrix grade (§4).

**The assembly.** `cov2d_blocks.assemble`'s universe, lateral, normalization and statistical arithmetic
(`cov2d_blocks.py:119-150`, `db14a300…`), with `re2c_rollup.universe_block` imported. The difference is that C08 is
the remade C08^IBU, not the carried C08_R form.

**The Flux weights and the cells. `re2c_rollup.flux_weights()` is never called.** It opens the protected NuE
constraint file, 12 playlist MC files and 12 playlist data files (`re2c_rollup.py:203-226`).
- `w_flux` and `rep` are read from OmniFold's `blocks_g2r_<T>.npz` (§8, input 13), which stores them
  (`g2r.py:254-261`).
- Control C-FLUX: Σw = 211.01200325082078 and n_eff = 19.060534772246488, exactly (COV2D's logged values, as
  CENTER2D's C-FLUX).

Then:

C_T^IBU = C_univ^IBU + C_lat^IBU + C_norm^IBU + C_stat^IBU + C08^IBU + C_model_abs^IBU,

for each K ∈ {10, 5} separately, from the same units.

**Muon_Energy_MINOS uses X01, by `re2c_rollup.x01`'s own formula** (`re2c_rollup.py:235-253`):
- minos_x^IBU[u] = (H_u ⊙ scale[u][:, None]).ravel(C)[rep], where H_u is the **full** 14 × 16 `hXSec2D` of IBU's
  `Muon_Energy_MINOS_<u>` unit at K;
- `scale` is `minos_rescaled.npz`'s `scale` (§8, input 10). x01 checks its own computed scale against exactly this
  array (`:250-252`), and S5_R's `s3_x01_scale_equals_vl175` is True.
- **x01 itself is not called,** because it also opens the flux file.
- **Its first check is kept in another form (control C-X01):** each MINOS unit's `hFlux_pt` must equal the IBU central
  unit's `hFlux_pt` at the same T to x01's `X01_TOL`. Both are the CV flux, which is what x01's check
  "minos_outputs_divided_by_phi_cv" asserts.

**The totals:** 566 IBU units per tune, 1,132 in all, plus the pilot's 6.

## 3. The errors and the nulls (the nulls are fixed before any IBU error is read against them)

**The errors:**
- E^IBU_K = `cov2d_score.errors(x̂_IBU_K, x_true, natures, Δ^IBU_K(T), C_T^IBU_K)[0]`, with IBU's own lateral shifts
  Δ^IBU_K(T) = `cov2d_score.lateral_deltas` of IBU's lateral vectors at K.
- The natures (`lateral_signs`, `norm_z`) come from COV2D's committed `pseudo_a.json`.
- OmniFold's post-surrogate errors are COV2D's committed `E_<T>.npz`.

**The nulls,** all by `cov2d_null.null_at_T` (`a92c0506…`), imported unchanged, with 2,000,000 vectors at seed
5,742,000:
- **N_full^IBU_K:** IBU's blocks and IBU's universe and lateral vectors (Discrete laws) at K;
- **N_red^IBU_K:** the same laws, on a dict built **from a copy** of the full one. C_T is set to
  C_T^IBU_K − C_model_abs^IBU_K **before** C_model_abs is set to 0, and `C_T_minus` is removed, so `null_at_T`'s
  leave-out-MEC branch (`cov2d_null.py:61-65`) does not run on a half-updated dict.
  - `null_at_T` puts C_model_abs only in the Gaussian (`cov2d_null.py:55-56`). Subtracting it from both sides
    therefore keeps `check_matched` (laws + Gaussian = matrix to 1e-12; `fd_1b_null.py:83-88`).
- **N_red^OF:** the same construction at OmniFold's C_T′ − C_model_abs, with OmniFold's bands, `minos_x` and `w_flux`
  from `blocks_g2r_<T>.npz`.

Each null record is written, and its sha256 printed, before any error is graded against it (G2R's `write_null`
order, `g2r_readout.py:128-143`). A null whose `check_matched` exceeds 1e-12 refuses.

**OmniFold's grade R is frozen before any IBU unit runs.** N_red^OF and OmniFold's grade R (§4) need only committed
records and the local `blocks_g2r_<T>.npz`. So they are computed, and the record's sha256 committed, with the binding,
before the pilot's GO. The readout must reproduce that sha256 (control C-OF-R).

## 4. The grades, the comparison and the labels (fixed here)

**The grades, all by `cov2d_score.score` (`6616e14e…`) with COV2D A5's Cholesky tolerance, at each T:**

| grade | errors | matrix | null | role |
|---|---|---|---|---|
| **R, the reduced-matrix grade (PRIMARY: does not depend on C_model; new)** | E^m | C^m − C_model_abs^m | N_red^m | both methods, m ∈ {OF, IBU10, IBU5} |
| **F, full (SECONDARY: C_model carried from OmniFold)** | E^IBU_K | C_T^IBU_K | N_full^IBU_K | IBU; OmniFold's committed full grade beside it |

Each grade prints the joint count of 300 against k_J, the per-cell counts and flags with attribution, mean χ²/ndf ± SE,
ndf and the verdict. R3 (T2A's split) is printed for each grade's matrix.

**What grade R is.** It is a new graded test, fixed here. It is **not** COV2D's committed `spread_alone` readout, which
is the marginal in-interval fraction against √diag(C_T − C_model_abs) with no null (`cov2d_readouts.py:43-48`). For
this study it supersedes IBUCOV-P's statement that no null exists for that matrix: here the null is built. The
committed `spread_alone` readout is still reproduced for OmniFold (C-OF-S) and printed, but it decides nothing.

**The labels, per (T, m, grade):**

| label | rule |
|---|---|
| "&lt;m&gt; COVERS (&lt;grade&gt;)" | `score`'s verdict is COVERS (a weakened pass names its cells) |
| "&lt;m&gt; UNDER-COVERS (&lt;grade&gt;; joint &lt;flag&gt;, cells &lt;n&gt;)" | the verdict is UNDER-COVERS |
| INVALID | `score` returns INVALID, or any control at that tune fails |

Every grade-F label ends "(C_model carried from OmniFold)". The label always prints the cell flags as well as the
joint flag.

**The comparison, on grade R at K = 10 (fixed now; descriptive).** It is made only if, at both tunes, neither OF's nor
IBU10's grade-R verdict is INVALID and no control at that tune failed. Otherwise the reading is **NO READING**, with
the INVALID tune named. `cov2d_score.score` can set INVALID while leaving `joint_flag` set (`cov2d_score.py:94-96`),
so the flags alone never decide.

| reading | rule |
|---|---|
| **THE JOINT UNDER-COVERAGE IS ALSO SEEN WITH IBU** | at both tunes, OF's joint flag and IBU10's joint flag are both set |
| **SEEN WITH OMNIFOLD, NOT WITH IBU** | at both tunes, OF's joint flag is set **and IBU10's verdict is COVERS** (no joint flag and no cell flag) |
| **MIXED** | anything else, with each tune's joint flag, cell flags and verdict printed |

- K = 5 gets the same reading, printed beside K = 10, and is never chosen between.
- Grade F's verdicts and flags are printed beside the comparison but do not decide it.

**How each reads, fixed now:**
- **"Also seen with IBU":** a binned IBU, with its covariance built the same way (C_model aside), also fails COV2D's
  joint criterion at both tunes. The failure is then not specific to OmniFold under this test.
- **"Seen with OmniFold, not with IBU":** under the same toys and the same construction (C_model aside), IBU's
  covariance covers jointly where OmniFold's does not.
- **"Mixed":** no single reading across the two tunes.
- **None of these says which method is right,** or anything about the data's point (CANNOT AUTHORIZE).

## 5. The pilot (≤ 0.5 node-h; on its own GO, after the staging)

**What runs:** one exclusive CPU node at G18, limit 00:30:00 (0.5 node-h held), with six units on IBUB's lane layout
(4 lanes × 64 CPUs), one unit kind per lane:

| lane | units |
|---|---|
| 1 | universe MaRES:0 (with `--miss-map`) |
| 2 | universe NormDISCC:0 (the null universe, with `--miss-map`) |
| 3 | lateral `Muon_Energy_MINOS_0` |
| 4 | central at d̃_T, then replica n = 1, then the C08 replica `--seed 45`, n = 1 |

**What each unit may read.** The units run through `ref_c2c1.run_driver` with its staging guard, which allows ROOT
reads only under the staging root (`ref_c2c1.py:407-408`, as IBUB calls it at `ibub_unit.py:408-409`). The universe
units must also read the **original** `$UNI`, because the miss-map refuses an omnifile whose realpath or size differs
from the map's (`re2_driver.py:1429-1432`). So:
- the readable set is the staging root plus that one literal path, set in the code PR;
- `--miss-map` is refused on every unit that is not a universe unit, as IBUB's `g2r_check` refuses it on all of its
  units;
- the lateral units' `$ACT` is this campaign's staged copies, passed by basename (`cov2d_jobs.py:54`).

**Its controls** (each a STOP):
- **C-NULLU:** NormDISCC:0's IBU cross section equals the central's to ≤ 1e-8 per cell. That is RE-2's null-universe
  rule, and it shows the universe mode reaches the same seam.
- **C-MAP:** the MaRES:0 product's provenance `g2rMissMap` names map `956531e3…` and universe MaRES:0, as G2R's
  readout checks (`g2r_readout.py:172-174`).
- **C-SEED45:** the `--seed 45` replica's provenance records `re2Refinement` `random_state` = 48, and the seed-42
  replica's = 45 (`re2_driver.py:2275-2276`). A seed that did not take effect would make C08 about 0, and the null's
  matching would still pass.
- **C-X01:** the MINOS unit's `hFlux_pt` equals the central's (§2).
- **C-FILL / C-ROO / C-SIM:** ref_c2c1's own unit controls, as IBUB ran them.
- **C-CELLS:** finite on all 205 cells at K = 5 and K = 10.

**What it measures:** each unit kind's wall time and MaxRSS. These set the bulk's lane layout and job limits.

**Node-h per unit, defined:** (the pilot job's exclusive node-hours from sacct) × (that kind's share of the job's
summed unit lane-seconds) ÷ (the number of units of that kind). Units of one kind share a lane, so the share is not
inflated by co-location.

**The STOP-and-reprice rule** (any one stops before the bulk; the measured numbers and a new price go to the director):
1. any unit kind's measured node-h per unit exceeds 1.25 × its declared upper rate (§9): central or replica 0.0151,
   universe 0.06, lateral 0.09;
2. the bulk's held total, as the sum of its job limits by `cov2d_jobs.limit_of` on the measured walls and the
   MaxRSS-allowed lanes, plus the pilot's charge, exceeds the cap of 56.4 node-h;
3. a pilot control fails.

## 6. The bulk

- **Two tunes,** 566 units each, on the lane layout the pilot sets.
- **The limits:** `cov2d_jobs.limit_of`: 1.25 × (longest lane + 300 s), rounded up to the minute.
- **The gate:** it prices every unfinished `ibucovf_` attempt at its limit, as G2R's `gate` does. It refuses a
  submission that would take the held total above the cap.
- **The namespace:** `/pscratch/sd/j/josephrb/ibucov-f-<UTC date>/`, with outputs in `out/<label>/` (`.root`,
  `.npz`, `.done`). Each job writes its own SHA256SUMS on the node.
- **The order:** G18 first, then AR23. A unit's crash, OOM, kill or timeout is INVALID for its tune, reported
  unrepaired, with no rerun without the director.

## 7. The readout

**The fetch:** one connect reads every product's npz and the node SHA256SUMS through O_RDONLY|O_NOATIME|O_NOFOLLOW,
as one tar stream, verified on the laptop. This is CENTER2D's reader pattern.

**The analysis is local,** with threads at 1. It covers the blocks (§2), the nulls (§3) and the grades (§4).

**Its controls** (each a STOP at its tune):
- C-COMPLETE: all 566 units per tune are PASS, with no undeclared marker;
- C-CELLS: on every unit;
- C-PSD: C_T^IBU_K is PSD to −1e-12 of its largest eigenvalue;
- C-MATCH: each null's components sum to its matrix to 1e-12 (`check_matched`);
- C-OF-R: OmniFold's grade-R record reproduces the sha256 frozen at the binding (§3);
- C-OF-S: OmniFold's committed `spread_alone` readout (p̂, pulls) reproduces `score_g2r_<T>.json`'s `readouts.spread_alone`
  (printed; it decides nothing);
- C-FLUX, C-X01 and C-SEED45 (per seed: each C08 replica's `random_state` = seed + 3), as in §§2 and 5;
- C-MAP: on every universe unit;
- C-OF-E: the committed `E_<T>.npz` reproduces from IBUB's `x_of` (IBUCOV-P's C-OF);
- C-IBUB-ID: `x_true + E_of == x_of`;
- C-SEEDS: the npz seeds equal `TOY_SEEDS[T]`.

**The record:** `ibucov_f.json`, with every block's digest, every null's sha256, the grades, labels and controls.
**It goes to the director first, COVFIX-blind.** It is committed only after the director's routing ruling. The per-unit
products are archived on HPSS (RE-2 C14) and locally, with SHA256SUMS committed.

## 8. Every input, by literal path (cov2d's requirement (a))

**Protected** means listed among the 36 `cov2d_protected_paths` in
`fd/rpd-reco/d2s0-20261124/production-config.ready.json`, by the path or a parent directory.

| # | input | literal path | sha256 | protected? | how it is read |
|---|---|---|---|---|---|
| 1 | d̃_G18 | `/pscratch/sd/j/josephrb/cov2d-run-20261104/pseudo/G18/b/data_5721000.root` | `82c33320…` (`pseudo_b.json`) | yes (`cov2d-run-20261104`) | one O_NOATIME copy into this campaign's staging root, at step 5; units read the copy |
| 2 | d̃_AR23 | `/pscratch/sd/j/josephrb/cov2d-run-20261104/pseudo/AR23-a2/b/data_5731000.root` | `7f2b1e71…` | yes (`cov2d-run-20261104`) | the same |
| 3 | `$UNI` | `/pscratch/sd/j/josephrb/MINERvA-OmniFold/2d-unfolding/runEventLoopOmniFold_MEFHC_universes_full.root` (171,117,087,867 B) | `220c479e…` | yes (listed) | **a plain read by the 350 bulk universe units and the pilot's 2, with cov2d's grant requested.** It is too large to copy; G2R's universe units read it the same way |
| 4 | `$MC` | CFS original `/global/cfs/cdirs/m3246/josephrb/minerva-shutdown-stage/fig_products/2d-unfolding/baseline_flux/runEventLoopMC_MEFHC.root` (IBUB's source) | `d40aea69…` | no | one O_NOATIME copy into staging |
| 5 | `$FLUXU` | `/pscratch/sd/j/josephrb/MINERvA-OmniFold/2d-unfolding/baseline_flux/flux_integral_universes_MEFHC.root` | `5eecae84…` | yes (`baseline_flux`) | one O_NOATIME copy into staging |
| 6 | `$MAP` | `/pscratch/sd/j/josephrb/cov2d-g2r-20261112/prepare/g2r_map.npz` | `956531e3…` | yes (`cov2d-g2r-20261112`) | one O_NOATIME copy into staging |
| 7 | `$CV` | `/global/cfs/cdirs/m3246/josephrb/two-d-followup-20261010/xr-input/runEventLoopOmniFold_MEFHC.root` | `43f8cc16…` | yes (listed) | one O_NOATIME copy into staging, as IBUB staged it |
| 8 | the 10 lateral omnifiles | CFS originals `/global/cfs/cdirs/m3246/josephrb/2d-closeout-stageC-inputs-20261012/active_universe_5d_standard_merged/runEventLoopOmniFold_5D_MEFHC_active_<L>_<i>.root` (about 54 GB each) | part B `inputs.stat` (e.g. BeamAngleX_0 `38b9fc30…`) | no | **re-staged** on a DTN with `dd iflag=noatime` into this campaign's namespace and hashed, under part B's quota rule (≤ 90 % after staging). Units read this campaign's copies. cov2d's staged copies (`/pscratch/sd/j/josephrb/cov2d-inputs-20261104/laterals/`, protected) are **not** read |
| 9 | `libRooUnfold.so` | `/pscratch/sd/j/josephrb/MINERvA-OmniFold/unbinned_unfolding/build/libRooUnfold.so` | `0b34e1e3…` | no | one O_NOATIME copy into staging (IBUB's) |
| 10 | `minos_rescaled.npz` | `/pscratch/sd/j/josephrb/2d-closeout-c04repair-20261012/build/minos_rescaled.npz` | `8912376e…` | no | O_NOATIME, in the readout fetch |
| 11 | the NuE constraint `/pscratch/sd/j/josephrb/MINERvA-OmniFold/MINERvA101/opt/etc/MParamFiles/data/FluxConstraints/sorted_NuEConstraint_FHC_RHC_IMD.txt` | — | yes (listed) | **never read, by any unit or by the readout.** `re2c_rollup.flux_weights()` and `x01()`, which open it or the flux files, are never called (§2). The code PR shows this with a `grep -rn` of `NuEConstraint`, `SetNuEConstraint`, `flux_weights` and `x01(` over every module the units and the readout import, and a test that fails if either function is reached |
| 12 | committed (local, no cluster) | IBUB's npz and json; COV2D's `pseudo_a.json`, `E_<T>.npz`, `null_g2r_<T>.json`, `score_g2r_<T>.json`; `cmodel_2d.json` | as in IBUCOV-P §1 and `cov2d_blocks.py:48-49` | — | read locally after the sha check |
| 13 | OmniFold's C_T′ blocks | `blocks_g2r_<T>.npz`, IBUCOV-P's verified local copy (AR23 `c060cb40…`, G18 `55ad7cc4…`), once cov2d's no-objection allows the copy | — | — | local. Supplies `w_flux` and `rep` for IBU's assembly; OmniFold's bands, `minos_x`, `C_T` and `C_model_abs` for N_red^OF and grade R; C-OF-S |
| 14 | `cmodel_2d.json` (C_model) | committed, `cov2d_blocks.py:48-49` (`aabc66d1…`) | — | — | read locally after its sha check; the matrix's sha256 must be `11fe6818…`. `cov2d_blocks.c_model` reads through `os.O_NOATIME`, which macOS lacks, so the code PR reads the committed file the same way, with a test that it reproduces `c_model`'s matrix on Linux CI |

**What is written:** only this campaign's namespace `/pscratch/sd/j/josephrb/ibucov-f-<date>/` (staging, deploy, out,
records, logs). Nothing is written to CFS, nothing in a protected path, and nothing is removed outside the namespace.
The staged copies are removed after the archive verifies, on the director's confirmation.

## 9. Price, cap and held total (the budget is the freed b1 room)

**The rates:**
- central- or replica-shaped IBU: 0.0124 (IBUB, 7.45 node-h for 602 units) to 0.0151 (REF-C2C1's 217 s at 4 per node);
- universe 0.018–0.06 and lateral 0.025–0.09, **not measured.** The pilot measures them.

| item | units | expected (node-h) |
|---|---:|---:|
| per tune: central 1 + replicas 300 + C08 80 | 381 | 4.7–5.8 |
| per tune: universes | 175 | 3.2–10.5 |
| per tune: laterals | 10 | 0.3–0.9 |
| **per tune** | **566** | **8.1–17.2** |
| **two tunes** | **1,132** | **16.3–34.3** |
| pilot | 6 | ≤ 0.5 |

**The held total:**
- Provisional: 1.5 × the upper expected, 51.5, plus the pilot's 0.5 held, **52.0 node-h**.
- After the pilot it becomes the sum of the bulk's job limits (§5, rule 2).
- **The cap is 56.4 node-h,** the freed b1 room, pilot included. The gate refuses anything above it.

## 10. The fence and the job family (cov2d's requirement (b))

**The Slurm job family:** `ibucovf_` (e.g. `ibucovf_pilot`, `ibucovf_G18_1`). The director's GO must reach every fenced
lane and cov2d's condition-(b) filter before the first submission.

**The fenced families:** cov2d*, t2a*, rpd*, precharge_c, geanttw_, oofvc_, covfix_, ibuchi_, ptmc_, rdx_, center2d*,
c2dnoise_, and any family the director adds.

**The rule:** at every connect and submission, sacct (no `-s`; refuse unless the State is terminal; CENTER2D's
`center2d_fence.py` rule) and squeue. Any non-terminal foreign row refuses, and so does any `ibucovf_` row not in this
campaign's submission log.

**Atime:** the universe units' plain reads of `$UNI` move its atime. cov2d's condition B is met by the fence: no job
runs while an atime-snapshot family is pending or running. cov2d's ack decides whether that suffices.

## 11. The purge check (before cov2d's ack) and the staging

**Step 3, the purge check (one login node, stat only, no open, on a GO; LR told START and END).** It stats every
pscratch input of §8 (1, 2, 3, 5, 6, 9, 10) and the CFS originals (4, 7, 8), recording size, mtime, inode and atime.
- A missing input is a STOP to the director, with the list.
- Atimes are recorded and never used to order reads.
- It runs **before** cov2d's ack (cov2d's requirement (c)).

**Step 5, the re-stage (on a GO, after the ack).**
- A DTN copies the 10 laterals with `dd iflag=noatime`.
- A login node makes one O_NOATIME copy each of inputs 1, 2, 4, 5, 6, 7 and 9 into the staging root, as IBUB's `stage`
  does.
- Each copy is hashed against its digest.
- `showquota` before staging: the projected use after staging must be ≤ 90 %, otherwise STOP.

**One staging can serve CENTER2D-NOISE b1 too,** if it is ever scheduled in the same window (its §2 lists the same
laterals). b1 is deferred, so this campaign's staging is its own.

## 12. COVFIX independence and blinding (cov2d's requirement (c))

- **(P)'s and (F)'s results go to the director only.** No input, reading, interim number or record reaches
  tune-generator or the COVFIX lane.
- AR23 and G18 are spent under COVFIX §5.2. This study enters no COVFIX candidate, bar or choice, and touches no
  COVFIX input.
- Whether OmniFold's joint under-coverage is estimator-specific bears on COVFIX's question, which is why routing is
  the director's alone.

## 13. Code (the code PR, before the binding)

Under `fd/ibu-coverage-f-20261128/`:
- **`ibucov_f_unit.py`:** the IBU units central, universe, lateral and replica (with `--seed`), built on
  `ref_c2c1.py`'s mechanisms and `cov2d_jobs.argv`, imported. Unlike IBUB's unit, it admits `--miss-map` for universe
  units only, and C-MAP checks it.
- **`ibucov_f_jobs.py`:** the run table (1,132 + 6), lanes, limits, the gate, fence and submission.
- **`ibucov_f_readout.py`:** the fetch verifier, blocks, nulls, grades and labels.
- **Tests:** the pilot's controls on a synthetic seam; the blocks against `cov2d_blocks.assemble` with C08 swapped; the
  nulls' matching; the comparison rule's three outcomes; and a reproduction of IBUCOV-P's OmniFold controls.
- **The mutants, the reads and the receipts.**

Every launch driver goes to the director with its sha256 before it runs.

## 14. Comparability and limits (stated with every result)

**Matched:** the same 600 toys and truth rows; the same surrogate law with IBU's own Δ_b(T); the same block recipe
and roles, with G2R-corrected universes; the same null construction; and the same §5.2 criteria with IBU's own k_J and
k_c.

**Not matched, by design:**
- **C_model is carried from OmniFold.** That is why the primary comparison is grade R.
- **C08 is remade for IBU,** which is IBU's analogue, not OmniFold's block.
- **The initial score only:** there is no C_run.
- **KI 85 stays open.**
- **Neither method's toys resample the unfolding simulation,** so that limit is shared.

**Changes after the independent read** (Grok, 2026-11-28; `reads/grok-20261128/`). Two BLOCKERs, four MAJORs and the
MINORs, all applied:
- X01 now uses `re2c_rollup.x01`'s formula on the full `hXSec2D`;
- `w_flux` and `rep` come from `blocks_g2r_<T>.npz`, and `flux_weights()`/`x01()` are never called (the protected NuE
  file is never opened);
- grade R is named as a new test, with N_red built from a copy and OmniFold's grade R frozen at the binding;
- the comparison refuses INVALID tunes, and "not with IBU" requires COVERS;
- the readable set and the `--miss-map` refusal, plus the C-SEED45 pilot unit;
- one unit kind per pilot lane, with node-h per unit defined;
- the `write_null` citation, `$ACT` by basename, and `cmodel_2d.json` read locally.

**For the director:**
- the C08 choice (remade) and the C_model choice (carried) above;
- the job family name `ibucovf_`;
- the cap of 56.4 node-h;
- the lateral re-stage instead of reading cov2d's staged copies.

## 15. Amendments (the director's rulings, 2026-11-28; the text above is unedited, and these replace what they name)

**Amendment 1: the block arithmetic is reimplemented in numpy.**
- **What it replaces:** §2's "with `re2c_rollup.universe_block` imported" (and §13's matching words) becomes
  "**reimplemented in numpy, because ROOT is unavailable locally; tied to the committed construction by C-RECON-OF at
  1e-12**". `re2c_rollup` imports ROOT through `build_repair`.
- **The precedent:** CENTER2D, which reimplemented `build_repair.wcov` and tied it by C-RECON.
- **The code:** `ibucov_f_core.wcov` is MAT CalcCovMx; `universe_blocks`/`assemble` are `universe_block`'s and
  `cov2d_blocks.assemble`'s arithmetic.
- **The control, C-RECON-OF,** at each tune before any IBU number: the reimplementation, run on OmniFold's own band
  arrays in `blocks_g2r_<T>.npz`, must reproduce that file's C_univ, C_lat and C_norm to 1e-12 relative. On the
  sanctioned local copies it reproduces them to about 1e-20 (C_univ) and exactly (C_lat, C_norm).
- **The test:** a fail-on-perturbation test (`test_recon_of_passes_on_the_construction_and_fails_on_perturbation`).
  Perturbing C_univ, C_lat or C_norm by 1e-9, a band by 1e-6, or the Flux weights must each fail it.

**Amendment 2: the freeze and the readout run with no thread variable set.**
- **What it replaces:** §7's "with threads at 1". The grounds and wording are those of IBUCOV-P's §6 amendment 1.
- **Why:** the freeze and the readout reproduce committed OmniFold records (C-OF-E, C-OF-S, C-OF-R) and compute nulls
  through `chi2_nonnull`'s eigensolve. On C_T′ (κ ≈ 1e11) that eigensolve depends on the BLAS thread path, by about
  1e-8 in the split and about 1e-6 in the weak ranks.
- **So:** the freeze and the readout run in the environment of OmniFold's committed records, with none of
  `OMP_NUM_THREADS`, `OPENBLAS_NUM_THREADS`, `MKL_NUM_THREADS` and `VECLIB_MAXIMUM_THREADS` set.
- **Like for like:** the IBU readings are computed in that same environment.
- **Enforced in code:** the code refuses (STOP) if any of the four is set, and records the BLAS/LAPACK environment.
- **No tolerance changes.**
- **The tests and the mutation run** stay at threads = 1, the load rule.

**A cross-check recorded with the code** (OmniFold only, before any IBU unit):
- A smoke run of the freeze on the real inputs, in amendment 2's environment, gave OmniFold's grade-R mean χ²/ndf of
  16.743 (AR23) and 25.820 (G18).
- These agree with IBUCOV-P's independently computed spread-alone χ²/ndf (16.74, 25.82; `fd/ibu-coverage-p-20261128/receipts/run-2/`).
- Two runs gave byte-identical records, so C-OF-R's exact comparison is viable.

**Amendment 3: rule 1's rate, and the gate's charge (the director's ruling, 2026-11-29, before the pilot runs).**
- **What it replaces:** §5's "Node-h per unit, defined", as rule 1 uses it.
- **Rule 1's rate:** a unit costs its own wall ÷ 4 lanes ÷ 3600 node-h, its wall being the seconds it records. This
  is what the unit costs on a packed bulk lane. A kind's rate is the largest of its units' rates, and rule 1 compares
  that with 1.25 × the kind's upper rate (§9). The code is `ibucov_f_jobs.lane_share_node_h`.
- **Why:** §5's formula charges the pilot's idle lane time to every kind in proportion. Each lane holds one kind,
  and the lanes are of unequal length, so the formula inflates every kind by 4 × the job's elapsed time ÷ the units'
  summed seconds.
  - In the binding test's pilot (universes 600 s and 600 s, lateral 900 s, central 180 s, replicas 190 s and 190 s,
    job 950 s), that factor is 3800/2660 ≈ 1.43. It puts a replica at 0.01885 node-h against a limit of 0.018875,
    so two more seconds of job time would STOP a pilot whose units all run within their rates.
  - With two 900 s universe lanes, lane 3 running 400 s and lane 4 600 s of a 900 s job, §5's formula gives the
    universe 0.0804, above its limit of 0.075. Its lane-share rate is 0.0625.
- **§5's formula is printed beside it.** The pilot verdict prints it next to the rate it decides on
  (`node_h_per_unit_declared_formula`, `node_h_per_unit_lane_share`), with the limits.
- **Rule 2 is unchanged:** the bulk's job limits come from `cov2d_jobs.limit_of` on the measured walls, at the lanes
  the pilot's MaxRSS allows (the worst of its four steps). The pilot's whole charge is added: its elapsed time × its
  billed nodes.
- **The charge gate (§6, §9) charges actual billing.** Each `ibucovf_` attempt's hours (its limit while unfinished,
  its elapsed time once terminal) are multiplied by max(1, AllocTRES billing ÷ 256). That is `re2b_gate.charge`'s
  billing, with the family's one exclusive node as the floor. The budget protection therefore does not depend on
  rule 1.
- **The tests:** `test_rule1_lane_share_passes_where_the_declared_formula_stops` (the 900 s case above: GO, with the
  universe over its limit by §5's formula) and `test_rule1_lane_share_stops_where_the_declared_formula_passes`.
  - In the second test, one replica runs 280 s: its lane-share rate of 0.0194 exceeds 0.018875, while §5's formula
    averages it under the limit. The verdict is STOP.
  - Both tests assert both formulas' numbers.

**Amendment 4: the binding package's details (with the binding, before any connect).**
- **The laterals (§11):** the DTN copies are made by the remote helper's copier, not by `dd iflag=noatime`.
  - Each source is opened O_RDONLY|O_NOATIME|O_NOFOLLOW and hashed on the way against its digest.
  - The source's atime is checked unchanged.
  - The destination is created O_EXCL and left read-only; a mismatch removes it.
  - For the source's atime this is what `dd iflag=noatime` does, plus no-follow and the digest check.
- **The namespace (§6):** the committed config fixes it as `/pscratch/sd/j/josephrb/ibucov-f-run1`, in place of
  `ibucov-f-<UTC date>`. The config and its sha are bound before the staging date is known.
- **The pilot's products** sit flat in `out/`, not in `out/<label>/`.
  - After every lane has succeeded, the job writes `SHA256SUMS-<job id>` on the node, O_EXCL|O_NOFOLLOW.
  - The fetch reads that file with the products, and the laptop verifies each product against it.
  - The bulk's layout comes with the bulk's own package.

**Amendment 5: the bulk on Perlmutter GPU nodes, m3246_g (Joseph's DECISION-20261130b; the director's ruling of
2026-11-30; before any GPU connect). The pilot is unchanged: CPU, m3246, 0.5 node-h, the 56.4 node-h cap.**
- **The layout (§6):** a GPU node has one EPYC 7763 (64 cores, 128 logical CPUs) and 256 GB, against a CPU node's two
  and 512 GB (docs.nersc.gov/systems/perlmutter/architecture/).
  - A GPU job holds 2 lanes of the bound layout's `-c 64` and `--mem=110G`, where a CPU job holds 4.
  - The lanes the pilot's MaxRSS allows are counted against 256 GB, at most 2.
  - The job script is the bound one, with three changes: `-A m3246_g`, `-C gpu` and `--gpus-per-node=4` (NERSC
    requires an explicit GPU request on GPU nodes). The units use the CPUs only.
- **The price and the cap (§9):** Perlmutter GPU regular charges 1 per node-hour, from a pool separate from the CPU
  pool (docs.nersc.gov/jobs/policy/).
  - A GPU node does about half a CPU node's work per hour, so the bulk costs about twice the node-h. Against the
    balances that is far less: about 0.4% of m3246_g's 23,665, against about 27% of m3246's.
  - The GPU gate keeps its own cap of **100 GPU node-h**, separate from the CPU 56.4. It prices every GPU-family job
    at its limit while unfinished and at its elapsed once terminal, times its billed nodes.
  - A GPU node's AllocTRES billing value is never assumed: it is read from the reproduction job's own sacct row.
- **The reproduction test (before any GPU bulk job):** one job, `ibucovf_gpurepro`, 1 GPU node, 30 min, after the CPU
  pilot and on its own GO and cov2d ack.
  - "After the CPU pilot" is checked at submit: the logged `ibucovf_pilot` must be one sacct row, COMPLETED 0:0 on
    regular/m3246, and its `central_G18.done` must be on scratch.
  - It runs `central_G18` on one lane, with the same deploy M, config and thread settings, into
    `<namespace>/out-gpurepro`. It is submitted from the login environment, as the bound driver submits the pilot,
    since a Slurm job copies the submitter's environment.
  - Its decoded science contents are compared with the CPU pilot's, bit for bit:
    - the npz `ks` and `xsec` arrays, in dtype, shape and every byte;
    - the meta fields `schema`, `unit`, `kind`, `tune`, `extra`, `seed`, `argv`, `controls`, `miss_map`,
      `refinement_random_state`, `hflux_pt`, `deploy_head` and `runner_sha256`;
    - both `.done` records PASS, for `central_G18`.
  - The meta `job`, `seconds` and `env` fields are excluded and recorded. File bytes are never compared: each npz
    records its job and timing, and each ROOT file a timestamp.
  - Any difference keeps the bulk on CPU. There is no tolerance.
- **The first GPU connect** includes `sbatch --test-only` start estimates for the reproduction job and for a 1-node
  bulk-shaped job. If GPU starts later than CPU for these shapes, the director decides.

**Amendment 6: the re-stage under BINDING-3 (the director's rulings of 2026-12-01; before the re-stage). Where §5,
§8 row 3 and §11 conflict with it, they are superseded. They describe a plan that is ruled out: `$UNI` read in place
("too large to copy"), seven login-node copies including the CFS CV and MC, and the laterals copied on a DTN alone.**
- **Why.** BINDING-2's stage stopped on 2026-12-01: an O_RDONLY|O_NOATIME read of the protected CFS CV from a login
  node moved its atime (`receipts/connects-20261201/stage-20261201T114703Z/`). cov2d's probes then fixed the read
  routes:
  - rev 3: login × CFS is unsafe; the director banned it for every protected read.
  - f82440e2: login and compute × pscratch are safe for `ibucov_f_remote.py`'s stage.
  - rev 4, bac9e099 (merged at b0727136): dtn01 × CFS (gpfs, `/usr/bin/python3` 3.9.25) and dtn01 × pscratch are
    safe for that stage.
  - A ROOT open is not O_NOATIME, so no route covers opening `$UNI` in place.
- **The helper (§11).** `ibucov_f_remote.py` stays byte-exact at the bytes rev 4 measured (`697e3099…`). Every stage
  call goes through `ibucov_f_stage_guard.py`, which checks four things before the helper runs:
  - each source's resolved path is on an allowlist (realpath and lstat only, never an open): josephrb's pscratch on
    any host, and `/global/cfs/cdirs/m3246/` only on dtn01. Anything else refuses before any open.
  - the deploy's helper is `697e3099…`; the guard then runs exactly those bytes.
  - it prints `GUARD host=<nodename> python=<version> remote_sha=<sha>` on stderr, which the binding reads as evidence
    of the node and interpreter.
  - every planned argument matches `^[A-Za-z0-9._/+=-]+$`; the driver checks this before any ssh.
- **The routes (§8, §11).**
  - The login node copies FLUXU, the map, the two realizations and the library (f82440e2).
  - dtn01 copies every CFS input (the 10 laterals, the CV and the MC) and `$UNI` (bac9e099's dtn rows).
  - No input is read on a login node from CFS, none from CFS on compute, and `$UNI` is never opened in place.
  - Every protected read keeps the before/after atime check in the reading process; a move stops the run and is
    reported to cov2d and the director as an incident.
- **`$UNI` (§5, §8 row 3).** It is copied (171,117,087,867 B) into the staging root, at its digest `220c479e…`.
  - The universe units read the copy, and every unit's ROOT readable set is the staging root alone.
  - The quota rule (≤ 90 % after staging) counts `$UNI`, checked live, with no override; space is freed first.
- **The miss map (§5; cov2d's consent and conditions).** re2_driver's G2R override refuses a map whose omnifile is
  not the realpath and size of `--omnifile`. So after staging, `ibucov_f_remap.py` (stdlib, login) re-paths G2R's map
  (`956531e3…`, checked first) to the staged `$UNI`.
  - Only `omnifile` changes; every other member is proven byte-identical.
  - The result is written exclusively, synced, read-only, and removed on any failure.
  - Each universe unit's C-MAP records the bound map's, the re-pathed map's and `$UNI`'s digests, and checks the two
    maps equal but for omnifile.
  - The readout requires four things: that check passed; the bound map is G2R's; the driver's map is the re-pathed
    one; and one re-pathed map across all universe units.
- **The namespace (§6, amendment 4).** It is `/pscratch/sd/j/josephrb/ibucov-f-run2`. The stage STOP's
  `ibucov-f-run1` is removed by the driver's `drop-run1`, on its own GO. That step lists the tree and refuses unless
  it is exactly the STOP's leftovers, then runs `rm -rf` on that one path and `test ! -e`.
- **Unchanged.** The estimator, the units' science, the pilot's size and price, the caps, the fence, the readout's
  grades and labels, and the disclosure rule (§12).
