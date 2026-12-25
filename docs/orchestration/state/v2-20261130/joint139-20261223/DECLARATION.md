# JOINT-139 (DRAFT 3): do the five generators describe the data at 139.57 MeV, in all five observables together?

**By** tier3-design, 2026-12-23, for the director's binding. Read at main 84799fa39. Nothing in it has been computed, except the error rate in section 5.
**Bound in two steps.** This text fixes every rule. The numbers it needs from simulation go into `FREEZE.json` (section 6), which is bound before the first power or calibration job is submitted.
**It builds on** `FIRST-RULES.md` beside this file (settled by the director, 2026-12-22) and on the 135 MeV design, `docs/orchestration/state/s5p/contract-amendment-5` to `-8`. What this text doesn't change stays as amendments 7 and 8 have it. An outside reader who had seen no 139.57 MeV value read the first two drafts. This one answers both reports. Where this text and amendment 7 or 8 differ, this text holds. That includes their sentences that a p-value "stays valid" at the B reached, and the second try after the cost limit.

**CANNOT AUTHORIZE:** a job, a copy or any NERSC contact; a sentence in the paper; any change to the measurement or its covariance.

## 1. What was known when this was written

- **The 135 MeV outcome:** all ten tests reject their generator, nine of them with no simulated experiment beyond the data (`RECORD-20261005-s5p-joint-5d-inference-result.md`). A reviewer's typical data-to-generator differences per cell at 135 MeV are also on record (amendment 8).
- **At 139.57 MeV:** no joint statistic and no p-value exists. The author was shown 139.57 MeV central values of the five-observable result, in some of the sixteen reporting cells, at 2026-12-22T03:36Z. All the rules here were written after that: rules 1 to 3 on 22 December, the rest on 22 and 23 December. The rules that came from an outside reader's findings are the versions, the frozen shift and the running rules.
- **Version 2's numbers:** not open on 2026-12-23. If they are open when this is bound, the binding line says so.
- So these tests are not blind. The author chose no rule for the answer it gives, but the dates can't prove that.
- **Not an independent confirmation.** The data events are the same as at 135 MeV. The two sets of p-values are never combined, and their difference is never read as the effect of the pion mass.

## 2. The question

For each generator G, the hypothesis is the one that the simulated experiments follow: the cross section of the ratio file for G. It has G's integral in every test cell. Inside a test cell it has G's value in each fine bin with enough simulated events, and a shared remainder in the others. Inside a fine bin it has MnvTune v1's shape. For MnvTune, the hypothesis is the simulation itself.

- **Generators:** MnvTune v1, GENIE 2.12.10, GENIE 2.12.10 with MEC, NuWro 21.09, GiBUU 2019.
- **Two tests each:** total (size and shape), and shape only. That is one family of ten, whatever happens to any of them.
- **Statistic:** T = r' W^-1 r, with r the result minus the prediction in the test cells. W = V + the prediction's own simulation variance. V sets how sensitive the test is. The p-value comes only from simulated experiments.
- **Shape only:** the result and the prediction are each divided by their own sum over the test cells, W is carried through that division, and one cell is dropped because the sum is fixed (`stat_shape`). It is calibrated at the hypothesis's own total rate, so it isn't fully independent of the rate.
- **GiBUU** is tested only in cells with p_parallel below 6 GeV/c, because its sample stops near 20 GeV of neutrino energy.

## 3. What changes from 135 MeV

| | 135 MeV | now |
|---|---|---|
| available energy | 135 MeV per charged pion | 139.57 MeV, in data, simulation, background and all five generators |
| flux versions | 100, equal chance | the same 100, drawn with the constraint weights (rule 1) |
| test cells | 109 | the same edges and the same rule, applied to the 139.57 MeV simulation (rule 2) |
| factor on the fine-bin step | 2 for all | the larger of 2 and r/(1-r), per generator (rule 3) |
| r of 1 or more | no rule | no claim |
| the two shifts of the simulated experiments | one at a time, at their ends | together, and at points in between (below) |
| direction of the half-simulation shift | worked out again at every look | worked out once, from the setup, and frozen |
| spread pilot | one detector term missing | the same random draws as the calibration |
| experiments lost to the time limit | left out, recovered later | every batch that is used has all its experiments (section 5) |
| who sees p-values during the run | open in the status files | nobody (section 5) |
| order of the batches | one queue per generator, side by side | rounds in a fixed order (section 4) |

**Which way this pushes is not known in advance.** At the same shift and factor, extra versions can only raise a test's own p-value. But a larger factor moves the points that are tried, and that can lower it. A change in one test can also change the order of the ten, and so the outcome of another.

**The cell rule:** a cell is tested if both its expected reconstructed signal and its true weight, at the data's exposure, are at least 1000. This is `s5c_partition.py`'s scan of all 243 cells, simulation only.

**Fixed by formula, so that no choice is left:**
- **Steps:** d1 = fine minus merged by 2. d2 = merged by 2 minus merged by 4. Each is the difference of two noise-free results made with the full simulation, in the test cells.
- **Merged edges:** every second or fourth fine edge, plus every edge of the test cells (`s5p_truths.merged_edges`).
- **r** = sqrt(d1' W^-1 d1) / sqrt(d2' W^-1 d2), with that generator's frozen W and test cells in both. The same r serves its total and its shape test. If the second size is zero, that counts as r of 1 or more. A size that is not finite is a fault in the setup, and goes to the director. Both sizes are printed.
- **If r is 1 or more,** the generator is not calibrated, and it gets no power runs. Its two tests stay in the family with p = 1 and the state "no claim".
- **The factor assumes** that with every further halving of the bins, the step is at most r times the one before. Two steps can't prove that. So it is a scale for a sensitivity check, not a bound.
- **MnvTune has no such step,** because its hypothesis is the simulation itself. It has no r and no factor.
- **Half-simulation shift:** S = m u. u is the direction of b, scaled to size 1 in W, where b is the mean of that generator's 16 noise-free half-simulation results minus its prediction. m = max(a + 2 se, 0), with a and se the mean and standard error over the 16 pairs of (half minus quarter)' W^-1 u. If b is zero, S is zero. S is a frozen vector. It is a set scale along one direction, not a bound on the whole difference between half and full simulation.
- **The claim p-value is the largest over 15 versions** of the simulated experiments, each shifted by c S + k F d1: c = 0, 1/2 and 1, and k = -1, -1/2, 0, 1/2 and 1, with F the factor. MnvTune has the three versions with c only.
- **Factor 3, report only:** where F is below 3, the whole family of ten is judged again, from the same experiments, with 3 in place of F at every point ("replace", as ruled for 135 MeV). The other generators and MnvTune keep their versions. A rejection is called robust only if it is rejected there too. Where F is 3 or more, the report says "judged at F" instead.

## 4. Experiments, seeds and cost

| step | simulated experiments | seeds |
|---|---|---|
| spread pilot, MnvTune | 200 | 2150000 to 2150199 |
| half and quarter simulation, five generators | 16 pairs each | 2170000 + 100 i to +15, the same seed for both halves of a pair |
| noise-free fits: fine, merged by 2, merged by 4, four generators | 12 fits | none |
| calibration | up to 1999 for each generator: nine batches of 200, then one of 199 | 2200000 + 20000 i, then upwards without gaps |
| power, P1 to P3 at amplitude 1, at MnvTune and at GENIE | 200 each, 1200 in all | 2451000 + 10000 j, to +199 |

- i = 0 MnvTune, 1 GENIE, 2 GENIE with MEC, 3 NuWro, 4 GiBUU. j = 0 to 5: P1 to P3 at MnvTune, then at GENIE.
- **Prediction's simulation error** (`surrogate_seed0`): 2700000 + 20000 i for calibration, 2951000 + 10000 j for power. The estimator seed is 42 throughout. The split of the simulation follows from the experiment's seed.
- **Why new seeds:** the old ones would repeat nearly the same random draws, and those have already been judged once.
- **cov2d searched main for clashes on 2026-12-23** (e559500c5a81c5627a1228eb38ef6fba44ec1af2) and found none. The files of closed studies, folders with version 2 values, NERSC folders and other clones were not searched. A new range after binding needs the director.
- **Cost, from 135 MeV:** 207.899 node-hours for about 8,400 experiments, so 0.025 each. The setup needs about 8.8. Calibration and power need about 180 if every generator stops after 1,200, and 280 if none stops early.
- **Limits (director, 2026-12-23): 12 node-hours for the setup, 240 for calibration and power.** The run then has room for about 1,680 experiments per generator on average. Every charge counts, those of failed and repeated jobs included.
- **Fixed order:** power first, P1 to P3 at MnvTune and then at GENIE. Then calibration in rounds. A round is one batch for each generator that is still running, in the order i = 0 to 4. The batches of a round may run side by side. The next round starts when every batch of this one is complete and judged, or its generator is closed (section 5).
- **Before each round,** the program estimates the cost: number of experiments x 1.15 x mean charge. The mean charge is everything charged for calibration so far, failed and repeated jobs included, divided by the experiments that passed. Before the first round, power's numbers are used. If the charges so far plus the estimate pass 240, the round doesn't start, and every generator still running stops there. No smaller round is made up, and there is no second try.
- **If the charges reach 240 during a round or during power,** no new job starts, repeats included. Jobs already running finish, so the total can pass 240 by what they cost. The excess is reported. Complete batches are judged, incomplete ones are not used.
- **Nobody changes the limits after power has started.**

## 5. Running it

- **Stopping rule:** unchanged (`s5p_inference.sequential_decision`), judged only at 200, 400, and so on to 1800, and 1999. MnvTune and GENIE run to at least 1,200, because the power statements use them. If one of them stops earlier, its decision stands and its power is not quoted.
- **A rejection needs** the upper end of the 95% interval of k/B below its Holm threshold, in every version. This is one step-down over all ten tests, in the order of their largest (k+1)/(B+1) (`holm_determined`). The 99.5% interval only decides when to stop.
- **False rejections under this scheme.** Suppose the real result came from the same process as one of a true generator's versions, noise terms included. Then the chance that this condition is ever met, at any of the ten looks, is below the threshold at all ten Holm levels: 0.0024 at 0.005, up to 0.0422 at 0.05. Two separate programs, the outside reader's and the author's, give these numbers. Holm then keeps the family below 5%, wherever the run stops and for whatever reason.
- **What that doesn't cover:** a real process that differs from all of the versions, and the fact that these data had been judged before. The largest p-value over the versions is a sensitivity analysis over exactly those versions. A p-value or interval at a stopped B has no meaning of its own beyond this decision.
- **The stopping program compares with the real data after every batch.** So everything in section 6 is bound before then.
- **Nobody reads a status file, or a log that holds a statistic,** until all five generators have stopped. They go into a folder of their own, and the record names everyone who can open it. The program prints only the generator, the number of experiments, and "go on" or "stopped". Someone can still infer something from which generators go on. That is why no step below leaves a decision to a person.
- **Whole batches only.** A batch is judged when every experiment exists and has passed the form check: the right seed exactly once, the frozen hypothesis, inputs, settings and code, and finite numbers everywhere.
- **Repeats:** only for a time limit, a memory limit or a node failure, with the same seed and settings, at most twice. Experiments that passed are kept, not repeated.
- **Closing a generator:** if an experiment fails a third time or for any other reason, that generator stops at its last complete batch, and its decision is taken there. Nothing of the incomplete batch is used. The other generators keep their batches of that round and go on. If that happens to a power set, its power is not quoted.
- **A number that is not finite** in any statistic, observed or simulated, in any version, stops the evaluation and goes to the director. It is never counted. The check comes after the shifts and the division for the shape test. Today's program counts it as "not beyond the data", which would lower the p-value.
- **If the code, a pinned file or an input changed during the run,** nobody opens a result, and it goes to the director.
- **One evaluation,** with `s5p_joint.py evaluate`. Then someone who wrote none of the code recomputes every p-value and decision from the products with their own program. Both must agree before anyone writes a sentence.
- **A repair after a p-value has been seen** is declared as such, with what was known. The 5% no longer holds then, and the paper says so.

## 6. `FREEZE.json`: bound before the first power or calibration job

**It holds, each with its sha256:**
- **Inputs:** the event file, the background file, the universe bank, the detector universes, the five generator grids, and the flux constraint file with the 100 normalized weights by universe number.
- **Made from simulation:** the test-cell list; the 16 ratio files, P1 to P3 among them, with the number of cells that fell back to the coarse ratio; V, with shrinkage and the condition number of each W; b, a, se and S for five generators; d1, d2, r and the factor for four.
- **Made from the data:** the real-data result, its ten lateral versions and its 20 rounding repeats.
- **The run:** the list of every job with its seeds and arguments, the code commit, the limits, and who can open the status folder. Each opening is recorded.

**Where the data enter before the calibration.** The lateral versions and the rounding repeats give the size of two noise terms, and the signed lateral shifts. These enter V and every simulated experiment, as at 135 MeV. V's program also compares the lateral versions with the real-data result, as a check. Nothing compares the data with a generator. The pilot leaves the prediction's own simulation error out, so it is not in V. It is added once, in W.

**Controls. Each failure stops the work and goes to the director:**
1. **The rule for the cells, tested on the old simulation,** returns exactly the 109 old cells. Then the rule makes the new list from the 139.57 MeV simulation, whatever its length. The ratio programs, the stopping program, the evaluation and the recomputation all read that one file, and GiBUU's cells are taken from it.
2. **The weighted mean of the 100 flux versions** is within 1% of the central flux in every test cell. This is checked before the pilot. Its weighted spread per cell is reported.
3. **The weighted draw:** a table with all its weight on one version always draws that version, for signal and background alike. In 100,000 draws, every version's share is within 5 standard errors of its weight. The weights carry their universe numbers, there are exactly 100, finite and not negative, and a test shows that weight u goes with version u of the bank.
4. **Old behaviour:** with equal weights, the drawing code gives the old draws exactly. With the old versions and factor 2, the evaluation gives the old program's output on made-up files.
5. **One mass everywhere:** the event file, the background file, the detector universes and every grid trace back to the committed 139.57 MeV records, and every product names them. A made-up event that crosses an available-energy edge when the mass changes lands in the right bin on each path.
6. **Each fine, merged-by-2 and merged-by-4 hypothesis** has the generator's own integral in every test cell, relative 1e-9.
7. **The pilot** has all 200 experiments. Every W is positive definite.
8. **A planted number that is not finite, a wrong seed and a repeated seed** are each refused. One planted case becomes not finite only in the division for the shape test.

## 7. What may be said

| outcome for a test | what the paper says |
|---|---|
| rejected | the simulated hypothesis for this generator is rejected on its test cells, with the conditions below. It says nothing about any single fine bin, or about other shapes inside the bins |
| not rejected | the test does not reject it. For MnvTune and GENIE, with the power for the named alternatives. For the other three, that the power is not known. Never "agrees" or "describes the data" |
| undetermined | the number of simulated experiments does not decide it |
| not reached, because an earlier test in the order was undetermined | exactly that. It says nothing about this test's own p-value |
| r of 1 or more | no claim: our check of the bin size does not support one, so the test was not made |
| stopped at the limit or by a failure | the decision at that number of experiments, with the number and the reason. Without a batch: "not tested" |

- **Power** is the share of simulated experiments of a named alternative that would be rejected at one threshold, against this calibration. It is not the power of the whole procedure. It is given at 0.05 and at 0.005, and only if all 200 experiments of that alternative exist and its hypothesis reached 1,200.
- **Whatever comes out,** the paper gives the 139.57 MeV outcome, says that the 135 MeV version rejected all ten, and names what changed in the test besides the mass: the flux weights, the factor, the versions, the pilot, the running rules and, if so, the cells.
- **Until the evaluation is confirmed,** the paper keeps the 135 MeV test, labelled as the earlier version.
- **If the number of test cells changes,** the paper gives the new number.
- **Today's sentence that every rejection also appears in a coarser projection** is a 135 MeV finding. It goes when the 139.57 MeV outcome comes in.
- **Said with every claim:** the six conditions of amendment 7, with these changes:
  - **Match:** the 5% holds if the real measurement behaves like one of the simulated versions, noise terms included.
  - **Bin size:** the factors, the assumption behind them, and their known weak points. In W, both merged grids have 3 bins, so the step from merged by 4 to merged by 2 doesn't test W, and all of its structure falls in the last step. In available energy, the last step only splits 0 to 0.2 GeV, so structure in the other bins can be missed. A sharp change inside one fine bin, or an effect in another direction than d1, can also be missed. No factor repairs these.
  - **Flux:** the weights act like about 19 equal versions, so the tails of the flux uncertainty are coarse. The constraint comes from other reactions in the same detector. We take it as independent of this sample. Neither that nor the tails have been tested.
  - The numbers quoted there for 135 MeV are replaced by the new ones.

## 8. Order

1. The director binds this text. Inputs in parallel: event file and grids at home, pion-mass check, cell list, 16 ratio files, code changes with tests and one outside read of the code.
2. Setup runs: flux check, pilot, pairs, fits. No comparison of the data with a generator.
3. `FREEZE.json` is read by someone who didn't make it, then bound.
4. Power, then calibration.
5. Evaluation, independent recomputation, then words.

**How the jobs are laid out** (note-exec's proposal, not measured): one experiment per step with 32 threads, eight steps on a node, 40 seeds per job, a limit of 8 hours. The pilot measures the peak memory. Eight steps stay only if eight times that peak fits with a 25% margin.
