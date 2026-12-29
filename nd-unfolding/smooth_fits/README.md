# Smooth fits with one best solution (candidate 10)

The method that section 1 of `RULES-candidate-10.md` (`1e17ab85…`) defines, with the five places that `blind-answer-7.md` (`33d41078…`) settles. Both lie in `docs/orchestration/state/measurement-paper/5d-community-20261024/larger-trees-20261224/second-round/`. Works on arrays, for simulated data only. It authorizes no run and holds no result.

| file | what it does |
|---|---|
| `smooth_fits.py` | the knots, the 681 functions, the three fits, the loop |
| `test_smooth_fits.py` | 19 tests on made-up events: `python3 -B test_smooth_fits.py`, a few seconds |

**Who wrote it:** Codex, on 28 December 2026. bias-plan put in the answers to question 7 on 29 December. So neither may write the control that computes the fits' gradients again.

**The five places.** Only the fifth is settled by the rules' own text; 1 to 4 are the reader's choices.

| | what the program does | test |
|---|---|---|
| **1** | a percentage point is the smallest value at which the summed weight reaches the share | `test_answer_1_…` |
| **2** | undefined q3 or W is left out of the points; in a fit such an event has the functions' values at the lower end | `test_answer_2_…` |
| **3** | every single value with more than 5% of the weight of the events with a defined value is left out, found once and before rounding. "Equal" is always checked after rounding | `test_answer_3_…` (two) |
| **4** | without missed events the missed-event fit runs and its result isn't used. A fit that doesn't converge still stops the run. No weight depends on this choice | `test_answer_4_…` |
| **5** | a step may raise the loss by 10⁻¹² of its size, whatever its sign | `test_halving_margin_and_30_halving_stop` |

**Two more stops,** added on 29 December after Codex had read the merged program. The rules don't name them, and they change no result of a fit that has a solution. A fit stops with an error if one of its sides has no weight (then no finite solution exists), or if a factor comes out as zero or infinite.

**For the caller:** undefined means NaN here. The event file writes -9999 instead, so the program of the runs must convert it first.
