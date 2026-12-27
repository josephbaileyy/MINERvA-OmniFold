# Does the proton count tell the unfolding something new? Rule for the small run (draft 5)

tier3-design, 24 December 2026, for PROTON-NEXT-1224. `review` reads it, then the director binds it. Draft 4 added two cases in which the test can't decide (section 5), after `review`'s read of draft 3. Draft 5 fixes seven details that fs4-readout found while writing the program (sections 5 and 9); the limits 0.90 and 5% haven't changed since draft 2. **It authorizes nothing.** Simulation: playlist 1B, 135 MeV version, selected signal events. Data only for the question whether the branches are filled.

**What I knew:** the second run's counts. 56.8% of the selected events have a leading candidate and 11.9% a secondary one; 19.5% have no true proton at all. I know no table of candidates against true protons, and nobody has made one.

## 1. The question
The next step (G1) gives the count to the first fit of the unfolding. That can only help if the count says something about the true protons **that the five measured quantities don't already say**. So we compare with chance at the same measured values, not with zero.

## 2. The count
- The leading candidate counts if its proton score is above s. A secondary one counts if its proton score is above s and above its own pion score. At most 3.
- **Two versions:** the full count (0, 1, 2, 3+) and "a proton or none" (the leading candidate alone).
- **The cut s** is one of 0, 0.1, … 0.9. It is chosen by program, for each version, as the one with the smallest error E below in the first half of the events (fitted on one quarter, measured on the other). Equal to 1%: the lower cut. The second half isn't touched until then. How the events are divided: section 9.

## 3. The number that decides
**The test truth is "more protons",** as in loop-tests' test D: each event gets the weight 1.3 to the power of its **stored protons**, scaled so that no cross section changes in any fine cell. Stored protons are those among the twelve true particles with the most energy, without an energy threshold. A perfect unfolding would change nothing. Whatever it changes is an error.

**Its size after the first fit** can be computed without an unfolding:
1. a fit predicts the weight from the measured quantities (the loop's own regressor: 100 trees, 8 leaves), on the first half;
2. on the second half, the mean of (predicted − true weight) in each true bin is the error, in units of the uncertainty;
3. root mean square over the bins in each of three sets: the sixteen cells, (E_avail, W) and (E_avail, q3).

**E = the error with the count, divided by the error with a shuffled count,** averaged over the three sets (as logs). Shuffled: the counts are exchanged among events whose predicted weight from the five quantities is nearly the same (100 equal groups). So the shuffled count has the same distribution and no news. 20 shufflings; their geometric mean is the reference.

**Passed: E is at most 0.90, and the error with the count is below that of all 20 shufflings.** Why 0.90: G1 is judged by loop-tests' rule, which asks for 10% less error. If the count doesn't bring that where protons are the only change, it can't be expected to bring it elsewhere.

**Two counts of true protons are used.** The weight takes the stored protons, so that the number can be compared with test D. Every table uses `MC_nproton`, the protons **above 110 MeV**. E is also printed with `MC_nproton` in the weight, without a rule.

## 4. Can it tell two protons from one?
The full count must be better than "a proton or none", and not by chance:
- its error is at least 5% smaller (5% is what the bound rule for a new method treats as a real difference); **and**
- it is below that of 20 shufflings that exchange only 1, 2 and 3+ among events with a candidate.

Printed beside it: how often two or more are counted when there are two or more true protons above 110 MeV, and when there is exactly one, at the same measured values, with standard errors.

## 5. Outcomes
| full count passes (3) | better than "a proton or none" (4) | "a proton or none" passes (3) | what follows |
|---|---|---|---|
| yes | yes | either | G1 is priced with the **full count** |
| yes | no | yes | G1 is priced with **"a proton or none"**. The answer says that this input can't tell one proton from two |
| yes | no | no | the **full count**, marked "not shown to tell two protons from one" |
| no | either | yes | **"a proton or none"**, as above |
| no | either | no | **the count is out** as an input to the unfolding, for 1B and this kind of count |

**The table is read only if the test can judge a count at all.** In these two cases nothing passes or fails; I report the numbers, and the director decides:
- **Hardly anything to repair:** the error without a count (five-column fit, second half) is below 0.2 in all three sets.
- **Even the truth doesn't help:** E with the stored protons themselves as the count is above 0.90. This happens if the detector hardly reacts to protons at the same true values: a count then teaches the fit the protons' weight, but not the scaling that keeps each fine cell's total. In `review`'s made-up events, even the true number made the error 2.9 times as large there.

**Not passed, or not decided?** The statistical scatter of the second half is in both errors and pushes E towards 1. For a version that doesn't pass: if the statistical part is more than a quarter of the squared error with the count in at least two of the three sets, the version is "not decided" (how it is calculated: section 9). If the other version passes, the table is read with "no" for the undecided one, and the answer says so. If neither passes and at least one is undecided, the director decides.

**Also:**
- **A version without any cut left** (all counts equal at every cut) doesn't pass. If that is "a proton or none" and the full count passes, section 4 has nothing to compare with, and the director decides.
- **A failed control:** nothing is read. The cause is written down, and the director decides on a second run. No limit moves.
- **Data:** if a branch that the count needs is empty in data, the count is out, whatever the simulation says. If the data part stops again, G1 isn't priced until it has run.
- **Cut at the edge:** if s = 0.9 is chosen, the answer says that a higher cut wasn't tried.

A pass doesn't start G1. The director decides on its price, and reporting protons as a measured quantity stays Joseph's.

## 6. Also printed, without a rule
- The table of 0, 1, 2, 3+ candidates against 0, 1, 2, 3+ true protons above 110 MeV, for every cut; how many counted candidates are true protons.
- E for each set and each cut.
- How stored protons and `MC_nproton` go together (0, 1, 2, 3+ against each other), and how many events have no stored particle.
- E with the **stored** protons themselves as the count instead of the candidates: the most that any count could bring.
- The spread of E when the blocks of section 9 are drawn again (200 times), and the statistical error of the error in each bin.
- The mean of (predicted weight − 1) in each true bin. It also holds what the missed events do to the cross section.

## 7. Controls (a failure stops the run without a reading)
1. File sums, shapes and matches as in the second run: 483,266 selected events, none unmatched. These are 471,121 signal and 12,145 background events; only the signal events go into the fits.
2. `MC_nproton` and the stored particles are there and vary; fewer than 0.1% of the selected signal events have no stored particle.
3. "More protons" keeps every fine cell to 1e-9.
4. On made-up events whose detector reacts strongly to protons: a count without news gives E between 0.97 and 1.03 and doesn't pass; a perfect count passes; a count that only knows "a proton or none" fails section 4. On made-up events whose detector doesn't react to protons: the second case of section 5 is found.
5. With no change of the truth (weight 1), the error is below 1e-6 in every bin.
6. `bins.tsv` has the sha256 of section 9, and its sixteen cells equal the committed map `fine_map_int32le.bin` (930326a3…).
7. LightGBM is version 4.6.0.
8. In every event, the lists of the secondary candidates' proton and pion scores have the same length. If only the PDG list has another length, the run goes on, and the table that needs it is left out.

## 8. What it can't show
- What the later iterations, the missed events and the second fit do. The missed events have other proton numbers than the selected ones, and no count in the detector can repair that. The number is the first fit's error only, so G1 can still fail after a pass.
- Whether the count helps at GiBUU, NuWro or the q3 tilt. That is G1.
- Whether simulation and data agree in the count, or how large its detector uncertainty is.
- Anything about other playlists.

**Price:** 0.1 to 0.2 node-hours for reading the files (the second run took 0.12); the fits take minutes on the same node. Limit 0.5.

## 9. The choices of the program
**Events.** Selected signal events of 1B (`sim_pass`) whose five measured values lie inside the range of the fine grid; how many lie outside is printed. Fine grid and index: `FINE` and `fine_index` in `nd-unfolding/s5p_stage1_inspect.py`.

**Bins and uncertainties.** `bins.tsv` in this folder, sha256 `a44b2fcfbdca3ad9f6f0228cb23c63e29d549f5c490d0a1df6945bb36d9e2f45`: 16 + 42 + 34 bins with their edges and relative uncertainties. It is made by `mk_bins.py` (`27344da7…`) from two files on main and holds no central value. This run opens no other table of uncertainties.

**Weights.**
| where | weight |
|---|---|
| the fits | `w_reco` as sample weight; the target is the weight of "more protons" |
| the mean in a true bin | `w_truth`, over the selected events above |
| the scaling of "more protons" | `w_truth`, in each fine cell over all rows of `mc_signal_reco` for 1B, passed and missed together |

An event whose true values are undefined or outside the fine grid keeps weight 1 and belongs to no bin. A true bin without a selected event in the measuring part is left out and named.

**Halves and quarters.** The unit is the block (`mc_run`, `mc_subrun`). The blocks that hold events used here (see "Events") are sorted by these two numbers and counted from 0. The count modulo 4 decides: 0 is the first quarter, 1 the second quarter, 2 and 3 the second half. Fewer than 100 blocks: stop. Within each part the events are sorted by (`mc_run`, `mc_subrun`, `mc_nthEvtInFile`).

**The fit.** `make_estimators("lgbm", nvars, seed=42)[2]` from `nd-unfolding/omnifold_nn_core.py`, with the settings of `config_params("deterministic", threads)` from `nd-unfolding/s5c_unfold.py`. Always seed 42 and 16 threads. Inputs: pT, pz, E_avail, q3, W as stored, then the count as a sixth column of numbers. The fit without a count has five columns.

**The errors.**
- In each true bin: d = mean of (predicted − true weight), divided by the bin's relative uncertainty.
- In each set: the root mean square of d over its bins.
- **"The error"** in sections 3 and 4 is the geometric mean over the three sets. "Below all 20", "at least 5% smaller" (ratio at most 0.95) and E all use it. Only the limit of 0.2 in section 5 is set by set.
- E = the error with the count / the geometric mean of the errors with the 20 shuffled counts.

**The shufflings.** The five-column fit on the training part predicts a weight for every event of both parts. In each part separately, the events are ordered by this prediction (stable sort) and cut into 100 groups of equal size (`numpy.array_split`). Inside each group the counts are replaced by `rng.permutation(counts)`, with one `rng = numpy.random.default_rng(seed)` per shuffling: the training part first, groups in rising order. Then the six-column fit is made again.
- Section 3: seeds 1 to 20.
- Section 4: seeds 101 to 120, only among events whose full count is at least 1, with the 100 groups made from these events alone. All other events keep their 0.

**The cut.** For each version, E at the ten cuts, fitted on the first quarter and measured on the second. Chosen is the lowest cut whose E is at most 1.01 times the smallest of the ten. Each version keeps its own cut in sections 3 and 4. If all counts are equal at a cut, that cut is left out and named.

**How often two or more are counted** (section 4): second half, `w_truth`. Within each fine cell of the measured quantities, the events with exactly one true proton are weighted to the total of those with two or more. Cells without both kinds are left out; their share is printed. Standard errors come from the 200 drawings.

**E for each set and each cut** (section 6) comes from the choice of the cut: fitted on the first quarter, measured on the second. The second half is used only at the chosen cuts.

**`MC_nproton` in the weight** (section 3): the cuts chosen with the stored protons stay. Only the target and the groups of the shufflings are made anew.

**The made-up events of control 4:** 60,000 events with five true values drawn evenly and 0 to 4 protons, whose probability rises with the true W (0.1 + 0.3 × (W − 1)); 10% smearing. If the detector reacts strongly, each proton lowers the measured E_avail by 0.25 GeV and W by 0.15 GeV; if it doesn't react, nothing is lowered. The controls use the cut 0.

**Drawing again.** The blocks of the second half are drawn 200 times with replacement, `numpy.random.default_rng(201)`; the fits aren't repeated. Each drawing takes all errors from the same blocks: with the count, without, and with the 20 shuffled counts. If a drawing leaves a bin without events, the bin is missing from this drawing's root mean square and from its own variance.

**The statistical part** of a set is the sum over its bins of the variance of d over the 200 drawings, divided by the sum of d² (both with the count).

**The stored protons as the count** (section 5) enter as their number, 0 to 12, without a cut and without "3+".
