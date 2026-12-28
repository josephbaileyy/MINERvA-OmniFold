# Question for one fresh reader

A measurement counts events in a detector. An unfolding method turns the counts into the true distribution of five quantities, reported in three sets of bins. Methods are compared on simulated data, where the truth is known.

A rule for replacing today's method already exists. It is attached below, unchanged. Three points in it are open. Please settle all three, and change nothing else.

**What the reader of the rule wasn't told:** a method has two parts. The **main loop** does the unfolding. The **stable part** protects the result against tiny rounding errors in the computer. The rule is about the main loop. The stable part of today's method is being improved separately, under rules of its own, and the improved one will probably come into use whatever happens to the main loop.

**1. What does the final test compare with?** The new method in the final test is the new main loop together with the improved stable part. If the test fails, today's main loop stays, with the improved stable part. Is "today's method" in section 5 of the rule
- (a) today's main loop with today's stable part, or
- (b) today's main loop with the improved stable part?

**2. A bin that isn't positive.** The bias in a bin is measured as ln(unfolded / true). If the unfolded value is zero or negative, this doesn't exist. The rule says that a new method fails if it gives no result for some truth or split. What happens if it is today's method, or the trivially changed copy of it in the rule's last section, that has such a bin?

**3. The method's own random spread.** The rule adds a method's own random spread to its bias, in squares, but doesn't say how to measure it. It comes from the random start of the training and from tiny rounding errors in the computer. The plan is to repeat each run once with another random start and slightly shifted inputs, at two of the ten splits, and to take the typical difference between run and repeat. Is that enough, for both methods alike? If not, what is the least that is needed?

Write each answer so exactly that two people would act the same way. Give your reason in one or two sentences.

---

I wrote this from the question alone and did not open the repository. The 10%, 5% and 0.2 values are my judgement, so fix them before anyone sees the comparison numbers.

# Rule for replacing today's method

**In short:** a new method replaces today's only if it is at least 10% better overall, is shown not to be more than 5% worse in any set, and confirms at least half of that gain on the unused truths. Otherwise today's method stays.

## Quantities to compute

- Use the same truths, splits, number of pseudo-experiments and denominators (today's reported uncertainties) for both methods. Use at least 10 splits.
- For each method, set S and split r, **E** is the rms of the set's error over all the development truths. Any E below 0.2 is set to 0.2.
- **d(S,r)** = ln[E(new) / E(today)].
- **g(r)** is the plain average of d over the three sets.
- **Ratios:** R(S) = exp(mean of d over splits), and G = exp(mean of g over splits). A value of 0.90 means 10% better.
- **Upper bounds:** U = exp(mean + t × s).
  - s is the standard deviation over the splits, *not* divided by √(number of splits).
  - t is the one-sided 95% Student value for (number of splits − 1). It is 1.833 for 10 splits.
- Compare unrounded numbers. A new method that gives no result for some truth or split fails.

*Reasons:*
- Averaging log ratios makes the sets count equally, whatever their number of bins or size of error.
- An error of 0.2 adds only 2% to the reported uncertainty in quadrature, so changes below that should not decide anything.

## 1. What a new method must show

- **Each set:** U(S) ≤ 1.05. It need not improve every set, but it must show that it is not more than 5% worse in any.
- **All sets together:** G ≤ 0.90 and U(G) < 1.
- **Several methods pass:** only the one with the smallest G goes to the final test.

*Reason:* The benefit is judged overall because one change serves all three results. Each set is also protected because each is published and used on its own.

## 2. Size of the improvement

The minimum is 10% overall. No minimum gain applies to a single set. If only one set improves, it must improve by about 27%.

*Reason:* If the error were purely random, 10% less would be worth about 23% more data, which justifies redoing the uncertainties and validation once. A much smaller gain would barely change the published error bars. The 5% allowance per set is half the required gain, so no set loses more than a small part of what is gained overall.

## 3. Uncertainty of the comparison

- It enters only through the upper bounds U, taken from split-by-split differences between the two methods.
- If a bound fails, the case is "not shown" and today's method stays. More splits do not cure this. A larger simulation can, if that is decided before looking at the final test.

*Reasons:*
- Pairing cancels the fluctuations common to both methods.
- Random splits reuse the same events and are not independent, so dividing by √(number of splits) would make the uncertainty look as small as one likes.
- The burden of proof is on the new method because today's is the default.
- No correction is needed for checking three sets, because all three must pass.

This uncertainty does not cover the choice of truths. The final test does.

## 4. If the sets disagree

- **One set fails U(S) ≤ 1.05:** today's method stays, however large the gain elsewhere.
- **Some sets improve and the others stay within the limit:** G decides. Any set with R(S) > 1 is stated in the publication.
- **Never:** use different methods for different sets, change the weights, or drop a set.

*Reason:* All three sets come from the same unfolded events, so mixing methods would publish results that are not consistent with each other. Changing weights after seeing the numbers would let the preferred method win.

| R(A), R(B), R(C) | G | Verdict, if the bounds not mentioned pass |
|---|---|---|
| 0.75, 0.95, 1.00 | 0.893 | Goes to the final test |
| 0.80, 0.95, 1.00 | 0.913 | Today's stays: gain too small |
| 0.60, 0.80, 1.08 | 0.803 | Today's stays: set C fails |

## 5. The final test

Freeze the one chosen method and all its settings. Run it and today's method once on the unused truths, with the same formulas and number of splits. All of these must hold:

1. G ≤ 0.95 and U(G) < 1.
2. R(S) ≤ 1.05 in each set. This uses the ratio itself, not its bound.
3. The separate limits on single truths and total uncertainty hold here too.

If all hold, the new method replaces today's. If any fails, today's stays. The runner-up is not tried, and those truths no longer count as unused. The result is reported either way.

*Reasons:*
- The chosen method was picked partly for good luck, so its gain should shrink. Asking for 10% again would reject about half of the methods whose true gain is exactly 10%.
- Half the gain, still distinguishable from zero, shows that it is real and carries over to new truths.
- The per-set bound was already passed once. Demanding it again on fewer truths would mostly reject on noise.

## Check before adopting

**Can the per-set limit be met?** With 10 splits, a method exactly equal to today's in one set passes only if s is below about 2.7% there. Measure s first by comparing today's method with a trivially changed copy of itself. If s is larger, enlarge the simulation or widen the 5% before looking at any real candidate.