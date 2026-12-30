# Estimators for a second round

bias-plan, 27 December 2026, for the director. DRAFT 4.

**The final method must do both: resist rounding and have the least bias. If no method does, today's stays, and the publication says that it fails the rounding test** (`BOTH-CONDITIONS.md`, bound on 27 December). The first tests therefore ask only that the error is no larger than today's (`ADDENDUM-1-first-tests.md`, bound). The 10% in the table is the old limit.

Simulated data only; authorizes nothing. **Not for science, COVFIX or tune-generator, and not for the agy lane before 6 January.**

[M] = measured, [E] = my estimate. Prices are for the first test only, in node-hours. **Not listed, because the first round has them:** larger trees, more iterations, networks for the same five quantities, several starts, a last fit that continues from the previous one, two cluster summaries.

## First: does the detector see it? (test 0)

There are two explanations for the bias. **I think that detector information is missing.** science thinks that one of the fits doesn't use what is there: at the tilt, the result doesn't even describe its own simulated counts, and more iterations don't help (misfit 788 after 5, 795 after 20 [M]).

**Much of this can be decided without unfolding.** In simulation we know each event's true weight. One fit predicts it from the detector quantities: (a) today's five, (b) these and about 15 simple summaries, (c) the whole particle cloud.

- **If (b) and (c) are hardly better than (a),** candidates 1, 2 and 4 are out.
- **If they are better,** we know how much there is to gain and which summaries carry it.
- **If (a) alone already predicts clearly more than our first fit finds,** science is right, and 6, 7 and 9 come first.

Truths: tilt, GiBUU, NuWro and "more protons" (the five true quantities unchanged, more protons). Price: 0.3 CPU, and 1 GPU for (c) [E]. Codex writes it, `loop-tests` runs it; earliest 5 January.

## The candidates

"10%" means: the bias falls by at least 10% on average over the three sets.

| | candidate | why it could remove the bias | first test that could reject it | price [E] | who, earliest |
|---|---|---|---|---|---|
| **1** | **15 detector summaries in the first fit:** energy near the vertex and per detector part, number, size and direction of clusters | new information about the recoil | test 0; then 10% | 0.5 | `loop-tests`, 8 Jan |
| **2** | **Learned summaries:** a network reads the cloud once and estimates available energy, q3, W and the number of protons; the trees use these | most of the cloud's information at the price of trees | test 0; must beat 1 | 0.5 + 4 GPU | Codex, 12 Jan |
| **3** | **True protons and pions in the last fit** and in the missed-event fit; the result is summed over them | lets the loop tell a change in protons from a change in energy | with 1: 10%, and "more protons" at most 10% worse | 1.0 | Codex, 8 Jan |
| **4** | **A network on whole clouds in the loop** | uses all we store | must beat 2 | 4 GPU | Codex, after 2 has passed |
| **5** | **Missed events only at the end:** the loop runs on detected events; its last fit also gives the missed ones their weight | nothing guessed enters the loop. T2K's simulated study found faster and better convergence; our older one recovered 0.79 instead of 0.51 of a tilt [M] | 10%; no truth more than 10% worse, "more protons" included | 0.7 | bias-plan, 8 Jan |
| **6** | **One direct fit in many small smooth steps** (agy) | no iterations, no pull to the simulation | our measuring stick, already written: 10% | 0.5 | after cov2d finds its files, 4 Jan |
| **7** | **One direct fit with a smooth network** (agy) | as 6, without steps | tilt, five starts: they agree within 0.2 statistical uncertainties, and 10% | 1 GPU | Codex, 9 Jan |
| **8** | **A better starting simulation:** its own 67 variations are fitted to the counts first | the bias pulls toward the start, so a closer start pulls less | 10% at GiBUU, NuWro and GENIE without MEC; no harm at the tilt | 0.5 | Codex, 9 Jan |
| **9** | **A first fit that must describe the counts:** its weights are scaled in coarse detector bins until they do | science's open point, above | tilt and GiBUU: misfit halved, and 10% | 0.5 | Codex, 8 Jan |
| **10** | **Smooth fits with one best solution,** in all three fits of the loop (below) | not mainly made for that: it goes for the rounding. It may help where trees are too coarse | error no larger than today's, and "more protons" at most 10% worse; then the rounding test. `RULES-candidate-10.md`, bound | 0.5 to 1.5 | Codex writes, `loop-tests` runs, 12 Jan |
| **1 + 10** | **More detector information with smooth fits** | as 1, in a loop that may pass the rounding test | as 10 | 0.5 to 1.5 | after 10's program |
| **3 + 10** | **True protons and pions with smooth fits** | as 3, in such a loop | as 10, with harder neutrons as for 3 | 0.5 to 1.5 | after 10's program |

**Together** about 5 CPU and 10 GPU, less if test 0 rejects some. A verdict costs another 2 to 6 for each method [E].

## Candidate 10: smooth fits with one best solution

**Joseph's wish, 26 December:** a final method without rounding error and with the least bias.

- **What it is:** the same loop as today, with the same five quantities. The trees are replaced by a sum of fixed smooth functions: eight smooth bumps along each quantity, and all products of two of them, about 680 numbers to fit. The first and the last fit are logistic regressions. The missed-event fit uses the same functions and always gives positive weights. A small fixed penalty keeps every number from running away.
- **Why it should resist rounding:** trees choose cuts, and a tiny change of the inputs can move a cut. Here nothing is chosen. With positive event weights and the penalty, each fit has exactly one best solution, and a tiny change of the inputs moves it by a tiny amount. That is a property of the formula. That it survives five iterations in a real program has to be tested.
- **It needs one more change:** today the background is subtracted, so some events have negative weights, and a separate tree fit makes them positive again. With negative weights a single solution is no longer certain, and with that tree fit the rounding problem could come back. So the simulated background is added to the simulated side of the first fit instead. All weights are then positive, and the tree fit falls away.
- **Settings:** the functions, the penalty and the point where each fit stops are written down before the first run and never chosen from a result. A setting that is picked anew in every fit could jump, as the cuts do.
- **The worry:** too stiff. It can't follow a sharp feature, or one that needs three quantities at once. The penalty also pulls toward the starting simulation where events are few. And it gives the loop no new detector information.
- **What the first test can't show:** its fake data have no background, so the changed treatment of the background is seen only in the rounding test and in the later steps.
- **Family:** "smooth fits in the loop", a new one, written down on 27 December, before any first test of this round has run. A combination, for example with 1 or 3, also belongs to the family of its other parts.
- **First test:** the same common set, reference and limits as all others (`RULES-first-tests.md`, bound). 11 runs: four truths on two splits, the starting simulation, and two controls. Its own short rules and a form come before it. `estimators` writes the rounding test.
- **My expectation [E]:** a good chance on rounding; about even on an error no larger than today's, and one in ten on 10% less.

**Families.** 1 to 9: `RULES-first-tests.md`, section 2. 10: as above. Entered on 27 December 2026, before any first test: **1 + 10** belongs to "detector information" and "smooth fits in the loop", **3 + 10** to "more true quantities in the last fit" and "smooth fits in the loop". Since each shares a family with 10, at most one of the three can be judged.

## The proton problem

In the older study, whole clouds with missed events only at the end recovered most of a tilt. But when only the number of protons changed, the result moved *away* from the truth after ten iterations (−0.19; after three still +0.13 [M]). A possible reason: the detector shows protons, but our five true quantities don't contain them, so the loop books the change as energy or q3.

- **Candidate 3 gives that change its own place.** We still report the five quantities.
- **It isn't proven.** That study's network already saw the true particles and still failed; its report leaves the cause open. So "more protons" is part of the first test for 1 to 5.
- **Neutrons stay a problem,** because we hardly see them: with energy summaries in the first fit, more neutrons did worse harm (−1.24 [M]). I'd report such a truth beside each test, without a rule.

## What limits them

- **1 to 4 add information, 5 to 10 use the same information better.** If information is missing, 5 to 10 can't cure the tilt, though they may help at GiBUU.
- **Every new input must be described well by the simulation.** That needs a check on data and new detector uncertainties, not priced here. The files with clouds keep only the twelve largest clusters, which miss 40% of the energy [M].
- **A better correction for missed events alone may do little:** at one GiBUU truth, a perfect one removed only 13% of their error [M]. Most came from the first fit.
- **5 must extrapolate** to places where few events are detected. At NuWro it was slightly worse in the older study (0.32 against 0.39 [M]).
- **6 and 7 have a bias of their own,** from their steps or their smoothness. In agy's toys, 6 had the largest single error of the new methods.
- **8 uses the counts twice,** so every replica must repeat its first step.
- **Many attempts make a lucky winner likely.** The first tests use truths that were used before, so they can only reject. The rest is the blind reader's question.

**Not taken from agy's page:** its smooth networks in the loop, which are in the first round; and its intervals, which state a wider uncertainty but don't lower a bias.

## My recommendation

1. **Test 0 first.** Then 1 together with 3 if information is missing, or 9, 6 and 7 if a fit is the cause.
2. **6, 8 and 9 in any case:** cheap, and each goes for a different cause.
3. **10's program comes first** (the director, 27 December): it is the only one on this list made for the rounding, and 1 + 10 and 3 + 10 need it.
4. **5 next; 2** only if test 0 shows that clouds help; **4** only if 2 passes.
5. **No result is read** before the blind reader has answered and that test's limits are fixed.

I give about one chance in three that any of the first nine passes its first test and the verdict. None will be ready with full uncertainties by 19 January.

**Sources.** Older study: `nd-unfolding/pet/improvement_campaign/REPORT-20260922.md`, sections 5 and 11 (available energy only, ten iterations). T2K: [2504.06857](https://arxiv.org/abs/2504.06857), section V.1. Clusters: `nd-unfolding/pet/improvement_campaign/phase_a/FEATURE_INVENTORY-20260922.md`. 788/795: science's `COMMENTS-LOOP-PAGE.md`. agy: `estimator-ideas.md` and `REVIEW-estimator-ideas.md`. 13%: the missed-event test's `readout.json`.
