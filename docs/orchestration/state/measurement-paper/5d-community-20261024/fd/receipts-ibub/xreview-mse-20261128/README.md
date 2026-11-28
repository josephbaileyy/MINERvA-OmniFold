# IBUB matched comparison: per-cell bias², variance and MSE of IBU and OmniFold on IBUB's own toys (2026-11-28)

**Authority:**
- An external review of the 11-28 note asked whether a matched bias/spread/MSE comparison is possible. The director
  relayed the question on 2026-11-28 as a records-only task: no connect, no new unfold, laptop arithmetic on committed
  files.
- Joseph approved using the result in one note sentence. The approval was relayed by the director on 2026-11-28; the
  wording is his.

**MEASURES:** per cell and per method, on the 205 reported cells: the mean error (bias), the error variance and the
mean squared error over IBUB's 300 toys at each held-out tune (G18, AR23). The methods are OmniFold (E_R) and IBU at
K = 5 and K = 10. The record gives their medians over the cells, the per-cell IBU/OF ratios, and a paired toy-bootstrap
SE on each median.

**CANNOT AUTHORIZE:** any note wording, any statement about either method at the data or at another truth, any change
to a covariance, or any cause. The caveats below travel with every number.

## Inputs (all committed; pinned in `reproduce.py`)

Blob is `git rev-parse b9d49379:<path>`; sha256 is `shasum -a 256` of the file. Both were pasted from command output.
Paths are relative to `../connect/readout-20261125/`.

| file | git blob | sha256 |
|---|---|---|
| `G18/ibub_G18_errors.npz` | `23b796fb2261cfbe3e7d1627e7966bee8fcd08cb` | `ea95ec81a8633c61d1cf64493e865a7bba4b0f262280317ec3b369d4f82ff078` |
| `G18/ibub_G18.json` | `2846d7429492d844a7f0491d7656ba3d6b5bcf65` | `dd5c718bcff4c57d5254780e9c520e051e6e89a1aa4b5e279899beb0e253ca39` |
| `AR23/ibub_AR23_errors.npz` | `b7ef8b9bd61cf2c6a6da1060d8c70d530d2da06d` | `f5fabeac61f54d821d0e0db14711b471349daee1f0fde9ea73430df5c2470a98` |
| `AR23/ibub_AR23.json` | `646940386c40ca1eb00ba3312cec92aa1f598be5` | `13320b21534a7ce46696b0ec8134af61924e8e0ff746b1b4bf8d1d910b9915b8` |

- The sha256 values equal the readout README's list.
- The producer of the npz is `2d-unfolding/ibub/ibub_readout.py` (blob `6381915cacc6054a1e1f0506f6054c84462bd97e`,
  sha256 `3a1e96e7f64b8a0ba833acb560767f327c62746ca4b689ca52213a859a26d5a8`).
  - :742 sets `E_of = x_of - x_true`.
  - :779 sets `E5, E10 = ibu["x5"] - x_true, ibu["x10"] - x_true`.
  - :796-797 writes `seeds`, `flat`, `E_of`, `E_ibu10`, `E_ibu5`, `x_true` and `x_of`, each 300 × 205.

## Files

| file | sha256 |
|---|---|
| `mse_ibub.py` (the computation) | `2234cdc1777d6044e32db0ad9eb2fd02ea8071d73426dcf22835b1d4acc69312` |
| `mse_ibub.json` (its stdout, the record) | `00fc379c271685a63fce14f62a41dd12abb2964a04252a9fcf10480c3b02599b` |
| `reproduce.py` (the fail-closed re-derivation) | `b79d385611dbd6ed3729ee628ff83f18a657b9bf612853d782d47ccc695a8376` |
| `receipts/reproduce.txt` | `ece8028e8a9cac020084dc3072c3f574fc11daf15d47c5f3cafa47ef7e12edcb` |
| `receipts/power-test.txt` | `a38690ff822f081c3e0e33c6714cdb8992999d04a076a9c6ff735d5cdad31d95` |

**How it ran:**
- On 2026-11-28, `mse_ibub.py` ran on the laptop on copies of the four inputs extracted with `git show b9d49379:…`.
  It used python 3.12.2 and numpy 1.26.4, with BLAS threads at 1, and gave rc 0.
- `reproduce.py` re-runs it, on this branch, on copies of the committed inputs in a fresh temp dir:
  - every input and own file must be on its pin;
  - the stdout must equal `mse_ibub.json` byte for byte;
  - the control pairs must agree (below).
- The result was `REPRODUCE OK` (`receipts/reproduce.txt`), about 28 s wall.
- **The power test** (`receipts/power-test.txt`) ran on a temp copy of the tree. One changed digit in the JSON, and a
  one-byte truncation of an npz, each gave `REPRODUCE FAIL` with rc 1. The restored copy passes.

## Definitions

Per tune T, method m ∈ {OF, IBU5, IBU10} and cell c, over n = 300 toys:
- **Error and truth:** the error is e_tc = x̂^m_tc − x_true,tc, as the npz holds it. The truth is x̄_c = mean_t
  x_true,tc, the readout's own normalization (`ibub_readout.py` `per_test`, `rel_pct`).
- **The per-cell quantities,** each relative to x̄_c in % (or %² for the squared ones):
  - bias b_c = mean_t e_tc;
  - SD = sqrt(var_t e_tc), with var_t taken at ddof 1;
  - MSE = mean_t e_tc²;
  - RMSE = sqrt(MSE);
  - the unbiased bias² = b_c² − var/n, clipped at 0 for the share bias²/MSE.
- **The per-cell SEs** come from the toy count:
  - SE(b) = SD/√n;
  - SE(var) = sqrt((m₄ − var²(n−3)/(n−1))/n);
  - SE(MSE) = SD_t(e²)/√n.
- **The medians** are over the 205 cells. The ratios IBU/OF are taken per cell, then the median.
- **The SE on each median** comes from a paired toy bootstrap: B = 2000, `numpy.random.default_rng(20261128)`, the
  same resampled toy indices for all three methods, with x̄ recomputed on each resample.

## The control

At each tune × K, `mse_ibub.py` recomputes three numbers and compares each with the readout's own
`readings.K<k>.summary`. The three are:
- the median |bias| of IBU;
- the median |bias| of OF;
- the number of cells where IBU's |bias| is smaller.

All 12 pairs agree to float rounding (`control_vs_readout` in the record; the largest difference is 1 ulp). They are:

| tune | K | OF median abs(bias) % | IBU median abs(bias) % | cells IBU smaller |
|---|---|---|---|---|
| G18 | 5 | 0.6678 | 0.5507 | 133 |
| G18 | 10 | 0.6678 | 0.5697 | 119 |
| AR23 | 5 | 0.8506 | 0.6045 | 133 |
| AR23 | 10 | 0.8506 | 0.4501 | 127 |

`mse_ibub.py` also asserts E_of == x_of − x_true exactly.

## Readings (`mse_ibub.json`; ± is the bootstrap SE of the median)

**G18**

| quantity (median over 205 cells) | OF | IBU K=5 | IBU K=10 |
|---|---|---|---|
| abs(bias), % | 0.668 ± 0.063 | 0.551 ± 0.057 | 0.570 ± 0.050 |
| SD(e), % | 4.209 ± 0.146 | 4.219 ± 0.147 | 4.363 ± 0.143 |
| RMSE, % | 4.364 ± 0.140 | 4.339 ± 0.141 | 4.438 ± 0.136 |
| bias² / MSE | 0.020 ± 0.005 | 0.013 ± 0.004 | 0.008 ± 0.003 |

| IBU / OF, per cell | K=5 | K=10 |
|---|---|---|
| median SD ratio | 1.0181 ± 0.0032 | 1.0524 ± 0.0046 |
| median MSE ratio | 1.0329 ± 0.0074 | 1.0978 ± 0.0108 |
| cells with IBU MSE smaller (of 205) | 87 ± 3.0 | 71 ± 2.6 |
| cells with IBU SD smaller | 85 ± 3.0 | 59 ± 3.4 |
| cells with IBU abs(bias) smaller | 133 ± 3.7 | 119 ± 3.6 |

The median per-cell SEs from the 300 toys are:
- SE(bias): OF 0.243%, IBU5 0.244%, IBU10 0.252%;
- SE(var): OF 1.40, IBU5 1.42, IBU10 1.50 %²;
- SE(MSE): OF 1.51, IBU5 1.47, IBU10 1.58 %².

**AR23**

| quantity (median over 205 cells) | OF | IBU K=5 | IBU K=10 |
|---|---|---|---|
| abs(bias), % | 0.851 ± 0.059 | 0.604 ± 0.043 | 0.450 ± 0.069 |
| SD(e), % | 3.990 ± 0.149 | 4.005 ± 0.147 | 4.131 ± 0.143 |
| RMSE, % | 4.160 ± 0.146 | 4.106 ± 0.141 | 4.318 ± 0.136 |
| bias² / MSE | 0.036 ± 0.005 | 0.016 ± 0.003 | 0.007 ± 0.004 |

| IBU / OF, per cell | K=5 | K=10 |
|---|---|---|
| median SD ratio | 1.0153 ± 0.0027 | 1.0495 ± 0.0050 |
| median MSE ratio | 1.0102 ± 0.0061 | 1.0873 ± 0.0107 |
| cells with IBU MSE smaller (of 205) | 94 ± 3.4 | 66 ± 3.1 |
| cells with IBU SD smaller | 74 ± 3.6 | 47 ± 3.4 |
| cells with IBU abs(bias) smaller | 133 ± 3.5 | 127 ± 3.7 |

The median per-cell SEs from the 300 toys are:
- SE(bias): OF 0.230%, IBU5 0.231%, IBU10 0.239%;
- SE(var): OF 1.39, IBU5 1.41, IBU10 1.50 %²;
- SE(MSE): OF 1.50, IBU5 1.48, IBU10 1.55 %².

## Population and caveats

**The population** is COV2D's 300 natures per tune, unchanged (`../../../COV2D-DECLARATION.md` §4.2; IBUB-DECLARATION
§1). Each nature draws Flux, 2p2h and the 36 other band endpoints, then Poisson pseudo-data at data size. The graded
truth is the nature's own.
- **The methods** are IBUB's:
  - OmniFold is E_R's production procedure at estimator seed 42;
  - IBU is REF-C2C1's c2, which is E_R's driver with binned IBU in place of OmniFold.
- **It is not the population of C2-EFF's 2.51** (`../../c2-efficiency-20261127/`). That figure comes from Q_R's 300
  three-stream bootstrap draws on the real data, which resample data, signal MC and background MC together and draw no
  systematics. The two spreads measure different things, and this record does not compare them.

**Caveats:**
- **The MC statistics are held out.** The toys do not resample the unfolding's own simulation (COV2D-DECLARATION §4.2,
  "Known difference"). A spread on these toys excludes the simulation-statistics part of either method's variance.
- **The errors are taken before COV2D's surrogates.** They precede the lateral and normalization surrogates (IBUB §2),
  as the npz holds them.
- **KI 85:** the note's quoted 2D statistical block is not coverage-tested, and COVFIX P1 is testing it. A per-cell
  spread here says nothing about whether either method's quoted uncertainty is correct.
- **Medians across cells** are descriptive. The per-cell readings vary, and cells with smaller IBU MSE or SD are a
  minority at K = 10.

**COVFIX:** these toys are listed in COVFIX-DECLARATION.md as "existing" (:556). They are descriptive only and "never
enter a bar or a choice" (:910). This record reads only IBUB's committed per-toy errors on them. It reads nothing of
COVFIX's build or selection data, or of PG's seal. Nothing here went to tune-generator.
