# The 96 single runs of November's test of the average (ENS1, stage 2): rules before the look

estimators, 26 December 2026. No single run has been opened. Already known: ENS1's outcome, and the rms and maximum bias of the average E and of the comparison run F at all 17 truths. tier3-design's `PLAN.md` (`cf0f4cce…`) was used. No rule and no verdict changes.

**Compared at each truth:** the 96 single runs (each with its own small shift, double precision), their average E, and F (no shift, single precision). Bias, rms and maximum as in November (`bias_metrics`, sixteen cells).

**Certain without looking:** E's rms and maximum can't exceed the mean of the 96. Where E was worse than F, F was better than the mean single run.

## The numbers, for each truth, for rms and for maximum
1. F's place among the 97 (1 = smallest bias), and the share of the 96 better than F.
2. F, E, and of the 96: smallest, 5%, 50%, 95%, largest, mean, standard deviation. Beside the last: the one November's limit assumed for F, which treats the cells as independent. E's uncertainty: bootstrap over the 96, 10,000 draws, seed 20261226.
3. How many of the 96 are better than E.
4. The share of the 96 against which November's rule would have called E worse, with the limits recomputed for each run: at this truth, and at one or more of the 17.

Shares have a 95% interval (Clopper-Pearson).

## Stage 0c GiBUU
F's place in the rms decides, because E failed there in the rms. The place in the maximum is only reported.

| F's place | what it means | what it doesn't mean |
|---|---|---|
| 1–4 (4 of 97): unusually good | E was judged against a run better than at least 92 of the 96. | It doesn't show that E failed by chance. We look here because E failed, which favors a good F, and F may differ by its precision or missing shift. |
| 5–93: ordinary | An unusual comparison run doesn't explain E's failure. | It doesn't show that E is worse than single runs in general; numbers 3 and 4 say how often it is. |
| 94–97: unusually bad | E failed even against a poor run. This needs a few runs with very large bias, so the files are checked again first. | Before that check, it says nothing about E. |

Added in every case, by number 4 at this truth. Below 10%: "Against most single runs, E would not have failed here." 10% to 90%: "Whether E failed here depended on the comparison run." Above 90%: "The failure here did not depend on the comparison run."

## The other 16 truths
- They come in one table, in November's order. None is quoted alone.
- For each measure, I count at how many of the 16 F has place 1–4, and at how many 94–97. The yardstick is the same count for each of the 96. Run k has the same shift at every truth, so the yardstick includes that the truths share their events.
- If F's count is higher than that of every one of the 96, in either measure: "F has a smaller (or larger) bias than single runs more often than chance gives, so it isn't simply one of them." Otherwise: "At the other truths, F looks like one of the single runs."

## Limits
- Never written: that November's test was wrong, that E has passed, or that E is better than today's method.
- Anything noticed later goes under "seen afterwards" and decides nothing.
- Checks first: every file has its committed sha256, 96 for each truth, with one true spectrum; `ens1_stage2.json` comes out again (numbers to 1e-9 relative, all 17 verdicts). If one fails, no number is read and the director decides.
