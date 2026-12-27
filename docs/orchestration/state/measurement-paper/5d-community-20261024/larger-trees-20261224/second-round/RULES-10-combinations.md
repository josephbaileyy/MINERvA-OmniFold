# 1 + 10 and 3 + 10: smooth fits with more columns. Definition and first tests

bias-plan, 27 December 2026. Final text for the director to bind; `review` read draft 2 and its points are in. Authorizes no run. Simulated data only. **Not for science, COVFIX, tune-generator or agy.**
Written before I opened the first round's stability results and before any first test of this round. It rests on `RULES-candidate-10.md` (`1e17ab85…`), and on `RULES-first-tests.md` (`b1b7b75b…`) with its addendum (`bf0245e7…`). What isn't changed here holds as written there. [E] = my estimate.

## 1. The methods

| method | what is added to candidate 10 |
|---|---|
| **1 + 10** | the first fit also gets the fifteen detector summaries |
| **3 + 10** | the missed-event fit and the last fit also get the four true quantities (number and kinetic energy of protons, number and energy of charged pions). The result is summed over them |

**How an added quantity enters,** the same for both:
- **A count** gets one function for each value: 1 at that value, 0 elsewhere. From the top down, a value with less than 1% of the weight is joined to the next lower one, and the joined weight counts from then on. If the lowest value is itself still below 1% at the end, it is joined to the next higher one. A value above all those seen belongs to the highest group.
- **Any other quantity** gets eight B-splines by candidate 10's rule for knots and ends. Its rule for "more than 5% at one single value" holds for each such value, and each of them also gets a function of its own, 1 there and 0 elsewhere.
- **"Weight" in the 1% and 5% rules** is that of the knots: detected events with `w_reco` in the first fit; all events that pass the truth selection, with `w_truth`, in the other two. The groups are computed once and written into the program.
- **Events without a stored particle** (at most 2% of the missed ones, by the control below) get 0 for all four added true quantities, as in candidate 3. So they count as events without protons and pions. Their number and weight are printed, also for the detected ones, which enter the last fit.
- **Products:** each of these functions times each of the eight functions of the available energy, reconstructed in the first fit and true in the other two. No products with the other four quantities, and none between two added quantities.
- **Knots, weights, penalty, steps and the end of a fit** are candidate 10's.

**Why only the available energy:** products with all five would make a run many times more expensive, and protons and pions change mostly how energy is shared out. That is a choice, made without a trial. It can miss a change that needs, for example, the number of protons together with p_T.

## 2. The first tests

- **Runs, 14 for each method:** tilt, GiBUU, NuWro, more protons and harder neutrons on splits 997000 and 997001 (10), the starting simulation (1), three controls (3). Today's method at harder neutrons is needed once for the round (2 runs), if the tests of 1 and 3 haven't made it.
- **Ruled out if one of these holds,** each method by itself:
  1. G is above 1.00 on the common set. The report also says whether it is at most 0.90.
  2. At more protons, or at harder neutrons, the error grows by more than 10% in any of the three sets.
  3. A bin has no value at one of the five truths, with candidate 10's exception.
- **A pass** means that the method goes on to the rounding test, and nothing more.
- **Which run:** both, whatever candidate 10's G is. Neither runs if candidate 10's program fails a control. 1 + 10 also needs what candidate 1 needs after a failure of D (`RULES-first-tests.md`, section 3). **If D failed at more protons, 1 + 10 isn't run:** candidate 1 may then run only together with 3, and this list has no 1 + 3 + 10.
- **All three share the family "smooth fits in the loop",** so at most one of 10, 1 + 10 and 3 + 10 can be judged. **Which one is not a new rule:** it follows from the bound ranking, `blind-answer-4.md`, point 2, with step 3 as `blind-answer-6.md` changed it. Among the methods that pass their first test, the list goes by G, smallest first. It skips any method that fails the rounding test or shares a family with one already taken. These three are reached in the order of G. The first that isn't skipped is taken, and the other two then fall out. The other families count both ways: 1 + 10 is skipped if a method of "detector information" was taken before it, and once taken it skips 1, 2, 4 and 1 + 3. 3 + 10 is skipped if a method of "more true quantities in the last fit" was taken before it, and once taken it skips 3 and 1 + 3.

**Controls.** One that fails voids the test.
- Candidate 10's, with these fits. Its run in reverse order from other starting numbers is made for each method.
- **Nothing else has changed:** with all added functions set to 0, the result equals candidate 10's at GiBUU, split 997000, to within one millionth in every bin.
- **The columns arrive:** in every fit, each added column is compared with the file at the same events, by checksum.
- **For 3 + 10,** at least 98% of the missed events have a stored particle. Otherwise it isn't run, and the director is told.

**Printed, no rule:** as for candidate 10; each method against 10 and against 1 or 3 alone.

**Price [E]:** 1 + 10: 2 to 6 node-hours, cap 7. 3 + 10: 1 to 3, cap 4. The first fit of 1 + 10 has about 1,870 columns instead of 681, so it costs 7 to 8 times as much (`review`'s estimate). The first run is timed before the others start. If the cap wouldn't be enough, nothing more runs and the director decides.

## 3. Who and when [E]
Codex adds the columns to candidate 10's program, `review` reads it, `loop-tests` runs it. After candidate 10's first test, about 15 to 20 January, and in any case before entry closes on 2 February.
