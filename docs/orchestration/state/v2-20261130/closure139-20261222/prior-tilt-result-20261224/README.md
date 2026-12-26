# Grades of the closure tests with the prior and with a tilted momentum transfer, 139.57 MeV

**PRELIMINARY,** until version 2 is released. By the rules of `../DECLARATION.md` (sha256 `534643a6…`), section 4. The words below are those of its section 6.

`result.txt` and `result.json` are the program's output, unchanged:

| file | sha256 |
|---|---|
| `result.txt` | `4ba355877ae76315fc600378a4289891cae8caba22f7ee6eff1a9542108cfd17` |
| `result.json` | `264cc3f75df900711d9de6c0de8a3a5b7e6462d116e4faaff384dfe87ebbfdc8` |

## Outcome

A bias **exceeds the criteria** if any cell has |z| above 2 or if the χ² probability (16 degrees of freedom) is below 0.01. Otherwise it is **within** them. The covariance without the added fluctuation term is the test; the one with the term stands beside it.

- **The prior as the truth (nominal): within the criteria, with both covariances.** Any mean offset is small next to version 2's uncertainty: the largest |z| is 0.01.
- **The tilt: exceeds the criteria when compared with the uninflated covariance,** the one without the added term. It does so by its probability alone; no cell has |z| above 2.
- **The tilt with the added term: within the criteria.**
- **The tilt's largest mean residual** is 13.0% of the truth, in cell R15. Three cells are off by more than 10%: R03, R10 and R15.
- **Count:** 2 truths were graded; 1 exceeds the criteria without the term, and none with it.

## Beside the 135 MeV result

Each result is graded only against the covariance of its own version. The two use different pseudo-experiments and different covariances, so **their difference is not the effect of the pion mass**.

| truth | true available energy with | covariance | largest \|z\| | probability | |
|---|---|---|---|---|---|
| nominal | 139.57 MeV | version 2, without the term | 0.008 (R01) | 1.0 | within |
| nominal | 139.57 MeV | version 2, with the term | 0.008 (R01) | 1.0 | within |
| nominal | 135 MeV | version 1, without the term | 0.009 | 1.0 | within |
| nominal | 135 MeV | version 1, with the term | 0.009 | 1.0 | within |
| tilt | 139.57 MeV | version 2, without the term | 1.57 (R15) | 1.7 × 10⁻⁶ | exceeds |
| tilt | 139.57 MeV | version 2, with the term | 1.50 (R15) | 0.12 | within |
| tilt | 135 MeV | version 1, without the term | 1.55 | 9.9 × 10⁻⁶ | exceeds |
| tilt | 135 MeV | version 1, with the term | 1.48 | 0.13 | within |

With NuWro left out of the model-spread term, which has no trigger, the tilt's largest |z| and its probability at 139.57 MeV are 1.58 and 1.6 × 10⁻⁶ without the added term, and 1.50 and 0.11 with it.

## What this doesn't show

- That the uncertainties cover the truth, that the method is unbiased, or that it is validated for real data. The simulated data and the unfolding share one detector simulation.
- How likely such a bias is. It is fixed, not random, so the probability only describes its size.
- Why part of the tilt is lost. The studies of the cause, and the missing fraction ρ, are from 135 MeV.

It changes no number of version 2.

## How it was read

- **Permission:** the director's row in `../ADDED-LINES.md`, on main since `ce3c23f5d79ba41d0a831a4b3125ec1c56c4fa59`, and their separate start.
- **Run:** once on 24 December 2026, from a fresh clone at that commit, with `nd-unfolding/closure139/read_grades.py` (`bd3a8941…`), exit code 0. A second run gave the same two files.
- **Inputs:** 40 nominal pseudo-experiments (seeds 816000 to 816039) and 20 with the tilt (817000 to 817019). None had to be repeated. Their sums are in `result.txt`.
- **Before the result,** the program reproduced the committed 135 MeV values.
- **Checked by the director,** who opened the result first: they recalculated χ², the probabilities and the largest |z| from the means in `result.json` and version 2's two matrices. All verdicts agree. Their χ² differs by less than 0.5%, because they left out the correlations between the cells' statistical errors.
