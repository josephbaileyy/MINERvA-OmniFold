# MEMO 2 (2026-12-02): an Ascencio-definition truth E_avail axis on EAVAIL139's reprocessing

**By** ibu-chi, for the director. §5, and the covariance lines of §4 and §6, are tier3-design's (its message of
2026-12-02), folded in by ibu-chi. **Read-only scoping: no runs, no
connects.** It authorizes nothing, and binding 1's bytes don't change. An added axis would be binding 3, or an
amendment.

**Measured at** main `277d9d5e`. The input and definition map came from a codex-school read (gpt-6.2-sol, high
effort), kept in `receipts/codex-ascencio-report.txt`. I spot-checked the lines this memo cites. Paths are relative to
`docs/orchestration/state/` unless they start with a top-level directory.

## 0. Summary

- **The question:** can truth E_avail in Ascencio's definition (MINERvA low recoil, arXiv:2110.13372) ride on
  EAVAIL139 as an added truth axis, at the same cost?
- **Short answer: it can share the dump jobs, but it isn't free, and it isn't the 139.57 switch.**
  - The definitions differ by more than the pion mass, because Ascencio's is an open list (§1).
  - The omnifiles store only `MC_eavail` and `MC_npip`, so the new scalar can't be derived from them.
  - It needs per-particle truth. MP-2's S1 dumps carry that for every MCgen row (§2).
  - The extra work is one particle-level pre-pass (analogue 0.064 node-h) and a patch-tool change that adds a column.
    The tool change goes through review and mutants, about 1-2 days as Part 2's took.
  - The comparison then uses the refined 4D with a hidden truth column, which makes Ascencio's 44 cells
    bin-identical. It needs a new unified-throw covariance: about 14 CPU node-h expected (about 19 with flux blocks),
    cap 60 (§4, §5).
  - Only a partial shared-systematics K (flux normalization) can be computed, so the χ² is **indicative**, reported
    with a K bracket (§5).
- **Timeline:** the nominal readout is 12-07; with a 1-day slip 12-08; with a 3-day slip 12-10, which collides with
  memo 1's freeze. The fallback then is a labelled indicative projection, or the existing disclosure (§6).

## 1. The two definitions

- **Ours.** `GetEAvailableTrue()` is a closed list (`MINERvA101/MINERvA-101-Cross-Section/event/CVUniverse.h:361-374`):
  - photons and π0 at total E;
  - π± at E − 139.57 MeV (135 in v1);
  - protons at E − 938.27 MeV;
  - **nothing else**: no kaons, hyperons, e±, nuclear fragments or neutrons.
- **Ascencio's Eq. (1)** is the kinetic energy of protons and π±, plus "the total energy of any other final state
  particles except neutrons". The repo's records of it are `docs/EAVAIL_DEFINITION.md:53-67`, `docs/OPEN_ITEMS.md:167`
  (OI-56) and the published-conventions advisory at `evidence/prepublication-2026-08-20-0b329e8a`.
  - So kaons and secondary e± enter at total E, and strange baryons at E − m_N.
  - It gives no rule for fragments, remnants or secondary muons.
  - It names no numeric pion mass.
- **What's measured about the size.** OI-56's `kEAvail` proxy moved −10.99 % of the lowest truth bin's population out
  of it (`docs/OPEN_ITEMS.md:167`), and +12.81 % into the highest (the OI-30 residuals advisory at
  `evidence/prepublication-2026-08-20-0b329e8a`, `ADVISORY-20260813-oi30-eavail-residuals.md:180`), on the seven-bin grid.
  - The proxy's electron and zero-clamp rules differ from the paper's.
  - The aggregate over the two common super-cells hasn't been computed. That is OI-56's deferred item, and CLAIMS L7's
    disclosure (`docs/publication/CLAIMS-20261005-claim-to-evidence.md:123`).
- **What this means:** an Ascencio axis is a different observable from our 139.57 E_avail, not a refinement of it.
  It's an **added** axis, and our reported E_avail stays ours.

## 2. Which inputs carry the needed truth particles

| source | coverage | where it lives | use |
|---|---|---|---|
| **MP-2 S1 dumps** `s1_<pl>.npz` | full ragged `fs_pdg`, `fs_E` and momenta for **all 32,849,103 MCgen rows**, indexed by `mcgen_row0`; 12 files, 13.7 GB | pscratch, `measurement-paper/phase1/mp2/s1/` | **the route.** MP-2's admission reproduced MCgen and `MC_eavail` bitwise (`measurement-paper/phase1/mp2/s1_receipt.json`; `measurement-paper/phase1/mp2/mp2_s1_dump.py:4-24,253-328`) |
| G2 FPS `part_gen` | 49,152,885 × 12 × 5, the top 12 particles by energy only | pscratch, with CFS and HPSS copies | a check, not a source: the truncation to 12 particles drops the tail |
| MAT anatuples (`mc_FSPartPDG/E`) | complete | pscratch, 489 files, 10.5 TB; 1A on CFS | the fallback: a new MP-2-style join, or an event-loop branch |
| omnifiles and dumps | only `MC_eavail` and `MC_npip` | — | **can't** give the extra species |

**What the other rows need:**
- **The truth denominator** is the same multiset of events in a different order (#622 §7.5). It needs one checked
  permutation onto the MCgen rows.
- **The universe bank's vertical universes** reuse the CV truth coordinates, so the same vector applies after the row
  checks (`nd-unfolding/s5p_universe.py:4-26`).
- **The laterals** have the same 32,849,103 truth rows, with zero truth entrants or exits
  (`nd-unfolding/active_universe_5d/standard/evidence/p4_merged_audit.json`). They need their own signal and
  denominator mappings before the CV values are attached.

**Two risks.**
- **Protection:** the S1 dumps aren't in binding 1's protected list, and I found no CFS or HPSS copy (search in §8).
  cov2d must fence them before any read.
- **Purge:** their last recorded access was 10-24 (`eavail-switch-pricing-20261031/step0/step0-stat-transcript.txt:23-35`).
  Under the 8-week rule (`measurement-paper/5d-community-20261024/FD-CT-RETENTION.md:46-52`), that makes them
  purge-eligible around 12-19 if nothing has read them since. That date is my arithmetic. That is after 12/15, but close to it.

## 3. The cost of riding along

- **What binding 1 can't do.** Binding 1 patches A1-A3 from the scalar branches: `MC_eavail − 0.00457 × MC_npip`.
  That expression can't produce Ascencio's scalar.
- **The route:**
  1. **A pre-pass:** read the 12 S1 dumps once, compute `eavail_ascencio` per MCgen row, and write one row-aligned
     vector with its sha.
     - Analogue: MP-2's S1 job `60045652`, 230 s and 0.064 CPU node-h (`measurement-paper/phase1/LEDGER.tsv:22-24`).
     - It runs on compute, under cov2d's read terms.
  2. **A patch-tool change:** a new column in A1's npz and A2's `cv.npz`, and the denominator rebuilt for the
     comparison grid. A3's detector denominators and A4's laterals get the same.
     - This is new code in the `eavail139_patch.py` family, with the same review, mutant and Linux-guard cycle as
       Part 2. That took about 1-2 days of elapsed time.
  3. **Run it with the downstream work.** If the column is ready before binding 2 and memo 1's downstream binding,
     the A4 dumps and the A1-A3 amendment can run in the same jobs, at no extra node-h beyond the pre-pass.
     Otherwise it's a separate small binding of about the same size as binding 1's check mode.
- **"Same cost" is true only for node-h.** The calendar cost is the code cycle and one more cov2d fence round.

## 4. The comparison and the product it needs

- **What exists.**
  - The historical full-covariance comparison (`nd-unfolding/compare_ascencio_fullcov.py`; `VALIDATION_LEDGER.md:1714-1725`)
    used the frozen 4D and the adopted unified-throw covariance. It gave ours/Ascencio = 1.092 and 1.063, and χ² 1.68/2,
    p = 0.432, on the two maximal common super-cells: E_avail < 0.4 GeV at q3 [0.4, 0.6) and [0.6, 1.2).
  - It treated the shared MINERvA systematics as independent.
  - The note now prints only the refined 4D central values, 9.2 % and 6.0 % above Ascencio's
    (`docs/analysis-note/sec4_higherdim.tex:41`). It prints no χ².
  - RE-1's P4 is (pT 14, pz 16, E_avail 7, q3 7), with 4,830 reported bins and no covariance (`RE1-REPORT-2.md:36`).
- **What the added axis needs (tier3-design).**
  - A **hidden truth column** E_avail^Asc on MCgen and on the truth-denominator coordinates. The unfold's gen
    features stay (pT, pz, E_avail, q3); only the readout binning changes.
  - This follows the FPS hidden-variable precedent, job `54326695`, which passed.
  - With it, Ascencio's 44 edges become **bin-identical**, so the comparison no longer has to merge cells into the two
    super-cells.
- **What a refined 4D unfold costs.** RE-1's job `60129318` (913 s, 0.2536 node-h) ran **six** config-(e) data unfolds
  at once on one node (`RE1-AMENDMENT-DECLARATION.md:171`). So one 4D unfold costs **≤ 0.042 node-h** measured. The
  upper rate is about 0.13, from P6-4D's July throws at about 40 min per task, 3-5 per node
  (`nd-unfolding/uq_4d/corrected/P6_4D_CORRECTED_STATUS.md:144`).

## 5. Covariance and shared systematics (tier3-design, 2026-12-02, read-only at `277d9d5e`)

**The producer is new code.** IBUCOV-F's GPU package is binned 2D IBU, with no OmniFold, E_avail or q3, so it can't
produce this. Its connect, guard and quota pattern, its dtn01 × CFS lateral route, and its GPU billing and repro
comparator can be reused.

**The new pieces:**
- **(a) A config-(e) throw driver.** It applies `unified_throw_cov`'s per-event composition: a draw g_b ~ N(0,1) per
  knob band plus one of the 100 PPFX universes, applied to w_truth, w_reco and td_* (`unified_throw_cov.py:10-26`).
  It then unfolds through `s5n_pseudo`/`s5e_candidate` with the refinement refit on each throw.
  - The background template stays at CV, with a label, as P6-4D did (the KNOWN_ISSUES #13 precedent). The other
    choice is to read the bkgaware bank under cov2d's terms.
- **(b) The hidden column**, from §3's MP-2 S1 pre-pass.
- **(c) The bank's E_avail,** patched by EAVAIL139's Route A.
- **(d) Reused as they are:** `--combine`, `project_cov_nd.py` and `compare_ascencio_fullcov.py`, plus K.

**The recipe** is the corrected P6-4D one: 160 joint throws at seed 1000; 124 block units (24 knobs + 100 flux);
C_stat from 100 bootstraps; C_ML from 24 splits; a lateral block.

| family | unfolds | CPU node-h at 0.042 | at 0.13 |
|---|---:|---:|---:|
| J: joint throws + CV + null | 162 | 6.8 | 21.1 |
| S: bootstraps | 100 | 4.2 | 13.0 |
| M: ML splits | 24 | 1.0 | 3.1 |
| L: lateral endpoint unfolds | 10 | 0.4 | 1.3 |
| V: controls | ≈ 6 | 0.3 | 0.8 |
| **core** | **302** | **12.7** | **39.3** |
| B: block units (optional; feeds K_flux) | 124 | 5.2 | 16.1 |
| dumps: 4D from the 5D bank, the Route A patch, the E_avail^Asc attach, 10 lateral 4D dumps | — | ≈ 1 | ≈ 2 |

- **Expected about 14 node-h core, about 19 with B.** The upper end is about 41 and 57. The declared cap would be 60.
- **Wall:** about 2-3 h of compute on 8-10 nodes, or 0.5-1 day with queue.
- **The inputs.** The 11-30 pscratch survey still saw `bank_uthrow_5d` (27.4 GB), `bank_uthrow_5d_bkgaware` and
  `uq_4d/corrected/bank_uthrow_4d` (IBUCOV-F `receipts/pscratch-survey2-20261130/raw.tsv`).
  - All three are v1 and purge-exposed, with June and July atimes, so an inventory connect must re-check them.
  - `bank_sweep_5d_bkgaware` is cov2d-protected, and cov2d must confirm the uthrow banks' status.
  - If a bank has been purged, it is re-dumped from the 170 GB 5D universes omnifile, which the 12-01 inventory found
    present. That adds 2-5 node-h and a day.
- **GPU or Delta.**
  - **m3246_g is for overflow only.** LightGBM uses the host cores, so the A100s sit idle. Using it needs one bitwise
    repro unfold at the same `num_threads`, with the billing read from sacct.
  - **Delta isn't realistic by 12/15.** It would need staging, a new environment with LightGBM parity and its own repro
    test, and its nvme was full.

**K, the shared systematics: only a partial K exists, so the χ² is INDICATIVE.**
- **The direction.** V = C_ours + C_Asc − K − Kᵀ. A positive K **raises** χ² for a coherent offset, so the 2026-06
  convention of K = 0 is the **lenient** end.
- **Flux: partial, and computable.**
  - Our per-universe responses come from family B, or from a regression on J.
  - Their response is modelled as normalization only: σ_Asc · Φ_CV / Φ_u, with Φ_u from
    `2d-unfolding/baseline_flux/flux_integral_universes_MEFHC.root` over **their** integration range.
  - Then K_flux = mean_u(Δours_u · ΔAsc_u). Their flux-shape response is missed.
  - It is valid only if both analyses use the same ME FHC PPFX prediction with the same ν-e/IMD constraint. That must
    be checked in 2110.13372's flux section, and **is not yet checked**.
- **No route for the rest:**
  - **GENIE knobs:** their CV is MnvTune-v3, which isn't in the repo (OI-59's row), and their per-knob responses
    aren't public.
  - **Detector:** their reco estimators respond differently.
  - **Statistics:** the overlapping ME FHC data are positively correlated in a way neither covariance models. The
    supplement gives only the total.
- **The bracket to report:**
  - χ² at K = 0, and at K = K_flux,norm;
  - χ²(ρ) for a uniform correlation ρ = 0, 0.5 and 0.9 on the rest of the shared total;
  - ρ*, the correlation at which the reading flips.

**A fallback at about 0 node-h, also indicative only:**
- the adopted config-(a) 5D covariance, marginalized to 4D (`project_cov_nd.py`);
- plus a truth-level MC migration from E_avail to E_avail^Asc in each q3 bin;
- with the (e) − (a) movement labelled (RE-1 `movement_4d.tsv`).
- **It isn't a covariance of the refined product,** and has to be labelled so.

## 6. The declaration, and the timeline to about 12/15

**The declaration fixes, before any number is read:**
- **The grid.** The primary grid is Ascencio's **44 cells**, now bin-identical through the hidden column. The 2
  super-cells stay beside it as the continuity statistic against 1.68/2.
  - Their muon gate is applied at truth.
  - The phase space outside ours (pT < 4.5, 1.5 < pz < 60) is named and excluded, not extrapolated.
  - The per-nucleon normalization is checked, since the fiducial nucleon counts differ.
- **The statistic:** χ² = dᵀ V⁻¹ d, with ndf equal to the number of cells.
  - The inverse is direct. An eigenvalue floor is declared only if V is ill-conditioned.
  - The N and the seed are fixed: 160 throws at seed 1000.
- **The controls, each with its pass rule written first:**
  - the CV, run through the throw driver, reproduces P4 to a declared tolerance;
  - the null throw is zero;
  - V and C_ours are symmetric and PSD;
  - the Jacobian check: the q3 marginal is exactly equal across the two E_avail axes;
  - a hidden-axis bump closure, within a declared bar (FPS: median 0.17 %, max 2.93 %).
- **The readings, fixed first:**
  - p ≥ 0.05 at both K ends reads "consistent (indicative)";
  - p < 0.05 at both reads "tension (indicative)";
  - a flip between the ends reads "correlation-dependent; undecided".
  - No PASS or goodness-of-fit wording is used. It isn't a combination, and it isn't a test of MINERvA's shared
    systematics.
- **The definition effect itself** is reported as the paired difference between the 139.57 readout and the
  E_avail^Asc readout of the same unfold, on the 44 cells.

**The timeline.** tier3-design's part assumes my axis spec by 12-03 and a GO.

| when | ibu-chi (the axis) | tier3-design (the covariance) |
|---|---|---|
| 12-02 | the axis spec | the declaration draft |
| 12-03 – 12-04 | the MP-2 S1 pre-pass code and the patch-tool column, with tests, mutants and cov2d's fence | the throw driver's code, tests and mutants; a Grok read (Grok ends 12-05) |
| 12-05 | the pre-pass and the amended dumps, ridden with binding 2 or run alone | the binding, the inventory connect, a pilot (CV + 2 throws) |
| 12-06 | — | the bulk throws |
| **12-07** | — | combine and read out (**nominal**) |

- **1-day slip:** 12-08.
- **3-day slip:** 12-10. That collides with memo 1's freeze work. I would then print the fallback, labelled, or keep
  the existing disclosure and carry the 44-cell comparison as the next update's first item.
- **Compounding risks:**
  - pscratch hangs (both of today's slots failed);
  - a purged uthrow bank (+1 day);
  - the same NERSC slots as IBUCOV-F, memo 1's chain and PG, which the director sequences;
  - the cert expires 2026-12-03T03:21:39Z.

## 7. What I recommend

- **Write the two declarations now** (the axis, and tier3-design's covariance). They cost no node-h and don't block
  memo 1.
- **Keep memo 1's measurement chain first in the NERSC order.** The axis's pre-pass and amended dumps ride with
  binding 2 only if the code is ready by then. Otherwise they run alone, after it.
- **The cost:** about 14 node-h expected (about 19 with family B, cap 60), plus about 1 for the axis. With memo 1's
  Option R (≈ 16) and O2 (≈ 5.5), that is ≈ 37 of the ≈ 141 balance. With Option F, ≈ 110.
- **Label the χ² indicative,** and report the K bracket.

## 8. Searches behind the absence claims

<!-- absence-ok: scoping statement; each item names its search -->
- **The S1 dumps' protection and copies.** I searched `phase1/mp2/s1(/|\b)|s1_1[A-P]\.npz` in binding 1's
  `protected-list.txt`, the 12-01 inventory's `summary.txt`,
  `2d-closeout/preservation-20261014/outputs/hsi_ls_lR.txt` and
  `measurement-paper/5d-community-20261024/fd/retention-20261110/hpss-20261111/manifests/`, at `277d9d5e`. None
  matched.
- **A matched systematics roster or a K.** I searched
  `git grep -n -I -i -E 'Ascencio.{0,180}(decompos|cross.cov|GENIE universe|nuisance|PPFX)'` over the tree, excluding
  MANIFEST.tsv, at `277d9d5e`. It returned only the K = 0 caveat lines.
