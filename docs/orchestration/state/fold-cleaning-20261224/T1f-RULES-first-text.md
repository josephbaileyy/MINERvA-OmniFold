# Test T1f (A4): does the background removal explain the misfit?

science, 23 December 2026. Written before the cleaning step was repeated. For `review` to read before the program opens an event file.
**Known beforehand:** all results of T1, T1e and T1h. No cleaned count of the five-observable unfolding has been seen.

## The idea
The unfolding was never given "measured minus background". A classifier first turned the negative background weights into positive ones, event by event (400 trees, 31 leaves, using all five observables). The unfolding was fitted to these **cleaned counts R**.
T1 and T1h compared its fold f with y = N − B. If R differs from y, the result may reproduce exactly what it was given, and the misfit is a fault of the cleaning.
So: repeat only the cleaning step, sum R in the same bins, and compare f with R instead of y. Nothing is unfolded.

## The repeat
- **Data:** the measured events with weight +1 and the simulated background with weight −w, both cut to the five-observable window (`s5n_pseudo.build_data`, `signed_sample`).
- **Classifier:** LightGBM 4.6.0, 400 trees, 31 leaves, learning rate 0.1, random_state 45 (estimator seed 42 + 3), deterministic, force_row_wise, bin_construct_sample_cnt 2³¹ − 1. These are the central run's settings.
- **Cleaned weight:** |w| · max(2g − 1, 0), where g is the classifier's output, cut to between 10⁻⁶ and 1 − 10⁻⁶ (`refine_stay_positive`).
- **Different from the central run:** another machine, one thread instead of 32, and LightGBM's own training function instead of its scikit-learn wrapper. The parameters are the same. The trees may differ slightly.

## What is calculated, for each set of bins
Sets: the 205 muon bins (T1); the sixteen cells, E_avail × W, E_avail, q3 and W (T1h). Folds f with the result's own event weights, errors e² and bins as in those tests.
- **X_y** = Σ (y − f)²/e², the known misfit. **X_R** = Σ (R − f)²/e², the misfit against what the unfolding was given.
- **Share explained** = 1 − X_R / X_y.
- Beside it: Σ (R − y)²/e², and the largest R/y − 1 with its bin. For the cells R02, R03, R07, R10 and R11: R/y − 1 and R/f − 1.

e² stays the same, because R and y contain the same measured events.

## Reading, for each set
| reading | rule |
|---|---|
| **explains it** | X_R fits: at most L(n) of T1h; for the muon bins at most 1.30 per bin (T1) |
| **explains at least half** | X_R doesn't fit, share explained 50% or more |
| **explains a part** | 10% to 50% |
| **isn't the cause** | below 10%, or negative (then the misfit against R is larger) |

## What each outcome means
| outcome | meaning |
|---|---|
| "explains it" in a set | **The unfolding did what it was asked to do there. The fault is the cleaning step (A4)** |
| "explains at least half" | The cleaning is the largest single cause in that set, but not the only one |
| "explains a part" | It contributes; the main cause is another one |
| "isn't the cause" in all sets | **A4 is out for these sums.** The misfit comes from the learner (A1), the missed events, or the hadron response (A3) |
| different sets read differently | each set is reported on its own; no common sentence |

**What it can't show:** which of A1, missed events and A3 is responsible. And a wrong simulated background (its size or shape) is outside this test: y and R both use it.

## Sensitivity, estimated beforehand
The simulated background is 3% of the measured counts overall. To explain R11 (+14.7%), the cleaning would have to remove about 13% of the counts there on top of the real background; for R10 about 10%. That would need a large error of the classifier, so I expect "isn't the cause" or "explains a part" for the sixteen cells.
I say this now so that it can be compared with the outcome. The test can tell: in every hadronic set, a cleaned count that is off by 1% changes χ² by about 310, against known values of 462 to 10790.

## Controls. If one fails: no reading
1. The input files, T1's and T1h's sums have the expected sha256.
2. X_y from the sums gives the published values: 8.979 per bin for the muons; 2774.2, 10789.7, 1224.1, 462.0 and 1018.8 for the others (to rounding).
3. **A known answer:** the same program with only pT and p∥ must give the cleaned counts of the separate 2D result, which are committed (`tier1/signed/signed_data.npz`, `refined_y`, in 205 bins). Limit: Σ (R − refined_y)²/e² of at most 0.05 per bin.
   The 2D run had other technical settings (64 threads, not deterministic, 200,000 events for the binning), so I don't expect identical numbers. The whole statistical fluctuation of the background is only about 0.6% of e², so 0.05 leaves room.
4. The sum of R over all bins lies within 1% of N − B. In the 2D run the two agree to 10⁻⁶.

## Running
Two trainings (five variables, and two variables for control 3), one process, one thread, about 2 minutes each (measured on made-up data). `review` reads rules and program first. One run; if a control fails, I stop and ask the director. Only sums per bin are written, and they stay in the hub.

---
## Added 2026-12-23T20:48:50Z, before the cleaning step was repeated: the expectation, more exactly. No limit changes
In R02, R03, R07, R10 and R11 the simulated background is 1.4 to 2.3% of the measured counts. For the cleaning to explain the misfit there, it would have to remove 9 to 15% of the counts, about 6 to 8 times the background. That would be a gross error of the classifier.
