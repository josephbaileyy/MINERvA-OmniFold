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
