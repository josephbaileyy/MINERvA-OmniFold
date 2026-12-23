# What MINERvA's 2019 flux would change in version 2's generator comparison: PRELIMINARY (2026-12-23)

**PRELIMINARY. Descriptive: calculated after the comparison was seen.** No generator file, covariance or result of version 2 was changed.

## The flux

- **Ours is MINERvA's current one.** MINERvA's current table (`MINERvA:fluxTableME` in the note) agrees with our flux within 0.5 % in every energy bin above 15 GeV,
  within 0.8 % in every bin, and to 0.014 % in the integral over 0–100 GeV.
- **The 2019 flux (arXiv 1906.00111) is higher at high energy;** its integral is 0.4 % above ours. Its own published table was used.

| neutrino energy (GeV) | 15–20 | 20–25 | 25–30 | 30–35 | 35–40 | 40–50 | 50–60 |
|---|---:|---:|---:|---:|---:|---:|---:|
| 2019 flux / ours | 1.021 | 1.042 | 1.064 | 1.068 | 1.128 | 1.210 | 1.152 |
| ours lower by | 2.0 % | 4.0 % | 6.0 % | 6.4 % | 11.3 % | 17.4 % | 13.2 % |

- With the 2019 flux, our MINERvA Tune v1 agrees with MINERvA's published one within 0.2 % in every p∥ bin up to 20 GeV/c, within 0.3 % at 20–40 and within 2.5 % at 40–60.
  With ours it is 9.7 % and 13.2 % lower at 20–40 and 40–60. This suggests that the 2021 paper used the 2019 flux; no file of the data release says so.

## The sixteen regions

A flux-averaged cross section is divided by the integral of its own flux, so the 2019 flux, whose integral is 1.0041 times ours, enters in two ways:
- **all:** the predictions, our result and its covariance all use the 2019 flux. Our result then falls by 0.4 %; its shape was not redone.
- **predictions only:** our result stays as it is.

| prediction | χ² / 16, our flux | 2019 flux, all | 2019 flux, predictions only | shape-only χ² / 15, our flux | 2019 flux, all | 2019 flux, predictions only |
|---|---:|---:|---:|---:|---:|---:|
| GENIE | 62.30 | 59.52 | 59.42 | 57.60 | 55.51 | 55.07 |
| NuWro, run directly on hydrocarbon | 88.26 | 79.27 | 79.32 | 73.05 | 65.32 | 64.82 |
| NuWro on carbon | 83.52 | 74.44 | 74.43 | 72.64 | 64.68 | 64.19 |
| GENIE + 2p2h | 139.61 | 134.59 | 133.56 | 139.60 | 134.58 | 133.56 |
| MINERvA Tune v1 (the unfolding's starting model) | 158.64 | 152.95 | 151.81 | 157.96 | 152.54 | 151.29 |

The order by χ² is the same in every column, with NuWro on hydrocarbon or on carbon.

R14 (pT > 0.7 GeV/c, p∥ > 4.5 GeV/c, q3 > 2 GeV/c, W > 1.8 GeV) changes most:

| | R14 rises by | in units of our uncertainty | largest change in any other region (R13) |
|---|---:|---:|---:|
| relative to our result (all) | 3.3–3.4 % | 0.44–0.48 | 0.12 |
| the predictions alone | 2.8–3.0 % | 0.39–0.42 | 0.08 |

## p∥ 20–60 GeV/c, divided by MINERvA's published result

| p∥ (GeV/c) | MINERvA Tune v1, MINERvA's own | summed five-observable | separate 2D | binned IBU |
|---|---:|---:|---:|---:|
| 20–40 | 0.930 | 1.112 | 1.061 | 1.022 |
| 40–60 | 0.731 | 0.936 | 0.935 | 1.130 |

## How it was made

    OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_CORETYPE=Zen python3 -B flux_tail.py REPO OUT.json

`flux_tail.py` reads committed inputs with `git show` and everything else by pinned sha256. It stops unless it reproduces the deposited χ² (GENIE, GENIE + 2p2h, NuWro on carbon, Tune v1)
and `fd/with-vf/p2/gnat.vf.json`'s χ² (NuWro on hydrocarbon) to 1e-9, and the recorded ratio of flux integrals, 0.9959. `result.json.txt` lists every input's sha256.
`flux_phi_t.json` is our flux per energy bin.

**Method.** Each prediction is multiplied, per (pT, p∥) bin, by the average of the flux ratio over the neutrino energies of our Tune v1 events in that bin
(`docs/orchestration/state/ibu-chi2-20261123/wstest/wsplit_a1.npz`), and divided by the ratio of the flux integrals, 1.0041. Those events come in fourteen energy bins;
inside each one the flux ratio is averaged with the weight flux × energy, because the cross section grows roughly with energy.

## Limits

- Within a (pT, p∥) bin, the factor doesn't follow how neutrino energy varies with the hadronic observables.
- Above 100 GeV the factor of the highest energy bin, 80–100 GeV, is used.
- Our result was not unfolded again with the 2019 flux; in "all" only its normalization changes.
- `docs/orchestration/state/ibu-chi2-20261123/flux/README.md` found the high-energy difference first, with coarser flux bins.
