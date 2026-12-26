# Proposal: how the note's 2D binned IBU should count events

ibu-chi, 24 December 2026, changed on 25 December after `review`'s two readings (rule N, the "2 bins") and an outside reading (which events R moves, two more passages of the note), for the director and director-note (due 12 January 2027). It answers the director's three questions. It changes no result and no text: that takes a decision.

## In short
1. **Counting:** use rule R: signal events outside the phase space count as signal, as in the paper and in MINERvA's released code. Don't use rule N alone: with it, our IBU doesn't give its own simulation back.
2. **Our own result:** we count differently from MINERvA there too. In the separate 2D unfolding, R changes the total by -0.5% and one bin by up to -5.5%. For the reported result this isn't measured.
3. **To repeat:** nothing at NERSC, if only the comparison with the published result changes. That is what I propose. Repeating the tests at the two GENIE tunes as well would take roughly 30 node-hours.

- **R:** selected muon-neutrino CC events outside the phase space count as signal if their true muon pT and p|| lie in the reported range. Their true vertex is outside the fiducial volume, or their true muon angle is above 20 degrees. We subtract them as background.
- **What stays background with R:** the same kind of events with a true pT or p|| outside the reported range. They are 6% of the selected muon-neutrino CC events outside the phase space (6,628 of 110,694, scaled to the data; `../oofv-convention-20261126/receipts/attempt3-r3/score.json.txt`). MINERvA's public code puts them into an outer true bin, which isn't reported (`trace/OUTSIDE-BINS.md`). What that would change in our IBU isn't tested. Fig. 5 can't tell, because it shows the efficiency of the reported bins only.
- **N:** the efficiency counts selected events wherever they are reconstructed, also outside the reported range. That is consistent only if the data outside the range are unfolded too. Ours are not.

## 1. Which counting, and on what evidence
| evidence | R | N |
|---|---|---|
| the 2021 paper's text | yes: its efficiency and its background only fit R | not mentioned |
| MINERvA's released code | yes | yes |
| the paper's Fig. 5 against our simulation, counted each way | needed in all 190 bins that can tell | needed in all 20 bins that can tell |

- **Only both rules together agree with Fig. 5:** 204 of the 205 bins agree within the plan's limit of 0.0075. With our present counting, none of the 191 bins outside the p|| 40-60 column does. The figure shows what the paper's efficiency counts, not which data the paper unfolds.
- **Why N isn't proposed for our IBU** (`review`'s finding; `counting-own/n_closure.py`): we unfold only events reconstructed inside the range. Unfolding our own simulation with N gives a result that is 0.7% too low in total, 6.7% in the 40-60 column and 14% in its highest pT bin. 56 of the 205 bins are low by more than 1%, 11 by more than 5%. More iterations don't help. With R alone the simulation comes back exactly.
- **MINERvA's public unfolding code is consistent in itself:** in two dimensions it also unfolds the bins outside the range, data included (`trace/OUTSIDE-BINS.md`). So N as we computed it isn't its procedure. To follow it fully, our IBU would need the outer bins in the response and in the data, which is a new unfolding. I don't propose it: the comparison doesn't need it.
- **The distance from the published result plays no part in this choice.** R alone happens to give a slightly smaller one than R with N (0.195 per bin against 0.205); the reason for R alone is the test on our own simulation.
- **What stays open:** the released code is a tutorial tuned to the paper's efficiency, not the paper's own production code. The paper mentions neither N nor whether data outside the range are unfolded. Asking MINERvA would be Joseph's decision; I don't think that it is needed.

Records: `trace/COUNTING-2021.md`, `trace/OUTSIDE-BINS.md`, `fig5/RESULT.md`, `counting-own/run/n_closure.json`.

**What the note could then say:** our 2D binned IBU uses the published measurement's method, number of iterations and bins, and counts signal events outside the phase space as it does if their true muon lies in the reported range, on our own simulation. Its distance from the published result is 0.20 per bin under the published covariance, against 0.54 now. Not "the same procedure": our unfolding stops at the reported range on both sides. Most of what remains is in the p|| 40-60 column (0.88 of chi2, `trace/RESULT.md`), where events reconstructed above 60 GeV/c matter most. Three more things could cause a difference, and none was tested: the muon momentum scale, the flux shape above 20 GeV, and the simulation behind the response.

## 2. Does this touch our own result?
**Yes, the same choice is in it.** Both our reported result and the separate 2D unfolding subtract the events of R as background. They are about 2.5% of the selected events, or 2.7% together with those that stay background with R (`trace/COUNTING-2021.md`). Our OmniFold treats an event reconstructed outside the range as missed, and leaves the data outside out. That is consistent, so N isn't a choice for it.

**How much, measured with the separate 2D unfolding** (`counting-own/RESULT.md`): the total falls by 0.5% and the median bin changes by 0.5%. Two of the 205 bins change by more than half of the published uncertainty, none by more than all of it. The two unfoldings were trained separately, so only the total is solid: over the bins, the changes in the 2D unfolding and in IBU have a correlation of only 0.3, although the same events move. The size in a single bin can partly be training scatter. Its distance from the published result grows from 2.12 to 2.21 per bin. So the counting doesn't explain why our result and the published one differ.

**With and without R are both valid** (this doesn't hold for N alone). They define the same cross section. Subtracting takes the size of these events from the simulation; counting them as signal lets the data scale them. So I propose no change of our own result.

**What isn't known:** the size for the reported result, and for E_avail, q3 and W. Measuring it needs a new pass over the event files, because the saved ones don't have the true E_avail, q3 and W of these events, and then one more central unfolding. If the note says anything about the size, it should name the 2D unfolding.

## 3. What would have to be repeated
**A. Only the comparison with the published result (proposed).** The distance of our IBU from the published result (Sec. 5.1 and App. A.4) and its curve in the figure take R. Wherever IBU is compared with OmniFold, both should count alike, so these keep our present counting: the tests at the two GENIE tunes, and the test in which each result is passed back through the detector ("2 bins").

**One more comparison with the published result keeps our present counting:** Sec. 3 says that ten-iteration IBU reproduces the published statistical covariance. How R would change that isn't measured. I propose to leave the statement and to name its counting.

| item | work | computing |
|---|---|---|
| distance per bin (0.54) and the IBU curve of the figure in App. A.4 | from saved files | minutes at home |
| IBU passed back through the detector: "2 bins" in Sec. 5.1, one row of the table in App. A.4 | none: it keeps our present counting. With R, our IBU would be fitted to other counts than the two OmniFold results, because less background is subtracted, and the note's sentences that all of them were fitted to the same counts would be wrong | none |
| control: the November run gives both again | done | none |

**B. The tests at the two tunes too.** The pseudo-data and the variations need weights for the moved events that nobody has saved.

| item | basis | node-hours |
|---|---|---|
| binned IBU on 600 pseudo-experiments | job 61924744: one node for 7 h 27 min | 7.5 |
| pseudo-data with the moved events | at most the earlier test's 6.89 before its main runs | up to 7 |
| IBU's covariance, about 485 variations | 3 min 37 s on half a node each | about 15 |
| a new pass over the event files with all weights | the November pass took 0.008 with central weights only | small, not measured |

Together about 30 node-hours, and by earlier experience one to two weeks of review. **I don't propose B:** it would answer a question about IBU alone, and the note's sentence compares two methods.

## 4. What changes in the text under A
- **Sec. 5.1:** the sentence that our binned IBU is closer to the published result stays true. It should say that it counts signal events outside the phase space as the published measurement does, if their true muon lies in the reported range. "In 2 bins" stays; half a sentence says that this test has our present counting.
- **Sec. 6:** nothing changes. "Our 2D binned IBU, fitted to the same muon counts, reproduces them" and "2D binned IBU on the muon momenta fails a similar test" (coverage) both keep our present counting.
- **App. A.4:** 0.54 becomes 0.20; the figure's IBU curve is made again; the table and "All three were fitted to these counts" stay; and the sentences on the counting are rewritten: the IBU counts these events as signal, as the published measurement does; our results subtract them; and with our present counting the IBU has 0.54. The sentence on Fig. 5 beside them stays true, but it describes another counting: our efficiency agrees with Fig. 5 if every selected event counts wherever it is reconstructed (R and N). The text must say that our IBU takes R alone, and why. "Run on the inputs of the separate 2D unfolding" needs half a sentence for the 0.20: the same events, but those of R count as signal.
- **Sec. 3 and 4.1** (statistical covariance, spread and bias at the two tunes, joint test): no number changes. One half-sentence says that the IBU there counts as our result does, also where its statistical covariance is compared with the published one.
- **Records document,** the part on the comparison with the published result: 0.20 there is R alone, so it stays.

Not for version 2, by the director's ruling. director-note decides the wording.
