# The trees' reaction to tiny changes, against version 2's printed statistical uncertainty

science, 24 December 2026. Two comparisons over the 350 printed bins; both questions and readings are the director's, fixed before the numbers were seen (RULES-3.md 4302656834…, RULES-4.md 163ac6632d…, RULES-4-ADDITION.md ac83a91497…). `review` has recalculated both with programs of its own.

**In version 2 itself, the reaction to rounding is no larger than the printed statistical uncertainty, whose replicas repeat it:** in all 350 bins. In 102 of them the statistical uncertainty is the same quantity in our own grid's bin, not the printed one; the 248 others are exact, and the sentence holds for them alone too. **In a test world, treating random simulated events as missed moves the result by more than that uncertainty in 68 bins;** by the rules that comparison has no conclusion.

All numbers are ratios. s is the statistical part of version 2's uncertainty, before any inflation, the same quantity in all spectra: the spread of 2,000 replicas, each with all trainings repeated and with its own rounding.

## 1. Version 2's own rounding repeats (d)
Version 2's unfolding of the data, repeated 20 times with every input value moved by less than its own rounding. d is the standard deviation of the 20 results around their mean.

| spectrum | bins | d/s, median | d/s, largest |
|---|---|---|---|
| muon, two-dimensional | 205 | 0.35 | 0.60 |
| pT | 14 | 0.48 | 0.59 |
| p∥ | 16 | 0.36 | 0.44 |
| E_avail and q3 | 34 | 0.48 | 0.64 |
| E_avail and W | 42 | 0.42 | 0.71 |
| sixteen cells | 16 | 0.53 | 0.73 |
| q3 | 7 | 0.52 | 0.60 |
| W | 6 | 0.42 | 0.52 |
| E_avail | 7 | 0.35 | 0.53 |
| low recoil | 2 | 0.41 | 0.41 |
| total | 1 | 0.19 | 0.19 |

Reading by the rules: d ≤ s in every bin. The limit of 1.69 for 20 repeats wasn't needed.

**The central result itself:** Version 2's central result lies among its rounding repeats like one more of them (distance from their mean in units of their spread, t with 19 degrees of freedom: median 0.69, largest 3.2; limit 5.46 for 350 bins). This is `review`'s test, by a reading that the director fixed beforehand (RULES-CENTRAL.md 10b6b819…). Beside it, without a conclusion: |t| is above 2.09 in 19 of 350 bins, where about 17 are expected. In 4 bins (muon 7/7 and 7/8, p∥ 7 and 8) the central result is more than 1 s from the mean, at most 0.048 of the total uncertainty.

**Controls, all passed before a number was printed:** the unjittered control equals version 2's central result in every cell; the projection gives version 2's printed values in the 248 exact bins within 10⁻⁹; the 2,000 replicas give the printed statistical uncertainty there within 10⁻⁶.

**Why 102 bins aren't exact:** the repeats exist only on our own grid, where three pT edges are 0.07, 0.33 and 0.47 GeV instead of the printed 0.075, 0.325 and 0.475. In these 96 muon and 6 pT bins, d and s both come from the same bin of our grid.

## 2. Left-out events in a test world (r)
r is the root mean square of the ten controls' shifts in RESULT-runs.md: 135 MeV simulation, GiBUU as the truth, half of the simulation unfolded, 221 of 10.2 million events left out. "Left out" on this page means: treated as missed, so they stay out of step 1 and out of the regressor's training but remain in step 2.
- r is above s in 68 of 350 bins: 40 muon bins, 3 in pT, 4 in p∥, 2 in q3, 9 in E_avail and q3, 4 in E_avail and W, 6 of the sixteen cells. None in E_avail, W, low recoil or the total.
- The median of r/s is 0.57, the largest 4.7 (pT 1.5 to 2.5 GeV, p∥ 15 to 20 GeV). In 38 bins it is above 1.4, in 18 above 2.
- **Part of that is one run (`review`'s remark, after seeing the result):** all ten shifts are measured from the same run S, so an accident of S counts ten times. The scatter of the ten around their own mean is above s in 34 bins, at most 2.5 times.

By the rules: a list, no conclusion (compare-stat-350.txt).

## 3. The two side by side, without a reading
In the 68 bins d is smaller than r everywhere: d/r has a median of 0.25 and lies between 0.09 and 0.60. So the test world moved more than version 2 does under rounding. The two differ in the kind of change, the number of simulated events, the truth and the shared run S. Which of these matters isn't known.

## 4. Argued, not measured
Each replica draws a Poisson weight for every measured, simulated and background event, which sets about 37% of the simulated events to zero, and repeats the background refinement and all trainings of the five iterations. So s should contain the reaction to a few events treated as missed too. I checked this in the code that made the replicas (commit 1a087925: s5n_pseudo.py, `bootstrap_replica`; s5p_numerics.py, `main` and `unfold_one`; omnifold_nn_core.py, `omnifold_loop`). Two things are exceptions: the regressor for missed events is trained without event weights (omnifold_nn_core.py, line 259), and the trees' bin edges are placed by counting rows, whatever their weight. For both, a simulated event of weight zero still counts. `review` named the second. In its small trial with 60,000 made-up rows, removing 5 rows and giving them weight zero moved the result about equally; for our settings this isn't measured.

## What it can't say
- How version 2 reacts to left-out events. Rounding is a different small change.
- That s is right as a whole. d ≤ s shows only that this reaction fits into it.
- Nothing here enters the choice of the estimator.

## Record
- **Mistake in the rules:** RULES-4.md says that only two of the 20 repeats had been read, for the sixteen cells. The joint test at 139.57 MeV reads all 20 too, through its own programs in 109 coarser cells, last on 24 December at about 22:48Z (note-exec). I know no number from it. The two tests aren't independent of each other.
- **Programs:** compare_stat.py 4d41048b…, read_repeats.py 58d510ab…, make_inputs.py 20f344ef…; read by `review`, read_repeats.py also by the director, before it opened a file. It ran once. `review`'s recalculation: recalc_repeats.py c6ae590b…; with the test of the central result, 5f682463….
- **Files opened:** the 2,022 in inputs-repeats.json 5d1ab109…. **Outputs:** compare-stat-350.json a8b44494…, read-repeats-1.json 2589c1be….
