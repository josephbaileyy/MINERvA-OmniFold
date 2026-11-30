# FDBIAS declaration (rev 1, for the director's binding): a second-moment bias term for the sixteen-cell result

**By** limitation-resolver, 2026-11-30, at the director's request: Joseph's v2 start, recorded as DECISION-20261130b
(PR pending). It implements SCOPING.md (`../fdbias-v2-scoping-20261127/`), which Joseph agreed to on 2026-11-27, and
settles its three open items (§2–§4).

**Status:** rev 1, APPROVED by the director on 2026-11-30 at sha256 11aa0fd2 (commit 8406929f). The only changes since
that sha are the records of Joseph's O-2 and O-6 decisions (§0, §2.1, §4.1), made at the director's instruction. No code exists for it.
Each script is bound by sha256 before it runs. Step 0 starts from the merged main sha.

**MEASURES (once bound):**
- step 0: the bias and scatter split, and the go/stop for the term;
- step 1: a prototype term;
- step 2: V1, V2 and V3 readings.

**CANNOT AUTHORIZE:** a change to the reported covariance (only the adoption rule in §5, then Joseph, can); note or paper
wording (rewrite-helper drafts, Joseph approves); a coverage statement for the reported result.

**Blinding:**
- No F0b or F1 residual vector, and no noise covariance, has been read by this lane. The family list and weights (§2) are fixed here first.
- REGRADE-VF's published B, F and τ (its README) have been read, and step 0 uses them.
- No V3 family's residuals, cross sections or coverage are read before that family is named in a bound amendment (§4.1).

`fd/` paths are under `docs/orchestration/state/measurement-paper/5d-community-20261024/`. Notation:
- C_rep = V^(5D) = C_e^infl + V_prior + V_resp + C_run (note Eq. sixteen-cell-covariance);
- V_prior = C_model = Sᵀ S, where S is 3×16, one prior-shift row s_j for each of genie_mec, nuwro and gibuu (`nd-unfolding/pv-ladder/readouts/cmodel_5d.json`; `fd_f0_regrade.py` checks "C_model = SᵀS").
- **The sign of s_j** (`nd-unfolding/pv-ladder/build_cmodel5d.py`, docstring): s_j,c = X_j,c / X_0,c − 1, where X_j is
  the data unfolded with generator j's prior and X_0 the data unfolded with Tune v1's prior. s_j is relative.

## Changes from rev 0

Two reads of rev 0, run by the director at Joseph's request from SCOPING.md and rev 0 only:
- codex-school2, gpt-6.2-sol high (`reads/codex2-v3-20261130/`, report `10cb0e63`);
- Grok, grok-4.7 high (`reads/grok-v3-20261130/`, report `25d644d4`).

Both recommend B now, A later, never C. The director's rulings on them (2026-11-30) are applied below. Where the two
differ in detail, the stricter calibrated version is used and both are noted.

| # | read | point | how rev 1 takes it | where |
|---|---|---|---|---|
| 1 | both | V3: B now, A later, C never | O-2 RESOLVED by Joseph on 2026-11-30: B gates; A is pre-registered as V3c (Grok); C is out | §0 O-2, §4.1 |
| 2 | both | A bar for "fresh"; a build-versus-holdout table | Adopted: two families differing from each other in a physics slot, at least one a new generator code or a nuclear-plus-2p2h change, no FSI twin gating; GDNu2001a eligible on its model card | §4.1 |
| 3 | codex | Prepare the B probe | `probe-b/`, a read-only listing package, for the director's review | §4.1, O-3 |
| 4 | both | Make the P-truth exclusion explicit | **APPROVED** by the director; S-P stays, and cannot be adopted after the fact | §2.1, §5 |
| 5 | codex | R-joint double counts | Sign convention defined, identity shown, **R-joint dropped** | §2.2, §2.3 |
| 6 | Grok | A step-0 STOP rule | Added: proceed only if the directions carrying half of Σβ are bias-dominated or mixed | §1 |
| 7 | Grok | GENIE gets three votes | **Primary:** one pooled GENIE family, NuWro one, GiBUU one; the six-label sum becomes sensitivity S-6. It changes the term's scale; O-6 RESOLVED by Joseph on 2026-11-30 | §2.1, §2.3 |
| 8 | Grok | q3 out of the primary | Moved to S-Q | §2.1 |
| 9 | Grok | Overlap with span(s_j) | A per-truth diagnostic, printed | §2.3 |
| 10 | both | Adopt only on the real N_k; S-N a sensitivity | Done; S-N is never promoted | §2.4, §5 |
| 11 | both | PSD clipping | The clipped amount is printed, with S-CLIP; no adoption if the clipped fraction of tr(C_bias) exceeds 0.20 (Grok) | §2.2, §5 |
| 12 | Grok | Each member's share of tr(M_f) | Printed | §2.2 |
| 13 | both | Bias gate on the 300 nuisance draws; 20 Poisson-only as a diagnostic | Done | §4.2 |
| 14 | Grok | Drop the \|z\| > 2 count | Dropped; the 16 z values are printed; a \|z\| > 3 tripwire gates | §4.2 |
| 15 | both | Calibrate the gates jointly on a correlated null | V3-CAL, through LL5D's grading code | §4.2 |
| 16 | both | Per-cell rule | Grok's 95th percentile of the null's failing-cell count (stricter than codex's union-scaled level, which is printed) | §4.2 |
| 17 | Grok | Projections | One pre-registered combined projection χ²; the pieces are printed | §4.2 |
| 18 | both | Mean χ² window | A one-sided upper bound from the null, and a lower bound of 0.80 | §4.2 |
| 19 | both | k_J as calibrated | Written as an integer with its probability content, from V3-CAL | §4.2 |
| 20 | codex | A pre-stated deficit, its power, and INCONCLUSIVE | Added | §4.2, §5 |
| 21 | both | Widths | Added: max ratio ≤ 2, median ≥ 0.80, the whitened trace in place of the raw trace, projection widths; printed: the minimum ratio, tr(C_bias)/tr(V_prior), the undercoverage directions | §4.2 |
| 22 | Grok | ndf = rank(C_new) if clipped | Added | §4.2, §6 |
| 23 | both | Paired C_rep and C_new; which band gates | Paired on the same draws. Both readings gate (Grok: the published `all`; codex: a frozen gating reading; stricter: both) | §4.2 |
| 24 | codex | Re-price V3 from LL5D's sacct | Done | §4.3 |
| 25 | Grok | Prohibitions in §5; C-BLIND pins the family list | Added | §5, §6 |
| — | director | EAVAIL139 ordering | Steps 0–2 on today's products; V3 after EAVAIL139's code lands; rebuild at adoption is Joseph's call | §0 |

## 0. Ordering and open items

**The ordering ruling (the director, 2026-11-30).** EAVAIL139 (ibu-chi, #1540) switches truth E_avail to 139.57 MeV for
v2. The sixteen cells, F0b, F1 and V3 are all defined in truth E_avail.
- Steps 0–2 may use today's products (135 MeV).
- V3's pseudo-experiments run only after EAVAIL139's code lands, so the validation truths are on 139.57.

**Open items:**
- **O-1 (Joseph, at adoption).** Whether an adopted term is rebuilt on 139.57 inputs, or carried with a documented
  offset of at most 0.21σ. A rebuild would redo F0b, which is A7-derived and so overlaps EAVAIL139's O1 (207.9 node-h).
- **O-2 (Joseph): RESOLVED 2026-11-30, option B** (§4.1).
- **O-3 (the director).** The B probe package (`probe-b/`), then its GO.
- **O-4 (the director).** The extraction connect for N_k (§2.4): its binding, a cov2d ack and a GO.
- **O-5 (the director).** Whether V3 runs LL5D's large-sample gate per family (§4.3).
- **O-6 (Joseph): RESOLVED 2026-11-30, the pooled-GENIE primary** (§2.1), which changes the term's scale against rev 0's
  six-label sum.

## 1. Step 0: the diagnosis, and the go/stop (local, 0 node-h)

**Question:** at each held-out tune and band reading, how much of the joint excess under C_rep is mean bias and how
much is scatter, and in how many directions. This bounds what any bias term can address, and decides whether to build one.

**Inputs:** all committed, pinned by sha256 in the code.
- LL5D's 300 draws at g18/ar23 × minus2/all (`regrade-crep-20261121/run16/capture/*.npz`: E, X_T, C_T, C_e, C_model_abs).
- `with-vf/block/vf_block.npz` (C_e^infl).
- `ben-b-20261124/blocks5d-20261124/record/blocks5d.json`.
- REGRADE-VF's `run/regrade_vf.json` (9f0e46e7).
- F1's biases (`readout/fd_f1_readout.json`).

**Quantities,** under C_rep(T) as REGRADE-VF rule (i) builds it:
- (a) **Control.** Reproduce REGRADE-VF's B, F, τ and M_full at all four evaluations, to 1e-12 relative.
- (b) **Per-direction split.** In C_rep(T)'s eigenbasis u_k (k = 1…16), take the debiased squared bias
  β_k = (u_kᵀ b̄)² − u_kᵀ (S_E/300) u_k and the scatter ratio φ_k = u_kᵀ S_E u_k, each over λ_k. Here b̄ = mean(E) − X_T and S_E is the sample covariance of the draws.
  - D50 and D80 are the smallest sets of directions, taken in decreasing β_k, that carry 50% and 80% of Σβ_k. Their sizes are reported.
- (c) **Oracle reference.** Find the smallest c ≥ 0 such that adding c·b̄b̄ᵀ (the tune's own bias, rank 1) brings the mean χ²/ndf to 1.
  - This is circular by design. It is an upper bound on what a bias term could do at that tune, not a candidate.
- (d) **Consistency of the two bias estimates.** Compare LL5D's b̄ (nuisance-drawn) with F1's b (Poisson-only, 20 pseudo-experiments) at the same tune: the χ² of their difference under the sum of their mean covariances.
  - F1's mean covariance: diagonal only, from noise_sigma, unless §2.4's fetch supplies it.

**Readings** (thresholds fixed here), for all directions and for D50:
- **bias-dominated:** Σβ_k / Σ(φ_k − 1)₊ ≥ 2;
- **scatter-dominated:** that ratio is ≤ 0.5;
- **mixed:** otherwise.

**The STOP rule (Grok; the director).** Steps 1–2 proceed only if, at both tunes in both readings, the D50 reading is
bias-dominated or mixed. Otherwise, or if Σβ_k ≤ 0 at any evaluation, the lane stops: no C_bias is proposed, and the
step 0 record goes to the director. A scatter-dominated excess means a bias term is the wrong object. This is the
stricter form; Grok's report also states it as "all four scatter-dominated", which would stop less often.

**Circularity (REGRADE-VF §5):** C_e^infl was fitted to these draws' spread. The scatter side φ is therefore partly fixed by construction; the bias side β is fair.

**Output:** the go/stop, and the lane's timeline estimate to the director after step 0, as asked.

## 2. Step 1: the prototype term (local; open item 1, families and weights)

### 2.1 Build set and families (fixed here, before any residual is read)

F0b's graded truths (`with-vf/readout/vf-with-S/fd_f0b_readout.json`). F0's grouping (`FD-F0-DECLARATION.md:279-287`)
names their generators.

**O-6 RESOLVED (Joseph, 2026-11-30, to the director):** "sure lets do it". The primary build pools all GENIE truths
into one family, with NuWro and GiBUU one each; S-6 (rev 0's six labels) is a sensitivity.

**Primary: three families, one per generator code** (Grok; the director; Joseph):

| family | members (F0b names) | in V_prior? |
|---|---|---|
| GENIE | nominal, A7_mnvtune, W2, A7_genie_mec, A7_genie_cv | yes (s_genie_mec) |
| NuWro | W1, W3, A7_nuwro, closure_nuwro (noise-free) | yes (s_nuwro) |
| GiBUU | stage0c_gibuu, A7_gibuu | yes (s_gibuu) |

- **Why pooled:** the sum convention rests on "each generator family is one variation", as in V_prior. Rev 0's six
  labels gave GENIE three full weights (prior, genie_mec, genie_cv), so GENIE was about half of C_bias. Pooled, the
  three families match V_prior's three rows one for one.
- **Within a family:** each member gets an equal share, and a noise-free closure counts as one member.
- **Sensitivity S-6:** rev 0's six labels (prior; genie_mec; nuwro; gibuu; genie_cv; q3), each a full family.
- **The q3 tilt** is a designed deformation, not a generator. **It is not in the primary;** sensitivity S-Q adds it as a fourth family.
- **The P-truths (P1r–P3g): excluded from the primary build.**
  - F0b's offset control 7 failed for them, so it labels them "descriptive and ungraded".
  - This departs from SCOPING's "graded truths and its P-truths". **APPROVED by the director, 2026-11-30.**
  - Sensitivity S-P includes them with their codes (P1r, P2r, P1g, P2g in NuWro; P3r, P3g in GENIE).

### 2.2 The estimator

**The residual and its sign.** For truth k, b_k is the 16-vector of relative residuals in F0's convention
(`FD-F0-DECLARATION.md:266`): b_k,c = X̂_k,c / X_k,c − 1, estimate over truth, as F0's per-experiment table records
them (§2.4). Every matrix in steps 1–2 is in F0b's relative form, C/(f fᵀ), with f the reported sixteen-cell result, as
F0b's grade matrices are. The difference between dividing by the truth (b_k) and by f (the matrices) is F0's and F0b's
convention; it is carried unchanged and named in the step 1 record.

**Why b_k already contains the prior shift.** Let d_k be truth k's pseudo-data, π_0 Tune v1's prior and π_k the prior
of truth k's own generator. Define, on the same pseudo-data:
- σ_k = X̂(d_k; π_k) / X̂(d_k; π_0) − 1, the prior-swap shift, with s_j's sign;
- ρ_k = X̂(d_k; π_k) / X_k − 1, the residual left when the prior matches the truth's generator.

Then exactly, cell by cell, 1 + b_k = (1 + ρ_k) / (1 + σ_k), so to first order b_k ≈ ρ_k − σ_k. The second moment of
b_k therefore already holds σ_kσ_kᵀ and the cross terms −(ρ_kσ_kᵀ + σ_kρ_kᵀ). σ_k is the pseudo-data counterpart of
s_j, so replacing V_prior by the families' M_f (§2.3) does not count the prior shift twice, and adding s_j to b_k would.

**Per truth k:** N_k is the full covariance of its estimated mean (§2.4); N_k = 0 for a noise-free closure, apart from
F0b's closure floor.

**Per family:**
- M_f^raw = (1/n_f) Σ_{k∈f} (b_k b_kᵀ − N_k), uncentered and formed per truth, so within-family variation is kept;
- M_f = M_f^raw projected to PSD by clipping negative eigenvalues to 0.

**Printed with every C_new:**
- each member's share of the family, tr(b_k b_kᵀ − N_k) / (n_f · tr M_f^raw), so a noise-free member such as
  closure_nuwro cannot dominate unnoticed;
- the clipped amount per family, tr(M_f − M_f^raw) and tr(C_rep⁻¹ (M_f − M_f^raw)), and **the clipped fraction**
  Σ_f tr(M_f − M_f^raw) / tr(C_bias). Clipping noisy debiased moments can itself add variance (§5 gates it at 0.20);
- **sensitivity S-CLIP:** clip once, after summing: C_bias = PSD(Σ_f M_f^raw).

### 2.3 Combination and replacement (open item 2)

- **Primary, sum convention, replace:** C_bias = Σ_f M_f over the three families, and C_new = C_rep − V_prior + C_bias.
  - Each V_prior row has its family: s_genie_mec is replaced by the pooled GENIE family, s_nuwro by NuWro, s_gibuu by GiBUU. Each family's realized end-to-end error takes its prior shift's place (§2.2).
  - Replacement can shrink a direction. The width floors in §4.2 guard against a quiet reduction of the reported errors.
- **Descriptive, per V_prior family j:** cos θ_j = ⟨s_j, b̄_j⟩_{C_rep⁻¹} / (‖s_j‖ ‖b̄_j‖) and the ratio ‖b̄_j‖/‖s_j‖,
  where b̄_j is the family mean residual. By §2.2 a fully retained prior gives b̄_j ≈ −s_j (cos θ_j ≈ −1, ratio ≈ 1).
- **The overlap diagnostic (Grok), per truth:** the fraction of b_k in span(s_j),
  ‖P_S b_k‖² / ‖b_k‖² in the C_rep⁻¹ metric, with P_S the projector onto span(s_genie_mec, s_nuwro, s_gibuu) in that
  metric. Reported for every member, and summarized for the members outside V_prior's MEC configuration (nominal,
  A7_mnvtune, A7_genie_cv) and for q3 and the P-truths. A large fraction under S-6 means the six-label sum puts one
  direction in twice.
- **Sensitivities:**
  - **R-add:** C_rep + C_bias, no replacement. This is the conservative bracket, and it does count the prior shift twice by §2.2; it is a bracket only.
  - **R-joint: dropped.** Rev 0 defined it on s_j + b̄_j. By §2.2, s_j + b̄_j ≈ ρ̄_j − (σ̄_j − s_j): it cancels the prior shift rather than keeping it as one coherent variation, and with the opposite sign it would count it twice. A version on the incremental residual ρ_k needs every build pseudo-experiment unfolded again with its own generator's prior, which no record holds. It is not built.
  - **S-mean:** Σ_f M_f / 3 in place of Σ_f M_f.
  - **S-6, S-Q, S-P, S-N, S-CLIP:** §2.1, §2.4, §2.2.
- **Printed beside the primary, sensitivity only** (SCOPING): the per-cell envelope (option 2) and a scalar on V_prior (option 4).
- Option 3 (a refit of B5D's C_b) enters only if V1 shows that it predicts left-out families.

### 2.4 The noise covariance N_k (an input gap)

- **What the readouts hold:** F0b's and F1's readouts keep only diag(N_k) (noise_sigma).
- **Where the per-experiment rows are:** F0's per-experiment table, `fd_f0_experiments.npz` (`FD-F0-DECLARATION.md`
  §5.2, pscratch only), holds `r_<set>`, B × 16 relative residuals for every graded set. F0b changed only the grade
  matrix, so these are F0b's rows too.
- **Primary: the full N_k** = (sample covariance of truth k's rows) / B, from that table.
  - One read-only extraction connect (O-4) checks that the table exists, records its sha256 and fetches it. If it is
    gone, the connect stops and the regeneration is a separate package. About 0 node-h, a login-node or xfer job.
  - It needs its own binding, a cov2d ack and a GO. The table is not opened before this file is bound.
- **Sensitivity S-N, never the primary:** N_k = D_k^{1/2} ρ_e D_k^{1/2}, with D_k = diag(noise_sigma²) and ρ_e the
  correlation of C_e. It is run either way, for comparison. If the connect is not approved, step 1's primary waits;
  S-N is not promoted, and no term is adopted on it (§5).

## 3. Step 2: V1 and V2 (local)

- **V1, leave one family out:**
  - Rebuild C_new^(−f) without family f.
  - Grade each truth in f by its debiased bias χ²/ndf against C_new^(−f) + N_k, with ndf = rank (§6 C-RANK), and print its 16 z values.
  - Read by family: a truth with P(χ² > observed) < 0.01, or a cell with |z| > 3. F0b's |z| > 2 count is printed beside it, with its Gaussian reference.
- **V2, truths the build never saw:**
  - F1's G18 and AR23 biases (the same grading).
  - REGRADE-VF's split rerun with C_new in place of C_rep, on LL5D's draws, paired with C_rep on the same draws.
  - The bias reading is fair; the fluctuation reading stays circular.
- **V2 also prints the oracle gap:** step 0's c (§1c) against what C_new achieves.
- V1 and V2 do not gate, and do not substitute for V3 (§5). F1's two tunes fed C_e^infl, so they are not V3 families either.

## 4. V3: fresh generator families (NERSC, REQUIRED; open item 3)

### 4.1 Families

**Options:**
- **(A) Reuse COVFIX's samples after COVFIX's validation reads them.** G18_02a_00_000 and G21_11a_00_000 are the only
  GENIE v3_04_00 tunes the 5D build never used, and both are COVFIX's sealed validation truths (COVFIX-DECLARATION §4;
  PG's slots 1 and 2). COVFIX will not read them before late December at the earliest (the director's brief to the
  reads, `reads/codex2-v3-20261130/prompt.txt`), so A cannot finish before arXiv.
- **(B) Other generator families, now.** Both reads recommend B now, with A as a later cross-check.
- **(C) Running V3 on COVFIX's tunes before COVFIX reads them** would spend COVFIX's blind test. **Out** (the director).

**O-2 RESOLVED (Joseph, 2026-11-30, to the director):** "okay lets do V3 with your recommendation?" That is option B
now as the gating V3: two fresh families meeting the bar below. A (G18_02a_00_000 and G21_11a_00_000) is pre-registered
as V3c after COVFIX's blind read, with the same C_new and numbers and no refit. C stays out.

The B availability probe is prepared for the director's review (O-3):
`probe-b/`, a read-only listing of CVMFS and SciSoft configuration metadata. It reads no data file and writes nothing
on the cluster.

**V3c, pre-registered now (Grok; O-2).** A runs after COVFIX's read as V3c: the same estimator, the
same frozen C_new, the same decision rules and numbers, and no refit. Whether the paper names a withdrawal rule for a
V3c failure (withdraw C_bias, or publish a corrected covariance) is note wording, for rewrite-helper and Joseph.

**The bar for "fresh"** (both reads):
- **The pair:** two families that differ from each other in at least one physics slot below. At least one is a new
  generator code (NEUT, if it can be run and is not a build member) or a joint change in the nuclear model and 2p2h.
  Two configurations sharing nuclear model, 2p2h and FSI are one family.
- **A slot counts if it differs from every build member** of the same code, per the configuration (model card), not
  the version number:
  - the generator code;
  - the nuclear ground state: a spectral function, CRPA, or a Fermi-gas treatment no build member uses;
  - the 2p2h model class, outside the MEC switch already in the GENIE family;
  - the resonance or DIS model, as a second family only, where the card shows it differs.
- **Too close:** a new release or tune label alone; parameter dials (M_A, Fermi momentum, binding, 2p2h
  normalization); another MINERvA-tune sibling or CV knob set; a kinematic tilt like q3; a noise-free closure of a build
  generator; a build configuration with a different seed, flux or reweight; F1's G18 and AR23; any name whose physics is
  unknown.
- **No FSI twin gates.** An FSI-only change (such as G18_10a_02_11a beside the spent G18_10a_02_11b) may be run as a
  third, labelled stress test. It does not gate adoption.
- **GDNu2001a** is eligible if its model card shows a difference of the kinds above.
- The detector simulation and the analysis chain stay fixed, so V3 isolates the change in interaction truth. Shared
  model components are recorded, so the claim matches the test.
- If the probe finds no pair that meets this bar, B cannot run, and the arXiv version keeps C_rep (§5).

**Build versus holdout.** The build's generators, from the record. The holdout rows are filled from the probe and the
candidates' configuration files, and bound in an amendment before any holdout residual, cross section or coverage is
read. C-BLIND (§6) pins that list.

| | family | generator and configuration | what changes against the build | record |
|---|---|---|---|---|
| build | GENIE: nominal, A7_mnvtune | GENIE 2.12.10 `DefaultPlusValenciaMEC`, with MINERvA Tune v1's reweights (its low-recoil 2p2h enhancement and RPA) | — | `3d-unfolding/genie/README.md:28-30`, `:227-229` |
| build | GENIE: A7_genie_cv | GENIE 2.12.10 base CV, generated without MEC | — | `README.md:201-203` |
| build | GENIE: W2, A7_genie_mec | GENIE 2.12.10, `Default+CCMEC` (the spline's Nieves–Simo–Vacas MEC) | — | `README.md:214-221` |
| build | NuWro | NuWro 21.09 (CVMFS `nuwro v21_09_1`), C12 target | — | `README.md:118-125` |
| build | GiBUU | GiBUU 2019 (NOvA CVMFS `externals/gibuu/v2019`), C12, all CC channels | — | `README.md:169-179` |
| S-Q only | q3 tilt | a designed deformation of the prior | — | F0 row 1 |
| V2 only | — | GENIE v3_04_00 G18_10a_02_11b and AR23_20i_00_000 (F1; they fed C_e^infl) | not fresh for V3 | REGRADE-VF §5 |
| holdout 1 | to be named | from the probe | the slot that changed, and why it can produce a new bias pattern here | the amendment |
| holdout 2 | to be named | from the probe | the same, and the slot in which it differs from holdout 1 | the amendment |

The build's initial-state and FSI models are not stated in the record above. The amendment states them from each
product's configuration files, beside the holdouts'.

### 4.2 Pseudo-experiments and decision rules

**Per family:** LL5D's construction, both readings: 300 nuisance-drawn pseudo-experiments per reading (227 rebuilt
blocks, 600 toys, 2 clipmeans), plus 20 Poisson-only ones as F1 makes them.
- **Both readings gate:** `all`, the published form of the covariance (Grok), and `minus2`, LL5D's primary (codex asked
  for one frozen gating reading; both is the stricter).
- **Frozen before any V3 draw is read:** each family's nominal content; the projection matrix A (below); and every
  number V3-CAL produces.
- **Paired:** every V3 statistic is computed for C_rep and for C_new on the same draws, and both are reported. Only
  C_new's gate.
- **ndf** is rank(C_new) wherever C-RANK finds it below 16 (§6), and likewise for C_rep and for the projections.

**The bias estimate** comes from the 300 nuisance draws of each reading: b̂ = mean(E) − X_T, with Ŝ = sample
covariance / 300. The 20 Poisson-only draws are a diagnostic of the conditional bias, against step 0 (d), and do not
gate. Printed: the effect size β̂ = b̂ᵀ C_new⁻¹ b̂ − tr(C_new⁻¹ Ŝ), and the 16 values z_c = b̂_c / √(C_bias(T) + Ŝ)_cc, against the bias part of the null. F0b's
|z| > 2 count is dropped as a gate.

**The projections** (Grok: one pre-registered combined χ²). A is the matrix whose rows are the four muon-quadrant sums
and the bins of the (E_avail, W) marginal, built from the committed H2 definition (`readouts/h2_definition.json`) by
step 1's code. Its sha256 is bound in the V3 amendment. For a draw with error e, χ²_proj = (Ae)ᵀ (A C Aᵀ)⁺ (Ae), with
ndf = rank(A C Aᵀ). The per-projection pieces are printed.

**V3-CAL: one joint calibration (local).** After step 1 builds C_new and before any V3 draw is read:
- **The null** is the claim C_new makes about a fresh family, correlated across cells and across the 300 draws. Per
  simulated ensemble:
  - one family bias b ~ N(0, C_bias(T)), shared by all 300 draws;
  - 300 scatter vectors from LL5D's null laws at T (`fd_1b_null.null_contents`: the reading's bands' centred discrete
    laws, plus one Gaussian for stat and normalization), with C_model_abs's per-draw Gaussian removed, since its role
    passes to b.
  - The T are the V3 families' own, once their blocks exist. A first V3-CAL on G18 and AR23 runs with step 1, to price
    the power early.
- **The grading** is LL5D's readout code, unchanged, applied to C_new(T), plus χ²_proj and the bias statistics.
- **At least 20,000 simulated ensembles per (T, reading, C).** The Monte Carlo error of every critical value and size
  is printed.

**The decision rule per (family, reading).** Each statistic's critical value is its null quantile from V3-CAL at the
level shown. FAIL if any one fires:

| # | statistic | fires when | level |
|---|---|---|---|
| G1 | the bias statistic b̂ᵀ (C_bias(T) + Ŝ)⁻¹ b̂, the null covariance of b̂ | above its critical value | 0.05 |
| G2 | max_c \|z_c\| | above 3 (a fixed tripwire; its null rate is printed) | — |
| G3 | the joint containment count n_J | at or below k_J(T), an integer, printed with the region's probability content q(T) | 0.05 |
| G4 | the number of cells below their per-cell critical count (each at its own 0.05) | above the null's 95th percentile (Grok; the stricter) | 0.05 |
| G5 | the containment count of χ²_proj in its region | at or below its critical value | 0.05 |
| G6 | the mean χ²/ndf | above its one-sided null critical value | 0.05 |
| G7 | the mean χ²/ndf | below 0.80 (a fixed floor, so modest allowed widening is not vetoed; over-width is the width rules' job) | — |

- **The size:** V3-CAL prints the union's false-FAIL rate under the null. It is above 0.05 by construction. Codex's
  alternative, all levels scaled down by one factor until the union is 0.05, is printed beside it and does not gate.
- **Rechecked in the same run:** LL5D's realized 195 of 300 (its k_J at its content) and rev 0's "1 ± 3 SE" window.
  Each is printed with its size under this null and under LL5D's independent-draw null. Neither number is copied into
  a rule.

**The practically important deficit** (codex; pre-stated): the whole error law is 25% wider than C_new claims, i.e.
bias and scatter both drawn from 1.25² times their null covariances. It matches the 1.25 width tolerance below.
V3-CAL prints the power of the rule against it at 300 draws, per family and reading.

**The outcome per (family, reading):**
- **FAIL:** any of G1–G7 fires.
- **PASS:** none fires, and the mean χ²/ndf also rejects the deficit at 0.05, one-sided, against its V3-CAL
  distribution under the deficit.
- **INCONCLUSIVE:** neither. The ensemble cannot tell C_new from the deficit.
- If V3-CAL shows P(PASS | null) < 0.5, the V3 package says so before V3 runs: the expected outcome there is
  INCONCLUSIVE even if C_new is right.

**No broad inflation** (each must hold in each family; analysis trade-offs, fixed here):
- the median over cells of σ_new/σ_rep is ≤ 1.25 and ≥ 0.80 (the floor stops a quiet reduction of the reported errors);
- no more than 4 of the 16 cells have σ_new/σ_rep > 1.5, and none has σ_new/σ_rep > 2;
- **the whitened mean variance ratio** tr(C_rep⁻¹ C_new)/16 ≤ 1.5625 (= 1.25²). Rev 0's raw trace cap weighted the
  high-variance cells and capped a uniform widening at about 22.5%, tighter than the median cap. That weighting was not
  intended. The raw tr(C_new)/tr(C_rep) is printed and does not gate;
- **the projections:** σ_new/σ_rep for each muon-quadrant sum is ≤ 1.5, with median over the four ≤ 1.25, and the
  median over the (E_avail, W) marginal's bins is ≤ 1.25.

These are properties of C_new alone, so they are checked once, at the build, and again at each family's T.

**Printed, not gating:** the minimum σ_new/σ_rep; tr(C_bias)/tr(V_prior); the largest generalized eigenvalue of
(C_new, C_rep); and for the three directions that drive each family's joint undercoverage under C_rep (the leading
eigenvectors of C_rep^{−1/2} (300·Ŝ + b̂b̂ᵀ) C_rep^{−1/2}), the variance ratio u_dᵀ C_new u_d / u_dᵀ C_rep u_d. Cell
widths alone can miss large changes in correlated directions.

### 4.3 Cost (re-priced from LL5D's sacct)

**LL5D's measured charges** (`receipts-ll5d/`):
- bulk: 1,649 items in 50.357 node-h (`bulk/run/sacct-bulk-utc.txt`, the ten Elapsed values summed), plus the rc-129
  rerun at 1.254 node-h (`bulk/rerun129/post/sacct-61255888-utc.txt`). That is 0.031298 node-h per item, 1.37 times
  the declared 0.022828;
- the large-sample gate: 10.90 and 10.46 node-h per truth (`gate-2-g18/`, `gate-2-ar23/`, sacct Elapsed 10:53:49 and
  10:27:21);
- the calibration: 1.17 node-h for four evaluations (`calib-3/`);
- the pilot: 0.509 node-h for two truths (`pilot-r2/`).

**Per V3 family, both readings** (toys and blocks are shared between the readings, so the second reading costs nothing extra):

| part | node-h |
|---|---:|
| 829 items × 0.031298 | 25.95 |
| the gate, the mean of LL5D's two | 10.68 |
| the calibration, half of four evaluations | 0.59 |
| the pilot, half | 0.25 |
| generation and the 20 Poisson-only draws (F1's 1.88 for two tunes, halved) | 0.94 |
| **total** | **38.4** |

- **Two families: about 77 node-h** on CPU (m3246 regular), or about 55 without the gate (O-5). V3-CAL is local. V3c
  later costs the same per family, less generation.
- The cap for the binding is set from these at the binding, with --time from LL5D's measured job lengths.
- **Wall time:** LL5D's bulk jobs ran 4:44–5:17 each in parallel on ten nodes, and each gate about 11 h on one node,
  started 1–3 h after submission. One V3 round is about one day of wall time after its GO.
- **GPU or Delta** (Joseph, 11-29) is not priced. The gate's tie to its calibration needs the same BLAS reduction order
  at one thread (LL5D §9), so it stays on CPU; moving the unfolds would need a repro test first.
- V3 runs only at 300 draws per reading. If two families at that size cannot be bought, the record says V3 could not
  be evaluated (§5).

## 5. The adoption rule (from SCOPING; tightened)

- **Adopt** (propose C_new to Joseph for the reported covariance) only if, in every frozen V3 family and both readings,
  the outcome is PASS, every width rule in §4.2 holds, the clipped fraction of tr(C_bias) is at most 0.20 (§2.2), and
  N_k is the full ensemble covariance (§2.4).
- If V3 passes only with broad inflation, the record reports that and the term is not adopted.
- INCONCLUSIVE in any family or reading, with no FAIL: the term is not adopted in this version. The record reports
  INCONCLUSIVE, not FAIL, and the term stays pending.
- **If V3 cannot finish before the arXiv version** (no pair meeting §4.1's bar, too few draws affordable, or EAVAIL139
  not landed), that version keeps C_rep and the term stays pending (the director, 2026-11-30).
- O-1 (a rebuild on 139.57 inputs) is decided by Joseph at adoption.

**Prohibitions** (Grok), so the schedule in §7 cannot weaken the rule:
- V1 and V2 do not substitute for V3. They are reported either way and do not gate.
- No sensitivity (R-add, S-mean, S-6, S-Q, S-P, S-N, S-CLIP) substitutes for the primary. A failed primary is not
  repaired by switching convention after V3 is seen.
- No threshold, level or deficit in §1 or §4.2 is edited after the data it applies to have been read. A change before
  then is a new revision, bound by sha.
- V3c (§4.1) runs on the frozen C_new with these numbers, with no refit.

## 6. Controls, tests, reads

- C-PIN on every input, and C-A0 (step 0 (a) reproduces REGRADE-VF bit-equal at the same operands).
- C-PSD and C-RANK on every matrix; C-RANK sets each χ²'s ndf to the matrix rank when clipping leaves it below 16.
- **C-BLIND:** the code refuses to run step 1 unless this file's sha256 is the bound one, and refuses V3 or V3c on any
  family list other than the bound amendment's.
- C-SIGN: on synthetic unfolds, b_k reproduces 1 + b = (1 + ρ)/(1 + σ) to 1e-12, and s_j recomputed from the
  cmodel products reproduces `cmodel_5d.json`'s S.
- C-CAL: V3-CAL reproduces LL5D's k_J under LL5D's independent-draw null, at the same seeds and contents.
- C-STOP: a synthetic scatter-dominated input makes step 0 print STOP and step 1 refuse to run.
- Mutation tests on the estimator, the replacement, the step-0 STOP rule and the V3 decision rule.
- One read (Grok or codex) before step 1's run, and one before V3-CAL's numbers are bound.

## 7. Timeline (to be refined after step 0)

- **Step 0:** about 0.5–1 lane-day after binding (code, tests, the run), ending in the go/stop.
- **Steps 1–2 and the first V3-CAL:** about 2–2.5 lane-days, plus the extraction connect (O-4), about 1 day with its
  binding.
- **V3 with option B:** the probe and the model-card reads (about 0.5–1 day with review), the amendment naming the
  families, then generation, both readings and the readout (about 3 days with bindings, fences and about one day of
  wall time). It also waits for EAVAIL139's code (§0).
- **Note text and records:** about 1–2 days.
- **Overall:** landing in about 2 weeks needs step 0 to say go, B, a probe that finds a pair meeting §4.1's bar, and
  EAVAIL139's code within about a week. Otherwise the arXiv version keeps C_rep (§5).
