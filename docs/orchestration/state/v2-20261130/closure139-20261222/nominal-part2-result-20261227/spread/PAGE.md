# The spread of the 40 against the 100 resamplings: what I will compare

By loop-tests, for the director only. Version 2. Not bound. Nothing has been calculated from any result.

**R** = standard deviation of the 40 nominal pseudo-experiments / standard deviation of the 100 resamplings, for each quantity.

## 1. Which quantity scatters

- **In both sets it is the unfolded value u alone.** In a cell, u = N_true × (sum of w × fitted weight) / (sum of w), both sums over the unfolding half A. N_true is the whole simulation's count and never changes.
- **The truth v doesn't change with the split.** It is N_true × (sum of w × r) / (sum of w) over half B, and r = 1 for the nominal truth, so B's fluctuation cancels. Hence u, u - v and u/v - 1 have the same relative spread, and the 4M below does not cancel. I check first that v is the same in all 40 files. Exception: a fine cell without any event in B.
- **The denominator is the only difference between the codes.** At 139.57 MeV (after KNOWN_ISSUES 113) a resampling divides by the sum of A's original weights, at 135 MeV by its own resampled ones.

## 2. The prediction is a range

For one cell, as relative variances: D from the data's Poisson noise, M = sum of w² / (sum of w)² over the whole simulation's selected events, e = efficiency. g says how far the trees follow a fluctuation of the simulation: fully (1) or not at all (0). They are taken to follow the data fully.

| | general | g = 1 | g = 0 |
|---|---|---|---|
| the 40 | D + M(1+g)² | D + 4M | D + M |
| the 100, 139.57 MeV | D + 2M[e(1-2g) + g²] | D + 2M(1-e) | D + 2Me |
| the 100, 135 MeV | D + 2Mg² | D + 2M | D |

- Made-up events in one cell give these nine variances within 0.5% (`check_formulas.py`).
- My first version's "about D remains" was wrong: even at g = 1 the part 2M(1-e) stays.
- **R at 139.57 MeV** is above 1 at g = 1, but can be below 1 at g = 0 if e is above one half. **R at 135 MeV** is above 1 at both ends.
- The range runs over all g from 0 to 1, because the extremes can lie in between. The background's split and its resampling are added in the same way (4 and 2 times its own M).
- **Beside it:** KNOWN_ISSUES 113's 0.21 to 0.71 is the size of the divided-out term in units of the old statistical uncertainty, for real data and the sixteen cells. That is 4 to 50% of the variance. A half sample doubles this term, so 2Me is not small.
- Left out: migration, and the trees' own response to repeated rows. If they follow the data only partly, R at 139.57 MeV is lower than predicted.

## 3. Steps

1. From the open input files: D, M, e and the range of R for the 153 quantities and the sixteen cells. Saved; its sha256 goes to you before I open any measured spread. **At 135 MeV I use the 135 MeV input if it is at home, otherwise the 139.57 MeV one, and say so.**
2. Measured R from the 40, my result file and the 135 MeV receipt.
3. For each set and mass: median ln R against 0 and against the range. **"Differs" means more than three standard deviations.** One quantity's R scatters by about 13%; for the median I use made-up samples with the 40's correlations.

## 4. What each finding would mean

| finding | meaning | version 2's statistical uncertainties |
|---|---|---|
| inside the range, above 1 | the split of the 40 explains it; real data has no split | not affected |
| R agrees with 1 | the parts balance, or are small | no sign of a problem |
| above the range | something else scatters in the 40 | may be too small; needs its own test |
| below 1, meaning (a) | the resampled simulation adds a part that the 40 don't have | right: real data has this uncertainty too |
| below 1, meaning (b) | the resamplings scatter too much | too large |

**What tells (a) from (b):**
- (a) needs R inside the range at 139.57 MeV, and R not below 1 at 135 MeV, where the old code divides that part out. Its size, variance of the 100 minus variance of the 40, must follow 2Me - M (at g = 0) from quantity to quantity.
- R below 1 at both masses, or below the range, speaks for (b), or for trees that follow the data only partly.
- Proof needs a new run: the same experiment with only the data resampled, then only the simulation.

**Closure test:** t uses the 40's own spread, so it isn't affected, and the verdict stays. But a coverage count that compares split pseudo-experiments with the resamplings' uncertainty is off by about R, for a reason that real data doesn't have.

**Limits:** agreement with a range proves no cause. The masses also differ in seeds and inputs, so no difference is called an effect of the pion mass.

## 5. What was known

- **Me:** that the two calculations agree, that you ask about this, and KNOWN_ISSUES 113's numbers. I have opened neither my result file, nor the receipt, nor looked at values of the 40.
- **You** knew the measured spreads when you commented on version 1. You told me none; your points came from the formulas and open records.
