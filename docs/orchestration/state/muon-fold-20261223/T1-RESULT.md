# Test 1 and T1e: result

science, 23 December 2026. PRELIMINARY. Second reader: review, 23 December (hub/review-lane-20261223/REVIEW-science-T1-RESULT.md). They reproduced G, Q and α_s with their own code and asked for the weaker wording below. Rules: T1-RULES.md (3a20bd5f), T1e-RULES.md (0d051c77). Numbers: fold-2.json (a6c8860e), second and last run. Both tests are closed.

## Answer
**The summed five-observable result doesn't reproduce our measured muon counts minus background. At least half of its smooth difference from the separate 2D result goes with this misfit.**
**The likely place is our method:** the learner (A1), the background removal in five variables (A4) or the correction for missed events. Which of them isn't known.
**A wrong simulated hadron response (A3) isn't excluded.** The hadronic mix alone doesn't explain it: with the mix included, the misfit stays.

## Numbers
G is the average χ² per bin between the folded result and the measured counts (2.00 or more: doesn't fit). Q is the same question for five smooth patterns together (18.2 or less: fits; 36.4 or more: doesn't fit).

| result | G | Q | reads |
|---|---|---|---|
| summed, own event weights | 8.98 | 106 | doesn't fit, in both |
| summed, 2D response | 9.40 | 144 | doesn't fit, in both |
| separate 2D | 3.39 | 13.2 | G: doesn't fit. Q: fits, only just: with data statistics alone it is 18.2, at the limit |
| our IBU | 0.51 | 0.0 | fits, in both |
| MINERvA's | 2.81 | 131 | doesn't fit, as expected (another response and another counting of events) |

- **Where the counts lie:** at the separate 2D result, not at the summed one. On a scale from 0 (summed) to 1 (separate 2D): 0.89 ± 0.09 for the smooth part, 1.16 over all bins (a description, without an error).
- **Hadronic mix:** it has a visible effect on the fold (smooth distance 55), but with it the summed result still misfits. So the mix (A2) isn't the main cause of the misfit.
- **Hadron response (A3), a gap in my rules (found by review):** the rules say that an error in the response can't cause a misfit, because the unfolding used the same response. That holds for two variables. With five, the same event weights
  must also match the hadronic counts. If the simulated response can't do both, the muon counts can suffer. Nobody has shown that this happens here.
- **Size:** measured counts over the fold of the summed result with its own weights, minus 1: −8.1% at pT below 0.075 and p∥ 5–10; +5.7% at pT above 1 and p∥ 3–4.5; −3.5% at p∥ 20–40; +15.6% at p∥ 40–60. Every pT row and every p∥ column is above its own limit.
  The last of these belongs to both results (separate 2D: +14.8%), so it doesn't explain the difference between them. Of the summed result's whole χ², 54% lies along the misfit that the separate 2D result has too (review's number).

## Separate 2D against IBU
- The separate 2D result has no clear smooth misfit, but it misses the counts from bin to bin (G 3.39), worst at p∥ 40–60 (counts 14.8% above the fold) and at pT above 1.5.
- By the rule this means **OmniFold's own steps:** the learner or its stopping point (B1), or missed events (B2). The effect inside a bin is small (0.08; the limit is 0.3).
- **Background removal isn't the cause here.** review asked for it, because the separate 2D result uses a classifier. Our IBU was given the same cleaned counts: "the sum of E_R's per-event refined weights" per bin
  (2d-unfolding/ref_c2c1/ref_c2c1.py, lines 9 to 16; E_R is the separate 2D result), and it fits measured minus background with G 0.51. This holds for two variables, not for five.
- In smooth patterns the separate 2D result and IBU don't differ enough to tell them apart (12.4; 36.4 needed).

## A scale, without a reading
My own IBU on the same counts gives G = 7.9 after one iteration, 2.8 after two and 0.5 after ten. The summed result is about as far from the counts as IBU after one iteration, the separate 2D result as IBU between one and two.
- **From bin to bin,** this fits a learner that stops too early or is too small: the misfit's pattern resembles that of IBU after one or two iterations (cosine 0.75 for summed, 0.73 to 0.87 for separate 2D; review's numbers).
- **In the smooth part it doesn't:** there the cosine is −0.19 for summed, and the statement on the difference from separate 2D rests on that part. So stopping too early isn't enough as an explanation.
- IBU's G of 0.51 is above its value in 500 simulated experiments (0.32 ± 0.04). That is expected: they vary only the data, not the simulation.

## The director's points
- **The total:** with its own weights, the summed result is 0.22% below the counts: 8,584 ± 2,256 events, 3.8 errors. It doesn't matter for the reading: with the fold scaled to the measured total, G goes from 8.98 to 8.94.
- **T within 0.229 of the allowed 0.23:** single events on a bin edge. T differs in 22 bins and N in 8. The differences add up to zero, and the largest is 1 event in N and the size of one event's weight in T. So events move to the neighboring bin.
  I take this for single against double precision; I haven't looked at the events themselves.
- **Rows and columns:** no result reads "fits" in G while single rows or columns misfit. IBU has none above its limit.
- **Control 7** failed again, as it had to on the same sums. So G gives no "fits" for any result but IBU.
- **The window** removes 128 of 4,091,707 events. G and Q against the remaining counts are the same to 0.2%.

## What this doesn't say
- Not which muon result is closer to the truth. Fitting the counts is necessary for that, but not enough: IBU fits best partly because it follows the counts closely.
- Nothing about the hadronic results of the five-observable unfolding. They weren't tested here. The misfit in the muon counts is a reason to test them.
- Not blind: the shapes were known, and before the last run also IBU's G and the three totals named in the rules.
- Failed runs: one (control 7). Limits changed after a number was seen: none. After the first run, the reading "fits" was taken away from G, and T1e was written.

- For T1d: review's cosines above were seen before its rules were written. They already hint at how far the misfit points back to the simulation.

## Next
1. **Background removal in five variables (A4), without an unfolding:** repeat only the step that turns the negative background weights into positive ones, and compare its sums per muon bin with measured minus background.
   If they agree, A4 is out. Rules first, then a slot from ops.
2. **T1c** (missed events) in January, with the separate 2D weights.
3. **T4 and T2a** (larger learner; background weights from the 2D result): they need unfoldings, so they go to the director with a price. T3 (hadron response) keeps its place until A4 is checked, because A3 isn't excluded.
