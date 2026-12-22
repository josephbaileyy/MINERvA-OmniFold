# The 14 purity-subtracted reruns at 139.57 MeV: seeds, and rules fixed before any result

By tier3-design, 2026-12-22, for note-exec and the director. None of the 14 results exists yet. I know the 135 MeV results, so I set these limits knowing what to expect.

**These fits are descriptive.** They illustrate why negative-weight subtraction is used, a choice made at 135 MeV. No result here passes or fails anything, so they need no bound declaration. But two sentences and one figure depend on them, so the rules below should be committed before anyone opens a result.

## 1. The runs
Same program and settings as at 135 MeV, with the 139.57 MeV files of small139 (events 3fcf34c2…, background d1ea28f5…).

| Fits | Pseudo-seed | Split key | Background |
|---|---|---|---|
| 9 | 73001 to 73009 | the same number as the seed | yes |
| 4 | 73001 to 73004 | the same number as the seed | no (`--no-background`) |
| 1, real data | – | – | as recorded |

- **New seeds:** the old ones produced the finding, so new ones test it again. They lie in this estimator's own range for development (1 to 99999, `s5c/contract.json`), not in the closures' 816000 range. I found no earlier use of them as a seed (Search: seed or split-key followed by 7300[1-9], and _s7300[1-9], in docs/orchestration/state, nd-unfolding and 2d-unfolding @ c07dc7c1676edcc6edc25d37d85dd416387040a0). cov2d should confirm that, as for the closures.
- **One change from 135 MeV:** the four fits without background now use the half split too. Before, they had no split, so they differed from the nine in two ways. With the same seed and split key, the signal events drawn are identical, and only the background differs.
- **All 14 count.** A failed fit is run again with the same seed. None is dropped or added after a look.

## 2. The rules
"The six cells" are the highest-W cells EW5, EW11, EW17, EW23, EW29 and EW35. EW41, the corner at the highest available energy, is left out, as at 135 MeV, where its bias was positive. Residuals are means over the pseudo-experiments, in percent of the truth.

| What the note says | When it may say it | Otherwise |
|---|---|---|
| "the purity result is X% to Y% low in most of the highest-W column" | all six cells are low by more than 3 standard errors | "the purity result differs from the truth by −X% to +Y% in six of the seven highest-W cells" |
| "the purity bias disappears when the background is removed, so the background causes it" | the sentence above holds, and in each of the six cells the mean of the four fits without background is less than a tenth of the mean of the four with it (same seeds) | below a half in every cell: "the purity bias falls to at most Z% when the background is removed, so the background causes most of it". Else: no statement about the cause |
| "where background is about 13% of the signal" | recomputed from the 139.57 MeV files | print the new number |
| Fig. 2(a), title of the caption "negative-weight subtraction removes the background bias that binned purity subtraction leaves at high W" | the first sentence holds, and the closures' own test (CLOSURE-139, 3.6 standard errors) passes | to the director |

- **The figure** shows all 42 cells with nine fits, on one color scale with panel (b).
- **The conclusions** repeat this finding ("in a separate test on the 135 MeV version, at high W"). They change only together with Sec. 3.2.

## 3. The real-data fit stays closed for now
"In five dimensions the tested integrals move by a median of 0.36% and at most 1.4%" would compare this fit with version 2's central result, summed into 153 quantities. Forming those sums falls under the director's blanket rule FS4-RATIOS-1222. So:
- It may run with the others, but only its form may be checked. Nobody forms a sum or a ratio from it before "V2-PROJ FIRST NUMBER GO" and the director's OK for this ratio.
- **It compares with version 2's central result,** and the text says so: "Compared with our reported result, purity subtraction changes the 153 tested integrals by a median of A% and at most B%." The 135 MeV number compared with a different, low-capacity refinement, so the two aren't directly comparable.
- **The same 153 quantities** as at 135 MeV, none left out.
- **"changes the results only slightly"** stays if A is below 1% and B below 3%. Otherwise the sentence gives the numbers alone.

## 4. Until these results exist
Sec. 3.2 and Fig. 2(a) keep the 135 MeV numbers and say so ("in the 135 MeV version of this analysis").
