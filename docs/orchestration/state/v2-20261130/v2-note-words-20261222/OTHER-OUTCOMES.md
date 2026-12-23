# Words for the other outcome, fixed before any version 2 projected value (2026-12-22)

Status: tier3-design approved this table with the changes in `OTHER-OUTCOMES-ANSWER.md` (sha256 ad1f89907b1d7cc46e4e53989c0c391e9481cc17a7a979d24b51f2a79aafceda). Where the two differ, the answer holds. The committed copy of the answer has one added comment line, marked as such, because the commit hook asks for a recorded search. Without that line it is the file with the sha256 above.
The director approved the program that applies them, `docs/analysis-note/make_values_projection.py`, sha256 7e9051f9c7bf33af1a5230f7613d750d2acd448898e09a0db8a10a908de37cfd.
Every rule uses unrounded central values unless it says otherwise. "The prior" is MINERvA Tune v1. [..] is a number the program fills in.
"Case 1" is the sentence now in the text.

## A. Sentences that the values reader decides

| No. | Where | Rule | Words |
|---|---|---|---|
| A1 | Sec. 5.1, edges of the muon phase space | None needed. The new words are true for any outcome, so the check goes. They also replace an open choice ("if one bin makes the maximum, name it") | "Leaving out the lowest and highest $p_T$ bins and the two highest $p_\parallel$ bins, both muon projections are within [..]% of Ref. [7] in every bin (Fig. 4). Those four edge bins differ by up to [..]%, the most at [bin]." |
| A2 | Sec. 5.1, excess over the prior | Case 1: our total is above the prior's | "In central value, our result exceeds the prior by [..]% and Ref. [7] exceeds it by [..]%." ... "The origin of the excess is unexplained." |
| | | Case 2: it isn't | "In central value, our result is [..]% below the prior, while Ref. [7] exceeds it by [..]%." ... "The origin of this difference is unexplained." |
| A3 | Sec. 5.2, first paragraph and the one on q3 and W | None needed: neutral words | "They show where our result differs from the prior." and "At fixed available energy, momentum transfer and hadronic mass show more of where our result differs from the prior." |
| A4 | Sec. 5.2, the low-recoil measurement (two q3 intervals) | Case 1: both ratios on the same side of 1 | "our result is [..] ± [..]% and [..] ± [..]% higher (or lower) for ..." |
| | | Case 2: on different sides | "our result is [..] ± [..]% higher and [..] ± [..]% lower for ..." (in the order of the intervals) |
| A5 | Same paragraph, the definitions of true E_avail | None needed: a correction of the text, from simulation only. The draft says that our definition gives a smaller prior population than Ascencio et al.'s, and corrects for it. That is the 135 MeV definition. At 139.57 MeV the ratio is 1.000000 in the first cell and 1.0015 in the second (eavail139/defratio-20261208/READOUT-20261209.md, line 32) | "The two definitions of true available energy differ little. On the same simulated events, under MnvTune-v1, ours gives the same prior population as Ascencio et al.'s Eq. (1) in the first cell and 0.15% more in the second, unchanged under the choices their Eq. (1) leaves open, so we make no correction." It replaces the last three sentences of the paragraph, and the corrected offsets go |
| A6 | Sec. 5.2, the E_avail spectrum. Two separate facts. PEAK: per GeV, the spectrum is highest in a bin below 0.4 GeV. ENDS: the lowest bin and both bins above 1.5 GeV are above the prior by more than our uncertainty, each of these three ratios is above both in 0.2 to 0.8 GeV, and no bin in between has the largest ratio | PEAK and ENDS | "The available-energy spectrum peaks at low recoil, but the excess over the prior lies at both ends." |
| | | PEAK only | "The available-energy spectrum peaks at low recoil. Its largest ratio to the prior is [..] ± [..], at [bin]." |
| | | ENDS only | "The excess over the prior lies at both ends of the available-energy spectrum." |
| | | Neither | "The largest ratio to the prior in the available-energy spectrum is [..] ± [..], at [bin]." |
| A7 | Sec. 5.2, hadronic mass, and the caption of Fig. 8. EXCESS: result minus prior, summed over all W below E_avail = 0.4 GeV | Case 1: EXCESS is positive, and one W bin holds more than half of the sum of the positive W bins | Text: "Under the simulated response, the low-recoil excess lies mainly at [W bin] in hadronic mass, where the ratio is [..] to [..] below E_avail = 0.4 GeV (Fig. 8)." Caption: as now |
| | | Case 2: EXCESS is positive, and no W bin holds more than half | Text: "Under the simulated response, no single interval in hadronic mass holds most of the low-recoil excess. The largest part lies at [W bin], where the ratio is [..] to [..] below E_avail = 0.4 GeV (Fig. 8)." Caption: "Under the simulated response, no single interval in hadronic mass holds most of the low-recoil excess of the five-observable result, summed over the other observables, over the MINERvA Tune v1 prior." |
| | | Case 3: EXCESS is zero or negative | Text: dropped. Figure 8 is then cited in the next sentence, on the largest ratio above 1.5 GeV, which holds for any outcome. Caption: "The five-observable result, summed over the other observables, compared with the MINERvA Tune v1 prior under the simulated response." |
| A8 | Sec. 5.2, 2p2h, and the caption of Fig. 9 | Case 1: ours is above GENIE in all three bins below 0.4 GeV, and the share closed rounds to 1 to 99% | As now, "about half" for 45 to 55%, otherwise "about N%" |
| | | Case 2: anything else | Text, in place of the whole paragraph: "Below E_avail = 0.4 GeV, the ratio of our result to GENIE 2.12.10 is [..] to [..], and with the Valencia 2p2h contribution added it is [..] to [..] (Fig. 9). These are central values." The two sentences on pion final-state interactions are dropped, because there is no "rest" to explain. Caption: "The five-observable result, summed over the other observables, compared with GENIE 2.12.10 without and with the Valencia 2p2h contribution." |
| | | Both cases, caption | "The outline marks the gap before adding 2p2h" becomes "The outlines mark the difference from GENIE 2.12.10" |
| A9 | Sec. 5.1, the agreement passage | The rounded integral difference can read on the wrong side of the 0.5% limit (0.503% prints as 0.50%). Today that stops the build | The program prints one more decimal until it reads on the right side. No words change |
| A10 | Same passage | Exactly one bin over the limit | "1 of the 205 bins differs" instead of "differ" |

Already settled for every outcome: the neighbor-correlation sentence, the agree and differ passages, our own chi2, the q3 trend, the leading uncertainty, and the result of the starting-shape control.

Still stopping the build, because they catch a wrong or inconsistent file: schemas, hashes, the definition, the bin lists, sums against totals, a readout's own derived numbers against ours, a Ref. [7] total below the prior (both are published inputs), and a nonzero training-seed term.

## B. Two passages picked by a person (tier3-design), needed now for the same reason

| No. | Key | Proposal |
|---|---|---|
| B1 | closer to the truth (after the agreement passage) | "We have not tested which of the two is closer to the truth." It depends on fake data only, not on the projected numbers, so it can be set now. When limitation-resolver's comparison (PR 2643) has run, tier3-design looks at it again |
| B2 | summed closure (end of Sec. 4's first paragraph) | tier3-design's words, now if they don't depend on a projected number; otherwise the words for each outcome |
<!-- Search: closer to the truth; which lies closer (repo_grep_safe over docs and nd-unfolding: no test of the version 2 projection against the separate 2D result; PR 2643 is merged as code, not run) @ 0997275fbe90362c1e848a938675b44c261e3104 -->
<!-- Search: closure or coverage of the summed or projected spectra (repo_grep_safe over docs and nd-unfolding: no hit; closure139-20261222 holds a declaration only) @ 0997275fbe90362c1e848a938675b44c261e3104 -->

## C. Plain sentences on the sixteen cells (not in this reader)

They state version 1's outcome in words, and the guard would fail if version 2 differs. The rules go into the program that makes the sixteen-cell values.

| No. | Sentence now | Rule | Other outcome |
|---|---|---|---|
| C1 | "The integrals span a factor of about N, from .. in R07 to .. in R14" | None needed: the program names the smallest and the largest cell | same words, other cells |
| C2 | "At low pT and low p-parallel, it splits about equally between the low-recoil cell R00 and the high-q3, high-W cell R01" | The guard's own rule: the two within 25% of each other, and together over half of the quadrant | dropped |
| C3 | "At low pT and high p-parallel, the low-recoil cell R04 holds about five times as much as the next" | R04 is the largest of its quadrant. "About N times", rounded to a whole number, if the ratio is at least 1.5 | dropped |
| | "How the cross section divides among the hadronic cells depends on the muon kinematics." | Stays only if C2 and C3 both stay | dropped |
| C4 | "In central value, every hydrocarbon prediction falls below the data in every high-pT cell", also in the caption of Fig. 10 and in the conclusions | All 24 comparisons (three predictions, eight cells) below | "In central value, the three hydrocarbon predictions fall below the data in N of 24 comparisons in the eight high-pT cells", in all three places |
| C5 | "GENIE with and without MEC and the prior all miss R08 and R14 by more than twice the per-cell uncertainty" | The program names the cells, among all sixteen, where all three do | none: dropped |
| C6 | "Adding Valencia MEC improves agreement in several cells but increases the excess in R02 and R06, the low-pT cells with high available energy and low mass" | None needed | "Adding Valencia MEC moves the prediction closer to the data in N of the sixteen cells." The cells are not named |
| C7 | The paragraph on shares ("within two standard uncertainties of the prior's", 1.13, 0.380 against 0.361 (z = 1.95), 0.181 against 0.183) | It has version 1's numbers in plain digits. If a version 2 readout for it is planned, its rule is needed too: "within two" becomes "N of the four regions differ from the prior's by more than two standard uncertainties: [regions]" | no version 2 readout: the paragraph is labeled "In the 135 MeV version of this analysis", like the hybrid tests |

**Were the sixteen central values known when these rules were written?** The values existed. These rules were written after version 2's sixteen central values had been computed and committed (first on 2026-12-06, a4088950, in `eavail139/option-r/checks/receipts/csize-unfolded-20261206/`; again on 2026-12-22, 992ff75c), but before their authors had seen them:

- **director-note**, who wrote section C, hadn't opened those files. A script compared their session's own log with the sixteen values and printed only counts: no match at six digits, and no log entry that shows several cells at three to five digits, apart from chance matches (image data, bin-number lists, version 1's figure labels). They knew version 1's values, from which the sentences were first written.
- **tier3-design**, who changed C2, C3, C6 and C7, stated on 2026-12-22 that they hadn't seen them.
- **ens-build** supplied the dates and files, and no value.

**Correction, 2026-12-22, 23:55Z (director-note, on the director's instruction).** tier3-design's statement of 2026-12-22 was wrong. At 03:36Z that day, before they approved these rules, a command they ran had printed the values of some of the sixteen cells at 139.57 MeV, from a file on main. They found this when they checked their record that evening and reported it themselves. So "before their authors had seen them" above does not hold for tier3-design, and neither does "I haven't seen them" in section C of `OTHER-OUTCOMES-ANSWER.md`. A fresh reader then read the rules again: see the next paragraph. For the projected spectra, "before any version 2 projected value" is still true.

**Read again, 2026-12-22.** A reader who had not seen version 2's values, with only one folder open to them, read all these rules after the sixteen central values were already on main. Their answer is `ANSWER.md` beside this file, and the director accepted all of it. It replaces what stands above and in `OTHER-OUTCOMES-ANSWER.md` in these places: the caption in C4, a sentence for "no such cell" in C5, three counts in C6, the closing words of the agree and differ passages, and an excess in A7 and A8 must be larger than twice its uncertainty. It adds the rule for the largest sources of the cells' uncertainty (Sec. 3), one sentence in the conclusions, and six conditions for the abstract and introduction. The program is `docs/analysis-note/make_values_projection.py`.

The total covariance of the sixteen cells didn't exist yet, so the rule in C5 that uses the uncertainties did come before those. Its starting-shape part existed (2026-12-22). Sections A and B concern the projected spectra, which had not been made when these words were fixed.

## D. Not covered

The abstract and introduction line 17 also use such results ("about half" for 2p2h). Joseph words those once the numbers exist.
