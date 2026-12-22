# The output files of the projection readout

Every value is a bin integral in **cm^2 per nucleon**, not divided by bin widths, unless a line says otherwise. Every JSON file has a
`schema`. Those with version-2 results also have a `status`: `PRELIMINARY` in a real run, and `MADE-UP NUMBERS` in the example. `replay.json`,
`empty.json` and the binning files have none, because they hold no version-2 result.

## The binnings

| name | axes | bins | order |
|---|---|---|---|
| `M205` | pT, p-parallel | the 205 that MINERvA reports, numbered 16 × (pT bin) + (p-parallel bin) | increasing number |
| `P-pT` | pT | 14, summed over the reported M205 bins | |
| `P-pz` | p-parallel | 16, the same | |
| `TOT` | | 1, the sum of M205 | |
| `P-Eav`, `P-q3`, `P-W` | one hadronic axis | 7, 7, 6 | |
| `J-Eav-q3`, `J-Eav-W` | two hadronic axes | 49, 42 | 7 × (E_avail bin) + (q3 bin); 6 × (E_avail bin) + (W bin) |
| `LR` | E_avail 0 to 0.4 GeV, p-parallel below 20 GeV/c | 2: q3 from 0.4 to 0.6, and from 0.6 to 1.2 GeV/c | |

- **pT edges** (GeV/c, MINERvA's): 0, 0.075, 0.15, 0.25, 0.325, 0.4, 0.475, 0.55, 0.7, 0.85, 1, 1.25, 1.5, 2.5, 4.5
- **p-parallel** (GeV/c): 1.5, 2, 2.5, 3, 3.5, 4, 4.5, 5, 6, 7, 8, 9, 10, 15, 20, 40, 60
- **E_avail** (GeV): 0, 0.1, 0.2, 0.4, 0.8, 1.5, 3, 100
- **q3** (GeV/c): 0, 0.2, 0.4, 0.6, 0.8, 1.2, 2, 100
- **W** (GeV): 0, 1.1, 1.4, 1.8, 2.2, 3, 100

**Blank bins.** Arrays hold the filled bins only, and `cells` gives each one's number. A bin that isn't in `cells` is drawn blank.
`empty_bins` lists the bins with no simulated event, and `blank_bins_g_zero` lists those with events but no content.

## `projection/` (from `v2_projection.py measure`)

**`projection.json`**: `definition`, `n_stat` (the number of statistical replicas), `unit`, `added_events` (a count), `left_out_share_other_binnings` (the share of events with no true
q3 or W, which the hadronic binnings leave out; both sums are over events, not from the union histogram), `notes`, `members`, `inputs_file_sha256`, `code_sha256` and `views`. `views.<binning>` has:

| key | what |
|---|---|
| `cells`, `labels` | bin numbers, and names such as `pt0/pz3` (bin indices from 0) |
| `f_B` | the values |
| `sigma` | the total uncertainty of each bin |
| `sigma_by_block` | one list per block: `stat`, `seed`, `flux`, `interaction`, `detector`, `lateral`, `normalization`, `C_model`, `C_resp`, `C_PL5D`, `inflation`. Their squares add up to `sigma` squared |
| `sigma_of_each_block` | the same for every block by itself, under the assembler's own names, such as `C_stat` or `C_band_Flux`. The groups above are sums of these squares |
| `correlation` | the total correlation matrix, n × n |
| `empty_bins`, `blank_bins_g_zero` | the blank bins |
| `g_B`, `added_share` | muon binnings only (`M205`, `P-pT`, `P-pz`, `TOT`): the value without the events that have no true q3 or W, and the share those events carry |
| `prior_tune_v1` | every binning but `LR`: the Tune v1 prior, from the same events as `f_B`. The hadronic binnings leave out those with no true q3 or W and cover all 224 muon bins |
| `ratio_to_prior`, `ratio_to_prior_sigma` | the same binnings: `f_B` and `sigma` over the prior. The uncertainty is ours alone. No chi2 and no significance goes with it |
| `neighbours` | hadronic binnings only (`P-Eav`, `P-q3`, `P-W`, `J-Eav-q3`, `J-Eav-W`): `pairs` (the numbers of every two filled bins that share an edge), `correlation` (one value per pair, from the total covariance) and `median` |

**`projection.npz`**: float64 arrays `<binning>/f`, `/V` (the total covariance, in (cm^2 per nucleon)^2), `/cells` and `/g`, and `/prior` for
every binning but `LR`. Also `M205/V_stat`, `M205/X_stat` (one row per replica), and `f16` and `C16_total` for the sixteen reporting cells.

**`controls.json`**: `pass`, `failed` (a list), `controls` (one entry per control, each with `pass`), `replay_sha256`, and `outputs_sha256` of the
two files above. When control 2 to 5, 7 or the seed check fails, this is the only file. Control 1 and control 2's check of the period
truths stop the program before it writes anything. Control 6 is the replay's own step: `replay.json`, with `pass` false when it fails. A difference that isn't finite is written as `"infinite"` or `"not a number"`, and fails its control.

## `comparison/` (from `v2_projection_compare.py`)

**`agreement.json`**, section 6, against the separate two-dimensional result:
- `integral_difference` (ours / other - 1), `n_over_1_sigma`, `n_over_2_sigma`, `bins_over_1_sigma` and `bins_over_2_sigma` (**positions in `cells`**, from 0)
- `holds` (`a`, `b`, `c`: true or false), `agree`, `difference_over_sigma` (per bin)

**`comparison.json`**, section 5. A "ratio" is ours over the published result:
- `with_minerva_M205`: `integral_ratio`, `ratio` (per bin), `share_within_10_percent`, `difference_over_minerva_sigma` (`mean`, `spread`, `each`),
  `distance_per_bin` (`value`, `bins`)
- `with_minerva_1D`: for `P-pT` and `P-pz`, `cells`, `ratio`, `sigma` (ours over the published value), `closer_to_minerva_than_to_the_prior`, `bins`;
  and `closer_of_30`
- `with_low_recoil`: `cells`, `ratio`, `sigma_ours` and `sigma_minerva` (both over the published value)
- `shape_only`: `bins`, `ndf`, `dropped_bin` (a position in `cells`), `primary` (MINERvA's covariance: `chi2`, `eigenvalue_ratio`),
  `secondary` (our covariance) and `correlation_scan_eligible`. **`secondary.printed` says whether our covariance met both conditions.** If true, it has
  `chi2_plain`, `chi2_calibrated`, `rho_all`, `rho_half` and `change_with_half_the_replicas`. If false, it has `text` ("not evaluated: …") and no chi2
- `share_of_E_avail_below_0.8`: `share`, `sigma`
- `muon_quadrants`: four entries, each with `difference` (ours / published - 1), `sigma_ours`, `sigma_minerva` (both over the published value)

**`four-results.json`**, section 6a, as ratios to MINERvA's result per M205 bin: `cells`, `projection`, `projection_sigma`, `separate_2d`, `ibu_2d`,
`minerva_sigma` and `ibu_iterations` (10).

## The figure (from `v2_projection_figure.py`)

`muon_four_way_ratio.pdf`, the same as a PNG, and `caption.txt`. In the note it is `figures/muon_four_way_ratio.pdf`.
A bin with fewer than 100 simulated events is hatched. `run-139/bin-counts.json` says which: one, pT 2.5 to 4.5 and p∥ 6 to 7 GeV/c.

## The example

Every file above except the figure, made from made-up members. Its numbers mean nothing: their scale differs from the real cross section's by
large factors, so the ratios to MINERvA are far from 1. It has 24 replicas instead of 2,000, too few for `shape_only.secondary`; `shape_only-when-both-are-printed.json` shows that entry filled.
`example/` leaves two muon bins blank on purpose, and `example-full/` has all 205.
