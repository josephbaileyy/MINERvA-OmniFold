# MINERvA-OmniFold replay package (RC12)

The covariances in this release propagate the specified uncertainty sources and do not yet include an unfolding-bias term. In held-out closure tests their joint intervals fall short, and calibrated joint confidence regions and generator-fit significances have not been established. Sections 3.3 and 5.3.3 of the accompanying note give the details.

This package recomputes, from packaged inputs, the calibrated joint tests of five generator predictions against the
five-observable unbinned OmniFold unfolding of MINERvA medium-energy charged-current inclusive data, and the analysis
note's two-dimensional benchmark numbers for its reported (refined) estimator. It also regenerates figures from
packaged arrays. It accompanies the analysis note
*Multidimensional neutrino cross-section measurements with unbinned unfolding of MINERvA public data* (J. Bailey
and B. Nachman); the source code is at https://github.com/josephbaileyy/MINERvA-OmniFold.

RC12 differs from RC11 as follows. No number changes:
- **The note's symbols.** The arrays of `data/twod/result_2d.npz` take the names of the analysis note's symbols:
  `V_2D` (V^(2D)) and its terms `V_2D_systematic`, `V_2D_statistical`, `V_2D_training_seed`, `V_2D_run_period` and
  `V_2D_without_run_period`, and `V_prior_fractional`, `V_prior_abs` (V_prior). In RC11 they were `Q_R`, `Q_R_*` and
  `C_model_*`. Each array's bytes are RC11's. `code/twod_numbers.py` reads the new names.
- **The figure subset.** `data/figs/fig_arrays_fig2fig3.npz` holds only the 8 arrays that Figs. 2 and 3 draw: the
  (E_avail, W) edges, data, MINERvA Tune v1 and the four generator predictions, byte for byte as in
  `data/figs/fig_arrays.npz`. `code/figs/check_subset.py` checks its sha256 and key set. `code/figs/make_figs.py`
  takes `--figs` (default `1,2,3`) to draw only some figures, and `code/verify_rc.py` draws Figs. 2 and 3 from the
  subset alone and requires them to be byte-identical to those drawn from `data/figs/fig_arrays.npz`.
- **Current expected outputs.** `expected/values.tex` is the analysis note's `docs/analysis-note/values.tex` at
  main d87d484d. It defines RC11's 154 macros with the same values, and one more, `\tuneVoneTot`, which no replay step
  checks. No number the replay checks changes.
- **Unchanged.** Every other file is byte-identical to RC11's, except this README and `SHA256SUMS`.

RC11 differed from RC10 only in this README: the statement on the covariances above, the note's current title, the
Python requirement ("Running the replay"), and its references to the note brought up to date. Every other file is
byte-identical to RC10's.

RC10 differed from RC9 as follows:
- **New input.** `data/twod/result_2d_published_edges.npz` holds the reported central value E_R on MINERvA's published
  p_T edges, on the same 205 cells. It is central values only, byte-identical to the deposit's
  `result-products-2d-published-edges/result_2d_published_edges.npz`. The analysis note compares this version bin by
  bin with the published result.
- **The 2D check.** `code/twod_numbers.py` takes it as `--twod-pub`. Four of its 18 values are per-bin comparisons with
  the published result, and they now use it: the fraction of bins within 5 % (`\binsFive`), the mean and standard
  deviation of the standardized differences (`\pullMean`, `\pullRMS`), and chi2/ndf against the published covariance
  (`\chiPaper`). The other 14 are unchanged. `code/verify_rc.py` passes the new input.
- **Current expected outputs.** `expected/values.tex` defines the same 154 macros, with the same values, as the
  analysis note's `docs/analysis-note/values.tex` at main 95754b36 (one comment line differs).
  `expected/values_inference.tex` is unchanged, byte-identical to RC9's.
- **Unchanged.** Every other file is byte-identical to RC9's.

## Licenses

- `code/`: the MIT License (`code/LICENSE`).
- Everything else (`data/`, `expected/`, this README and the requirement lists): Creative Commons Attribution 4.0
  International (CC BY 4.0). The published MINERvA values, covariances and MINERvA Tune v1 prediction in
  `data/figs/fig_arrays.npz` are redistributed under CC BY 4.0 from the ancillary files of arXiv:2106.16210
  (Phys. Rev. D 104, 092007, doi:10.1103/PhysRevD.104.092007).
- The MINERvA open-data AnaTuples, from which the analysis started, are CC0. They are not included; only their names,
  sizes and modification times are listed in `data/anatuple-inventory.tsv`.

## Running the replay

Requires Python 3.11 or 3.12 (requirements.txt pins numpy 1.26.4, scipy 1.15.2 and matplotlib 3.11.2, which
have no wheels for other versions; tested with 3.12.2).

From this directory, in a fresh Python environment:

```
python3 -m pip install -r requirements.txt
python3 code/verify_rc.py        # exit 0 and "VERIFY: PASS" if every replay and figure check agrees
```

The individual steps are listed below. The last two write only to a scratch directory, so the package tree keeps
matching `SHA256SUMS`:

```
python3 code/replay_inference.py --npz data/frozen/inference_sufficient.npz --compare expected/joint-evaluate.json
python3 code/replay_inference.py --npz data/recovery-union/inference_sufficient.npz --compare expected/resolved-evaluate.json
python3 code/figs/fig_numbers.py --npz data/figs/fig_arrays.npz --values expected/values.tex
python3 code/twod_numbers.py --twod data/twod/result_2d.npz --figs data/figs/fig_arrays.npz --values expected/values.tex \
    --twod-pub data/twod/result_2d_published_edges.npz
python3 code/m1_f2_norm_ratio.py data/m1f2
python3 code/figs/check_subset.py data/figs/fig_arrays_fig2fig3.npz \
    $(grep '  ./data/figs/fig_arrays_fig2fig3.npz$' SHA256SUMS | cut -c1-64)
OUT=$(mktemp -d)
python3 code/figs/make_figs.py --npz data/figs/fig_arrays_fig2fig3.npz --outdir $OUT/figs23 --figs 2,3
python3 code/make_reading_b.py --frozen data/frozen/inference_sufficient.npz \
    --union data/recovery-union/inference_sufficient.npz --out $OUT/recovery-frozenS/inference_sufficient.npz
python3 code/w1_projected_tests.py --npz data/recovery-union/inference_sufficient.npz \
    --npz $OUT/recovery-frozenS/inference_sufficient.npz --recorded expected/joint-evaluate.json --out $OUT/w1.json
```

**Tested with:**
- Python 3.12.2, numpy 1.26.4, scipy 1.15.2 and matplotlib 3.11.2, on macOS arm64, in a fresh virtual environment
  and an empty directory.
- RC7 and RC8, with the same joint-test code and data, were tested with Python 3.11.15 on macOS arm64, where
  `requirements.txt` resolved to the versions in `requirements-lock.txt`.
- Earlier candidates were also run on Linux with Python 3.11.14.

**Runtime:** several minutes. The W1 and figure steps dominate. On a heavily loaded machine you may need to limit the
BLAS thread pool, because numpy's OpenBLAS starts one thread per core and the many small solves in
`code/replay_inference.py` can then wait on threads that are not scheduled. Set
`OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 MKL_NUM_THREADS=1` before running. These set
only the number of threads. The verifier's comparisons hold with or without them.

## What the verifier checks

1. **The joint-test result.** Every Monte Carlo p value, exceedance count k and calibration size B. Also every
   decision, robustness label and power figure of the recorded evaluation (`expected/joint-evaluate.json`).
2. **The same quantities with the recovered pseudo-experiments added** (`expected/resolved-evaluate.json`).
3. **The matched coarse-projection comparison (W1).** Every projected claim's k, B and p value, and every criterion
   outcome, against `expected/W1-RESULT-20261006.json`. The reading labels and file paths are not compared.
4. **The two-dimensional benchmark numbers.**
   - `code/twod_numbers.py` recomputes 18 printed values from `data/twod/result_2d.npz` (this analysis's grid),
     `data/twod/result_2d_published_edges.npz` (the published p_T edges; for the four per-bin comparisons with the
     published result) and the published MINERvA arrays in `data/figs/fig_arrays.npz`. They are the integrated cross sections and their ratio, the fractions of
     bins within 5, 10 and 20 %, the mean and standard deviation of the per-bin standardized differences, chi2/ndf
     against the published covariance (also for the exact-split cross-check) and against the combined covariances, and
     the median and integrated relative uncertainties.
   - Each is checked against `expected/values.tex` to within half a unit of the last printed digit, with the
     definitions of the producers named in the script.
   - A negative control (one unit off in `\pullRMS`) must be rejected.
5. **The (E_avail, W) figures and the excess map.**
   - `code/figs/fig_numbers.py` recomputes the generator ratios and Fig. 2 shares from `data/figs/fig_arrays.npz`, the
     (E_avail, W) data and generator arrays; the note's generator-comparison figure that plotted them has been removed.
     It checks each against `expected/values.tex`, to within half a unit of the last printed digit.
   - `code/figs/make_figs.py` regenerates Figs. 1–3, and `code/figs/plot_joint_null_distributions.py` regenerates
     Fig. 4, the calibrated null distributions. For all four, the check is that the files are produced.
   - Figs. 1–4 are this package's own output files, not the analysis note's figure numbers. The note includes only
     Fig. 2 (`fig2_joint_localization.pdf`), the (E_avail, W) excess map, as its `fig:eavailWexcess`.
   - `code/figs/check_subset.py` checks `data/figs/fig_arrays_fig2fig3.npz`: its sha256, and that it holds exactly the
     8 arrays of Figs. 2 and 3, all numeric. Figs. 2 and 3 drawn from it alone must be byte-identical to those drawn
     from `data/figs/fig_arrays.npz`.
6. **The fine-grid L2 ratios of the tests' condition (i).**
   - `code/m1_f2_norm_ratio.py` computes them from `data/m1f2/`. The verifier compares their range with the printed
     range in `expected/values_inference.tex`.
   - The verifier also checks that the packaged M1 shifts equal the frozen evaluation's `d1` vectors.

**Tolerances:**
- For floats in the two replays, a relative tolerance of 1e-12.
- Integers and decisions must match exactly.

**Not checked:** the frozen evaluation also used the 20 data rounding jitters (the `jitters` array) to report the
stability of the observed p values (`observed_jitter_p` in `expected/joint-evaluate.json`). `replay_inference.py`
does not recompute or compare that field. It can be recomputed from the `jitters` array.

## What these tests are, and the conditions that travel with them

For each prediction G, H₀(G) is the simple fine-grid hybrid null that the calibration simulates. There are 10 tests,
total and shape for each G, at familywise α = 0.05. All ten are rejected under these conditions:

1. **Fine-grid residual.** The fine-grid residual is unconverged and enters as declared variants. The proxy
   convergence rate behind those variants is a design-review value whose calculation is not recorded.
2. **Detector model.** The detector model is the simulation's, varied only by the drawn bands. There is no calorimetric
   recoil-response band. An exploratory ±4 % data-side sensitivity leaves every rejection in place.
3. **Interaction-model prior.** The prior is the analysis band set, with negative weights clipped per universe.
4. **Half-MC process shift.** There is a half-MC process shift, bounded by a declared variant.
5. **GiBUU energy range.** GiBUU lacks E_ν > 20 GeV.
6. **Finite MC.** The predictions' finite MC is included.

The metric Σ sets power only. It is not a measurement covariance. These are tests of specified predictions. They
are not a cross-section measurement with uncertainties.

## What this package does not reproduce

- The 2D uncertainty and coverage results (the covariance construction and its validation).
- The closure and bias studies.
- The covariance-status measurements.
- The five-axis and sixteen-cell results.
- Event processing.

The analysis note states the source of each. The deposit that holds this package also holds the archived 2D,
five-axis and sixteen-cell result products.

| level | needs |
|---|---|
| Sufficient-input replay (this package) | the files here |
| Extraction from the calibration products | the calibration products and the frozen code (`extract_inference_sufficient.py` in the source repository); the products are not public |
| Event processing | the MINERvA open-data AnaTuples (CC0, https://doi.org/10.15484/3022562) in the production listed in `data/anatuple-inventory.tsv`, plus the generator samples produced for this analysis |

## Contents

| path | what it is |
|---|---|
| `data/frozen/inference_sufficient.npz` (+ `.manifest.json`) | **Per null hypothesis:** the J-cell vectors of every calibration pseudo-experiment after the declared lateral, normalization and numerical terms (`F__<null>`), with their pseudo-seeds. Also the prediction and its MC variance, the test domain, and the variant shift vectors. Power alternatives are included. **Globally:** the frozen Ledoit–Wolf estimate V_LW (array `V`), the observed data vector, the 20 data rounding jitters, the supported-cell indices and the fine-to-J map. **The manifest** records the code and design digests and the sha256 of every source product. |
| `data/recovery-union/…` | The same, with the recovered pseudo-experiments added |
| `data/figs/fig_arrays.npz` (+ `.manifest.json`) | The arrays behind Figs. 1–3, on their reporting binnings, with source digests: the published MINERvA values and covariances, the exact-split cross-check, and the (E_avail, W) data and generator arrays |
| `data/figs/fig_arrays_fig2fig3.npz` | RC12: the 8 arrays of `data/figs/fig_arrays.npz` that Figs. 2 and 3 draw (`eavail_edges`, `W_edges`, `hData2D`, `hGenCV2D`, `gen_GENIE-CV`, `gen_GENIE+MEC`, `gen_NuWro`, `gen_GiBUU`), and no other |
| `data/twod/result_2d.npz` | The reported 205-cell 2D result: the refined central value E_R, its covariance V^(2D) (array `V_2D`) and its terms (`V_2D_*`), and the prior-shape term V_prior (arrays `V_prior_*`), which is not in V^(2D) |
| `data/twod/result_2d_published_edges.npz` | RC10: the same central value E_R on MINERvA's published p_T edges, 205 cells, central values only (no covariance on these edges is given; comparisons use the published covariance) |
| `data/m1f2/` | The four F2 (fine minus coarse) and four M1 (fine minus twofold-merged) noise-free Asimov differences. `MANIFEST.json` gives each file's inputs. |
| `data/anatuple-inventory.tsv` | Name, size and modification time of each analyzed open-data file. Checksums are not recorded here; the deposit's `ANATUPLE-SHA256.tsv` lists them. |
| `code/` | `replay_inference.py`, `make_reading_b.py`, `w1_projected_tests.py`, `m1_f2_norm_ratio.py`, `twod_numbers.py`, `figs/`, and `verify_rc.py`, which runs all of them against `expected/`; `LICENSE` |
| `expected/` | The frozen evaluator's outputs, the recorded W1 result, and the analysis note's macro files `values.tex` and `values_inference.tex` |
| `requirements.txt`, `requirements-lock.txt` | The tested top-level versions, and every resolved dependency |

## Provenance paths

- **The placeholders.** The manifests, the expected-output JSONs and the inventory header record where each source
  product was read during production. In RC7 those were absolute paths on NERSC storage. In RC8 their machine and
  account prefix is replaced by one of two placeholders:
  - `<nersc-scratch>`: the production scratch area;
  - `<nersc-archive>`: the archive area.
- **What is unchanged.** Every other character of these files is unchanged, including every digest and number.
- **No step reads them.** Repository-relative paths (for example `docs/orchestration/...`) refer to the source
  repository.

## How this package is built

The tarball is byte-reproducible: entries are sorted, mtimes, owners and modes are fixed, and the gzip carries no
timestamp. It is assembled by `publication/release/build_rc.py` in the source repository. `SHA256SUMS` lists every
file in the package.
