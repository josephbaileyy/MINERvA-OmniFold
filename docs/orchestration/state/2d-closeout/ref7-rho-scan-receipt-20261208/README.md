# Receipt: the 2D result against Ref. [7] under an assumed cross-correlation ρ (2026-12-08)

**Declaration.** `../ref7-rho-scan-20261208/DECLARATION.md` rev 3, bound on main at aac12e20 (#1877). It was designed
by tier3-design.

**Computed by** the fences and windows session (the git author of these commits), on the laptop. The run finished at
2026-12-08T19:16:17Z, in about 15 minutes.

**Order of work.** The code was committed (b9e39f5d) before the real run. The run's output (`run.txt`, `scan.tsv`)
was committed (64c8d2d0) before it was read. The run computes no ρ > 0 value unless every shared control passes. One comment line of `rho_scan.py` was edited after the run, to drop a session label (`pinned at binding (cov2d, 2026-12-08)` became `pinned at binding (2026-12-08)`); no code changed. `git diff b9e39f5d -- rho_scan.py` shows that single line.

**Family C.** C's eligibility was settled by the director's ruling below, before any ρ > 0 value existed.

## Result (section 5's rules; headline: families B and C, our grid, c = 1e-15)

**Family C is eligible and enters section 5.** It passed every gate:
- P1 digests, source identity and G1;
- K4 at 1e-10;
- the output-level check;
- the 10·τ_205 sensitivity, which leaves the headline sets unchanged.

| statistic | grid | cutoff | joint D (both families above the bar) | joint N (both at or below) | joint terminal ρ* |
|---|---|---|---|---|---|
| **shape** | **ours** | **1e-15** | **[0.112, 1.000]** | **[0.000, 0.084]** | **0.112** |
| shape | ours | 1e-10 (sensitivity) | [0.136, 1.000] | [0.000, 0.101] | 0.136 |
| shape | variant (ii) | 1e-15 | [0.373, 1.000] | [0.000, 0.279] | 0.373 |
| shape | variant (ii) | 1e-10 | [0.373, 1.000] | [0.000, 0.278] | 0.373 |
| **rate** | **ours** | **1e-15** | **none** | **[0.000, 1.000]** | **none** |
| rate | ours / (ii) | both | none | [0.000, 1.000] | none |

### Per family (shape, our grid, c = 1e-15)

| family | D_f | N_f |
|---|---|---|
| B | [0.085, 1.000] | [0.000, 0.084] |
| C | [0.112, 1.000] | [0.000, 0.111] |
| B′ (sensitivity) | [0.087, 1.000] | [0.000, 0.086] |

On ρ ∈ [0.085, 0.111], B is above the bar and C is not, so those points are in neither joint set. No point on any
family, grid or cutoff is unavailable.

### What the note may state (section 5)

- **Shape.** "Both families put the shapes above the bar for ρ ≥ 0.112 (our grid), and at or below it for
  ρ ≤ 0.084."
- **Rate.** "Both families put the rates at or below the bar for every ρ in [0, 1]."

This holds for the two declared families on the tested grid. Variant (ii) is an approximation (Q_R applied by
index), and there the shape threshold is 0.373.

p_s and z are model-based diagnostics. Section 5's labelling applies: they are not significances.

### Values at selected points (from `scan.tsv`, c = 1e-15, our grid)

| ρ | B: T_s (r_s 204), p_s | C: T_s, p_s | z (B / C) |
|---|---|---|---|
| 0.000 | 226.33, 0.136 | 226.33, 0.136 | 0.147 / 0.147 |
| 0.084 | 238.18, 0.0507 | 235.17, 0.0663 | 0.153 / 0.153 |
| 0.112 | 242.49, 0.0336 | 238.37, **0.0498** | 0.156 / 0.155 |
| 0.373 | 295.41, 2.9e-5 | 276.49, 5.4e-4 | 0.184 / 0.180 |
| 1.000 | about 1.28e6 (see the note on precision), 0 | 906.66, 3.6e-89 | 0.979 / 0.449 |

C's p_s at ρ* = 0.112 is 0.0498, just under the 0.05 bar; at 0.111 it is not under it. ρ* rests on that point by the
declared rule.

The rate z rises with ρ for every family (a_Eᵀ K0 a_P > 0). Its largest value is 1.49, for B′ at ρ = 1, which stays
under the bar of 2.

### Implied correlations at ρ = 1 (section 3), our grid

| family | per bin: median (min–max) | integrals |
|---|---|---|
| B | 0.894 (0.517–0.963) | 0.978 |
| C | 0.815 (0.407–0.929) | 0.894 |
| B′ | 0.853 (0.233–0.989) | 0.991 |

### Grid-invariant quantities

- a_Eᵀ X_pub / a_Pᵀ X_pub = 1.000229. This is the size of the one-a convention on our grid.
- d = 2.972677e-40 on both grids.
- a_Eᵀ K0 a_P > 0 for every family and grid.

### Sensitivities (information only; in `run.txt`)

- **Placement** (both Jacobians at X_pub, or both at E_R) at ρ = 0, ρ = 1 and ρ*. At ρ = 0 on our grid the declared
  placement gives 226.33; with both at X_pub it gives 179.47, and with both at E_R 161.03.
- **rcond scan** {1e-15, 1e-12, 1e-10, 1e-8, 1e-6} at ρ = 0, 1 and ρ*. At ρ = 0 and ρ*, 1e-15 and 1e-12 agree
  exactly (rank 205/204). At ρ = 1, B and B′ depend strongly on the cutoff: B's T/205 is 137 at 1e-15 and 22 at
  1e-10. C does not: 3.14 and 2.83.
- **10·τ_205** for C: identical sets on both grids and both cutoffs.

**Note on precision near ρ = 1 for B and B′.** At ρ = 1, B's and B′'s shape matrices are nearly singular (T_s about
1e6). Two algebraically identical assembly orders give different values for B:
- 1278315.64 in the scan (precomputed A0 − ρA1);
- 1276626.48 in the placement and rcond blocks (assembled at ρ, then projected).

That is a 0.13% difference, with p_s = 0 either way, so no set is affected. The values of T_s near ρ = 1 for B and B′
are not precise beyond that level. C's values agree in both assembly orders to the printed digits (906.66).


## Director ruling 2026-12-08, K4 for family C

The sequence, in order, all before any ρ > 0 value existed. Rulings are quoted verbatim from the director's
messages.

**1. The original failure.** It came from a controls-only development run of `rho_scan.py` at d0f6dc61, as declared.
All shared controls passed. Family C failed one eligibility gate: K4's "K0 production (eigh) = K0 independent
(scipy.linalg.sqrtm on R)" gave **1.75e-9 against the 1e-10 tolerance**.

The computing session's diagnosis was this. The two syst blocks are rank-deficient: Q_R's V_syst and V_pub's Total − Stat. Each has
63 of 205 correlation eigenvalues at roundoff level (λmin/λmax ≈ −4.9e-17). Both implementations gave exact factors
(F Fᵀ = X to about 1e-14), but they differed by 1.1e-7 (Q syst) and 6.0e-8 (V syst) relative. The full-rank stat
blocks agreed to 7e-15. The computing session held the scan for a ruling, so that C's eligibility would not be settled after B's
ρ > 0 outputs existed.

**2. The director's first ruling (later withdrawn in part):**

> RULING (b), made now, before any ρ > 0 output exists. Record it verbatim in the receipt's README under "Director ruling 2026-12-08, K4 for family C".
> 1. Your diagnosis is accepted. The PSD square root is unique in exact arithmetic, but sqrt is not Lipschitz at 0. With 63 of 205 eigenvalues of each syst block at roundoff level (~1e-17 λmax), any two independent root algorithms differ by ~sqrt(eps) ≈ 1e-8 in the factors. So the 1e-10 K0 tolerance is unattainable for rank-deficient blocks in float64. It is a mis-set tolerance, not a defect in C. The stat blocks (full rank) still agree to 7e-15.
> 2. K4 for C is AMENDED, two parts, both fixed now:
>    (i) K0_C agreement tolerance is 1e-6 relative, about 100·sqrt(eps), for blocks with any correlation eigenvalue below 1e-15·λmax. Full-rank blocks keep 1e-10. Your 1.75e-9 passes.
>    (ii) A new output-level check: at every ρ grid point, compute C's shape and rate χ² with BOTH K0 implementations. They must agree to 1e-6 relative, or C is ineligible. This shows the null-space ambiguity does not reach the outputs. It is a difference check, so read no values to apply it.
> 3. Everything else is as declared: B and B′ as written, the C eligibility gates, the intersection rule, the bars.
> 4. tier3-design (the designer) gets this ruling with a 30-minute objection window. Run after the removal fence work; if tier3 objects before you start, hold.
> Rationale: C is the model-robustness arm that the intersection rule depends on, the amendment is outcome-blind, and it tightens rather than loosens what reaches the note.

**3. tier3-design's objection, sent inside the window (copy to the computing session, verbatim):**

> The flaw: the cross-implementation check (ii) sees only where eigh and sqrtm DIFFER. Both take √ of the same small POSITIVE roundoff eigenvalues of R_syst (λ ≈ 1e-16 gives a ~1e-8 factor component in both), so that shared spurious part of K0 lies in R_syst's 63 near-null modes and (ii) cannot see it. Against M(ρ)'s weakest modes (Q_R and V_pub λmin/λmax about 1e-12, cutoff 1e-15), a ~1e-9 relative artefact in K0 can matter.
> Proposed fix, by the declaration's own §4/G1 (a) rule that |λ| ≤ τ_n·λmax is zero to working precision: set every eigenvalue of each R_X with |λ| ≤ τ_205·λmax (4.6e-13) to 0, positive as well as negative, before √, in both implementations. Use an SVD-based root of that truncated matrix as the independent implementation, because sqrtm is ill-conditioned on singular input. Keep K4 at 1e-10 for every block. Add a sensitivity at 10·τ_205: if D or N changes, C does not enter §5. B is unchanged. The director decides.

**4. The director's final ruling (it replaces amendment (i)):**

> tier3's objection is UPHELD. A check that compares two implementations cannot see an artefact they share, and spurious √(roundoff) components sit in exactly the weak modes where the answer lives. My tolerance amendment (i) is WITHDRAWN. This ruling replaces it; still outcome-blind, with no ρ > 0 output yet.
> Family C, as tier3 proposed:
> 1. In EACH R_X, set every eigenvalue with |λ| ≤ τ_205·λmax (≈4.6e-13; the declaration §4's own "indistinguishable from 0" rule) to 0, positive and negative alike, BEFORE taking the root. Do this in BOTH implementations.
> 2. Production root: eigh-based. Independent root: SVD-based on the same truncated matrix, not sqrtm.
> 3. K4 keeps 1e-10 for EVERY block. If it still fails, C is ineligible as declared; no further amendment.
> 4. Keep the output-level check (C χ² from both K0 must agree to 1e-6 relative at every ρ) as an extra guard.
> 5. Sensitivity: rerun C with the threshold at 10·τ_205. If any headline set D or N changes between the two thresholds, report it, and C does NOT enter §5.
> 6. B and B′ are unchanged.
> Put the whole sequence in the receipt README under "Director ruling 2026-12-08, K4 for family C": the original failure, my first ruling, tier3's objection, and this ruling. Order: the removal fence first, then the scan.

**How the final ruling was implemented** (`rho_lib.py` at b9e39f5d, committed before the real run):

| item | implementation |
|---|---|
| 1. Truncation | `trunc_root_eigh` and `trunc_root_svd` zero every eigenvalue (or singular value) of R_X with \|λ\| ≤ τ_205·λmax, applied only to C's source blocks. In the SVD root, a kept direction whose left and right vectors disagree in sign is a negative eigenvalue, which is a STOP. |
| Zeroed counts | 0 in each stat block, 63 in each syst block. At 10·τ_205, 63 (Q syst) and 64 (V syst). |
| 2. Roots | The production root is eigh-based; the independent root is the SVD of the same R. |
| 3. K4 | 1e-10 for every block. K0_C eigh vs SVD: 3.68e-12, PASS. |
| 4. Output check | At every ρ, both grids and both cutoffs: C's T_s, at equal retained rank, and its rate χ² = d²/v, from both K0. Pass is ≤ 1e-6 relative; a rank mismatch counts as a failure. |
| 5. Sensitivity | C is rerun with K0 at 10·τ_205 (K0 changes by 2.9e-8 relative). "Headline set D or N" is read as the joint D and N, shape and rate, on our grid at c = 1e-15; the other grid and cutoff are printed for information. |
| 6. B and B′ | Untruncated, exactly as declared. |

## Controls (all PASS; `run.txt`)

| id | result |
|---|---|
| K1 | Q_R npz ff66b91d…, references.npz 1b214582…, release ROOT 6c6dce72…, exact |
| P1 (pinned at binding: sha256 of each array's little-endian float64 bytes) | V_stat `stat` 30888e43…, V_syst `universe` 9a24c71b…, V_seed `c08` a77de7b3…, C_run `C_PL` 6701c1bb…; full digests in `rho_scan.py` |
| K1b | 205 bins equal Q_R's cells; pT and p∥ edges as declared; Σa_E = Σa_P = 251.05 (GeV/c)² |
| K2 / K2b | the earlier receipt's 10 values and two ranks, by that receipt's own code: 465.4152700556, 4501.5486, 450.2062188298, 4532.9723, 0.0414, 434.894363, 426.208485, 4033.1671, 3916.7147 (rank 198), 4465.8216 (rank 200) |
| K3 (director-bound) | `np.linalg.pinv(V_pub + Q_R)` gives 193.3040 / 205 = **0.942946**, against the printed \chiCombined 193.30 / 205 = 0.943, the producer's own settings. The scan's ρ = 0 full distance beside it is 0.942946 (rank 205) |
| K4 | every F Fᵀ = X ≤ 2.8e-15. K0 production vs independent: B 1.8e-15 and B′ 3.1e-15 (sqrtm); C 3.7e-12 and C at 10τ 3.7e-12 (SVD root, per the ruling). Source identity: Σ = Q_R exactly; stat + syst = Total |
| G1 | (a) all six source blocks have λmin/λmax ≥ −3.8e-17. (b) Σ_C(1) +3.9e-19 and Σ_C10(1) +4.2e-19, PASS; B and B′ printed |
| K5 / K8 | at every ρ for B, C, C10 and B′ on both grids: PASS |
| K6 | worst \|sample − production\| / SE: B 2.10, B′ 2.08, C 2.45 (bar 5) |
| K7 | (a) best step 1e-3·\|x_j\|: 2.0e-9 (sweep printed); (b) 2.38 SE |
| K7b | worst 2.1e-16 (bar 1e-12) for B, B′ and C, with C's unpaired sources in the block algebra |
| K9 | complement vs ambient form ≤ 5.4e-12 (ours) and 3.0e-10 (ii); R(0) exact |

**Implementation choices the declaration left open:**
- **K6 for C.** The synthetic sources are four Q blocks with spectrum logspace(0, −8, 20)/4 and two V blocks with
  logspace(−1, −9, 20)/2, on independent random bases. Unpaired sources are drawn independently.
- **K7 (b).** x_E = linspace(1, 3, 20), x_P = linspace(2.5, 1.2, 20), a = linspace(0.5, 2, 20), h = 1e-4. These use
  family B's K6 draws.
- **K7b.** It uses its own seed (37). Each Q block is r·rᵀ + 1e-3·I.

## Inputs

These are the same as the earlier diagnostic receipt (`../diag-qr-alone-vs-ref7-20261208/`).
- Q_R npz ff66b91d6d2c574a1786b057ce7566e8ed7184700a45b989fa41ae0eb8cb0295, the committed file with this digest.
- `2d-unfolding/evw2d/references.npz` 1b21458283c06531c9791efdc1e15f9d685d0733e398288a715768d61b612a03.
- The release ROOT `cov_ptpl_minerva_inclusive_6GeV.root` 6c6dce72050bb8f128fab8e286349b250bc60d1c767e162bf15a0f009f3573e3.
  It is not committed; this run used a local verified copy.

**Command:**

```
python3 -I -B rho_scan.py --qr <Q_R npz> --release <release ROOT> --out-tsv scan.tsv > run.txt
```

The environment is in `env.txt`. A run with `--controls-only` stops before the scan.

## Files

| file | contents |
|---|---|
| `rho_lib.py` | the production formulas |
| `rho_scan.py` | controls, gates, scan, sets |
| `run.txt` | the full output |
| `run.rc.txt` | exit status (0) and end time |
| `scan.tsv` | 16,016 rows: family {B, C, C10, Bp} × grid {ours, ii} × cutoff {1e-15, 1e-10} × 1,001 ρ. Columns as declared in section 7; C10 is the 10·τ_205 sensitivity |
| `env.txt` | the versions |
| `SHA256SUMS` | digests for this directory |
