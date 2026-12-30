# Closure results at 139.57 MeV, repeated with version 2's new covariance

tier3-design, 28 December 2026. **PRELIMINARY,** until version 2 is released. Simulated data only, and version 2's uncertainties. Nothing was unfolded again.

**What is new is only the uncertainty.** The errors left after unfolding, their standard errors and all limits are those of the earlier records (`../RESULT*.md`, `../binned-ibu/`, `../../closure139-20261222/`, `../../true-weights-139-20261225/`). The new covariance is in `docs/orchestration/state/v2-5d-own-weights-20261227/`. It differs from the covariance of 22 December in the flux and interaction parts and in the scaling made from them. Every count ran once with the scaling, which the note uses, and once without it, from main `5cb36648a21f8fb72a98adda05c5b5101cf5f245`.

## Outcome

- **No verdict changes with the new covariance.**
- **One verdict depends on the scaling, as before:** the q3 tilt. Without the scaling the shift is larger than our uncertainty allows (probability 3.3 × 10⁻⁵, limit 0.01). With it, the shift is within (0.18).
- **The GiBUU hybrid still fails,** with and without the scaling. Only the cells R02 and R06 are beyond twice the uncertainty. With the scaling and the full uncertainty, their shifts are 2.5 and 3.7 times the uncertainty. In the test itself, which leaves out the term made from this same model, they are 3.9 and 3.8 times.

Sixteen cells. As the rules say, a truth that is also a model of the uncertainty is tested without its own term. Chi2 and probability with the new covariance (that of 22 December in brackets):

| truth | without the scaling | with it | verdict without / with |
|---|---|---|---|
| no change | 0.00, 1.0 (same) | 0.00, 1.0 (same) | within / within |
| q3 tilt | 49.04, 3.3e-5 (57.01, 1.7e-6) | 21.04, 0.18 (22.94, 0.12) | **exceeds / within** |
| MINERvA Tune v1 | 0.00, 1.0 (same) | 0.00, 1.0 (same) | within / within |
| GENIE | 12.21, 0.73 (14.31, 0.58) | 5.32, 0.99 (5.85, 0.99) | within / within |
| GENIE with MEC | 11.74, 0.76 (13.78, 0.62) | 4.47, 1.0 (5.16, 0.99) | within / within |
| NuWro | 27.56, 0.036 (28.98, 0.024) | 13.02, 0.67 (14.54, 0.56) | within / within |
| GiBUU hybrid | 194.94, 8.3e-33 (231.07, 3.9e-40) | 89.49, 3.1e-12 (109.24, 6.2e-16) | **exceeds / exceeds** |
| GiBUU ratio in E_avail | 24.07, 0.088 (22.66, 0.12) | 12.20, 0.73 (11.30, 0.79) | within / within |
| W1 | 3.50, 1.0 (3.61, 1.0) | 1.90, 1.0 (1.82, 1.0) | within / within |
| W2 | 0.47, 1.0 (0.62, 1.0) | 0.20, 1.0 (0.26, 1.0) | within / within |
| W3 | 24.25, 0.084 (25.04, 0.069) | 14.36, 0.57 (13.19, 0.66) | within / within |
| closure_nuwro (one file) | 7.49, 0.96 (8.68, 0.93) | 4.05, 1.0 (4.60, 1.0) | within / within |

**True weights:** the readings of section 4 use no covariance and are the same. The chi2 beside them changes in 22 rows, and none crosses a limit.

**Counts of bins, 135 MeV closure files** (all that Sec. 5.2 of the note prints stay, with the scaling and without it):

- The four outlined bins are the same; `models-*-marks.json.txt` has the bytes of `../marks.json`.
- Counts that change but aren't printed: for the q3 tilt, counted relative to the unfolded cross section, 3 of 34 bins in (E_avail, q3) are beyond twice the uncertainty, not 2 (the third at 2.02). In (E_avail, W), 8 bins are beyond the uncertainty, not 9.
- Without the scaling, W3 in the sixteen cells goes from "covered" to "normal" by the count fixed beforehand, and a few counts beyond one uncertainty go up by one.
- The check of the changed pion mass in the prior is unchanged with the scaling. Without it, one number goes from 0.39 to 0.40.

**Binned IBU in the hadronic spectra** (`ibu-pairs-*`): for NuWro and the GiBUU hybrid, 20 bins are off by more than twice the uncertainty with OmniFold. In 17 of them binned IBU is off by more than twice as well, as before.

**Joint cells with the added features:** with the feature in E_avail, OmniFold's error is above the uncertainty in the same two cells as before. The largest is 1.74 times the uncertainty (1.76 without the scaling, 1.75 before).

## Files

Files ending in `.json.txt` are the programs' JSON output, unchanged, under another name so that the paths and sums in a finished record aren't taken for a live binding.

| files | program |
|---|---|
| `tilt.*`, `generators.*`, `shapes.*` | the grade program of `../../closure139-20261222/` |
| `true-weights.*` | the reader of `../../true-weights-139-20261225/` |
| `models-scaled-*`, `models-unscaled-*` | `../repeat/repeat.py`, which starts the programs of `..` |
| `ibu-pairs-*` | `ibu2_again.py`, here |
| `joint-cells-*` | `joint_vs_uncertainty.py`, here |

- **`joint-cells-*` are not complete:** the lines for binned IBU were taken out. They come later.
- The list of inputs that `repeat.py` writes (`RUN.json`) isn't here because it holds only paths on this machine and sums. The projections have the sha256 `704122b1cdc9e5e9e5f0912e92eeceee9290e419ff6bf1b3cfda8b848a4e85f7` (with the scaling) and `b88eeb2d459de545ef9101f8a8f0e32babf00876905d9760f2303d58daf80112` (without).

## Second calculation

`review` recalculated these results with programs of its own, on 28 December: the twelve grades, the true weights, the counts of bins, the outlined bins, the check of the prior and OmniFold's joint cells. **Everything it compared agrees.** Its first start for the q3 tilt stopped before it used the new covariance, because a comparison with the older result expected a verdict that two of the old grades don't have. The director allowed a second one with that line changed.

## What this doesn't show

- Anything about the method's error itself. Only the uncertainty beside it changed.
- That the uncertainties cover the truth. A shift that is "within" can still be a real bias.
- Closure with version 2's data or with truths that weren't tested.
