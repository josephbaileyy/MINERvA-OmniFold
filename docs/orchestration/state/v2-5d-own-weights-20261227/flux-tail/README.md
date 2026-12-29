# What MINERvA's 2019 flux would change, with the new covariance: PRELIMINARY (2026-12-27)

**PRELIMINARY. Descriptive: calculated after the comparison was seen.** No generator file, covariance or result was changed. What the columns mean, the method and its limits are in
`docs/orchestration/state/v2-5d-20261222/flux-tail-20261223/README.md`. The part about the flux itself and the p∥ table there don't use our covariance, and are unchanged.

## With the scaling: the main result

| prediction | χ² / 16, our flux | 2019 flux, all | 2019 flux, predictions only | shape-only χ² / 15, our flux | 2019 flux, all | 2019 flux, predictions only |
|---|---:|---:|---:|---:|---:|---:|
| GENIE | 55.93 | 53.17 | 53.10 | 51.29 | 49.30 | 48.91 |
| NuWro, run directly on hydrocarbon | 95.51 | 85.12 | 85.17 | 78.86 | 70.03 | 69.51 |
| NuWro on carbon | 89.49 | 79.19 | 79.19 | 77.32 | 68.44 | 67.93 |
| GENIE + 2p2h | 136.68 | 132.48 | 131.44 | 136.67 | 132.44 | 131.43 |
| MINERvA Tune v1 (the unfolding's starting model) | 155.42 | 151.07 | 149.92 | 154.92 | 150.85 | 149.61 |

## Without the scaling

| prediction | χ² / 16, our flux | 2019 flux, all | 2019 flux, predictions only | shape-only χ² / 15, our flux | 2019 flux, all | 2019 flux, predictions only |
|---|---:|---:|---:|---:|---:|---:|
| GENIE | 100.26 | 97.72 | 97.38 | 95.59 | 93.82 | 93.14 |
| NuWro, run directly on hydrocarbon | 131.07 | 117.65 | 117.67 | 108.57 | 97.10 | 96.41 |
| NuWro on carbon | 122.19 | 109.12 | 109.06 | 105.53 | 94.21 | 93.53 |
| GENIE + 2p2h | 229.29 | 225.91 | 224.23 | 229.25 | 225.75 | 224.14 |
| MINERvA Tune v1 (the unfolding's starting model) | 262.89 | 262.73 | 260.55 | 262.88 | 262.70 | 260.55 |

In both sets the order by χ² is the same in every column, with NuWro on hydrocarbon or on carbon. It is also the order with the earlier covariance.

## The region that changes most, R14

| Uncertainties | | R14 rises by | in units of our uncertainty | largest change in any other region |
|---|---|---:|---:|---:|
| with the scaling | relative to our result (all) | 3.3–3.4 % | 0.44–0.48 | 0.12 |
| with the scaling | the predictions alone | 2.8–3.0 % | 0.39–0.42 | 0.08 |
| without the scaling | relative to our result (all) | 3.3–3.4 % | 0.46–0.49 | 0.12 |
| without the scaling | the predictions alone | 2.8–3.0 % | 0.40–0.43 | 0.09 |
| earlier covariance | relative to our result (all) | 3.3–3.4 % | 0.44–0.48 | 0.12 |
| earlier covariance | the predictions alone | 2.8–3.0 % | 0.39–0.42 | 0.08 |

## How it was made

    OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_CORETYPE=Zen python3 -B flux_tail.py REPO OUT.json FOLDER SHA256 [without-scaling]

- `flux_tail.py` is the program in the December folder, sha256 44d55a27e384bcd66edb42379424b5e103a1f256b86bcabc71cfb7c443e12342 (from #3033).
- With the scaling, SHA256 is 0a11564d748e463c6f76d96ddd65bc6570ec397ee0a7c901ae690747589c52fb, of `fd/with-vf/deposit-candidate/covariance.csv`.
  Without it, d4e25a6a8c6506ff5d84af8fdd0a4998d8416cb9b74c825429cb3a9a37d37f70, of `fd/with-cpl/deposit-candidate/covariance.csv`.
- Both runs ended with 0. Each reproduced the χ² that the chain had written with our flux, to 1e-9, or it would have stopped.
- `result.json.txt` here and in `../without-scaling/flux-tail/` list every input's sha256.
