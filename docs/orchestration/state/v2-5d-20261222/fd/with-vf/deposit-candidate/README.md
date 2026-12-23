# The 5D sixteen-cell result, version 2: deposit candidate (prepared, not deposited)

**PRELIMINARY. A candidate, not deposited.** Nothing here has been uploaded and no DOI has been minted. Joseph releases it. Until then this
directory is a record in the analysis repository and nothing more. The pion mass in this version is 139.57 MeV; version 1 used 135 MeV.

## What it is

The sixteen reporting cells, R00–R15, in machine-readable form: their definitions, the measured vector f, the reported covariance and its correlation
matrix. The reported covariance is C_rep = C_e^infl + C_model + C_resp + C_PL,5D. `deposit.json` says in its labels what each term is and what it can't be cited for.

Every number is copied from the data product `../data-product/fd_data_product_vf.json` (sha256 `c1b18eeffdaa08d9383d93e746319b8ea507a474091148d6b50250d9223038f2`). The step `vf-chain` of
`nd-unfolding/fd_chain_profile.py` built and checked the package with `nd-unfolding/profiles/v2.json`, against that file and against Stage G's readout,
`../readout/vf-with-S/fd_g_readout.json` (sha256 `8db967bd645754770edc8dc83709d1bc413e143f3ffa78d42eeb61910fbcc77e`).

| file | contents |
|---|---|
| `cells.csv` | One row per cell, in order: its H2 boxes; its lower and upper edge on p_T, p∥, E_avail, q3 and W; `gibuu_subset`; `f_cm2_per_nucleon`; `sigma_cm2_per_nucleon`, the square root of the covariance's diagonal |
| `covariance.csv` | The 16 × 16 reported covariance, in (cm²/nucleon)². The same bytes as the data product's `fd_data_product_vf_C_total_plus_C_resp_plus_C_PL5D_plus_DeltaC_e.csv` |
| `correlation.csv` | Its correlation matrix. The same bytes as the data product's `fd_data_product_vf_corr_C_total_plus_C_resp_plus_C_PL5D_plus_DeltaC_e.csv` |
| `deposit.json` | All of this in one file, with units, the four unreported H2 boxes and their bounds, the labels, and the sha256 of each CSV and of the source |
| `predictions-reference.json` | **Not part of the measurement:** the generator predictions. See below |
| `supplement-covariances.json`, `SUPPLEMENT-COVARIANCES.md`, `covariance-reported.csv`, `covariance-without-C_PL5D.csv`, `covariance-C_PL5D.csv` | The reported covariance, the same without the run-period block, and that block alone. `SUPPLEMENT-COVARIANCES.md` describes them |

## Conventions

- **Order:** every vector and matrix runs R00, R01, …, R15.
- **Units:** f is the cross section integrated over the cell, in cm²/nucleon. It is **not a differential density**. Covariances are in (cm²/nucleon)².
  p_T and p∥ are in GeV/c; E_avail, q3 and W in GeV.
- **The upper edges are the analysis grid's last edges:** 100 GeV on E_avail, q3 and W, where the last bin is a catch bin, 4.5 GeV/c on p_T and 60 GeV/c on p∥.
  A cell covers only its box inside the grid. No edge stands for infinity.
- **The cells:** each is exactly the union of its H2 boxes. Together they cover 28 of the 32. Boxes 2, 6, 10 and 14 are in no cell and aren't reported.
- **Symmetry:** the covariance is copied as the programs wrote it and is symmetric to 1e-12 of its largest entry, not always to the last bit.
  Programs that read only one triangle, such as `numpy.linalg.cholesky` (the lower), can differ in the last digits from those that read both.

## The predictions, and χ²

`predictions-reference.json` holds five generator predictions: GENIE, GENIE + MEC and MINERvA Tune v1 on hydrocarbon, NuWro and GiBUU on carbon. Their observables are
defined as in the measurement. GiBUU is compared in the eight cells with p∥ < 4.5 GeV/c only (`gibuu_subset = 1`). For each it gives g, its own finite-MC variance V_g, its source
file with sha256, and Stage G's χ². Whether this file goes into the deposit is Joseph's decision, apart from the measurement.

For a prediction g on its cells c, with C the covariance above (`nd-unfolding/fd_g_compare.py`, `compare()`):

    d = f − g,     M = C[c, c] + diag(V_g[c])
    total:       χ² = dᵀ M⁻¹ d,                           ndf = n
    shape-only:  χ² = dᵀ (M + 100 f fᵀ)⁻¹ d,  f on c,      ndf = n − 1

**Checked:** Stage G's `compare()` gives each of its ten χ² again from the files here alone, to 1e-10 relative (control P5). With another solver, expect the
shape-only χ² to agree less closely, because the term 100 f fᵀ dominates its matrix.

The CSV files give every number in Python's shortest form that reads back as the same double.

## Not citable for

- **A deposit, a release or a DOI.** None exists.
- **Everything in `deposit.json` under `not_citable_for`,** and for the three supplement files what `SUPPLEMENT-COVARIANCES.md` lists.
- **Any generator prediction as a measurement.**

## Checking it again

- **The sixteen-cell package:** the chain checked it with `fd_deposit_candidate.py`'s controls P0 to P7. P7 means that every file is what the program writes from the two sources above,
  apart from the code's own sha256. On the command line that program knows version 1's package only; for this one it needs version 2's profile, through `fd_chain_profile.py`.
- **The supplement files:**

      python3 -B nd-unfolding/v2_supplement_covariances.py check --product <data product> c1b18eeffdaa08d9383d93e746319b8ea507a474091148d6b50250d9223038f2 \
          --profile nd-unfolding/profiles/v2.json 5a4fe589cdc1c760caa65bb6371f90b65453fb95028d2413fff0b1a0270e7464 --package <this directory>
