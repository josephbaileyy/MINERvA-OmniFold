# The three covariance files of the set without the scaling: PRELIMINARY

They exist already, because the chain writes them before it adds the scaling. All are 16 x 16, in (cm^2/nucleon)^2, with rows and columns R00 to R15. Paths are from the folder above this one.

| Matrix | File | sha256 |
|---|---|---|
| reported covariance without the scaling, C_e + C_model + C_resp + C_PL,5D | `fd/with-cpl/deposit-candidate/covariance.csv` | `d4e25a6a8c6506ff5d84af8fdd0a4998d8416cb9b74c825429cb3a9a37d37f70` |
| the same without the run-period block | `fd/deposit-candidate/covariance.csv` | `5b464aa628a0b9813ca3506a302556eb92749c6e1de8b8c94bda4b7a2bf47a07` |
| the run-period block alone, the same as in the set with the scaling | `fd/with-vf/deposit-candidate/covariance-C_PL5D.csv` | `82fc21a1e81d4031363e60c416f44a224b7efd96720be49ee1d48f527f518aad` |

The first is the sum of the other two to 2e-16 of each entry. The files of the set with the scaling are described in `fd/with-vf/deposit-candidate/SUPPLEMENT-COVARIANCES.md`.
