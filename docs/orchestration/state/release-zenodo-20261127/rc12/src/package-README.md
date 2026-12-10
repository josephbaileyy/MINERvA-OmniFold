# MINERvA-OmniFold reproduction package

The covariances in this release propagate the specified uncertainty sources and do not yet include an unfolding-bias term. In held-out closure tests their joint intervals fall short, and calibrated joint confidence regions and generator-fit significances have not been established. Sections 3.3 and 5.3.3 of the accompanying note give the details.

Result products, generator predictions and replay code for the analysis note *Multidimensional neutrino cross-section measurements with unbinned unfolding of MINERvA public data*
(J. Bailey and B. Nachman). Source code: https://github.com/josephbaileyy/MINERvA-OmniFold
(revision: [fixed release commit]). DOI of this version: https://doi.org/10.5281/zenodo.24409981 (10.5281/zenodo.24409981).

All files start from derived inputs. An event-level rerun needs inputs that are not included:
- the MINERvA open-data AnaTuples (https://doi.org/10.15484/3022562);
- the generator samples;
- the event-loop products, or the inputs to regenerate them.

## Licenses

| files | license |
|---|---|
| the replay code inside `replay/minerva-omnifold-article-release-rc12.tar.gz` (its `code/` directory) | MIT (`licenses/LICENSE-MIT.txt`, also shipped as `code/LICENSE` inside the tarball) |
| everything else: all data files (`.npz`, `.csv`, `.tsv`, `.json`), the tarball's data and expected outputs, and this README, except the published MINERvA values, covariance and MINERvA Tune v1 prediction in `fig_arrays.npz`, which are redistributed under CC BY 4.0 from the ancillary files of arXiv:2106.16210 (Phys. Rev. D 104, 092007, doi:10.1103/PhysRevD.104.092007) | Creative Commons Attribution 4.0 International (CC BY 4.0), https://creativecommons.org/licenses/by/4.0/ |

The MINERvA open-data AnaTuples are CC0. They are identified here by checksum only.

## Contents

| path | what it is |
|---|---|
| `result-products-2d/cells.csv` | The 205 reported cells of the 2D result in (p_T, p_∥). For each: its id (p_T index × 16 + p_∥ index on the 14 × 16 grid), its edges, the refined central value E_R as the density d²σ/(dp_T dp_∥) in cm² per (GeV/c)² per nucleon, and √(V^(2D))_ii |
| `result-products-2d/V_2D.csv` | The reported 205 × 205 covariance V^(2D) |
| `result-products-2d/V_2D_systematic.csv`, `V_2D_statistical.csv`, `V_2D_training_seed.csv`, `V_2D_run_period.csv` | The terms of V^(2D): V^(2D) = V_syst + V_stat + V_seed + V_run (systematic, statistical, training seed, run period) |
| `result-products-2d/V_2D_without_run_period.csv` | V^(2D) without the run-period term V_run, which is the sum of the other three |
| `result-products-2d/V_prior_fractional.csv`, `V_prior_abs.csv` | The prior-shape term V_prior, **not included in V^(2D)** and given beside it: fractional, and absolute (diag(E_R) V_prior diag(E_R)) |
| `result-products-2d/result_2d.npz` | The same arrays, with the cell ids and the p_T and p_∥ edges |
| `result-products-2d-published-edges/cells.csv`, `result_2d_published_edges.npz` | **Central values only:** the refined 2D result E_R on the p_T edges of the published result (MINERvA, Phys. Rev. D 104, 092007), whose p_T edges are 0.075, 0.325 and 0.475 GeV/c where ours are 0.07, 0.33 and 0.47. Same 205 cells and p_∥ edges. These are the values the note compares with the published result. No covariance is given on these edges: the note gives uncertainties only on the grid of `result-products-2d/`, and a comparison uses the published covariance |
| `result-products-3d-projections/dsigma_dpT.csv`, `dsigma_dppar.csv`, `dsigma_dEavail.csv`, `projections_3d.npz` | **Central values only:** the refined 3D result's one-dimensional projections, dσ/dp_T and dσ/dp_∥ (cm² per GeV/c per nucleon) and dσ/dE_avail (cm² per GeV per nucleon), with their bin edges. These are the values the note plots for the 3D result: dσ/dE_avail in its mode-decomposition figure, and all three in its comparison with the generator predictions. Each projects the three-axis (p_T, p_∥, E_avail) result over the other two axes, with their bin widths and over all their bins, catch bin included. The `.npz` holds the arrays `pt`, `pz`, `eavail` and their `*_edges`. See "3D projections" under Conventions: no covariance is given, and the p_T and p_∥ projections are not the 2D result |
| `sixteen-cell/cells.csv` | The sixteen reporting cells R00–R15. For each: its box in the five observables (lower and upper edges, with units), its integral in cm² per nucleon, and its reported standard deviation √(V^(5D))_ii |
| `sixteen-cell/V_5D.csv` | The reported 16 × 16 covariance, V^(5D) = V_stat+syst^infl + V_prior + V_resp + V_run (cm⁴ per nucleon²) |
| `sixteen-cell/V_stat_syst_infl.csv`, `V_resp.csv`, `V_run_5D.csv` | Its terms: the rescaled statistical and systematic covariance V_stat+syst^infl, the energy response V_resp and the run-period term V_run |
| `sixteen-cell/V_stat_syst.csv` | The statistical and systematic covariance before rescaling, V_stat+syst. V_stat+syst^infl multiplies its eigenvalues in ranks 1–4, 5–8 and 9–16 by one factor per band, as the note describes. V_stat+syst itself is not part of V^(5D) |
| `sixteen-cell/V_prior.csv` | The prior-shape term V_prior. It is **included in V^(5D)**, and is given separately so that it can be identified or removed |
| `sixteen-cell/sixteen_cell.npz` | The same arrays, with the cell boxes |
| `generator-predictions/` | The generator predictions as arrays. **On the sixteen cells:** GENIE 2.12.10 without and with Valencia MEC, and MINERvA Tune v1, all on hydrocarbon. NuWro 21.09 and GiBUU 2019 on carbon, as the note's figure shows them, and also on hydrocarbon. Each comes with its MC standard deviation. **On the (E_avail, W) grid:** GENIE without and with MEC, NuWro and GiBUU, as densities. `predictions_metadata.json` records each one's target, flux, normalization, units, binning and order. |
| `result-products-5d/central_values_5d.npz` | Five-axis central values: `hXSecND_flat_dense` (65,856 cells of the dense 14 × 16 × 7 × 7 × 6 grid in C order) and `reported_index` (10,694 reported cells) |
| `result-products-5d/masks_5d.npz` | `support_mask` (dense grid), `pinned_mask` (reported cells) and `producer_row_index_5d`. Both masks are stored as float64; convert them with `.astype(bool)` before indexing |
| `result-products-5d/projection_matrix_M_eavailW.npz` | The projection matrix M to (E_avail, W), stored as COO (`rows`, `cols`, `values`, `shape` = 42 × 10,694). Its entries are the dropped axes' bin-width products, so the projection is a density in (E_avail, W) |
| `result-products-5d/covariance_eavailW.npz` | The archived covariance V_EW = M V_Z Mᵀ (the note's P V_Z Pᵀ; array `V_EW`, 42 × 42), with `row_index` (42) and `cv_marginal` (42) |
| `result-products-5d/_build_report.json` | Bin edges, file checksums and the build-time checks of the five-axis products (RC11's build record, unchanged; see "Covariance names") |
| `replay/minerva-omnifold-article-release-rc12.tar.gz` | The replay package, with its own README, `SHA256SUMS` and verifier: it recomputes the joint generator tests and the 2D benchmark numbers and regenerates the (E_avail, W) excess map. The four comparisons with the published result use the central values on the published p_T edges (`result-products-2d-published-edges/`). `replay/RC12-SHA256SUMS.txt` lists the tarball's digest and its contents. Requires Python 3.11 or 3.12 (requirements.txt pins numpy 1.26.4, scipy 1.15.2 and matplotlib 3.11.2, which have no wheels for other versions; tested with 3.12.2) |
| `anatuple-checksums/ANATUPLE-SHA256.tsv` | SHA-256, size and modification time of each of the 2,374 analyzed input files (2,307 AnaTuples and 67 flux, reweighting and parameter files) |

## Conventions

- **Bin edges.**
  - p_T: 0, 0.07, 0.15, 0.25, 0.33, 0.40, 0.47, 0.55, 0.70, 0.85, 1.00, 1.25, 1.50, 2.50, 4.50 GeV/c
  - p_∥: 1.5, 2, 2.5, 3, 3.5, 4, 4.5, 5, 6, 7, 8, 9, 10, 15, 20, 40, 60 GeV/c
  - E_avail: 0, 0.1, 0.2, 0.4, 0.8, 1.5, 3.0, 100 GeV
  - q₃: 0, 0.2, 0.4, 0.6, 0.8, 1.2, 2.0, 100 GeV/c
  - W: 0, 1.1, 1.4, 1.8, 2.2, 3.0, 100 GeV

  The last bin on E_avail, q₃ and W is a catch bin to 100 in the axis unit.
- **Five-axis ordering.** The dense five-axis grid is in C order over (p_T, p_∥, E_avail, q₃, W). The reported subset is
  given explicitly by `reported_index`; do not infer it from a positivity cut.
- **Densities and integrals.** Five-axis and (E_avail, W) arrays are densities. To integrate a cell, multiply by that
  cell's own bin widths, including the full width of each catch bin.
- **V_EW.**
  - Its spectrum extends to the double-precision noise floor. Do not invert it without a stated regularization, and
    do not check a rank or the sign of its smallest eigenvalue.
  - `y = M x[reported_index]` reproduces `cv_marginal` to double-precision rounding. Compare with a tolerance; the
    rounding depends on the BLAS summation order.
  - Covariances of other projections of the fine grid need the five-axis covariance V_Z, which is not included.
- **2D cells.** The 19 cells of the 14 × 16 grid that are not listed are not reported. The correspondence to the bins
  of the published result (MINERvA, Phys. Rev. D 104, 092007) uses that publication's ancillary bin mapping,
  which is not redistributed here.
- **3D projections.**
  - They are central values only. The 3D result has no reported covariance, so none is given, and no χ², p-value or
    significance can be formed from these values.
  - No per-event weights are included.
  - The p_T and p_∥ projections integrate the refined 3D result over E_avail. They are not the 2D result in
    `result-products-2d/`, which is a separate unfolding with its own configuration, and they differ from it in shape.
  - The three-axis grid itself is not included.
  - Each array is the whole projection, including bins the note's figures do not draw. Both figures draw the E_avail
    bins from 0 to 3 GeV; neither draws the catch bin, 3–100 GeV. The generator comparison's p_T axis ends at
    2.5 GeV/c, so it does not show the 2.5–4.5 GeV/c bin.
- **Sixteen cells.** The cell integrals and V^(5D) are flux-averaged cross sections per nucleon of hydrocarbon (CH),
  integrated over each cell.
- **Covariance names.** The note writes the covariances as V, and since RC12 the deposit's file and array names use
  the note's symbols. RC11 and earlier versions, and the analysis repository's records, used the earlier symbols in the
  last column. RC12 changes only the names: each renamed file's bytes, and each renamed array's bytes, are RC11's.

  | in the note | file or array | RC11 and the records |
  |---|---|---|
  | V^(2D), the reported 2D covariance | `V_2D` | `Q_R` |
  | its terms V_syst, V_stat, V_seed, V_run | `V_2D_systematic`, `V_2D_statistical`, `V_2D_training_seed`, `V_2D_run_period` | `Q_R_systematic`, `Q_R_statistical`, `Q_R_training_seed`, `Q_R_run_period` |
  | V^(2D) − V_run | `V_2D_without_run_period` | `Q_R_without_run_period` |
  | V_prior on the 2D cells (beside V^(2D), not in it) | `V_prior_fractional`, `V_prior_abs` | `C_model_fractional`, `C_model_abs` |
  | V^(5D), the reported sixteen-cell covariance | `V_5D` | `C_rep` |
  | V_stat+syst^infl | `V_stat_syst_infl` | `C_e_infl` |
  | V_stat+syst | `V_stat_syst` | `C_e` |
  | V_prior on the sixteen cells (in V^(5D)) | `V_prior` | `C_model` |
  | V_resp | `V_resp` | `C_resp` |
  | V_run on the sixteen cells | `V_run_5D` | `C_PL5D` |
  | V_EW = P V_Z Pᵀ, with P the projection matrix M | `V_EW`; `projection_matrix_M_eavailW` | `C_eavailW` (C_EW in the records); `projection_matrix_M_eavailW` |
  | V_Z, the five-axis covariance | not included | C_Z in the records |
  | V_stat+syst + V_prior on the sixteen cells (no symbol of its own) | not included as a file; the sum of `V_stat_syst` and `V_prior` | C_total in the records |
  | V_0^(5D), V^(5D) with V_stat+syst in place of V_stat+syst^infl | not included | "the baseline covariance" in the records |

  `result-products-5d/_build_report.json` is the five-axis products' build record, unchanged from RC11. It keeps the
  records' names (for example `sqrt_trace_C_EW`), and its `files` entry for `covariance_eavailW.npz` gives the
  checksum of RC11's file, whose array was named `C_eavailW`. This file's checksum is in `SHA256SUMS`.

  In the note, additive pieces of a covariance are "terms". "Block" means a submatrix.

## Reading example

```python
import numpy as np
cv, Mz, cov = (np.load(f"result-products-5d/{n}.npz") for n in ("central_values_5d", "projection_matrix_M_eavailW",
                                                                  "covariance_eavailW"))
M = np.zeros(tuple(Mz["shape"])); M[Mz["rows"], Mz["cols"]] = Mz["values"]
y = M @ cv["hXSecND_flat_dense"][cv["reported_index"]]             # 42 densities in (E_avail, W)
assert np.max(np.abs(y / cov["cv_marginal"] - 1)) < 1e-15          # tolerance, not equality
y_map = y.reshape(7, 6, order="C")                                  # rows E_avail, columns W

s = np.load("sixteen-cell/sixteen_cell.npz")
f, C = s["f"], s["V_5D"]                                            # R00..R15, cm^2/nucleon, and V^(5D)

r = np.load("result-products-2d/result_2d.npz")
x, Q = r["x"], r["V_2D"]                                             # 205 densities, and V^(2D)
assert np.allclose(Q, r["V_2D_systematic"] + r["V_2D_statistical"] + r["V_2D_training_seed"] + r["V_2D_run_period"])
```

## Checksums

`SHA256SUMS` lists every file in this deposit. Check with `shasum -a 256 -c SHA256SUMS` (or `sha256sum -c`).
