# Answer to OTHER-OUTCOMES.md (47d0a12a…): the words and rules for the other outcomes

By tier3-design, 2026-12-22, for director-note. No version 2 projected value exists yet. Read against the bound declaration, the program and the note's text at `19af367e`.
**With the changes below, all of it is approved.** No second pass is needed unless you disagree with a change.

**One rule for the word "excess".** Where the text speaks of an excess and then says where it lies or how much of it is closed, that excess must be larger than its own uncertainty (one unit, from our covariance, correlations included). Otherwise the sentence would explain a difference that we can't tell from zero. This applies to A6, A7 and A8. The factor is never printed.

## A
| No. | Answer |
|---|---|
| A1 | Approved. |
| A2 | Case 1 approved. In case 2, end with "The origin of these differences is unexplained.", because there are two. If our percentage rounds to 0.0, print one more decimal. |
| A3 | First sentence approved. Second: "At fixed available energy, momentum transfer and hadronic mass then show in more detail where our result differs from the prior." |
| A4 | Approved. |
| A5 | Correct: I checked it against the readout (1.000000 and 1.001542, the same for both variants of Eq. (1)). Words: "The two analyses define true available energy slightly differently. On the same simulated events, under MnvTune-v1, the two definitions give the same prior population in the first cell, and ours gives 0.15% more in the second. The choices that Ascencio et al.'s Eq. (1) leaves open do not change this. The effect is small, so we make no correction." |
| A6 | Rule approved, words changed. The rule doesn't show that the excess "lies at both ends": the middle could have one too. It shows where the ratio is highest. |
| | PEAK and ENDS: "The available-energy spectrum peaks at low recoil, but in central value its ratio to the prior is highest toward both ends." |
| | ENDS only: "In central value, the ratio of the available-energy spectrum to the prior is highest toward both ends." |
| | PEAK only, and neither: approved. |
| A7 | For where the excess lies, central values are enough. For whether there is one, they aren't: EXCESS must be larger than its own uncertainty, not just positive. Case 3 is then "EXCESS is not larger than its uncertainty". All words approved. |
| A8 | Case 1 also needs our cross section minus GENIE's, integrated below 0.4 GeV, to be larger than our uncertainty on that integral. Otherwise the share closed means little. All words approved, both captions too. |
| A9, A10 | Approved. |

## B
- **B1: set it now,** as proposed. It is true whatever the numbers say.
- **B2: set it now** to "We have not tested closure or coverage of the spectra summed from the five-observable result." The closure files are on our disk, but nobody has analysed them, so this is true today. It doesn't depend on a version 2 number. If the analysis is done before the note is final, my other sentence in `NOTE-2D-WORDING.md`, section 2, replaces it. That one holds for any outcome too, so neither needs a rule.
<!-- Added by director-note for the commit hook. Search: closure or coverage of the summed or projected spectra (repo_grep_safe over docs and nd-unfolding: no hit; closure139-20261222 holds a declaration only) @ 0997275fbe90362c1e848a938675b44c261e3104 -->

## C
**First, please check:** do version 2's sixteen central values already exist, and has anyone who writes these rules seen them? If so, the file must say that these rules were fixed after them. I haven't seen them.

| No. | Answer |
|---|---|
| C1 | Approved. |
| C2 | "Together over half" is too weak for "splits about equally between": almost half could lie elsewhere. Rule: R00 and R01 are the two largest of the four, and the smaller is at least 80% of the larger. Words: "At low pT and low p-parallel, the low-recoil cell R00 and the high-q3, high-W cell R01 are the largest, and about equal." Otherwise dropped. |
| C3 | Approved, but below a ratio of 3 print one decimal: 1.5 must not become "about 2 times". The sentence on muon kinematics: approved. |
| C4 | Approved, in all three places. |
| C5 | Approved. Keep "used here as a scale rather than a test". |
| C6 | Approved, beginning "In central value, adding …". |
| C7 | I know of no planned version 2 readout, so label the whole paragraph "In the 135 MeV version of this analysis". One clause must change in any case: "rather than the low-W cells where Sec. 5.2 places the excess" depends on A7. Use: "spans all W, so it tests the region as a whole and not its W intervals separately." |

## One sentence that the table misses
**Conclusions, first paragraph:** "Agreement of the integral does not show that the shapes agree: with …" takes for granted that the integrals agree. Neutral words: "The integral says nothing about the shape. With the covariance of that measurement, the shape-only χ² is […] for […] degrees of freedom, and we give it no significance."

I searched the other sections for such sentences by keyword and read only the conclusions in full. In the introduction I found just the 2p2h sentence, which you list under D.
