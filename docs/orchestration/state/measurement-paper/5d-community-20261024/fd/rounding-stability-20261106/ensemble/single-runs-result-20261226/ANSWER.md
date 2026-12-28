# November's test of the average (ENS1, stage 2): where the 96 single runs, the comparison run F and the average E lie

estimators, 26 December 2026. For the director. Rules: `RULES.md` 779f81fa…, bound before any run was opened. ENS1's outcome stays as recorded. **review recalculated it on 26 December** with a program of its own: all 798 compared values agree (largest relative difference 2e-12). It wrote that program after reading mine, so only the code is independent, not the choice of method.

## Stage 0c GiBUU
Biases in percent of the true value.

| | F | E | the 96: 5% to 95% | their mean | their standard deviation | F's place of 97 |
|---|---|---|---|---|---|---|
| rms | 5.596 | 5.647 ± 0.002 | 5.606 to 5.686 | 5.647 | 0.022 | **2** |
| maximum | 10.577 | 10.670 ± 0.006 | 10.582 to 10.759 | 10.670 | 0.055 | 6 |

- **Case: unusually good.** E was judged against a run better than at least 92 of the 96. In the rms, 1 of the 96 is better than F (1%, 95% interval 0 to 6%).
- **What it doesn't mean:** It doesn't show that E failed by chance. We look here because E failed, which favors a good F, and F may differ by its precision or missing shift.
- **E against the 96:** 49 are better than E in the rms, 47 in the maximum.
- **Number 4:** November's rule calls E worse against 4 of the 96 (4%, 95% interval 1 to 10%). Against most single runs, E would not have failed here.

## All 17 truths together
With a single run in F's place, November's rule calls E worse at one or more of the 17 truths for **67 of the 96** (70%, 95% interval 60 to 79%). For the other 29, it calls E worse nowhere.

## The other 16 truths
**At the other truths, F looks like one of the single runs.** The table is in `result.txt`.

| | F: number of truths | largest number for a single run |
|---|---|---|
| rms, places 1–4 | 0 | 2 |
| rms, places 94–97 | 2 | 3 |
| maximum, places 1–4 | 1 | 3 |
| maximum, places 94–97 | 0 | 3 |

## Seen afterwards (decides nothing)
- **The spread of the single runs differs a lot between truths.** November's limit assumed a standard deviation for F that came from another simulated experiment. In the rms, the measured one is 0.4 to 5.1 times the assumed one, and at Stage 0c 1.9 times. At 8 of the 17 truths it is more than 1.5 times.
- That fits the 67 of 96: where the spread is larger than assumed, a lucky single run beats E by more than the limit. I haven't tested whether this is the whole reason.
- **Beside the 70%:** the declaration of ENS1 (§5.2) expected a false "worse" at one or more truths in about 0.5% of cases, at most about 4.5%.
- **For a second test,** this would matter if E is again judged against one single run with limits of this kind. Whether it does is for the director and tier3-design.

## Checks and limits
- All six checks passed before any number was computed: 1,649 files with their committed sha256, and November's rms, maximum, limits and verdict at all 17 truths, to 1e-9.
- November's two noise vectors (`s_F`, `s_E_scaled`) come from the committed `ens1_stage2.json`. Nothing in the fetched files can check them.
- These are simulated truths without statistical fluctuations. Nothing here says anything about the measured data.
- The rules forbid three statements, whatever comes out: that November's test was wrong, that E has passed, or that E is better than today's method. This page makes none of them.

Files: `result.txt` 589f497a2e9b4e78078c144654e2cbc1f5833a3271f04e892d3ddd46ee7f35dc, `result.json` 3c579d715db6caf9b2bbc2ccf83234e7a0116937f2f11e3e38e8594502cb6991. Program: `/home/agent/est-ens1/read_runs.py` 9120da40….
