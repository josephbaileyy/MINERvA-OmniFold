# DECLARATION HADRONIC-COV-135: coverage of the hadronic spectra in the 135 MeV pseudo-experiments

**By** limitation-resolver, 2026-12-24, at the director's request (COV-HADRONIC-1224), for the director's binding.
**It must be bound, and on main, before any file is opened for this test.**

**Purpose.** The note shows spectra in E_avail, q3 and W, alone and in two pairs, all summed from the five-observable result. This test counts how often the rebuilt uncertainties of these spectra cover the truth in the existing 600 pseudo-experiments of the 135 MeV version. LL5D-139's reading D (`ll5d-139-20261222/AMENDMENT-1.md`, sha256 `d103fa07299a5a8d5ca8e1370d4ccce472ed1b60d457fffb395e8871e840ad94`) asks the same at 139.57 MeV. **What this test adds:** its 2,000 statistical replicas also allow a joint test of the two pairs, which reading D's 50 don't. **No new unfolding.**

**Where the rules come from.** The definitions and rules are reading D's, which took its definitions from V2-COVCMP (`v2-covcmp-20261222/DECLARATION.md`, sha256 `18dce403153c277ae6c4a68be0b5dd8fd7c22cef8d8e75e817fcf950fd15acef`). A blind author decided what reading D could not settle; those rules are marked **[blind]**. Whatever neither text says is marked **[new]**.

**What the author of this text had seen before writing it:**
- version 2's hadronic spectra on the data, with their uncertainties (the note's figures, 2026-12-23);
- V2-COVCMP's result for the muon bins, bias and coverage, from the same 600 pseudo-experiments, and the joint coverage of the sixteen cells;
- the result of the W injection at 139.57 MeV, and the note's folding tests of the hadronic spectra.

The author has seen no bias and no coverage of the five hadronic spectra from these pseudo-experiments, and knows of nobody who has computed them. That is why the author chose none of the rules marked [blind].

**The blind author** was one fresh Claude helper, asked once, on 2026-12-24.
- Question: `QUESTION-blind-author.md`, sha256 `de527e9eaadc98d9c4b191552702eee323e5c3fc96e2578f4bfebe69ebd9af1c`. It names the two masses only as versions A (135 MeV) and B (139.57 MeV).
- Answer: `ANSWER-blind-author.md`, sha256 `9bf81bdef7098248149c88ea5dab3b80cbbfd38a4ba2091737ba110e762a5f77`, stored unchanged.
- By its transcript it opened no file, and its one command computed binomial limits. Claude Code also gave it our standing instructions and the index of our notes. A search of that part for coverage, bias and joint results found no result.
- The director accepted its four decisions on 2026-12-24 and settled three further points (sections 4 and 5).

**CANNOT AUTHORIZE:** any run, fetch or NERSC contact; opening the closed copies, which needs the director's line for the program by its sha256; any note text; any change to a number or an error bar.

## 1. The spectra

| spectrum | bins | test per bin | joint test |
|---|---|---|---|
| E_avail | 7 | yes | yes |
| q3 | 7 | yes | yes |
| W | 6 | yes | yes |
| E_avail with q3 | 49 | yes | yes |
| E_avail with W | 42 | yes | yes |

- **Edges, region and sums** are reading D's: the fine edges, summed from the union histograms over all 224 muon bins, with the four unreported boxes included.
- **Events with no defined q3 or W** are in none of the histograms, so they are missing from X and from T alike. No bin is set aside for them.

**Empty bins [blind].** The 135 MeV version gets its own list, by the recipe of the 139.57 MeV list (V2-PROJ, section 1): a bin is empty if no simulated event that passes the truth selection falls in it.
- **Source [new]:** the column `fine_index`, the event's true cell on the fine grid, in `weights.npz` of version 1's projection, sha256 `0fceefcdcfcd5c48070453707b55f40e55787909f98481dadcdc82dd0897aba6`. That file also holds unfolded weights. The program reads `fine_index` by name, and no other column.
- **Check [blind]:** the same function, given `fine_index` of the 139.57 MeV table (sha256 `a207d63bdef5c4d5de79dbf8c890e88b7acedec081fa21f0c49b3562f30be78e`), must return the lists of `run-139/empty/empty.json` (sha256 `c4654203b19ca84f7caaa30021a05c1d69e078b15cb45305a1245ea9a5e15934`) exactly in all five spectra: 15 empty bins in E_avail with q3, none elsewhere.
- **Same events:** the two files have the same number of rows, 32,849,103, with equal `truth_pt` and `truth_pz` in each row (`weights139-20261223/same-rows.json`), as they should, because the two versions differ only in E_avail.
- **Order [blind]:** the list is on main before any coverage is computed.
- Bins with few events are tested. There is no threshold.
- A bin on the list is not tested. If its central value is not zero at a tune or on data, it is named in the output and in the paper. <!-- absence-ok: a rule about which bins are tested, not a claim that a test does not exist -->
- A bin that is not on the list but has a central value of zero, at a tune or on data, is "not evaluated" at both tunes, and its spectrum gets no joint test at either. A negative central value is treated in the same way **[new]**.
- The program takes out the listed and the "not evaluated" bins before it rebuilds a covariance.

## 2. When a joint test is made

All of V2-F2D's three conditions must hold, at **both** tunes **[blind]**:
1. the replicas exceed the bins by at least 32. With 2,000 replicas and at most 49 bins this always holds;
2. the matrix has full rank (eigenvalues above 10⁻¹² of the largest);
3. the smallest eigenvalue of its correlation matrix is at least 10⁻¹⁰ of the largest.

If one fails, the joint test of that spectrum is "not evaluated". No bin is merged or dropped, and no pseudo-inverse is used **[blind]**.

## 3. What is computed, per bin and per tune

Everything is reading D's section 3, with X the unfolded value and T the truth of the same pseudo-experiment. The lateral shifts and the 1.4% normalization are applied at scoring, from the draws recorded with each pseudo-experiment. No new random number is drawn for them. Bias uses X **before** those two steps, spread and coverage use X **after** them.

1. **Bias:** b = mean(X − T) / mean(T), over the 300, with its standard error.
2. **Spread:** the standard deviation of X − T over mean(T).
3. **Coverage:** the number of the 300 with |X − T| ≤ σ, where σ is the rebuilt uncertainty in that bin.
4. **The noise-free unfold:** the tune's central unfold minus its truth, over its truth. It decides nothing.
5. **Joint coverage:** the number of the 300 whose χ² over the spectrum's tested bins lies inside the 68.27% region.

**The covariance** is rebuilt at each tune by V2-COVCMP's functions: 100 flux universes, the band universes, 2,000 statistical replicas, the lateral part carried from data, the normalization and C_model. **The fluctuation term is left out,** as in reading D.

**The joint region [new, as the code already does]:** χ² uses the plain inverse of the rebuilt matrix. The boundary is the 68.27% quantile of a χ² distribution with as many degrees of freedom as tested bins. There is no correction for the finite number of replicas. The target uses the same boundary.

**The pseudo-experiments:** the 300 per tune that V2-COVCMP used (`all`), none added, repeated or replaced. If one is missing, fails its checksum or is not finite, that is a STOP **[new, as the code already does]**.

## 4. Rules

**The target** is reading D's: the probability that the additive model of the uncertainties gives, from 2,000,000 random vectors, lowered by three Monte Carlo standard errors. Each spectrum and tune has its own generator **[new]**:

| seed | E_avail | q3 | W | E_avail with q3 | E_avail with W |
|---|---|---|---|---|---|
| G18 | 4,850,510 | 4,850,520 | 4,850,530 | 4,850,540 | 4,850,550 |
| AR23 | 4,850,610 | 4,850,620 | 4,850,630 | 4,850,640 | 4,850,650 |

**Low** means that the binomial probability of so few covered pseudo-experiments is below the limit, at either tune (reading D). The limits are **[blind]**:

| family | limit | "low" at a target of 68.27% | chance to find a true 60% / 58% / 55% |
|---|---|---|---|
| the 20 bins of E_avail, q3 and W | 0.025 / 20 | 179 or fewer of 300 | 47% / 74% / 95% |
| the 91 bins of the two pairs | 0.025 / 91 | 175 or fewer | 30% / 57% / 89% |
| the five joint tests | 0.025 / 5 | 183 or fewer | 66% / 87% / 98% |

- The divisors 20, 91 and 5 stay fixed, also if bins are empty or a test is not evaluated. <!-- absence-ok: a rule about the divisors, not a claim that a test does not exist -->
- One low tune makes the result "low". The tunes are not averaged.
- If every tested uncertainty were right and the rebuilt matrices were exact, the chance of any "low" would be at most 15%: 2.5% for each of three families at each of two tunes. The limits don't correct for also having a 139.57 MeV version.
- **Coverage that is too high** has no rule. The note says that the test doesn't look for it.
- **Bias and spread are printed under no rule,** the bias also in units of σ.

**The noise of the replicas [new].** For each bin and each joint test, the program prints two numbers: the chance that a right uncertainty is called "low", with and without the noise of the 2,000 replicas. Their difference is the effect of the noise. No rule uses them.
- **"Low"** here is the largest count that is low in the real test, from its own target (lowered by three standard errors) and its family's limit. It stays fixed over the 1,000 repeats.
- **Without the noise:** the rebuilt matrix at the tune is taken as exact. One set of 50,000 errors is drawn from the additive model. The share of them that the matrix covers gives the binomial probability of a "low" count with 300 pseudo-experiments.
- **With the noise:** 1,000 times, the statistical block is replaced by the sample covariance (mean subtracted, n − 1) of 2,000 Gaussian vectors drawn from it. All other blocks, the χ² boundary and the 50,000 errors stay the same. In a bin only σ changes, in a joint test the whole matrix. The printed number is the mean of the 1,000 binomial probabilities.
- The Gaussian vectors are drawn through the eigenvalues of the statistical block, with negative ones set to zero.
- **What they cover:** a false "low" in one test. They say nothing about a "low" that is missed, or about a family of tests.
- **Where they appear:** both numbers are always in the committed table, for every test and whatever its result. The note gives them beside every "low", and they don't take a "low" back.
- One generator per spectrum and tune, which draws the errors first and then the 1,000 sets in order.
- Seeds, in the order E_avail, q3, W, E_avail with q3, E_avail with W: G18 4,850,710, 4,850,720, 4,850,730, 4,850,740, 4,850,750; AR23 4,850,810, 4,850,820, 4,850,830, 4,850,840, 4,850,850.

## 5. Which facts the note may print

tier3-design words the sentences. This table fixes only which facts they may use **[blind]**.

| result in a spectrum | may be printed | may not be printed |
|---|---|---|
| no bin low, joint low | the joint region covers too rarely at the named tune (count, target); no shortfall was detected in single bins at this sensitivity; a χ² or p-value from the **tested** covariance isn't supported at its nominal level for this spectrum | that the correlations are the cause |
| some bins low, joint not low | each low bin with tune, count, target and its bias in units of σ; no joint shortfall was detected at this sensitivity | that the joint result clears the bins, or that the low bins are chance |
| some bins low, joint low | the facts of both **[new]** | that one explains the other |
| nothing low | no shortfall was detected, per bin or jointly, at this sensitivity; the lowest fraction **[new]** | "validated", "correct", "the error bars cover" |
| no joint test | the result per bin; that joint coverage was not tested, and why; the number of untested bins | anything about a χ² or the correlations; the other mass's joint result in its place |
| 135 and 139.57 MeV differ: a bin or a joint test that was tested in both versions is low in one and not in the other **[new]** | both side by side with equal prominence, each for its own version | that one overrides the other, that the mass caused the difference, or that one version is better |
<!-- absence-ok: this table fixes what the text may say for each possible outcome; it does not claim that a result is missing -->

In the two pairs, the note may give the number of low bins, which ones and the lowest fraction, with the full list in the committed table, as in reading D.

The joint tests of the two pairs exist only at 135 MeV, so they can't differ.

**Every statement of a result also carries these facts:**
- two GENIE tunes, the 135 MeV version, without the fluctuation term;
- with a joint test or a named bin: the covered count of 300, the target and the largest count that would be "low", for each tune. With a statement about many bins: the bin with the lowest fraction, with its count and target **[new:** the blind author asked for count, target and limit always**]**;
- the number of bins tested in each spectrum;
- wherever "at this sensitivity" is used, the number from section 4's table;
- for each tune, the tested bin with the largest |b| / σ in the spectrum, as |mean(X − T)| / σ with X before the two scoring steps: its bias with standard error, in percent and in units of σ **[new]**;
- the share of the cross section that is missing because q3 or W is undefined, as reading D defines it. The two versions differ only in E_avail, so reading D's shares hold for both. If they are not ready, the sentence waits, not this test **[new]**.

**The director's rules of 2026-12-24:**
- **"Low" is a statement about the tested uncertainty only.** It is never printed as "the printed error bars are too small", because those include terms that this test leaves out (section 6).
- **Place:** every "low" is printed in the main text beside the spectrum, and in the conclusions if they quote that spectrum's uncertainty or χ². In that case the abstract quotes no uncertainty and no χ² of that spectrum.
- **139.57 MeV is the main result.** Both are always published, side by side, each once its controls have passed. Whichever is read first changes nothing in the other. The blind author advised computing both before opening either; the director decided otherwise, because all rules of both are bound before the first is read.

**If only one version has been read when the note is released, or one ends in a STOP,** the note gives the result it has and says which one is missing and why. It is added at the note's next version, whatever it shows. **[new]**

**No outcome changes a central value, an error bar or a factor.** A result for one spectrum is not carried over to another one, to the muon bins or to the sixteen cells. All bins are committed in one table, whatever they show.

## 6. What this test can't show

- **Other truths.** Both are GENIE tunes, and they share parts with each other and with the prior. The test says nothing about the bias if NuWro or GiBUU were the truth.
- **The printed uncertainty.** Version 2's error bars also hold the fluctuation term, the detector-response term and the run-period term.
- **The 139.57 MeV version.** Its E_avail is defined with another constant. Reading D tests it.
- **The noise of the replicas.** The target takes the rebuilt matrix as exact. With 2,000 replicas each statistical error is itself uncertain by about 1.6%, and that is not in the target. Section 4's two extra numbers show how much this matters. All 300 pseudo-experiments of a tune are compared with the same matrix, so it doesn't average out. In a joint test it makes χ² larger on average, which pushes towards "low". If the whole covariance came from the replicas, the factor would be at most 1999/1949 = 1.03, for 49 bins; the real effect is smaller **[new]**.
- **One simulated sample.** Each pseudo-experiment draws its own variations, but all of them, at both tunes, share the same simulated events. The binomial limit treats the 300 of a tune as independent, and each result is conditional on that sample.
- **Independence of the spectra.** All five are sums of the same histograms, so their results are not independent of each other, of the muon bins or of the sixteen cells.

## 7. Controls, each a STOP with nothing printed

1. Every file at its sha256 from V2-COVCMP's file list, with the class verdicts named there. This test needs no other pseudo-experiment, universe or replica.
2. The empty-bin checks of section 1.
3. Each union histogram sums back to its fine histogram, relative 10⁻¹².
4. For every member, each pair summed over one of its observables gives the single spectrum of the other, and all five spectra have the same total, relative 10⁻¹².
5. On the sixteen cells, the same functions on the same files give the counts, joint counts, bias and σ that V2-COVCMP committed for the reruns: the counts exactly, σ to relative 10⁻⁹ and the bias to 10⁻¹² of the truth, because the bias is a small difference of large sums. They are in `v2-covcmp-20261222/projection/run-20261223/readout.json`, sha256 `5f63a97f0672a835ae02ee077a1f0f49be49e518035e148696c9f586cc260b2c`.
6. On a made-up set with known shortfalls, the rules name the planted bins and joint tests and no others.

## 8. Order

1. This text is bound and on main.
2. limitation-resolver writes the program on V2-COVCMP's functions, tests it on made-up files, and `review` reads it.
3. The 135 MeV list of empty bins is made, checked and put on main. This step opens no pseudo-experiment.
4. The director opens the closed copies for this one program, by its sha256. Before the first file, the result's folder is closed to COVFIX and `tune-generator`.
5. **One run.** Its full output is committed before anyone reads it. **It is not opened before Amendment 2 to LL5D-139 is bound and on main,** so that the rules of both versions are fixed before the first is read. The director opens it first. **If an error in the program is found after the output was opened,** the corrected program needs a new checksum and a new line from the director. Both outputs are committed and named. The note uses the corrected one and says that there was a correction. **[new]**
6. The sentences are written from the committed output.
