# Tune v1's composition in the sixteen regions
**PRELIMINARY, simulation, no result of the data.** note-exec, 29 December 2026.

This is the composition of MINERvA Tune v1's signal before unfolding: the share of each region's cross section by GENIE's interaction type, in percent. p_T, p_parallel and q3 are in GeV/c, E_avail and W in GeV.

| region | p_T | p_parallel | E_avail | q3 | W | QE | 2p2h | RES | DIS | coherent | events |
|---|---|---|---|---|---|---|---|---|---|---|---|
| R00 | 0 to 0.7 | 1.5 to 4.5 | < 0.8 | < 2 | all | 21.0 | 16.5 | 48.5 | 12.2 | 1.8 | 4,071,781 |
| R01 | 0 to 0.7 | 1.5 to 4.5 | all | > 2 | > 1.8 | 2.9 | 0 | 0.2 | 95.4 | 1.5 | 3,798,081 |
| R02 | 0 to 0.7 | 1.5 to 4.5 | > 0.8 | < 2 | < 1.8 | 0.1 | 3.5 | 55.7 | 37.3 | 3.5 | 892,104 |
| R03 | 0 to 0.7 | 1.5 to 4.5 | > 0.8 | < 2 | > 1.8 | < 0.05 | 0 | 10.9 | 83.2 | 5.8 | 525,339 |
| R04 | 0 to 0.7 | 4.5 to 60 | < 0.8 | < 2 | all | 25.8 | 18.8 | 44.5 | 8.7 | 2.1 | 5,782,764 |
| R05 | 0 to 0.7 | 4.5 to 60 | all | > 2 | > 1.8 | 3.9 | 0 | 0.2 | 92.8 | 3.2 | 886,761 |
| R06 | 0 to 0.7 | 4.5 to 60 | > 0.8 | < 2 | < 1.8 | < 0.05 | 4.7 | 57.8 | 32.6 | 4.8 | 749,580 |
| R07 | 0 to 0.7 | 4.5 to 60 | > 0.8 | < 2 | > 1.8 | < 0.05 | 0 | 10.8 | 81.5 | 7.7 | 359,038 |
| R08 | 0.7 to 4.5 | 1.5 to 4.5 | < 0.8 | all | < 1.8 | 36.2 | 4.7 | 41.4 | 17.7 | < 0.05 | 1,490,753 |
| R09 | 0.7 to 4.5 | 1.5 to 4.5 | all | all | > 1.8 | 0.8 | 0 | 1.9 | 97.2 | 0.1 | 4,223,666 |
| R10 | 0.7 to 4.5 | 1.5 to 4.5 | > 0.8 | < 2 | < 1.8 | 7.7 | 0.1 | 58.2 | 33.9 | 0.1 | 889,167 |
| R11 | 0.7 to 4.5 | 1.5 to 4.5 | > 0.8 | > 2 | < 1.8 | 3.2 | 0 | 40.7 | 56.1 | < 0.05 | 636,276 |
| R12 | 0.7 to 4.5 | 4.5 to 60 | < 0.8 | < 2 | all | 42.7 | 6.1 | 38.7 | 12.5 | < 0.05 | 2,226,299 |
| R13 | 0.7 to 4.5 | 4.5 to 60 | all | > 2 | < 1.8 | 7.3 | 0 | 43.1 | 49.6 | < 0.05 | 962,469 |
| R14 | 0.7 to 4.5 | 4.5 to 60 | all | > 2 | > 1.8 | 0.5 | 0 | 1.3 | 98.1 | 0.1 | 4,147,782 |
| R15 | 0.7 to 4.5 | 4.5 to 60 | > 0.8 | < 2 | all | 9.9 | 0.2 | 55.6 | 34.2 | 0.1 | 1,204,441 |

The statistical uncertainty of the simulation is at most 0.07 percentage points. "0" means no event of that type, "< 0.05" a few.

**All sixteen regions together:** QE 12.8, 2p2h 6.0, RES 26.4, DIS 53.6, coherent 1.2.

## How to read it
- **DIS isn't only high W.** GENIE's DIS also holds the non-resonant part at low W, so the regions with W below 1.8 GeV have 18 to 56% DIS (R02, R06, R08, R10, R11, R13), and part of the 12% in R00 can come from there too. GENIE's manual says of its DIS model: "it is the model used for the nonresonant processes that compete with resonances in the few-GeV region" [1].
- **The types** are GENIE's, as stored in MINERvA's files (`mc_intType`): 1 QE, 2 RES, 3 DIS, 8 2p2h [2], 4 coherent [3]. No other type occurs in the sixteen regions.
- **QE above W = 1.8 GeV** (R01 2.9%, R05 3.9%, R09 0.8%, R14 0.5%) is more than one expects from ordinary quasielastic scattering. A suggestion that nobody has tested: quasielastic production of charmed baryons, the lightest of which has a mass of 2.29 GeV. GENIE has this process [1], and its manual shows that it has to be excluded separately when one selects quasielastic events [4]. If this is the cause, the true W of these events piles up near 2.29 and 2.45 GeV, smeared because W is calculated for a nucleon at rest.
- **In no region:** one DIS event outside them, and 2,801 events without q3 or W.

## Checks
- The job compared all 32,849,103 events with version 2's event table: p_T and p_parallel are equal bit for bit in every row, and q3, W and the weights are equal too.
- The totals per region equal those calculated from our own event table before the job: the largest relative difference is 1.6e-13, and the numbers of events are the same.
- Independent recalculation of the shares from `types.json`: agrees, 31 December 2026. review recalculated all 80 shares, the sixteen numbers of events and the line for all regions together with its own program (hub/review-lane-20261223/recalc-types.py, sha256 6cb70fa0a84517d1a85e62c00982a04f36211d4a7c50293de569a7ee26f900cf).

## Sources
- **Result:** `types.json`, sha256 b61c75f7bbb6ff9b13ff1104c52dd6880b0044a01668156a1a8f0c6477ffe00c, from job 64108021, fetched on 29 December (commit 27b252ea174cf32ab08405d2730b885b5ae77086).
- **Programs:** `int_types.py` and `table.py` in `interaction-types-20261228`, merged as d7267f8061bfc38aa85c89a20037c3aaf34bcc2e.
- [1] GENIE Physics & User Manual, version 2.10.0, arXiv:1510.05494v1, Sec. 2.3. Our simulation is GENIE 2.12.6; its own manual wasn't looked at.
- [2] MinervaExpt/MINERvA-101-Cross-Section, `studies/PerEventVarByGENIELabel.h`, lines 20-23, commit 5fdc3f86cc86f4efe0d7740e1cd308d8651b7a0b.
- [3] MinervaExpt/MAT-MINERvA, `universes/MnvTuneSystematics.cxx`, line 136 (`== 4  // Coherent`), and `calculators/WeightFunctions.h`, line 58 (the weight for coherent pions), commit 5bf46c535afaafb9328b7b2bff091ad90c87c479.
- [4] The same manual, Sec. 7.5, example 1.
