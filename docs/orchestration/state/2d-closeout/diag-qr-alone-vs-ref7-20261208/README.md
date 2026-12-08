# Diagnostic: the adopted 2D result against Ref. [7] with our covariance Q_R alone (2026-12-08)

**Requested by** the director (from director-note, at Joseph's request), 2026-12-08. **Computed by** the fences and windows session (the git author of these commits).

**The question.** How far is the adopted 2D OmniFold result (E_R, DECISION-20261024 adopt-re2-2d-refined) from
Ref. [7], per bin, using our covariance Q_R alone (no V_pub)? The answer has three parts: the normalization and
shape split, the unit-area Jacobian shape, and the normalization-only (rate) term. These are set beside V_pub's
chi2_norm 0.04 and chi2_shape about 435.

**Status.** The plan, the primary inverse and the variant were approved by the director before the receipt was
written. All 13 controls PASS. `run.txt` was committed (3c64f283, then c12a12d4) before it was read.

## Results

On our grid, 205 bins. The primary inverse is the direct inverse (`np.linalg.pinv`, rank 205 of 205). It reproduces
the committed Q_R-only full distance 4501.549 / 205 = 21.959, which is the records' 21.96.

| statistic | Q_R, direct inverse (primary) | Q_R, λ > 1e-10·λmax (sensitivity, rank 198) | V_pub (controls, as committed) |
|---|---|---|---|
| full Δᵀ C⁺ Δ / 205 | **21.9588** (4501.55) | 19.1059 (3916.71) | 2.2703 (465.42) |
| Track B norm | **0.3678** | 0.3350 | 0.04 |
| Track B shape | **4567.36** | 3974.16 | 465.23 |
| Track B cross | −66.18 | −57.78 | 0.15 |
| Jacobian unit-area shape | **4532.97** (/204 = 22.22; V_s rank 204) | 4465.82 (/204 = 21.89; V_s rank 200) | 450.21 (J at X_pub) |
| rate-only | **0.0414** | 0.0414 | 0.0450 (no committed value) |

The σ_tot ratio (E_R over Ref. [7]) on the 205 bins is 1.0098.

**The three scalars.** Track B norm **0.37**, Jacobian shape **4533 (22.2 per degree of freedom)**, rate-only
**0.041**.

**The note's pair.** The note's 0.04 and about 435 were computed on the published edges (regenA E). They are
diagnose_tension.py's Track B split, not the Jacobian form; the Jacobian value there is 426.21.

### Definitions (`qr_alone_vs_ref7.py`)

- **full.** Δ = E_R − X_pub on the 205 bins with diag(StatOnly) > 0. The value is Δᵀ C⁺ Δ.
- **Track B.** This is diagnose_tension.py's normalization-vs-shape block. With u = X_pub / |X_pub|:
  - d_norm = (u·Δ) u and d_shape = Δ − d_norm;
  - each is a quadratic form in C⁺;
  - the cross term 2 d_normᵀ C⁺ d_shape closes the sum to the full value (checked).
- **Jacobian.** This is records Eq. app-shape-jacobian:
  - s = x / (aᵀx), J = (I − s aᵀ) / (aᵀx), V_s = J C Jᵀ;
  - J is at OUR central values (E_R) with a = our cell areas, as specified;
  - Δ_s has a component along V_s's null vector a, which is dropped explicitly, as normalize_xsec_shape.py does (it
    is −3.4e-6);
  - the denominator printed is 204.
- **rate-only.** (a_Eᵀ E − a_Pᵀ X)² / (a_Eᵀ C a_E). These are the two integrals over the 205 bins, each with its own
  cell areas.

### The cross-grid convention (headline)

Q_R lives on our grid. E_R is on our pT edges (0.07 / 0.33 / 0.47), and Ref. [7] is on the release's (0.075 / 0.325 /
0.475). They are matched by bin index, as in every comparison on our edges.

- The full and Track B statistics have no area dependence.
- The Jacobian and rate terms normalize each side by its own cell areas, normalize_xsec_shape.py's convention. That
  producer prints its cross-grid case as "not a note number".

### Variant (ii), secondary: an approximation

This variant uses E_R on the published pT edges (the Tier 1 rerun, references.npz `paper`, the input of the note's
printed numbers). All areas are the release's, so there is no cross-grid area mismatch. Q_R exists only on our edges
<!-- absence-ok: Q_R's producers write our-edge grids only; the published-edge E_R is a central-value rerun without a covariance -->,
so Q_R is applied by bin index. **This is an approximation: Q_R was built for our edges.**

| statistic | direct inverse (rank 205) | 1e-10 (rank 198) | V_pub control (committed) |
|---|---|---|---|
| full / 205 | 19.6740 | 16.8574 | 434.89 / 205 = 2.121 |
| Track B norm / shape / cross | 0.4121 / 4096.60 / −63.84 | 0.3754 / 3510.68 / −55.29 | 0.04 / 434.71 / 0.14 |
| Jacobian shape | 4061.02 (/204 = 19.91) | 3998.48 (/204 = 19.60) | 426.21 |
| rate-only | 0.0414 | 0.0414 | — |

### Sensitivities a reader needs

1. **The cutoff is part of the statistic.** rcond scan, full / 205 on our grid (rank in parentheses):
   - 1e-15: 21.96 (205);
   - 1e-12: 21.96 (205);
   - 1e-10: 19.11 (198);
   - 1e-8: 14.78 (165);
   - 1e-6: 8.15 (118).
   
   Every statistic moves with the cutoff (`run.txt`, last block).
2. **Where J sits dominates the Jacobian form.** This block uses the direct inverse throughout:

   | covariance | grid | J at X_pub | J at E_R |
   |---|---|---|---|
   | V_pub | our grid | 450.21 | 260.84 |
   | V_pub | variant (ii) | 426.21 | 251.10 |
   | Q_R | our grid | 1560.55 | 4532.97 |
   | Q_R | variant (ii) | 1592.82 | 4061.02 |

   J removes exactly the direction of the central value it is evaluated at (J x = 0 for that x). Each covariance's
   largest mode follows its own central value, so the two pairings that match look self-consistent: V_pub with J at
   X_pub (the note's) and Q_R with J at E_R (this spec). The factor of 2–3 between placements shows how much the form
   depends on removing that mode exactly. This is an inference from the numbers above. I have not decomposed it by
   mode.
3. **These statistics are not calibrated.** As the records say, the cross-covariance between our result and Ref. [7]
   is unavailable, so none of these is a calibrated significance.

## Controls (all PASS; `run.txt`)

| control | value here | committed | tolerance |
|---|---|---|---|
| Q_R bytes | ff66b91d… | that directory's SHA256SUMS | exact |
| Q_R's stored central value vs E_R | max relative difference 0 | — | 1e-12 |
| Q_R's cells vs the 205 reported bins (gid order) | equal | — | exact |
| release ROOT bytes | 6c6dce72… | pinned in pv2d/config.json and ibukt/config.json | exact |
| release ROOT vs committed text release | max relative difference 3.5e-3 | — | 5e-3 (the text has 3 significant figures) |
| V_pub full, our edges | 465.4152700556 | 465.41527219152636 (ptmc_score.py C_PUB; regenA old_P1a) | **1e-7 relative**, disclosed below |
| V_pub Track B, our edges | 0.0393 / 465.2274 / 0.1486 | 0.04 / 465.23 / 0.15 (regenA old_P4_tension.log:61-63) | equal at 2 decimals |
| V_pub Jacobian, our edges, J at X_pub | 450.2062 | 450.21 (regenA old_P3_shape.log) | equal at 2 decimals |
| Q_R full, direct inverse | 4501.5486 | 4501.549 (the committed Q_R-only χ² receipt; the records' 21.96) | 1e-6 relative |
| V_pub full, published edges | 434.8944 | 434.89 (regenA e_P1a) | equal at 2 decimals |
| V_pub Track B, published edges | 0.0440 / 434.7059 / 0.1445 | 0.04 / 434.71 / 0.14 (e_P4_tension.log:61-63) | equal at 2 decimals |
| V_pub Jacobian, published edges | 426.2085 | 426.21 (e_P3_shape.log) | equal at 2 decimals |
| Track B closure (norm + shape + cross = full) | equal | — | 1e-8 relative |

**Disclosed loosening.** The V_pub full-distance tolerance was first 1e-9 relative. The value here differs from the
committed one by 4.6e-9 relative. This run reads TMatrixD with uproot, and the producer read it with PyROOT, on a
matrix with condition number about 1e12. The tolerance was loosened to 1e-7 after that first run. The director was
told before the receipt.

**The records' 21.96.** The control reproduces it only with the direct inverse at full rank. At 1e-10·λmax (198
modes) the value is 19.11. records_noteapp_statmethods.tex:84 says "retains 198 modes at 10⁻¹⁰λmax. Its direct
inverse gives 21.96". That is two facts, and the same paragraph says comparisons based on Q_R alone keep the modes
above 1e-10. The director has the inconsistency.

## Inputs

| input | sha256 | where |
|---|---|---|
| Q_R, 205 × 205 (`Q`, with `cells` and `x`) | ff66b91d6d2c574a1786b057ce7566e8ed7184700a45b989fa41ae0eb8cb0295 | the committed npz with this digest; its gunzipped JSON twin is 1e8f073f… |
| E_R, our edges and published edges | 1b21458283c06531c9791efdc1e15f9d685d0733e398288a715768d61b612a03 | `2d-unfolding/evw2d/references.npz`; keys `er` (from xsec.root a5c13fc3…) and `paper` (Tier 1 er.root 5171c7b8…) |
| Ref. [7] central values and V_pub | 6c6dce72050bb8f128fab8e286349b250bc60d1c767e162bf15a0f009f3573e3 | the release ROOT `cov_ptpl_minerva_inclusive_6GeV.root`. It is not committed; this was a local verified copy |
| Ref. [7] text release (cross-check) | — | `2d-unfolding/minerva_paper_anc/data_result_ptpl_2D_minerva_inclusive_6GeV.txt` |

The script checks every digest before reading and writes nothing.

**Command:**

```
python3 -I -B qr_alone_vs_ref7.py --qr <Q_R npz> --release <release ROOT> > run.txt
```

The environment was Python 3.12.2, numpy 1.26.4 and uproot 5.6.2 (`env.txt`), on the laptop, taking seconds. It used
no cluster and no connect.

## Files

| file | contents |
|---|---|
| `qr_alone_vs_ref7.py` | the script |
| `run.txt` | its full output |
| `run.rc.txt` | its exit status (0) |
| `env.txt` | the versions |
| `SHA256SUMS` | digests for this directory |
