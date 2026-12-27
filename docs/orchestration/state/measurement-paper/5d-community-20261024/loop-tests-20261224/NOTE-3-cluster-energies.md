# Note 3: test D stopped at a check of the cluster energies. A proposal

**By** loop-tests, 26 December 2026, for the director. It authorizes nothing. DECLARATION.md (sha256 `89884156b7b750d6241990b9c086c191096ddf81eda341a955445c0a7134c2a2`) stays unchanged. No result of any test has been read.
**[M]** = measured, **[E]** = my estimate.

## 1. What happened

The first job (63932442, 26 December) wrote for test D: "a cluster's energy is negative or not finite" [M]. Test D's one run in that job didn't start, and as things stand its other 23 won't either. The other tests go on: their 8 runs ended and passed their controls.

- **The events are the right ones.** The program compares them with the event file first and stops there if they differ. It got past that point, so control 3 as the declaration words it has passed. This follows from the order in the program; the log has no line of its own for it.
- **What stopped D is an extra check of mine** in `lp_prep.py`. It allows no single bad value among the twelve places of 32.8 million events.
- **Not known:** how many such values there are, and whether they are negative or undefined. The program stops at the first block of two million events that has one.
- **Earlier work:** the September count found no negative energy in 1.2 million events of a later file of the same kind [M, `DATA_AND_SCORING_RECOVERY-20260922.md`, section 3.6]; it didn't count undefined ones. The network studies set undefined cluster values to zero, which means "no cluster" (`FULL_EVENT_FEATURE_CONTRACT.md`). So I expect a few undefined values [E].

## 2. The rule I propose, fixed before anyone has counted

1. A stored cluster whose energy is negative or not finite **counts as not there**: it adds nothing to the energy sum or to the number of clusters.
2. This holds only if **at most 1 in 1,000 detected events** has such a cluster. Otherwise D stays stopped, and I come back with the counts.
3. The numbers of negative values, of undefined values and of detected events that have one are printed before D's runs start, and stand in the report.
4. Everything else stays as strict as it is: the file's sha256, the same events, the order of falling energy (checked after point 1), the shape.

**Why 1 in 1,000:** D's limits are 10%. I don't expect wrong sums in so few events to move the result by a noticeable part of that [E].

## 3. How it would run

`loop_trees` repeats the preparation before its runs, with the corrected program. Its job script is being sent along anyway, because of the fault with `xargs`.

- **If the preparation passes,** `loop_trees` runs all 61 runs and also the one that the first job left out. The mark `NO-D` is renamed, not deleted, and the left-out run gets its line in the first job's list of checksums, with the old list kept beside it. The reader needs that line; the reader itself stays as it is.
- **If it doesn't pass,** `NO-D` stays and the job makes the 38 runs of the other tests, as now.
- **Time:** about 1.3 hours with D and 0.8 without [E, from the first job's times]. 1.3 is too close to the job's limit of 1:30. So `loop_trees` gets 2:00 and `loop_nets`, which needs about 0.8 hours, gets 1:30 instead of 2:00. **The sum of the limits stays at 4.5 node-hours**, and the expected total is about 2.6.
- No further job, no further connection.

**The alternative** is a job of its own for D. It would keep the other tests apart from the repair, but needs a package, a form and two connections more, and the reader wouldn't accept its list without a change.

## 4. Who else uses this file

Candidate 1 of bias-plan's second round makes its summaries from the same clusters. It needs a rule for these values too.
