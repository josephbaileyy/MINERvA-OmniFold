# The measuring stick, first round: result

By bias-plan (new name: bias-tests), 27 December 2026. Simulated data only, 135 MeV. Rules: DECLARATION-stick.md, `b8ed9cba5102756244a65dd518b666b909f70855b6cc8501f04e38b6073f9980`.
Closed to the blind lanes (COVFIX, tune-generator, data-truth) and to science.

## Result, by the declaration's rule
**"At the ten truths we tried, no binned fit on our three grids does better at our exposure."** All three grids are out in the first round, on bias alone. There are no noisy fits and no second round.

The rule: the bias pooled over the ten truths, same events, after 100,000 iterations, must be at least 25% below our loop's 4.06%, so at most 3.04%.

**A cell's bias** is (fitted − true) / starting simulation, as in FD-PRR (its section 4.1), so our loop's numbers use the same divisor. The stick's declaration doesn't name it. Divided by the true cell instead, the grids would have 20.9%, 7.4% and 5.3% (`review`); our loop's number in that form isn't in the job's output.

| pooled rms bias in the sixteen cells | bias | relative to our loop |
|---|---|---|
| **our loop today** | 4.06% | 1 |
| larger trees (400 / 31) | 3.31% | 0.82 |
| wide grid (29 filled cells) | 17.15% | 4.23 |
| middle grid (393) | 7.49% | 1.85 |
| fine grid T2 (1,368) | 5.50% | 1.36 |

Single truths, same events, last iteration:

| | our loop | wide | middle | T2 |
|---|---|---|---|---|
| GiBUU (A7_gibuu) | 7.2% | 24.3% | 4.9% | 3.0% |
| tilt (q3) | 6.0% | 11.2% | 6.4% | 3.7% |
| NuWro (A7_nuwro) | 5.0% | 26.5% | 15.0% | 11.7% |
| W3 | 3.5% | 21.1% | 15.4% | 11.2% |

**T2 is better than our loop at six of the ten truths, GiBUU and the tilt included.** NuWro and W3 are where it loses most.

## Limits that go with the sentence
- Nine of the ten truths favour fine grids: the shape inside the finest bins stays the simulation's.
- A "no" doesn't prove that the detector lacks the information.

## Printed beside the rule
- **What two halves add,** at most, at one of the ten truths: 1.3% (wide), 2.9% (middle), 2.9% (T2).
- **Width of a cell from the data's noise alone:** 0.2 to 3.3% (wide), 0.5 to 9.5% (middle), 0.6 to 11.9% (T2). In two cells of the middle grid and six of T2, the counts alone don't fix the value. The quoted widths there hold only for the part that they do fix.
- **Not part of the rule, noticed afterwards:** stopped after 20 iterations, T2 has a pooled bias of 2.60% (same events) or 2.71% (two halves; our loop also uses two halves). That is below our loop and larger trees. It isn't a pass: the declaration counts only the last iteration, a stopped fit still holds a pull toward the simulation, its noise wasn't measured, and nobody chose the number 20 beforehand.

## Controls
- The wide grid gives FD-PRR's numbers again: largest difference 0.
- The starting simulation comes back to 3e-13 (limit 1e-6).
- All three grids are at their end: the largest move between 50,000 and 100,000 iterations is 0.15 of its limit.
- Cells without events: 1 (wide), 3 (middle) and 11 (T2). They carry at most 6.5e-06 of a sum of the sixteen.
- I recomputed the pooled values from the ten single ones with a separate short program: they agree. **`review` recomputed all 396 single values from the fitted cells** with a program of its own: no difference. It took the divisor from the job's reader. The fits themselves weren't checked (`review/REPORT.md`).
- stage-a4.json had no older sha256 on record. The job read `00457e58f135c6bff0207901f9bb977ce6338d9b01971df376d2fe333750d7df`.

## Record
Job 64017701, COMPLETED 0:0, 8 minutes 4 seconds on one node (0.13 node-hours). s.out: `4578fdc4e5041479c0bb5d1e1c4a18840ccf63e36fba73a490810c10ab3c7be3`, in /Users/josephbailey/ibu-chi-data/stick135/fetch-20261227T170225Z.
