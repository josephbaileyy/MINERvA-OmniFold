# FDBIAS step 0: the per-direction split and the go/stop (2026-11-30)

**By** limitation-resolver, under FDBIAS-DECLARATION.md rev 1 §1 (sha256 `1c59e3ca…`) and ERRATA-1.md, with the
director's binding of the code and GO for the run.

## The run

- **Code** `fdbias_step0.py` `39e0ea93…`; tests `test_fdbias_step0.py` `b44b8c4f…` (19 passed); mutants
  `mutants_fdbias_step0.py` `202df5ae…` (30/30 killed); receipts in `receipts/`.
- **Launcher** `launch_step0.sh` `7cff763f…` (tests: `receipts/launcher-tests.txt`).
- **One run,** 2026-11-30T17:59:38Z to 17:59:39Z, rc 0, stderr empty, under env -i, BLAS threads 1, Python 3.12.2,
  numpy 1.26.4 (`run/env.txt`). The record `run/` was committed at d473df563 before any number in it was read.
- **Two earlier launch attempts were invalid,** both before the code ran (`run-invalid-1/`, `run-invalid-2/`).

## Controls: every one passed

- **(a)** REGRADE-VF rule (i) B, F, τ and M_full reproduced at all four evaluations with relative difference 0.0.
- **C-SUM:** Σβ/16 = B and Σφ/16 = F to at most 1.2e-15 of M_full.
- **C-ORACLE:** M_full by a direct solve matches REGRADE-VF's, and M_full at the oracle c equals 1 by a direct inverse.
- **C-MAP:** F1's cells and regrade16's are R00–R15.

## Readings (`run/fdbias_step0.json`)

| evaluation | Σβ (16 dirs) | Σ(φ−1)₊ | D50 (dirs, 0 = largest λ) | D80 size | D50 reading | oracle c·q | oracle trace share |
|---|---:|---:|---|---:|---|---:|---:|
| g18/minus2 | 5.370 | 0 | 7, 9, 14 | 5 | bias-dominated | 0 (M_full 0.910 ≤ 1) | 0 |
| g18/all | 5.370 | 0 | 7, 9, 14 | 5 | bias-dominated | 0 (M_full 0.912 ≤ 1) | 0 |
| ar23/minus2 | 8.279 | 0 | 15 | 3 | bias-dominated | 0.154 | 3.4e-4 |
| ar23/all | 8.262 | 0 | 15 | 3 | bias-dominated | 0.155 | 3.5e-4 |

**GO** (the STOP rule: Σβ > 0 and D50 bias-dominated or mixed at all four evaluations).

**What the readings rest on:**
- **Every φ_k is below 1** at all four evaluations (0.15–0.86), so Σ(φ−1)₊ = 0. The class "bias-dominated" therefore
  comes from the declared zero-denominator rule, not from a finite ratio. The scatter side is circular by construction:
  C_e^infl was fitted to these draws' spread (REGRADE-VF §5, rev 1 §1).
- **The bias is concentrated.**
  - At AR23, one direction carries 62% of Σβ: index 15, C_rep(T)'s smallest-variance direction.
  - At G18, three directions carry half (7, 9 and 14).
- **The rank-1 oracle.**
  - At G18, the mean χ²/ndf is already below 1 (0.91), so c = 0.
  - At AR23, c·q ≈ 0.155 brings M_full to 1, adding 0.03–0.04% of C's trace.
  - The oracle is circular by design, an upper bound on what a bias term could do at that tune (§1(c)).

**(d) LL5D against F1** (descriptive):
- χ² of the difference: 303 and 321 at G18 (minus2, all), 188 and 190 at AR23, each against 16 degrees of freedom.
  p ≤ 2e-31, max |z| 4.2–4.7.
- **Caveats:**
  - F1's mean covariance is diagonal (noise_sigma), so correlations between cells are not included.
  - F1's relative values are carried to absolute units by LL5D's X_T.
  - The two ensembles differ in construction: nuisance-drawn against Poisson-only.
- So the mean error of LL5D's nuisance-drawn pseudo-experiments and F1's Poisson-only bias are not consistent at
  either tune under these covariances.

**CITABLE FOR:** the declared step-0 split, readings and go/stop at the two held-out tunes under REGRADE-VF rule (i)'s
C_rep(T). **NOT CITABLE FOR:** a bias term, its size, coverage of any covariance, a cause of the bias, or a test of
C_e^infl's size.
