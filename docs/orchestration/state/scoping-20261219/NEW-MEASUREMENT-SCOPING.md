# "The new measurement": scoping, with the assumption stated (ens-build, 2026-12-19)

This is a scoping note only. No job, no NERSC contact and no outside contact were involved. The director asked for it on 2026-12-19 as pull-forward work.

## What Joseph said, and what this note assumes

- **Joseph's words, via desk, 2026-12-19T13:52Z:** "...the open note items we wanted to start investigations for like neut and like the new measurement". Desk has nothing more from him on this item.
- **How the open-items list files it.** The list links "the new measurement" to KNOWN_ISSUES 82 only: GiBUU's sample stops at ~20 GeV ([OI] l.39-41, l.228-232). That link was made by the list's extractor, not by Joseph. KI 82's text says "the new 5D", meaning the 5D generator prediction.
- **Two readings.** This note costs both, so Joseph can choose:
  - **A (default).** An investigation that removes the GiBUU high-energy gap, so the GiBUU comparison covers the whole measured p_∥ range. It ties directly to the KI row the list names.
  - **B.** A genuinely new measurement: a new observable, region or sample after v2. The record so far is against new measurement compute for now ([SUC] l.8: "stop new measurement production for now"; l.12-13: a "NO-GO for immediate new compute").
- **ASK JOSEPH:** is it A, B (and if B, which observable), or something else?

## Why GiBUU's ~20 GeV limit matters (reading A)

- **The sample is cut at 20 GeV.** The jobcard sets `Enu_upper_cut = 20.0` ([JC] l.104), but the MINERvA ME flux file extends to 94.75 GeV ([KI] l.72).
- **What is missing.** Every GiBUU prediction (3D, (E_avail, W), 5D) is empty above p_∥ ≈ 20 GeV/c and low in the highest-p_∥ cells.
  - Above 20 GeV lies 5.2% of σ_CC; in the other generators, 0.92–1.05% of the p_∥ < 6 GeV/c part ([KI] l.72).
  - Above p_∥ = 4.5 GeV/c, at least 11.71% / 12.59% of the cross section in the GENIE CV and NuWro samples comes from E_ν > 20 GeV ([PW] l.33; also [S2] l.38-39, whose "appD comment line 31" pointer is stale).
  - So the paper compares GiBUU on only the 8 cells below p_∥ = 4.5 GeV/c and forms no value on the other 8 ([PW] l.33).
- **The normalization differs.** GiBUU renormalizes its flux inside 20 GeV, so it is high by 1/0.987 against the data convention ([KI] l.72). The data are normalized to the flux integral over 0–100 GeV (arXiv:2106.16210, PDF p. 5).
  - A per-event reweight fixes the convention, but the events above 20 GeV are still absent ([KI] l.72).
- **Consequence.** Until a new sample exists, any GiBUU comparison must restrict its domain or state the deficit ([KI] l.72).
- **F0 does not fix it.** F0's row 2 (Stage 0c GiBUU, 20 tasks) reuses the existing Stage 0c inputs ([F0] l.30). The row names no new GiBUU generation; that it changes none is my inference from that row.

## Generators and inputs that exist

| Generator | Where | Source |
|---|---|---|
| GiBUU v2019 | NOvA CVMFS `/cvmfs/nova.opensciencegrid.org/externals/gibuu/v2019`; runs natively on Perlmutter; the existing sample was made with it | [R] l.169-171; [KI] l.72 |
| GENIE (CV base `DefaultPlusValenciaMEC`) | container, as used for the samples | [R] l.28 |
| NuWro v21_09_1 | larsoft CVMFS | [C] l.517 |
| NEUT 5.8.0 | public container `picker24/neut_580:alma9`; licence unstated | [S2] l.12-16; `NEUT-SCOPING.md` |

**Readers and flux:**
- `gibuu_to_xsec3d.py` already reads GiBUU output ([R] l.183). The 5D path has a GiBUU product, `gen5d_fluxfix/gibuu_cv_xsec5d_fluxfix.npz` ([KI] l.72).
- GiBUU's ME flux file is `MINERvA_MEflux.dat` ([JC] l.87).
- The analysis flux histogram is cut to [0.5, 50] GeV ([S2] l.38).

## Rough cost

- **A: a GiBUU sample with the upper cut raised to cover the flux.**
  - Compute:
    - The old sample was 80 tasks × 16 CPUs × ≤ 45 min on the shared QOS ([SB] l.4-11). That is ≤ 960 CPU-h, about ≤ 3.75 node-h on 256-CPU nodes ([S2] l.58).
    - Events above 20 GeV may cost more per event. That is unmeasured, so a pilot (≤ 0.5 node-h) measures it first. <!-- absence-ok: a cost projection for a sample not yet generated; the only GiBUU run on record is the 20 GeV one ([SB], [R] l.169-185), so there is nothing above 20 GeV to have measured -->

    - Even at 10× the old sample, the compute is ≤ 40 CPU node-h.
  - Lane effort: about 10–15 lane-h plus ~4 gate-h. My estimate is scaled from eav139's ~20 lane-h for a new generator ([S2] l.81), less the reader, which exists here.
  - Calendar: about 1 week after a GO: a pilot window, then a full window, then the reprocessing.
  - **Open physics question:** whether GiBUU v2019's DIS/hadronization is valid above 20 GeV. This note has no source either way.
- **B: a new measurement.** It cannot be costed without an observable. As an anchor only, v2's LL5D set new reserved 1,463.0 GPU node-h for 975 tasks ([PB] l.28), with ~437–535 node-h expected ([PB] l.50).
  - The v2 ensemble ran from 2026-12-07 (package) to 2026-12-18 (production submit), per the directory dates.
  - So B is weeks, not days, and needs Joseph's scope decision first. It should also respect [SUC]'s no-go.

## Sources

- [OI] `~/director-tools/hub/codex-kit/openitems/lane/queue/results/0003/last-message.txt`
- [KI] `KNOWN_ISSUES.md` (row 82)
- [JC] `3d-unfolding/genie/work_gibuu/gibuu_mefhc_numu.job`
- [SB] `3d-unfolding/genie/sbatch_gibuu_mefhc.sh`
- [R] `3d-unfolding/genie/README.md`
- [S2] `docs/orchestration/state/v2-20261130/eavail139/records-20261214/S2-NEUT-ESTIMATE.md`
- [C] `.../fd/fdbias-v2-20261130/probe-b/out-cvmfs-20261130/listing.out`
- [F0] `.../ensemble-20261207/f0-20261213/F0-SCOPE.md`
- [PB] `.../ensemble-20261207/ll5d-launch-run-20261213/plan-basis-new.md`
- [SUC] `docs/orchestration/PROPOSAL-20261005-scalar-measurement-successor.md`
- [PW] `docs/orchestration/state/2d-closeout/stageF/methods/fived16/printed-wording.md` (the paper's FIVED16 wording with values resolved)
- arXiv:2106.16210, read as in `NEUT-SCOPING.md` [P]

`...` = `docs/orchestration/state/measurement-paper/5d-community-20261024`
