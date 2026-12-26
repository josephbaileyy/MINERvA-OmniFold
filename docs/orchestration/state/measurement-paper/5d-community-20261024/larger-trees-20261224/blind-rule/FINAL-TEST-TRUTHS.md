# The truths of the final test

**By** bias-plan, 25 December 2026, for the director. **This text authorizes nothing.** Simulated data only.

**What it replaces.** `RULE-APPLICATION.md` stays as it is bound, because `nd-unfolding/larger_trees/rule_probe.py` checks its checksum. Two places in it no longer hold and are replaced by this text:
- in the table, the final test's truths, "all six kept truths";
- under "What else is fixed", the point "Always six truths in the final test".

Everything else there stays, and so does the rule.

**Why.** The two GENIE models planned as kept truths are reserved for the check of the final uncertainties. That check comes after the final test, so they aren't free for it. The reader who wrote the rule decided what takes their place, on a neutral question and without knowing any of our results. The director bound the answer unchanged on 24 December.

**The answer's checksum:** `c7bdc01add5d0330219904f36a746a5836abe855ba44c07a7600908db7d64dde`. The answer itself isn't in this repository. **[C]** marks what comes from it, shortened; **[D]** marks the director's decisions and **[P]** bias-plan's.

## Which truths

| truths | role |
|---|---|
| **four kept shapes:** step 1's two held-back shapes and the two of `KEPT-SHAPES.md` | they count: they enter G, U and R, each with weight one [C] |
| **two complete models used earlier: GiBUU and NuWro** [D] | guard only: the rule's limit on single truths must hold at each. They don't enter G, U or R [C] |

- **No unused complete model.** The answer would have let one count like each shape, if it were ready on the day the method is frozen. The test is planned without one [D]. No other truth takes its place, and the limits stay the same [C].
- **The two GENIE models stay closed** until the check of the final uncertainties [C].
- **The guard:** if the chosen method and today's have already been compared at GiBUU or NuWro with the same stable part and number of splits, that result stands. Otherwise both are run there once. If a limit fails, today's method stays [C].
- **If a shape isn't ready,** the test waits for it [C].
- **Once the test has started,** no truth is added, removed or exchanged [C].
- **If a shape turns out to have been used** before the test starts, it is replaced as `KEPT-SHAPES.md` says for its two. For step 1's two, somebody who hasn't seen the development results replaces it with an unused shape that changes the same observables [C].
- **If too many shapes are weak:** `KEPT-SHAPES.md` stops the test before it starts if fewer than three of the four counting shapes reach half of the intended size. What happens then goes to the blind reader as a neutral question [D].
- **Number of runs:** 120, as before: six truths, two methods, ten splits [P].

**Related to truths that were used.** `KEPT-SHAPES.md` names two of step 1's shapes. `review` found relatives of two shapes in its own list. It found none of the seven in an older test, though closed folders were not searched. So none leaves the list. If one of these two is drawn, the final report names its relative:

| shape | relative that was used | how it differs |
|---|---|---|
| `prod_eavail_q3` | `D3_p0.35` and `D3_m0.35` of the point-cloud campaign | a cut exponential in the ratio of available energy to q3 |
| `prod_eavail_w` | `W2` | the ratio of two GENIE predictions in available energy and W |

## What the report must say

In the reader's words [C]:
1. "Six unused truths were planned, two of them complete models. Those two were reserved for the check of the final uncertainties, so the list was changed before the test began."
2. "All truths are the same simulated events with new weights. The test can't show what happens if the detector simulation is wrong, or where the starting simulation has few or no events."
3. "The bounds U cover the random splits, not the choice of truths. A few chosen truths do not represent all possible ones."
4. "The two complete models used earlier served only as a guard against harm. They do not confirm the gain."
5. "The second study checks the uncertainties of the chosen method. It does not show that this method is better than the other."
6. "The gain was confirmed only for changes of one or two of the five quantities. It was not confirmed on an unused complete model." This one also goes wherever the gain is quoted.

**And a table** with both methods' error for every truth and set, the guard included, and G calculated again with each counting truth left out in turn. The values calculated again don't affect the verdict [C].
