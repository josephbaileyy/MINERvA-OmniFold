# The spread of the 40 against the 100 resamplings: answer

By loop-tests, for the director only, by the page bound at eb2f058e. **R** = standard deviation of the 40 / standard deviation of the 100.

**In short:** at 135 MeV the two spreads agree. At 139.57 MeV the 100 scatter about twice as much as the 40 in the median of the 153 quantities. My prediction was wrong there. The likely reason is the corrected code: a resampling now keeps the count fluctuation of the resampled simulation, which the old code divided out and which the 40 don't have.

## 1. The bound comparison

| set | median R | from 1 | predicted range | outside it by | result |
|---|---|---|---|---|---|
| 139.57 MeV, 153 quantities | **0.50** (0.11 to 1.32) | -15.7 sd | 0.99 to 1.23 | -15.4 sd | below 1 and below the range |
| 135 MeV, 153 quantities | **0.97** (0.64 to 1.78) | -0.6 sd | 1.09 to 1.14 | -2.6 sd | agrees with 1; not outside the range by the limit of 3 |
| 139.57 MeV, sixteen cells | **0.88** (0.47 to 1.09) | -2.1 sd | 0.99 to 1.23 | -1.9 sd | differs from neither 1 nor the range |

- 99 of the 153 quantities lie more than three standard deviations below their own range at 139.57 MeV, and 3 at 135 MeV. One lies above it at 135 MeV, none at 139.57 MeV.
- The sixteen cells can't be compared at 135 MeV, so (a) against (b) rests on the 153.
- **By the page, (a) isn't met,** because R is below the range. That leaves (b), or trees that follow the data only partly. **The page alone doesn't decide between these two.** For the sixteen cells it decides nothing.

## 2. Why: found after the reading, so not a test

**My mistake:** I took the trees to follow the data fully. They don't. At 135 MeV the 100 scatter by only 0.19 (median) of what one cell with full response would give.

**With weak response, this follows:** the old code divides the simulation's count fluctuation out, the corrected one keeps it. So the variance at 139.57 MeV should be the one at 135 MeV plus 2Me, where 2Me is the count fluctuation of the resampled half. Nothing is fitted:

| | 5% | median | 95% |
|---|---|---|---|
| spread of the 100 at 139.57 MeV / this formula | 0.83 | **0.97** | 1.11 |
| the same without the added term | 1.01 | 2.11 | 6.36 |

- From quantity to quantity, the added variance follows 2Me with a rank correlation of 0.98.
- The added term makes up 80% of the variance of the 100 at 139.57 MeV (median).
- The 40 don't have it: they are divided by their own half's count, and their truth is defined by the same simulation. Their spreads at the two masses are similar.

## 3. What it means

- **Version 2's statistical uncertainties:** no sign that they are too small. They were made with the corrected code, so they should contain this term, once and not twice, because real data is unfolded with the whole simulation. I think it belongs there: with another simulation of the same size, the result would move by about this much wherever the trees respond weakly. That is an argument, not a measurement. I haven't looked at version 2's own resamplings.
- **Second part of the closure test:** the verdict stays, but the test is weaker at 139.57 MeV than at 135 MeV. The mean pull equals |t| × R / √40, so at R = 0.5 a quantity with |t| = 3.6 only reaches 0.28 and can't come near the limit of 0.5. SECOND-PART.md, section 3, expected 0.57 from R = 1. **I'd have the records document say this.**
- **Coverage counts** that compare split pseudo-experiments with this uncertainty come out too high at 139.57 MeV.

## 4. Limits

- Both masses use the 135 MeV input for the prediction. The true values differ in shape by at most 5% in one quantity, 2% in most. Moving the efficiency by 5% either way changes the predicted median R by at most 0.01, so this can't explain 0.50.
- The two masses also differ in seeds and inputs. No difference here is an effect of the pion mass.
- The scatter of the median assumes that the 40's correlations at 139.57 MeV hold for the 100 and at 135 MeV.

## 5. The run that would prove it

The same pseudo-experiment (819000), 100 resamplings of the data only and 100 of the simulation only: **about 2.6 node-hours,** scaled from the second part's estimate of 1.3 for 100. The 200 small files could be packed into one archive per job. If section 2 is right, the simulation alone gives nearly the whole spread in the small quantities, and the data alone about the spread at 135 MeV.
**I'd make it only if a sentence in the note depends on the cause.** Whether the term belongs in version 2's uncertainty is a question of definition that this run can't settle.

Files here: `prediction.json`, `measured.json` (the whole table, 169 rows), `measure.py`, `test_measure.py`, `look.py`, `look2.py`.
