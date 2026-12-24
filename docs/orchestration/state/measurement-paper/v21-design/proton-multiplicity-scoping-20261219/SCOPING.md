# Proton multiplicity as a v2.1 candidate: 1-page scoping (limitation-resolver, 2026-12-19)

**Asked by** Joseph, via the director (2026-12-19). **Scope:** v2.1 planning only. This is not v2 work, and nothing here
asks for a job, a read or a NERSC action. **Builds on** tier3-design's merged design
`v21-design/PROTON-MULTIPLICITY-20261216.md` (#2229; called T3 below). T3 makes N_p an extra *input* to the unfolding.
This note adds what T3 leaves open: N_p as a **reported** observable (T3 `:176`), the literature, the generator side,
and the extra cost. Every repo citation is checked at `0864ad29` by `state/cresp-axis-check-20261219/check_citations.py` against `citations.tsv` (output: `citations-check.txt`).

## 1. What the PET stress tests show

- **Proton content ×1.3 at fixed true E_avail (D4c) defeats the September estimators.** Candidate C at K* = 10 moves
  *away* from the truth on both replicates (R = −0.190; `CONFIRM_RESULTS.md:56,95`). The cause is not established
  (`:97`).
- **The change is visible in reco data, without particle ID:** AUC − ½ = 0.039 against a 0.0024 threshold
  (`CONFIRM_RESULTS.md:80`).
- **The scalar estimators barely move the proton composition.** Their final weights by truth proton class
  (0/1/2/3+), relative to the exact weights, are ≈ (1.55, 1.21, 0.95, 0.55) (`DIAGNOSTICS-20260925.md:60`).
- **Full-event inputs help only partly.** Reco summaries at step 1 raise proton-topology recovery from 0.02 to 0.22–0.26
  (`REPORT-20260926.md:45`). The two PET finalists reached 0.391 and 0.348 on the 28-bin E_avail × proton-class
  histogram (`REPORT-20260926.md:109`; definition `PROTOCOL-20260925.md:90`).
- **The PET campaign ended with no eligible design** (`DECISION_RECORD-pet-final-design.md:49`). Its D4c-specific
  stress stage C5 was never scored (`:48`).
<!-- absence-ok: 'unmeasured output' scopes this project's own products: N_p is not a reported axis of v1 or v2 (T3 :84, :176), not a claim about other experiments -->
- **Reading:** an unfolded result built from E_avail-type inputs gets its proton composition mostly from the prior.
  That makes N_p both a missing *input* (T3) and an unmeasured *output*.

## 2. Observable (proposed; frozen only by a v2.1 declaration)

- **Truth N_p:** final-state protons with KE > 110 MeV, classes 0/1/2/3+. This is the dumped `MC_nproton` rule
  (T3 `:64`; event-loop patch `runEventLoopOmniFold-truthx.patch:9`). 110 MeV is also the proton threshold of
  the 4.2 GeV CH μ+p analysis of Walton et al. (arXiv:1409.4497, PRD 91, 071301; abstract: "proton kinetic energies greater than 110 MeV").
- **Reported as N_p class × the seven E_avail bins** (28 cells, PET's E4 layout), inside the existing muon phase space
  and CC-inclusive signal. Alternative: N_p class × the sixteen cells (64 cells). Choose by the
  closure statistics of §4.
- **Reco N_p:** proton candidates from the MasterAnaDev AnaTuples, passing a score cut (T3 §3).

## 3. Inputs and generators

- **AnaTuples:** proton-candidate branches exist in MC and data: leading `MasterAnaDev_proton_score1`, secondary
  `MasterAnaDev_sec_protons_proton_scores1`. Their Birks, MEU, Bethe–Bloch and mass shifts were computed upstream. Truth
  `truth_N_proton` is also there (`branches_fhc_mc_1B.json:15435,17725,19745`).
- **What's missing:** reco N_p is **not** in the dumped OmniFold tuples; it needs an event-loop change and a re-dump
  (T3 §2 and phase 1).
- **Generators** (GENIE 2.12.10 CV and MEC, Tune v1, NuWro, GiBUU): our flatteners already loop over final-state PDG
  codes, including 2212 (`gen_to_xsec5d.py:95`, `nuwro_to_flat_5d.C:67`, `gibuu_to_xsec3d.py:15`), but store no
  proton count. Comparing generators on N_p therefore needs a **re-flatten**. Where the raw inputs live, after the
  12-17/18 purges, is Phase 0's first check.

## 4. Closure and validation needed (beyond T3 §4–5)

1. **T3's D4c test first** (feature vs no feature, 6 replicates, D4d as a negative control). If the feature does not
   remove the moves-away, a reported N_p axis is not credible. **Stop there.**
2. **Proton detector bands on the reported axis:**
   - the 7 shifted score columns;
   - a tracking-threshold and efficiency band;
   - GEANT_Proton. Its departure in the 5D estimator is unexplained, so T3 `:114-116` blocks a primary result until
     Joseph's follow-up resolves it or the reading is declared without the band.
3. **Data/MC check of reco N_p** with a rule fixed before the look (T3 §4a).
4. **Closure on the reported 28 cells:** generator-swap truths (NuWro, GiBUU) and D4c up and down, with residual rules
   fixed in advance.
5. **The same pseudo-experiment uncertainty validation that v2 applies to its reported cells**, extended to the
   N_p cells.

## 5. Rough cost (estimates; not measured unless cited)

<!-- absence-ok: 'unmeasured' scopes the cost basis of the re-flatten row (no measured comparable cited here), not a claim that a result does not exist -->
| item | machine | lane | source |
|---|---|---|---|
| T3 phases 0–4 (input feature + D4c test) | ~2.5 GPU node-h (+ ~7.8 if universe loops are needed) | ~36 h | T3 `:169` |
| generator re-flatten for N_p (5 predictions) | small, CPU-shaped → Delta; unmeasured | ~8 h | my estimate |
| reported axis: ensemble rerun with the feature (v2 scale) | ~66 GPU node-h for N = 2,000 | ~20 h (declaration, readout, reads) | `ENSEMBLE-DECLARATION.md:554` |
| closure (4) and validation (5) | ~5–15 GPU node-h at 0.028559 per unfold | ~20 h | `ENSEMBLE-DECLARATION.md:542`; count my estimate |
| **total** | **~75–90 GPU node-h** | **~85 lane-h ≈ 3–5 calendar weeks** with reads and windows | |

## 6. Fit with v2.1

- **No change to v2.** The input feature (T3) and the reported axis are separable. The feature is the cheap
  prerequisite and should go first; the axis is a separate v2.1 decision once its D4c result is in.
- **Dependencies:**
  - the v2.1 estimator choice;
  - the GEANT_Proton follow-up (Joseph's post-paper list);
  - the "GPU or Delta only" compute rule (T3 §6).
- **Ownership overlap:** T3 is tier3-design's, with milestone "proton-mult-v2.1-scope" due 2026-12-21. This note does
  not replace it. The director decides who carries the reported-axis part.

## 7. Literature

Abstract-verified (arXiv abstract pages, 2026-12-19):
- **Proton multiplicity has been measured, but at lower energies or on other targets than ours:**
  - T2K ND280 on hydrocarbon (arXiv:1802.05078, PRD 98, 032003): CC0π with and without protons;
  - MicroBooNE on argon: inclusive proton multiplicity (arXiv:2402.19216, PRD 110, 013006), and double-differential
    in multiplicity × kinematics × available kinetic energy (arXiv:2609.40237).
- **The checked MINERvA papers measure proton kinematics, not multiplicity:**
  - summed proton KE jointly with muon kinematics, 2–20 GeV (MINERvA, arXiv:2203.08022);
  - muon and proton kinematics on C, CH, H2O, Fe and Pb at ~6 GeV (Kleykamp et al., arXiv:2503.15047, PRD 112,
    052005).

  The read found no MINERvA proton-multiplicity cross section and marked that absence **UNVERIFIED**. This note does
  not claim that none exists.
- **OmniFold precedents:** the method paper (arXiv:1911.09107, PRL 124, 182001); H1's unbinned measurement of jet
  angularities (arXiv:2303.13620); ATLAS's unbinned OmniFold measurement of Z+jets (arXiv:2611.24270).

The outside read's other claims are **unverified** and must not be cited from this note. That includes the thresholds
and generator conclusions not in the abstracts, and the MINERvA tracking-threshold figure. Three of its attributions
failed the abstract check: 2510.07463, 2303.13620 as multiplicity, and 1801.07975. See
`reads/read1-codex-school2/abstract-check.md`.
