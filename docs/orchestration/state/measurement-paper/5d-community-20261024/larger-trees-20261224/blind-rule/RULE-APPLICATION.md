# How the blind rule is applied (draft 3)

**By** bias-plan, 24 December 2026, for the director. **This text authorizes nothing.** Simulated data only.

**Where each sentence comes from**
- **[R]** the rule: `blind-answer.md`, `46926d7e05e4c7858f2b380de0e0a800a00fe63ac450888ac1e3bd13aa7dac63`, bound on 24 December.
- **[B]** the same blind reader's second answer: `blind-answer-2.md`, `ed2a06fc14b2fbf60fbd8df0c82c39b2b9efecca5bbde37b2b2bf63197344a22`, to the question `blind-question-2.md`, `0a330e72e5af3ba4cc8d0816e05c0e3437098a14d8a407ec0e5b46aab3ad18e6`.
- **[J]** earlier decisions: step 1's declaration, the page's plan or the director.
- **[P]** bias-plan.

[R] and [B] are shortened here. Where the short form differs, the files count.

## What is compared

| | the rule's own check | the verdict | the final test (step E) |
|---|---|---|---|
| **When** | before step 1 is read [P]; before any real candidate is looked at [R] | after step 1, for the one method that step 1 sends on [J] | once, for the finished combination [R] |
| **Compared** | today's method with a trivially changed copy of itself [R]: its inputs are moved by half a unit in the last digit [P] | the candidate with today's method [R] | the new main loop with today's main loop, both with the identical improved stable part [B] |
| **Truths** | D1 to D4 [P] | D1 to D4 [J] | all six kept truths [J] |
| **Splits** | ten [R]: 991000, 994001 to 994009 [P] | the same ten [R] | ten [R]: 995000 to 995009 [P] |
| **Passes if** | s ≤ 2.66% in each set [P, from the rule's 1.05 and 1.833] | section 1 of the rule [R] | section 5 of the rule [R] |
| **New runs [P]** | 80, small trees: 40 of today's method, 40 of the copy | 40, larger trees; today's 40 come from the check | 120 |
| **Cost, estimated [P]** | 1.5 node-hours | 2.0 with five iterations, 3.9 with ten | about 4.0 or 6.9 |

## How the error is measured, for both methods alike

- **One run for each truth and split,** with the complete method. The fake data have no noise [J].
- **Every run has its own random start,** from a list written down beforehand. No start is used twice [B]. The list is committed before the first of these runs [P].
- **The squared error of a bin** is [ln(unfolded / true)]² / (today's reported uncertainty of ln)². No separate spread is added, because one run already contains it [B].
- **The true value** is the fake data's own, from the same split [P].
- **Today's reported uncertainty** is the one step 1 uses: in the sixteen cells the total at 135 MeV, in the two spectra version 2's at 139.57 MeV [J].
- **Set C** has all 34 bins [R, as the reader was told]. The result without the three thin bins is printed beside it and has no say [P].

**Step 1's own runs don't count here.** They all use the same training seed, and the reader wants a new start for each run [P, follows from B]. Step 1 itself, with its bars and its reading, stays as it is [J].

## If a bin has no value

"No value" means zero, negative or not a finite number. No run is repeated to get rid of it [B].

| Who has no value | What happens [B] |
|---|---|
| the new method | it fails, even if today's method has no value there either |
| only today's method | in that bin, truth and split it is given the new method's error |
| today's method or its copy, in the check | the one without a value is given the other's error; if neither has one, both errors are 0 in that bin |

The number of such bins is reported for every method, with truth, split and set [B].

## What else is fixed

- **One candidate only.** Step 1 sends on one method at most. If it fails, the other isn't tried [J].
- **The improved stable part is settled first,** under its own rules and without the kept truths. If it is rejected, both sides use today's [B].
- **Always six truths in the final test.** If a GENIE truth isn't free in time, the reserve truth replaces it, or the test waits [J].
- **Step 1 compares cleanly.** The reader warned that different stable parts would mix two effects [B]. In step 1 both sides have the same one, because the refinement of the data stays as it is [J].
- **Before the check is read,** only s and pass or fail are printed for each set, and the number of bins without a value: no bias and no ratio [P].
- **If the check fails in any set,** a new blind reader decides on a neutral question. Nobody here changes the 5% [the director, 24 December].

**The order [P]:** draw of the shapes → this text bound → dry job → main A and the check's 80 runs → the check is read → step 1 is read → the verdict's 40 runs, only after a pass.

## What the check can't show

- Two different methods vary more against each other than a method against its own copy. So the check can pass, and a good candidate can still fail on the 5% limit. One number exists: at GiBUU, 135 MeV, five splits, today's method against larger trees gave s = 1.1% in the sixteen cells [measured: FD-PRR readout, `9238f22b…`; bias alone, one fixed seed]. For the two spectra nothing is known [P].
- **The failure rule is strict.** The reader pointed out that if today's method sometimes has a bin without a value, an equally good new method could fail by chance. A change would have to come before anyone looks at a candidate [B]. The check's count will show whether this matters [P].

**Basis of the costs [P]:** 527 s for small trees and 1,404 s for larger ones with five iterations, eight at once on a node, measured at 135 MeV; ten iterations count twice.
