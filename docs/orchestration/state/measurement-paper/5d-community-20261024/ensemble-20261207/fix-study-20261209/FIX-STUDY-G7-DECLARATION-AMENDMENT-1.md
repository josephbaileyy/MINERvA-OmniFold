# Fix study, G7 declaration, amendment 1: C1 at 139.57 MeV only, with a rounding test and the repair of step 1's range

**By:** the tier3-design lane, 24 December 2026, on the director's order of the same day (ESTIMATOR-WAY-1224). **Status: DRAFT until the director binds it.** Second version, after `review`'s read; it replaces `624c66d7…`.
**Amends** `FIX-STUDY-G7-DECLARATION.md` (`5bc3bdc21ba1ff6d447a501a7fa03c42b2f9b67925e8cd3a3bad4e00bce7ca39`), and section 1.3 (row G7) and section 1.5 of `FIX-STUDY-DECLARATION.md` where they ask for both definitions. Neither file is edited.
**Written before** anyone has read an output of C1's step-(iv) cells. They stay unread until this text is bound. I know no result of C1 beyond G0 to G2, and no result of the study of the events outside the range beyond their number in the 135 MeV simulation (section 4).
**It permits no run.** Each NERSC job needs its own GO.

## 1. What it covers

- **C1 with today's main loop.** If the main loop changes, step C of the estimator plan tests the combination's rounding at 139.57 MeV and the repair is part of the combination; its validation then needs a text of its own. Sections 3 and 4 don't apply there.
- **G3, G4 and G5 don't change.** They run on the 135 MeV inputs, as declared, without the repair of section 4.

## 2. G7 runs at 139.57 MeV only

- **For C1, "both definitions" reads "139.57 MeV"** in sections 1, 2, 3, 5, 6, 7 and 8 of the G7 declaration, in row G7 and in section 1.5 of the fix study. This includes the release criteria: closure, calibration and power, coverage and completeness are required at 139.57 MeV.
- **Why:** the final version is made only with the charged-pion mass, 139.57 MeV. No production and no release with C1 is planned at 135 MeV, so a validation there would test programs that nobody runs.
- **All or none stays:** every writer and every class, now for one definition.
- **The comparison with today's result** (section 6 there) is made at 139.57 MeV, with version 2's products as the counterparts. Its row "on 135 only", the ratio of the bootstrap spreads, is dropped. The repair's switch (section 4) counts among "the fix's own switches" there, so that it doesn't turn every row into "pending".
- **What is lost:** nothing then validates C1 at 135 MeV, and no 135 MeV result may be made with it. Version 1 and its files stay as they are.
- **What it leaves open:** C1's stability, bias and trial on data are measured at 135 MeV. Section 3 tests the stability again at 139.57 MeV. The bias isn't tested again before production; the closures of the production do that.

## 3. The rounding test at 139.57 MeV

**The question:** does C1, in the form that production would run, stay within G3's limits at 139.57 MeV?

**The runs:** one base and 50 shifted copies, 51 unfoldings, on one simulated experiment. Everything is as in FD-STAB sections 3.1 and 4.1 to 4.3, except that its shift 51 and its spread per quantity are left out, and except for the inputs:
- the 139.57 MeV event file and background, as pinned in version 2's manifest;
- pseudo-seed 990000 and shifts 1 to 50 (half a unit in the last float32 digit);
- the same change of the truth in available energy, from the same ratio file (`45cc3e0a…`). It is used as a shape that brings out rounding, not as a prediction of GiBUU;
- the same 153 quantities and the same uncertainties (`84266e30…`). They are 135 MeV values, used as a fixed yardstick, as in G3;
- the values of C1's frozen settings, with bin edges built for these inputs, and the repair of section 4 if it is kept.

**Validity:** G3(a) as declared: every value finite, the witnesses of section 3.5 on every fit, and proof that every shift reached every fit.

**The reading:** shifts (1,2), (3,4), …, (49,50) form 25 pairs. For each pair and quantity, the larger |shifted / base − 1| over the uncertainty; then the median and the largest over the quantities.

| outcome | condition | what follows |
|---|---|---|
| **passes** | valid, and mean of the 25 medians ≤ 0.3 **and** mean of the 25 largest ≤ 1.0 | G7 goes on |
| **fails** | valid, and one of the two is larger | **G7 is incomplete and C1 stops:** no production with C1 |
| **invalid** | a witness or a control fails | no reading. The cause is written down, and the director decides on one rerun. If there is none, or if it is invalid too, G7 is incomplete and C1 stops |

- The measured means decide. Their standard errors are printed beside them.
- **After a failure** nothing is repeated with other seeds, no limit moves and no setting is tuned. The next candidate in the declared order may continue its route. If none is left, today's method stays, and the fallback average may be put to Joseph under its own fixed rule. A search for the cause is allowed, but C1 comes back only with a new declaration.
- **A pass means** that C1 stays within the limits on this one simulated experiment. Today's method isn't run beside it, so a pass doesn't show an improvement at 139.57 MeV; G3 does that at 135 MeV.
- **When:** neither section needs data. The closure check of section 4 may run and be read once C1 has passed G4. The rounding test runs after that reading. It is read after G5, and before Joseph chooses. For this section and section 4, this replaces "G7 runs only for a candidate … that Joseph has chosen".

## 4. The repair: selected simulated events outside the range

**The fault.** The measured events and the background are cut to the range of the five reconstructed observables before step 1. The selected simulated events aren't (`nd-unfolding/s5c_unfold.py`, `unfold`; `nd-unfolding/omnifold_nn_core.py`, `omnifold_loop`). Those outside have no measured partner, so step 1 pulls their weights down. In the 135 MeV simulation they are 428 of 20,404,292 selected events, with 2.05·10⁻⁵ of the selected weight (science, 24 December).

**The repair.** A simulated event whose reconstructed values lie outside the range in at least one observable counts as **not selected** in the unfolding: step 1 doesn't see it, and the regressor predicts its weight, as for every missed event. The range is decided by the same function as for the measured events: the lower edge belongs to it, the upper edge doesn't.
- It is made once, where the unfolding's inputs are built, for every writer: central value, variations, shifts, run periods, replicas and simulated experiments. For a shifted input, the shifted values decide.
- **In simulated experiments** it applies only to the half that is unfolded. The half that plays the measured events is cut to the range already and stays as it is.
- The event stays in the true distribution, the completeness and the normalization. No other input changes.
- **C1's bin edges are built after the repair,** because it changes the rows that the fits receive.

**Controls** (each stops the program):
1. The number of events moved equals an independent count of selected simulated events outside the range, and no other event changes its status.
2. The summed true weight and the completeness are bit for bit the same with and without the repair.
3. At the starting simulation, the program from before the change and the new program with the repair switched off give the same product bit for bit.

**The closure check** at 139.57 MeV: unfoldings with C1, without noise, split 991000, with background. It has three forms, each at all four truths:

| form | selected simulated events that count as not selected | when |
|---|---|---|
| **without** | none, as today | at once |
| **with** | those outside the range: the repair | at once |
| **ten control draws** | as many events from inside the range, drawn at random; those outside stay selected | only if the repair exceeds a limit below |

- **Truths** (as in the missed-event test, `ALTERNATIVE` in `nd-unfolding/missed_event/met_probe.py`): the starting simulation (every true weight 1); GiBUU (ratio file `99b3c379…`) and NuWro (`87c87d69…`), both at amplitude 1; the q3 tilt (`q3_given_eavail_w` of `s5n_pseudo.truth_weight`, amplitude 0.3).
- **Control draws:** generator seeds 1 to 10, from the selected events inside the range in the half that is unfolded. Their number is that of the selected events outside the range in this half. A draw is repeated with the same generator until its total weight agrees within 2%. Each draw is the same at all four truths.
- **Bin edges:** every form gets its own set by C1's rule, built after its own events are taken out. So the comparison holds the effect of new edges in the controls as well as in the repair. The truths share a form's set where the rows are the same; otherwise each gets its own.

**The numbers.** Bins: all that have an uncertainty σ in the table of version 2's printed bins (science's `bins.tsv`, `102fd6ccbeb439557f647e876306aec559957940483d786c4921b8f6100d7fba`, 350 bins).
- The bins are sums of the unfolding's own fine cells. A printed bin takes the cells whose centre lies in it, so three pT edges are 0.07, 0.33 and 0.47 instead of 0.075, 0.325 and 0.475.
- **"True"** is the cross section of the unfolded half's own events at their true weights, not that of the other half.
- e = |unfolded / true − 1| / σ. For the repair and for each control draw: h = e of that form minus e of "without".
- **H** = the largest h over all bins and all four truths: one number for the repair, one for each draw.
- **R** = the rms of (unfolded / true − 1) over the sixteen cells at the starting simulation, for every form.

**The reading.** First the repair alone:

| outcome | condition | what follows |
|---|---|---|
| **no harm** | H ≤ 0.1, **and** R is at most 0.5% or no larger than without the repair | the repair stays; no control draw runs |
| **a limit is exceeded** | anything else | the ten control draws run before anything else is read |

Then, only after "a limit is exceeded":

| outcome | condition | what follows |
|---|---|---|
| **within the controls** | each number that exceeds its limit (H, R) is not above the largest of the ten draws | the repair stays, and the numbers go to the director |
| **harm** | H or R exceeds its limit and is above all ten draws | `review` checks the program against this text, once. If it has an error, it is corrected and all runs are made again; that reading counts. If it has none, the repair is left out: today's handling stays and is stated in the text with its measured effect. This doesn't stop C1 |

**Invalid** at either stage: a control stops the program, a run is missing, a value isn't finite or a witness of section 3.5 fails. Then nothing is read. The cause is written down, and the runs are made again once. If that is invalid too, the repair is left out as after "harm".

- **If these events matter for the result,** the director decides instead wherever this text would leave the repair out. They matter if science's rules read d ≥ 0.1σ in any bin of version 2 (`RULES.md`, `643c6490…`) or "above the limit and above the controls" (`RULES-2.md`, `9b8c2aa4…`). Only readings written down before the closure check is opened count.
- **Chance:** without any real effect, the repair's H would be above all ten draws in 1 of 11 cases, and the same holds for R.
- **Printed without a rule:** H for each spectrum and truth; the shift of the result itself, (form − without) / without over σ, in every bin.
- **Not a gain that counts:** a smaller error with the repair is no argument for C1.
- **Order:** this check is read first. The rounding test then runs once, on the form that stays.

**What it can't show:** the trial on data (G5) was made without the repair and isn't repeated. So no run shows C1's rounding on real data with the repair; section 3 shows it on simulated data only.

## 5. Price [estimate]

| | unfoldings | node-hours |
|---|---:|---:|
| closure check: with and without the repair at four truths, and control 3 | 9 | 0.2 |
| ten control draws at four truths, only if a limit is exceeded | 40 | 0.8 |
| rounding test | 51 | 1.1 |
| **together** | **60, at most 100** | **1.3, at most 2.1; limit 2.8** |

Basis: 527 s per unfolding, eight at once on a CPU node, plus 15% for the witnesses; 135 MeV times. The runs again after an error or an invalid reading aren't included; they need a GO of their own. The bin edges for the central input are part of G7 anyway; those of the repair and the draws are eleven more sets, whose time the package has to measure. The runs use the kind of node that the production GO names. Dropping 135 MeV saves about half of G7's own runs.

## 6. What doesn't change

- Every other control, C-REPEAT included, now on the programs with the repair if it stays.
- Joseph's choice, the order of the candidates and one trial on data per candidate.
- The comparison with today's result stays a measurement without a limit. Its counterparts from version 2 don't have the repair, and the report says so.
