# FDBIAS D1: draws or construction? (2026-11-30; NOT RUN)

**By** limitation-resolver, for the director's binding. Ruling: the director, 2026-11-30, after (d′) PERSISTS: "draft
D1: a read-only fetch of LL5D's central x̂_T at both tunes … with the A-vs-C decision rule fixed in the package before
any read."

## No fetch is needed

LL5D's readout already records the central unfold against its truth, per cell. `ll5d_b.py` (`readout_reading`) writes
`readouts.realization_check.per_cell_sigma = (x̂_T − U T)/σ_c`, with σ_c = √diag(C_T). Here x̂_T is the central
unfold of d_T, the noise-free pseudo-data at its means (LL5D-DECLARATION.md:293). The readouts are committed:
- `fd/receipts-ll5d/readout/node/readout-g18.json` `7bd6d390…`;
- `…/readout-ar23.json` `5b3fbbf5…`.

C_T is in the captures, so x̂_T − U·T is recovered exactly, with no NERSC read. **No path on NERSC or HPSS is
touched.** If the director prefers the raw products, they are `/pscratch/sd/j/josephrb/ll5d-unfolds-r2/ll5d_{g18,ar23}_central_T.npz`
(`556e01f1…`, `11820270…`; HPSS copy under `/home/j/josephrb/mnv-ll5d-unfolds-r2-20261116/`). B-SEL's reviewed read
kit adapts to them with only its source list changed.

## The split (`fdbias_d1.py`, sha256 `748ee5b5…`)

In relative units, per tune and LL5D reading, each lane's error is taken over its own truth:

| symbol | what it is | source |
|---|---|---|
| b_L | LL5D's nuisance-drawn mean error, mean(E)/X_T | capture |
| c_L | LL5D's noise-free central bias, per_cell_sigma·σ_c/X_T | readout |
| c_F | F1's noise-free closure bias | table row `r_F1_closure_genie_v3_<T>` |
| b_F | F1's Poisson-only mean bias, mean(r_F1) | table |

Carried by X_T, the (d′) difference d splits exactly as d = T_draw + T_cons + T_pois:
- **T_draw** = (b_L − c_L)·X_T: the draws, plus LL5D's Poisson noise, within LL5D;
- **T_cons** = (c_L − c_F)·X_T: construction (truth and estimator conventions), across lanes at the noise-free point;
- **T_pois** = (c_F − b_F)·X_T: F1's Poisson noise, within F1.

Each term's χ² is taken under the (d′) covariance V = cov(E)/300 + (cov(r_F1)/20)·X_T X_Tᵀ.

**Controls:**
- C-BLIND (`1c59e3ca`), and C-PIN on every input: the code (regrade_vf `01fa8ceb`), the F1 table `997c7dae`, both
  readouts, and the committed (d′) record `3f630277…`.
- C-SIGMA: the readout's `bias_over_sigma` equals mean(E)/√diag(C_T) from the capture to 1e-10. This ties the
  readout's σ_c to the capture's.
- C-SUM: the three terms add to d to 1e-12.
- C-DCHECK: χ²(d) reproduces the (d′) record's `LL5D_X_T` χ² to 1e-10.

**The decision, fixed in code before any run:**
- Per evaluation: DRAWS if χ²(T_draw) > χ²(T_cons), otherwise CONSTRUCTION (a tie counts as CONSTRUCTION).
- **A** (build M_f from nuisance-drawn residuals of the build truths) if DRAWS at all four.
- **C** (re-derive the build residuals under LL5D's truth and estimator conventions) if CONSTRUCTION at all four.
- **MIXED** otherwise, reported to the director.

**Launch:** `launch_d1.sh` (`b09096d4…`), the bound `launch_dcheck.sh` with its target, code sha and labels changed
(`receipts/launcher.txt` holds the diff and a `--check-only` pass). Output goes to `run/`, committed before reading.

## Checks

- `test_fdbias_d1.py` (`b166fd42…`): 11 passed (`receipts/tests.txt`).
- `mutants_fdbias_d1.py` (`fad1e6d5…`): baseline passes, 16/16 killed (`receipts/mutation.txt`).

**CANNOT AUTHORIZE:** an amendment (A or C goes to Joseph through the director), a cause finer than this split, or a
bias term.
