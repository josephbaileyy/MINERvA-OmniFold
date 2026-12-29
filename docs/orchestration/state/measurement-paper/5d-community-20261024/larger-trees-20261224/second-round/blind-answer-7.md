# Answer to question 7 (candidate 10, section 1), word for word
From the blind reader "rules-reader", 29 December 2026, who saw only the question and RULES-candidate-10.md. Bound unchanged by the director the same day. "Open" marks the reader's own choice, not something the rules' text settles.

Candidate 10, section 1: my readings are 1(a), 2(a), 3(a) with "equal" checked after rounding, 4(b), 5(a). The text settles only point 5; points 1 to 4 are partly open, and there I name the reading I would choose.

1. WEIGHTED POINTS: (a), the smallest value at which the summed weight reaches the share. Open in the text.
Reason: the text names no interpolation and no convention for one, and (a) is the only reading that needs no further choice.

2. UNDEFINED q3 OR W: (a), left out when the points are computed; when the functions are evaluated, the event gets the value they have at the lower end. Open in the text: "the whole simulation file" and "all detected events" speak for (b).
Reason: "counts as the lower end" needs a lower end that already exists, so under (b) the end would depend on itself, and the text gives no rule for resolving that.

3. MORE THAN 5% AT ONE VALUE: (a), all such values are left out.
Reason: the condition is true of each such value, and the text gives no order for picking one.
- How often (open): find them once, for each quantity and each knot set, before rounding; don't repeat the test on the remaining events.
- "Equal" (open): check after rounding to four significant digits, because the rounded points are the ones written into the program and used as knots. I would make this check always, also when no value was left out.
- Undefined events: under 2(a) they are already out of the points, so the 5% rule changes nothing for them. I would take the 5% of the weight of the events with a defined value (open). If you choose 2(b) instead, the rule does hold for them, since they then all stand at one value.

4. NO MISSED EVENTS: (b), the fit runs and its result isn't used. Open in one respect: the text says "The loop is today's", and I can't see whether today's loop skips this fit.
Reason: the text says "three fits in each" without an exception, and this fit learns from the detected events, so it is well defined without missed ones.
The choice doesn't change the weights, as the result would be applied to no event. It does change the cost, and under (b) a fit that doesn't converge still stops the run.

5. HALVING LIMIT: (a), 10^-12 of the absolute value of the loss before the step. Settled by the stated purpose.
Reason: the margin is there to let rounding errors through, and their size follows the size of the loss, not its sign.
With the sign, (b) would be stricter than the question says: for a negative loss the limit is itself negative, so even a decrease smaller than 10^-12 of the size would be halved.

Basis: only QUESTION.md and RULES-candidate-10.md, both read in full; nothing changed. Both blind checks failed as they should (REFUSED; No such file or directory). One slip in the order: I opened the two question files together with RULES.md, so before the checks and not after them. I saw no result.
