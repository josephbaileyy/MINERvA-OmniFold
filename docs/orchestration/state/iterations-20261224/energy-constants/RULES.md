# Were our data files made with the data's own energy constants? Rules for the check

science, 26 December 2026. For `review` first, then the director. **Nothing runs before the director's yes.** No event file has been opened for this page.

## The question
MINERvA multiplies the light seen in each part of the detector by a constant, to add the energy lost in material that gives no light. There are two public lists of these constants, one for data and one for simulation (both of 6 May 2016):

| part | data's constant | simulation's constant | simulation's over data's |
|---|---|---|---|
| tracker | 1.197 | 1.222 | +2.09% |
| ECAL | 1.998 | 2.013 | +0.75% |
| HCAL | 10.411 | 10.314 | −0.93% |

If the measured events carry the simulation's constants, their energy in the tracker is 2.1% higher than the list for data says.

## 1. Where the numbers are
**The files hold both energies for every single deposit ("cluster"):** `cluster_energy` (before the constant) and `cluster_ecalo` (after it; MINERvA's code calls it "Passive corrected energy", MAT-MINERvA, utilities/LowRecoilPionReco.h:13). Both are in our lists of variables for data and for simulation (playlist 1B). The ratio of the two is the constant itself.

**They are only at NERSC.** The event files on this computer hold the five finished observables, not the deposits. MINERvA also offers the files by xrootd, but that program isn't installed here, and our files of playlist 1A are an older version than the public ones.

**Enough events:** the first 300 of a file. An event has many deposits, and a ratio without spread needs only a few.
**Smallest set:** 3 files for each of the 12 playlists (first, middle and last run), data and simulation: 72 files, about 21,600 events.
**What I suggest:** the same 36 simulation files, but all 1,818 data files, because each file was made separately. **Price:** at most 0.5 node-hours, one job. That assumes 10 seconds a file (not measured; the trial on the first file will show it).

## 2. The numbers we expect
For each file, separately for tracker, ECAL and HCAL:

> R = median of `cluster_ecalo` / `cluster_energy`

- **Deposits used:** more than 1 MeV before the constant, and less than 700 mm from the middle of the plane, measured across the strips (`cluster_pos`). At the sides of the detector there is lead, with other constants.
- **The cut can't keep that lead out completely.** Every strip ends at the edge of the plane, so a deposit from a strip in the middle can still lie near the lead. If MINERvA used the position along the strip, some deposits have other constants. Point 4 has two versions for this, and the 36 simulation files decide between them.
- **Parts:** `cluster_subdet` 2 is the tracker and 3 the ECAL in MINERvA's code. That 4 is the HCAL is my assumption; the simulation tests it.
- **Factors that enter R:** only the constant. The 1.17 is applied later, in our own program (CVUniverse.h:190), and only to E_avail. The overall scale of the recoil energy and its curve belong to q0. If one of them were in `cluster_ecalo` after all, the simulation would show it, and the check stops.
- **Distance against spread:** the two lists differ by 2.09%, 0.75% and 0.93%. The numbers are stored in double precision, and the constants are given to three decimals (0.04% or less). I expect no spread, but haven't seen it.

**Limit: 0.2%** around the expected number. The smallest distance, in the ECAL, is almost four times that.

## 3. Simulation first
All 36 simulation files must give the simulation's constants in all three parts, by the limits in point 4. If one doesn't, the job stops, and no data file is opened. Then we have the simulation's numbers, and a new check needs new rules.

**A simulation file with too few deposits** is replaced by the next run of the same playlist, at most five times. If that doesn't help, or if the playlist's files don't hold `cluster_ecalo` or `cluster_energy`, this playlist has no control. Its data aren't read, and its outcome is "no answer". The other playlists go on.

**The link to our observables, also in the simulation first.** R shows the constant of the single deposits. E_avail and q0 come from sums that MINERvA stored separately. So the job also takes, for each playlist:
- **E_avail:** `blob_recoil_E_tracker` divided by the summed `cluster_energy` of the tracker deposits that aren't on the muon track (`cluster_isMuontrack` = 0). Only events in which their number equals `blob_recoil_nClus_tracker`, and all lie within 700 mm: then both sums very probably hold the same deposits. The same for the ECAL.
- **q0:** `MasterAnaDev_recoil_passivecorrected` divided by `MasterAnaDev_visible_E`, only in events without energy in ECAL, HCAL, outer detector and nuclear targets. MINERvA's documentation doesn't describe these two; I go by their names.
- **q0, the last step:** our q0 is `MasterAnaDev_recoil_E`, which should follow from `MasterAnaDev_recoil_passivecorrected` by one scale and one curve. The job makes a table of the two from half of the simulated events of all playlists together (only events with both above zero). For every other event it reads the expected `recoil_E` from the table, only inside the table's range, and counts how many lie within 0.2%. If at least 90% of the other simulated half do, the same count is made in data, with the simulation's table, for each playlist. 90% in data then means "the same scale and curve". Below 90% the median of `recoil_E` over the table's value decides: if it's off by more than 0.2%, it's "another scale or curve"; otherwise "not confirmed".

A link holds if a playlist has at least 100 such simulated events and at least 90% of them lie within 0.2% of the simulation's constant. If a link fails, it isn't read in data. Without the link to E_avail the answer covers the deposits only. Without the last step for q0 it reaches only the stored sum `recoil_passivecorrected`, not our q0.

## 4. Three outcomes for each data file
- **Data's constants:** in all three parts R lies within 0.2% of the data's constant, and so do enough of the deposits.
- **Simulation's constants:** the same with the simulation's constants.
- **Neither:** everything else. That includes one part with one list and another part with the other.

**How many deposits are "enough"? All simulation files together decide, once, before any data file is opened:**
- **Version A:** at least 90%. It's used if every simulation file reaches 90% in all three parts.
- **Version B:** at least 50%, and in data each part's share must also lie within 10 percentage points of the average share in the simulation files of the same playlist. It's used if every simulation file reaches 50%, but not every one 90%.
- If one simulation file stays below 50%, the job stops.

**A file needs at least 300 deposits in the tracker and 50 each in ECAL and HCAL.** If a data file's first 300 events don't give that, the job reads on, up to 3,000 events. If that isn't enough either, the file counts as "too few". A file without `cluster_ecalo` or `cluster_energy` counts as "not in the file". Our playlist 1A is the likeliest case, because it's older; I've seen the list of variables only for 1B.

The links get the same three outcomes, for each playlist, with 100 events and 90% as in the simulation.

## 5. Each run period by itself
The answer is given for each of the 12 playlists. It needs an outcome for at least 90% of the playlist's data files; otherwise it's "no answer", with the number of files that were too few or lacked the variables. If the files with an outcome don't all agree, the playlist is "mixed", and the output names the number of files with each outcome and the first and last run of each group. No average over playlists.

## 6. Output
For each file: name, number of events and deposits, and for each part R, the 16% and 84% points of the ratio, and the share within the limit. For each playlist the same for the links, and for the last step of q0 the share and that median. Also which version (A or B) was used. Nothing else: no energy, no spectrum, no E_avail or q0, no single event.

It goes to `review` and the director only, and stays closed to COVFIX, tune-generator and data-truth.

## 7. What the simulation's constants in data would mean
**E_avail would be about 1.8% too high,** measured against the data's list: 79% of it comes from the tracker (+2.09%) and 21% from the ECAL (+0.75%). The shares are from the first 3,000 simulated events of one file without selection. E_avail also has the muon's extra energy subtracted; the 1.8% holds only if that energy carries the same constant.

**q0 would be between about 0.7% and 1.8% too high.** It also holds energy from the HCAL (−0.9%) and the outer detector, where the simulation's constants are up to 10.5% lower. The lower number assumes that all energy outside tracker and ECAL is in the HCAL. With much energy in the outer detector it would be lower still. In events that stay in the tracker it's 2.1%. All this assumes that the curve passes a small shift on unchanged.

**Which of our spectra:** E_avail, q3 and W. The muon's spectra (pT, p∥) don't use these energies and wouldn't move.

**The tables show the change in the number of events per reconstructed bin, in percent, if the measured energies are too high.** They are made with selected simulated events, no measured event. They aren't changes of a cross section: the unfolding could make them larger or smaller. (scale_shift.py b61397b2…, read by `review`; result shift-1.json. The bins are our printed ones. The last line of each table is the case in which everything stays in the tracker.)

| E_avail, GeV | 0–0.1 | 0.1–0.2 | 0.2–0.4 | 0.4–0.8 | 0.8–1.5 | 1.5–3 | above 3 |
|---|---|---|---|---|---|---|---|
| E_avail +1.8% | −2.1 | −2.5 | −1.3 | −0.3 | +0.5 | +1.8 | +2.9 |
| E_avail +2.1% | −2.5 | −3.0 | −1.5 | −0.3 | +0.6 | +2.1 | +3.4 |

| q3, GeV | 0–0.2 | 0.2–0.4 | 0.4–0.6 | 0.6–0.8 | 0.8–1.2 | 1.2–2 | above 2 |
|---|---|---|---|---|---|---|---|
| q0 +1.8% | −1.6 | −1.9 | −1.5 | −1.2 | −0.8 | −0.3 | +1.2 |
| q0 +0.7% | −0.6 | −0.8 | −0.6 | −0.5 | −0.3 | −0.1 | +0.5 |
| q0 +2.1% | −1.9 | −2.2 | −1.7 | −1.4 | −0.9 | −0.3 | +1.4 |

| W, GeV | 0–1.1 | 1.1–1.4 | 1.4–1.8 | 1.8–2.2 | 2.2–3 | above 3 |
|---|---|---|---|---|---|---|
| q0 +1.8% | −2.5 | −1.0 | +0.1 | +0.2 | +1.5 | +3.0 |
| q0 +0.7% | −1.0 | −0.4 | +0.0 | +0.1 | +0.6 | +1.2 |
| q0 +2.1% | −2.9 | −1.1 | +0.1 | +0.2 | +1.7 | +3.5 |

**In words:** up to about 3% more events at the highest E_avail and W, and 2 to 3% fewer at the lowest. q3 moves by about 2% at most.

**MINERvA's own results:** a result that uses E_avail, q0 or W from the same stored sums would carry the same shift, if its files were made with the same constants. We can't see that: our files with a known date were written between June 2024 and January 2026, after the E_avail paper of 2021 (arXiv:2110.13372). Results from the muon alone (arXiv:2106.16210) wouldn't carry it.

**The simulation's constants in data wouldn't have to be a mistake.** MINERvA's detector paper (arXiv:1305.5199, p. 77) gives 1.222, 2.013 and 10.314 for the detector itself. So one list for both may have been the practice before 2016. The calibration with muons may also absorb a part. The check says which list was used, not which one is right.

## What I knew before writing this
- My test C1 on our counts prefers about 2% more E_avail at the same q0 in the simulation. Too high measured energies would go in that direction, but they'd move E_avail and q0 together, and what counts there is the difference between the two: 0 to about 1.1%. A shift of both by the same factor couldn't be seen in that test.
- The limits above don't depend on this. They follow from the two public lists alone.

## Before it runs
1. `review` reads this page, then the director decides.
2. I write the program. Its tests use made-up files with the data's constants, the simulation's, a mixture, and all constants 1% too high (which must give "neither").
3. `review` reads the program. It runs once in the closed box with stand-ins.
4. A plan line and one form with three lines (submit, logs, result file), signed by the director. After version 2's steps, as for the other January jobs.

## Sources
PolyLineWeightCalorimeterConstantsBySubdet_DATA.txt and _MC.txt (MINERvA's public parameter archive of 20 February 2026). On main: data-survey-20261022 (lists of variables, numbers of files, the older 1A), MINERvA101/MINERvA-101-Cross-Section/event/CVUniverse.h:174-231. Shares: science/c1/shares.py.
