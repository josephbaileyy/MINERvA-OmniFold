I opened only this folder and have seen no version 2 unfolded value, uncertainty or comparison with data.

Disclosure: row A5 of files 1 and 2 gives a 139.57 MeV number from simulation only. It isn't a result of the measurement, so I went on, and nothing below uses it. My session also loaded the project's instructions and a memory index by itself; I saw no version 2 value there.

"Mine" marks a limit that no file fixes.

## Part 1. The existing rules

| Rule | (a) Clear, all outcomes? | (b) Could it mislead? | (c) Number fitted? | (d) |
|---|---|---|---|---|
| C1 | Yes | No | No number | KEEP |
| C2 | Yes; otherwise dropped | No | 80% is a convention. No sign of fitting | KEEP |
| C3, with the muon-kinematics sentence | Yes; otherwise dropped | No | 1.5 is a convention. Same | KEEP |
| C4 | Yes | Yes, at 24 of 24: the program's caption leaves out "In central value", so it reads as more than a count | No | CHANGE (caption) |
| C5 | No words for "no such cell" | Yes: a comparison that is reported only when the models miss | No; 2 is conventional | CHANGE |
| C6 | Yes | Yes: a cell where MEC adds almost nothing counts as "not closer", and reads as "worse" | No number | CHANGE |
| Limit 0.5% | Yes | No, the number is printed | No reason is given; I can't show fitting | KEEP |
| Limit 10 bins | Yes | See the words below | 10 is about 5% of 205. The yardstick matters more | KEEP |
| Limit none beyond twice | Yes | No. One poor bin can decide it, but the text says where it is | No | KEEP |
| Words of the agree and differ passages | Yes | Yes, both | – | CHANGE |
| Excess larger than its uncertainty | Mostly; A7 has no words when it fails | Yes | One unit doesn't do what its reason says | CHANGE |

**C4.** Caption at 24 of 24: "In central value, all three hydrocarbon predictions lie below the unfolded integrals in every high-pT cell."

**C5.** Same rule. If there is no such cell: "In no cell do all three miss by more than twice the per-cell uncertainty, used here as a scale rather than a test."

**C6.** Count a cell as closer or farther only if MEC changes the prediction by at least a tenth of our uncertainty there (mine: less can't matter here). Words: "In central value, adding Valencia MEC moves the prediction closer to the data in N of the sixteen cells and farther from it in M. In the other K, it changes the prediction by less than a tenth of our uncertainty." Drop the last sentence if K = 0.

**Agree passage.** The declaration says two things that the reader isn't told: the shared flux and normalization make the limits easier to meet, and our own uncertainty is the yardstick although version 1 would have missed the limits against MINERvA's. Replace the last sentence with: "This uncertainty includes the flux and normalization, which the two results share, so these limits are easier to meet than limits on the independent parts alone. We set them before computing this result, but after seeing how the two compared in the 135 MeV version. There, 22 of the 205 bins differed by more than the uncertainty of Ref. [7], which we do not use here."

**Differ passage.** "The quoted uncertainty does not include it" can be wrong. If only the 0.5% limit is missed, by a little, the difference is below the 1.4% normalization term alone. Replace with: "The two unfoldings use the same data, flux and detector model, so the difference comes from how the unfolding is done. We have not added it to the quoted uncertainty."

**Excess rule.** Its reason is that we shouldn't explain a difference we can't tell from zero. But at one unit, a true zero passes about one time in six. In A8, a gap equal to its uncertainty lets the share closed be anything from half the printed value upward. The reader sees none of this.

- **Rule:** in A7 and A8 the excess must be larger than **twice** its own uncertainty, from our covariance with correlations. C5 and the third agreement limit already use twice. A6 stays, because its words claim only central values.
- **Print it.** A7, before cases 1 and 2: "Below E_avail = 0.4 GeV, our result is [..] ± [..]% above the prior." A8, in case 1: "The gap is [..] ± [..]% of the GENIE 2.12.10 prediction."
- **A7, positive but not larger than twice:** "Below E_avail = 0.4 GeV, our result is [..] ± [..]% above the prior. This is less than twice its uncertainty, so we do not say where in hadronic mass it lies."
- **A7, zero or negative:** "Below E_avail = 0.4 GeV, our result is [..] ± [..]% below the prior, so there is no low-recoil excess to locate."
- Both use the caption of A7 case 3. A8, if it fails, uses its case 2.

## Part 2. O1

**Rule.** For each group, divide its uncertainty by our central value in each of the sixteen cells and take the median. The groups must add up in quadrature to the total in every cell, as for the muon bins; otherwise the build stops. Name every group whose median is at least half of the largest, in falling order, from unrounded values. Half is mine: a group below it adds less than a quarter of the leader's variance.

All sentences begin "The result is a median uncertainty of N% per cell."

| Groups named | Then |
|---|---|
| 1 | "The largest source is A, with a median of a%. Every other source has a median less than half of that." |
| 2 | "The largest sources are A and B, with medians of a% and b%." |
| 3 | "The largest sources are A, B and C, with medians of a%, b% and c%." |
| 4 or more | "No source stands out: A has the largest median, a%, and k others have at least half of that." |

"Led by" goes: the group with the largest median need not lead in every cell. If the scaling factors form a group, call it "the scaling to the spread of the pseudo-experiments".

## Part 3. O2

The declaration has limits only for the separate 2D result (sec. 6). It reports quadrant sums "as differences only, with no verdict", and the projections against MINERvA as "a count only". A new limit would add a verdict that the bound text rules out. So, one passage for every outcome:

"Unbinned unfolding does not by itself overcome the information limits of the measured inputs. How well the total rate, the quadrant sums and the marginal projections agree with other results does not show whether the unfolding recovers a signal in the joint cells."

The next sentence, on the W injection test, stays and is the evidence. Only the statement that these quantities agree is lost, and no fixed limit supports it.

## Part 4. O3

| Claim | May stay if | Source |
|---|---|---|
| 1. Good agreement with MINERvA's 2D result | For the summed five-observable result: (i) at most 10 of 205 bins differ from MINERvA by more than its uncertainty, and none by more than twice; and (ii) the shape-only χ² with MINERvA's covariance is not above its degrees of freedom | Quantities: file 3, sec. 5. Limits mine, (i) copied from sec. 6. Reason: they share data, so they should differ by less than the uncertainty |
| 2. Models underestimate at high pT, in all regions | (i) The C4 count is 24 of 24; (ii) for each prediction, data minus prediction summed over R08–R15 is larger than twice its uncertainty, with correlations; (iii) the same holds in each of the eight cells, because the sentence doesn't say "in central value" | (i) file 8. (ii), (iii) mine: "confirm" and "discrepancy" claim a real difference |
| 3. Integrated cross section to about N% | The absolute difference of the integrals is no larger than MINERvA's uncertainty on its integral, from its full covariance. N is printed without a sign and doesn't round to 0 | Quantity: file 3, sec. 5. Limit mine: "reproduces" can't cover a larger difference |
| 4. Correlated shape difference, origin undetermined | (i) The shape-only χ² with MINERvA's covariance is above its degrees of freedom; (ii) the correlation between the differences in neighboring bins is above 0.14; (iii) no test has found the origin | (i) quantity: file 3, sec. 5, limit mine, same reason as claim 1. (ii) mine: 0.14 is 2/√205, about what unrelated bins give by chance. Neither gives a significance |
| 5. Valencia 2p2h closes about half; the rest undetermined | "About half": A8 case 1 with a share of 45 to 55%, and the gap larger than twice its uncertainty. "Remaining gap": what is left is also larger than twice that uncertainty | File 1, A8; twice from Part 1. The last is mine: otherwise there may be nothing left to explain |
| 6. All three below in every high-pT cell, no calibrated significance | First half: the C4 count is 24 of 24. Second half: as long as no calibrated test at 139.57 MeV exists | File 8; file 3, sec. 5 and 7 |
<!-- absence-ok: a condition for a sentence of the note; not a claim that a result does not exist (comment line added by director-note) -->

Under these conditions, claims 1 and 4 can't both stay.

**Wording that no condition supports:**
- **Claim 2, "models".** All three hydrocarbon predictions are GENIE 2.12 variants. NuWro and GiBUU are on carbon and are not in the count. At best the conditions support "the GENIE-based predictions".
- **Claim 5, "the refined 3D projection".** Version 2's comparison uses the five-observable result, so no version 2 number supports the sentence under that name.
- **Claim 3, "the muon-only cross section"** can mean the separate 2D result or the summed one. N must belong to the one that is named. The separate result doesn't depend on the pion mass (file 3, sec. 6a).

## Not settled from these files
1. Why the integral limit is 0.5%. No file gives a reason.
2. How the sixteen-cell groups treat the scaling factors (Part 2).
3. How the existing neighbor-correlation sentence defines its number. If a definition is fixed, use it in claim 4 and keep my limit.
4. Which earlier observations claim 2 confirms, and from which pT "high" starts.

## Addition: the 22 bins

**CHANGE.** The count should stay: it shows that the limits were set knowing of a comparison that would have missed them on another scale. But if the text didn't mention the events left out, a reader would take the two comparisons as alike. The new words say how large the loss was in a bin, and how many of the 22 bins lie in each range. They don't say that it caused any of them, because that hasn't been shown.

**The differ passage** needs no change. Its last sentence says only that we had seen the older comparison, which is true, and gives no count to carry over.

**Whole closing part of the agree passage:**

"This uncertainty includes the flux and normalization, which the two results share, so these limits are easier to meet than limits on the independent parts alone. We set them before computing this result, but after seeing how the two compared in the 135 MeV version. There, 22 of the 205 bins differed by more than the uncertainty of Ref. [7], which is not the scale we use here. The summed result of that version also left out events with no defined $q_3$ or $W$, which this result includes. They made up as much as 28% of a bin below $p_T=0.075$ GeV/c, up to 5.7% from 0.075 to 0.15 GeV/c, and at most 0.3% above that; these three ranges hold 7, 1 and 14 of the 22 bins."

**Corrected 2026-12-23:** the last sentence said that the loss was mainly in the lowest $p_T$ row. That came from a fact given to me that the source files don't support: the row holds 36% of the lost weight, as does 1.5 to 2.5 GeV/c. The loss is large only as a share of single bins at the lowest $p_T$.
