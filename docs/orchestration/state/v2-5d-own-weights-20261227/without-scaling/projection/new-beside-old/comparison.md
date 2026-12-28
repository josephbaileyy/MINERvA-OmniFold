# Version 2's covariance, new beside old: PRELIMINARY

a description, not a test: no limit, no verdict (RULES.md, section 5)

| cell | C_rep | C_e | largest change of a block, with its share of the new variance |
|---|---|---|---|
| R00 | 1.0003 | 1.0003 | C_band_Rvp2pi: 30.2008, 0.0007 |
| R01 | 0.9976 | 0.9969 | C_band_LowQ2: 7.5820, 0.0005 |
| R02 | 1.0022 | 1.0067 | C_band_LowQ2: 6.2846, 0.0017 |
| R03 | 0.9965 | 0.9930 | C_band_FrAbs_N: 48.9713, 0.0001 |
| R04 | 0.9953 | 0.9934 | C_band_FrElas_pi: 13.5092, 0.0001 |
| R05 | 1.0111 | 1.0231 | C_band_FrCEx_pi: 29.9075, 0.0007 |
| R06 | 0.9922 | 0.9859 | C_band_FrCEx_pi: 35.4649, 0.0028 |
| R07 | 1.0063 | 1.0092 | C_band_MaCCQE: 6.2273, 0.0002 |
| R08 | 1.0059 | 1.0103 | C_band_AGKYxF1pi: 3.8020, 0.0078 |
| R09 | 0.9972 | 0.9944 | C_band_FrCEx_N: 20.4363, 0.0001 |
| R10 | 1.0011 | 1.0016 | C_band_LowQ2: 3.1026, 0.0010 |
| R11 | 0.9970 | 0.9905 | C_band_RDecBR1gamma: 3.6145, 0.0000 |
| R12 | 0.9973 | 0.9967 | C_band_CV2uBY: 4.1928, 0.0016 |
| R13 | 1.0010 | 1.0018 | C_band_AGKYxF1pi: 8.2507, 0.0001 |
| R14 | 1.0010 | 1.0014 | C_band_FrCEx_N: 10.0262, 0.0001 |
| R15 | 0.9989 | 0.9981 | C_band_FrPiProd_pi: 111.2121, 0.0000 |

Largest change in the correlation matrix of C_rep: 0.0377, R10 with R05 (0.1605 before, 0.1981 now).

| eigenmode of C_e | eigenvalue, new / old | band | old band with most of it | share there |
|---|---|---|---|---|
| 1 | 0.9960 | 1 | 1 | 1.0000 |
| 2 | 0.9969 | 1 | 1 | 1.0000 |
| 3 | 1.0000 | 1 | 1 | 0.9912 |
| 4 | 1.0941 | 1 | 1 | 0.9909 |
| 5 | 0.9419 | 2 | 2 | 0.9858 |
| 6 | 0.9620 | 2 | 2 | 0.9889 |
| 7 | 0.8465 | 2 | 2 | 0.9703 |
| 8 | 0.9895 | 2 | 2 | 0.9509 |
| 9 | 1.0226 | 3 | 3 | 0.9578 |
| 10 | 1.0833 | 3 | 3 | 0.9656 |
| 11 | 0.9247 | 3 | 3 | 0.9937 |
| 12 | 1.0392 | 3 | 3 | 0.9952 |
| 13 | 0.9951 | 3 | 3 | 0.9980 |
| 14 | 1.3095 | 3 | 3 | 0.9988 |
| 15 | 1.1834 | 3 | 3 | 0.9994 |
| 16 | 1.1183 | 3 | 3 | 0.9993 |

| binning | smallest | median | largest | the same with the old assumption for the events without a true q3 or W |
|---|---|---|---|---|
| J-Eav-W | 0.9961 | 1.0002 | 1.0602 | – |
| J-Eav-q3 | 0.9809 | 0.9996 | 1.0192 | – |
| LR | 1.0013 | 1.0024 | 1.0035 | – |
| M205 | 0.9663 | 1.0006 | 1.0553 | 0.9765, 1.0004, 1.0445 |
| P-Eav | 0.9917 | 0.9998 | 1.0046 | – |
| P-W | 0.9982 | 1.0018 | 1.0081 | – |
| P-pT | 0.9878 | 0.9995 | 1.0130 | 0.9878, 0.9995, 1.0141 |
| P-pz | 0.9965 | 1.0001 | 1.0344 | 0.9965, 1.0001, 1.0345 |
| P-q3 | 0.9919 | 0.9990 | 1.0127 | – |
| TOT | 0.9995 | 0.9995 | 0.9995 | 0.9995, 0.9995, 0.9995 |

All ratios are uncertainties, new / old. Every block of every cell is in comparison.json.
