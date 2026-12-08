# Diagnostic: the V_pub rate-only term on the published edges (2026-12-08)

**Requested by** the director, for director-note's Sec. 4/5 push. Joseph chose to print the standard Jacobian shape
χ² and the rate-only term, each covariance at its own spectrum. **Computed by** the fences and windows session (the
git author of these commits). `run.txt` was committed (e8302bc4) before it was read.

## Result

| quantity | value |
|---|---|
| a_P·E (E_R on the published edges, 205 bins) | 3.068738e-38 |
| a_P·X_pub | 3.039011e-38 |
| ratio | 1.009782 |
| a_Pᵀ V_pub a_P | 1.962277e-78 (relative σ of the integral 0.0461) |
| **rate-only (a_P·E − a_P·X_pub)² / (a_Pᵀ V_pub a_P)** | **0.045033** |

The bins are the 205 with diag(StatOnly) > 0. a_P is the release's cell areas (ΔpT·Δp‖). V_pub is the release's
TotalCovariance.

## Controls (`run.txt`, all PASS)

These use the producers' `np.linalg.pinv`, matched at 2 decimals.

| control | value | committed |
|---|---|---|
| full Δᵀ V_pub⁺ Δ | 434.894363 (/205 = 2.121436) | 434.89 / 205 (regenA `e_P1a`) |
| Jacobian unit-area shape, J at X_pub | 426.208485 (/204 = 2.089257) | 426.21 / 204 (regenA `e_P3_shape.log`) |
| Δ_s component along a_P | 3.7e-18 | 0 expected: both shapes use a_P |
| E's axes vs the release's | equal | — |
| reported bins | 205 | — |

## Inputs (each checked by sha256 before reading)

| input | sha256 |
|---|---|
| `2d-unfolding/evw2d/references.npz`, key `paper` (Tier 1 er.root 5171c7b8…, E_R on the published edges) | 1b21458283c06531c9791efdc1e15f9d685d0733e398288a715768d61b612a03 |
| release ROOT `cov_ptpl_minerva_inclusive_6GeV.root` (not committed; a local verified copy, the same pin as pv2d/config.json) | 6c6dce72050bb8f128fab8e286349b250bc60d1c767e162bf15a0f009f3573e3 |

**Command:**

```
python3 -I -B vpub_rate_only_published.py --release <release ROOT> > run.txt
```

The environment was Python 3.12.2, numpy 1.26.4 and uproot 5.6.2 (`env.txt`), on the laptop, taking seconds. It
wrote nothing and used no cluster.

## Files

| file | contents |
|---|---|
| `vpub_rate_only_published.py` | the script |
| `run.txt` | its output |
| `run.rc.txt` | its exit status (0) |
| `env.txt` | the versions |
| `SHA256SUMS` | digests for this directory |
