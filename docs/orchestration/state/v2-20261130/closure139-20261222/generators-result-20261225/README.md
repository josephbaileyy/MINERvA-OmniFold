# Grades of the closure tests with five generator truths, 139.57 MeV

**PRELIMINARY,** until version 2 is released. By the rules of `../DECLARATION.md` (sha256 `534643a6…`), sections 4 and 7, and `../FIVE-TRUTHS.md` with its amendment 1. The words below are those of section 6.

`result.txt` and `result.json` are the program's output, unchanged:

| file | sha256 |
|---|---|
| `result.txt` | `424c5e25367faaa57fc7ff6db01053a2bad6c8c79845eafee8c8201113b11a2d` |
| `result.json` | `36c51e5fa0ac2c8e4cc28a49d19c861c03056940ce71fe6d09462eb460e97a22` |

## Outcome

A bias **exceeds the criteria** if any cell has |z| above 2 or if the χ² probability (16 degrees of freedom) is below 0.01. Otherwise it is **within** them. The covariance without the added fluctuation term is the test; the one with the term stands beside it. A generator that is part of the model-spread term is left out of it when it is the truth.

**Five truths were graded. One exceeds the criteria, the GiBUU hybrid, and it does so with both covariances.**

| truth | left out | without the term: largest \|z\| | probability | with the term: largest \|z\| | probability | |
|---|---|---|---|---|---|---|
| MINERvA Tune v1 (the prior) | nothing | 0.005 (R06) | 1.0 | 0.004 (R06) | 1.0 | within |
| GENIE without MEC | nothing | 0.36 (R06) | 0.58 | 0.34 (R10) | 0.99 | within |
| GENIE with MEC | GENIE with MEC | 0.28 (R06) | 0.62 | 0.24 (R06) | 0.99 | within |
| NuWro | NuWro | 1.27 (R07) | 0.024 | 1.12 (R07) | 0.56 | within |
| GiBUU hybrid | GiBUU | 4.47 (R06) | 3.9 × 10⁻⁴⁰ | 3.91 (R02) | 6.2 × 10⁻¹⁶ | **exceeds** |

- **The GiBUU hybrid** exceeds the limit on |z| in two cells, R02 and R06, with both covariances. The added term does not cover it. The unfolded cross section is 35.9% above the truth in R02 and 26.8% above it in R06. In R07, R10 and R15 it is off by more than 10% too: −14.6%, +11.9% and +10.1%.
- **NuWro:** the largest mean residual is −10.5% (R07). Without the added term, its probability of 0.024 isn't far from the limit of 0.01.
- **Both GENIE truths:** no mean residual is above 3.1%.
- **With nothing left out,** which has no trigger, the GiBUU hybrid still has |z| above 2 in R02 and R06: 2.64 and 4.20 without the term, 2.56 and 3.66 with it. The other printed variants are in `result.txt`.

## Beside the 135 MeV result

Each result is graded only against the covariance of its own version. The two use different pseudo-experiments and different covariances, so **their difference is not the effect of the pion mass**. The program recomputes the GiBUU row of 135 MeV:

| GiBUU hybrid, true available energy with | covariance | largest \|z\| | probability | cells with \|z\| > 2 |
|---|---|---|---|---|
| 139.57 MeV | version 2, without the term | 4.47 | 3.9 × 10⁻⁴⁰ | R02, R06 |
| 139.57 MeV | version 2, with the term | 3.91 | 6.2 × 10⁻¹⁶ | R02, R06 |
| 135 MeV | version 1, without the term | 4.53 | 5.4 × 10⁻²⁸ | R02, R06 |
| 135 MeV | version 1, with the term | 3.97 | 1.0 × 10⁻¹² | R02, R06 |

## What this doesn't show

- That the uncertainties cover these truths, that the method is unbiased, or that it is validated for real data. The simulated data and the unfolding share one detector simulation.
- How likely such a bias is. It is fixed, not random, so the probability only describes its size.
- Why part of the change to GiBUU is lost. The studies of the cause, and the missing fraction ρ, are from 135 MeV.
- **Nothing about the joint generator test (JOINT-139), and nothing from it.** Both use the same 80 files, so neither may be quoted as confirming the other.
- The three GENIE-based truths are not separate confirmations of each other.
- The finer bins of the hadronic spectra. They have their own rules (`../../model-bias-cover-20261224/FIVE-TRUTHS-AMENDMENT-2.md`) and are read later.

It changes no number of version 2.

## How it was read

- **Permission:** the director's row `GRADE-GENERATORS` in `../ADDED-LINES.md`, on main since `77b87bfe2830a40c3c82c91ccb68fff219aa4745`, and their separate start.
- **Run:** once, on 25 December 2026 at 02:20:31Z, from a fresh clone at that commit, with `nd-unfolding/closure139/read_grades.py` (`bd3a8941…`), exit code 0.
- **Inputs:** the 80 half-simulation files of `../half-80.sha256`, 16 noise-free unfoldings for each truth. None had to be repeated.
- **Before the result,** the program reproduced the committed 135 MeV values.
- **The director opened the result first** and found it valid.
- **Recalculated by `review`** before it opened these files. All 18 grades agree to rounding: verdicts, the cell with the largest |z|, the cells beyond 2; |z| to 3 × 10⁻¹⁴, χ² to 2 × 10⁻¹² and the probability to 3 × 10⁻¹³ (both relative).
  - `recalc-five.py` (`8f8a4dc1…`) is its program and `review-grades.json.txt` (`3e59908d…`) its grades, both unchanged.
  - **It is a separate calculation, not one by somebody who hadn't seen the program.** Its formulas come from the texts on main, and `read_grades.py` stayed closed while it was written. But the same reviewer had reviewed all of `read_grades.py` on 24 December and run its covariance step on version 2's files.
  - **Not checked there:** the unfoldings, the metadata in the 80 files, how version 2's covariance was put together, and the 135 MeV check.
