# Tests I2 and I3: result

science, 24 December 2026. PRELIMINARY. `review` confirmed both readings. Rules: I23-RULES.md (9f9b1021…). Program: i23.py (e2a0de24…). One run each. Simulated data with known truths, present settings. No conclusion about the choice of the estimator.

## Answer
- **I2, five observables: for simulated counts with known truths and our present settings, whether more iterations help depends on the truth,** in both sets. From 5 to 20 iterations, the misfit from the cells falls by about 35 to 50% for two truths, less for `w3`, and hardly for `q3`. It doesn't halve for any truth.
- **I3, muon bins: can't tell.** OmniFold keeps a little more of the simulation than IBU after the same five iterations for three of the four truths; for `tilt` the difference is only 2 uncertainties. No difference reaches 0.05, my limit for "lags".

## I2: misfit from the cells, X
**Sixteen cells** (fits up to 36)
| truth | 0 | 1 | 2 | 5 | 10 | 20 | last | X(20)/X(5) |
|---|---|---|---|---|---|---|---|---|
| `w3` | 6947 | 837 | 412 | 245 | 240 | 228 | 228 (200) | 0.93 |
| `gibuu` | 18627 | 1374 | 462 | 221 | 179 | 132 | 82 (40) | 0.60 |
| `q3` | 38133 | 2481 | 997 | 788 | 792 | 795 | 804 (30) | 1.01 |
| `w1` | 4364 | 420 | 122 | 48 | 38 | 29 | 20 (40) | 0.61 |

**E_avail × W** (fits up to 71; the rules say 72.0, the program used 70.7 for 41 bins, and no reading depends on it)
| truth | 0 | 1 | 2 | 5 | 10 | 20 | last | X(20)/X(5) |
|---|---|---|---|---|---|---|---|---|
| `w3` | 20199 | 5023 | 2080 | 855 | 674 | 620 | 707 (200) | 0.72 |
| `gibuu` | 75207 | 6879 | 2201 | 1058 | 877 | 693 | 479 (40) | 0.66 |
| `w1` | 20080 | 3645 | 1408 | 562 | 405 | 296 | 186 (40) | 0.53 |
| `q3` (left out by the rules) | 0 | 4599 | 4518 | 4474 | 4346 | 4233 | 4226 (30) | |

- **`gibuu` is a made-up truth here, not GiBUU as we know it now.** It was made from the older GiBUU ratio file, from before the flux fix (KNOWN_ISSUES 83; found by tier3-design on 24 December). As a known truth it stays valid, and so does the unfolding of it.
- **After five iterations no truth fits in either set.** After 20, only `w1` fits, and only in the sixteen cells.
- **`q3` doesn't change E_avail × W at all, but the unfolding does:** the misfit there goes from 0 to about 4500 in the first iteration and stays.
- **`q3` was half known beforehand** (gbdt/REPORT.md, E6). The reading doesn't depend on it: with the other three alone, both sets still say "depends on the truth".
- **E6 used 10,499 fine cells and weights per event,** X uses the wide cells. A different size of the change isn't a contradiction.
- Half of X means only 30% less misfit. X is a lower estimate, because the truth's own shape inside a cell is left out.

## I3: share of the simulation left over, ρ
| truth | OmniFold, 5 | IBU, 5 | IBU, 10 | OmniFold − IBU after 5 | share of the errors described (OmniFold / IBU 5 / IBU 10) |
|---|---|---|---|---|---|
| `genie_mec` | 0.139 | 0.091 | 0.074 | 0.048 ± 0.006 | 14% / 9% / 7% |
| `nuwro` | 0.057 | 0.043 | 0.034 | 0.014 ± 0.002 | 6% / 4% / 3% |
| `bump` | 0.017 | −0.013 | −0.018 | 0.029 ± 0.003 | 4% / 1% / 2% |
| `tilt` | 0.003 | −0.005 | −0.006 | 0.008 ± 0.004 | 1% / 0% / 0% |

- The difference is more than 3 uncertainties for three truths, and 2 for `tilt`. But no truth reaches the 0.05 that I had set. The rules therefore give neither "lags" nor "no sign". `genie_mec` is just below the limit; I don't move the limit.
- **ρ describes at most 14% of the errors.** So most of the errors here are not "still partly at the simulation".

## Controls
All passed: the simulated signal is T1h's (to 10⁻¹³), the unchanged simulation stays at X = 0, and IBU after 10 iterations keeps no more than after 5.

## What this means for Joseph's two questions
1. **More than five iterations:** with known truths, it helped some and hardly others. What it does with our own data is open until after the choice.
2. **Why OmniFold misses 36 muon bins:** the small extra share of the simulation points the same way as I1, but these tests can't show that it is the reason. I4 is the test for that.

## What it can't show
Our own data; what more iterations cost in noise (I2 has none); whether fewer missed counts means being closer to the truth. In I3 the inputs differ a little: cleaned counts for OmniFold, a plain subtraction for IBU.
