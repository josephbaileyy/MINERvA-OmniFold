# REGCOV v1.2 design: a normalization-free contrast for the REGCOV regions (2026-12-05)

**By** limitation-resolver, for the director to bind. **Item:** the director's order of 12-05, after rewrite-helper's
finding about region (a):
- (a)'s f/g_Tune = 1.124 is close to Tune v1's overall shortfall: data over Tune v1 on the whole phase space is about
  1.12–1.13;
- flux carries about two-thirds of each region's variance and is mostly a common normalization;
- so v1.1's regional z mostly measure the shared normalization.

v1.2 divides each region by the full-phase-space total and compares that shape fraction with each prediction's.

**This note fixes the observable, the propagation, the controls and the wording rule before any v1.2 number exists.**
No total, ratio or shape z has been formed. The only things looked at so far are the predictions' support on the fine
grid and the grid itself, never the data (§2).

## 1. Inputs

Everything is local and committed; there is no fetch.
- **v1.1's code and records, unchanged:**
  - `regcov.py`, sha256 `aee4c9cdb684bdaf0069e8eb98418e7dedec3e10b1f16a2a8c37fd8df257dab6`;
  - `crep-2/crep.json`, sha256 `f9f1ac377a9b09727dcda3f798129af860923c00ce1f082a7178620665ad6bc1`: schema regcov/1,
    stage crep, pass true, and its `code_sha256` is regcov.py's sha above;
  - `regions-2/regions.json`, sha256 `5b333635650b120b849da879493596ce5a49f00e3d89c572010a755f4d00c88b`.
- **The inputs regcov.py pins** (`PINS`: S1J, S1F, S1A, S5P, X01, CONS, NUWRO, DP, H2, FLIST). Also the files those pins
  admit: S1's fine products by their FILES.tsv rows, and the 32 fetched files (`fetch/run-1/out-rcf.ugPCte/files/`) by
  `fetch/fetch-list.sha256`. These are the same bytes v1.1 read.

## 2. The observable

- **The total row T** is the fine-cell volume on all 65,856 cells of S5P's `FINE`. So f_T = Σ_f x_f vol_f, the
  integrated cross section over the measured phase space (pT < 4.5 GeV/c, 1.5 ≤ p∥ < 60 GeV/c and every E_avail, q3
  and W bin).
- **Prediction support** (checked on the predictions only, at main `c080b4c8`): Tune v1 and NuWro are both exactly zero
  in the 19 pT–p∥ cells wholly outside θμ < 20°. Both carry the grid's edges. The data central's share of f_T in those
  19 cells is printed by the run, as C-SUPPORT (§5).
- **For each region** R ∈ {(a), (b), (a1), (a2)}, with v1.1's definitions and rows unchanged:
  - **data:** r_R = f_R / f_T;
  - **prediction g:** ρ_R = g_R / g_T, from the same fine file and the same rows.

## 3. The covariance and the propagation

- **The data covariance.** V5 is v1.1's V_field recipe on five rows, (a), (b), (a1), (a2), T. It reuses regcov.py's own
  `blocks_on` and `grouped` on U5 = [v1.1's `region_matrix`; vol]:
  - 50 statistical replicas (ddof 1);
  - 175 universes through MAT `CalcCovMx`, with Flux constraint-weighted;
  - five laterals, with the MINOS X01 rescale;
  - normalization (0.014 f)(0.014 f)ᵀ;
  - the seed block.
  - As in v1.1 there are no inflation, response or run-period terms and no coverage test. The reported covariance has
    no bias term (`regions-2/CAVEAT-NOTE.md`).
  <!-- absence-ok: scoping of this item (the director's 12-05 order), not a claim that a result does not exist -->
- **The ratio's covariance** is first-order (delta-method) propagation, as the director ordered. It includes the
  region–total covariance:
  - J = [diag(1/f_T) | −f_R/f_T²] (4 × 5), and V_r = J V5 Jᵀ;
  - written out, (σ_r/r)² = V_RR/f_R² + V_TT/f_T² − 2 V_RT/(f_R f_T);
  - each group's share is diag(J C_group Jᵀ)/diag(V_r);
  - the normalization group cancels identically, because J f = 0 (see C-NORM).
- **The prediction's finite-simulation covariance** is V_g = (U5 ∘ sumw2) U5ᵀ, which includes the region–total cross
  term. It goes through the same Jacobian built from g, giving V_ρ.
- **z_shape** = (r_R − ρ_R)/√(V_r,RR + V_ρ,RR):
  - against Tune v1 for every region;
  - against NuWro for (a), (a1) and (a2) only. This is the 12-05 definitions ruling, carried over:
    - (b) is excluded because its W ≥ 1.8 edge sits on the differing W definition;
    - for (a) the ratio is no more definition-sensitive than v1.1's printed (a) z: (a) has no W cut, and f_T integrates
      over all W, so NuWro's W definition enters neither term;
    - the θμ difference remains, as in v1.1, small on the GENCMP evidence.
- **Also printed, as context for the text** (none of these enters the wording rule in §6):
  - the double ratio D_R = r_R/ρ_R, that is (f_R/g_R)/(f_T/g_T), with σ_D from V_r and V_ρ treated as independent;
  - f_T, its field-standard σ and group shares, and f_T/g_T;
  - v1.1's normalization-inclusive z for each region, carried from regions-2 and re-derived (C-PREV).
- **Linearization is a stated limit.** The second-order term is O(σ²/f²), about 0.2% of each variance at σ ≈ 4.4%.
  Per-universe ratios would avoid it, but that would need non-linear functionals in place of S1's linear row recipe.
  The director asked for the propagation.
- **The rank.** (a) = (a1) + (a2), so r_a = r_a1 + r_a2 and V_r has rank at most 3. V5 also has rank at most 4.

## 4. The code

- **Where the files go.** A new module `shape/regshape.py`, with tests `shape/test_regshape.py` and launcher
  `shape/run-regshape.sh`. The record goes to `shape/run-1/`.
- **The module imports v1.1's `regcov.py` unchanged.** It checks the import's sha256 against `aee4c9cd…` before
  importing, and calls regcov's own:
  - `Inputs`, so every C-IN check is unchanged;
  - `region_matrix`, `blocks_on`, `grouped` and `stat_list`;
  - `prediction`, for its edge, shape, finiteness and sumw2 checks and g, plus a local cross-term V_g checked against
    regcov's diagonal;
  - `check_crep`.
- **C-REP reuse.** `check_crep(crep-2, f9f1ac37…)` passes only if crep-2 is committed and unmodified, is a passing
  regcov/1 crep record, and was made by these regcov.py bytes from these PINS. Not editing regcov.py is what makes the
  reuse exact.
  - v1.1's follow-up items 1–7 therefore stay in regcov.py as listed (the director: not a v1.2). regshape.py applies
    items 1, 2 and 7 to its own outputs:
    - a diagonal ≥ 0 check before any √;
    - "rank at most";
    - a corrected caveat string with no "bias".
- **Local only.** No network or batch token appears in regshape.py, by the launcher's token-level self-grep (the A0-L
  v2.3 pattern, which skips comments and docstrings).

## 5. Controls (any failure stops the run, rc 3)

- **C-IN:** inherited from `Inputs`, plus the sha256 of regcov.py, crep-2 and regions-2 before they are read.
- **C-REP:** `check_crep` on crep-2, as above.
- **C-REGION:**
  - v1.1's four rows, by regcov's `region_matrix`, which carries its literal cell counts and the (a1) + (a2) = (a)
    check;
  - the T row equals `fine_volume()` exactly;
  - T has 65,856 nonzero cells (a literal), and every region row is ≤ T elementwise.
- **C-PREV (machinery unchanged):** rows (a), (b), (a1), (a2) of the new build reproduce regions-2 to 1e-12 relative:
  - f;
  - the 4 × 4 V_field;
  - every group's diagonal;
  - g and V_g for both predictions;
  - z for both predictions.
  - This shows that the five-row build is v1.1's build with one row added.
- **C-NORM:** diag(J C_norm Jᵀ) ≤ 1e-12 × diag(V_r). A fully correlated fractional scale must cancel exactly in a ratio,
  so this checks the Jacobian independently.
- **C-PSD:** V5 and V_r are symmetric to 1e-12 relative, their diagonals are > 0, and their eigenvalues are
  ≥ −1e-12 λ_max. The eigenvalues and rank are printed, with no repair.
- **C-PRED:** for each prediction, diag(V_g) equals regcov's `prediction()` diagonal to 1e-12 relative, and U5·x equals
  its g exactly.
- **C-SUPPORT (printed, never a stop):** the share of f_T, g_T,Tune and g_T,NuWro in the 19 cells wholly outside
  θμ < 20°.
- **Tests:** each stop is forced on a mutated copy of regshape.py or its inputs, never the live tree.
  - Mutants: the wrong regcov sha, a modified crep record, a T row with a dropped cell, a Jacobian sign flip (caught by
    C-NORM), and a perturbed regions-2.
  - Plus a finite-difference test of the Jacobian on synthetic V and f.

## 6. The wording rule (fixed now, before the result)

The director: the wording follows the shape result only.
- **Recommended criterion:** z_shape against Tune v1 (the prior, in the analysis definitions), with |z_shape| ≥ 2.
  - NuWro's z_shape for (a) is printed beside it and does not decide the wording.
  - z is not a calibrated significance. The field-standard caveat governs it, and the sixteen-cell joint coverage was
    1–14 of 300 toys (`values_fived16.tex:2630-2631`). So 2 is a reporting threshold, not a test level.
- **(a):**
  - "a low-recoil discrepancy" is allowed only if (a)'s z_shape against Tune v1 has |z| ≥ 2, and the sentence then says
    it is in the region's share of the total;
  - otherwise the text says (a)'s excess over Tune v1 is consistent with Tune v1's overall normalization difference
    (f_T/g_T printed), and makes no low-recoil claim.
- **(b):** the same rule, with "a kinematic excess".
- **Unchanged:** never "multinucleon deficit" or "DIS".
- **R11 replaces v1.1's draft.** The proposed sentence goes to the director, then JE, binding to `shape/run-1/` on main.
- **Default, if the director does not rule on the threshold:** 2.

## 7. Price, run and read

- **Price:** 0 node-h. One laptop pass at nice 10 and one thread, gated on load < 12. v1.1's regions stage took about a
  minute.
- **Order:**
  1. Code and tests, with a mutant receipt.
  2. The regshape.py and launcher shas to the director.
  3. On the GO, one run.
  4. The record committed unread.
  5. A one-round two-family read on copied inputs: codex-school2 (gpt-6.2-sol) plus agy (gemini-4-hydrogen-high), or
     Sonnet 5.5 if agy is out.
  6. R11 wording to the director.

**MEASURES:** each region's share of the measured integrated cross section, its field-standard σ with the normalization
cancelled, and its contrast with Tune v1's (and, for (a), NuWro's) share.

**CANNOT AUTHORIZE:** any note text; any change to C_rep,5D or to v1.1's records; any coverage statement.

**NOT CITABLE FOR:** a validated uncertainty; channel identification; the 3D, 4D or purity-subtracted estimators.
