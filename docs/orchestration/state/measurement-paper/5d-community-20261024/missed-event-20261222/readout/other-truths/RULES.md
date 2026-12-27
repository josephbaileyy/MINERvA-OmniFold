# The missed-event test at the other eight closure truths (DRAFT 3)

**By** bias-plan, 25 December 2026. tier3-design has read draft 1 and `review` draft 2; their points are in. For the director to bind. Joseph asked for a systematic set.
**Authorizes nothing:** no run, no NERSC contact, no change to version 2 or to the method, no note text. tier3-design words any closure claim.
Simulated data only. "The first test" is `DECLARATION.md` in `missed-event-20261222/` on main (`1fc9f2c6…`). **Everything it fixes holds here too, unless this text says otherwise.** **[E]** = my estimate.

## 1. The questions

1. **Does the transfer work at every closure truth?** The first test covered two of the note's ten: the momentum-transfer tilt and NuWro in all five observables. Here come the other eight.
2. **How much would a perfect transfer recover, at each truth?** So far known only at one GiBUU truth, which isn't the note's: 13% of the missed events' error.
3. **Does it help to train the regressor where the missed events are?** Joseph's idea: a classifier learns how likely an event is to be missed, and its odds weight the regressor's training.

## 2. The truths

| truth | what it is | file (sha256) |
|---|---|---|
| `nuwro_cv` | NuWro's cross section in each fine bin | `F-nuwro_cv-139.json`, `b9071fcb…` |
| `gibuu_cv` | GiBUU's; the note's GiBUU hybrid | `F-gibuu_cv-139.json`, `b2872e07…` |
| `genie_cv` | GENIE's without MEC | `F-genie_cv-139.json`, `b4de0fe1…` |
| `genie_mec_cv` | GENIE's with MEC | `F-genie_mec-139.json`, `2da75e88…` |
| `stage0c_gibuu` | prior × GiBUU over GENIE, in available energy | `216ec78d…` |
| `W1` | prior × NuWro over GENIE, in available energy | `ff558274…` |
| `W2` | prior × GENIE with over without MEC, in available energy and W | `3d210c75…` |
| `W3` | prior × NuWro over GENIE, in pT, p∥ and available energy | `09ba8e3f…` |

- The files and the way they are applied are those of version 2's closure tests (`closure139-20261222/FIVE-TRUTHS.md`, `FIVE-SHAPES.md` and `RECORD.md`).
- **"GENIE" in the four ratios** is GENIE without MEC, unless the table says otherwise.
- **All ten are used-up truths.** Nothing here chooses or approves a method.
- **They rest on few models.** Two or more truths from one generator are not separate confirmations. In 310 of its 1,568 cells `W3` has no usable ratio and stays at the prior (`RECORD.md`, point 4).

## 3. The runs

Settings, the eight splits, the quantities and the controls are the first test's.

| arm | detected events | missed events | truths | splits | unfoldings |
|---|---|---|---|---|---|
| **B0** | step 1 | regressor | the eight | 8 | 64 |
| **OD** | exact weights | regressor | the eight | 8 | 64 |
| **CA** | step 1 | the detected events' mean weight in the same fine cell | the eight, and the two that the first test left out (tilt, NuWro) | 4 | 40 |
| **OW** (new) | exact weights | regressor, trained with odds weights | the eight, and the first test's three with a failed cell (its GiBUU, tilt, NuWro) | 4 | 44 |

**Why four splits for CA and OW.** At GiBUU the recovered part was known to ±0.013 with eight splits. With four, the interval is about twice as wide [E], still far narrower than what the rule must tell apart. For Q (section 4), the interval stays below 1 at a mean of 0.75 if the spread between splits is under about 0.16. The four are 991000, 994001, 994002 and 994003, fixed now.

**The new arm OW** is OD with weights in the regressor's fit. Today's regressor is fitted without any. **So two things change at once,** the events' own weights and the odds, and a gain can't be put down to the odds alone:
- **The classifier** is the project's own small trees (100 trees, 8 leaves, as in step 2), trained once for each split, before the first iteration, on the half that is unfolded. It sees the five true observables and separates missed from detected events, each with its simulation weight `w_truth`. It never sees a truth's weight.
- **The odds** are o = p / (1 − p), with p the probability of being missed. They are cut at 50. Without a cut, a few detected events in regions where almost nothing is detected would decide the fit.
- **The regressor** is fitted to the same targets as in OD, each detected event with weight `w_push` × `w_truth` × o, with `w_push` its weight at the start of that iteration. The error in the missed events' sum goes with the same product. The regressor's own settings stay.
- **Printed, no rule:** the share of the detected weight at the cut, the effective number of events after weighting, and per cell the detected events' summed `w_truth` × o over the missed events' weight. If the classifier is right, that ratio is near one.

**Not run: odds weights in the method as used.** With exact weights the comparison shows the transfer alone. In the method as used, CA shows what a perfect average per fine cell recovers. That is close to the most any better transfer could do, as long as the true weight is nearly constant inside a fine cell, which I expect for the eight. If it is small, another regressor hardly matters there. **This doesn't hold for the tilt,** whose weight varies inside the cells: there, CA can miss something.

**The nominal control** (B0 without a change, eight unfoldings) isn't run again. December's counts, if the code is the same byte for byte. Otherwise it is repeated, 0.2 node-hours more.

**By the fraction detected.** Joseph also asks how well the regressor extrapolates where few events are detected. For B0, OD and OW at every truth, the missed events' error is split as in `WHY-PLAN.md`, question 6. It is described without a rule.

## 4. The rules, fixed before any run

**The limit stays 1% of a cell's cross section,** as in December.

**Question 1.** Two quantities, as in the first test:
- **E_OD:** the missed events' whole error in OD, over all fine cells. The detected events are exact there, so all of it is transfer error.
- **B0's transfer part:** only in fine cells with at least 20 detected events. In the others there is nothing to compare with.

Each truth gets one outcome for each quantity, from its 16 cells:

| the 16 readings | the report says |
|---|---|
| all within ±1%, error bars included | "works" |
| at least one beyond ±1%, error bar included | "doesn't work", with the cells |
| anything else | "can't tell", with the spread |

- **Fine cells with fewer than 20 detected events,** as in December: if their missed events hold more than 1% of a cell's cross section, that cell's B0 reading is "can't tell", unless it already lies beyond ±1%, error bar included. "Works" then isn't possible for B0 at that truth.
- **Scatter in the truths:** the four ratios in all fine bins need only 20 generator events per bin, so they can scatter by up to about 30%. The regressor smooths that, and the difference counts as transfer error in both arms. All eight splits use the same file, so the error bar doesn't contain it. Within a cell it should partly average out, but nobody has measured that. **So "doesn't work" at one of these four can come from the scatter, and the report says so.** `stage0c_gibuu`, `W1` and `W2` change only one or two observables and scatter less: they are the cleaner evidence, and the report names them first.
- 256 readings: 16 cells × 8 truths × 2. At 5% shared over all of them, the half-width is 2.51 times the spread between splits (Student t, 7 degrees of freedom).
- OD tests the regressor when it has exact inputs. B0 tests it in the method as used.
- The first test's results stay as they are. The two sets are never pooled into one verdict.

**Question 2.** The first test's S, for each of the ten truths: the part of B0's missed-event error that CA removes. 95% t interval over the four splits.

| S | the report says |
|---|---|
| above one half | "a better transfer recovers most of it" |
| below one half | "a better transfer recovers less than half" |
| otherwise | "not resolved" |

**CA isn't a perfect average everywhere:** in fine cells with fewer than 20 detected events the regressor's value stays. So "less than half" could also come from there. The report prints beside each S how much of each cell's cross section is left to the regressor in this way (December: at most 0.32%).

If B0's missed-event error at a truth is under 0.5% rms, S isn't read there. The report then gives the error itself and says that it is small.

**Question 3.** What counts as better:
- **The quantity** is the missed events' whole error, E_OD for OD and the same for OW: both have exact detected events.
- For each split, Q = the rms of OW's error over the rms of OD's, over the 16 cells and the 11 truths together. The mean and its 95% t interval over the four splits decide. **Q_new** is the same for the eight new truths alone.
- **"The average passes"** means: mean at most 0.75 and interval wholly below 1.
- **The average must pass twice, for Q and for Q_new.** The three old truths are in the pool because they failed, and the idea came from them, so they mustn't carry the result by themselves.
- Q is also given for each truth, without a rule. The scatter from question 1 is in OD and OW alike. It pulls Q towards one, so it can hide a gain.

| result | the report says |
|---|---|
| Q and Q_new pass, no harm | "better" |
| Q and Q_new pass, harm | "better on average, but worse in" and the cells with their truths |
| Q passes, Q_new doesn't | "better only with the old truths included", and the harmed cells if there are any |
| Q's interval wholly above 1 | "worse" |
| anything else | "no clear gain" |

Only the first line counts as "better" below. The report always gives Q_new with its interval, and says so if that lies wholly above 1.

- **Harm:** a cell and truth where OW's mean error over the four splits lies beyond ±1% and is at least a quarter larger than OD's mean over the same splits. No error bar enters: with four splits it would be about ten times the spread, and the rule could never see harm. **So chance works both ways:** it can make a harmless cell look harmed, and it can bring a harmed one to just under a limit. The report prints every cell where OW's mean error lies between 0.75% and 1.25%, or beyond 1% and between 1.1 and 1.4 times OD's.
- **Why 0.75:** a gain smaller than a quarter wouldn't justify a new regressor with checks of its own. In the first test the transfer's part in the method as used was at most 0.6% of a cell.
- **"Better" changes nothing by itself.** It would allow a proposal with its own declaration and unused truths, and only if there is something to repair: CA recovers more than half at some truth, or question 1 says "doesn't work" for B0 at some truth.

**A failed control means no reading** of the arm concerned.

## 5. New controls

- **OW does what it says:** with all weights in the fit set to one, it equals OD bit for bit. The detected events' weights are exact at every iteration, as in OD.
- **The odds see no truth:** the same split gives the same odds, bit for bit, at every truth.
- **Made-up data where the answer is known:** a weight with a sharp step that lies where few events are detected. There, OW must come closer than OD. With a constant weight, both must be exact.
- **The same files:** B0 and OD at the first test's GiBUU truth, one split, equal the stored results bit for bit. That is two more unfoldings. If they differ, the size of the difference goes to the director before anything is read, because S and Q use stored results of the old truths.
- **The first test's results are needed again** for S at the tilt and NuWro, and for Q at the three old truths: B0's and OD's sums per cell from those splits. They are in a closed folder. The final read may open exactly these files, by a list with checksums, if the director binds this text.

## 6. Price

Measured in the first test: 81 unfoldings in 1.81 node-hours, eight at once, so 0.0224 each. OW trains one more classifier per run; I count it like the others [E].

| part | unfoldings | node-hours |
|---|---|---|
| question 1: B0 and OD | 128 | 2.9 |
| question 2: CA at all ten truths | 40 | 0.9 |
| question 3: OW at eleven truths | 44 | 1.0 |
| control | 2 | under 0.1 |
| **all** | **214** | **4.8**, at most 7.5 [E] |

- **That is more than the 3 node-hours asked for.** With eight splits everywhere it would be 6.7.
- **If it must be less:** CA only at the four generators in all fine bins and the tilt (20 unfoldings), and OW only at the three old truths with a failed cell and `gibuu_cv` (16). Then the total is 3.7. Question 1 shouldn't be cut: it is the systematic set.
- **Memory:** 13.3 GiB per unfolding at most, measured. **Account:** CPU, m5425.

## 7. Order

Text to tier3-design → bound by the director → code: new files only, because the first test's are pinned → reader who isn't the author → form and plan line → a short first job with the controls → main job → one read, after all files have passed their check. Until then only pass or fail, counts, times and the largest deviation of a control are printed.

## 8. What it can't show

- **Whether missed and detected events need the same weights.** Here every truth changes the weights only through the five observables. That assumption gets its own test.
- Anything about real data, a wrong detector simulation, or truths unlike these.
- How a better regressor would do in the method as used. CA shows only what a perfect average per fine cell gives.
- Version 2's own size of the error: here the regressor learns from half of the simulation, there from all of it.

## 9. What I knew when I wrote this

- **Between draft 2 and draft 3** I read why the transfer's error grows with exact weights, and how the regressor does where few events are detected (`WHY-PLAN.md`; `why.json.txt` `4542675b…`, 25 December). Draft 3 changes only what `review` had asked for before that read. No limit was moved because of its result. The condition on the eight new truths became stricter, as `review` proposed.
- The first test's full result, and that the transfer's part grew when the detected events had exact weights. The questions come from there.
- For the eight truths here I found no missed-event result in the repository. Search: met_(B0|OD|CA|OW)_(gibuu_cv|nuwro_cv|genie|stage0c|W1|W2|W3|mec) @ 9bdd4388e1ab0196eec1c9dd4c2201e5125026f4. It finds only the first test's receipts.
- The first test had four truths, and I know its results. Three of them are close relatives of truths here, because they come from the same generators: GiBUU, NuWro, and GENIE with MEC (`genie_mec.json`, `ed06b388…`; here it is `F-genie_mec-139.json`, `2da75e88…`). They are other files with other values.
- I haven't opened version 2's closure results for the eight. They measure another quantity, and no limit here depends on them.
