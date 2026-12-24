# DECLARATION (draft 5): how much bias and noise does a fit without a pull toward the simulation have?

**By** bias-plan, 24 December 2026, with tier3-design's changes of the same day. For the director. **This text authorizes nothing.** Simulated data only.
**It decides nothing** (tier3-design, 24 December): no bar, ranking or choice of the final estimator changes because of it.
`P` = `docs/orchestration/state/measurement-paper/5d-community-20261024`. **[M]** = measured, **[E]** = my estimate.

## 1. The question

Our loop stops after five iterations, so its result stays close to the starting simulation. A direct likelihood fit to the counts has no such pull. How large are its bias and its noise in the sixteen cells, at the size of our data?

## 2. What we already have

**The binned method approaches this fit** when it runs long enough: it keeps the background in its prediction, and each iteration raises the likelihood of the counts. The FD-PRR study ran it to 200 iterations at 135 MeV without noise, on the **wide** grid (two bins per observable, 29 filled cells) [M: `P/fd/receipts-prr/read/cluster/readout.json`, `9238f22b…`].

| rms bias in the sixteen cells | 2 iterations | 5 | 20 | 50 | 200 | our loop today |
|---|---|---|---|---|---|---|
| GiBUU | 6.1% | 8.6% | 14.4% | 17.5% | **22.3%** | 7.2% |
| tilt | 5.2% | 5.4% | 8.3% | 9.9% | **11.3%** | 6.0% |
| NuWro | 4.5% | 4.5% | 13.0% | 19.6% | **24.2%** | 5.0% |
| ten used truths, pooled | 3.5% | 4.9% | 9.8% | 13.3% | **16.0%** | 4.1% |

- **On the wide grid it gets worse up to 200 iterations,** and it is still rising there. The noise from the data alone is small, 0.2 to 3.4% per cell [M, same file, `R-ID`]. The likely cause: the detector's response inside a wide cell comes from the simulation and depends on the shape inside that cell [E].
- **On finer grids it isn't known for the sixteen cells.** An earlier study (D-ID, `docs/orchestration/state/next-preparation-20261009/d-id/REPORT.md`, section 9.3) had finer grids, but no background, and it reports 109 smaller cells. On its grid T2, the median residual changed like this from 5 to 100,000 iterations [M]:

| GiBUU | W1 | W3 | tilt |
|---|---|---|---|
| 8.3 → 0.8% | 5.4 → 2.8% | 4.9 → 8.9% | 5.3 → 6.7% |

## 3. What would run

| | |
|---|---|
| **grids of true values** | the wide grid; the **middle** grid (below); D-ID's **T2** (1,383 filled cells). All three have the sixteen cells' own edges, so the simulation's shape never has to divide a bin between two of them |
| **measured bins** | the full five-observable grid, as in FD-PRR |
| **truths** | the ten used truths of FD-PRR and the starting simulation, split 991000, 135 MeV |
| **the fit** | the committed update (`did.ibu`, background in the prediction) to 100,000 iterations, printed at 5, 20, 200, 2,000, 50,000 and 100,000. No smoothing |
| **events** | **same events:** one half of the simulation on both sides. **Two halves:** the other half as fake data, as our loop was run |
| **result** | the fitted cells, summed to the sixteen by the committed rows |
| **noise from the data alone** | the Fisher width of each of the sixteen cells at the exposure of our data, background included (`prr_ibu.r_id`); only printed |
| **full noise** | only for a grid that passes on bias: 100 noisy fits each at GiBUU and the tilt. Each one resamples the data, the simulation and the background sample, as our loop's own noise does (`s5n_pseudo.bootstrap_replica`), and makes the response again |

**The middle grid** splits each wide bin once, at D-ID's T1 edges; at most 768 cells:
p_T 0, 0.55, 0.7, 0.85, 4.5 | p_∥ 1.5, 3.5, 4.5, 6, 60 | E_avail 0, 0.4, 0.8, 1.5, 100 | q3 0, 1.2, 2, 100 | W 0, 1.4, 1.8, 2.2, 100 (GeV).

**Why 135 MeV and these truths:** the numbers of our loop, of larger trees and of the wide grid already exist there. So nothing waits for step 1, and no new truth is used up.

**Why two versions of the events:** with the same events, all of the bias comes from the shape inside the cells, apart from directions that the counts don't constrain. With two halves, the chance difference between them is added, and a long fit blows it up. That part is noise, not bias. For our loop it is small: 0.10% at the starting simulation, with two halves [M].

## 4. What is printed, fixed now

1. For each grid and truth: the rms bias in the sixteen cells with the same events, beside our loop and larger trees.
2. For each grid: the Fisher width of each of the sixteen cells. It isn't used in the rule: it ignores that a cell can't go below zero, and it holds only the data's noise.
3. On a line of its own, for each grid and truth: what two halves add to the bias. It stays out of the rule below, because the real response would use all of the simulation, not half.
4. **One sentence, by this rule. Only the last iteration counts.**
   - **First round, bias alone.** A grid passes if its pooled bias over the ten truths, with the same events, is at least 25% below our loop's. A grid that fails is out and gets no noisy fits.
   - **Second round, the noisy fits,** for each grid that passed. The shift of their mean is added to the bias at GiBUU and the tilt, cell by cell and with its sign. The grid passes if
     - the bias pooled over these two truths is still at least 25% below our loop's at the same two, and
     - the total uncertainty, with the fits' spread in place of our loop's whole statistical part, is at most 5% larger in any cell and 2% in the median cell, at both truths.
   - **No grid passes both:** "At the ten truths we tried, no binned fit on our three grids does better at our exposure." The report adds which round stopped each grid.
   - **A grid passes both:** "At the ten truths we tried, a binned fit without a pull toward the simulation does better at our exposure, on the grid …; its noise was tested at GiBUU and the tilt." Wherever this sentence is used, the next one follows directly: "Nine of these ten truths favour fine grids, because the shape inside the finest bins stays the simulation's; on real data it would probably do worse."

**Limits that go with either sentence**
- **Nine of the ten truths favour fine grids.** Their weights are constant inside each bin of the finest grid, so the shape inside such a bin stays the simulation's. Only the tilt changes smoothly inside the bins, in q3. I checked this in the code that makes the weights. On real data a fine grid would probably do worse than here.
- **A "no" doesn't prove that the detector lacks the information.** Our loop also uses the exact values, not only bins, and other grids are possible.
- **A "yes" doesn't make the fit a candidate.**

## 5. Controls

- The wide grid with two halves gives FD-PRR's numbers again at 5 and 200 iterations (relative difference at most 1e-10).
- Noisy fits: with every resampling factor set to one, the noisy fit equals the fit without noise.
- At the starting simulation, the fit with the same events returns the truth to 1e-6.
- **The fit is at its end:** between 50,000 and 100,000 iterations, no sixteen-cell sum changes by more than a tenth of its width. If one does, the grid is printed as "not at its end" and can't pass. If no other grid passes, the first sentence then names it as undecided.
- A cell without any detected events is named, with the share of each sixteen-cell sum that comes from it.

## 6. Cost and order

- **Without noisy fits: about 0.3 node-hours [E], limit 0.5** (the director, 24 December)**.** FD-PRR's binned part took 0.15 for 20 experiments [M], probably most of it for reading and building the fake data [E]. The long fits are cheap: all of D-ID took 0.8 core-hours [M].
- **The noisy fits, only for a grid that passes on bias: about 0.7 node-hours per grid [E],** so at most about 2.1 for all three, on a line of their own. Each of the 200 fits per grid needs a new response and a long fit. The first round's times give the real price before that form is written.
- **Before the price is firm:** whether FD-PRR's inputs are still at NERSC. If they have to be made again, the price changes and I say so.
- New code in one file, read by review. Then a plan line, the director's GO and cov2d's window.
- Step 1 doesn't depend on it, in either direction. It may run and be read before step 1.
