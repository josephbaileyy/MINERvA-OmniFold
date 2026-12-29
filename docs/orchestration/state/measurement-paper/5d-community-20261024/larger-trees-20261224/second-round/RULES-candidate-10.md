# Candidate 10, smooth fits with one best solution: definition and first test

bias-plan, 27 December 2026. Final text for the director to bind; authorizes no run. `loop-tests` read draft 1 and `review` draft 2, and their points are in. Simulated data only. **Not for science, COVFIX, tune-generator or agy.**
It rests on `RULES-first-tests.md` (`b1b7b75b…`) with its addendum (`bf0245e7…`), whose words, common set, reference and G hold here. I wrote it before opening the first round's stability results and before any first test of this round. [E] = my estimate.

## 1. The method

**The loop is today's** (`omnifold_nn_core.py`, `omnifold_loop`): five quantities, five iterations, three fits in each. Only the fits and the treatment of the background change.

| fit | today | candidate 10 |
|---|---|---|
| **first:** data against simulation, reconstructed quantities | trees, classifier | logistic regression on fixed smooth functions |
| **missed events:** learns the factor that the first fit of *this* iteration gave to the detected events, from their true quantities. The loop then multiplies it by the previous weight, as today | trees, regression; each event counts once | the same functions, each event counts once. Loss: e^f − t·f, with t the factor (Poisson) |
| **last:** the simulation with its new weights against the same simulation without | trees, classifier | logistic regression on the same functions |
| **background** | subtracted; a separate tree fit then makes negative weights positive | the simulated background events join the simulated side of the first fit. Their weights are the same in every iteration, and they get no factor. Nothing is subtracted, and that tree fit falls away |

**The factor is e^f in all three fits,** directly: no way through a probability, and no cut.

**The functions**
- **For each quantity** the eight cubic B-splines with four inner knots and both ends repeated four times. Between the ends they add up to 1.
- **Inner knots:** the weighted 20, 40, 60 and 80% points of the whole simulation file. **Ends:** the 0.1 and 99.9% points. Beyond an end the functions keep their value there. An undefined q3 or W counts as the lower end.
- **Two sets of knots:** the first fit uses reconstructed values of all detected events, weighted with `w_reco`. The missed-event fit and the last fit share knots from true values of all events that pass the truth selection, weighted with `w_truth`.
- **They are computed once,** rounded to four significant digits and written into the program.
- **If more than 5% of the weight lies at one single value,** the six points are taken from the other events. If two of them are then still equal, the program isn't run and the director decides.
- **The fit's numbers:** all products of the functions of two different quantities (640), the 40 functions themselves, and a constant: 681. No products of three. Only 526 are independent, because the eight functions of a quantity add up to 1. The penalty fixes the other 155.

**The loss** is the sum over the events divided by the sum of the weights of both sides; in the missed-event fit, by the number of events. Added to it is 10⁻⁶ / 2 times the sum of the squares of all numbers except the constant. For what the events can tell, this matters only where a function sees less than about a hundred-thousandth of them.

**Finding the solution**
- Newton steps with the full matrix, in double precision. In the first iteration each fit starts from zero, later from its solution in the iteration before.
- A step is halved if the loss grows by more than 10⁻¹² of its value or isn't a finite number. If that is still so after 30 halvings, the run stops. The margin is there because, close to the solution, a good step changes the loss by less than its rounding error.
- A fit ends when the largest component of the gradient is below 10⁻¹². One that doesn't get there in 50 steps stops the run.
- There is no random number, no early end and no choice from the data.
- The functions are built in blocks of events, because all of them together would need about 90 GB. The last fit uses each event once, with both of its weights.

**Why one solution:** both losses are convex when no event weight is negative, and the penalty makes them strictly so. The program stops if it meets a negative weight.

**These numbers are choices, not results:** eight functions, products of two, 10⁻⁶. They are fixed here without a trial on any truth. Another value is a new method.

## 2. The first test

- **Runs, 11:** tilt, GiBUU, NuWro and more protons on splits 997000 and 997001 (8), the starting simulation (1), and two controls (2).
- **Ruled out if one of these holds:**
  1. G is above 1.00 on the common set. The report also says whether it is at most 0.90.
  2. At more protons the error grows by more than 10% in any of the three sets.
  3. A bin has no value at one of the four truths. If only today's method has none there, that bin gets the change's error in both.
- **A pass** means that the candidate goes on to the rounding test. Nothing more: the truths have been used before.

**Controls.** One that fails voids the test.
- **Inputs:** D's controls 1 and 6 (checksums; more protons keeps every fine cell's total).
- **Same loop:** at GiBUU, split 997000, today's method through the new program equals D's stored run bit for bit.
- **One solution:** at the same truth and split, candidate 10 runs again with the events in reverse order, and every fit starts from other numbers (normal, mean 0, width 0.1, seed 1). No bin of the three sets may move by more than one millionth of its value.
- **The right loss:** separate code, by another author than the fit's, computes the gradient of every fit from its stored numbers and the events. Its largest component must be below 10⁻¹⁰.
- **Made-up events** whose weights are exactly e^f, with f made of these functions: each of the three fits finds f to within 0.01 (rms over the events). It can't be exact, because the penalty shifts the solution a little.

**Printed, no rule:** each truth, set and split; the starting simulation; the smallest and largest factor given to missed events, because where no detected event lies the functions continue on their own; the last fit alone when it gets the true weights at the tilt and at GiBUU, which shows how stiff the functions are (2 fits); steps, halvings, last gradient, time and memory of every fit. The last gradient shows how far 10⁻¹² is from the rounding of the sums with this many events.

**What it can't show:** the fake data have no background, so its new treatment is seen first in the rounding test. Nothing here says that the method is stable; the control with other starting numbers only checks the program.

**Price [E]:** 0.5 to 1.5 node-hours, from a trial of `loop-tests` with one fit on 200,000 made-up events (about 48 core-seconds per million events and pass; 4 to 5 steps from zero). The first run is timed before the others start. Cap 2.

## 3. Who and when [E]

Codex writes the program, review reads it, `loop-tests` runs it. `estimators` writes the rounding test, the same for every method. Program 8 January, first test 12 January, rounding test after that. The combinations 1 + 10 and 3 + 10 take these fits unchanged and add their columns; how the extra columns enter is fixed in their own rules before their first tests.
