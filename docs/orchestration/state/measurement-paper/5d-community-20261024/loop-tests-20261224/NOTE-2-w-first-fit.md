# Note 2 (draft 1): is anything lost if measured W is left out of the first fit?

**By** loop-tests, 25 December 2026, for the director. A small extra test beside DECLARATION.md (sha256 `89884156b7b750d6241990b9c086c191096ddf81eda341a955445c0a7134c2a2`), which stays unchanged. **It authorizes nothing** until the director has bound its text.
Simulated truths only, all of them used before. **[M]** = measured, **[E]** = my estimate.

## 1. This was already tested once, for the sixteen cells

FD-PRR did it in November at 135 MeV: its setting "O4r" leaves W out of the first fit only, with everything else as today. It covers twelve truths, one split and noise-free fake data with background. The note already uses the result: dropping W changed the retained part of the starting simulation by less than 0.03.

From its committed readout I calculated the errors in units of the 135 MeV uncertainty that the declaration uses, rms over the sixteen cells [M, `basis/prr_w.py`]:

| truth | error today | error without W | ratio | shift between the two results |
|---|---|---|---|---|
| tilt | 0.737 | 0.725 | 0.98 | 0.037 |
| GiBUU | 1.594 | 1.620 | 1.02 | 0.033 |
| NuWro | 0.522 | 0.534 | 1.02 | 0.035 |
| all twelve | 0.012 to 1.594 | 0.012 to 1.620 | 0.96 to 1.09 | 0.003 to 0.048 |

**So in the sixteen cells the answer is known:** leaving W out moves the result by at most 0.05 of the uncertainty (rms); the largest shift of a single cell is 0.11.

**Not known:**
- the two spectra, above all (E_avail, W), where W could matter most. The sixteen cells have only two W ranges, split at 1.8 GeV
- version 2, at 139.57 MeV
- whether the shift is larger than what rounding alone does. No rounding repeats belong to that study

## 2. Runs

Version 2's loop with noise-free fake data and background, five iterations, the usual training seed. Truths: tilt, GiBUU, NuWro. Splits: 997000 and 997001.

| runs | number |
|---|---|
| **without W:** the first fit gets four measured quantities, for simulation and fake data, in all five iterations | 6 |
| **rounding repeat:** today's method; every coordinate is moved at random by at most half of its last float32 digit, and values on a bin edge stay (`s5p_numerics.jittered`, seed 1) | 6 |
| the same with seed 2, first split only | 3 |
| control: this test's program with all five quantities, GiBUU, first split | 1 |
| **new runs** | **16** |

- **Reference:** the six runs of today's method that my other jobs make anyway. This job reads them at NERSC by their sha256.
- **What keeps W:** true W stays in the last fit and in the fit for missed events. The fit that removes the background before the loop also keeps measured W, as in FD-PRR. So the fake data's weights are identical with and without W, and only the first fit differs.

## 3. What counts as "no difference"

Both numbers are taken in each of the declaration's three sets: sixteen cells, (E_avail, W) with 42 bins, (E_avail, q3) with 34.
- **Shift S:** ln(result without W / result today) in units of the uncertainty, as rms over the set's bins, the three truths and the two splits. **S_round** is the same for the rounding repeats; seeds are averaged as squares first.
- **Error ratio Q:** error without W / error today. Errors are as in the declaration: pooled over the three truths as root mean square, not counted below 0.2, and averaged over the two splits as logs.

| outcome | condition | what it means for the sentence "measured W adds nothing" |
|---|---|---|
| **1. no difference** | S is at most 1.5 × S_round in every set | it holds for the first fit |
| **2. a difference too small to matter** | not 1; S is at most 0.1, and Q lies between 0.95 and 1.05, in every set | it should say "almost nothing" and give the largest S |
| **3. W matters** | anything else | it has to change; the report names the sets and says if the error grows or falls |

- **1.5:** the shift without W contains the rounding shift anyway, and S_round rests on nine runs. I expect it to be uncertain by about 20% [E].
- **0.1:** a shift of 0.1 uncertainties, added in squares, would make the uncertainty 0.5% larger.
- **5%:** the bound rule's limit per set for a new method.
- **I had seen section 1's numbers when I chose these limits.** The sixteen cells will therefore most likely meet outcome 2's limits; the two spectra are open.
- **What I expect [E]:** outcome 2. Earlier rounding shifts were 0.01% at the starting simulation and 0.07% at GiBUU (medians, other bins, 135 MeV) [M]. Trees that lack a column also choose other cuts, and that alone should move the result by more than rounding does.
- **Printed, without a rule:** S and Q for each truth, split and set; the largest shift of a single bin; how much the error differs between the two splits.
- **A bin without a value** (zero, negative or not finite) in a run without W gives outcome 3; in a reference or rounding run, no result.

## 4. Controls

A failed control means no result.
1. The inputs and the six reference runs match their sha256.
2. The control run equals the reference bit for bit.
3. Read back from the fits: four columns in every first fit without W, five in all others; trees, leaves and seeds as today.
4. The fake data's weights without W equal the reference's bit for bit.
5. A rounding repeat moves no event into another bin.
6. The reader is tested on made-up files, with each limit of section 3 tried on both sides.

One unchanged repeat after a technical failure, on its own signed line. If a run is still missing, there is no result.

## 5. Where, when, price

- **At NERSC, as a job of its own after `loop_trees`,** with its own form, plan line, fence and signature. On this computer one run after the other would take about half a day [E].
- **Price:** two rounds of eight, each at most about 11 minutes [M, 135 MeV: 550 to 674 s for FD-PRR's runs without W], plus the start: **about 0.4 node-hours, cap 0.6** [E]. Two connections: one to submit, one to fetch about 25 MB [E].
- **The bound declaration, its 86 runs and both finished packages stay as they are.** This test gets its own small program and its own reader.
- **Its reader runs only after the one read of the other tests,** because it shows today's errors at the same truths.

| when | what |
|---|---|
| 27 December | the director binds this text |
| 29 December, 18:00Z | code and tests to `review`, after #2943 and #2947 in its order |
| 1 January, 18:00Z | review's answer, form to cov2d |
| 2 January | job, if `loop_trees` is done |
| 3 January, 18:00Z | result with the others |

**If any step is late, this test waits** and reports by 6 January. Version 2 and my other jobs go first.

## 6. What it can't show

- Whether W is useless in the other two fits. They use **true** W, and this test leaves that in. FD-PRR also left W out of all three fits: the shift at GiBUU was then 0.28 instead of 0.03, and the error at NuWro grew by 13% instead of 2% [M, `basis/prr_w.txt`].
- That measured W carries no information. That follows from how it is calculated, not from this test. The test asks whether today's small trees make use of having it ready-made.
- Anything about noise, real data, larger trees or networks.
