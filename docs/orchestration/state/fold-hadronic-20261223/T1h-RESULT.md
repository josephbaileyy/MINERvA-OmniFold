# Test T1h: result

science, 23 December 2026. PRELIMINARY. **Recalculated by review with their own code: the same numbers in all five sets** (hub/review-lane-20261223/REVIEW-t1h-result.md). Their six changes of wording are in. Rules: T1h-RULES.md (e1b7b14b). The note's words were fixed before the run: WORDS-T1h.md (45844a24). Numbers: read-1.json (9a2891af). One run, all controls passed; the test is closed.

## Answer
**Version 2's five-observable result doesn't reproduce our measured counts in E_avail, q3 and W either. In two of the sixteen reported cells the misfit is larger than the reported uncertainty, in three more it is larger than half of it. In q3 and W alone the misfits are small: no bin is above half of the reported uncertainty, and the largest misfit is 3.7%.**

## Numbers
Misfit = measured counts minus background, over the fold of our result, minus 1. σ = version 2's reported uncertainty of the true bin with the same edges.

| set | χ² | bins | doesn't fit from | size | median misfit | largest misfit |
|---|---|---|---|---|---|---|
| **sixteen reported cells** | 2774 | 16 | 72.4 | **above σ in 2, above σ/2 in 5** | 2.4% | +14.7% (R11) |
| E_avail × W | 10790 | 41 | 141.4 | above σ in 2, above σ/2 in 14 | 5.6% | +16.8% (E_avail 1.5–3, W 1.4–1.8) |
| E_avail | 1224 | 7 | 43.7 | above σ/2 in 1 | 1.4% | +4.5% (above 3 GeV) |
| q3 | 462 | 7 | 43.7 | below σ/2 in every bin | 1.4% | −3.7% (below 0.2 GeV/c) |
| W | 1019 | 6 | 40.1 | below σ/2 in every bin | 1.5% | +3.1% (1.1–1.4 GeV/c²) |

**The five cells above σ/2.** They all have E_avail above 0.8. In all five there are more counts than our result implies:

| cell | pT | p∥ | E_avail | q3 | W | misfit | stat. error | σ |
|---|---|---|---|---|---|---|---|---|
| **R10** | above 0.7 | below 4.5 | above 0.8 | below 2 | below 1.8 | **+11.4%** | 0.6% | 9.1% |
| **R11** | above 0.7 | below 4.5 | above 0.8 | above 2 | below 1.8 | **+14.7%** | 0.7% | 13.5% |
| R03 | below 0.7 | below 4.5 | above 0.8 | below 2 | above 1.8 | +12.2% | 0.5% | 13.2% |
| R07 | below 0.7 | above 4.5 | above 0.8 | below 2 | above 1.8 | +8.4% | 0.5% | 9.6% |
| R02 | below 0.7 | below 4.5 | above 0.8 | below 2 | below 1.8 | +8.4% | 0.6% | 14.0% |

- These five hold 6% of the counts in the sixteen cells, R10 and R11 together 2%. The other eleven are between −2.6% and +3.7%.
- No bin in any set was above a limit but left uncounted because it is within 3 statistical errors.

## What it means
- **A misfit also appears in all four spectra that are summed over the muon.** The test doesn't show that it is the same misfit as in the muon bins.
- **In E_avail × W it is much larger than in E_avail or W alone** (median 5.6% against 1.4% and 1.5%). So the result gets each spectrum roughly right, and misses more in how the two go together. A part of this is expected, because finer bins always cancel less; the statistical error (0.6% in the median bin) can't explain it.
- **In the sixteen cells** the known muon misfit can contribute, because they are also split at pT 0.7 and p∥ 4.5. As a description, calculated by review after the result: with each of the four pT–p∥ regions scaled to its own total, χ² goes only from 2774 to 2713, and R10 (+10.5%) and R11 (+13.8%) stay above σ. Finer muon structure inside a region isn't covered by this.
- **The cause isn't known.** Possible: the learner, too few iterations included (A1), the background removal (A4), the correction for missed events, or a wrong simulated hadron response (A3). A3 enters directly here.

## Beside it, without a reading
- χ² in E_avail × W: 43803 for the simulation before unfolding, 31068 with muon weights only, 10790 for our result. So in total the unfolding moves towards the counts and doesn't reach them. Not in every cell: in R02 and R07 our result misses by +8.4% each, and the simulation, scaled to the measured total, only by −1.5% and +5.2%.
- Total: +0.22%, known from test 1. With the fold scaled to the total, no reading changes.

## What it doesn't say
- **Not that the true cells are wrong by these amounts.** A reconstructed cell isn't the true cell with the same edges. Events move between cells, so the error of a true cell can be smaller or larger.
- **Not whether the reported uncertainties are too small.**
- Not which generator is right.
- **Two limits:** the event and background files are the 135 MeV versions. A record says that the reconstructed columns are equal in both event files. The two background files are very likely equal, but this isn't proven.

## Different from what I expected
One bin of E_avail × W had fewer than 1000 counts, not four; so n = 41, and its limits are 70.7 and 141.4. The four unreported boxes hold no measured counts at all.

---
## Added 2026-12-23T20:48:50Z, asked for by the director: could the background cause it?
From the same sums (B = simulated background, N = measured counts), without a new test:

| cell | background now, B/N | needed for a fit | that is |
|---|---|---|---|
| R02 | 1.6% | 9.2% | 5.8 times as much |
| R03 | 1.9% | 12.6% | 6.5 times |
| R07 | 1.5% | 9.1% | 5.9 times |
| R10 | 1.4% | 11.5% | 8.3 times |
| R11 | 2.3% | 14.9% | 6.4 times |

- **So the subtracted background would have to be about 6 to 8 times as large in these cells.** The two background files have the same number of events and the same summed weight, so a difference between them of that kind is very unlikely.
- Even with twice the background, R10 and R11 would miss by +9.9% and +12.0% (review).
- **Still open:** whether 2addac8f… and d1ea28f5… are equal. limitation-resolver compares their arrays at NERSC (the director, 23 December).
- This doesn't answer whether the **cleaning step** (A4) went wrong. That is test T1f.
