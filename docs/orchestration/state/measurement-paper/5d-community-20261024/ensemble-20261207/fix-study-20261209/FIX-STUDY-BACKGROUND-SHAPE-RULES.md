# When the real background has another shape than the subtracted one: rules for one test

**By:** the tier3-design lane, 24 December 2026, on the director's order, from a proposal by bias-plan (`326d1d71…`). **Status: DRAFT until the director binds it.**
**To be bound before** anyone opens the report with C1's G3 and G4. I know no result of C1 beyond G0 to G2.
**It permits no run.** Simulation only.

## 1. The question
In every test so far, the background in the fake data and the subtracted one came from the same simulation. If the real background differs, part of the error can't be avoided: no method can know the difference. **This test measures only what the method adds to that.**

## 2. The two changes
Only the background in the fake data changes. Each of its events gets the factor k, from its measured values. The subtracted background stays as it is.

| shape | k | why there |
|---|---|---|
| **smooth, less** | 1 − 0.3 · min(E_avail, 3 GeV) / 3 GeV | the background's share grows with E_avail, from 1.3% to 14% above 3 GeV |
| **sharp, more** | 1.3 for W ≥ 2.5 GeV, otherwise 1 | the share is 12% above W = 3 GeV. The step lies inside a bin of ours, because a real one wouldn't follow our edges |

- **Each shape has one sign,** so that both too much and too little subtraction are tested. The total isn't kept: the opposite change would sit where the background is about 1%, and do almost nothing.
- **Why 30%:** version 2's own variations change the background's total by 12% (added in squares: neutrino flux 10.5%, everything else 5.9%). 30% is 2.5 times that: a strong change that is still conceivable. It isn't a measured difference, and the uncertainty in a single region can be larger than that of the total.

## 3. The runs
139.57 MeV inputs, the starting simulation as the truth, no noise. **Methods:** today's, and the final estimator in the form that production would run.

**The halves,** as in `s5n_pseudo.build_pseudo`: one half of the signal simulation is unfolded, the other plays the signal in the fake data. One half of the background simulation goes into the fake data, the other is subtracted. So no event is on both sides.

Per method and split:

| run | fake data | subtracted |
|---|---|---|
| **S** | signal alone | nothing |
| **N** | signal + unchanged background | background |
| **C**, one per shape | signal + changed background | background |
| **P**, one per shape | signal + the difference, \|k − 1\| times the fake data's half of the background | nothing |

- **The perfect result** Q is what is left if the subtraction makes no error: Q = P for the sharp shape, and Q = 2S − P for the smooth one. There the difference is negative; the run adds it and the formula mirrors it, so no event needs a negative weight. This is exact if the unfolding is linear, and otherwise wrong by about δ², with δ = ln P − ln S.
- **The added error** in a bin: **a = [(ln C − ln N) − (ln Q − ln S)] / σ.** The first bracket is what the changed background does to the result, the second is the part that no method can avoid. The ordinary error of the subtraction, ln N − ln S, is there without any change of shape. It cancels here and has its own tests (G4).
- **Bins and σ** as in amendment 1, section 4: science's 350 bins (`102fd6cc…`).
- **R:** the same without σ, in percent, over the sixteen cells. R² is the mean over the cells of (mean over the splits)² − (its standard error)², and 0 if that is negative. So scatter alone doesn't make R large.
- **Splits:** seeds 996001 to 996005 first, 996006 to 996010 only for a confirmation.
- **C1's bin edges** by its own rule, one set per distinct input.

**Controls** (each stops the program): with k = 1, C is N bit for bit; the changed background's sum equals an independent calculation; the subtracted background is bit for bit the same in C and N; no background event is in both halves; S and P run without subtraction; C1's witnesses hold on every fit.

## 4. The limits
**For each method and shape:** |mean of a| ≤ 0.3 in every bin, and R ≤ 0.5%. Both are limits that we use already.

1. **Five splits.** If no limit is exceeded, the method is **within**.
2. **If one is exceeded** by either method, both methods run the five fresh splits at that shape. A method is **over** only where it exceeded the limit itself in the first five, and
   - *for R:* its R is above 0.5% in the fresh five too;
   - *for a bin:* in the same bin, the fresh five also give |mean of a| > 0.3 with the same sign, **and** the mean of all ten is at least 5 of its standard errors from zero.

   Otherwise it is **within**, and the numbers are printed.

**Bins that aren't judged** (all splits that were run count; the bins are listed):
- the scatter of a between the splits is above 0.3;
- S, N, C, P or Q is zero or negative in a split;
- for the smooth shape only: δ² / σ is above 0.1.

If there are more than 100 of them at a shape, no bin is judged there for that method. R alone decides, and the report says so.

**A cell of the sixteen that is zero or negative** in a split: R counts as above its limit for these five splits.

**Invalid:** a control fails, a run is missing, or an unfolded cross section is infinite or not a number. Then nothing is read for that method. The cause is written down, and its runs are made again once.

**Chance,** from my simulation with normally distributed scatter; `review` has made its own:
- *Single bins:* a method without any added error reads "over" in at most 3 of 100 cases, and in fewer than 1 of 100 if the scatter is at most 0.25σ. A true added error of 0.5σ is found in about 90% of cases at a scatter of 0.2σ, and in about 65% at 0.25σ (`review`). Above about 0.28σ in all bins, no bin is judged.
- *R:* fewer than 2 of 100 if the cells scatter independently by at most 1.5%. If they move together, 4 of 100 at a scatter of 1% and 11 of 100 at 1.5% (`review`).
- *What we expect:* a small scatter. Near the starting simulation, rounding moves today's results by about a twentieth of what it does on data (KNOWN_ISSUES 80), and the chance difference between the two halves of the background is the same in C and N.

## 5. What follows

| final estimator | consequence |
|---|---|
| **within** | it goes on. That it is within the limits doesn't count as a gain |
| **over,** but wherever it is over, its error is at most 1.5 times today's | a problem that both methods share. The test decides nothing between them. The final estimator goes on, and its size becomes a stated limit |
| **over,** and somewhere its error is more than 1.5 times today's | **it stops,** as after a failed rounding test (amendment 1, section 3): no production with it. The next candidate may continue, and otherwise today's method stays |
| **invalid twice** | as in the row above |

- **How the two are compared:** in the same bin, by |mean of a|, or by R at the same shape; each over all ten splits. Today's value counts whether or not that bin is judged for today's method, so more scatter is neither an advantage nor a reason to stop the other. The sign doesn't matter. If today's value can't be calculated because one of its results there is zero or negative, it counts as larger.
- **Why 1.5:** below that, stopping one of the two wouldn't solve the problem. Above it, the final estimator makes it clearly worse. The number is a choice, made before any result.
- **If today's method is over,** the size is stated wherever its results are used. Version 2 isn't changed and doesn't wait.
- **If today's method is invalid twice,** its error counts as zero in this table, and the report says that it wasn't measured.
- **Nothing is tuned on this test,** and no limit moves.
- **Printed without a rule:** the unavoidable part (ln Q − ln S), and the ordinary error of the subtraction (ln N − ln S), in every bin.

## 6. When
- **Run:** after amendment 1's closure check has been read, on the form that stays. Today's runs may be made earlier, but stay closed.
- **Read:** once, both methods together, after the rounding test and G5, and before Joseph chooses.
- **If the main loop changes,** the combination is the final estimator and gets its own runs; today's are used again. If no candidate is left, only today's method is run and read.

## 7. What it can't show
- Whether the simulated background is right, or how far it is off.
- How large the unavoidable part really is. Version 2's variations change the subtracted background too, so its uncertainties already hold some of it.
- Other shapes, larger changes, or a true signal that isn't the starting simulation.

## 8. Price [estimate]

| | unfoldings | node-hours |
|---|---:|---:|
| five splits, two methods, six runs each | 60 | 1.6 to 1.7 |
| confirmation, one shape / both | 40 / 60 | 1.3 / 1.7 |
| **at most** | **120** | **3.4** |

Eight at once on a CPU node: 764 to 854 s for C1 (measured on a GPU node), 657 s for today's method. The sets of bin edges and a repeat aren't included. The limit is set from measured times before the GO.
