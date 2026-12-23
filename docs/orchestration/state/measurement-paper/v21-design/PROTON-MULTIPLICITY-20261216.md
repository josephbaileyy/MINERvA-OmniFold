# v2.1 design item: proton multiplicity as an OmniFold feature (2026-12-16)

**Owner:** tier3-design. **Due:** 2026-12-21 (director's Q2 to the lane, 2026-12-16). **Scope:** v2.1 design only.
**This is not v2 work.** Nothing here changes a v2 input, gate, launch or printed number. No job, read or NERSC action
is requested by this file; each phase below needs its own declaration and GO.

<!-- absence-ok: scopes this design item itself (no job run under it), not a claim about other results -->
**Status:** DESIGN. Nothing is run. Every number below is quoted from the file:line given beside it, at
`origin/main` 125acfc335bf5b391f062e99a490a9ea7013fbc0. Where a cost has no measured comparable, the item says so.

## 1. Why (the evidence)

- **The stress case.** D4 is `w = f^N`, with N counted from `part_gen` PDG codes. D4c counts protons (`2212`), with
  f = 1.3 and 1/1.3 (`nd-unfolding/pet/improvement_campaign/PROTOCOL-20260922.md:147`). The PET stress set ran D4c
  ×1.3 only, two replicates per case. Pool T supports about 6 disjoint replicates (`PROTOCOL-20260922.md:209-211`).
- **The failure.** Candidate C at K* = 10 scores R = −0.190 under D4c. It moves away on both replicates (−0.187,
  −0.194). CTL k = 3 scores 0.341, and C at k = 3 scores 0.131
  (`nd-unfolding/pet/improvement_campaign/REPORT-20260922.md:398,404,410`). Together with D4d, this is why no
  frozen candidate qualified for coverage (`nd-unfolding/pet/improvement_campaign/confirm/CONFIRM_RESULTS.md:86-101`).
- **The scalar path loses too.** On the scalar path, the k = 3 yardsticks fall to 0.11–0.30 under D4c
  (`nd-unfolding/pet/improvement_campaign/phase_e/PHASE_E_SCALAR-20260922.md:24-25`). Efficiency correction scores
  0.26–0.31, and −0.40 at k = 10 (`PHASE_E_SCALAR-20260922.md:390-391`).
- **D4c is visible at reco level.** E1 measured AUC − ½ = 0.039 against an ESS-scaled threshold of 0.0024
  (`CONFIRM_RESULTS.md:78-81`). E1's classifier used only `pt, ppar, eavail, q3, tok_sumE, tok_n`
  (`phase_e/run_identifiability.py:40`). The last two are the summed energy and the count of reco cluster tokens
  (`phase_e/distortions.py:403-408`). **No particle-ID input was used.** The power comes from calorimetric topology
  alone.
- **The cause is not established.** The D4 weights are functions of the truth PDG codes, which PET's truth cloud
  receives, so E1's scalar acceptance explanation does not transfer directly (`REPORT-20260922.md:405-409`;
  `REVIEW_DISPOSITION-ROUND2-20260925.md:57`). This item tests a *hypothesis*: that giving step 1 a reco proton
  observable, and step 2 a truth proton count, removes the moves-away. It does not presume the cause.

## 2. What the inputs hold today

- **Scalar OmniFold tuples: no reco proton count.**
  - The reco tree branches are `sim, sim_pz, sim_eavail, sim_q3, sim_W, sim_pass, w_reco`
    (`MINERvA101/MINERvA-101-Cross-Section/runEventLoopOmniFold.cpp`, the reco-signal block from ~955).
  - The event loop's own comment says: "No clean RECO estimator exists in these tuples (reco hadronic info is
    calorimetric clusters only -- no per-particle id/momentum)" (`event/CVUniverse.h:244-247`).
  - That statement holds for **the dumped OmniFold tuples**. It does not hold for the AnaTuples the loop reads (next
    bullet).
- **The upstream MasterAnaDev AnaTuples: they do carry proton candidates.** The recorded branch survey lists the same
  candidate branches in MC and in data:
  - MC: `MasterAnaDev_mc_AnaTuple_run00111000_Playlist.root`, 4,190 branches.
  - Data: `MasterAnaDev_data_AnaTuple_run00010068_Playlist.root`, 3,687 branches.
  - Source: `docs/orchestration/state/data-survey-20261022/outputs/followup/branches_fhc_{mc,data}_1B.json`.

  The relevant ones:
  - leading proton candidate: `MasterAnaDev_proton_score`, `_score1`, `_score2`, `_T_fromdEdx`, `_P_fromdEdx`,
    `_theta`, `_calib_energy`, `_prongType`, `_patternRec`, start/end points;
  - secondary candidates, arrays with `_sz` count companions: `MasterAnaDev_sec_protons_proton_scores{,1,2}`,
    `_pion_scores{,1,2}`, `_T_fromdEdx`, `_T_fromCalo`, `_E_fromdEdx`, `_prongType`, `_patternRec`;
  - **systematic shifts already computed upstream**, for both the leading and the secondary candidates:
    `*_score1_{Birks_bias, MEU_biasUp/Down, BetheBloch_biasUp/Down, Mass_biasUp/Down}` and `*_E_*` for the same five;
  - track counts: `VertexTrackMultiplicity`, `multiplicity`, `MasterAnaDev_BlobNTracks`.

  **Not yet verified:**
  - whether these branches are filled, i.e. not defaults, for our selected events;
  - the survey JSON's third column, which reads 1 for every branch, so it does not give array length;
  - whether the 2B–1P playlists match 1B.

  Phase 0 checks all three.
- **Truth side: already available, with a counting mismatch to settle.**
  - The dumped tuples carry `MC_nproton` = protons with KE > 110 MeV over the full final-state list
    (`CVUniverse.h:248`; `runEventLoopOmniFold.cpp:977,1143`).
  - D4c instead counts protons among the top-12-by-energy truth hadrons of `part_gen`, with no KE threshold
    (`PROTOCOL-20260922.md:147`; `PHASE_E_SCALAR-20260922.md:77-79`). 27.40 % of events have an empty cloud, so N = 0
    and w = 1 (`nd-unfolding/pet/POINTCLOUD_PROJECTION.md:52-64`; KNOWN_ISSUES #12).
  - A feature built on `MC_nproton` and a stress built on `part_gen` counts are **different variables**. The test in
    §5 has to declare which one it uses.

## 3. Feature definition (to be frozen in the phase-1 declaration)

- **Reco (step 1): `N_p^reco`**, the number of proton candidates passing a score cut:
  - the leading candidate counts if `MasterAnaDev_proton_score1 > s_p`;
  - each secondary candidate counts if `sec_protons_proton_scores1[i] > s_p` and its pion score is lower.
  - `s_p` is chosen on MC **before** any data/MC look, to maximize truth-matched purity × efficiency at
    `MC_nproton`'s 110 MeV threshold.
  - Companion: the leading candidate's `T_fromdEdx`, to give step 1 the threshold region.
  - Capped at 3+ so that rare high-multiplicity tails do not drive the classifier.
- **Truth (step 2): `N_p^true`.** Primary: `MC_nproton` (KE > 110 MeV, untruncated). Alternative: a `part_gen` count
  matching D4c, so that the §5 test is like for like.
- **Where it enters.** It is added to the scalar feature set of the v2.1 configuration as one extra column in each
  step. It is **not** added to the printed binning: it stays an auxiliary unfolding input, not a reported axis.
  Reporting `N_p` as an axis would be a separate v2.1 decision.
- **Cost of the column.** 32,849,103 MC rows × 4 B = 131 MB in float32 per column, on the existing per-event basis
  (memory record of 2026-12-07; `appD_reproducibility.tex:28` for the row count).

## 4. Checks before the feature can bind

**4a. Data/MC check on multiplicity (Phase 2).**
- Compare `N_p^reco` and the leading `T_fromdEdx` in data and MC, per playlist and summed:
  - with the flux and interaction universes as bands;
  - in the selected sample and in bins of reco `E_avail`.
- Pass rule, to be predeclared before the look: χ²/ndf with the full covariance, and per-`N_p` ratio bands.
- A mismatch is not a veto, but it fixes how the detector bands of §4b must be drawn. It is also a physics result in
  itself (the proton ×1.3 question).

**4b. Detector systematics (Phase 3).**
- **Tracking threshold / reconstruction efficiency.** No upstream shift exists. Vary `s_p` and the 110 MeV truth
  threshold together (±1 step each), and use the truth-matched candidate efficiency (`proton_prong_PDG`,
  `proton_prong_traj_ID` in MC) as a reweight band.
- **Birks, MEU, Bethe–Bloch, mass.** Recompute `N_p^reco` from the upstream `*_score1_*_bias*` branches (§2):
  - seven shifted copies of the column: Birks has one; MEU, Bethe–Bloch and mass have up and down;
  - one unfold per shift;
  - no new event-loop physics, only reading the shifted branches.
- **Reinteractions (GEANT_Proton).** The weight universes already exist (`nd-unfolding/fd_1b_toys.py:87`). **Hard
  dependency:**
  - GEANT_Proton's departure inside the 5D estimator is unexplained. The diagnosis read MIXED, with no mechanism
    licensed (`docs/orchestration/CATALOG.md:544`).
  - LL5D's primary reading excludes the band.
  - Joseph put a further study on the post-paper follow-up list (`DECISION-20261112-joseph-1a-cfs-and-redump-timing.md`,
    addendum, "okay lets leave GEANT as a followup").
  - A proton feature makes this band *more* important, not less. **v2.1 cannot use the feature in a primary result
    until that follow-up resolves the departure, or until the feature's reading is declared without the band, as
    LL5D does.**

## 5. The predeclared test (D4c), Phase 4

- **Arms:** the v2.1 configuration without the feature (reference) and with it, at the same seeds and the same k
  values (k = 3 and the declared K*).
- **Cases:**
  - D4c ×1.3 and ×1/1.3, using the **same** `part_gen` counting as `PROTOCOL-20260922.md:147`, so the result is
    comparable with `REPORT-20260922.md:398`;
  - the `MC_nproton`-threshold variant as a secondary;
  - **D4d ×1.3 as a negative control.** Neutrons stay hidden from a proton feature, so the feature should not "fix"
    D4d. If D4d improves too, the gain is not specific.
  - Nominal (no distortion), so that adequacy is not lost.
- **Replicates:** **6 disjoint pool-T replicates per cell**, the pool's stated capacity (`PROTOCOL-20260922.md:210`),
  against 2 in the September campaign.
- **Pass rule (all must hold, declared before any run):**
  1. no moves-away (R ≤ 0) on any D4c replicate, at k = 3 or at K*, in the with-feature arm;
  2. the with-feature D4c recovery exceeds the reference arm's by more than the replicate spread (Holm across the
     two magnitudes);
  3. nominal adequacy keeps the imported floor (0.5559785255 aggregate; 0.6 × each region's reference,
     `PROTOCOL-20260922.md:206-207`);
  4. D4d is reported, not graded.
- **Identifiability re-run.** Re-run E1 with `N_p^reco` added to its feature list (`run_identifiability.py:40`) and
  report the D4c AUC − ½ against 0.039, with the same scaled-null threshold.

## 6. Hours

Split into (a) machine, (b) lane gate-hours and (c) waiting on Joseph, per the 12-07 rule. **Every lane-hour figure
is my estimate, not measured.** A measured comparable is named where one exists.

**Target (follow-up, 2026-12-16).** Joseph ruled on 2026-12-15 "gpu or delta only": no m3246 CPU (the director's
relay to this lane on 2026-12-16; not yet in a DECISION file on main). So every machine row names its target, either
GPU nodes on m3246_g or Delta. infra-247 sets Delta up from 12-19.
- Phases 0, 1 and 1b read the MasterAnaDev AnaTuples on Perlmutter's pscratch. One MC file in the survey is
  21,456,672,032 bytes (`branches_fhc_mc_1B.json`). They are therefore costed on **GPU nodes on m3246_g**. Delta would
  first need those AnaTuples copied, which is not scoped here.
- Their measured basis is CPU node-h. On a GPU node they are **CPU-shaped and not measured**. The GPU figures below
  take 2× the CPU node-h, because a Perlmutter GPU node has half a CPU node's cores. That factor is my estimate.
- Running the event loop away from CPU nodes needs a reproduction test before bulk use: the same bytes on both, or a
  stated tolerance (`DECISION-20261130b-joseph-v2-start-and-compute.md:23`). That is row 1r.
- Phase 2 reads only the dumped columns. It is **CPU-shaped → Delta**, with no Delta basis measured.

<!-- absence-ok: 'unmeasured' quotes ASSESSMENT-20261031-eavail-charged-pion-mass-switch-pricing.md:173, which carries its own scoped search; 'not measured' scopes the cost basis named in this table -->
| phase | (a) machine | (b) lane gate-hours | (c) Joseph | basis |
|---|---|---|---|---|
| 0. Branch fill check: 1 playlist, MC + data, selected events | GPU m3246_g: ~0.06 GPU node-h (CPU-shaped; 2 × 0.03), 1 connect (1–6 min) | 3 (script, tests, read, GO) | 0 | 0.030 CPU node-h per playlist pass, MP-1 (`ASSESSMENT-20261031-eavail-charged-pion-mass-switch-pricing.md:620`); ×2 my estimate |
| 1. Event-loop change + 12-playlist CV re-dump | GPU m3246_g: ~0.72 GPU node-h (2 × 12 × 0.030); re-dump of `of_inputs_5d.npz` **unmeasured** (analogue 7:12 wall, `…pricing.md:173`) | 8 (C++ change, unit tests, the login-pin re-pin, 2 reads, PR) | 0 | same basis |
| 1r. Reproduction test: one playlist pass on a GPU node against a CPU-node product of the same loop, bytes compared | GPU m3246_g: ~0.06 GPU node-h | 2 | 0 | `DECISION-20261130b…:23`; same basis |
| 1b. Universe event loops, if the detector bands need the column per universe | GPU m3246_g: ~7.8 GPU node-h (2 × 3.913, for 132 passes, `…pricing.md:620`); the 5D universe loops have aged out (`CATALOG.md:254`) | 2 | 0 | measured CPU analogue; ×2 my estimate |
| 2. Data/MC multiplicity check | Delta (CPU-shaped): < 0.5 node-h (histograms) | 5 (declaration, tool, read) | 0 | my estimate; no Delta basis measured |
| 3. Detector systematics: 7 shifted columns + threshold pair + efficiency band, 1 unfold each, ~10 unfolds | GPU m3246_g: 10 × 0.028559 ≈ 0.29 GPU node-h | 6 | 0 | 0.028559 GPU node-h per config (e) unfold (`state/gpu-timing-20261023/REPORT.md:9,22,70`) |
| 4. D4c test: 2 arms × (2 D4c + 1 D4d + 1 nominal) × 6 replicates, k = 3 and K* from the same runs | GPU m3246_g: 48 unfolds ≈ 1.37 GPU node-h | 10 (declaration, Holm rule, runner, 2 reads, mutants, report) | 0 | same unfold basis; the PET path's cost per unfold is **not measured** on this basis |
| GEANT_Proton follow-up (§4b) | not scoped here | not scoped here | Joseph decides whether it is opened | `DECISION-20261112…` addendum |
| **Total, excluding the GEANT follow-up** | **~2.5 GPU node-h on m3246_g + < 0.5 Delta node-h, plus 1b's ~7.8 GPU if needed; 0 m3246 CPU** | **~36 lane-h** | **0** | |

Waiting time is set by NERSC windows and reader turnaround, not by this lane. The next maintenance is
2027-01-11→01-15.

## 7. Open questions this item does not decide

- Whether v2.1 reports `N_p` as an axis, as well as using it as an input. Not proposed.
- Whether the PET path (truth cloud already holding PDG codes) or the scalar path is the v2.1 carrier. §5 runs on the
  scalar path because that is where the feature is missing. On the PET path the truth side already sees protons, so
  only the reco side would change.
- The GEANT_Proton follow-up (§4b). It was Joseph's call on 11-12 and remains on his post-paper list.

## 8. Workspace note

`MINERvA101/MINERvA-101-Cross-Section/` holds `runEventLoopOmniFold_OLD.cpp` and `runEventLoopOmniFold_OLDEST.cpp`
beside the live loop. Phase 1 edits only `runEventLoopOmniFold.cpp` and `event/CVUniverse.h`. The two stale copies
should be retired, not edited.
