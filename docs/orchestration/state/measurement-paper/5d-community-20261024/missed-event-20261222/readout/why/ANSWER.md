PRELIMINARY, not released. COVFIX, tune-generator, data-truth and science lanes: do NOT open or read this file. It holds results that you must stay blind to.

# Why the transfer's error grows with exact weights, and how the regressor does where few events are detected

bias-plan, 25 December 2026. Draft 2, after `review`. One read by WHY-PLAN.md (`aaa52824…`), simulated data only. **Closed to COVFIX, tune-generator, data-truth and science.** Output: `why.json.txt` `4542675b200ba0586ca4d6b8c6c74cd7208f60ff6a449d78d372551171983fa8`. 64 files, all with the listed checksums; 80 of 80 rows agree with the readout on main (largest distance 6e-15 percent).

## By the rules fixed before the read

| question | tilt | GiBUU | NuWro | GENIE + MEC | says |
|---|---|---|---|---|---|
| 1. structure of the targets, exact over usual weights | 5.3 | 5.4 | 10.6 | 10.6 | **yes, sharper** |
| 2. slope of the error against the structure, exact weights (0 = copied, −1 = replaced by the neighbours' mean) | −0.55 | −0.63 | −0.72 | −0.75 | **yes, flattened** |
| 3. sizes of the fine cells' errors in the failed cell, exact over usual | 5.5 | 10.6 | 38 | – | **no, not only cancellation** |

**So the explanation holds, by these rules.** Exact weights change much more from one fine cell to the next, and the regressor flattens more than half of that. The usual weights vary less, so there is less to flatten. Why they vary less wasn't measured; I expect it is because the first step sees only detected quantities. The tilt has no scatter from the generators' ratios and shows the same.

**4. Size or sharpness: can't be separated.** The rank correlations with a cell's error are 0.32 and 0.35, neither of them strong.

**5. The three failed cells,** in fine cells with at least 20 detected events (by the readout on main, the others add at most 0.01%, rms over the sixteen cells):
- Half of the error's size sits in 7 of 53 fine cells (tilt, R11), 3 of 106 (GiBUU, R02) and 7 of 53 (NuWro, R10).
- Between 75% and 95% of it lies in fine cells with more than 1,000 detected events, so few detected events aren't the main cause in these three cells.
- At the tilt they do play a part: fine cells with up to 1,000 detected events hold 25% of the error's size and 16% of the missed weight.

## 6. Few detected events (Joseph's question)

Relative error of the missed events' weights, exact weights, first iteration. 0 is perfect, 1 is as bad as leaving the simulation unchanged, and more than 1 is worse than that.

| fine cells | share of the missed weight | tilt | GiBUU | NuWro |
|---|---|---|---|---|
| under 10% detected | 0.09% | 0.37 ± 0.02 | 0.69 ± 0.06 | 0.68 ± 0.06 |
| of these: none detected | 0.01% | 0.38 ± 0.01 | 4.3 ± 2.9 | 2.1 ± 0.5 |
| of these: under 1%, but not none | no such fine cell | – | – | – |
| all others | 99.91% | 0.28 | 0.31 | 0.47 |

- **By the rule: "partly", and worse than elsewhere at all three truths** (by 0.09, 0.37 and 0.21).
- **Where nothing is detected, the regressor does worse than leaving the simulation unchanged,** at GiBUU and NuWro. There are two reasons: the true change is small there (rms 0.10 and 0.09), and the error itself is two to three times larger than in fine cells with at least 10% detected:

| rms of the error, first iteration | tilt | GiBUU | NuWro |
|---|---|---|---|
| none detected | 0.171 | 0.195 | 0.172 |
| at least 10% detected | 0.062 | 0.063 | 0.097 |

- **It hardly matters in the sixteen cells:** fine cells with under 10% detected hold 0.09% of the missed weight. They add at most 0.012% to any single cell (NuWro, first iteration). This says nothing about regions outside the sixteen.
- The generators' numbers contain scatter that no regressor can follow; the tilt's is the cleaner one.

## What must not be read into it

- **Exact weights aren't the worse case.** The missed events' error, rms over the sixteen cells after five iterations, is smaller with them: 2.6 → 0.7% (tilt), 1.7 → 0.5% (GiBUU), 1.1 → 0.5% (NuWro), 0.24 → 0.10% (GENIE + MEC). Only the transfer's part grows (readout on main).
- **But single cells do get worse:** 3 of 16 (tilt), 2 (GiBUU), 5 (NuWro) and 2 (GENIE + MEC). One of them is a failed cell: R11 at the tilt goes from +1.32% to −2.06%. The other two failed cells improve (R02 at GiBUU from 5.77% to 1.78%, R10 at NuWro from −2.00% to −1.57%).
- That the regressor's smoothing is what limits the correction wasn't tested. No better regressor was tried; January's test does that.
- The intervals describe the eight splits of one simulation, nothing else.
- For the generators, part of the "structure" may be scatter. Structure inside a fine cell isn't seen.
- This result changes no rule. The wording for the note is tier3-design's.
