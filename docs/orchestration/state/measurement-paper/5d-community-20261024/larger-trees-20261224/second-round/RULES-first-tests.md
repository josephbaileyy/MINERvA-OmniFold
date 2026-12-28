# Second round: common set, families, and the rules of the first tests (test 0, candidates 1 and 3)

bias-plan, 26 December 2026, for the director. DRAFT 5, not bound. loop-tests has read drafts 1 and 3; its judgment of the limits is worked in (`hub/loop-tests-20261224/JUDGMENT-test0-limits.md`, `29795e39…`). review has read draft 4 (`hub/review-lane-20261223/REVIEW-first-tests-rules.md`, `5475b51c…`); its points are in too. Simulated data only; authorizes no run. **Not for science, COVFIX, tune-generator or agy.**
Written without knowing any result of test D, and without opening hub/science/step1 or hub/science/weak. [E] = my estimate.
D's declaration: `hub/loop-tests-20261224/DECLARATION.md`, draft 5, `89884156…`. Its words "error", "three sets", "uncertainties" and "more protons" mean the same here.

## 1. The common set for every first test

- **Truths:** tilt, GiBUU, NuWro and more protons. The starting simulation is printed. **Splits:** 997000 and 997001. **No background** in the fake data.
- **Reference:** today's method, D's nine stored runs. They may be used once D has been read, if D's controls passed and the inputs and the loop's code have the same checksums. The new program is tied to D's by one run that must agree bit for bit (section 4). If D didn't run, or one of its controls failed, the nine are made first, in the same way.
- **G of a first test** is D's gain (`lp_rules.gain`): ln(error with the change / error today) in each of the three sets, the four truths pooled, averaged over sets and splits. An error below 0.2 counts as 0.2. Both splits are printed.
- **A method passes at G ≤ 0.90.** This G alone gives the ranking. If the first round changes today's method, the reference is run again and every G is computed again.
- **Extra truths** can reject a method. They never count in G.

## 2. Families, fixed now

| family | candidates of the list |
|---|---|
| detector information | 1, 2, 4 |
| more true quantities in the last fit | 3 |
| missed events | 5 |
| direct fits | 6, 7 |
| other starting simulation | 8 |
| first fit made to describe the counts | 9 |

A combination belongs to the families of all its parts. **Entry closes on 2 February 2027, 18:00 UTC.** A method added before then gets its family before its first test.

**From blind answer 4:** a method with a setting changed after its first test is a new method and needs its own first test. Every method goes into the list before its first test, 1, 3 and 1 + 3 each by itself, and nothing is ever removed, also not a method that never ran.

## 3. Test 0: how much of a change do the detector quantities show?

**No unfolding.** In simulation the true weight r of each event is known. A fit learns r from detector quantities on one half of the simulated events. On the other half, its predictions are summed in the true bins and compared with the true sums.

- **Events:** detected events with a true bin. Detected events outside the true phase space have none and are left out of training and sums.
- **Halves:** D's two splits. The half that makes D's fake data trains; the half that D unfolds is judged.
- **w:** the simulation's weight for detected events (`w_reco`). It weights the events in the fit and in the sums.

**The number.** In true bin b, with m the predicted weight:

e(b) = ln( Σ w·m / Σ w·r ) / uncertainty(b); E = rms of e over the bins of a set.

- Perfect information gives 0.
- **The size of the change** is E with m = 1.
- **Λ(X against Y)** = E with inputs X over E with inputs Y: four truths pooled, then averaged over sets and splits as logs, like G but without the limit of 0.2.

**Inputs**

| name | quantities |
|---|---|
| **five** | today's five reconstructed ones |
| **five + 2** | and D's two: energy sum and number of the stored clusters |
| **five + 15** | and the fifteen below, which include D's two |
| **shuffled 15** | five + 15, with the fifteen swapped between events: one random order for all fifteen together, in each half by itself, seed 1. The same number of columns, but nothing new in them: the comparison for five + 15 |
| **shuffled 13** | five + D's two + the other thirteen swapped in the same way: the comparison for "more than D's two" |
| **cloud** | the five and every stored cluster (energy, position, z), read by a network. GPU, own form; for candidates 2 and 4 only |
| true | the true values of the five: control |
| **today's first fit** | the loop's own first fit in iteration 1 (100 trees, 8 leaves, five quantities), which sees only the two samples, never r. Summed over the same half as the regressions. It has learned from both halves, so it is judged on events it has seen; that may make it look slightly better |

**The fifteen,** from the at most twelve stored clusters, sorted by energy (MeV, mm; empty places have energy 0 and are left out): 1 energy sum; 2 number; 3 to 5 the three highest energies, 0 where there are fewer; 6 the highest over the sum; 7 number of clusters with at least a tenth of the sum; 8 energy-weighted mean z; 9 its spread (energy-weighted standard deviation); 10 smallest z; 11 largest minus smallest z; 12 energy-weighted mean position; 13 its spread, as in 9; 14 energy up to 200 mm in z behind the cluster with the smallest z, that cluster included; 15 energy more than 1000 mm behind it. Without a cluster all are 0. The file has no view, time or vertex. So the smallest z isn't always the interaction point, and 12 and 13 mix positions from three views; they are weak.

**The learner** is the same for every row but cloud and today's first fit: LightGBM regression of r with squared error, 63 leaves, learning rate 0.05, at most 2,000 trees, seed 42. A tenth of the training half, drawn with seed 42, is held out; the fit stops after 50 trees without a gain there and keeps the best number. The cloud network's settings are fixed in its own form.

**Words, fixed now**

| Λ | the report says |
|---|---|
| at most 0.95, in each split | "clearly more" |
| above 0.98, in each split | "hardly more" |
| anything else | "a little more" |

If "clearly more" would no longer hold with one of the four truths left out, the report names that truth.

**The words describe one step only.** What is left after one step is mostly what the detector shows well. What is left after five iterations is mostly what it shows badly. So a small gain in one step can become a large one, and the reverse (loop-tests, with an example: 1% after one step, 20% after five). "Hardly more" therefore stops no candidate. "Clearly more" is asked for only where a second try after a failure needs a reason.

**What follows**

| result | consequence |
|---|---|
| five + 15 against shuffled 15 | says what to expect of candidate 1; **1 runs in any case,** unless D fails (below) |
| five against today's first fit: "clearly more" | the first fit leaves out what its own quantities show; 9, 6 and 7 come first |
| five against today's first fit: "hardly more" | in iteration 1, the first fit isn't the cause |
| cloud against five, and against five + 15 | no stop from one step. The clouds are expensive, so a stop is worth having there: the ratio **after five steps** is above 0.95 in each split. Their own form fixes how that is computed, before any cloud is read |

**If D fails** (the director, 25 December): **on the gain,** candidate 1 runs only if five + 15 against **shuffled 13** is "clearly more". **At more protons,** 1 runs only together with 3. **On both,** both conditions hold. If 1 falls out here, 3 runs alone. **If D ends without a result** (a control failed or a run is missing), that is neither a pass nor a failure: 1 runs as if D hadn't failed, and the report says so. One weakness of the rule after a failure is known: it can miss a gain that only shows after several iterations. It stays, as a higher bar for a second try.

**Controls.** One that fails voids the lines that need it.
- The events of the cluster file are the event file's (D's control 3).
- With the **true** values, E is at most a quarter of the E of the five, in each set, pooled over tilt, GiBUU and NuWro. Otherwise the learner is too weak, and no word but "clearly more" is given.
- **The learner can use an extra column:** at more protons, shuffled 15 with one of its columns (the number of clusters) replaced by the true number of protons explains at least half of the variance of r, and at least twice what shuffled 15 explains. 2 more fits. Otherwise the learner is too weak, as above.
- No event is used both to train and to judge a regression.

**Printed, no rule:** E with the true inputs beside E with the five, for every truth and set, so that a reader sees how far the learner's own floor lies below the numbers compared; Λ for each truth, set and split, and with each truth left out in turn; shuffled 15 against five, to show what useless columns alone do; the size of the change, and E over it (not at more protons, where it is close to 0); the share of the variance of r that is explained; which of the fifteen the trees use most.

**What test 0 does not mean**
- **It is no limit on what an unfolding can recover.** `SCOPE-HANDOFF-20260922.md`, line 192, warns against exactly that reading: the fits get true weights that no real analysis has. No sentence of ours may call E a bound or an expected bias.
- It says nothing about missed events, the last fit, background, noise or real data.
- "Clearly more" doesn't show that the loop will use the information. Only the first test of a candidate does.
- The two splits share about half of their events, so they aren't two independent confirmations.
- "Hardly more" holds for one step, these inputs, four truths and this learner, and for the twelve stored clusters: they miss part of the energy.
- At more protons the true spectra don't change, but those of the detected events can, if detection depends on the number of protons. So E there mixes that with what a fit books wrongly.

**Price [E]:** 58 fits, 0.6 to 0.9 node-hours, cap 1.0; nobody has timed fits of this size yet, so the first one is timed before the rest start. The cloud: 1 GPU hour.

## 4. Candidates 1 and 3: first tests

**Three methods, each with its own G:**

| method | what changes |
|---|---|
| **1** | the first fit also gets the fifteen summaries, in all iterations |
| **3** | the last fit and the missed-event fit also get four true quantities: number and summed kinetic energy of protons, number and summed energy of charged pions (from the at most twelve stored particles). The result is summed over them. Kinetic energy is total energy minus mass, for pions too, and at least 0. Masses: Particle Data Group, checked at the source when the program is written |
| **1 + 3** | both |

**Which run:** all three; 3 alone if D has failed and test 0 then stops 1; **3 and 1 + 3** if D has failed at more protons and 1 isn't stopped. I expect little from 3 without new detector information, but nobody has tested that. Beside 1 it also shows what 1 + 3 owes to each part.

**Ruled out if one of these holds,** each method by itself:
1. G is above 0.90 on the common set.
2. At **more protons** the error grows by more than 10% in any of the three sets (D's rule).
3. At **harder neutrons** it grows by more than 10% in any of the three sets.
4. A bin has no value at one of these five truths. If only today's method has none there, that bin gets the change's error in both, as in D.

"Grows by more than 10%" is the mean of both splits, with the limit of 0.2, as in D.

**Harder neutrons** is an extra truth. More protons changes exactly a number that 3 is given, so 3 could pass there too easily. This truth changes something that no method is given: the summed kinetic energy of the stored neutrons. Weight: 1.3^(that energy / 0.2 GeV, at most 5), so between 1 and 3.7, then scaled so that every fine cell of the five observables keeps its total in each half. Today's method needs two new runs there.

**Printed, no rule:** the fifteen shuffled at tilt, GiBUU and more protons, both splits; each truth, set and split; the starting simulation; 1 + 3 against 1; the share of events with twelve stored particles. (The file keeps the twelve with the highest total energy, so in busy events pions are lost first.)

**Controls:** D's 1, 3, 6 and 8. At GiBUU, split 997000, today's method through the new program equals D's stored run bit for bit. With the four true quantities set to a constant, method 3 equals today's bit for bit. Constants can't show that the real columns arrive. So in every fit, each extra column is compared with the file at the same events, by checksum. At harder neutrons every fine cell keeps its total in each half (D's control 6). At least 98% of the missed events have a stored particle; otherwise the four quantities would often be empty zeros, 3 and 1 + 3 aren't run, and the director is told.

**What a pass means:** the method stays in the round. Nothing more; the truths have been used before.

**Price [E]:** 43 runs (33 of the three methods, 6 of method 1 with the fifteen shuffled, 2 of today's method at harder neutrons, 2 controls), about 0.9 node-hours at D's measured times, which had five columns, and one pass over the 6.6 GB cluster file for the summaries, pions and neutrons (0.2). Cap 1.5.

**If 3 runs alone:** 15 runs: 3 at the four truths and harder neutrons on both splits (10) and at the starting simulation (1), today's method at harder neutrons (2), and the two control runs, today's method at GiBUU and 3 with constants. The shuffled runs fall away; rules, other controls and prints stay. The pass over the cluster file is still needed for protons, pions and neutrons. About 0.5 node-hours in all, cap 0.8.

**If 3 and 1 + 3 run:** 32 runs: 11 each, 6 of 1 + 3 with the fifteen shuffled, 2 of today's method at harder neutrons, 2 controls. About 0.8 node-hours in all, cap 1.2.

## 5. Before it is bound

- **loop-tests** has judged the two limits, without knowing D's result or science's: 0.95 stays; 0.98 stays as a word but stops nothing. The argument in draft 3 for a stop at 2% was wrong, and is gone.
- **review** has read definitions, controls and consistency, without comment on the two limits: it knows science's result.
- **Decided by the director on 26 December:** D's nine runs may be the reference here too, under the conditions of section 1. Test 0 stops candidate 1 only after a failure of D, and 3 then runs alone. The weakness of that rule is accepted.
- **New since then, for the director's eye:** what holds if D ends without a result (section 3), and the run list for 3 and 1 + 3 (section 4).
