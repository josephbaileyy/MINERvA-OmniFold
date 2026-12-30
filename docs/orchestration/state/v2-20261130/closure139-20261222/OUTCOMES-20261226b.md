# What the note says once the second part of the nominal closure criterion is evaluated at 139.57 MeV

By tier3-design, written before the run. Second version of 26 December 2026; it replaces `1cb36670daf468a963f8e243d19fcc858eac92e57e5968c64c7ebdb6ddc52ba1` and the one of 24 December (`099a5c9f257d0daaa892dfcd11418abc75437970ab7b56a0f0e4a9d28439af58`). LR reads it with the declaration.
**This file holds no result of the run.** Square brackets are filled from the run's readout and from nothing else.

## What changed on 26 December, before the run
1. **The main text says what the numbers mean; the limits, with "met" or "missed", are in the records document only.** Joseph said on 25 December that readers don't care about limits that we set ourselves. The paragraph on the prior as the truth already follows this. It holds for both parts of the criterion and for every outcome, so a pass isn't printed in the main text where a miss would be left out.
2. **Sentence N** ("close to the limit") is decided for each set by itself and names the set (LR).
3. **The records** name the corrected resampling, and they say how much this part of the criterion can tell (note-exec, declaration, sections 3 and 4).
4. **Second version:** the sentences name the unit of [R], [S], [Q] and [R135] and the set that the 3.57 belongs to, and the records say "by construction" (LR). Nothing else changed.

## The rule (unchanged)
Amendment 3, C3 (`docs/orchestration/state/s5e/contract-amendment-3-candidate-R-and-assessment.json:141`):
"no reported functional with |mean residual|/SE > 3.6, and none with |mean pull| > 0.5 and |t| > 3".
The run evaluates the second half, for the 153 quantities and for the sixteen cells. A quantity misses it only if both conditions hold. The terms are those of the declaration, section 1. "Ratio" means |mean pull|.

## What was known beforehand
- The mean residuals and their t at 139.57 MeV, for both sets. So it is already known which quantities the second part can concern. This may rule out some of the outcomes below; all are written anyway.
- The bootstrap standard deviations at 135 MeV, and with them an estimate of the ratios.
- I know all of these numbers, and I wrote both versions of these words knowing them. The rule is older than all the 139.57 MeV numbers.
- Only the new standard deviations are unknown.

## Which outcome applies
| | 153 quantities | sixteen cells |
|---|---|---|
| A | all meet it | all meet it |
| B | at least one misses | all meet it |
| C | all meet it | at least one misses |
| D | at least one misses | at least one misses |
| E | the run is not valid by its declaration, or was not made | |

Before the outcome is read, the program checks that the mean residuals and t are those already on record. If they are not, it stops; that is a fault, not an outcome.

## Numbers for the text
From the readout, over **all** quantities of a set, whatever their t. That can only make a number larger than the one that the rule looks at.
- **[R]**: the largest ratio among the 153 quantities. **[S]**: among the sixteen cells. **[Q]**: among the 42 (E_avail, W) cells of the figure.
- Two decimals, rounded up.

## 1. Sec. 3.2, main text
From "Relative to the standard error of its mean, the largest offset is 3.57 standard errors ..." to the end of that paragraph ("... too close to tell."), the text is replaced.

- **A, B, C and D, the same words:** "Among the 153 tested quantities, the largest offset is 3.57 times the standard error of its mean (Fig.~\ref{fig:bkg-residual-note}). The mean offset is at most [R] times the statistical uncertainty of a single measurement in these quantities, and at most [S] times in the sixteen cells. We took this uncertainty from 100 resamplings of one pseudo-experiment and know it to about $7\%$."
- **E:** "Among the 153 tested quantities, the largest offset is 3.57 times the standard error of its mean (Fig.~\ref{fig:bkg-residual-note}). The mean offset in these quantities is at most [R135] times the statistical uncertainty of a single measurement, which we have only for the \SI{135}{MeV} version." [R135] is formed like the ratios that the records already give with the 135 MeV standard deviations, over all 153 quantities.

## 2. Caption of the figure with the background residuals (Fig. bkg-residual-note)
From "No cell in (b) differs from zero by more than 3.6 standard errors ..." to the end, the caption is replaced.

- **A, B, C and D:** "The largest offset in (b) is 3.57 times the standard error of its mean. No cell in (b) is off by more than [Q] times the statistical uncertainty of a single measurement."
- **E:** the first of these two sentences only.

## 3. Sec. 4 and App. A.5
No change for any outcome, as long as they say nothing about "our criterion". On main today, App. A.5 still says that the sixteen cells "meet the closure criterion that we set in advance". The approved paragraph for Sec. 4.1 (`hub/note-prior-paragraph-20261225/PRIOR.tex`, 3b6fd5d7…) replaces that sentence with the size of the difference. If it hasn't replaced it by the day, the sentence is changed in the same pull request.

## 4. Records document, "Nominal closure of the reported version"
The heading's first sentence, "we apply only the first part", becomes "we apply both parts" in A to D. The sentences on the number of quantities with |t| above 3 stay, and so do the ratios with the 135 MeV standard deviations, now introduced by "Before this run, we had estimated the ratios with the standard deviations from \SI{135}{MeV}:". The sentences that say the second part was not evaluated, and the conclusions drawn from that, go. Added in A to D, the same words:
<!-- absence-ok: it names sentences of the note that are to go; it isn't a claim that something was not evaluated -->

"For the second part, we took the bootstrap standard deviations from 100 resamplings of one nominal pseudo-experiment, made as at \SI{135}{MeV} but with the inputs of the reported version and with one fault corrected: at \SI{135}{MeV}, each resampled result had been divided by its own resampled completeness. We knew the mean residuals before this run; the rule is older. Each standard deviation is uncertain by about 7\%. With 40 pseudo-experiments, the ratio of a mean residual to its bootstrap standard deviation is nearly $|t|/\sqrt{40}$ times the spread of the pseudo-experiments over that standard deviation. A quantity with $|t|$ between 3 and 3.6 therefore lands near the limit of one half by construction, and the second part mostly compares two estimates of the spread. We kept the rule because we had fixed it beforehand."

Then:
- **A:** "No quantity with $|t|>3$ has a mean residual above half its standard deviation; the largest ratio among them is [r]. The 153 quantities and the sixteen cells meet the full criterion." [N for each set]
- **B, C, D:** "[Names] have $|t|>3$ and a mean residual above half their standard deviation, with ratios [all of them]. [The 153 quantities / The sixteen cells / Neither the 153 quantities nor the sixteen cells] [do not meet / meet] the full criterion." The set that meets it is named too, with the largest ratio among its quantities with $|t|>3$. [N for each set]
- **E:** "We tried to evaluate the second part at \SI{139.57}{MeV}, but [what failed]. It stays open." If no run was made, nothing changes.

**If a set has no quantity with |t| > 3,** it meets the second part without any ratio, and N isn't used for it: "[None of the 153 quantities / None of the sixteen cells] has $|t|>3$, so the second part is met there whatever the standard deviations are."

**N, for each set by itself.** A standard deviation from 100 resamplings is uncertain by about 7% (1/sqrt(2 x 99)). Twice that around 0.5 is 0.43 to 0.57.
- A set that meets the second part gets N if its largest ratio among quantities with |t| > 3 is 0.43 or more.
- A set that misses it gets N if every ratio that misses is 0.57 or less.
- **N:** "For the [153 quantities / sixteen cells], this is close enough to the limit that another set of resamplings could have given the opposite answer." If both sets get it: "For both sets, ..."

N never changes the outcome: a ratio above 0.5 with |t| > 3 is a miss, also at 0.51. No second set of resamplings is run because of the outcome.

## Not to be written, whatever comes out
- In the main text: that a limit or a criterion of ours is met, nearly met or missed. If one of [R], [S], [Q] is above 0.5, the number stands there like any other.
- That this test shows the coverage of anything, or that a pass makes the uncertainties valid. It tests recovery of the prior only.
- That a miss is "only" due to the 7% or to the construction of the ratio, or that a pass near the limit is clear.
- A cause for a miss.
- The difference between the new standard deviations and those of 135 MeV as an effect of the pion mass.

On the day, every other place that says how the nominal closure came out (also the READMEs of the deposit) is searched for and brought in line. The replaced main text changes sentences that Joseph has read, so it needs Joseph's yes.
