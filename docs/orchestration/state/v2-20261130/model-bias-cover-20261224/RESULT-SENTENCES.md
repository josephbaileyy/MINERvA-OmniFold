# Do the note's sentences rest on bins with a large model error?

tier3-design, 24 December 2026. PRELIMINARY. `review` recalculated A1 to A7 and found no difference; this version has their changes. Rules: RULES-SENTENCES.md (b2f73184…), written before the calculation. Program `cover_sentences.py`, output `sentences-2.txt` and `.json`.
**One mistake was corrected after the first run:** the program had taken W above 2.2 instead of 1.8 GeV for the share in A6, against the rules. The first output is kept (`sentences-first-run-wrong-W.txt`). No reading changed.

## Answer to the director's three questions
1. **The worst bin isn't hatched.** It's at E_avail 0.8 to 1.5 GeV and q3 0.8 to 1.2 GeV/c, with 505,031 simulated events. It holds 0.7% of GiBUU's cross section. GiBUU has only 0.36 of the simulation's cross section there, and the unfolding ends at 0.60. NuWro has 0.79, and the unfolding gives 0.90.
2. **GENIE: mainly because our uncertainty is smaller there.** Over all bins it is 12% in (E_avail, q3) against 21% in E_avail × W, and the part that shrinks most is the model term (8% against 13%). The errors are only somewhat larger: 6.6% against 4.7% for GENIE, and 4.2% against 3.8% with 2p2h (medians, `review`).
   - My rule answered "both": in the missed bins the error is 16 to 18%, against 4 to 5% in a typical bin of E_avail × W. But it compared bins chosen for their large error with typical ones, so it could hardly answer otherwise.
3. **No statement of a difference beyond our uncertainty is unsafe because of missed bins.** One share is less certain than its error bar says.
   - **There is no rise in the note.** At 0.4 ≤ E_avail < 0.8 GeV it says "with no clear trend toward larger q3". That caution is right: for GiBUU and the tilt, the unfolding alone shifts last minus first ratio by as much as we see in the data.
   - **Two single numbers there aren't safe:** the ratio at the first q3 bin, and the largest ratio above E_avail = 1.5 GeV. Both differ from 1 by less than our own uncertainty (0.9 times), and the model error can be as large as the difference.
   - **The low-recoil number is weakened, not unsafe:** 12.7 ± 7.2% above the simulation. The note no longer says where in W it lies.
   - **The share below E_avail = 0.8 GeV (42.0 ± 1.0%) isn't covered for three truths.** With GiBUU, the unfolding alone lowers it by 1.7 points, with GiBUU's E_avail by 1.5 and with the tilt by 1.3. For the other six truths it's at most 0.3. `review` found this after seeing the results (`share_below08.py`).

## Missed bins in (E_avail, q3)
| truth | all 34 bins | without the 3 hatched | share of the cross section in the missed bins |
|---|---|---|---|
| GENIE | 8 / 0 | 6 / 0 | 3% |
| GENIE with 2p2h | 5 / 0 | 4 / 0 | 2% |
| NuWro | 13 / 2 | 12 / 2 | 23% |
| GiBUU | 16 / 6 | 14 / 5 | 23% |

This is the declared count. With the uncertainty drawn around the result (added later, see RESULT-SPECTRA.md) it is 6 / 1, 4 / 0, 14 / 2 and 15 / 6 of 34. The table of sentences below doesn't use either count: it compares the error with the size of the effect itself.

The hatched bins hold less than 0.1% of the cross section. The most frequent missed bins are at E_avail 0.1 to 0.4 GeV, at the lowest q3 (below 0.4) and at 1.2 to 2 GeV/c: for GENIE, NuWro and GiBUU alike.

## The sentences in Sec. 5.2
"Error" is what the unfolding alone does to this quantity. The number is the largest one over the truths, divided by the size of the effect in our data.

| what the note says | effect | NuWro | GENIE, both | largest of nine | reading |
|---|---|---|---|---|---|
| **A1** last minus first ratio at E_avail 0.4–0.8 | +0.34, "no clear trend" | 0.3 | 0.6 | 1.3 (GiBUU) | not safe; the note claims no trend |
| **A2** first ratio in that row | −0.22 ± 0.25 | 0.0 | 0.6 | 1.1 (GiBUU) | **not safe** |
| **A3** total below E_avail 0.4 | +12.7% | 0.3 | 0.2 | 0.5 (GiBUU's E_avail) | weakened; stands without GiBUU |
| **A4** the part at W below 1.1 (no longer in the note) | +24% there | 0.1 | 0.1 | 0.1 | stands |
| **A5** largest ratio above E_avail 1.5 | +0.29 ± 0.34 | 0.0 | 0.8 | 1.3 (tilt) | **not safe** |
| **A6** share with E_avail above 1.5, W above 1.8 | against its uncertainty | 0.2 | 0.2 | 0.7 (GiBUU) | weakened |
| **A7** the two low-recoil shares | against their uncertainties | 0.5, 0.3 | 0.7, 0.3 | 2.2, 1.2 (GiBUU) | not safe; weakened without GiBUU |
| **Share below E_avail 0.8** (added after the results) | against its uncertainty | 0.2 | 0.3 | 1.7 (GiBUU) | not safe, also without GiBUU (tilt 1.3) |

- **The place of the largest ratio (A5):** for NuWro and GiBUU, the unfolded result names another bin than the truth. In all, that happens in 8 of 9 tests, but where a truth hardly differs from the simulation, the largest ratio is chance. The note already says that it isn't settled which bin is the largest.
- **The place at low recoil (A4):** another W interval in 4 of 9, among them the tilt, where the truth has no difference at all. For NuWro and both GiBUU truths it's the right one.
- **The trend by the note's rule:** in no test does the unfolding show a trend that the truth doesn't have. But no truth here has one, so the test can't say whether the unfolding would lose a real trend.
- **A7:** the note says that these shares agree with the simulation within two uncertainties. With GiBUU, the unfolding alone shifts the smaller one by 2.2.

## What I'd change in the text, if you want it
- **A2 and A5:** take both single ratios out, with the sentences that only explain them. They show no difference beyond the uncertainty, and they aren't safe. That also makes the paragraph shorter. If they stay, the passage in Sec. 5.2 has to come before them.
- **A1, A3, A6:** no change.
- **The share below 0.8 GeV:** keep it. The passage names it, because otherwise its sentence on the single spectra would reassure too much.
- **A7:** no change if the passage is in; it already says that the error can exceed the uncertainty.

## What this can't say
That any of these numbers is wrong. The errors belong to the 135 MeV version, the effects to version 2.
