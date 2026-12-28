# DECLARATION (rev 8): do larger decision trees reduce the bias? Step 1 of PLAN.md

**By** bias-plan, 2026-12-24. tier3-design read revs 2 and 3; its six changes are in. Rev 4 adds what the director asked for on 24 December: the reason for the 25% bar, the limit on what the two products can show, and when the read happens. Rev 5 changes that last point (section 8), as the director decided the same day. Rev 6 adds the errors in the hadronic spectra, without a rule. Rev 7 corrects one sentence in section 1: it had overlooked three September runs of larger trees with ten iterations. They are now in the text. Rev 8 splits the runs into two parts, as the director decided on 24 December: the 32 rounding repeats run only after a pass. No truth or bar changed, and one rule did: what a failed control in a rounding repeat voids (section 6). The director has allowed preparing and reviewing it now; **no job is submitted before version 2's text is on main.**
**The director agreed on 24 December** to replace two of PLAN.md's six shape changes (section 2) and to the cost (section 7).
**CANNOT AUTHORIZE:** a run, a NERSC contact, a change to version 2, a change to the method, or any note text. tier3-design words any closure claim.
**Rules come from** PLAN.md, `10e1fabb53d9ba751929428c623b71f8d08cd16ad402a6529301964a6e32d6b9`. This text makes them exact. Section 9 lists what it adds.
**The annex** (`ANNEX-step1.md`, `70c06fd3770194aaf9076c83411a2228c68b29ff82bd53ebfe27007a52b4cbdb`) covers 12 further runs without a rule, and background that the COVFIX and tune-generator lanes may not see. **COVFIX and tune-generator lanes: do NOT open the annex.** This main text holds no result of the missed-event test.
Code was read at origin/main `70033618e348`. `P` = `docs/orchestration/state/measurement-paper/5d-community-20261024`. **[M]** = measured, **[E]** = my estimate. Fake data only.

## 1. The question

The method uses small decision trees (100 trees, 8 leaves) in its three fits. Do larger ones (400 trees, 31 leaves) bring the unfolded result closer to the truth, at truths that no earlier study has used?
The refinement of the data stays as it is: it already uses 400 trees and 31 leaves.

**Known before writing (135 MeV, `P/fd/receipts-prr/read/cluster/readout.json`, `9238f22b`) [M].** Five iterations, rms over the sixteen cells, percent of the starting simulation:

| truth | size of the change | bias, small trees | bias, larger trees | largest rise of bias over uncertainty in a cell |
|---|---|---|---|---|
| GiBUU | 27.9% | 7.19% | 5.37% | 0.12 |
| tilt | 18.4% | 6.04% | 5.80% | 0.12 |
| NuWro | 11.3% | 5.04% | 3.55% | 0.15 |
| starting simulation | 0 | 0.10% | 0.23% | 0.05 |

Over the ten truths of that study the pooled gain was 18%. They picked the winner, so they can't confirm it.

**Larger trees with ten iterations** were run in September 2026 at three of the used truths, with an earlier form of the method (135 MeV, no noise, the same events on both sides). `ten_iterations_before.py`, beside this text, takes that study's committed numbers and gives the rms bias on the same sixteen cells, in percent of the starting simulation [M]:

| truth | size of the change | small trees, 5 | small trees, 10 | larger trees, 5 | larger trees, 10 |
|---|---|---|---|---|---|
| GiBUU's change in E_avail alone | 18.9% | 3.60% | 3.24% | 3.29% | 2.94% |
| NuWro's change in pT, p∥ and E_avail | 10.7% | 3.51% | 3.63% | 1.49% | 1.26% |
| tilt | 18.4% | 5.98% | 5.96% | 5.63% | 5.66% |
| pooled | | 4.51% | 4.44% | 3.86% | 3.76% |

Against small trees with five iterations, the pooled gain is 14% with five iterations and 17% with ten. So ten iterations probably add a little, and nothing at the tilt. These truths are used up too: this changes no rule.

## 2. The truths

**Judging: four new shape changes.** Six are defined here. Each reweights the simulated events by a factor `r` that depends only on the five true observables. Only events inside the five-observable grid are reweighted, and their total weight stays the same.

| name | factor before normalizing | sign or strength |
|---|---|---|
| `tilt_W` | 1 + a·z(W) | a > 0, sized below |
| `prod_pt_eavail` | 1 + a·s, from z(muon pT) × z(available energy) | a > 0, sized below |
| `prod_pz_w` | 1 + a·s, from z(muon p∥) × z(W) | a > 0, sized below |
| `tilt_eavail` | 1 + a·z(available energy) | a > 0, sized below |
| `tilt_q3_neg` | the known tilt, `q3_given_eavail_w` | a = −0.3 exactly |
| `bump_low_q3` | 1 + A·exp(−½((q3 − 0.6)/0.2)² − ½((E_avail − 0.25)/0.15)²), in GeV | A > 0, sized below |

**Definitions**
- `z(x)` is x minus its mean, over its standard deviation. In the two single tilts it is cut at ±2 and then shifted to mean zero. This is the known tilt's form, without its split into cells.
- `s` is the product of the two uncut z, then cut at ±2 and shifted to mean zero.
- Means, standard deviations and shifts use the simulation's own weights, over all true signal events inside the grid, before the simulation is split into halves. They are committed together with the strengths.
- The background isn't reweighted.

**Two shapes differ from PLAN.md, on tier3-design's advice.** PLAN.md has tilts in muon p∥ and in muon pT alone; the two products replace them.
- **Why:** the reason for larger trees is that small ones can't follow a complicated change in shape. If nearly all new shapes were straight tilts, a "no" would say little about model-like changes. In the earlier study the known tilt gained 4%, while both NuWro truths, the newer GiBUU and W3 gained 25 to 51% [M].
- **The earlier study isn't clear-cut:** the older GiBUU gained only 4%, the two GENIE truths −9% and +15%, W1 11% and W2 −2% [M].
- **Why these two:** the muon is measured best, so its tilts would probably leave little bias and hardly count in the pooled bias [E].

**The size rule.** The known tilt (a = +0.3) moves the sixteen cells by an rms of about 18% [M at 135 MeV]. Each strength is chosen so that its shape moves them by the same rms, measured at 139.57 MeV on the whole simulation. It is rounded to three decimals.
- **Limits:** A ≤ 2 and a ≤ 0.45. In every tilt and product, a is also at most 0.9 / m, where −m is the lowest value of the shifted z or `s`. So no weight falls below 0.1. The products need this: their shift can be large, and 0.45 alone could give negative weights. A shape that can't reach the size gets the limit. It stays in, and the report says how large it is. No shape is swapped.
- This needs true values and weights only. Nothing is unfolded.
- **Stop:** if fewer than three of the four development truths reach half of the intended size, nothing is unfolded and I ask the director.

**The draw.** The six strengths go to main in one pull request. Then, for each name, a program computes the sha256 of `<merge commit>:<name>`: 40 lowercase characters, a colon and the name, in ASCII, without a line break. In the order of these hashes, the first two shapes are **held back** for step 4 and the other four are the **development truths** D1 to D4.
The held-back two are never unfolded in this step.

**Used-up truths, which can only reject:** GiBUU, NuWro and the known tilt at 139.57 MeV, with the files of the missed-event test (`nd-unfolding/missed_event/met_probe.py`, `SOURCES`), and the starting simulation itself.
**Not used in any way:** the coverage run's truths, the two held-back GENIE versions, COVFIX's truths, and real data. NuWro 17.01 is out unless its events exist before this text is bound.

## 3. The runs

**Setting.** Version 2's five-observable estimator at 139.57 MeV, on noise-free fake data with background. Half of the simulation makes the fake data and the other half is unfolded.

**A pair** is one run with small trees and one with larger trees, on the same fake data and split, both to ten iterations. The weights at iteration 5 are kept, so a pair gives four results:

| result | trees | iterations | role |
|---|---|---|---|
| **S5** | 100 trees, 8 leaves | 5 | the method as used, the reference |
| **L5** | 400 trees, 31 leaves | 5 | candidate |
| **L10** | 400 trees, 31 leaves | 10 | candidate |
| S10 | 100 trees, 8 leaves | 10 | printed, no rule |

| runs | truths | number |
|---|---|---|
| **judged pairs** | D1–D4, GiBUU, NuWro, the tilt, the starting simulation; split 991000 | 8 pairs |
| more splits, no rule | D1 and GiBUU; splits 994001–994004 | 8 pairs |
| rounding repeats, no rule | D1 and GiBUU; split 991000, eight tiny shifts of the inputs (half a unit in the last float32 digit) | 16 pairs |
| truth-level step (section 5) | GiBUU and the tilt; true weights for all events (arm OP), two iterations, small and larger trees | 4 runs |
| controls (section 6) | GiBUU; five iterations without the tracer, small and larger trees | 2 runs |
| annex runs, no rule | defined in the annex | 12 runs |
| **total** | | **50 runs, and 32 rounding repeats after a pass** |

**The rounding repeats run only if a candidate passes section 4.** They have no rule and matter only for a candidate that goes on. If no candidate passes, or there is no grade, they don't run.

D1 is the second truth for splits and rounding because the draw puts it first. Nobody picks it.

## 4. The rules, fixed now

**Quantities,** for each truth and each of the sixteen cells `c`. All three cross sections come from the same split.
- **Bias** `b_c` = (unfolded − true) / starting simulation. "True" is the fake data's own truth.
- **Bias over uncertainty** `z_c` = |unfolded / true − 1| / σ_c. σ_c is the total relative uncertainty at 135 MeV with the detector-response term (`P/fd/with-cpl/readout/fd_f0b_readout.json`, `relative_sigma_plus_C_resp + C_PL5D`).
  GiBUU and NuWro use the row without their own generator, and every other truth uses `C_total`. These are 135 MeV values, and the report says so.
- **rms** is over the sixteen cells. The **pooled bias** is the root mean square of D1–D4's rms values. The **gain** of L5 or L10 is 1 − (its pooled bias) / (S5's pooled bias).

**A candidate passes** if both hold, on the judged pairs alone:
1. **Better:** its gain is at least 25%.
2. **No harm** against S5, at any of the eight truths:
   - the rms bias doesn't grow by more than 0.5 percentage points;
   - at the starting simulation itself, the rms bias is at most 0.5%;
   - `z_c` doesn't rise by more than 0.3 in any cell.

PLAN.md's third kind of harm, a larger total uncertainty, needs noise and variations. Steps 2 and 3 judge it.

| outcome | what follows |
|---|---|
| neither candidate passes | **the larger-tree line stops.** Route (b), the average of several starting simulations, is next, under its own declaration |
| one passes | it goes to step 2, under its own declaration |
| both pass | the one with the larger gain goes on, or L5 if the gains are within 5 percentage points |

- **The measured values decide,** without an error bar. The report prints the gain at each development truth and the spread over splits beside the verdict.
- A pass here approves nothing. Only step 4's held-back truths can.
- **Printed without a rule:** the gain of L10 over S10, so that the report can say how much comes from the trees and how much from the iterations; and each gain with one development truth left out in turn.
- **The hadronic spectra, printed without a rule** (the director, 24 December). The sixteen cells don't show every part of the spectra, so a gain or a harm elsewhere could go unseen. At each of the eight truths, on the judged pairs, S5, L5 and L10 get their error in version 2's bins of E_avail (7), q3 (7), W (6), (E_avail, W) (42) and (E_avail, q3) (34):
  - the error is given twice: unfolded / true − 1, and 1 − true / unfolded;
  - printed for each: the rms over the bins, the largest miss in units of the uncertainty with its bin, and the number of bins beyond one and beyond two times the uncertainty;
  - the uncertainty is version 2's total relative one at 139.57 MeV, preliminary until version 2 is released (`docs/orchestration/state/v2-5d-20261222/projection/projection/projection.json`, `e673fd94…`);
  - in (E_avail, q3), 15 of the 49 bins are empty and left out. Three of the 34 have fewer than 100 simulated events; the numbers are also printed without them;
  - at D1 and GiBUU the same is printed for the error averaged over the splits.

  None of this changes section 4's outcome, whatever it shows. With 96 bins and eight truths, some bins will look better or worse by chance.
- **If neither passes because of the gain,** the report says: "On four new shape changes, larger trees did not lower the bias by the 25% we asked for." It doesn't say that larger trees don't help.
- **Whatever the outcome,** the report says that two of the six shapes were chosen because larger trees should help there (section 10), and how many of them are among the four development truths.
- **A failed control** voids the part that section 6 names for it, whatever the numbers say.
- **Lost runs:** a run that ends for a technical reason may be repeated once, unchanged, before the read, on its own signed line. If a judged pair is still missing, there is no grade. A missing split or annex run is only reported; a missing OP run voids section 5. No run is added after the read, except the rounding repeats after a pass. For them the same holds: one repeat after a technical failure, before they are read, and a missing one is only reported.

**Can it tell? [E], from the 135 MeV study**
- **What the bar means:** 25% is the gain from which a change of the method is worth it. If the true gain is about 18%, as in the earlier study, a stop is what the bar is meant to do.
- **The gain:** with four truths it is known to about ±10 points. A **false stop** is a true gain of 25% or a little more that is stopped by chance. At exactly 25% that happens about half of the time.
- **The chance of a pass:** if the new truths behave like the ten used ones, L5 reaches 25% between one time in ten and one time in four, before the harm rules. Of all choices of four from the ten, 24% reach it as they are, and 9% if all had the same bias with small trees. So a stop is the more likely outcome. If larger trees really gain about 18% at the new shapes too, that stop is right. The test can't tell a stop like that from a false one. A false pass costs step 2, and step 4 still protects the method.
- **False harm:** at GiBUU, the rise of `z_c` varies between splits by 0.07 or less in every cell [M], and the largest rise at any used truth was 0.26 [M]. So split noise alone shouldn't break the 0.3 limit, but a rise that is really close to it could fall on either side.
- **`tilt_q3_neg` is the least new of the six.** It mirrors the known tilt, where larger trees gained only 4%. If the draw makes it a development truth, the gain will probably be smaller. The rules don't change for that.

## 5. The truth-level step (PLAN.md, route c)

With true weights for all events, what remains is the error of the last fit. At the known tilt it was 2.4% of the truth at 135 MeV [M]. **Route (c) dies** if larger trees lower the tilt's remaining rms (unfolded / true − 1) by less than a quarter. GiBUU is printed beside it.
This changes nothing in section 4. It says whether larger trees help the last fit by themselves.

## 6. Controls

Each control voids only its own part. **The annex runs'** control is named in the annex and voids only the annex. **OP's** voids section 5. **All the others void the grade** and everything that rests on it.

**Main B** runs after the grade, so a failed control there voids main B alone. The grade stands unless the cause also affects a run of the first part. The director decides that from the cause, and step 2 doesn't start before.

- **Same estimator:** at GiBUU, iteration 5 of the traced ten-iteration run equals an untraced five-iteration run bit for bit, for small and for larger trees. The tracer's rebuild of the weights stays on at every iteration.
- **The right trees:** each product records the trees, leaves and iterations of all three fits, read back from the fitted objects, and they match its task. The refinement keeps 400 and 31.
- **True weights (OP):** they are met to 1e-12 at every iteration, the missed-event test's tolerance.
- **The truths:** all weights are positive, the total weight in the grid over the whole simulation is unchanged to 1e-9, and every strength equals its committed value. The program refuses a held-back shape by name.
- **139.57 MeV:** each input matches its pin.
- **The reader** is tested on made-up files before the read: a gain of 24.9% fails and 25.1% passes, each harm limit is tried on both sides, and a planted 0.31 rise in one cell must be found.
- **Nothing is seen early.** Until the read, the jobs print only pass or fail, counts, times and the largest control deviation. No bias, gain or spread is printed.

## 7. Cost

| job | contents | expected [E] | time limit |
|---|---|---|---|
| sizes | the six strengths, no unfold | 0.1 node-h | 0:15 |
| dry, part 1 | copying inputs; one larger-tree run of each kind, only these four at once: ten iterations, five without the tracer and OP at GiBUU, split 991000, and one annex run | 0.8 | 2:15 for both parts |
| dry, part 2 | eight at once, 14 runs: the four small-tree partners of part 1, the pair at the starting simulation, two annex runs, the GiBUU pairs at splits 994001–994003 | 0.8 | |
| main A | the other six judged pairs, the other five split pairs, OP at the tilt, eight annex runs: 32 runs | 1.9 | 2:30 |
| **first part** | 50 runs | **3.6** | **cap 5.0** |
| main B, only after a pass | the rounding repeats: 32 runs | 2.3 | 3:15 |
| **both parts** | 82 runs | **5.9** | **cap 8.25** |

- **Part 1 measures first.** Each kind of run has been eight at once on a node before with small trees, with five iterations at most [M]; larger trees with the tracer never have. The ten-iteration run with larger trees also covers the smaller one with small trees. So the node is only half filled until each kind of larger-tree run has finished once.
- **Part 2 starts only if** all four runs ended without an error, their controls pass, and eight times the largest memory peak plus the copied inputs is at most 80% of the node's memory. Otherwise the job stops and I ask the director, also when the failed control would void only one part. It doesn't try again with fewer runs by itself.
- **Why part 2 holds 14 runs:** the longest one sets its length. The three GiBUU pairs at other splits fill lanes that would stand idle, and they are declared runs anyway.
- **Main A and B are priced from the dry job.** The ten-iteration run with larger trees is timed with four and with eight at once. The ratio of the two scales the times of the other kinds from part 1. If A or B would then pass 95% of its limit, it doesn't start and I ask the director.
- **This is more than PLAN.md's 4.4** and the 4.7 that the director agreed to. The 32 pairs alone are 4.3 as priced there. New are the tracer (0.2), the annex runs (0.4, part of it already in the 4.7), the untraced controls (0.1), the sizes (0.1), and lanes that stand idle (0.7, of which 0.6 is in part 1). Route (c) is 0.1, as before. Rev 1 had 5.7 with the same cap.
- **Basis [M]:** five iterations take 527 s with small trees and 1,404 s with larger ones, eight at once on a CPU node. The tracer adds 9.5 s per iteration. Ten iterations are taken as twice five. The dry job measures all of this.
- **Memory:** 13.3 GiB per run at most with small trees and five iterations [M]. For larger trees and for ten iterations it isn't known; the dry job measures it.
- **Account:** CPU, m5425.

## 8. Order, code and reading

1. tier3-design reads this text, then the director binds it. The bound text goes to main in a records-only pull request.
2. Code: new files only, in `nd-unfolding/larger_trees/`. It reuses `missed_event/met_arms.py` and `met_probe.py` for the arms, inputs and tracing, and `s5p_numerics.omnifold_capacity` for the trees. A reader who isn't the author checks it.
3. The sizes job, then the pull request with the six strengths, then the draw.
4. The dry job: part 1, its check, part 2. After its controls, main A.
5. **One read,** after the dry job and main A have finished **and after the stability grades of C1, C3′ and C4 have been written by their fixed rules and logged.** These are the three candidates that change the background refinement or the bin edges. A candidate that stops before its stability grade counts as graded once the record of its stop is logged. The jobs may run earlier; their outputs stay unread. If one of the three records is still missing on 9 January, I ask the director. The grade enters no rule for these candidates. The read grades section 4 and writes the grade to a file whose sha256 is logged. Only then is section 5 read, then the hadronic spectra (section 4), and last the annex.
6. **Only after a pass: main B,** on a form of its own. The form names the grade's logged sha256. The job refuses to start without the finished grade, and the grade must say that a candidate goes on. Its runs are read once, after they have all finished: the spread of S5, S10, L5 and L10 over the eight shifts, at D1 and GiBUU. This read has its own file and doesn't change the grade. If a control of main B fails, it holds no number; section 6 says what follows for the grade.

Each NERSC step needs a plan line, the director's GO and cov2d's window. **None starts before version 2 is on main.**

## 9. What this text adds to PLAN.md

- **Changes to PLAN.md:** the rounding repeats run only after a pass. And `prod_pt_eavail` and `prod_pz_w` replace its tilts in muon pT and muon p∥ (section 2).
- The exact shapes, their limits, the size rule at 139.57 MeV, and the stop for weak shapes. PLAN.md named the shapes only.
- The errors in the hadronic spectra, printed without a rule.
- What a September study says about ten iterations (section 1). PLAN.md didn't have these numbers.
- What each control voids, the rule for lost runs, and that the read waits for the stability grades of C1, C3′ and C4.
- The draw's method, by sorted hashes.
- Which two truths get more splits and rounding repeats: GiBUU and D1.
- The definitions of bias and uncertainty, and that split 991000 alone is judged.
- That a candidate must pass before the two are compared.
- What PLAN.md says about the missed-event test's outcome is dealt with in the annex, whatever that outcome was.
- The 12 annex runs, the two untraced runs, the sizes job and the dry job's two parts.

## 10. What it can't show

- An average gain over model changes in general. `prod_pt_eavail` and `prod_pz_w` were chosen because larger trees should help there, so the gain could be larger here than at other shapes.
- Anything about real data, or about truths unlike these eight.
- That larger trees are safe to use: noise and the variations come in steps 2 and 3.
- A gain in the real covariance's terms: in the sixteen cells, σ_c is the 135 MeV one.
- The shape changes act only through the five observables. A model that also changes detector response or efficiency inside a cell isn't tested.
- All runs reuse the same simulated events, so the spreads leave out the finite size of the whole sample.
<!-- absence-ok: this section lists the test's own limits; it does not claim that a result is missing -->

## 11. What tier3-design answered (24 December 2026, on rev 2)

1. **Shapes:** the ±2 cut, the limits and the bump's place are fine, and `tilt_q3_neg` can stay in the draw. Two shapes should change (section 2).
2. **Uncertainty:** the 135 MeV σ_c is right for the 0.3 limit, which was set with it. The 139.57 MeV covariance isn't needed.
3. **Point values decide:** yes, with the chance of a false stop stated and the sentence for a stop fixed (section 4).
4. **Rounding repeats:** keep the small trees, because D1 has no earlier small-tree number.
