# The 5B block's addition: every matrix-dependent number, without and with C_PL5D

Without: C_total + C_resp (the committed readouts). With: C_total + C_resp + C_PL5D. first added, under DECISION-20261030 item 2, to this analysis's earlier result, which subtracts 135 MeV per charged pion in the true available energy; that decision followed the data. Kept for this result, which subtracts 139.57 MeV: the audit was repeated on the new block with the same stop condition and thresholds, and the condition did not fire (V2-RUN-PERIOD-AUDIT-REPORT.md); the data product gives the covariance with and without the block.

## sigma/f per cell

| cell | without | C_PL5D | with | with / without |
|---|---:|---:|---:|---:|
| R00 | 7.155% | 0.486% | 7.172% | 1.0023 |
| R01 | 7.018% | 2.692% | 7.516% | 1.0711 |
| R02 | 13.559% | 1.142% | 13.607% | 1.0035 |
| R03 | 12.354% | 1.483% | 12.443% | 1.0072 |
| R04 | 4.262% | 2.327% | 4.856% | 1.1393 |
| R05 | 6.961% | 3.136% | 7.635% | 1.0968 |
| R06 | 5.724% | 2.829% | 6.385% | 1.1154 |
| R07 | 8.135% | 2.665% | 8.560% | 1.0523 |
| R08 | 6.506% | 0.242% | 6.510% | 1.0007 |
| R09 | 6.270% | 2.731% | 6.839% | 1.0907 |
| R10 | 8.592% | 1.379% | 8.702% | 1.0128 |
| R11 | 12.937% | 2.290% | 13.139% | 1.0155 |
| R12 | 6.560% | 2.198% | 6.918% | 1.0547 |
| R13 | 11.123% | 2.635% | 11.431% | 1.0277 |
| R14 | 5.301% | 2.129% | 5.712% | 1.0776 |
| R15 | 7.880% | 2.390% | 8.235% | 1.0450 |

## Stage G

| prediction | kind | ndf | chi2 without | p without | chi2 with | p with |
|---|---|---:|---:|---:|---:|---:|
| genie_cv | total | 16 | 112.206 | 1.71e-16 | 109.133 | 6.55e-16 |
| genie_cv | shape_only | 15 | 110.598 | 1.24e-16 | 103.798 | 2.48e-15 |
| genie_mec | total | 16 | 264.010 | 6.86e-47 | 234.078 | 9.4e-41 |
| genie_mec | shape_only | 15 | 256.751 | 5.04e-46 | 234.077 | 2.33e-41 |
| nuwro | total | 16 | 168.841 | 1.43e-27 | 115.438 | 4.12e-17 |
| nuwro | shape_only | 15 | 168.833 | 4.19e-28 | 101.342 | 7.26e-15 |
| gibuu | total | 8 | 58.841 | 7.86e-10 | 44.934 | 3.79e-07 |
| gibuu | shape_only | 7 | 27.842 | 0.000235 | 24.523 | 0.000922 |
| mnvtune_v1 | total | 16 | 316.572 | 9.34e-58 | 273.668 | 7.04e-49 |
| mnvtune_v1 | shape_only | 15 | 307.354 | 1.65e-56 | 273.626 | 1.65e-49 |

## The flux bootstrap: each total chi2's replicate percentiles 16 / 50 / 84

| variant | prediction | without | with |
|---|---|---|---|
| correlation | genie_cv | 110.61 / 112.34 / 113.76 | 107.65 / 109.24 / 110.50 |
| correlation | genie_mec | 256.38 / 264.65 / 270.76 | 228.81 / 234.50 / 238.58 |
| correlation | nuwro | 165.77 / 169.07 / 171.26 | 113.60 / 115.76 / 117.29 |
| correlation | gibuu | 57.68 / 58.93 / 59.81 | 44.32 / 44.98 / 45.42 |
| correlation | mnvtune_v1 | 303.24 / 317.95 / 331.68 | 264.86 / 274.49 / 283.16 |
| block | genie_cv | 111.38 / 112.78 / 114.13 | 108.06 / 109.67 / 111.35 |
| block | genie_mec | 260.71 / 265.35 / 269.93 | 231.08 / 235.11 / 238.47 |
| block | nuwro | 167.24 / 169.36 / 171.08 | 114.26 / 116.17 / 118.08 |
| block | gibuu | 56.36 / 59.57 / 63.65 | 43.51 / 45.31 / 47.64 |
| block | mnvtune_v1 | 311.25 / 319.02 / 328.80 | 269.52 / 275.53 / 282.05 |

## Every other number

`fd_cpl_table.json` `leaves` pairs every numeric leaf of each readout:

- g: 861 paired leaves
- g_diag: 6006 paired leaves
- g_followup: 3052 paired leaves
- g_sens2: 3464 paired leaves
- flux_boot: 624 paired leaves

NOT CITABLE FOR: a validated size for C_PL,5D: a block built from the observed differences contains them by construction; the cause of a period difference, or which period is right; a coverage or calibration statement.
