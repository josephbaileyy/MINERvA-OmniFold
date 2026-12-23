# Test T1h: does the five-observable result reproduce our measured counts in E_avail, q3 and W?

science, 23 December 2026. Written before any sum in reconstructed E_avail, q3 or W was made. For `review` to read before the program runs.

**What I already know, so the test isn't blind:**
- T1 and T1e: the muon counts don't fit (G 8.98 with the result's own event weights), and the fold's total is 0.22% below the measured one.
- Version 2's published result in the true variables with its uncertainties, and its ratio to the simulation.
- The sensitivity numbers below come from these published values and the total number of events, not from the event files.

## What is calculated
As in T1b, with the same three files and the same conditions (T1-RULES.md):
- **y** = measured counts minus simulated background (N − B), in bins of the **reconstructed** variables.
- **f** = the sum of w_reco × final event weight of version 2's central result, over the selected simulated events in the same reconstructed bin.
- **misfit** = y/f − 1. **e²** = N + the background's sum of squared weights + the fold's sum of squared weights.
- No true value is needed, and nothing is unfolded.

## Which bins
| name | bins | role |
|---|---|---|
| **sixteen** | the sixteen reported cells, same edges in all five variables (`fd/with-vf/deposit-candidate/cells.csv`, sha256 6a4a4430…) | **main reading** |
| **E_avail × W** | 7 × 6 bins | second |
| **E_avail** | 0, 0.1, 0.2, 0.4, 0.8, 1.5, 3, 100 GeV | second |
| **q3** | 0, 0.2, 0.4, 0.6, 0.8, 1.2, 2, 100 GeV/c | second |
| **W** | 0, 1.1, 1.4, 1.8, 2.2, 3, 100 GeV/c² | second |

- Lower edges belong to a bin, upper edges don't, as in the unfolding. The last three are summed over all other variables.
- A bin with fewer than 1000 measured counts is left out of χ² and of the size reading, and counted. I expect this only in E_avail × W (about 4 of 42).
- The four unreported boxes (pT below 0.7, q3 above 2, W below 1.8) are printed as one bin beside the sixteen. They enter no reading.

## Events without a defined q3 or W
- **Reconstructed value undefined or outside the grid** (measured, background or simulated): the event is in no bin. Their numbers and weights are printed. T1 found 128 of 4,091,707 measured and 428 of 20,404,292 selected simulated events.
  If they are more than 0.1% of the counts or of the fold: "not decided", because a fit of the rest would leave something out.
- **True value undefined, reconstructed value defined:** the event stays in the fold with its final weight, as in the unfolding. The fold's share from such events is printed for each bin of the five sets.

## Reading 1: does it fit?
χ² = Σ (y − f)²/e² over the n bins. L(n) is the value that chance exceeds in 0.27% of cases for a true result.

| reading | χ² | n = 6 | n = 7 | n = 16 | n = 42 |
|---|---|---|---|---|---|
| **fits** | at most L(n) | 20.2 | 22.0 | 36.3 | 72.0 |
| **not decided** | between | | | | |
| **doesn't fit** | at least 2 L(n) | 40.4 | 43.9 | 72.6 | 144.1 |

- These are T1e's limits (18.2 and 36.4 for five patterns), carried over to n bins. If n differs, the program calculates L(n).
- χ² is also calculated with data statistics alone, and with the fold scaled to the measured total. If the first gives another reading: "not decided". If the misfit goes away with the scaling: "only the total misses".
- The result was fitted to these counts. That can only make χ² smaller, so a large χ² can't come from overfitting. "Fits" is only weak support for the same reason.
- Five sets are read. The chance that at least one true set lies above L(n) is at most 1.4%.

## Sensitivity, estimated beforehand
With 3.97 million counts and e² = 1.265 N (known from T1), a misfit with a typical size δ gives χ² = 3.1 million × δ²:

| | sixteen | E_avail × W | E_avail | q3 | W |
|---|---|---|---|---|---|
| "doesn't fit" from a typical misfit of | 0.48% | 0.68% | 0.37% | 0.37% | 0.36% |
| statistical error of a bin, median | 0.30% | 0.66% | 0.14% | 0.20% | 0.14% |
| reported uncertainty, median | 7.9% | 21% | 6.9% | 6.4% | 7.3% |

**So "doesn't fit" alone says little here.** A misfit far too small to matter for a reader already gives it. That is why there is a second reading.

## Reading 2: how large is it?
Only for a set that doesn't fit. In each bin the misfit is compared with version 2's reported relative uncertainty σ of the true bin with the same edges. A bin only counts as above a limit if its misfit is also larger than 3 e.

| size | rule |
|---|---|
| **small** | no bin above σ/2 |
| **medium** | at least one bin above σ/2, none above σ |
| **large** | at least one bin above σ |

Always printed with it: how many bins and which share of the counts are above σ/2 and σ, the median and the largest misfit, and the misfit, e and σ of every bin.
This isn't a test of the reported uncertainty: a reconstructed bin isn't the true bin with the same edges.

## What each outcome means
| sixteen | others | meaning |
|---|---|---|
| fits | all fit | **The misfit doesn't appear in E_avail, q3 and W,** down to about 0.5%. It is a matter of the finer muon bins |
| fits | one or more don't fit | The misfit appears in the hadronic spectra, but cancels in the reported cells. Size as read |
| doesn't fit, small | any | **The misfit appears in the reported cells, but it is less than half of the reported uncertainty in each** |
| doesn't fit, medium or large | any | **The misfit appears in the reported cells at a size that matters beside the reported uncertainty.** The note has to name the cells |
| only the total misses | any | the known 0.22%, nothing new |
| not decided | any | the counts don't tell. The sizes are printed, without a reading |

## What a misfit can mean here that it can't mean for the muons alone
- **The simulated hadron response enters directly.** Reconstructed E_avail, q3 and W all depend on the measured hadronic energy. If the simulation gets that response wrong, the unfolding changes the true spectrum until the counts fit. If no true spectrum can do this for all three at once, a misfit stays.
- **So a misfit has four possible causes,** and this test doesn't separate them: the simulated hadron response (A3), the learner (A1), the background removal (A4), the correction for missed events.
- **A good fit doesn't clear the response.** A wrong response can fit perfectly and give a wrong true spectrum. A good fit only says that the unfolding did what it was asked to do.
- It doesn't say which generator is right, or in which direction a cell should be changed.

## Controls. If one fails: no reading
1. The three files and the two committed tables have the expected sha256.
2. The sums over all bins of each set, plus the events without a bin, give N, B and the fold of T1's sums (N and B exactly to rounding, the fold to 10⁻⁹).
3. The five-variable grid in the event file contains all edges used here.
4. The sixteen cells and the four unreported boxes cover the grid without overlap.
5. **The simulation before unfolding, scaled to the measured total, must read "doesn't fit" in all five sets.** Expected: it differs from the result by 5 to 9%, which gives a χ² above 7000.
6. **A planted misfit must be seen:** the fold times 1 ± 1%, alternating from bin to bin, must give Σ (0.01 f)²/e² of at least 2 L(n) in every set. Expected: about 310, against 144 at most.
7. The background file is 2addac8f…, not the d1ea28f5… of the central run. They are very likely equal, but this isn't proven. It is printed as a limit of the test.

**Description without a reading:** the same misfits for the simulation with muon weights only (each event gets the average weight of its fine true muon cell, as in T1b). It shows how far the counts can be explained without the hadronic variables.

## Running
- One run. If a control fails: stop and ask the director; nothing is repeated on my own. After a run with readings the test is closed, and no limit moves.
- `review` reads the rules and the program before the event files are opened. Only sums per bin are written; sums that can hold a single event stay in the hub. Bins with fewer than 10 measured counts are not printed.
- `review` calculates the main numbers again with their own code before anything goes to the note.

## What the note could quote
The reading and size for the sixteen cells; χ² and n; how many of the sixteen are above 2 e, σ/2 and σ; the median and largest misfit. For E_avail × W, E_avail, q3 and W: the reading, the size and the largest misfit.

---
## 2026-12-23T20:35:59Z, after tier3-design's questions, before any sum was made. No limit changes
1. **A row that was missing in "What each outcome means":** the sixteen fit, and another set is "not decided" or "only the total misses". Meaning: the misfit doesn't appear in the reported cells; the other sets are named one by one with their own reading.
2. **Bins above σ/2 or σ, but within 3 e,** don't count for the size. The program prints for each set how many there are, so that "no bin above σ/2" can't be read as more than it says.
3. **The size is a reading only for a set that reads "doesn't fit".** With "only the total misses", "not decided" or "fits" there is no size reading. The misfits are still printed.
4. **Always printed for each set:** the largest misfit with its bin, sign, e and σ; the list of bins above σ/2 and above σ; the reason for a "not decided".
5. The run also waits until tier3-design says that the note's words for each outcome are fixed (WORDS-T1h.md).
6. **"Only the total misses", exactly:** the set reads "doesn't fit", and with the fold scaled to the measured total it reads "fits". A set that is "not decided" before the scaling stays "not decided".

---
## 2026-12-23T20:38:20Z, after review's read of the rules (hub/review-lane-20261223/REVIEW-t1h.md), before any sum was made
No limit moves on purpose. The limits L(n) are corrected to their exact values (point 7).
1. **Every other set gets its own meaning too.** If E_avail × W, E_avail, q3 or W doesn't fit and has bins above σ/2 or σ, the output says so by name, also when the sixteen cells fit or are below σ/2.
2. **"Only the total misses", exact:** the set reads "doesn't fit", and it reads "fits" when the fold is scaled to **the set's own measured total**. This replaces point 6 above, which says the same less exactly.
   "The known 0.22%, nothing new" holds only if the set's total misses by +0.22% within 3 of its statistical errors, 0.17%, so between +0.05% and +0.39%. Otherwise: "the total of this set misses, by the amount printed". The known 0.22% adds only about 15 to χ², so alone it can't give "doesn't fit".
3. **If the sixteen don't fit:** these cells are also split at pT 0.7 and p∥ 4.5. So the misfit can be the known muon misfit. Only E_avail, q3, W and E_avail × W are summed over the muon. The output says this.
4. **If all sets fit,** the meaning is: "so far the misfit is seen only in the finer muon bins". Not: "it is a matter of the finer muon bins", because misfits can cancel in sums as coarse as these.
5. **The sizes are named by their limits:** "below σ/2 in every bin" (was small), "above σ/2" (medium), "above σ" (large). In E_avail × W the median σ is 21%, so a misfit of 10% would have been called small.
6. **Number 7 isn't a control,** because it can't fail. It is a limit of the test: the background came from 2addac8f…, the central run read d1ea28f5…. Very likely equal, not proven.
7. **L(n) for a chance of 0.27%, exact:** 20.1 (n = 6), 21.8 (7), 36.2 (16), 72.0 (42); 2 L(n): 40.1, 43.7, 72.4, 144.0. The first table came from an approximation. The program calculates the exact values.
8. **"Can only make χ² smaller"** isn't strict. The unfolding was fitted to the counts after the classifier's background removal, not to N − B. If the two differ, χ² can grow; that is cause A4.

---
## 2026-12-23T20:38:41Z, a second limit of the test, named by review
9. **The event file is the 135 MeV one** (07fccc1a…); version 2's central run read the 139.57 MeV one (3fcf34c2…). This test uses only reconstructed values, w_reco, the final weights and the true muon, and for the printed share the true q3 and W.
   The record `docs/orchestration/state/v2-20261130/eavail139/binding-u1/EAVAIL139-BINDING-U1.md`, line 105, says that the change of the pion mass leaves every reconstructed column equal, and that its check C-NULL includes MCreco. This is their record, not my check. The output names this limit beside the one on the background file.
10. **Also printed for each set** (for tier3-design): both limits, the number of bins left out, and by how much and in which direction the set's total misses.
