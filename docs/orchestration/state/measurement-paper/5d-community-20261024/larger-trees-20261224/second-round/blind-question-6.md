# Question for the reader of the rule

Your rule for replacing today's method, and your four later answers, are attached unchanged. They stay in force unless you change a sentence here. Please settle the points below and change nothing else.

**Two parts of a method.** The **main loop** does the unfolding. The **stable part** protects the result against tiny rounding errors in the computer.

**What you weren't told.** There is a test for such rounding errors. The same simulated data are unfolded in 25 pairs of runs whose inputs differ only in the last digit. For each pair, the shift of each of 153 reported quantities is divided by its statistical uncertainty. Averaged over the pairs, the median shift may be at most 0.3 and the largest at most 1.0. The answer is yes or no. **Today's method does not pass this test.** Attempts to improve its stable part separately have not led to one that we use.

**What we want.** The final method should pass this test and have the smallest error. Some of the new methods for the second round are built so that rounding should hardly matter. They have no separate stable part. Others keep today's stable part.

**What is already fixed.** The limits of the rounding test don't change, and they are the same for every method. A method that has already been judged doesn't come back, whatever you decide. For the release that comes before the final result, today's method is used in any case.

**What we ask you to decide:**
1. Where does the rounding test belong in the order of first test, ranking, verdict and final test? Does your ranking in the fourth answer, point 2, stay as it is?
2. What must a method that passes the rounding test show in its error, compared with today's method, which doesn't pass it? Please answer for the verdict and for the final test.
3. What is a new method without a separate stable part compared with in the final test? Your second answer says that both sides use the identical stable part.
4. What happens if no method meets both conditions?

If you miss a fact, name it and say how the answer depends on it.

Please answer in at most one page, with a short reason for each point.
