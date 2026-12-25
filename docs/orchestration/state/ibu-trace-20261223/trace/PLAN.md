# Plan: where the last 0.2 between our 2D IBU and MINERvA's published result comes from

ibu-chi, 2026-12-23, for the director. Written before anything was calculated per bin. No NERSC, no new unfolding.

## Questions
1. **Where:** which of the 205 published bins carry the remaining chi2/205 of about 0.2?
2. **What:** does one of three checks, all possible with saved files, remove it?
3. **Counting:** did the 2021 paper count signal events the way MINERvA's released code does?

## Starting point
IBU at 10 iterations on the paper's pT edges, published covariance, 205 bins. From `oofv-convention-20261126/receipts/attempt3-r3/score.json.txt`:

| counting | chi2/205 | true p|| 40-60 column, ours / published |
|---|---|---|
| ours (off) | 0.538 | 1.130 |
| events outside the phase space count as signal (R) | 0.195 | 1.095 |
| selected events count in the efficiency wherever they reconstruct (N) | 0.366 | 1.056 |
| both (RN) | 0.205 | 1.018 |

- **RN is the main case,** because the released code does both. That choice rests on the code, not on the number: R alone is slightly lower. R is reported beside it.
- Both results use the same data, so 0.2 is not a disagreement by the usual scale. The question is only what makes the two analyses differ.

## Already seen (so the outcome is not a blind test)
- The totals above, at every saved number of iterations. For RN: 0.473 at 5, 0.205 at 10, 0.331 at 15.
- On our OLD pT edges, with our own counting: our data exceed the folded published result at reco p|| 40-60, and our efficiency at true 40-60 is 0.747 against 0.861 in the paper's Fig. 5, lower in every pT row. Dropping the 40-60 column and the lowest pT row took chi2 from 210 to 100 over 176 bins.
- So the 40-60 column is the first suspect. With RN its ratio is already 1.018, so the rest may be somewhere else.

## Step 0: controls
The script must reproduce 0.538050, 0.195451, 0.365770 and 0.205305 from the saved per-bin results, each to 1e-9. If one fails, it stops before anything per bin is printed.

## Step 1: where
x = ours minus published on the 205 bins; V = the published total covariance.
- **Regions, fixed now:** the 16 p|| columns, the 14 pT rows, and one block (the 40-60 column together with the lowest pT row). 31 in all.
- **Measure:** the drop in chi2 when the region's bins are left out of x and V. It is never negative. The drops of different regions don't add up to the total.
- **Beside it:** each bin's term x_i (V^-1 x)_i. These do add up to chi2, but single terms can be negative. Printed, not used by the rule.
- **Ruler:** 100,000 random x drawn from V. For each draw, the largest drop as a fraction of its chi2, over the 16 columns and 14 rows. The block is compared with its own drops.
- **Rule:** a region CARRIES the difference if its drop is at least half of chi2 AND above the ruler's 99th percentile. If no region does, the reading is SPREAD OUT.
- **Overall size:** the drop in chi2 from one free common scale factor is printed too.

## Step 2: what
Each change has a fixed size. Nothing is fitted.

| check | change to the RN result |
|---|---|
| E, efficiency | divide by the paper's Fig. 5 efficiency instead of ours, bin by bin |
| K, iterations | 5 or 15 iterations instead of 10 (totals known; new here is where the change sits) |
| S, scale | one common factor equal to the ratio of the two total cross sections over the 205 bins |

- **E needs no unfolding:** in the RN result the efficiency (selected events over `hOFTruthDenom2D`) only divides at the end, so it can be exchanged exactly.
- **Reading for E and S:** REMOVES IT if chi2 falls to half or less; PART if it falls by 10-50%; NO otherwise; WORSE if it rises by more than 10%. K is descriptive.
- **Fig. 5's error:** its values were read from the figure's colours, to 0.0025. E is repeated with all values up and all down by that amount; if the reading changes, it is UNCLEAR. We also don't know which counting Fig. 5 uses, so E is printed for R as well.
- **B19 (efficiency at 40-60):** ours against Fig. 5 for every pT row, with both numerators (reconstructed in the grid; anywhere).

**Not tested, because it needs new unfolding:** the muon momentum scale, the flux shape above 20 GeV, and the MC model in the response. Earlier tests saw effects of the first two at 40-60. If E and S don't remove the difference, these are what is left, by name only.

## Step 3: how the 2021 paper counted
Public sources only: the paper (arXiv 2106.16210v4) with its ancillary files, and MINERvA's public code with its dates. I also check the paper's number of iterations. Three possible answers:
- **STATED:** the paper or its files say it. Quoted, with the place.
- **CODE ONLY:** public code from before the paper does it, but the paper doesn't say.
- **NOT SETTLED:** neither.

Asking someone at MINERvA is Joseph's decision; under the last two I would write down the one question to ask.

## What counts as an answer
<!-- absence-ok: this plan's own scope (what its two checks leave out), not a claim that a study does not exist -->
| reading | answer |
|---|---|
| a region carries it, and E or S removes it | where and what, stated as "consistent with" |
| a region carries it, nothing removes it | where; what remains is named as untested |
| spread out | no single place; we stop looking bin by bin |

One pass, then a one-page record with every number, whatever it shows. It changes no result, estimator or number of iterations, and no note text. It can't say which analysis is right. A follow-up that needs new unfolding would be a separate proposal, at most one.

## One change to an earlier ruling, for the director's yes
You ruled that B19 per pT row waits for `rebuild.npz`, with no approximation. It isn't needed: `r3-records.tar.gz` holds, for all 224 cells on the paper's pT edges, the selected events reconstructed in the grid (`sum_M`), those reconstructed outside it (`O_signal`, `O_moved`), and the full truth denominator (`hOFTruthDenom2D` in `c2_central.root`). The efficiency is the first, or the sum, over the last. These are the arrays the 0.2 itself was made with, so the efficiency per row is exact. I looked only at names and shapes.

## Dates
Script and tests to the director by 2 January 18:00Z. Result by 5 January 18:00Z. Neither needs the copies from scratch.

## Addition, 2026-12-23T10:16Z, before any number per bin (the director)
The text above is as approved (sha256 aec4ef224a9eb83295042cbb999a03a50480cfaad417c0071bfd814a9741bdd6). Check E is also repeated with 1,000 sets of independent reading errors for Fig. 5, uniform within ±0.0025 in each bin, with the fixed seed 20261223. The reading of E stands only if at least 95% of the sets give the same one, and all values up and all values down give it too. Otherwise it is UNCLEAR. The director also agreed that B19 per pT row is made from `r3-records.tar.gz`.

## Second addition, 2026-12-23T11:11Z, before any number per bin (agreed with the director)
`review` found that the answer table lacks one case. It is:

| reading | answer |
|---|---|
| spread out, and E or S removes it | no single place, but a cause: "consistent with" the efficiency difference (E) or an overall scale (S), acting across many bins. We stop looking bin by bin. If E and S each remove it, both are named, and this data can't tell them apart |

PART, NO, WORSE and UNCLEAR all count as "doesn't remove it", in every row. The script also prints the regions after check E (`where_after_E`): an extra that decides nothing.
