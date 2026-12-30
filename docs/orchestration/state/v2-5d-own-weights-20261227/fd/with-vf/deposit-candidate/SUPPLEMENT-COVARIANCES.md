# The Supplemental Material's three covariance files

**Status: PRELIMINARY; candidate, not deposited: nothing is uploaded and no DOI is minted until Joseph releases it.**

All three are the 5D result's 16 x 16 covariance on the reporting cells R00-R15, in (cm^2/nucleon)^2. Rows and columns are in the order
R00, R01, ..., R15, as in `cells.csv`. E_avail is defined with a charged-pion mass of 139.57 MeV.

| file | what it is | sha256 |
|---|---|---|
| `covariance-reported.csv` | **the reported covariance, C_rep = C_e^infl + C_model + C_resp + C_PL,5D** | `0a11564d748e463c6f76d96ddd65bc6570ec397ee0a7c901ae690747589c52fb` |
| `covariance-without-C_PL5D.csv` | the reported covariance without the run-period block, C_rep - C_PL,5D = C_e^infl + C_model + C_resp | `286b971ec849b5cb04162d9e6503c419dd56321b551ebc54d22e0bcbc536a0f9` |
| `covariance-C_PL5D.csv` | the run-period block alone, C_PL,5D | `82fc21a1e81d4031363e60c416f44a224b7efd96720be49ee1d48f527f518aad` |

- **`covariance-reported.csv` is the reported covariance.** It is byte-identical to this package's `covariance.csv`.
- **C_e^infl** is the fluctuation covariance C_e with its band factors applied, and **C_PL,5D** is the run-period block.
- **reported = without + block** holds to 1e-15 of sqrt(C_ii C_jj). It isn't exact in every bit, because the sums were made in another order.

Each file is a byte copy of a CSV of the data product `fd_data_product_vf.json` (sha256 `a72401959aec3d5e81586671235e4acb650c6cc29ab48d624895a2cadd4b690e`). `supplement-covariances.json` names each source.

Not citable for: coverage; a validated size for C_e^infl; the size of the effect of the pion mass, or of the completeness fix, on the band factors; a coverage or calibration statement: the factors were measured on pseudo-experiments at two generator tunes (G18 and AR23), so a coverage test at those tunes that includes this block is partly circular.

`nd-unfolding/v2_supplement_covariances.py` wrote the three files, `supplement-covariances.json` and this page. Its `check` compares them with the data product again.
