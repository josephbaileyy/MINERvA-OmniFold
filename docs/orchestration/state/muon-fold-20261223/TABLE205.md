# The misfit of the summed five-observable result, bin by bin, beside version 2's reported uncertainty

science, 23 December 2026, for the director. PRELIMINARY, a description without a verdict. Checked by review, who got the same table with their own code. Table: `table205.tsv`, 205 bins. Program: `table205.py`; its definitions were written before it ran. The comparison with the other two results was added afterwards, at review's request.

**Misfit** = measured counts minus background, over the fold of the summed result with its own event weights, minus 1.

| in how many of the 205 bins is the misfit larger than ... | bins | their share of the measured counts |
|---|---|---|
| 2 statistical errors (chance alone: about 9 bins) | 97 | 52.5% |
| 3 statistical errors (chance alone: about 1 bin) | 59 | 33.1% |
| half of the reported uncertainty | 59 | 8.0% |
| the whole reported uncertainty | 27 | 2.0% |

The two 59s are different sets of bins; 33 bins are in both.
Of the 27 bins, 9 are within 3 statistical errors, so their misfit can partly be chance; of the 59 above half the uncertainty, 26 are.

**As a scale, the same counts for our other two results.** Both are folded with the 2D response. The uncertainty is version 2's in every row.

| result | over 2 statistical errors | over 3 | over half of the reported uncertainty | over the whole |
|---|---|---|---|---|
| summed five-observable | 97 | 59 | 59 | 27 |
| separate 2D | 36 | 12 | 34 | 15 |
| our IBU | 2 | 1 | 12 | 2 |

In the median bin the misfit is 2.0%, its statistical error 1.0% and the reported uncertainty 8.2%.

**Where the 27 bins are:** 13 of them are at p∥ 40–60 GeV/c, where the separate 2D result misses the counts by nearly as much (+14.8% against +15.6% in the whole column). The other 14 are at pT below 0.33 GeV/c or at and near the edge of the measured region at large angles.
All 27 are listed in `table205.log`. The largest misfit, +76%, is in the bin at pT 1.25–1.5 and p∥ 3–3.5, which the limit of 20 degrees cuts almost to nothing. It has only 118 counts and a statistical error of 21%.

## What this comparison can't show
- **A misfit in a reconstructed bin isn't the error of the true bin with the same edges.** Events move between bins, so one wrong true bin spreads over several reconstructed ones, and errors of true bins can cancel in the fold.
- **It doesn't test the reported uncertainty.** Most of that uncertainty (flux, detector, background) isn't tested here, because the unfolding and the fold use the same assumptions. So a misfit smaller than the reported uncertainty doesn't show that the uncertainty is large enough.
- **A misfit larger than the reported uncertainty doesn't by itself show that the uncertainty is too small.** The reason is the first point: a reconstructed bin isn't the true bin.
- **It doesn't say which way a result should be changed,** nor which muon result is closer to the truth.
- **It doesn't use the correlations between bins.** The shape χ² depends on them strongly, so a small misfit in single bins can still matter there.
- **The hadronic results** of the five-observable unfolding aren't tested here.
- The unfolding was fitted to these counts, so the misfits can be smaller than for an independent sample.
