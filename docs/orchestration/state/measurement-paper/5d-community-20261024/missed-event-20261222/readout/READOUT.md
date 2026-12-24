PRELIMINARY, not released. COVFIX and tune-generator lanes: do NOT open or read this file. It holds results that you must stay blind to.

# Missed-event transfer test at 139.57 MeV: the one final read
By bias-plan, 2026-12-23, MISSEVT-READ. One start of met_read.py, exit code 0. Simulated data only. No outcome changes a version 2 number. Not note text: tier3-design words any closure claim.

## Read this first
**Part A's "doesn't" comes only from OD, the declaration's main run for Part A, in which the detected events have their exact true weights.** In the method as used (B0), the transfer from detected to missed events "works" in all 64 readings.
In B0, most of the error on the missed events is inherited: step 1 already gives the detected events a wrong weight, and the transfer passes it on. Part of that could still come from the transfer in earlier iterations; only S at GiBUU measures this (Part A, below). The verdict itself is the declared one and stays as it is.

## The two verdicts
- **Part A, the fit: "doesn't".** With exact weights for the detected events, the regressor doesn't always carry the detected events' weights over to the missed events within 1% of a cell's cross section.
- **Part B, the assumption: "works".** At the size of these variations, the assumption costs under 1%.

## Part A
3 of the 128 readings lie beyond ±1% by more than their error bar, 3 say "can't tell", and 122 say "works". All six are in OD, the arm in which the detected events have their exact true weights.

| Truth | Cell | Error in OD | Over the cell's 135 MeV uncertainty (no rule) | Reading |
|---|---|---|---|---|
| GiBUU | R02 | +1.78% ± 0.20% | 0.13 | doesn't |
| momentum-transfer tilt | R11 | -2.06% ± 0.24% | 0.15 | doesn't |
| NuWro | R10 | -1.57% ± 0.30% | 0.19 | doesn't |
| GiBUU | R10 | -0.74% ± 0.28% | 0.09 | can't tell |
| momentum-transfer tilt | R08 | -1.15% ± 0.32% | 0.22 | can't tell |
| NuWro | R11 | -0.79% ± 0.29% | 0.06 | can't tell |

- **In the method as used (B0), the transfer part "works" in all 64 readings.** The largest is -0.59% ± 0.06% (momentum-transfer tilt, R11).
- **S, would a perfect transfer help at GiBUU (B0 against CA)?** "a better transfer recovers less than half": 0.133 ± 0.013 of B0's missed-event error. That error is 1.72% rms over the cells.
- **Nominal control:** did not fail; all 16 readings say "works".
- **The declaration's row:** the regressor is worth changing (weighted fit, more trees, cell averages). Any change needs its own declaration and fresh truths.
- **This GiBUU truth is not the note's.**

For context, no rule: B0's missed-event error in the three failing cells, mean over the splits. Whole = transfer + inherited + unsupported (the last is at most 0.02% here).

| Truth | Cell | Whole | Transfer | Inherited |
|---|---|---|---|---|
| GiBUU | R02 | +5.77% | +0.24% | +5.54% |
| momentum-transfer tilt | R11 | +1.32% | -0.59% | +1.89% |
| NuWro | R10 | -2.00% | +0.08% | -2.08% |

B0's missed-event error over all 16 cells, rms of the means over the splits, no rule:

| Truth | Whole | Transfer | Inherited |
|---|---|---|---|
| GiBUU | 1.72% | 0.14% | 1.63% |
| momentum-transfer tilt | 2.65% | 0.26% | 2.67% |
| NuWro | 1.15% | 0.05% | 1.13% |
| GENIE + MEC | 0.24% | 0.01% | 0.24% |

"Inherited" is what the split at the last iteration gives. A transfer error in one iteration can feed step 1 in the next, so part of it could come from the transfer. S measures this at GiBUU only. For the other three truths it isn't measured.

## Part B
All 16 cells say "works". The largest b + h is 0.36% (limit 1%).

In every variation, some fine cells (41 to 3,264 of 65,856) use the declared substitute error sum, because the missed events' own sum came out negative. The substitute is too large, never too small. It can make a reading b too low and its error bar h too wide.

This doesn't affect any cell's "works" or "doesn't": they hold for any smaller noise too. It may have turned other cells into "can't tell".

(Added after the read: here no cell says "can't tell".)

The missed events' sums are differences of two larger sums that agree only to 4.3e-4. In other fine cells the sum may therefore be too small, and the error bar too narrow. This test did not measure by how much.

- For every "works", b_raw + h is under 1%; the largest is 0.43% in R11. That is why the second sentence is the one used.
- These sentences were fixed before the read: READOUT-WORDING.md 680e99690bc7633e14032d1f9d2a814e8273ade09bd77f25d82cfef0e25ee021.

## Files
The two sha256 below are those of the originals. The committed copies have one label line more, so their sha256 differ.
- readout.json, as met_read.py wrote it: fd7c79707eeec5116be8ba3d43087dfc77194aad3d60252f4c1bb5d765931e01
- readout.txt, as met_read.py wrote it: 0f687e035c51365f2d182cb06f832366ecd1fd9c12b19b09286f1cee1a68c8e2
- met_read.py 2d1a8600e5dfef8fd7251fa05de10f6b72d3d2ca4521d4dd8c0992ba1c7854e0, declaration 1fc9f2c603d1f3e2288a26a945ada94275406154f9c177f58cb69d8eeb20ba3c
