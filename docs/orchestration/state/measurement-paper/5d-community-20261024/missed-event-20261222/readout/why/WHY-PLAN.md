# Why does the transfer's error grow when the detected events have exact weights? Reading plan

bias-plan, 25 December 2026. Draft 3, after `review`'s first reading. Joseph's questions. **Authorizes nothing;** the one read needs the director's word. Simulated data only. No outcome changes a number, a method or the rules for the next test.

## What the readout on main already shows

`missed-event-20261222/readout/readout.json`, rms over the sixteen cells of the transfer error, in % of the cross section:

| truth | first iteration: usual / exact weights | fifth iteration: usual / exact weights |
|---|---|---|
| GiBUU | 0.17 / 0.81 | 0.14 / 0.52 |
| tilt | 0.41 / 1.02 | 0.26 / 0.70 |
| NuWro | 0.15 / 1.03 | 0.05 / 0.49 |
| GENIE + MEC | 0.04 / 0.14 | 0.01 / 0.10 |

- **Both cases measure the error against the same reference.** It isn't a matter of definition.
- **The iterations aren't the cause.** After the first iteration both cases have the same events and the same starting weights. Only the weights that the regressor has to learn differ, and the error is already 2.5 to 7 times larger with exact ones. Later it gets smaller, not larger.
- **It grows with the truth's distance from the prior,** at least roughly: smallest at GENIE + MEC.

So the cause lies in what the regressor has to learn. **My explanation, not yet shown:** step 1 sees detected quantities, so its weights are blurred and smooth in the true observables, and small trees copy them easily. Exact weights have sharper structure, which the trees flatten.

## What the read must decide

It opens B0's and OD's stored sums per fine cell at the four truths and eight splits: 64 files, by a list with checksums. A fine cell counts if it has at least 20 detected events and any missed weight. All means are weighted with `w_truth`.

- **Target:** the detected events' mean weight in the fine cell after the first iteration.
- **Neighbours:** the up to ten fine cells next to it, one step in one observable, that count too. **Structure:** the target minus the neighbours' mean, weighted by their detected weight.
- **Error:** the transfer error, (m_M − m_D) − (t_M − t_D), as in the first test.

| question | quantity | what is said |
|---|---|---|
| **1. Sharper targets?** | rms of the structure over all fine cells, exact over usual weights, first iteration | "yes" if at least 2 at all four truths; "no" if below 1.25 at all four; otherwise "partly" |
| **2. Does the regressor flatten them?** | slope of the error against the structure over all fine cells, exact weights, first iteration; 0 = copied, −1 = replaced by the neighbours' mean | "yes" if below −0.1 with a 95% interval over the splits wholly below 0, at all three truths with a failed cell; otherwise "not shown" |
| **3. Or do errors only cancel?** | the sum of the errors' sizes over fine cells, exact over usual weights, fifth iteration, at the three failed cells | "the errors only cancel in the usual case" if below 1.5 at all three; "no" if above 1.5 at all three; otherwise "partly" |
| **4. Size or sharpness?** | rank correlation over the 64 cells and truths of the error's size, exact weights, with the target's rms distance from 1 and with its structure | the larger one is named if they differ by more than 0.2; otherwise "can't be separated" |
| **5. Why these regions?** | for the three failed cells: how many fine cells make up half of the error; its shares by the fraction detected (under 10%, 10 to 30%, more) and by the number detected (under 100, 100 to 1,000, more), beside the same shares of the missed weight | described, no rule |

**6. How well does the regressor extrapolate where few events are detected?** (Joseph, 25 December.) Here the missed events' mean weight from the regressor is compared directly with their true mean weight, in every fine cell of the sixteen cells with missed weight, also where fewer than 20 events or none at all are detected.

- **Classes by the fraction detected:** none; under 1%; 1 to 5%; 5 to 10%; 10 to 30%; 30 to 60%; more. For each: the share of the missed weight, the relative error, the recovered part of the change, and what the error adds to each of the sixteen cells, in %. After the first and fifth iteration, for both cases.
- **Relative error:** the rms of the difference, divided by the rms of the true change. 0 is perfect; 1 is as bad as leaving the simulation unchanged.
- **Exact weights after the first iteration are the clean test:** the regressor learns from the right weights, and every event still starts from weight 1. So what is left is its own error. Later, a missed event's weight also contains step 2's classifier and the earlier rounds. That is the method's error, shown beside it. The usual case also contains the first fit's error.
- **What is said,** for fine cells with under 10% detected, exact weights, first iteration, at the three truths with a failed cell: "well" if the relative error is at most 0.25 at all three; "poorly" if at least 0.75 at all three; otherwise "partly", with the numbers. "Worse than elsewhere" if its difference to the other fine cells has a 95% interval over the splits above 0 at all three.
- **In the same sentence:** the relative error and the share of the missed weight for "none" and for "under 1%", because fine cells with 5 to 10% detected may rule the sum. For every class also the rms of the true change and of the error, because a relative error is large wherever the change is small.
- **"Poorly" is not a verdict on the regressor alone.** The generators' ratios need only 20 events per fine cell and can scatter by up to about 30%, mostly where few events are detected. No regressor can follow that: in `review`'s made-up case, 10% scatter alone gave a relative error of 0.61. The tilt has no such scatter, so its number is the cleaner one and is named first.
- **In January** the same split is made for all ten truths and for the odds weights too, described without a rule.

**The explanation holds** if questions 1 and 2 say "yes" and 3 says "no". Any other result is reported as it is, and the cause stays open.

**Checks before anything is printed:** every file's checksum; the errors summed over each of the sixteen cells reproduce the readout on main to 1e-6 of a percent, and so do question 6's classes added up, for the missed events' whole error; exactly 80 rows are compared and every number is finite; the made-up tests pass.

**How it is computed:** question 3 averages each fine cell's error over the splits first and then adds up the sizes. In questions 4 and 5, targets, fractions and counts come from the first split. The slope in question 2 is also printed for the usual weights, but there the definition alone makes it negative; it isn't judged.

**The intervals describe the splits only.** All eight come from the same simulated events, so they say nothing about another simulation.

**What it can't show:** whether scatter in the generators' ratios looks like structure in questions 1 and 2; only the tilt is free of it. Also structure inside a fine cell, which matters most for the tilt, because its weight varies within a cell. And no better regressor is tried; the next test's odds weights do that.
