# AMENDMENT 1 to DECLARATION LL5D-139 (DRAFT rev 2): coverage of the hadronic views

**By** coverage-139, 2026-12-23, at the director's request, for the director's binding. tier3-design checked on 2026-12-23 that the definitions carry over (rev 1), and rev 2 has the additions they asked for.
**Amends** `ll5d-139-20261222/DECLARATION.md`, sha256 `a362b254a72d4a14cc29178b649ab27cc26f45e5514c4e919261aa0734d25bfd`. It adds one reading, D, beside A, B and C. Nothing in the bound text changes.

**Purpose.** The note shows spectra in E_avail, q3 and W summed from the five-observable result, and says that their coverage has not been tested. This reading tests it, from the same pseudo-experiments. **No new unfolding.** <!-- absence-ok: quotes what the note says today; the search is under 'Known before writing' -->

**Known before writing.**
- The author knows LL5D's outcome on the sixteen cells at 135 MeV: joint coverage is low at both tunes. The mean offset from the truth reaches 0.79 σ (G18) and 0.75 σ (AR23) in single cells (`bias_over_sigma` in `fd/receipts-ll5d/readout/node/readout-g18.json` and `readout-ar23.json`, reading `all`).
- No pseudo-experiment of LL5D-139 exists. Its calibration was submitted on 2026-12-23. Neither the author nor tier3-design opens its output before this text is bound. The calibration holds nothing about these views.
- We know of no earlier test of the coverage of these views, at either mass.
  Search: coverage near P-Eav, P-q3, P-W, J-Eav, or hadronic view, spectrum, variable or observable @ 40e00ffdedaddf26c1026a381df6533729aba1ce, in `docs/orchestration/state`, `docs/notes` and `nd-unfolding`. The search leaves out the folders that are closed to this lane.
- The author has not opened the results of V2-COVCMP's pseudo-experiments.

**CANNOT AUTHORIZE:** any run, fetch or NERSC contact; any note text; any change to a number or an error bar of version 2.

## 1. The five views

The bins, edges and region are those of the projection declaration (V2-PROJ, section 1).

| view | bins | test per bin | joint test |
|---|---|---|---|
| E_avail | 7 | yes | yes |
| q3 | 7 | yes | yes |
| W | 6 | yes | yes |
| E_avail with q3 | 49 | yes | **no** |
| E_avail with W | 42 | yes | **no** |

- **Sums.** Every view is summed from the union histograms over the whole muon range, all 224 muon bins. The four unreported boxes are included.
- **Events with no defined q3 or W** are in none of the histograms, so they are missing from X and from T alike. V2-PROJ leaves them out of these views too, so no bin is set aside for them.
- **Empty bins** are those of V2-PROJ's committed list, `run-139/empty/empty.json`, sha256 `c4654203b19ca84f7caaa30021a05c1d69e078b15cb45305a1245ea9a5e15934`. They are shown blank and not tested. By that list 15 of the 49 bins of E_avail with q3 are empty, and none in the other four views. The checksum and these counts are from tier3-design; the author has not opened the list, and the code checks both. So 34 and 42 bins of the two joint views are tested, and all 20 of the single ones.
- **A bin that is not on that list** but whose central value is zero, at a tune or on data, is printed as "not evaluated", with its name. A view with such a bin gets no joint test.

## 2. Which views get a joint test

A joint test needs the inverse of the covariance, and 50 statistical replicas support that only for few bins. The rule is V2-F2D section 4.3's, as in V2-COVCMP. All three conditions must hold at the tune:
1. the replicas exceed the bins by at least 32 (50 − bins − 2 ≥ 30), so **at most 18 bins**;
2. the matrix has full rank (eigenvalues above 10⁻¹² of the largest);
3. the smallest eigenvalue of its correlation matrix is at least 10⁻¹⁰ of the largest.

- **E_avail, q3 and W** meet condition 1. If condition 2 or 3 fails at a tune, the joint test of that view is "not evaluated" there.
- **The two joint views** have 34 and 42 non-empty bins, so they get no joint test.

## 3. What is computed, per bin and per tune

The definitions are V2-COVCMP's section 3, as bound for the muon bins. X is the unfolded value and T the truth of the same pseudo-experiment. Two steps are drawn at scoring, not unfolded: the lateral shifts and the 1.4% normalization. Bias uses X **before** those two steps. Spread and coverage use X **after** them.

1. **Bias:** b = mean(X − T) / mean(T), over the 300, with its standard error.
2. **Spread:** the standard deviation of X − T over mean(T).
3. **Coverage:** the number of the 300 with |X − T| ≤ σ, where σ is the rebuilt uncertainty in that bin.
4. **The noise-free unfold:** the tune's central unfold minus its truth, over its truth. It is printed beside the bias as a check and decides nothing. It is one of the 227 unfolds per tune, so nothing new is unfolded.
5. **Joint coverage,** where section 2 allows it: the number of the 300 whose χ² over the view's non-empty bins lies inside the 68.27% region.

**The covariance** is rebuilt at each tune as for the muon bins, by the same functions: 100 flux universes, the band universes, 50 statistical replicas, the lateral part carried from data, the normalization and C_model. **The fluctuation term is left out,** as in reading A.

**Fixed, as in section 3 of the declaration:** 300 per tune, none added after grading. None of these numbers is computed before all 600 pseudo-experiments exist and have passed their class check.

## 4. Rules

**The target** is V2-COVCMP's: the probability that the additive model of the uncertainties gives, from 2,000,000 random vectors, lowered by three Monte Carlo standard errors. This model is the one behind the tested σ: 50 statistical replicas, no fluctuation term. Each view and tune has its own generator:

| seed | E_avail | q3 | W | E_avail with q3 | E_avail with W |
|---|---|---|---|---|---|
| G18 | 4,850,310 | 4,850,320 | 4,850,330 | 4,850,340 | 4,850,350 |
| AR23 | 4,850,410 | 4,850,420 | 4,850,430 | 4,850,440 | 4,850,450 |

A search of main at 40e00ffd found none of these numbers. It leaves out the folders that are closed to this lane. The search is repeated at the code's own commit, by the declaration's section 2.

**Low** means that the binomial probability of so few covered pseudo-experiments is below the limit, at either tune:

| family | limit | "low" at a target of 68.27% | chance to find a true 60% / 58% / 55% |
|---|---|---|---|
| the 20 bins of E_avail, q3 and W | 0.025 / 20 | 179 or fewer of 300 | 47% / 74% / 95% |
| the two joint views, 91 bins (76 tested) | 0.025 / 91 | 175 or fewer | 30% / 57% / 89% |
| the three joint tests | 0.025 / 3 | 184 or fewer | 70% / 89% / 99% |

- The divisors 20, 91 and 3 stay fixed, although 76 of the 91 bins are tested, and also if a test is not evaluated. <!-- absence-ok: a rule about the divisors, not a claim that a test does not exist -->
- If every error bar were right, the chance of any "low" in reading D would be at most 15%: 2.5% for each of three families at each of two tunes.
- **Bias and spread are printed under no rule,** the bias also in units of σ.

## 5. Which facts the note may print

tier3-design words the sentences. This table fixes only which facts they may use.

| result | facts that may be printed |
|---|---|
| one or more of the 20 bins low | view, bin, tune, count and target of each, with its bias in units of σ |
| none of the 20 low | no shortfall per bin was detected in these views at this sensitivity; the lowest fraction |
| one or more bins of the two joint views low | their number, which bins, the lowest fraction; the full list in the committed table |
| none of them low | the same as for the 20, with this family's sensitivity |
| the joint test of a view low | view, tune, count and target |
| the joint test of a view not low | no joint shortfall was detected in that view at this sensitivity |
| a test not evaluated | which one, and why |
| always, for the two joint views | their joint coverage was not tested, because 50 replicas can't support it |
| always | the largest bias per view, with its standard error, in percent and in units of σ |
<!-- absence-ok: this table fixes what the text may say for each possible outcome; it does not claim that a result is missing -->

**Every statement of a result also carries these facts:**
- two GENIE tunes, at 139.57 MeV, without the fluctuation term;
- the number of bins tested in each view: 7, 7, 6, 34 and 42;
- the share of the cross section that is missing from these views because q3 or W is undefined, at each tune. It comes from the truth alone: V2-PROJ's pinned kinematics table, the tune's ratio file, and the function that weights the pseudo-data.

**What no outcome allows:**
- **No central value, error bar or factor of version 2 changes because of this reading.** Its views keep their numbers.
- "Not low" is never printed as "validated" or "the error bars cover".
- "Low" is never printed as "the printed error bars are too small", because those include terms that this reading leaves out (section 6).
- A result for one view is not carried over to another view, to the muon bins or to the sixteen cells.

Until this reading is committed, the note keeps saying that the coverage of the hadronic spectra has not been tested. All bins are committed in one table, whatever they show. <!-- absence-ok: a rule for the note's wording, not a claim that a result does not exist -->

## 6. Limits

- **The uncertainty tested is not the one printed.** Version 2's error bars in these views also hold the fluctuation term, the detector-response term and the run-period term, and use 2,000 statistical replicas instead of 50.
- With 50 replicas, each statistical error is itself uncertain by about 10%.
- Two truths, both GENIE. They share parts with each other and with the prior.
- One simulated sample. Each bias is conditional on it, and its standard error doesn't include that sample's own fluctuation.
- The five views are sums of the same histograms, so their results are not independent of each other, of the muon bins or of the sixteen cells.

## 7. Controls, each a STOP with nothing printed

1. Every file at its sha256, from the class verdict or the muon step's list of the other 15 members. D needs no file that the muon step doesn't need, except four that are not products: the empty-bin list, control 4's file, and for the missing share the kinematics table and the two ratio files.
2. All controls of the muon step on these files. Among them: each union histogram sums back to its fine histogram, and the same functions give reading A's counts on the sixteen cells.
3. For every member, each joint view summed over one of its observables gives the single view of the other, relative 10⁻¹², and all five views have the same total.
4. The data's central values in the five views equal the ones that V2-PROJ committed, relative 10⁻¹⁰.

## 8. Order

1. This text is bound and on main before the calibration's output or any product of LL5D-139 is opened by its author.
2. coverage-139 writes the program after that. It changes neither LL5D's modules nor `bind139.py`, because a gate refuses a calibration made by other code. It is tested on made-up files, and someone other than its author reads it. It is on main before the 600 pseudo-experiments are graded.
3. D runs once, after reading A and the muon step. It holds up neither, and a STOP in D leaves A, B and C as they are.
4. The full output is committed before any sentence is written.
