# Plan: does our efficiency match the paper's Fig. 5 in all bins, and under which counting?

ibu-chi, 2026-12-23. The director said yes to this comparison and asked for its rules first. Pushed before the program was written or any number was made. Local, saved files only, no unfolding.

## What is compared
Our efficiency in each of the 205 published bins against the paper's Fig. 5, for four countings:

| counting | selected events in the numerator |
|---|---|
| neither (ours now) | true muon inside the phase space, reconstructed in the grid |
| R alone | also those outside the phase space |
| N alone | also those reconstructed outside the grid |
| both | R and N together |

The denominator is the same in all four (`hOFTruthDenom2D`). Files and sha256s are those of `trace/trace2d.py`.

## Already seen
- **The 40-60 column (14 bins), in full:** with both, the gap is at most 0.006, with either alone up to 0.12. So this column is reported separately and gives no verdict.
- **Elsewhere:** on our old pT edges and with neither rule, our efficiency at 20-40 is lower by 2-3% at low pT and by 23% in the highest row. I also know that the efficiency exchange in the trace (check E) left the total chi2 of "both" between 42 and 51.
- The limits below were chosen knowing this. In the 40-60 column a limit of 0.0025, the bare reading error, would already have failed "both" in about half the rows.

## Verdict on each counting, from the other 191 bins
Fig. 5 was read from colours in steps of 0.005, so each value is good to 0.0025. The two simulations also have their own statistics and weights, for which I have no error. The limit is therefore wider than the reading error:
- **Share:** the fraction of bins in which ours and Fig. 5 differ by at most 0.0075 (one and a half colour steps).
- **Mean:** the mean of ours minus Fig. 5, weighted with the bin areas.
- **AGREES:** share at least 90% AND the mean within 0.005 of zero (one colour step).
- **DOESN'T AGREE:** otherwise.
- **NOT DECIDABLE:** the verdict changes if the limit on single bins is 0.005 or 0.010 in place of 0.0075.

## The test that could prove N wrong, and the same for R
Where a rule hardly changes our efficiency, the figure can't test it. So only telling bins count: those of the 191 in which "both" differs by more than 0.0075 from the counting without that rule. They are chosen from our own numbers, without the figure.
- **For N:** "both" against R alone. **For R:** "both" against N alone.
- **SUPPORTED:** in at least 90% of the telling bins, Fig. 5 is closer to "both".
- **AGAINST:** in at most half of them.
- **NOT DECIDABLE:** anything between, or fewer than 10 telling bins.

## Also printed
- For the 40-60 column: the same share and mean, without a verdict.
- The director's question: the bins among all 205 in which R alone, N alone, and both change our own efficiency by more than 0.05.
- Every bin's five numbers (Fig. 5 and the four countings).

## Limits
Agreement would say that our simulation, counted this way, gives the paper's efficiency. It would not show how the paper's code is written, nor which analysis is right. One run, output committed before it is read, a record whatever it shows. No result, estimator or text changes here.

## Dated note, 2026-12-23, after the rules above were pushed (d8feaa6b, 11:50:00Z) and before the program was run
In its report on #2799, which reached me after that push, `review` told me that it had compared all columns for "both": 204 of 205 bins agree to 0.006, and the exception is 6-7 GeV/c in the highest pT row (Fig. 5 0.998, ours 0.926). It also gave the 40-60 column's totals: 0.747 now, 0.795 with N, 0.800 with R, 0.857 with both, 0.860 in Fig. 5. So the verdict on "both" is no longer blind. **No rule or limit was changed.** I had no numbers from other columns for R alone or N alone, nor for the telling bins.

**How to read the two tests (noticed while testing the program on made-up numbers, before the run):** each takes the other rule as given. If only R were right and N's effect were large, the test for R could read AGAINST as well. So the tests are read together with the four verdicts.
