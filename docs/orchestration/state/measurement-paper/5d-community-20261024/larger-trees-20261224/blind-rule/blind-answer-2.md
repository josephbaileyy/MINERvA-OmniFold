I settled the three points from the text alone and did not open the repository. Everything else in the rule stays as it is.

## 1. What the final test compares with

**Answer: (b).** "Today's method" in section 5 means today's main loop with the improved stable part. Both sides use the identical stable part, with the same version and settings.

- The final test starts only after the improved stable part has been accepted or rejected under its own rules, without using the unused truths.
- If it is rejected, both sides use today's stable part.
- The denominators remain today's reported uncertainties.

*Reason:* These are the two methods actually being chosen between, and they differ only in the main loop. Under (a), a weak main loop could pass on the gain from the stable part, or a good one could fail because of it.

## 2. A bin that isn't positive

"No value" means that the unfolded value is zero, negative or not a finite number. The run is never repeated to get rid of it.

| Who has no value in the bin | What happens |
|---|---|
| New method | It fails, as the rule already says, even if today's method has no value there either |
| Today's method only | In that bin, truth and split, today's method is given the new method's error. Everything is then computed as usual |
| Today's method or its copy, in the last section's check | The one without a value is given the other's error. If neither has a value, both errors are set to 0 in that bin |

- This is done separately for each new method compared.
- The number of such bins is reported for every method, with truth, split and set.
- The copy is not a candidate, so it cannot "fail".

*Reason:* The new method gets no credit for a bin where today's has no value, so it can't win through an arbitrary penalty, and the comparison can still be computed. The check uses the same treatment so that its s describes the quantity the rule will actually use.

## 3. The method's own random spread

**Answer: the plan is not right as it stands, but the least that is needed is fewer runs, not more.** Do this for both methods alike:

- Make one run per truth and split, with the complete method as it would be used.
- Give every run its own random start, from a list written down beforehand. No start is used twice.
- The squared error of a bin is **[ln(unfolded / true)]² / (today's reported uncertainty of ln)²**. Add no separate spread term.
- If a method is run n times at every truth and split, use the average of the n squared values. Do not square the average. Use the same n for both methods.

*Reason:* A single run is already off by its bias plus its own random deviation, so its square contains, on average, bias² + spread². Adding a measured spread would count it twice. For example, a bias of 0.3 and a spread of 0.4 should give 0.50, but would give 0.64.

All truths and ten splits also sample the random starts and rounding errors far better than repeats at two splits, and their effect on the comparison is already in s.

**If the planned repeats are made anyway:**
- They are reported but do not enter the verdict.
- The spread of one run is the rms of ln(run / repeat) **divided by √2**. The plain difference is too large by that factor, because both runs fluctuate.
- They cannot replace the check in the last section, which needs the copy at all ten splits.

## Two things to know before you adopt this

- **The failure rule is strict.** If the check shows that today's method or its copy sometimes has a bin without a value, a new method just as good as today's could fail by chance. I left that rule unchanged, as you asked. If you want to change it, do so before looking at any candidate.
- **The earlier comparison has the same issue as point 1.** If the two sides used different stable parts in the development comparison, its G mixes both effects too.
