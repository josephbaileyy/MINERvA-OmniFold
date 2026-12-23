# C_e^infl's adoption: each Phase 1 readout, OLD (C_e) and C_e^infl

DeltaC_e = C_e^infl - C_e, the covariance increment; C_e^infl = L C_e L^T is this result's own C_e with its eigenvalues of ranks 1-4, 5-8 and 9-16 (largest first) multiplied by the variance factors (band factors) phi_1, phi_2 and phi_3 (V_F.csv and vf_inputs.json, where C_e^infl is called V_F). Band factors derived from pseudo-experiments run on the 135 MeV version of this analysis. They are carried over unchanged (values: blocks5d-20261124/record/blocks5d.json; ruling: vf-carry-20261222/README.md); C_e, its ranks and L are at 139.57 MeV. The effect of the pion mass on the factors is expected to largely cancel, because each is a ratio of two quantities at 135 MeV, but it has not been measured. Neither has the effect of the later completeness fix (KNOWN_ISSUES 113), which the factors predate. The estimated band ratio r_hat_j, which sets phi_j, measures the pseudo-experiments' spread relative to the rebuilt reference block of the same study (LL5D); the two were sampled differently, so part of it can come from that difference. C_e^infl enters the reported covariance C_rep = C_e^infl + C_model + C_resp + C_PL,5D, as adopted by DECISION-20261125 section 3.

## Listings (p < 0.01 or any |z| > 2)

| readout | OLD | C_e^infl | newly listed | cleared |
|---|---|---|---|---|

## Each readout's block (argv)

| readout | OLD key | C_e^infl key |
|---|---|---|
| S with/g | C_resp_plus_C_PL5D | C_resp_plus_C_PL5D_plus_DeltaC_e |
| E with/g | C_resp_plus_C_PL5D | C_resp_plus_C_PL5D_plus_DeltaC_e |
| E with/g_diag | C_resp_plus_C_PL5D | C_resp_plus_C_PL5D_plus_DeltaC_e |
| E with/g_followup | C_resp_plus_C_PL5D | C_resp_plus_C_PL5D_plus_DeltaC_e |
| E with/g_sens2 | C_resp_plus_C_PL5D | C_resp_plus_C_PL5D_plus_DeltaC_e |
| E with/flux_boot | C_resp_plus_C_PL5D | C_resp_plus_C_PL5D_plus_DeltaC_e |
| S nopl/g | C_resp | C_resp_plus_DeltaC_e |
| E nopl/g | C_resp | C_resp_plus_DeltaC_e |
| E nopl/g_diag | C_resp | C_resp_plus_DeltaC_e |
| E nopl/g_followup | C_resp | C_resp_plus_DeltaC_e |
| E nopl/g_sens2 | C_resp | C_resp_plus_DeltaC_e |
| E nopl/flux_boot | C_resp | C_resp_plus_DeltaC_e |

## Stage G, S with/g

| prediction | kind | ndf | chi2 OLD | p OLD | chi2 C_e^infl | p C_e^infl |
|---|---|---:|---:|---:|---:|---:|
| genie_cv | total | 16 | 109.133 | 6.55e-16 | 62.299 | 2.14e-07 |
| genie_cv | shape_only | 15 | 103.798 | 2.48e-15 | 57.601 | 6.49e-07 |
| genie_mec | total | 16 | 234.078 | 9.4e-41 | 139.615 | 8.57e-22 |
| genie_mec | shape_only | 15 | 234.077 | 2.33e-41 | 139.601 | 2.76e-22 |
| nuwro | total | 16 | 115.438 | 4.12e-17 | 83.518 | 3.84e-11 |
| nuwro | shape_only | 15 | 101.342 | 7.26e-15 | 72.635 | 1.51e-09 |
| gibuu | total | 8 | 44.934 | 3.79e-07 | 39.245 | 4.43e-06 |
| gibuu | shape_only | 7 | 24.523 | 0.000922 | 20.806 | 0.00407 |
| mnvtune_v1 | total | 16 | 273.668 | 7.04e-49 | 158.641 | 1.53e-25 |
| mnvtune_v1 | shape_only | 15 | 273.626 | 1.65e-49 | 157.962 | 6.27e-26 |

Matrices: OLD C_total + C_resp + C_PL5D + V_g + 100 f f^T (free normalization) / C_e^infl C_total + C_resp + C_PL5D + DeltaC_e + V_g + 100 f f^T (free normalization); OLD C_total + C_resp + C_PL5D + V_g / C_e^infl C_total + C_resp + C_PL5D + DeltaC_e + V_g

## Stage G, E with/g

| prediction | kind | ndf | chi2 OLD | p OLD | chi2 C_e^infl | p C_e^infl |
|---|---|---:|---:|---:|---:|---:|
| genie_cv | total | 16 | 109.133 | 6.55e-16 | 62.299 | 2.14e-07 |
| genie_cv | shape_only | 15 | 103.798 | 2.48e-15 | 57.601 | 6.49e-07 |
| genie_mec | total | 16 | 234.078 | 9.4e-41 | 139.615 | 8.57e-22 |
| genie_mec | shape_only | 15 | 234.077 | 2.33e-41 | 139.601 | 2.76e-22 |
| nuwro | total | 16 | 114.987 | 5.02e-17 | 83.773 | 3.45e-11 |
| nuwro | shape_only | 15 | 98.013 | 3.1e-14 | 69.901 | 4.65e-09 |
| gibuu | total | 8 | 47.167 | 1.43e-07 | 41.376 | 1.77e-06 |
| gibuu | shape_only | 7 | 21.578 | 0.003 | 18.216 | 0.011 |
| mnvtune_v1 | total | 16 | 273.668 | 7.04e-49 | 158.641 | 1.53e-25 |
| mnvtune_v1 | shape_only | 15 | 273.626 | 1.65e-49 | 157.962 | 6.27e-26 |

Matrices: OLD C_total + C_resp + C_PL5D + V_g + 100 f f^T (free normalization) / C_e^infl C_total + C_resp + C_PL5D + DeltaC_e + V_g + 100 f f^T (free normalization); OLD C_total + C_resp + C_PL5D + V_g / C_e^infl C_total + C_resp + C_PL5D + DeltaC_e + V_g

## Stage G, S nopl/g

| prediction | kind | ndf | chi2 OLD | p OLD | chi2 C_e^infl | p C_e^infl |
|---|---|---:|---:|---:|---:|---:|
| genie_cv | total | 16 | 112.206 | 1.71e-16 | 63.373 | 1.4e-07 |
| genie_cv | shape_only | 15 | 110.598 | 1.24e-16 | 60.700 | 1.91e-07 |
| genie_mec | total | 16 | 264.010 | 6.86e-47 | 155.544 | 6.28e-25 |
| genie_mec | shape_only | 15 | 256.751 | 5.04e-46 | 152.572 | 7.44e-25 |
| nuwro | total | 16 | 168.841 | 1.43e-27 | 110.320 | 3.9e-16 |
| nuwro | shape_only | 15 | 168.833 | 4.19e-28 | 109.788 | 1.77e-16 |
| gibuu | total | 8 | 58.841 | 7.86e-10 | 49.702 | 4.66e-08 |
| gibuu | shape_only | 7 | 27.842 | 0.000235 | 23.122 | 0.00162 |
| mnvtune_v1 | total | 16 | 316.572 | 9.34e-58 | 181.618 | 3.99e-30 |
| mnvtune_v1 | shape_only | 15 | 307.354 | 1.65e-56 | 179.378 | 3.17e-30 |

Matrices: OLD C_total + C_resp + V_g + 100 f f^T (free normalization) / C_e^infl C_total + C_resp + DeltaC_e + V_g + 100 f f^T (free normalization); OLD C_total + C_resp + V_g / C_e^infl C_total + C_resp + DeltaC_e + V_g

## Stage G, E nopl/g

| prediction | kind | ndf | chi2 OLD | p OLD | chi2 C_e^infl | p C_e^infl |
|---|---|---:|---:|---:|---:|---:|
| genie_cv | total | 16 | 112.206 | 1.71e-16 | 63.373 | 1.4e-07 |
| genie_cv | shape_only | 15 | 110.598 | 1.24e-16 | 60.700 | 1.91e-07 |
| genie_mec | total | 16 | 264.010 | 6.86e-47 | 155.544 | 6.28e-25 |
| genie_mec | shape_only | 15 | 256.751 | 5.04e-46 | 152.572 | 7.44e-25 |
| nuwro | total | 16 | 162.734 | 2.36e-26 | 107.328 | 1.44e-15 |
| nuwro | shape_only | 15 | 162.370 | 8.26e-27 | 105.737 | 1.06e-15 |
| gibuu | total | 8 | 61.565 | 2.3e-10 | 52.155 | 1.57e-08 |
| gibuu | shape_only | 7 | 24.395 | 0.000971 | 20.132 | 0.00529 |
| mnvtune_v1 | total | 16 | 316.572 | 9.34e-58 | 181.618 | 3.99e-30 |
| mnvtune_v1 | shape_only | 15 | 307.354 | 1.65e-56 | 179.378 | 3.17e-30 |

Matrices: OLD C_total + C_resp + V_g + 100 f f^T (free normalization) / C_e^infl C_total + C_resp + DeltaC_e + V_g + 100 f f^T (free normalization); OLD C_total + C_resp + V_g / C_e^infl C_total + C_resp + DeltaC_e + V_g

Every other number is in the readouts themselves (`fd/with-vf/readout/`); no number is paired here by its position alone.


NOT CITABLE FOR: a validated size for C_e^infl; the size of the effect of the pion mass, or of the completeness fix, on the band factors; a coverage or calibration statement: the factors were measured on pseudo-experiments at two generator tunes (G18 and AR23), so a coverage test at those tunes that includes this block is partly circular. Readings go to the director first.
