# Four regional shares at 139.57 MeV: the method (PRELIMINARY)

Fixed by director-note and the director on 2026-12-23, before anyone computed a share.

**Input:** `../projection/projection/projection.npz` (sha256 70266061cb7c7eb26819b1ad74d95706da730f9aae2cd7903302869a6161c481) and `projection.json`
beside it (e673fd9452ec5f0829c31b62066d28be48eae9e5628266ca810ebaf0617344f2). For a view `X`, the npz holds `X/g` (our result, integrated over each bin),
`X/prior` (MINERvA Tune v1), `X/V` (the reported covariance of our result) and `X/cells`. The JSON gives each bin's label in the same order,
`eavail<i>/q3<j>` or `eavail<i>/W<j>`, counted from 0.

**Bin edges:** E_avail 0, 0.1, 0.2, 0.4, 0.8, 1.5, 3, 100 GeV; q3 0, 0.2, 0.4, 0.6, 0.8, 1.2, 2, 100 GeV/c; W 0, 1.1, 1.4, 1.8, 2.2, 3, 100 GeV.

| Region | View | E_avail (GeV) | Other variable |
|---|---|---|---|
| a | J-Eav-q3 | 0 to 0.4 | q3 0.4 to 1.2 GeV/c |
| a1 | J-Eav-q3 | 0 to 0.4 | q3 0.4 to 0.6 GeV/c |
| a2 | J-Eav-q3 | 0 to 0.4 | q3 0.6 to 1.2 GeV/c |
| b | J-Eav-W | 1.5 to 100 | W 1.8 to 100 GeV |

- **Share:** the sum of the region's bins over the sum of all bins of the same view, for our result and for Tune v1.
- **Uncertainty:** `V` propagated to our share to first order. The total in the denominator varies too. Tune v1 has no uncertainty here: its
  finite-simulation error is left out.
- **z:** our share minus Tune v1's, over that uncertainty. The reporting threshold is |z| = 2. It is not a calibrated significance.
- **Also:** the total cross section over Tune v1's, from view `TOT`: `f` over `prior`, with the uncertainty from `V`.
- **All four regions are reported,** whatever they are.
- **Against version 1:** its uncertainty left out the inflation, and this one includes it. The two versions' z values must not be compared.
