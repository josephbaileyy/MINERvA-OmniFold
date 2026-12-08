# DECLARATION: the 2D result against Ref. [7] under an assumed cross-correlation ρ (rev 1, 2026-12-08)

**Asked by** the director (from director-note, Joseph's standing OK to improve note clarity), 2026-12-08.
**Designed by** the tier3-design lane. **Computed by** cov2d, after this declaration binds. cov2d holds the Q_R access;
this lane has not read Q_R and needs no Q_R number beyond those in #1874's receipt.

**MEASURES** (once computed): the shape-only and rate-only distances between E_R and Ref. [7], as functions of an
assumed cross-correlation ρ ∈ [0, 1] under two declared cross-covariance models, and the ρ above which each
distance exceeds a nominal bar fixed here. **CANNOT SUPPORT:** a calibrated significance; any statement about the
true cross-covariance; any ρ outside [0, 1]; any model other than the two named here.

## 1. The question and why the model is the result

Note Sec. 5.1, last paragraph of the comparison (sec5_xsec.tex:41), and the records' Comparison statistics and
projections (records_noteapp_statmethods.tex:99-111) say that the distances to Ref. [7] carry no calibrated
significance, because the cross-covariance K between the two results is unavailable:

    Cov(Δ) = Q_R + V_pub − K − Kᵀ            (records Eq. muon-difference-covariance)

The proposal is to replace K by ρ·K0 and scan ρ, as the muon-quadrant comparison does with r·S₁₆^{1/2}S₂D^{1/2}
(records_r05_sixteen.tex:193, records_noteapp_supplementary.tex:188).

The model K0 decides the answer, for a reason visible in committed numbers. The full distance per bin is 2.27 with
V_pub alone (\chiPaperOurEdges, values.tex:49) and 21.96 with Q_R alone (#1874, run.txt: 4501.5486 / 205). With
their sum it is 0.943 (\chiCombined, values.tex:53). The sum is far better conditioned than either term: each
matrix supplies variance in the other's weakest directions. A cross term subtracts variance, and the distance at
ρ > 0 is set mostly by what K0 does in those directions. So K0 is declared before anything is computed, and the
conclusion is stated only where the two declared models agree (§5).

## 2. Inputs

| input | sha256 | where |
|---|---|---|
| Q_R, 205 × 205 (`Q`, `cells`, `x`) | ff66b91d6d2c574a1786b057ce7566e8ed7184700a45b989fa41ae0eb8cb0295 | as in #1874 |
| E_R, our edges (`er`) and published edges (`paper`) | 1b21458283c06531c9791efdc1e15f9d685d0733e398288a715768d61b612a03 | `2d-unfolding/evw2d/references.npz` |
| Ref. [7] central values, `TotalCovariance`, `StatOnlyCovariance` | 6c6dce72050bb8f128fab8e286349b250bc60d1c767e162bf15a0f009f3573e3 | the release ROOT, as in #1874 |
| Ref. [7] flux and muon-energy-scale covariances (3 significant figures) | git blob of each file at the binding commit | `2d-unfolding/minerva_paper_anc/cov_ptpl_minerva_inclusive_6GeV_{flux,energyscale}.txt` |
| Q_R's source terms V_stat, V_syst, V_seed, C_run (records Eq. muon-covariance-block-sum) | **cov2d pins at binding** | cov2d's store |
| Q_R's flux band and its MINOS + MINERvA muon-energy-scale bands, as covariances | **cov2d pins at binding, if stored** | cov2d's store |

The bins are #1874's: the 205 with diag(StatOnly) > 0, in Q_R's `cells` order, with Q_R's stored central value equal
to E_R (#1874's control).

**Premise P1 (cov2d confirms at binding, with digests):** V_stat, V_syst, V_seed and C_run are stored as separate
205 × 205 matrices, and their sum equals Q_R to 1e-10 relative (Frobenius). If they are not stored, model C (§3)
is a named omission and §5's bracket is not available. The scan then reports model B alone, labelled as one model.
**Premise P2 (optional):** the flux and muon-energy-scale bands are stored separately. If they are not, the
four-source sensitivity C4 (§3) is a named omission. Nothing else changes.

## 3. Cross-covariance models

Throughout, D_X = diag(σ_X) and R_X = D_X⁻¹ X D_X⁻¹ is the correlation matrix of covariance X, and M^{1/2} is the
symmetric PSD square root (eigh, eigenvalues ≥ 0).

**PSD lemma.** If F_Q F_Qᵀ = Q and F_V F_Vᵀ = V, then K0 = F_Q F_Vᵀ keeps the joint covariance
[[Q, ρK0], [ρK0ᵀ, V]] PSD for every ρ ∈ [0, 1]. The joint covariance is (1 − ρ)·blockdiag(Q, V) + ρ·GGᵀ with
G = [F_Q; F_V]. Every Cov(Δ) and Cov(Δ_s) below is a linear map of that joint covariance, so it is PSD too. A sum of
such terms over sources, with unpaired sources left uncorrelated, is PSD for the same reason. Each model below is of
this form, except A.

| model | K0 | assumes | PSD on ρ ∈ [0, 1] |
|---|---|---|---|
| **A** (considered, not run) | D_Q R D_V, R a fixed correlation matrix (R = I: bin-by-bin) | each bin of ours correlates with the same bin of theirs (R = I), whatever each result's own correlations | **No, not by construction.** The joint is PSD iff ρ ≤ 1/‖Q^{-1/2} D_Q R D_V V^{-1/2}‖₂. With R = I, the norm is set by the smallest modes of both matrices, which are where the statistic lives. Not run, because its admissible range is itself a property of those modes. |
| **B** (primary) | D_Q R_Q^{1/2} R_V^{1/2} D_V | at ρ = 1 both results are driven by one common standard-normal vector through their own correlation roots. Source-blind. | Yes (lemma, F = D R^{1/2}) |
| **B′** (sensitivity) | Q^{1/2} V^{1/2} | the quadrant comparison's literal form, applied to the densities | Yes (lemma) |
| **C** (bracket partner) | F_{Q,stat}F_{V,stat}ᵀ + F_{Q,syst}F_{V,syst}ᵀ, with F_X = D_X R_X^{1/2} per source; V_pub's stat = `StatOnlyCovariance`, its syst = `TotalCovariance` − `StatOnlyCovariance` (ROOT, full precision); Q_R's stat = V_stat, syst = V_syst; V_seed and C_run unpaired | shared data fluctuations correlate only with each other, and shared systematics only with each other; our training-seed and run-period terms have no counterpart in Ref. [7] | Yes, if V_pub's syst block is PSD at ROOT precision (gate G1). The text release's Total − Stat has 59 negative eigenvalues, the most negative −1.7e-8·λmax. That is the text's 3-figure rounding, measured by this lane on the public text files. G1 decides at ROOT precision. |
| **C4** (sensitivity, if P2) | as C, with syst split into flux, muon energy scale, and the rest; V_pub's flux and energy scale from the text files | as C, per source | **No, not by construction**: the text flux and energy-scale blocks have negative modes (−1.5e-8 and −3.3e-8·λmax; 74 and 102 of them), so their roots are clipped, and the joint's PSD is checked numerically at every ρ (gate G2). Reported only on the ρ range where G2 passes. |

**Why B is primary.** B needs no input beyond #1874's. It is PSD by construction, and it is invariant under any
per-bin rescaling applied to both results: densities and cell integrals give the same K0 up to that rescaling. B′
is not invariant: it changes with that choice, so it is a sensitivity only. That dependence matters little for
four quadrant sums in one unit, but here bin areas span orders of magnitude.

**Why C is the partner.** B pairs directions by their correlation structure alone. C pairs them by physical source.
Where B and C agree, the conclusion does not hinge on that choice.

**Reading ρ.** ρ is a family parameter, not a per-bin correlation. For each model the scan reports the implied
correlation of bin i at ρ = 1, (K0)_ii / (σ_Q,i σ_V,i) (median, minimum, maximum), and the implied correlation of
the two integrals at ρ = 1, a_Eᵀ K0 a_P / (a_Eᵀ Q a_E · a_Pᵀ V a_P)^{1/2}. This follows the quadrant comparison's
"implied correlation" (records_noteapp_supplementary.tex:188).

## 4. Statistics

**Grid.** Primary: our grid. E_R is on our pT edges (0.07 / 0.33 / 0.47) and Q_R is native there. V_pub and X_pub
are matched by bin index, as in every comparison on our edges (note Sec. 5.1: "comparisons that include
uncertainties use that grid"). K0 is matched the same way. Secondary: #1874's variant (ii), with E_R on the
published edges (`paper`), all areas the release's, and Q_R applied by index. **This is an approximation**,
because Q_R was built for our edges.

**ρ grid.** ρ_k = k / 1000, k = 0 … 1000. Every statistic is read at every point.

**Inverse and cutoff.** M⁺ is the eigen pseudoinverse of (M + Mᵀ)/2, keeping λ > c·λmax:
- primary c = 1e-15, the records' convention for the comparison with Ref. [7] (records_noteapp_statmethods.tex:77),
  which is np.linalg.pinv's default and the one #1874's V_pub controls used;
- sensitivity c = 1e-10, and #1874's rcond scan {1e-15, 1e-12, 1e-10, 1e-8, 1e-6} at ρ ∈ {0, ρ*, 1}.

At every ρ the retained rank r(ρ) is printed. An eigenvalue below −c·λmax is a STOP for models B, B′ and C, because
the lemma says it cannot occur. For C4 it marks that ρ as outside G2's range.

**Full (context and control only).** T(ρ) = Δᵀ M(ρ)⁺ Δ, with Δ = E_R − X_pub and
M(ρ) = Q + V − ρ(K0 + K0ᵀ).

**Shape-only (records Eq. app-shape-jacobian, placement as Joseph chose).** Each covariance is propagated at its own
spectrum: J_E = J(E_R; a) for ours and J_P = J(X_pub; a) for Ref. [7], with J(x; a) = (I − s aᵀ)/(aᵀx) and
s = x/(aᵀx). For the difference of the two shapes, the delta method gives

    M_s(ρ) = J_E Q J_Eᵀ + J_P V J_Pᵀ − ρ (J_E K0 J_Pᵀ + J_P K0ᵀ J_Eᵀ),    Δ_s = s(E_R) − s(X_pub).

This placement extends to the combined form with no further choice: the cross term carries J_E on our side and J_P on
theirs. Two flags for the reader:
- **One area vector.** If each side is normalized by its own areas, as #1874 did, a_Eᵀ J_E = 0 and a_Pᵀ J_P = 0
  with a_E ≠ a_P. Then M_s has no exact null vector, only a near-null one, and Δ_s has a component along it
  (a_Eᵀ s_P − 1 ≠ 0), which the 1e-15 cutoff would keep and could weight heavily. So both shapes use **one** a:
  a = a_E on our grid (X_pub normalized with our cell areas, consistent with matching by index) and a = a_P in
  variant (ii). Then a is an exact null vector of M_s and aᵀΔ_s = 0. The statistic is evaluated in the fixed
  204-dimensional orthonormal complement B of a (computed once):
  T_s(ρ) = (BᵀΔ_s)ᵀ (Bᵀ M_s B)⁺ (BᵀΔ_s), with rank r_s(ρ) ≤ 204. The size of the convention gap,
  a_Eᵀ X_pub / a_Pᵀ X_pub, is printed.
- **Placement sensitivity.** #1874 found the placement worth a factor of 2–3 for Q_R alone (1560.55 at X_pub vs
  4532.97 at E_R). The scan also reports T_s with both J at X_pub and both at E_R, at ρ ∈ {0, ρ*_s, 1}, for
  information.

**Rate-only.** These are the two physical integrals, each with its own cell areas (#1874's definition), on our grid:

    R(ρ) = (a_Eᵀ E_R − a_Pᵀ X_pub)² / (a_Eᵀ Q a_E + a_Pᵀ V a_P − 2ρ a_Eᵀ K0 a_P),    z(ρ) = R(ρ)^{1/2}.

In variant (ii), both use a_P. If the denominator is ≤ 0 at any ρ, that is a STOP for B, B′ and C (the lemma
excludes it).

## 5. Rules, fixed before any ρ > 0 value is computed

- **Shape.** p_s(ρ) = P(χ²_{r_s(ρ)} ≥ T_s(ρ)) is a nominal tail probability. The shapes "disagree at ρ" iff
  p_s(ρ) < 0.05, the quadrant rule's level (records_r05_sixteen.tex:250).
  ρ*_s = the smallest grid ρ_k such that the shapes disagree at every ρ_j ≥ ρ_k. If that holds from k = 0, the result
  is "disagree at every ρ". If p_s(1) ≥ 0.05, the result is "none".
  T_s(ρ) is convex in ρ wherever M_s(ρ) is full rank on the complement, but it need not be monotone, and rank changes can produce steps.
  So the full set {ρ_k : disagree} is printed as intervals. If it is not one upper interval, the note says so.
- **Rate.** The rate is one difference, so it uses the quadrant comparison's rule for one difference
  (records_r05_sixteen.tex:233): disagree at ρ iff z(ρ) > 2. ρ*_rate is defined like ρ*_s.
- **The bracket.** For the note, "the shapes still disagree above ρ*" may be stated only with
  ρ* = max(ρ*_s(B), ρ*_s(C)), and "agree below" only with min(ρ*_s(B), ρ*_s(C)). Under P1's omission, the
  statement is "under the model B" only. B′ and C4 are sensitivities and enter no statement.
- **Labelling.** p_s and z are conditional on the model being the true cross-covariance, Gaussian errors, and both
  covariances being exact. Q_R is estimated from finite ensembles (300 bootstrap replicas; the universe term retains
  138 of 205 modes, records_noteapp_statmethods.tex:84). A χ² bar on an estimated covariance is anti-conservative
  (Hotelling). So p_s locates ρ* by a fixed rule and is not a significance. This keeps the note's statement that
  the distances carry no goodness-of-fit probability (sec5_xsec.tex:41).

## 6. Controls (all PASS before any ρ > 0 output is read)

| id | control | target | tolerance |
|---|---|---|---|
| K1 | input digests | §2 | exact |
| K2 | #1874's values, same code, each covariance alone, #1874's own-area convention: V_pub full; Q_R full; V_pub Jacobian (J at X_pub); Q_R Jacobian (J at E_R); Q_R rate | 465.4152700556; 4501.5486; 450.21; 4532.97; 0.0414 (#1874 run.txt) | 1e-7 rel; 1e-6 rel; 2 dp; 2 dp; 4 dp |
| K3 | ρ = 0 full with Q_R + V_pub, per bin | the committed combined value for E_R / Q_R ff66b91d. **Open:** values.tex:53 prints 0.943, and its comment names "RE-2 E_R/Q_R 0.929" (ledger row m-chiCombined). cov2d names the ledger row and value it reproduces before running, and the director rules which one binds. | 3 dp |
| K4 | factors: F_X F_Xᵀ = X for every factor used; for C, V_stat + V_syst + V_seed + C_run = Q_R | — | 1e-10 rel (Frobenius) |
| K5 | PSD at every ρ for B, B′ and C: λmin(M(ρ)), λmin(M_s(ρ)) ≥ −c·λmax, and the rate denominator > 0 | lemma | as stated |
| K6 | Cov(Δ) sign and form: simulate 2 × 10⁵ joint draws from [[Q, ρK0], [ρK0ᵀ, V]] at ρ = 0.6 for model B, with synthetic Q and V (random, condition ~1e8, n = 20) | sample Cov(Δ) = M(0.6) | 5 MC standard errors per entry |
| K7 | delta-method shape: the same synthetic draws scaled by 1e-4, through the exact normalization x / aᵀx | sample Cov(Δ_s) = M_s(0.6) | 5 MC standard errors |
| K8 | null direction: aᵀ M_s(ρ) = 0 and aᵀ Δ_s = 0 | — | 1e-12 relative to ‖M_s‖, ‖Δ_s‖ |
| G1 | V_pub `TotalCovariance` − `StatOnlyCovariance` is PSD at ROOT precision (λmin ≥ −1e-15·λmax) | gate for C | if it fails: C is run with clipped roots under G2's numerical rule and reported with its admissible range |
| G2 | C4: joint PSD at each ρ (λmin ≥ −1e-12·λmax of the 410 × 410 joint) | — | outside its range C4 is not read |

## 7. Outputs (cov2d's receipt)

For each model {B, B′, C, C4 if P2} × grid {ours, variant (ii)} × cutoff {1e-15, 1e-10}, these are printed at all
1,001 points:
- ρ, r(ρ), T(ρ)/205, r_s(ρ), T_s(ρ), T_s/r_s, p_s, R(ρ), z(ρ);
- the intervals, ρ*_s and ρ*_rate;
- the implied correlations (§3);
- the convention gap (§4);
- the placement sensitivity (§4);
- the rcond scan at ρ ∈ {0, ρ*, 1}.

The headline rows are model B and C, our grid, c = 1e-15. A figure of T_s/r_s against ρ for B and C is optional,
for the note lane to request. It is not declared here.

## 8. Estimate (hours)

- (a) Machine: under 0.5 h on the laptop. Basis, measured here: one 205 × 205 eigh takes 33 ms on this laptop. Eight
  readings × 1,001 points × about 3 decompositions is about 13 minutes, plus the controls and K6-K7's synthetic
  draws.
- (b) Lane-hours of gates, my estimate, not measured:
  - this declaration's one full read, codex-school2: about 1 h wall;
  - dispositions: 0.5 h;
  - cov2d's script, tests and receipt: 2–3 h. #1874, a similar script with 13 controls, shows commits over 6 minutes
    of one session, but its start time is not in the record;
  - PR and merge: median 0.7 h for a receipts PR (12-07 log).
- (c) Waiting on Joseph: none for the computation. The director rules K3 and binds the declaration. The note text
  follows later under the standing OK.

Total, about 4–5 lane-hours plus under 0.5 h of machine.
