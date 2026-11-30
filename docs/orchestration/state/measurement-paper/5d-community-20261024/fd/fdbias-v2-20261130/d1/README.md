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

## The run and the decision (2026-11-30)

- One run of `launch_d1.sh` under the director's binding and GO, at 20:19:39Z, rc 0, stderr empty. `run/` was committed
  at aeaa6bc32 before any number in it was read.
- **Controls passed:** C-SIGMA 0.0, C-SUM ≤ 2.4e-16 and C-DCHECK 0.0 at all four evaluations.
- **DECISION: A** (DRAWS at all four).

| evaluation | χ²(T_draw) | χ²(T_cons) | χ²(T_pois) | χ²(d), (d′)'s | max \|z\| draw / cons |
|---|---:|---:|---:|---:|---|
| g18/minus2 | 702.7 | 86.2 | 67.1 | 391.6 | 4.20 / 1.88 |
| g18/all | 736.8 | 82.9 | 67.7 | 418.4 | 4.07 / 1.86 |
| ar23/minus2 | 446.2 | 18.6 | 24.7 | 339.3 | 4.41 / 0.83 |
| ar23/all | 443.4 | 18.4 | 24.5 | 337.6 | 4.19 / 0.83 |

The three terms are correlated, so their χ² do not add to χ²(d).

**What the record shows** (`run/fdbias_d1.json`, field `rel`):
- **The noise-free biases agree.** LL5D's central bias c_L and F1's closure bias c_F, each over its own truth, agree within
  0.9 percentage points in every cell (the largest, 0.9, at G18 R11), despite the up-to-9% difference in the truths' shapes. Construction
  is a small part.
- **The nuisance draws move LL5D's mean error away from its own noise-free point** by about 1–2 percentage points in
  several cells:
  - R13: −3.0 → −4.9 at AR23, −3.8 → −5.8 at G18;
  - R11: −5.8 → −6.8 at AR23, −9.2 → −10.1 at G18;
  - R08: +1.4 → +1.9 at AR23, +2.0 → +2.9 at G18;
  - R15 at G18: +0.8 → +2.0.
- **F1's Poisson mean differs from its own closure** by more than its noise at G18: χ²(T_pois) 67, against the (d′)
  null's 99th percentile of 37–38. That is a smaller, separate effect.

**CITABLE FOR:** the bound split and its decision. **NOT CITABLE FOR:** a mechanism inside the draws, a bias term, or a
coverage statement.
