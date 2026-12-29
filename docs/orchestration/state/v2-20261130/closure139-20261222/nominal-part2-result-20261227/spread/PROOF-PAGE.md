# The proving run: data only, then simulation only

By loop-tests, for the director. Draft 1, not bound. It authorizes nothing. Closed to COVFIX, tune-generator, data-truth and bias-plan, like ANSWER.md.

**Question.** At 139.57 MeV the 100 resamplings scatter more than the 40 pseudo-experiments. Is that the count fluctuation of the resampled simulation, as the formula found afterwards says?

## 1. Runs

Candidate R, corrected code, settings and inputs of the second part. Only what is resampled changes:
- **Data only:** the observed events and the background template get new Poisson counts; the simulation keeps its weights.
- **Simulation only:** the other way round.

On pseudo-experiment 819000 both use the seeds 819001 to 819100 of the existing 100. Each part then repeats exactly the random numbers that it had there.

## 2. Predictions and limits, fixed before the run

For each of the 153 quantities; the median decides. Me is M times e, from `prediction.json` (96a2b5a2).

| comparison | prediction | the formula is refuted if the median is |
|---|---|---|
| **S:** spread, simulation only / √(2Me) | 1.00 | below 0.90 or above 1.10 |
| **D:** spread, data only / spread of the 100 at 135 MeV | 0.86 to 1.00 | below 0.77 or above 1.10 |
| **V:** (variance, data only + variance, simulation only) / variance of the existing 100 | 1.00 | below 0.80 or above 1.20 |

- **S decides about the cause.** If S fails, the formula is wrong, even if D and V hold. If S holds and D or V fails, the simulation's part is right, but something else is in the 100.
- **Reasons for the limits:** each is about three standard deviations of the median or wider: about 0.07 for S, 0.10 for D and 0.20 for V [estimates, scaled from the correlations of the 40]. S gets 0.10, because the formula treats a quantity as one cell.
- **Why D has a range:** the 135 MeV spread also contains the simulation's part as far as the trees follow it. If they follow it like the data, D is 0.86; if not at all, 1.00.
- **A rival that S can reject:** a fuller formula, in which the trees follow the simulation as strongly as the data, gives S = 0.84. It already fits the existing 100 worse: measured / formula has a median of 1.15, against 0.97 for the simple one.
- **Printed without a rule:** the sixteen cells, every quantity, and S in the 110 quantities where the simulation's part should be more than half of the variance.
- **V isn't independent:** the formula was found on those 100. S and D are new.

## 3. A second pseudo-experiment

I recommend it: S on a new one is the only test that shares nothing with the numbers behind the formula. 50 resamplings of each kind are enough for S (three standard deviations of the median: about 0.10) and nearly enough for D. There is no V, because no joint resamplings exist there. The same limits must hold on both. Its seeds are chosen after a search of main, open requests and bound packages.

| | resamplings | node-hours [E] |
|---|---|---|
| one pseudo-experiment | 100 + 100 | 2.2 |
| **two (recommended)** | the same, and 50 + 50 on a second | **3.5** |
| two, both in full | 200 + 200 | 4.3 |

Scaled from 26 minutes for eight lines of five resamplings, side by side on one node. ANSWER.md said 2.6 for one, from 1.3 per 100; one job of five full rounds needs less.

**Files:** each job packs its products into one archive with a list of checksums. Nothing is deleted in that job; deleting the single files is a step of its own, after a checked copy is at home.
**Still to write:** the program has no switch for one part alone. It needs a small wrapper with tests (both parts switched on must repeat an existing resampling bit for bit), then review's read, form, fence and signature. It runs after the loop test's jobs and after anything for the release.

## 4. Does the term belong in the uncertainty? The run can't settle this

**For.** The result is the simulation's true count times the average fitted weight. Where the trees respond weakly, that weight hardly corrects a fluctuation of the count, so the result inherits it. Another simulation of the same size would give a result that differs by about this much. Our simulation is finite, and nothing else in the uncertainty covers this. Leaving the term out would claim that the count is exact.

**Against, as strongly as I can put it.**
1. *It isn't an uncertainty of the measurement.* If the experiment were repeated with our one simulation, the results wouldn't scatter by it. It's a fixed offset, unknown but the same each time. Our own 40 show this: they scatter less than the quoted uncertainty, so intervals built from it cover too often.
2. *It sits in the starting shape.* Weak response means that the result there is mostly the simulation's own prediction. The honest uncertainty is then how wrong that prediction can be, which is the model uncertainty and much larger. Adding the simulation's noise under the name "statistical" makes a number that is mostly assumed look measured.
3. *It depends on our choice.* A larger simulation, or a smooth starting shape, would remove it without any new data.

**My view:** keep it, but don't call it the data's statistical uncertainty. Point 1 is right about repeated data, but the reader wants the distance to the truth, and there an unknown fixed offset counts. Points 2 and 3 are reasons to show it as a part of its own, "size of the simulation", and to say where the result rests on the starting shape. Coverage tests should then compare the 40 with the data's part alone, or draw a new simulation each time.
**What would change my view:** if the model uncertainty already contained this noise, it would be counted twice. I haven't checked that.

## 5. What I knew

Everything in ANSWER.md, including the measured spreads at both masses. The limits were chosen with that knowledge. The parts themselves have never been calculated.
