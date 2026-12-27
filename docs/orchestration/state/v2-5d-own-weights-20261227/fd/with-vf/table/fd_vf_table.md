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
| genie_cv | total | 16 | 100.258 | 3.1e-14 | 55.935 | 2.49e-06 |
| genie_cv | shape_only | 15 | 95.592 | 8.88e-14 | 51.288 | 7.4e-06 |
| genie_mec | total | 16 | 229.293 | 8.91e-40 | 136.675 | 3.22e-21 |
| genie_mec | shape_only | 15 | 229.245 | 2.28e-40 | 136.675 | 1.04e-21 |
| nuwro | total | 16 | 122.189 | 2.08e-18 | 89.489 | 3.11e-12 |
| nuwro | shape_only | 15 | 105.526 | 1.16e-15 | 77.324 | 2.15e-10 |
| gibuu | total | 8 | 45.563 | 2.88e-07 | 40.007 | 3.19e-06 |
| gibuu | shape_only | 7 | 24.418 | 0.000962 | 20.943 | 0.00385 |
| mnvtune_v1 | total | 16 | 262.893 | 1.16e-46 | 155.421 | 6.64e-25 |
| mnvtune_v1 | shape_only | 15 | 262.880 | 2.74e-47 | 154.917 | 2.54e-25 |

Matrices: OLD C_total + C_resp + C_PL5D + V_g + 100 f f^T (free normalization) / C_e^infl C_total + C_resp + C_PL5D + DeltaC_e + V_g + 100 f f^T (free normalization); OLD C_total + C_resp + C_PL5D + V_g / C_e^infl C_total + C_resp + C_PL5D + DeltaC_e + V_g

## Stage G, E with/g

| prediction | kind | ndf | chi2 OLD | p OLD | chi2 C_e^infl | p C_e^infl |
|---|---|---:|---:|---:|---:|---:|
| genie_cv | total | 16 | 100.258 | 3.1e-14 | 55.935 | 2.49e-06 |
| genie_cv | shape_only | 15 | 95.592 | 8.88e-14 | 51.288 | 7.4e-06 |
| genie_mec | total | 16 | 229.293 | 8.91e-40 | 136.675 | 3.22e-21 |
| genie_mec | shape_only | 15 | 229.245 | 2.28e-40 | 136.675 | 1.04e-21 |
| nuwro | total | 16 | 121.691 | 2.6e-18 | 89.730 | 2.81e-12 |
| nuwro | shape_only | 15 | 101.660 | 6.32e-15 | 74.385 | 7.31e-10 |
| gibuu | total | 8 | 47.856 | 1.05e-07 | 42.088 | 1.3e-06 |
| gibuu | shape_only | 7 | 21.556 | 0.00303 | 18.322 | 0.0106 |
| mnvtune_v1 | total | 16 | 262.893 | 1.16e-46 | 155.421 | 6.64e-25 |
| mnvtune_v1 | shape_only | 15 | 262.880 | 2.74e-47 | 154.917 | 2.54e-25 |

Matrices: OLD C_total + C_resp + C_PL5D + V_g + 100 f f^T (free normalization) / C_e^infl C_total + C_resp + C_PL5D + DeltaC_e + V_g + 100 f f^T (free normalization); OLD C_total + C_resp + C_PL5D + V_g / C_e^infl C_total + C_resp + C_PL5D + DeltaC_e + V_g

## Stage G, S nopl/g

| prediction | kind | ndf | chi2 OLD | p OLD | chi2 C_e^infl | p C_e^infl |
|---|---|---:|---:|---:|---:|---:|
| genie_cv | total | 16 | 105.322 | 3.45e-15 | 57.675 | 1.28e-06 |
| genie_cv | shape_only | 15 | 104.565 | 1.77e-15 | 55.602 | 1.41e-06 |
| genie_mec | total | 16 | 272.414 | 1.28e-48 | 159.562 | 1e-25 |
| genie_mec | shape_only | 15 | 260.360 | 9.08e-47 | 154.384 | 3.24e-25 |
| nuwro | total | 16 | 188.043 | 2.04e-31 | 122.377 | 1.92e-18 |
| nuwro | shape_only | 15 | 188.018 | 5.71e-32 | 122.121 | 7.33e-19 |
| gibuu | total | 8 | 59.916 | 4.84e-10 | 50.960 | 2.67e-08 |
| gibuu | shape_only | 7 | 27.621 | 0.000258 | 23.267 | 0.00153 |
| mnvtune_v1 | total | 16 | 326.219 | 9.25e-60 | 187.471 | 2.66e-31 |
| mnvtune_v1 | shape_only | 15 | 311.507 | 2.26e-57 | 183.133 | 5.55e-31 |

Matrices: OLD C_total + C_resp + V_g + 100 f f^T (free normalization) / C_e^infl C_total + C_resp + DeltaC_e + V_g + 100 f f^T (free normalization); OLD C_total + C_resp + V_g / C_e^infl C_total + C_resp + DeltaC_e + V_g

## Stage G, E nopl/g

| prediction | kind | ndf | chi2 OLD | p OLD | chi2 C_e^infl | p C_e^infl |
|---|---|---:|---:|---:|---:|---:|
| genie_cv | total | 16 | 105.322 | 3.45e-15 | 57.675 | 1.28e-06 |
| genie_cv | shape_only | 15 | 104.565 | 1.77e-15 | 55.602 | 1.41e-06 |
| genie_mec | total | 16 | 272.414 | 1.28e-48 | 159.562 | 1e-25 |
| genie_mec | shape_only | 15 | 260.360 | 9.08e-47 | 154.384 | 3.24e-25 |
| nuwro | total | 16 | 180.782 | 5.87e-30 | 118.905 | 8.92e-18 |
| nuwro | shape_only | 15 | 180.621 | 1.78e-30 | 117.813 | 5.02e-18 |
| gibuu | total | 8 | 62.730 | 1.35e-10 | 53.376 | 9.12e-09 |
| gibuu | shape_only | 7 | 24.273 | 0.00102 | 20.245 | 0.00506 |
| mnvtune_v1 | total | 16 | 326.219 | 9.25e-60 | 187.471 | 2.66e-31 |
| mnvtune_v1 | shape_only | 15 | 311.507 | 2.26e-57 | 183.133 | 5.55e-31 |

Matrices: OLD C_total + C_resp + V_g + 100 f f^T (free normalization) / C_e^infl C_total + C_resp + DeltaC_e + V_g + 100 f f^T (free normalization); OLD C_total + C_resp + V_g / C_e^infl C_total + C_resp + DeltaC_e + V_g

Every other number is in the readouts themselves (`fd/with-vf/readout/`); no number is paired here by its position alone.


NOT CITABLE FOR: a validated size for C_e^infl; the size of the effect of the pion mass, or of the completeness fix, on the band factors; a coverage or calibration statement: the factors were measured on pseudo-experiments at two generator tunes (G18 and AR23), so a coverage test at those tunes that includes this block is partly circular. Readings go to the director first.
