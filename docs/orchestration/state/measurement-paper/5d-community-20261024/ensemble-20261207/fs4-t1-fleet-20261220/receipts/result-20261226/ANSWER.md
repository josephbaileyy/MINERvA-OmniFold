# T1's grades recalculated (review, 26 December 2026): agrees

For the director only. Report 330ebbca…, T0's readout from main 51fddc1a…, T1's manifest 2061541b….
Program recalc_t1_grades.py (3fc14d635170aff8d14bf9427a842cd7239b556be1bc2f5084bc1377096a7cb9), output output.txt (2a79837299d6b7fcf4feec0fdf085a229650b50545d0417a6dd110ec350b660b). It imports nothing from the project.

**Outcome: G4-FAIL-A, "C1 stops". Same as the report.**

## 1. Bias at the 17 truths: FAIL
- C1 is worse than the control at three truths, as reported: A7_nuwro, A7_gibuu and stage0c_gibuu. The other 14 are no worse.

| truth | RMS minus control's | floor | maximum minus control's | floor |
|---|---|---|---|---|
| A7_nuwro | **0.00105** | 0.00051 | -0.00026 | 0.00227 |
| A7_gibuu | 0.00017 | 0.00046 | **0.00189** | 0.00176 |
| stage0c_gibuu | **0.00052** | 0.00041 | 0.00137 | 0.00176 |

- **The outcome doesn't depend on the floors.** The RMS floor needs the bias in each of the 16 cells, which the report doesn't have. But it can't be above 0.00058 at any truth, whatever the cells are, and A7_nuwro is at 0.00105. One truth is enough for FAIL.
- All 17 maximum floors are 3.6 times one of the control's 16 spreads, as the formula asks. All 17 RMS floors lie within the limits that follow from the report's own numbers.
- A7_gibuu also follows if the report names the right cell for the maximum. **stage0c_gibuu is the only truth whose grade I can't confirm without products.**
- C1's own spread is really zero: by the manifest, all 52 stability products of (T1,R) hold the same arrays (52 different jitter settings, 52 different files).
- For scale: the failures are differences of 0.05 to 0.19 percentage points in biases of 5 to 37%. The rule has no allowance beyond the floor.

## 2. Background regions: FAIL
- 19 of the 22 ratios are above 0.2; the largest is J91 with 2.83. Within the limit: J98 (0.100), J161 (0.082), EW9 (0.153).
- I took the 22 names from erratum 1 and the ratios from the two bias lists in the report. All 153 ratios and the list of 19 are the same as the report's.

## 3. Verdict and what follows
- Checks passed, the control is informative (0.759 and 6.83 against limits 0.3 and 1.0), stability passes (0 and 0). Then (a) decides: G4-FAIL-A.
- C1 stops and doesn't enter G5. Joseph's exception exists only for (b) or (c) when (a) passes, so it isn't available here.
- The next candidate in the order C2, C3′, C4 goes on with its own route if it has opened. If none passes, version 2's estimator stays.
- Amendment 1 asks that your decision record says whether a G3 or G4 result of a later candidate already existed. No ruling on C1 may rest on one.

## 4. The control's values
- RMS and maximum at all 17 truths, the 16 spreads and the stability numbers are exactly those in T0's readout on main.

## What I couldn't recalculate, and what I'd need
- **For the outcome I need nothing from NERSC,** as long as the report's RMS values are taken as given.
- To check the RMS and maximum themselves, and stage0c_gibuu's floor: the closures of A7_nuwro, A7_gibuu and stage0c_gibuu in (T1,R) and (T0,R), six files. All 17 truths would be 34 files.
- The nominal closure (b) is taken from the report (PASS). It needs the 40 nominal products and the 100 replicas, and can't change the outcome.
- The background biases themselves need four files: E_bkg and E_sig in (T1,R) and (T1,B0). They can't change the outcome either.
