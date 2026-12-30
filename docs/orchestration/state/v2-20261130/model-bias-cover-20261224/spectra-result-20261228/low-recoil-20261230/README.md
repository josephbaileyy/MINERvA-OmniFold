# The whole low-recoil share with five known truths, 139.57 MeV

**PRELIMINARY,** until version 2 is released. Simulation only; no number of version 2 depends on it.

Sec. 5.2 of the note compares the share of the cross section at E_avail < 0.4 GeV and 0.4 ≤ q3 < 1.2 GeV/c with the prior's. `../../FIVE-TRUTHS-AMENDMENT-2.md` tested its two parts, S3 (q3 below 0.6 GeV/c) and S4 (above), but not their sum. This is the sum.

**Calculated on 30 December 2026, after S1 to S4 had been read.** No rule fixed beforehand covers it. No new file was opened: the shares are the unrounded ones in `../result-scaled.json.txt`, and the uncertainty is version 2's, with its correlations.

## Outcome

GiBUU hybrid:

| share | unfolded | true | prior | error, in its uncertainty | part of the true difference from the prior that is found |
|---|---|---|---|---|---|
| S1, E_avail < 0.8 GeV | 47.41% | 49.13% | 43.74% | −1.70 | 0.68 |
| S3 | 8.48% | 8.09% | 7.10% | +2.16 | 1.40 |
| S4 | 13.05% | 13.91% | 11.29% | −1.12 | 0.67 |
| **S3 + S4** | 21.53% | 22.00% | 18.39% | **−0.56** | 0.87 |

- **The errors of S3 and S4 have opposite signs,** so they partly cancel in the sum.
- **The unfolded sum stays 3.7 times its uncertainty away from the prior's;** S1 stays 3.6 and S4 2.3 times away.
- **Other truths:** the error of the sum is at most 0.36 of its uncertainty (NuWro).
- **Our result** has 18.23% there, the prior 18.39%: a difference of −0.19 of the uncertainty.
- The last column of `output.txt` says little where the true share is close to the prior's, for example 4.31 for S1 with GENIE with MEC.

## What this doesn't show

- How often the uncertainty of a share contains the truth. That wasn't tested for any share.
- What the unfolding does for a truth other than these five.

## Checked

`review` calculated every number of `output.txt` and of this page again on 30 December 2026, with its own program (`recalc-sec42-sums.py`, sha256 `4def422c088375295e63ddccdf17f97913d98aeface0d6c9bd621331d19b3a88`), and all of them agree. `review` had seen the numbers before, so this wasn't a blind check. Both calculations read the same two input files.

## Files

| file | what |
|---|---|
| `low_recoil_share.py` | the calculation; it stops if an input has another sha256, or if it doesn't give the committed errors of S1, S3 and S4 to 10⁻⁶ |
| `test_low_recoil_share.py` | four tests on made-up numbers, one of them the uncertainty against 200,000 random draws |
| `output.txt` | the printed output, unchanged |

Run from this folder:

```
python3 -I -B low_recoil_share.py ../result-scaled.json.txt ../../../../v2-5d-own-weights-20261227/projection/projection/projection.json
```
