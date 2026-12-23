# Result: where the last 0.2 sits

ibu-chi, 2026-12-23. One run of `trace2d.py` (main 3a23e9ef; output `run/trace2d.json`, sha256 7c4b5ea5…, committed at 80b75c42 before it was read). All controls passed.

**Answer by the plan's rules: no single place, and neither check removes it. We stop looking bin by bin.** The main case is IBU at 10 iterations with both counting changes (RN), chi2 42.1 over 205 bins.

## Where: SPREAD OUT
A region needs half of chi2 to carry the difference. None has it. The three largest single regions, and the block:

| region | bins | share of chi2, RN | share, R alone |
|---|---|---|---|
| p\|\| 40-60 column | 14 | 0.40 | **0.88** |
| highest pT row (2.5-4.5) | 8 | 0.35 | 0.33 |
| p\|\| 20-40 column | 14 | 0.29 | 0.12 |
| block: 40-60 column and lowest pT row | 29 | 0.44 | **0.89** |

- Shares overlap and don't add up. All four are above the ruler's 99th percentile (0.19; 0.23 for the block), so RN misses the rule only on the one-half limit. The largest shares lie at high p|| and in the highest pT row.
- **R alone (chi2 40.1) is CARRIED** by the 40-60 column. Counting events wherever they reconstruct (N) takes that column's area-weighted ratio to the published result from 1.095 to 1.018, but chi2 as a whole doesn't fall.

## What: nothing removes it
| check | chi2 before | after | reading |
|---|---|---|---|
| E, the paper's Fig. 5 efficiency | 42.1 | 50.6 | WORSE (all 1,000 sets and both shifts agree) |
| S, one scale (1.0017) | 42.1 | 42.2 | NO |
| E for R alone | 40.1 | 50.6 | WORSE |
| S for R alone (0.9946) | 40.1 | 39.6 | NO |

- The best free scale, 0.938, gives only 39.6.
- 5 and 15 iterations give 96.9 and 67.9, both SPREAD OUT. The same regions lead.
- Extra, not in the plan: after E the difference is still SPREAD OUT.

## B19: the efficiency at true p|| 40-60
| pT row | Fig. 5 | ours, both changes | ours, as we count now |
|---|---|---|---|
| 0-0.075 | 0.977 | 0.979 | 0.876 |
| 0.075-0.15 | 0.898 | 0.895 | 0.862 |
| 0.15-0.25 | 0.923 | 0.920 | 0.863 |
| 0.25-0.325 | 0.903 | 0.902 | 0.850 |
| 0.325-0.4 | 0.882 | 0.879 | 0.814 |
| 0.4-0.475 | 0.887 | 0.886 | 0.830 |
| 0.475-0.55 | 0.877 | 0.872 | 0.812 |
| 0.55-0.7 | 0.887 | 0.886 | 0.822 |
| 0.7-0.85 | 0.872 | 0.867 | 0.795 |
| 0.85-1 | 0.877 | 0.876 | 0.795 |
| 1-1.25 | 0.872 | 0.867 | 0.776 |
| 1.25-1.5 | 0.858 | 0.855 | 0.752 |
| 1.5-2.5 | 0.848 | 0.843 | 0.706 |
| 2.5-4.5 | 0.808 | 0.802 | 0.600 |

**With both counting changes our efficiency equals the paper's to 0.006 or better in all 14 rows.** Either change alone leaves it lower: by up to 0.12 with R, and up to 0.12 with N. So the old gap in this column (0.747 against 0.861) is consistent with the two counting rules alone.

## Noticed after reading (decides nothing)
- **B19 bears on step 3.** `COUNTING-2021.md`, written before the run, found N only in the code. In this column the paper's own figure agrees with N and R together, and not with R alone. The other 15 columns weren't compared.
- **E's WORSE is probably reading error.** Adding one more set of errors of the size of the colour step raises chi2 by about 7 (median 57.9 from 50.6). The figure's own error is of the same size and is already in the 50.6. So E tests the efficiency no finer than this; it is no sign that the paper's efficiency is worse.

## What this doesn't say
- It doesn't say which analysis is right, and it changes no result.
- <!-- absence-ok: this plan's own scope, not a claim that a study does not exist --> What is left needs new unfolding and wasn't tested here: the muon momentum scale, the flux shape above 20 GeV, and the MC model in the response.
