# DECLARATION (draft 5): four first tests of changes to the unfolding loop

**By** loop-tests, 24 December 2026. bias-plan has read draft 3, the director draft 4. **Not bound without the director's word on this file's sha256. It authorizes nothing:** no run, no NERSC contact, no change of the method, no note text.
**Each test can only rule its change out.** A change that survives has shown nothing yet; it gets rules and a price for a full test (6 January).
Simulated truths only, and only shapes that earlier studies used. D1 to D4, the kept truths and real data aren't touched.
Draft 5 is draft 4 without the exception in test A, as the director decided (section 12). `draft-4-to-5.diff` shows every change.
`P` = `docs/orchestration/state/measurement-paper/5d-community-20261024`. **[M]** = measured, **[E]** = my estimate. Code read at origin/main `8caad2233`.

## 1. The questions and the numbers that decide

**The error** of a run is ln(unfolded / true) in units of today's uncertainty, as in the bound rule for a new method. It is taken as an rms over the bins of each of three sets: the sixteen cells, (E_avail, W) with 42 bins and (E_avail, q3) with 34. Truths are pooled as root mean square.
**Small errors:** in A, C and D an error below 0.2 counts as 0.2, as in the bound rule. That rule sets the limit on a set's pooled error; I also use it wherever a single truth is judged or printed.
**The gain** (A, C and D) is the bound rule's: ln(error with the change / error today) in each set, averaged over the three sets and the two splits, and turned back into a ratio. "10%" means a ratio of 0.90.

| test | question | the change is ruled out if |
|---|---|---|
| **N, network** | In the last of the loop's three fits, given the true weights: does a network leave less error than trees? | no network variant leaves **less than half** of the larger trees' error at the tilt, or at GiBUU without leaving more than small trees at the tilt |
| **A, averaged start** | Does the average over three starting simulations come closer to the truth? | the gain is **below 10%** at three truths that share no generator with a start. |
| **D, detector information** | Does the result improve if the first fit also gets the two cluster summaries? | the gain is **below 10%** at four truths, one of which changes only the number of protons; **or** at that truth the error grows by **more than 10%** in any of the three sets |
| **C, continued last fit** | Does it help if the last fit learns only what is still missing, instead of the whole change again in each iteration? | the gain is **below 10%** at three truths, after five iterations and after ten |

**Where the numbers come from:** half is bias-plan's page (row 3). 10% is the average gain that the bound rule asks of a new method over the same three sets. For A the page had 25% in the sixteen cells alone. I use the lower number, so that a test which can only reject doesn't reject too easily.
**The limit at "more protons"** is a loss as large as the gain we ask for. It is the mean over the two splits of ln(error with the summaries / error today), set by set, with the lower limit of 0.2; both splits are printed. The bound rule allows 5% per set, but for errors pooled over several truths. One truth and two splits scatter more, and this test shouldn't reject by chance. Each set counts by itself, so that a gain in one can't hide a loss in another.
**Measured values decide,** without an error bar; in A, C and D the mean of two splits. Both splits are printed. A change that misses its number is out for these inputs and this design, not in general.

**What I expect [E]:**
- **A will most likely be ruled out.** If the pulls of the starts simply add, FD-PRR's committed biases give no gain in the sixteen cells: 6.04% before, 6.05% after (`basis/linear_average.py`, 135 MeV). For the two spectra I have no such numbers.
- **N is open, with a warning.** In an older test, networks left 6 to 9% of a simple E_avail change, trees 0.1% [M, `SCALAR_REFERENCES-20260922.md`, section 4.5].
- **D will probably be ruled out.** Reconstructed q3 and the same two summaries together gave trees 0.003 more recovery at one truth [M, same file]. The tilt in q3 wasn't tested there.
- **C is open.** The last fit alone leaves 2.4% of the tilt's 6.0% in the sixteen cells [M, Tier 3]. If errors add in squares, C can gain at most 8% there, so it needs its gain in the spectra.

## 2. What is common

- **Estimator:** version 2's five-observable one at 139.57 MeV: 100 trees with 8 leaves, five iterations. Noise-free fake data; half of the simulation makes it, the other half is unfolded. Every tree run has the usual training seed 42, so runs differ only in what is being tested.
- **Splits:** 997000 for everything, and 997001 as the second one for the judged runs of A, C and D. I found neither in a study on main. With the usual 991000, my reference runs would repeat numbers of the larger-tree test, which are still closed, and of the missed-event test, which are closed to some lanes.
- **Truths** (J: judged; P: printed only)

| truth | what it is | N | A | D | C |
|---|---|---|---|---|---|
| tilt | the known tilt in q3, +0.3; smooth in q3 | J | J | J | J |
| GiBUU | ratio file at 139.57 MeV; one constant per fine cell | J | J | J | J |
| older GiBUU | an earlier GiBUU's change in E_avail alone | | J | | |
| NuWro | ratio file at 139.57 MeV; one constant per fine cell | | | J | J |
| more protons | each event × 1.3^(number of stored true protons), then scaled so that every fine cell of the five observables keeps its total | | | J | |
| starting simulation | no change | P | P | P | P |

- **Uncertainties:** those of the larger-tree test: 135 MeV for the sixteen cells, version 2's preliminary ones for the spectra (`spectra_sigma.json`).
- **Also printed, for comparison with earlier studies:** the rms over the sixteen cells of (unfolded − true) / starting simulation; each set and each truth by itself; and every set in which a change is more than 5% worse.

## 3. Test N: the network in the last fit

**Definition: Tier 3's arm OP** (`P/fd/tier3-20261110/`, section 3.3). Every event gets its true weight in place of the first fit and the missed-event fit. The last fit and the extraction run as usual, so what remains is this fit's error. Fake data, half-sample and extraction are OP's.

| last fit | variants |
|---|---|
| small trees, larger trees (400 trees, 31 leaves), as classifiers | one fit each |
| **network 1:** the one already in `omnifold_nn_core.py` (64-128-64), written in torch; at most 20 epochs instead of 50 | three training seeds |
| **network 2:** 128-128-128-128, falling learning rate, at most 20 epochs | three training seeds |
| **regression** of the weight itself, with larger trees and with network 2 | one fit; three seeds |
| small trees, continued over five rounds as in test C | one fit; printed |

- **The link to Tier 3:** it found 2.43% at the tilt and 2.71% at GiBUU for small trees (135 MeV, split 991000), and 2.71 to 2.93% at GiBUU over five splits. My small trees give the same quantity at 139.57 MeV and the new split. Tier 3 read only the sixteen cells; the two spectra are new.
- **One difference:** OP runs two iterations, the second as a check. The networks run one, because the second sees the same input.
- **Rule, exactly:** the variant's error divided by that of the larger trees as a classifier, averaged over the three sets (as logs). Network variants are network 1, network 2 and the regression with network 2. N survives if at least one network variant is below 0.5 at the tilt; or below 0.5 at GiBUU, with on average no more error than small trees at the tilt. For a network the mean of the logs over its seeds counts; the largest is printed. Each set's own ratio is printed beside the average, because one set with a very small error can carry it. Taking the best variant is safe, because this test can only reject.
- **No lower limit of 0.2 here.** It would decide the test beforehand: the last fit alone leaves about 2.4% in the sixteen cells, roughly 0.2 to 0.4 of the uncertainty [E]. Half of the larger trees' error would then often lie below 0.2, and no network could pass. The result with the limit is printed beside it. The price: a network that halves an error which hardly matters can survive, and the report says so if that happens.
- **One split:** in Tier 3 the splits moved this error only between 2.71 and 2.93% at GiBUU.
- **Why the two truths count differently:** GiBUU's weights are steps with exactly our cell edges. Trees can copy them, a smooth network can't, and a real model has no such steps. So a network that does well at the tilt isn't rejected for GiBUU's steps; if it leaves more than small trees there, the report says so. The tilt favours the network.
- **At most 20 epochs** is a limit of price, not of quality: about 50,000 training steps for a classifier. The loss of every epoch is kept and printed at the read. If no network passes, the result holds for this much training.
- **Undefined true values:** 2,801 of the file's 32.8 million simulated events have no true q3 or W; they are stored as -9999 and lie in no fine cell. For the networks such a value becomes its column's smallest defined one. Trees keep the file's values, as today.
- **What the small trees show besides:** how much of today's error in the two spectra comes from the last fit alone. It has no rule. If that share is small at the tilt, neither larger trees in the last fit nor C can cure the tilt.
- **How little a pass means:** in the sixteen cells even a perfect last fit gains only 8% at the tilt and 7% at GiBUU, if errors add in squares. The full test must put the network into all three fits.
- **At the starting simulation** every fit should give 1. What network 2 invents there is printed (one seed).

## 4. Test A: the average over starting simulations

- **Starts:** today's simulation, GENIE with 2p2h, NuWro. The last two are today's events with the ratio files' weights. The change acts on the half that is unfolded and on the efficiency's denominator, not on the fake data or the background.
- **Average:** the plain mean of the unfolded cross sections, fine cell by fine cell. Reference: today's start alone, from the same runs.
- **Judged truths:** only those that share no generator with a start. That leaves out NuWro, W1 and W3 (made from NuWro) and GENIE with 2p2h and W2 (made from GENIE).
- **The weak points of what is left:** two of the three truths are GiBUU's, and the tilt is no generator at all. Every truth here is also made by reweighting today's events, as all our truths are.
- **GiBUU alone is printed beside the pooled gain,** without a rule. The tilt and the older GiBUU each change one quantity of today's simulation and leave the rest, so they lie close to today's start and favour it over the average (bias-plan). By the simple sum the bias in the sixteen cells goes from 7.2% to 6.3% at GiBUU, a gain of 12%, but from 6.0 to 6.7% at the tilt and from 4.6 to 5.1% at the older GiBUU.
- **What "ruled out" means here:** the plain average over these three starts, at these truths. It is no verdict on weighted averages or other starts.
- **Printed, without a rule:** the starting simulation as truth. By the simple sum its bias rises from 0.1% to 1.7%. The larger-tree test allows 0.5%, so a survivor would meet that limit next.

## 5. Test D: cluster summaries in the first fit

- **The two summaries:** the energy sum and the number of the stored clusters, at most the twelve with the most energy. They come from `of_inputs_pc_fullcloud.npz`. Its simulated events are in the same order as those of our earlier event file: four arrays are identical byte for byte [M, `PET_UQ_PRODUCTION_STATUS.md`]. The 139.57 MeV file was made from that file; its rows stayed, and only true E_avail and the efficiency's denominator changed [M, `docs/orchestration/state/v2-20261130/eavail139/binding1/receipts/fetch-run2-20261203/`]. The first of these two records is a table in a status file, so control 3 checks it again.
- **No background** in the fake data, in every run of this test, so that only simulated events need the summaries. In Tier 3 this changed today's bias by at most 1.4% of itself [M, sixteen cells].
- **Only the first fit** sees the new columns, in all five iterations.

| runs, first split | truths | number |
|---|---|---|
| as today (five observables) | tilt, GiBUU, NuWro, more protons, starting simulation | 5 |
| with the two summaries | the same | 5 |
| with the two summaries, shuffled between events | tilt, GiBUU, more protons | 3 |
| with true q3 and true W instead | tilt, GiBUU | 2 |

- **Shuffled:** shows what two useless columns do. At "more protons" it runs on both splits, so that a loss just above the limit can be told from what useless columns do there. **True q3 and W:** shows what a perfect measurement of these two brings in the first fit **with today's trees**. If it brings little, that doesn't show that missing information isn't the cause: small trees may be unable to use better information. Both are printed, without a rule.
- **More protons:** the weights are scaled in each half of the simulation by itself, so the true spectrum of the five observables doesn't change at all, so whatever the result shows beyond the starting simulation is an error. An older network with whole particle clouds moved away from the truth when the number of protons changed. In a pooled gain over four truths such a failure could be hidden, so this truth has its own limit (section 1).
- **If D survives** as far as step C of the page, that step needs another truth of this kind; this one is then used up.
- **If D is ruled out,** only simple summaries are out. Whole clusters stay open.

## 6. Test C: the last fit continues

- **Today:** in every iteration the last fit compares the starting simulation with the simulation carrying the new weights. It learns the whole change again, always with 100 trees.
- **Here:** it compares the simulation carrying the *previous iteration's result* with the one carrying the new weights. The new result is the previous one times what this fit finds. The first iteration is the same as today.
- **What stays the same:** the number and size of the trees in each fit, the first fit, the missed-event fit, and the quantity the fit aims at: the mean new weight at given true observables. After k iterations the result rests on up to 100·k trees.
- **Runs:** ten iterations, with the result after five kept. Both are compared with today's method after five. C survives if either gains at least 10%.
- **A trap:** ten iterations alone also change something. In the sixteen cells today's method gained 4% from them [M, ten truths, 135 MeV], which is below the limit. If C passes only after ten iterations, the report says beside the result that about 4% of it could come from the iterations alone. A survivor needs today's method with ten iterations beside it in the full test.
- **More trees are also more capacity.** If C survives, this test can't tell its idea apart from simply having larger trees, and the report says so.
- **The idea** is science's (`COMMENTS-LOOP-PAGE.md`, point c). It acts on the same possible cause as larger trees. science knows of no paper that tests it with trees, and I haven't searched.

## 7. Controls

A failed control voids its own test; 1 and 2 void all four.
1. **Inputs:** every file matches its pinned sha256; the 139.57 MeV lists are checked as in the larger-tree test.
2. **Same estimator:** at GiBUU, today's setting through the new code equals the unchanged runner bit for bit (one extra run).
3. **Same events (D):** `w_truth`, `w_reco`, `pass_reco` and `pass_truth` of the cluster file and the 139.57 MeV file are identical, and so are reconstructed pT and p∥. If not, D doesn't run and I ask the director.
4. **Starts (A):** weights are positive, and the efficiency in each fine cell is unchanged to 1e-9.
5. **Fits (N):** the true weights are met to 1e-12 (Tier 3's tolerance); trees, leaves, layers, epochs and seeds are read back from the fitted objects.
6. **More protons (D):** every fine cell keeps its total in each half to 1e-9. Every detected event has a true q3 and W; those stored as undefined are counted.
7. **Continued fit (C):** the result after iteration 1 equals today's bit for bit, and in every iteration the weights are rebuilt from the fits' outputs, as the tracer does today.
8. **The reader** is tested on made-up files, with each number of section 1 tried on both sides.
- **No value in a bin** (zero, negative or not finite), as in the bound rule: a change with such a bin at a judged truth is ruled out. If only the reference has one, it is given the change's error in that bin. The number of such bins is reported.
- Until the read the jobs print only pass or fail, counts, times and control deviations. All tests are read once, together.
- **Lost runs:** one unchanged repeat after a technical failure, on its own signed line. If a run that a rule needs is still missing, that test has no result.

## 8. Price

| part | runs | node-hours [E] |
|---|---|---|
| first split | A 12, D 15, C 4 with ten iterations, today's reference at NuWro 1, control 2 1: 33 unfolds | |
| second split, judged truths and the shuffled run | A 9, D 9, C 3 with ten iterations, today's reference at NuWro 1: 22 unfolds | |
| **A, C, D and control 2 together** | 55 unfolds, eight at once; 527 s for five iterations [M, 135 MeV] | 1.25 |
| D: summaries and proton numbers from the 6.6 GB file | 1 | 0.2 |
| N: trees | 12 fits | 0.15 |
| N: networks | 19 fits, four at once: about 11, 34 and 17 minutes each for network 1, network 2 and the regression | 1.7 to 2.5 |
| **total** | | **3.3 to 4.1, cap 4.5** |

- **The network's time** comes from a fit on one NERSC CPU node on 23 December: 173 s for 20 epochs on 3.34 million rows with 32 threads, that is 2.6 microseconds per row and epoch [M, commit f2bfd301, job 63793495]. I scaled it to 26 million training rows and to the size of my networks [E]. That fit ran alone on its node; the upper number allows for fits that are 1.5 times slower side by side.
- **Draft 3 was wrong here:** its 15 minutes per fit would have been almost 3 hours for network 2 with 100 epochs.
- **A first job times one fit of each kind.** If the total would pass the cap, every network gets two seeds instead of three. If that isn't enough, nothing more starts and I ask the director.
- Account m5425, CPU.

## 9. Order

bias-plan's read → the director binds this text (27 December) → code and tests, read by `review` (30 December) → first job, then the rest → one read (3 January) → rules and price for each survivor (6 January).
The fourth test fits into these dates: it changes only a wrapper around the last fit. **If time gets short, it is dropped,** and A, D and N stay on time.
The network is written as an estimator with the loop's own interface (`fit`, `predict_proba`, `predict`), so that all three fits can use it later.
Results go to bias-plan, review and the director only, not to science, COVFIX or tune-generator. Commit messages say what ran.

## 10. What these tests can't show

- That a surviving change makes the method better: the truths are used up, and there are only two splits (one for N).
- Anything about noise, rounding, the total uncertainty or real data. C reuses each iteration's fit in the next, so its rounding noise could grow; nobody has measured that.
- N: anything about a network in the first two fits. A: other starts or weighted averages. D: whole clusters.
- Only "more protons" goes beyond the five observables; every other truth acts through them alone.

## 11. What the director answered (24 December 2026, on draft 2)

1. **N's larger-tree fit** may be read with the other tests, before the larger-tree test's own read. It uses old truths and enters no grade. The larger-tree test decides its section 5 only from its own runs.
2. **D's runs with true q3 and W** may be made, with the limit on the wording that section 5 now has.
3. **"More protons" with fixed totals** counts as a used truth.
4. **10% over the three sets** is the limit for A, C and D.

## 12. What changed after bias-plan's read of draft 3

bias-plan agreed to the 10% limit at "more protons" and to N without the lower limit of 0.2. New since then:

1. **N:** GiBUU's steps can no longer reject a network that passes at the tilt (bias-plan).
2. **A:** bias-plan proposed the result "open" if the gain at GiBUU alone is at least 10%. **The director decided against it:** by my own sum it would probably apply, and the test would then cost its hours and decide nothing. GiBUU alone is printed instead.
3. **D:** the shuffled columns also run at "more protons", on both splits (bias-plan).
4. **N:** at most 20 epochs instead of 50 and 100, and only network 2 runs at the starting simulation, because the networks cost much more than I had guessed (mine).
5. The wording of the logs, C's two limits and the order of events (bias-plan); undefined true values, and the weights of "more protons" in each half (mine).
