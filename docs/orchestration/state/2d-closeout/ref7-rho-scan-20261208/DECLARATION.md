# DECLARATION: the 2D result against Ref. [7] under an assumed cross-correlation ρ (rev 3, 2026-12-08)

**Asked by** the director (from director-note, under Joseph's standing OK to improve note clarity), 2026-12-08.
**Designed by** the tier3-design lane. **Computed by** cov2d, after this declaration binds. cov2d holds the Q_R access;
this lane has not read Q_R and uses no Q_R number beyond those in #1874's receipt.

**Rev 2** answers rev 1's one full read (codex-school2, gpt-6.2-sol, REVISE: 3 BLOCKER, 5 MAJOR, 5 MINOR). Each
finding's disposition is in `DISPOSITIONS-rev1-read.md` beside this file. Under the review cap, the three BLOCKER
fixes get one delta read and nothing else is re-read.

**Rev 3** answers that delta read (codex-school2, gpt-6.2-sol: BLOCKERs 1 and 3 RESOLVED, BLOCKER 2 NOT RESOLVED, and
two new BLOCKERs introduced by the fixes). The dispositions are in `DISPOSITIONS-rev2-delta-read.md`. Rev 3 is the
last revision the review cap allows.

**MEASURES** (once computed): the shape-only and rate-only distances between E_R and Ref. [7], as functions of an
assumed cross-correlation ρ ∈ [0, 1] under two declared cross-covariance families, and the grid sets on which both
families put each distance above, or not above, a nominal bar fixed here.
**CANNOT SUPPORT:** a calibrated significance; any statement about the true cross-covariance; any ρ outside [0, 1]
or between grid points; any family other than the two headline ones.

## 1. The question, and why the model matters

Note Sec. 5.1 (sec5_xsec.tex:41) and the records' Comparison statistics and projections
(records_noteapp_statmethods.tex:99-111) say that the distances to Ref. [7] carry no calibrated significance, because
the cross-covariance K between the two results is unavailable:

    Cov(Δ) = Q_R + V_pub − K − Kᵀ            (records Eq. muon-difference-covariance)

The proposal is to replace K by ρ·K0 and scan ρ, as the muon-quadrant comparison does for its unpaired terms with
r·S₁₆^{1/2}S₂D^{1/2} (records_r05_sixteen.tex:193; records_noteapp_supplementary.tex:188).

The model K0 can decide the answer. The full distance per bin on our grid is 2.27 with V_pub alone
(\chiPaperOurEdges, values.tex:49) and 21.96 with Q_R alone (#1874 run.txt: 4501.5486 / 205). values.tex:53 prints
0.943 for their sum, and its comment gives 0.929 for the RE-2 E_R/Q_R row. Which value belongs to this declaration's
inputs is K3's open question (§6). Either value is below both separate distances. This lane reads that as the sum
being better conditioned than either term, each matrix supplying variance where the other is weak. That is an
inference from three scalars, not a measured condition number. If it holds, the cross term subtracts variance in
exactly those directions, and the scan's answer depends on what K0 does there. So two structurally different
families are declared before anything is computed, and the note states only what both support (§5).

## 2. Inputs

| input | sha256 | where |
|---|---|---|
| Q_R, 205 × 205 (`Q`, `cells`, `x`) | ff66b91d6d2c574a1786b057ce7566e8ed7184700a45b989fa41ae0eb8cb0295 | as in #1874 |
| E_R, our edges (`er`) and published edges (`paper`) | 1b21458283c06531c9791efdc1e15f9d685d0733e398288a715768d61b612a03 | `2d-unfolding/evw2d/references.npz` |
| Ref. [7] central values, `TotalCovariance`, `StatOnlyCovariance` | 6c6dce72050bb8f128fab8e286349b250bc60d1c767e162bf15a0f009f3573e3 | the release ROOT, as in #1874 |
| Q_R's source terms V_stat, V_syst, V_seed, C_run (records Eq. muon-covariance-block-sum, records_r11_trim.tex:213-218) | **cov2d pins each at binding** | cov2d's store |

The bins are #1874's: the 205 with diag(StatOnly) > 0, in Q_R's `cells` order. Q_R's stored central value equals E_R
(#1874's control). A missing or mismatched **shared** input (Q_R, E_R, the release ROOT) is a STOP for the whole
scan. P1's four matrices are inputs of family C only: their absence or a digest mismatch makes C ineligible (§3), and
the scan continues with B.

**Premise P1** (cov2d confirms at binding, with digests): V_stat, V_syst, V_seed and C_run are stored as separate
205 × 205 matrices whose sum is Q_R (K4). If P1 fails, family C is ineligible (§3), and §5 states its results
"under family B" only.

## 3. Cross-covariance families

D_X = diag(σ_X) is the diagonal of standard deviations of a covariance X, and R_X = D_X⁺ X D_X⁺ is its correlation
matrix on the support σ > 0, with zero rows and columns elsewhere. M^{1/2} is the symmetric PSD square root (eigh).
F_X = D_X R_X^{1/2} is then a factor of X, F_X F_Xᵀ = X, when X is PSD.

**PSD lemma.** Let F_Q F_Qᵀ = Q and F_V F_Vᵀ = V hold exactly, and set K0 = F_Q F_Vᵀ. Then for every ρ ∈ [0, 1] the
joint covariance is

    Σ(ρ) = [[Q, ρK0], [ρK0ᵀ, V]] = (1 − ρ)·blockdiag(Q, V) + ρ·GGᵀ,    G = [F_Q; F_V],

which is PSD. The same holds for a sum over sources s: if each paired source has PSD blocks Q_s and V_s with exact
factors, every unpaired source has a PSD block, and Σ_s Q_s = Q and Σ_s V_s = V, then
K0 = Σ_{paired s} F_{Q,s} F_{V,s}ᵀ gives a PSD Σ(ρ). Every Cov(Δ), Cov(Δ_s) and rate variance below is wᵀΣ(ρ)w or
WΣ(ρ)Wᵀ for a fixed W, so each is PSD too.

| family | K0 | assumes | PSD on ρ ∈ [0, 1] |
|---|---|---|---|
| **A** (considered, not run) | D_Q R D_V, with R a fixed correlation matrix (R = I: bin by bin) | each bin of ours correlates with the same bin of theirs (R = I), whatever each result's own correlations | **Not by construction.** For positive-definite Q and V, whitening gives the exact condition ρ‖Q^{-1/2} K0 V^{-1/2}‖₂ ≤ 1. For singular marginals, the ranges of K0 must also lie in the marginal supports, with pseudoinverse roots in the norm. With R = I the norm depends on the sizes and the alignment of both matrices' weak modes, where the statistic is expected to be sensitive (§1). Not run. |
| **B** (headline) | F_Q F_Vᵀ = D_Q R_Q^{1/2} R_V^{1/2} D_V | at ρ = 1 both results are driven by one common standard-normal vector through their own correlation roots. Source-blind. | Yes (lemma) |
| **C** (headline) | F_{Q,stat} F_{V,stat}ᵀ + F_{Q,syst} F_{V,syst}ᵀ. V_pub's stat = `StatOnlyCovariance` and syst = `TotalCovariance` − `StatOnlyCovariance` (ROOT, full precision). Q_R's stat = V_stat and syst = V_syst. V_seed and C_run are unpaired. | shared data fluctuations correlate only with each other, and shared systematics only with each other. Our training-seed and run-period terms have no counterpart in Ref. [7]. | By the direct endpoint check G1 (below), not by the lemma's exactness: C is eligible only if P1 holds, K4's source identity passes, every source block is PSD to working precision (λmin ≥ −τ_n·λmax) so that its root exists after setting those roundoff-level eigenvalues to 0, and the assembled Σ_C(1) passes τ_410. Otherwise C is ineligible and omitted; there is no clipped substitute. |
| **B′** (sensitivity) | Q^{1/2} V^{1/2} | the quadrant comparison's literal form, applied to the densities | Yes (lemma) |

**B's equivariance.** For a positive diagonal rescaling S applied to both results, D_{SXS} = S·D_X and R_{SXS} = R_X,
so B gives K0′ = S·K0·S. Its K0 is the same object whether the bins are densities or cell integrals. B′ is not
equivariant: with V = I, equivariance would need (SQS)^{1/2} = S·Q^{1/2}, whose right side is in general not
symmetric. The release's cell areas on the 205 bins span 0.035 to 40 (GeV/c)², a factor of 1.1e3 (this lane, from
`bin_mapping.txt`). So the density/integral choice is not small here, and B′ is a sensitivity only. The statistic's
relative eigenvalue cutoff is not itself invariant under rescaling, so equivariance is a property of K0, not of
every number printed.

**Reading ρ.** ρ is a family parameter, not a per-bin correlation. For each family the scan reports, at ρ = 1 and only
when ρ = 1 is a valid point (§4), the implied correlation of bin i, (K0)_ii / (σ_Q,i σ_V,i), as median, minimum and
maximum. It also reports the implied correlation of the two integrals, a_Eᵀ K0 a_P / (a_Eᵀ Q a_E · a_Pᵀ V a_P)^{1/2}.
This follows the quadrant comparison's "implied correlation" (records_noteapp_supplementary.tex:188).

**The text release's components** (flux, muon energy scale; 3 significant figures) are not inputs. On the 205 bins,
their blocks and the text Total − Stat have negative eigenvalues, down to −3.3e-8·λmax. That is consistent with the
rounding and has not been checked at ROOT precision. It is why C pairs only the two components the ROOT file holds
at full precision, and why rev 1's four-source sensitivity C4 is dropped.

## 4. Statistics

**Grid.** Primary is our grid: E_R on our pT edges (0.07 / 0.33 / 0.47), with Q_R native there. V_pub, X_pub and
K0's V side are matched by bin index, as in every comparison on our edges (sec5_xsec.tex:11: "comparisons that
include uncertainties use that grid"). Secondary is #1874's variant (ii): E_R on the published edges (`paper`), all
areas the release's, Q_R applied by index. **This is an approximation**, because Q_R was built for our edges.
a_E and a_P are the cell areas from each grid's edges, on the 205 bins in `cells` order.

**ρ grid.** ρ_k = k / 1000, for k = 0 … 1000. Every statistic is read at every point.

**Tolerances, fixed independently of the inverse cutoff:**
- τ_n = 10·n·ε, with ε = 2.22e-16 (float64), the PSD tolerance for an n × n symmetric matrix: it is accepted as PSD
  to working precision if λmin ≥ −τ_n·λmax. This is the order of eigh's backward error (a few n·ε·‖A‖), so a λmin
  inside it cannot be told from 0 in float64, and one outside it is a failed hypothesis. τ_205 = 4.6e-13,
  τ_204 = 4.5e-13, τ_410 = 9.1e-13. In the rules below, τ means τ_n for the matrix concerned, and τ_410 for the
  scalar v(ρ), a quadratic form in Σ(ρ). The inputs' own smallest eigenvalues are near this scale (6.8e-13·λmax for
  V_pub on the text release, §3; 1.2e-12·λmax for Q_R, #1874 run.txt:17). So this tolerance decides only the sign
  question, not which modes carry information. The cutoff c does that.
- c, the inverse cutoff: M⁺ is the eigen pseudoinverse of (M + Mᵀ)/2, keeping λ > c·λmax.
  - Primary c = 1e-15, the records' convention for the comparison with Ref. [7] (records_noteapp_statmethods.tex:77).
    It is np.linalg.pinv's default, which #1874's V_pub controls used.
  - Sensitivity c = 1e-10, from one shared eigendecomposition per point.
  - #1874's rcond scan {1e-15, 1e-12, 1e-10, 1e-8, 1e-6}, at ρ = 0, ρ = 1, and the joint terminal ρ of §5 when it is
    defined.

**Valid points.** A grid point is valid for a family and statistic if its matrix (M, Bᵀ M_s B, or the rate variance)
passes τ and, for a quadratic form, retains at least one mode. Otherwise it is "unavailable" and is printed as such.
For B and B′ (by the lemma) and for an eligible C (by G1 (b)), a τ failure is a STOP for that family. Unavailable points belong to no
set in §5.

**Full** (context and control only). T(ρ) = Δᵀ M(ρ)⁺ Δ, with Δ = E_R − X_pub and M(ρ) = Q + V − ρ(K0 + K0ᵀ).

**Shape-only** (records Eq. app-shape-jacobian; placement as Joseph chose). Each covariance is propagated at its own
spectrum: J_E = J(E_R; a) for ours and J_P = J(X_pub; a) for Ref. [7], with J(x; a) = (I − s aᵀ)/(aᵀx) and
s = x/(aᵀx). Applying [J_E, −J_P] to Σ(ρ) gives

    M_s(ρ) = J_E Q J_Eᵀ + J_P V J_Pᵀ − ρ (J_E K0 J_Pᵀ + J_P K0ᵀ J_Eᵀ),    Δ_s = s(E_R; a) − s(X_pub; a).

The placement extends to the combined form with no further choice: the cross term carries J_E on our side and J_P on
theirs.
- **One area vector.** Both shapes use one a: a = a_E on our grid, normalizing X_pub with our cell areas, which is
  consistent with matching by index; a = a_P in variant (ii). Then aᵀJ_E = aᵀJ_P = 0, so M_s a = 0 and aᵀΔ_s = 0.
  With each side's own areas, as in #1874's diagnostic, this guaranteed common null is lost when a_E ∦ a_P. Any
  resulting near-null mode would be kept or dropped by the cutoff, depending on its size. Δ_s's weight on it is
  1 − a_Eᵀ s_P, which can be small or vanish. One a removes that dependence by construction. The size of the
  convention, a_Eᵀ X_pub / a_Pᵀ X_pub, is printed once.
- **Evaluation.** B is a fixed orthonormal basis of the 204-dimensional complement of a/‖a‖, computed once per grid.
  T_s(ρ) = yᵀ A⁺ y, with y = BᵀΔ_s and A = Bᵀ M_s B, and the retained rank r_s(ρ) ≤ 204 is printed. At the same
  spectral cutoff this equals the ambient pseudoinverse form. Other null or near-null modes can remain, so the
  residual outside the retained space is printed at every point: ‖P_⊥ y‖ / ‖y‖, where P_⊥ projects onto A's dropped
  modes.
- **Placement sensitivity.** #1874 found the placement worth a factor of 2–3 for Q_R alone (1560.55 with J at X_pub,
  4532.97 with J at E_R; run.txt:40). The scan also reports T_s with both Jacobians at X_pub and with both at E_R, at ρ = 0,
  ρ = 1 and the joint terminal ρ. These are information only.

**Rate-only.** These are the two physical integrals, each with its own cell areas (#1874's definition). The shape
uses one a and the rate uses physical areas; they are separate statistics, so the two conventions do not conflict.
With w = (a_E, −a_P) on our grid, and w = (a_P, −a_P) in variant (ii):

    d = a_Eᵀ E_R − a_Pᵀ X_pub,    v(ρ) = wᵀ Σ(ρ) w = a_Eᵀ Q a_E + a_Pᵀ V a_P − 2ρ a_Eᵀ K0 a_P,    z(ρ) = |d| / v(ρ)^{1/2}.

v is affine in ρ, so z is monotone on [0, 1], increasing where a_Eᵀ K0 a_P > 0. The sign of a_Eᵀ K0 a_P is printed.
For B and C the lemma gives v(ρ) = (1 − ρ)·wᵀ blockdiag(Q, V) w + ρ‖Gᵀw‖², which is > 0 for ρ < 1 and can be 0 at
ρ = 1. Rules:
- v(ρ) < −τ·v(0) is a STOP for that family;
- |v(ρ)| ≤ τ·v(0) is "zero variance": if d ≠ 0, then z = ∞, printed as such, and counted as above the bar; if d = 0,
  the point is unavailable;
- otherwise z is computed.

## 5. Rules, fixed before any ρ > 0 value is computed

**Per family.** Take a family f (B or C), a statistic and a grid, and the primary cutoff. D_f is the set of valid
points above the bar and N_f the set of valid points not above it:
- shape: above the bar iff p_s(ρ) < 0.05, where p_s(ρ) = P(χ²_{r_s(ρ)} ≥ T_s(ρ)), the nominal tail at the retained
  rank. This is the quadrant rule's level (records_r05_sixteen.tex:250). Only its p bar is borrowed: the quadrant
  rule's |z| ≤ 2.50 per difference has no analogue for a shape vector;
- rate: above the bar iff z(ρ) > 2, the quadrant comparison's rule for one difference (records_r05_sixteen.tex:233).

**Joint statements.** These are the only ones the note may make.
- D = D_B ∩ D_C and N = N_B ∩ N_C, over the points valid for both families. They are printed as inclusive runs of
  consecutive grid points, [ρ_a, ρ_b].
- **Joint terminal ρ*:** the smallest ρ_k such that every grid point ρ_j ≥ ρ_k is in D. An unavailable point breaks
  the run. If ρ = 1 is not in D, ρ* is "none". If the run starts at ρ = 0, ρ* is "every ρ on the grid".
- The note may state:
  - "both families put the shapes (or the rates) above the bar for ρ ≥ ρ*";
  - "both families put them at or below the bar (they do not exceed it) on N's runs";
  - each printed run;
  - nothing about grid points in neither set.
- The same rules apply to the shape and to the rate, separately.
- If C is omitted (P1 or G1), D = D_B and N = N_B, and every statement is qualified "under family B only".
- B′ is a sensitivity and enters no statement.
- Each joint statement applies to the two declared families on the tested grid.

**Convexity remark (information, not a rule).** On a ρ interval where all 204 modes are retained and A(ρ) is
positive definite, T_s is convex: with y fixed and A affine in ρ, d²(yᵀA⁻¹y)/dρ² = 2(A′A⁻¹y)ᵀA⁻¹(A′A⁻¹y) ≥ 0. It need
not be monotone. A mode lost to the cutoff can produce a step, so D_f need not be one interval. That is why the
rules use terminal runs.

**Labelling.** p_s and z are model-based diagnostics. They are nominal references for a centered, linearized
Gaussian null, with the assumed family as the true cross-covariance, both covariances treated as known, and the
retained subspace fixed. Q_R is a sum of terms estimated from finite ensembles (its bootstrap term uses N = 300
replicas, records_noteapp_statmethods.tex:20-30). The effect of that estimation on p_s, together with the cross
model, the Jacobians evaluated at estimates, and the truncation, is uncalibrated here. So p_s locates ρ* by a fixed
rule and is not a significance. This keeps the note's statement that the distances carry no goodness-of-fit
probability (sec5_xsec.tex:41).

## 6. Controls

**Scope.** K1, K1b, K2, K2b, K3 (bound), K4's factor and K0 checks, K5 for B and B′, and K6-K9 are shared controls. All
must PASS before any ρ > 0 output is read; a failure stops the scan. P1's digests, K4's source identity and G1 are
**C's eligibility gates**. They decide whether C enters §5 and never stop the scan. Once C is eligible, K5 applies to
C as a shared control.

| id | control | target | tolerance |
|---|---|---|---|
| K1 | input digests (§2) and P1's four digests | §2 | exact; else STOP |
| K1b | bins and grids: Q_R `cells` equal the 205-bin gid order; E_R's and the release's pT edges equal the lists in §4 and #1874 run.txt:2-3; the p∥ edges equal; a_E and a_P recomputed from the edges; Σa printed | #1874 run.txt:1-5 | exact |
| K2 | #1874's printed outputs, by the same code, each covariance alone, in #1874's own-area convention (labelled a reproduction of #1874's outputs, not of the older anchors; those anchors, 465.41527219152636 and 4501.549, hold at #1874's tolerances): V_pub full; Q_R full; V_pub Jacobian (J at X_pub); Q_R Jacobian (J at E_R); Q_R rate | 465.4152700556 (run.txt:8); 4501.5486 (:25); 450.2062188298 (:12); 4532.9723 and 0.0414 (:26) | 1e-7 rel; 1e-6 rel; 2 dp; 2 dp; 4 dp |
| K2b | #1874's variant (ii) and cutoff anchors: V_pub full and Jacobian on the published edges; Q_R direct-inverse full in variant (ii); Q_R at c = 1e-10 on our grid: full and its rank, Jacobian and its rank | 434.894363 (run.txt:29), 426.208485 (:33); 4033.1671 (:35); 3916.7147 rank 198 (:18-19), 4465.8216 rank 200 (:21) | 2 dp; ranks exact |
| K3 | ρ = 0 full with Q_R + V_pub, per bin, on our grid at c = 1e-15 | **Bound by the director at binding**: one value with its ledger row, input digests, grid and inverse, sourced independently of this scan's code. values.tex:53 prints 0.943, and its comment names 0.929 for "RE-2 E_R/Q_R" and points to another run for 0.943. If the bound target's inputs are not §2's, or its provenance cannot be established, K3 is recorded as unresolved, and no ρ > 0 output is read until the director rules. | 3 dp |
| K4 | factors: F_X F_Xᵀ = X for each factor used (after roundoff-level eigenvalues are set to 0, as G1 allows). K0 from the production code equals K0 from an independent implementation (scipy.linalg.sqrtm on R, not eigh). **C's gate:** Σ(V_stat, V_syst, V_seed, C_run) = Q_R and stat + syst = `TotalCovariance`. These identities establish what the sources are; C's PSD property is established by G1, not by these identities. | — | 1e-10 rel (Frobenius) |
| G1 | **C's gate.** (a) Each of C's six source blocks (V_stat, V_syst, V_seed, C_run, V_pub stat, V_pub syst at ROOT precision) has λmin ≥ −τ_205·λmax. (b) The assembled joint Σ_C(1), with the pinned Q_R and V_pub as its diagonal blocks and K0 as implemented, has λmin ≥ −τ_410·λmax. Σ_C(ρ) is affine in ρ and Σ_C(0) = blockdiag(Q_R, V_pub) is PSD, so (b) gives PSD on all of [0, 1] by convexity of the PSD cone. The same check is printed for B and B′. | — | if (a) or (b) fails: C is ineligible and omitted from §5 |
| K5 | at every ρ for B, B′ and an eligible C: M(ρ) and A(ρ) pass τ; v(ρ) > −τ·v(0) | lemma (B, B′); G1 (b) (C) | τ |
| K6 | Cov(Δ) assembly and sign, by an independent generative construction. x = F_Q z₁ and y = F_V(ρz₁ + (1 − ρ²)^{1/2} z₂), with z₁ and z₂ independent standard normal and F built by the test's own code. For C, per source, with unpaired sources drawn independently. Synthetic Q and V: n = 20, eigenvalues logspace(0, −8, 20) and logspace(−1, −9, 20) on random orthogonal bases, rng = numpy default_rng(20261208), 2 × 10⁵ draws, ρ = 0.6. | the sample Cov(x − y) equals the production M(0.6) | each entry within 5 SE, SE_ij = ((Σ_ij² + Σ_ii Σ_jj) / N)^{1/2} for the true Σ of x − y |
| K7 | shape delta method and placement. (a) The analytic J(x; a) equals a central finite-difference Jacobian of x ↦ x/(aᵀx) at E and at P. The step is chosen by a sweep and printed. (b) The K6 draws, with x_E + hε_E and x_P + hε_P (h = 1e-4, distinct fixed spectra, a fixed positive a), pass through the exact normalization; the sample covariance of the shape difference, divided by h², equals the production M_s(0.6). | (a) 1e-6 rel; (b) 5 SE as K6 | as stated |
| K7b | a deterministic reference: n = 4, an asymmetric K0, distinct J_E ≠ J_P, unequal a_E ≠ a_P, ρ = 0.37, with M, M_s and v computed by explicit block algebra on Σ(ρ) (W Σ Wᵀ), separately from the production formulas, for each family's assembly including C's unpaired terms | production M, M_s, v | 1e-12 rel |
| K8 | null direction, with â = a/‖a‖: ‖M_s(ρ) â‖ ≤ 1e-12·‖M_s(ρ)‖₂ and |âᵀΔ_s| ≤ 1e-12·‖Δ_s‖, at every ρ (if ‖Δ_s‖ = 0, the second is skipped and printed) | — | as stated |
| K9 | at ρ = 0, a second implementation of the production statistics: T_s by the ambient pseudoinverse of M_s at the same cutoff, against the complement form; R(0) = d²/(a_Eᵀ Q a_E + a_Pᵀ V a_P) computed directly | production T_s(0), R(0) | 1e-8 rel |

## 7. Outputs (cov2d's receipt)

For each family {B, B′, and C if eligible} × grid {ours, variant (ii)} × cutoff {1e-15, 1e-10}, at all
1,001 points:
- ρ, validity, r(ρ), T(ρ)/205, r_s(ρ), T_s(ρ), T_s/r_s, the residual ‖P_⊥ y‖/‖y‖, p_s, v(ρ), z(ρ);
- then the per-family sets D_f and N_f; the joint D and N runs and ρ* (shape and rate); the implied correlations
  (§3); the placement sensitivity and the rcond scan (§4).

Grid-invariant quantities are printed once: a_Eᵀ X_pub / a_Pᵀ X_pub, d, and the sign of a_Eᵀ K0 a_P. The headline
rows are B and C, our grid, c = 1e-15. A figure of T_s/r_s against ρ for B and C is optional, for the note lane to
request. It is not declared here.

## 8. Estimate (hours)

- (a) Machine: under 0.5 h on the laptop.
  - One 205 × 205 eigh took 33 ms on this laptop, measured by this lane on 2026-12-08 (not in a committed record).
  - Three families × two grids = 6 family/grid runs × 1,001 points × about 3 decompositions, about 10 minutes. Both
    cutoffs share each decomposition.
  - The K6-K7 synthetic draws take minutes.
- (b) Lane-hours of gates. These are this lane's estimates, not measured, except where cited:
  - the BLOCKER delta read: under 1 h;
  - cov2d's script, tests and receipt: 2–3 h. #1874, a similar script, has 13 controls; its commit times are in
    #1874's PR and its start time is not recorded;
  - PR and merge: about 0.7 h, the review-to-merge median for 10 receipts and document PRs in the 12-07 log, from
    this lane's notes of the director's estimate audit (not in a committed record).
- (c) Waiting on Joseph: none for the computation. The director binds the declaration and K3. The note text follows
  later under the standing OK.

Total, about 4–5 lane-hours plus under 0.5 h of machine.
