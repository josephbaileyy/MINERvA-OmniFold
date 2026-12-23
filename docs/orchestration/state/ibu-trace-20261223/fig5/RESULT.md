# Result: with both counting rules, our efficiency agrees with the paper's Fig. 5

ibu-chi, 2026-12-23. One run of `fig5_compare.py` at 66a2286e; output `run/fig5.json` (sha256 da281449…), committed at 6b6338d4 before it was read. All controls passed.

**Answer by the plan's rules: only "both" agrees with Fig. 5. The test that could have proved N wrong supports it, and so does the test for R.**

## Verdicts, from the 191 bins outside the 40-60 column
| counting | bins within 0.005 / 0.0075 / 0.010 | mean, ours minus Fig. 5 | verdict |
|---|---|---|---|
| neither (ours now) | 0% / 0% / 0% | -0.106 | DOESN'T AGREE |
| N alone | 0% / 0.5% / 3% | -0.083 | DOESN'T AGREE |
| R alone | 61% / 82% / 90% | -0.032 | DOESN'T AGREE |
| **both** | **99% / 99.5% / 99.5%** | **-0.003** | **AGREES** |

The mean is weighted with the bin areas, so a few wide bins decide it: the bin at p|| 20-40, pT 2.5-4.5 has 25% of the weight, the 20-40 column 56%.

| test | telling bins | Fig. 5 closer to "both" | reading |
|---|---|---|---|
| N: both against R alone | 20 | 20 | SUPPORTED |
| R: both against N alone | 190 | 190 | SUPPORTED |

Each test takes the other rule as given: N is tested with R applied, and R with N applied. The limit of 0.0075 is the plan's; the error of reading Fig. 5's colours is 0.0025. N's 20 telling bins lie mostly in the two highest pT rows (15 of 20). Elsewhere outside the 40-60 column N changes our efficiency too little for the figure to test it.

**The 40-60 column (seen before, no verdict):** with both, all 14 bins are within 0.0075; with any other counting, none is.

**The one exception:** p|| 6-7, pT 2.5-4.5. Fig. 5 has 0.998; ours is 0.926 with both and 0.040 as we count now. It is the bin whose large efficiency the paper itself explains by muons beyond 20 degrees. The next largest gap among the 191 bins is about 0.005.

## Where the counting matters (the director's question)
Bins of the 205 in which a rule changes our own efficiency by more than 0.05, in GeV/c:

| rule | bins | where |
|---|---|---|
| R alone | 23 | four bins on the 20-degree edge at p\|\| 1.5-3.5; pT above 2.5 at p\|\| 6-7; pT above 1 at p\|\| 10-15, above 0.85 at p\|\| 15-40; in the 40-60 column pT below 0.075 and above 1.25 |
| N alone | 3 | pT 2.5-4.5 at p\|\| 20-60, and pT 1.5-2.5 at p\|\| 40-60 |
| both | 40 | R's 23, and 17 more: 9 in the 40-60 column (13 of its 14 bins then change), and 8 at pT above 0.7 and p\|\| 4-40 |

The largest changes are on the 20-degree edge, for R alone (with both in brackets): 0.84 (0.89) at p|| 6-7, pT 2.5-4.5; 0.42 (0.44) at p|| 3-3.5, pT 1.25-1.5; 0.26 (0.27) at p|| 1.5-2, pT 0.7-0.85. An efficiency change is not a change of the cross section by the same amount, because R also changes what is subtracted.

## What was known before the run
- The 40-60 column, and, from `review`'s message after the rules were pushed, that "both" agrees to 0.006 in 204 of 205 bins, with the exception named. So the verdict on "both" was not blind.
- The verdicts on the other three countings and both tests were. `review`'s report on #2799 has a sentence about another counting; I didn't open it until the output was committed.

## What follows, and what doesn't
- **For `trace/COUNTING-2021.md`:** it found N only in MINERvA's public code. Fig. 5 of the paper now supports N as well.
- **A correction to that file:** the selection has no lower limit on the reconstructed p|| either, so N counts events reconstructed below 1.5 GeV/c as well as above 60 GeV/c (found by `review`).
- Agreement says that our simulation, counted this way, gives the paper's efficiency. It doesn't show how the paper's code is written, nor which analysis is right. No result, estimator or text changes here.
