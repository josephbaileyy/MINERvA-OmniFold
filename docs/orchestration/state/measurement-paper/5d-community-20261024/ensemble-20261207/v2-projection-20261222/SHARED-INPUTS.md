# The shared made-up inputs for the two projection programs

One file, `shared-inputs.npz`, holds plain arrays. Every number in it is made up from fixed seeds, and no version-2 file was read.
Two programs, written separately from DECLARATION V2-PROJ rev 2, each compute the declared quantities from it. ens-build's is the
program that will be used, and limitation-resolver's checks it.

- **sha256 of the file:** `4cfad6f1706219fad5ed63771f772ba9f237582d2e12edbf8b1ec89a0ed157dd` (104 arrays)
- **Order of work:** each side writes down its outputs before it sees the other's.

## The grid

A member is a density on the union grid, with shape (17, 16, 7, 7, 6) and axes pT, p-parallel, E_avail, q3, W. The unit is
cm^2 per nucleon per unit of each axis (GeV/c, GeV/c, GeV, GeV/c, GeV). A bin integral is the density times the cell's
five-dimensional volume. Flattened arrays are in C order: the last axis runs fastest.

| array | shape | what |
|---|---|---|
| `union_edges_0` … `_4` | 18, 17, 8, 8, 7 | the edges of the five axes, in the order above |
| `published_pt` | 15 | MINERvA's pT edges. The p-parallel edges are `union_edges_1` |
| `first_reported_pz` | 14 | for each of MINERvA's pT bins, the first p-parallel bin that it reports. The later ones are all reported: 205 bins |
| `cell16_of_union` | 79968 | the reporting cell (0 to 15) of each union cell, -1 where it has none |

The fine grid has our own 14 pT bins: 0, 0.07, 0.15, 0.25, 0.33, 0.4, 0.47, 0.55, 0.7, 0.85, 1, 1.25, 1.5, 2.5, 4.5 GeV/c. Its other axes are
the union grid's. A muon bin has the number 16 × (pT bin) + (p-parallel bin) on MINERvA's edges, from 0 to 223.

## The members

"grid" stands for (17, 16, 7, 7, 6).

| array | shape | what |
|---|---|---|
| `central` | grid | the central member |
| `stat` | 24, grid | statistical replicas |
| `seed` | 4, 20, grid | four seeds, 20 replicas each |
| `universe/<band>` | N, grid | the weight-only universes, 38 bands. `Flux` has 100, `2p2h` 3, the others 2 |
| `flux_weights` | 100 | the constrained weight of each `Flux` universe |
| `lateral/<band>` | 2, grid | the two endpoints of the five lateral bands |
| `minos_scale` | 2, 14 | the factor for each endpoint of `Muon_Energy_MINOS`, per fine pT bin. It multiplies the endpoint before the difference |
| `normalization` | scalar | the fractional normalization uncertainty |
| `cresp/<species>_m1`, `_p1` | grid | the two endpoints of the four C_resp species (proton, meson, em, other) |
| `model/tune_v1`, `genie_mec`, `nuwro`, `gibuu` | grid | the four data-prior unfolds for C_model. `tune_v1` is the reference |
| `period/PA`, `PB`, `PC` | grid | the run periods' unfolds, X |
| `period_truth/PA`, `PB`, `PC` | grid | the run periods' own simulated truths, T |
| `exposure_share/PA`, `PB`, `PC` | scalar | the exposure shares, e |
| `C_e`, `C_e_infl` | 16, 16 | the sixteen-cell covariance before and after the inflation, in (cm^2 per nucleon)^2 |

## The per-event route

| array | shape | what |
|---|---|---|
| `event_xyz` | 74094, 5 | true pT, p-parallel, E_avail, q3, W of each event (float32). -9999 for an event with no true q3 or W |
| `event_w` | 74094 | the central member's unfolded weight |
| `event_prior` | 74094 | the prior weight |
| `event_fine_index` | 74094 | the event's fine cell, -1 where it has none |
| `flux` | 14 | the flux of each fine pT bin, per m^2. 1 m^2 is 10^4 cm^2 |
| `n_nucleons`, `data_pot` | scalars | nucleons and exposure |

One bin has no event, and one has only events of zero weight.

## Version 1's per-event form, with a completeness

`old/pt`, `old/pz`, `old/w`, `old/fine_index` (40000 each), `old/flux` (14, per m^2), `old/completeness` and `old/usable` (14, 16, 7, 7, 6).
Nucleons and exposure are the ones above. Only events in usable fine cells enter, each divided by its fine cell's completeness.

## A universe that must be refused

`refused/union_xsec` (grid) and `refused/xsec_flat` (65856, the fine-grid density in C order). The union histogram was made as if the completeness
were 1, so it does not re-sum to the fine one.

## The comparisons

| array | shape | what |
|---|---|---|
| `pub/m`, `pub/V` | 224; 224, 224 | made-up published bin integrals on the muon bins, and their covariance. Unreported bins are 0 |
| `pub/other_2d` | 224 | a made-up separate two-dimensional result, as bin integrals |
| `shape/f`, `shape/V_rest`, `shape/X_stat` | 60; 60, 60; 2000, 60 | our side of a shape test: values, every block except the statistical one, and the replicas. The statistical block is their sample covariance |
| `shape/m`, `shape/V_m` | 60; 60, 60 | the published side of it |

## The outputs to write down

One npz with these arrays. `<B>` is each of M205, P-pT, P-pz, TOT, P-Eav, P-q3, P-W, J-Eav-q3, J-Eav-W, LR. Only filled bins enter, in increasing
order of the bin number (`<B>/cells`). For a two-axis binning the number is (first axis) × (bins of the second) + (second axis).

| array | what |
|---|---|
| `<B>/cells`, `<B>/empty` | the filled bins; the reported bins with no event |
| `<B>/f`, `<B>/g`, `<B>/V` | f_B, g_B and V_B, as bin integrals |
| `<B>/sigma/<block>` | the uncertainty from one block at f_B: stat, seed, flux, interaction, detector, lateral, normalization, C_model, C_resp, C_PL5D, inflation. `detector` is the three GEANT bands and `MinosEfficiency`; `interaction` is every other band but `Flux` |
| `<B>/added_share` | M205, P-pT, P-pz, TOT only: the share of f_B from events with no true q3 or W |
| `<B>/prior` | every binning but LR. For the muon binnings, all events. For the five hadronic ones, all 224 muon bins, without the events that have no true q3 or W |
| `<B>/neighbour_pairs`, `/neighbour_correlation`, `/neighbour_median` | P-Eav, P-q3, P-W, J-Eav-q3, J-Eav-W only: every two filled bins that share an edge (n, 2: bin numbers, the smaller first, sorted), their correlation in V_B, and the median |
| `left_out_share` | the share of all muon-bin events that the other binnings leave out |
| `f16`, `C16_total` | the sixteen cells: values and total covariance |
| `old/values`, `old/left_out_share` | on the 205 bins: the cross section per (GeV/c)^2, and the share of weight in events with no fine cell |
| `stat/distance_per_bin` | M205 against `pub/m`: d^T C^-1 d over the number of bins |
| `stat/shape_chi2_M205` | the shape-only chi2 there, with the published covariance |
| `stat/ratio_mean_pull` | ratio of integrals; share of bins within 10 %; mean and spread (ddof 1) of the differences in published sigma |
| `stat/agreement` | section 6 against `pub/other_2d`: integral difference (ours / other - 1), bins over 1 sigma, bins over 2 sigma |
| `stat/closer_of_30` | the count over P-pT and P-pz, against sums of `pub/m` over the filled M205 bins |
| `stat/low_eavail` | the share with E_avail below 0.8 GeV, and its uncertainty |
| `stat/quadrants` | (4, 3): for pT below 0.7 with p-parallel below 4.5, then above; then pT above 0.7, the same. Each row: ours / published - 1, our sigma over the published value, the published sigma over it |
| `shape/chi2_primary`, `shape/chi2_plain` | the shape chi2 with the published covariance, and with ours |
| `shape/eigenvalue_ratios` | smallest over largest eigenvalue in correlation form: published, ours |
| `drawn/rho` | rho for all 2,000 replicas and for 1,000 |
| `drawn/chi2_calibrated` | the calibrated chi2 |
| `drawn/half_over_all` | the calibrated chi2 from the first and from the second 1,000 replicas, over the one from all |

Also write down that `refused/` was refused, and by which check.

## The limits, fixed before any comparison (2026-12-22)

- **Values:** |a - b| at most 1e-12 × max(|a|, |b|), or at most 1e-14 × the largest absolute value in the array.
- **Covariances:** at most 1e-12 × sqrt(V_ii V_jj) of the total. A block's uncertainty is held to 1e-12 of the bin's total one.
- **Correlations between neighbours:** 1e-12 absolute.
- **`drawn/`:** 1e-10 relative, which is the declaration's own limit for a repeat on another machine.
- **Bin lists and counts:** exact.
- A difference over a limit is settled from the declaration's text. The limits are not loosened afterwards.
