# The Supplemental Material's three covariance files

**Status: PRELIMINARY; candidate, not deposited: nothing is uploaded and no DOI is minted until Joseph releases it.**

All three are the 5D result's 16 x 16 covariance on the reporting cells R00-R15, in (cm^2/nucleon)^2. Rows and columns are in the order
R00, R01, ..., R15, as in `cells.csv`. E_avail is defined with a charged-pion mass of 139.57 MeV.

| file | what it is | sha256 |
|---|---|---|
| `covariance-reported.csv` | **the reported covariance, C_rep = C_e^infl + C_model + C_resp + C_PL,5D** | `511b93d99a79600f25059e6d256bf62922baa9564bcdf8ad5bbb3ea971c9a9e9` |
| `covariance-without-C_PL5D.csv` | the reported covariance without the run-period block, C_rep - C_PL,5D = C_e^infl + C_model + C_resp | `1030876021a245bdbe4cef362c3a6bb6b1941af4b6ad520d1ade8a40f803b69a` |
| `covariance-C_PL5D.csv` | the run-period block alone, C_PL,5D | `82fc21a1e81d4031363e60c416f44a224b7efd96720be49ee1d48f527f518aad` |

- **`covariance-reported.csv` is the reported covariance.** It is byte-identical to this package's `covariance.csv`.
- **C_e^infl** is the fluctuation covariance C_e with its band factors applied, and **C_PL,5D** is the run-period block.
- **reported = without + block** holds to 1e-15 of sqrt(C_ii C_jj). It isn't exact in every bit, because the sums were made in another order.

Each file is a byte copy of a CSV of the data product `fd_data_product_vf.json` (sha256 `c1b18eeffdaa08d9383d93e746319b8ea507a474091148d6b50250d9223038f2`). `supplement-covariances.json` names each source.

Not citable for: coverage; a validated size for C_e^infl; the size of the effect of the pion mass, or of the completeness fix, on the band factors; a coverage or calibration statement: the factors were measured on pseudo-experiments at two generator tunes (G18 and AR23), so a coverage test at those tunes that includes this block is partly circular.

`nd-unfolding/v2_supplement_covariances.py` wrote the three files, `supplement-covariances.json` and this page. Its `check` compares them with the data product again.
