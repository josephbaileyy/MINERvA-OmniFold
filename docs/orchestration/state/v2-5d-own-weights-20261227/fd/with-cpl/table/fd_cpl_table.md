# The 5B block's addition: every matrix-dependent number, without and with C_PL5D

Without: C_total + C_resp (the committed readouts). With: C_total + C_resp + C_PL5D. first added, under DECISION-20261030 item 2, to this analysis's earlier result, which subtracts 135 MeV per charged pion in the true available energy; that decision followed the data. Kept for this result, which subtracts 139.57 MeV: the audit was repeated on the new block with the same stop condition and thresholds, and the condition did not fire (V2-RUN-PERIOD-AUDIT-REPORT.md); the data product gives the covariance with and without the block.

## sigma/f per cell

| cell | without | C_PL5D | with | with / without |
|---|---:|---:|---:|---:|
| R00 | 7.157% | 0.486% | 7.174% | 1.0023 |
| R01 | 6.998% | 2.692% | 7.498% | 1.0714 |
| R02 | 13.589% | 1.142% | 13.637% | 1.0035 |
| R03 | 12.311% | 1.483% | 12.400% | 1.0072 |
| R04 | 4.236% | 2.327% | 4.833% | 1.1409 |
| R05 | 7.054% | 3.136% | 7.720% | 1.0944 |
| R06 | 5.669% | 2.829% | 6.335% | 1.1176 |
| R07 | 8.191% | 2.665% | 8.614% | 1.0516 |
| R08 | 6.544% | 0.242% | 6.549% | 1.0007 |
| R09 | 6.249% | 2.731% | 6.820% | 1.0913 |
| R10 | 8.602% | 1.379% | 8.711% | 1.0128 |
| R11 | 12.897% | 2.290% | 13.099% | 1.0156 |
| R12 | 6.540% | 2.198% | 6.900% | 1.0550 |
| R13 | 11.135% | 2.635% | 11.442% | 1.0276 |
| R14 | 5.307% | 2.129% | 5.718% | 1.0775 |
| R15 | 7.871% | 2.390% | 8.226% | 1.0451 |

## Stage G

| prediction | kind | ndf | chi2 without | p without | chi2 with | p with |
|---|---|---:|---:|---:|---:|---:|
| genie_cv | total | 16 | 105.322 | 3.45e-15 | 100.258 | 3.1e-14 |
| genie_cv | shape_only | 15 | 104.565 | 1.77e-15 | 95.592 | 8.88e-14 |
| genie_mec | total | 16 | 272.414 | 1.28e-48 | 229.293 | 8.91e-40 |
| genie_mec | shape_only | 15 | 260.360 | 9.08e-47 | 229.245 | 2.28e-40 |
| nuwro | total | 16 | 188.043 | 2.04e-31 | 122.189 | 2.08e-18 |
| nuwro | shape_only | 15 | 188.018 | 5.71e-32 | 105.526 | 1.16e-15 |
| gibuu | total | 8 | 59.916 | 4.84e-10 | 45.563 | 2.88e-07 |
| gibuu | shape_only | 7 | 27.621 | 0.000258 | 24.418 | 0.000962 |
| mnvtune_v1 | total | 16 | 326.219 | 9.25e-60 | 262.893 | 1.16e-46 |
| mnvtune_v1 | shape_only | 15 | 311.507 | 2.26e-57 | 262.880 | 2.74e-47 |

## The flux bootstrap: each total chi2's replicate percentiles 16 / 50 / 84

| variant | prediction | without | with |
|---|---|---|---|
| correlation | genie_cv | 103.55 / 105.45 / 107.05 | 98.83 / 100.32 / 101.50 |
| correlation | genie_mec | 264.11 / 272.85 / 279.81 | 224.98 / 229.31 / 232.91 |
| correlation | nuwro | 185.28 / 188.14 / 189.86 | 120.36 / 122.30 / 123.78 |
| correlation | gibuu | 58.97 / 60.03 / 60.76 | 45.09 / 45.61 / 45.97 |
| correlation | mnvtune_v1 | 313.31 / 327.29 / 339.76 | 255.98 / 263.20 / 269.33 |
| block | genie_cv | 104.46 / 105.98 / 107.74 | 99.19 / 100.85 / 103.04 |
| block | genie_mec | 268.33 / 273.64 / 279.03 | 227.01 / 230.06 / 232.84 |
| block | nuwro | 186.44 / 188.32 / 189.87 | 120.51 / 122.73 / 124.97 |
| block | gibuu | 57.18 / 60.72 / 64.66 | 44.03 / 45.99 / 48.18 |
| block | mnvtune_v1 | 320.55 / 328.48 / 337.32 | 259.77 / 264.56 / 269.10 |

## Every other number

`fd_cpl_table.json` `leaves` pairs every numeric leaf of each readout:

- g: 861 paired leaves
- g_diag: 6006 paired leaves
- g_followup: 3052 paired leaves
- g_sens2: 3464 paired leaves
- flux_boot: 624 paired leaves

NOT CITABLE FOR: a validated size for C_PL,5D: a block built from the observed differences contains them by construction; the cause of a period difference, or which period is right; a coverage or calibration statement.
