# FDBIAS Amendment A, build-set amendment: the same-law slot (draft 5, 2026-12-02; for the director's binding)

**By** limitation-resolver. **The director chose option (b1) on 2026-12-02** (memo `a0d9c97b…`). This draft develops
(b1) only, in normative text. Draft 4 folded codex-school's round-4 blockers B1–B5 and its three MINORs (`a0f6df0c…`) into
draft 3 (`5901f998…`); draft 5 applies the director's approved texts for the items the delta check (`62737b80…`)
left open (B2, B4, B5, MINOR 3); `reads/buildset-4/CLOSURE.md` maps each to its lines. Grok's round 4 found draft 3 READY TO
BIND (`83db4803…`). Both round-3 reads found the intact (b1) estimator correct. It amends only Amendment A rev 2's build-set
weighting (bound `105d826a`, file `AMENDMENT-A-DRAFT-20261202.md`, "rev 2"). **§7 carries the director's ruling on the
s_genie_mec substitution (option (ii), 2026-12-02), written in before this text is hashed (§5).** No residual, toy or grade
has been opened.

## 1. The finding

- A7_mnvtune's hypothesis `null-mnvtune_v1-J.json` (sha256 `ceea00e7…`) is MnvTune v1 over itself. Its `rho` has 243
  entries, all 1.0 (lines 158–400). F0 pins it at `fd_f0_regrade.py:103,135,611`. That is the artifact, not the
  production fact. **The same-law premise holds for production only once §3's check passes; until then nothing below
  treats the pair as one slot.**
- Under rev 2, nominal and A7_mnvtune are i.i.d. nuisance-drawn ensembles of one truth law at r = 1, on disjoint seed
  blocks (rev 2 §9). Rev 1's equal-member average gives that law 2/5 of the GENIE family's assigned pre-clip
  coefficient. This double weight is Amendment A's. F0 graded the two rows separately, with different estimators.

## 2. The same-law slot (binds)

**Definitions.** T_k = b_k b_kᵀ − N_k, with N_k = rev 2 §2's N_{k,all}. A **same-law group** is a set of build members
that §3 verifies to have identical applied weights. A group is **one slot**. Every other retained member is its own
slot.

**The general rule.** In a family with S retained slots, a member of a slot with m retained members gets:
- coefficient a_k = 1/(S·m);
- S-COMMON weight w_k = a_k/3 = 1/(3·S·m);
- an N_ô contribution N_k/(3·S·m)².

| retained GENIE | pair members | other GENIE members |
|---|---|---|
| intact (S = 4, the pair m = 2) | a = 1/8, w = 1/24, N/576 | a = 1/4, w = 1/12, N/144 |
| one pair member lost (S = 4, m = 1) | survivor a = 1/4, w = 1/12, N/144 | 1/4, 1/12, N/144 |
| one pair member and one other lost (S = 3) | survivor 1/3, 1/9, N/81 | 1/3, 1/9, N/81 |
| the pair intact, one other lost (S = 3) | 1/6, 1/18, N/324 each | 1/3, 1/9, N/81 |

NuWro and GiBUU members are single-member slots (intact: a = 1/4 and 1/2; w = 1/12 and 1/6). The same rule applies to
losses in any family (rev 2 §7's survivor rule, applied to slots).

**Where the rule applies, for the retained set:**
- M_f^raw = Σ_k a_k T_k; M_f = PSD(M_f^raw) (rev 1's clip); C_bias = Σ_f M_f.
- **The member-share print:** a_k · tr(T_k)/tr(M_f^raw) per member, plus the summed share of each multi-member slot
  (the pair's realised raw trace share can differ from its assigned coefficient). Rev 2 §2's denominator guard applies
  to each share and to the sum.
- **S-COMMON:** ô = Σ w_k b_k, N_ô = Σ w_k² N_k, c_k = b_k − ô, and N_{c_k} = N_k + N_ô − 2 w_k N_k (rev 2 §4). Then
  M_f^c = PSD(Σ_k a_k (c_k c_kᵀ − N_{c_k})), clipped once per family, and C_bias^common = Σ_f M_f^c + PSD(ô ôᵀ − N_ô).
- **The descriptive family mean:** b̄_f = Σ a_k b_k, behind cos θ_j and ‖b̄_j‖/‖s_j‖ (`FDBIAS-DECLARATION.md:186–187`).
- **The overlap summary** (`FDBIAS-DECLARATION.md:188–192`): each member's overlap is printed as before. If an aggregate
  over nominal, A7_mnvtune and A7_genie_cv is printed, its weights are their a_k renormalised (intact: 1/4, 1/4, 1/2).
- **V1** (`FDBIAS-DECLARATION.md:217–220`): the left-out family's truths are graded one by one, as before. The slot
  coefficients enter the other folds' C_new. Any printed family mean of grades uses the a_k.
- **The A4 seed-resampling print** (rev 2 §7 A4) uses the frozen a_k in every replicate.
- **The sensitivities:**
  - The production sensitivities S-N, S-M2, S-CLIP, S-mean and R-add use the retained a_k for GENIE (from the slot
    manifest). S-mean's outside factor 1/3 is unchanged.
- **The legacy F0b diagnostics are NOT slot-weighted (binds).** S-POIS, S-6, S-Q and S-P are bound by rev 2 as legacy
  diagnostics on the committed F0b table, computed with S-POIS after the freeze (rev 2 lines 187–198). Their rows are
  F0b's, each with its own historical estimator, and they include q3 and the P-truths, which A3 does not run. §3's
  production check says nothing about those legacy estimators, so:
  - **row set:** rev 1's F0b rows for each diagnostic (`FDBIAS-DECLARATION.md:143–148`). Production A0 exclusions do
    NOT carry over: the F0b table is fixed and every row is present;
  - **estimator:** each row's own legacy estimator (rev 2 §5);
  - **weights:** rev 1's equal-member weighting within each family (S-6: six full families; S-Q: GENIE's five F0b
    members plus q3 as a fourth family; S-P: GENIE's seven F0b members incl. P3r, P3g), labelled "rev 1 weighting, legacy
    F0b rows (not slot-weighted)";
  - **input:** these entry points read the committed **legacy weight table** (row ids and weights, by sha, committed
    with the slot manifest), never the production slot manifest.

**§5's inputs (normative):** rev 2 §5's "N_k is this amendment's §2 N_{k,all}" applies to every member, including
each member of a same-law group, unchanged. The slot rule changes coefficients only, never N_k.

**Variance of the nominal-law raw piece (a record-only statement).** It holds under i.i.d. toys with finite
covariance, independent ensembles, ddof 1, n ≥ 2 and a fixed production setup, before conditioning on screens computed
from the same draws (the prepass, clipcheck) and before the clip. For one ensemble,
Var tr(A·T) = 4L/n + 2Q/[n(n−1)], where L = μ₀ᵀAΣAμ₀ and Q = tr(AΣAΣ) for a fixed symmetric A. In the intact
M_G^raw the multipliers are 1/32 (this slot), 2/25 (the bound set) and 1/16 (one member at 1/4).

## 3. The same-law check (binds; fail-closed; after A0-L and A0-N's alignment, before any attrition decision)

- **Inputs bound before the comparison:** the production bank (sha), its ordered row ids, masks, base weights, the cell
  map and the dispatch code (shas).
- **Operands:** each truth's applied truth-side multiplier from the bound production dispatch (the multiplier the driver
  applies to w_truth; nominal ≡ 1). These are compared on the non-empty union of truth-passing and reco-passing rows
  of the production bank after A0-N's alignment, with pinned row ids, masks, base weights and dtype.
- **The test:** exact array equality. A0-N's replay tolerance is not used. The check stops on ±Inf, NaN, a non-positive
  multiplier, a shape or dtype mismatch, or an incomplete comparison.
- **Completeness:** the check covers **all 11 build truths**. closure_nuwro's artifact is resolved at A0-L and its
  production vector materialised by A0-N before the partition is signed. A missing or invalid vector for any truth
  stops.
- **The only passing partition:** {nominal, A7_mnvtune} plus nine singletons. Anything else stops for a ruling:
  another match (in any family), a split pair, or any stop above. **The partition record** is committed by sha. It holds the signed partition, each truth's applied-vector sha256
  (canonical float64 little-endian bytes in row order), the pair's two central divisors, the pre-release parity evidence
  and the shas of the bound inputs.
- **Later exclusions** (A0 feasibility failures after the partition) are committed separately, as an exclusion
  record. Rev 2's production A0-N pass for the retained set must reproduce the bound inputs, each retained truth's
  recorded applied-vector sha, and each surviving pair member's recorded central divisor, exactly. The written release cites that pass, the partition record, the exclusion record
  and the slot manifest, by sha.
- **Downstream parity, before release (A0-N/A1):** exact equality of the pair's central divisors, and identical
  likelihood, nuisance and lateral dispatch.
- **Downstream parity, after release (A3's pilot):** for the intact pair, nominal and A7_mnvtune each run
  independently through their own native path on the selected production backend, in both readings, with identical
  effective RNG inputs: the predeclared pilot seed 4,812,099 (rev 2 §9's pilot range) and any salts. Compared exactly:
  their independently produced central unfolds, clipped truths and masks, lateral outputs, and final normalised errors.
  This comparison is outside the bulk ensembles. Missing evidence counts as a mismatch. A mismatch stops
  bulk and blocks A4, with only two outcomes:
  - the amendment stops;
  - a fresh amendment, binding and calibration.

  The slot rule is never re-weighted under the bound sha. For a lone survivor, the pre-release evidence must stand
  without the lost member. If it does not, stop.

## 4. A0 failures and the slot (binds; sequenced)

1. §3's check runs first, on all 11 truths.
2. If it cannot be completed, stop. No slot rule applies to an unverified pair.
3. If it passes, later A0 feasibility failures follow §2's general rule. Rev 2 §7's ruling on a family that loses members
   applies, including whether a surviving A7_mnvtune (if nominal fails) carries the GENIE row.
4. If both pair members fail, the amendment stops.
5. **The slot manifest** (the retained truths, their slots, a_k, w_k and seed indices) is committed by sha before the
   release and before any residual or residual-derived summary exists (A2 pass/fail and maxima, pilot gates). Seeds
   are rev 2 §9's, unchanged. A failed truth's block is left unused.
6. **Every production entry point (primary, S-COMMON, the production sensitivities, the prints) reads the committed slot
   manifest, and every legacy F0b entry point reads the committed legacy weight table (§2). Each refuses if its input is
   missing or does not match its sha.** No code path falls back to 1/n_f.

## 5. The freeze, the binding, and the one print

- **What is hashed:** this amendment's text, which carries the director's §7 ruling. That sha joins C-BLIND's bound
  set with rev 2's, and the release also pins the signed partition record and the slot manifest by sha.
- **The only added print is the nominal-law influence.** It is on rev 2 §5's prohibition list. Its entry point refuses
  unless A4's freeze-and-commit record (rev 2 line 355) exists **and records this amendment's sha, the slot manifest's
  sha and the shas of the frozen inputs that form R and P**. A stale or non-matching record refuses.
  - **Definition:** Δ_G = PSD(R) − PSD(R − P), with R = Σ_retained a_k T_k (GENIE) and P = Σ a_k T_k over the retained
    nominal-law slot's members. The sign is with minus without. The other coefficients stay fixed (they sum to 1 − 1/S),
    so this is deletion influence.
  - **Printed:** tr(Δ_G); tr(C_rel⁻¹ Δ_G); and ûᵀ Δ_G û for û = s_j/‖s_j‖, j ∈ {genie_mec, nuwro, gibuu}. C_rel =
    C_rep/(f fᵀ) at reading `all`, with C_rep and f pinned by sha and cell order.
  - **Guards, in order:**
    1. inputs, before any normalisation or eigendecomposition: "invalid-f" if any f is non-finite or ≤ 0 (then
       tr(C_rel⁻¹Δ_G) prints "invalid-f"); "zero-norm" if ‖s_j‖ = 0 (then only that ûᵀΔ_Gû prints "zero-norm");
       "nonfinite" for any non-finite operand (that field only);
    2. C_rel's spectrum, after its eigendecomposition and before any inversion: "singular" if an eigenvalue is
       ≤ 1e-12 × its largest (then tr(C_rel⁻¹Δ_G) prints "singular");
    3. each computed result, before printing: "nonfinite" (that field only).

    Fields whose inputs pass still print. A diagnostic failure never touches the adoption path.
- **The 0.20 gate:** rev 1's three-family fraction Σ_f tr(M_f − M_f^raw)/tr(C_bias) on the frozen primary. If
  tr(C_bias) = 0, step 1 stops (rev 2 §2). Otherwise the gate passes iff the fraction ≤ 0.20 (equality passes). A failure
  is the amendment's failure, never a reason to re-weight.
- **V3-CAL:** its critical values and power (against 1.25² = 1.5625) are recomputed and frozen for this C_bias(T) and
  C_new(T, g) before V3 is unsealed, and the widths are checked against rev 1 §4.2's fixed rules.

## 6. Unchanged, and one booking note

- Unchanged: the build set (11 truths, intact), §9's seeds, A2's case selection, C-SIGN, the inventory and price (rev 2
  §8; A3 on m3246_g or Delta per A-P1). Losses scale the inventory per rev 2 §7.
- **The booking note (shared with rev 2):** rev 2 counts each truth's central unfold both in the pilot's 3 items and in
  2N + 4. If A3's binding reuses the pilot's unfold, the booking falls by 11 items (0.344 node-h at the CPU rate). A3's
  binding states which.
- What no weighting fixes: the common shift o oᵀ through three families; C-EINFL; R-add's prior-shift bracket.

## 7. The s_genie_mec substitution: the question and the DIRECTOR'S RULING

**What changes (intact family only; §2's attrition coefficients differ).** The GENIE family stands in for V_prior's
`s_genie_mec` row (`FDBIAS-DECLARATION.md:135, 183–184`). Its raw expectation weights move: nominal law 2/5 → 1/4, MEC
members 2/5 → 1/2, A7_genie_cv 1/5 → 1/4. The difference is (O_W2 + O_mec + O_cv − 3O₀)/20, a full matrix that is zero
exactly when O₀ is the mean of the other three. It gives no sign or size for the clipped replacement. It is not
confined to the s_genie_mec direction, and the clip and the x̂_T-versus-X_T transfer can shrink other directions too.

**The existing guards (rev 1 §4.2, `FDBIAS-DECLARATION.md:358–365`).**
- The median cell-width ratio must lie in [0.80, 1.25]. Its floor is the only anti-shrink rule.
- At most four cells above 1.5, none above 2; the whitened mean tr(C_rep⁻¹C_new)/16 ≤ 1.5625; and the muon-quadrant
  and E_avail projection caps. These are all ceilings. V3's G7 mean-χ²/ndf floor also applies at validation.
- Rev 2's S-SPAN directional ratio (< 0.80 is a flag; a variance ratio, width √0.8 ≈ 0.894) is computed at A4 step 2,
  before the freeze. Rev 1 also prints non-gating directional ratios along undercoverage eigenvectors
  (`FDBIAS-DECLARATION.md:369–372`).

**Alternatives:**
- (i) accept the (b1) family as the stand-in, with the existing guards;
- (ii) as (i), plus a pre-registered hold. **After A4's freeze and commit and before V3 is unsealed**, evaluate rev 2's
  S-SPAN ratio for j = genie_mec on the frozen candidate (reading `all`). A valid ratio **strictly below 0.80** holds
  the candidate for a recorded ruling, with a closed menu: (1) resume with the frozen candidate unchanged, or
  (2) withhold adoption and report the flag (the term stays pending). A non-finite ratio or an invalid denominator
  also holds. The flag does not attribute the shrink to the slot rule. Any change to the stand-in needs a fresh
  amendment, binding and V3-CAL before validation;
- (iii) restore the unreplaced s_genie_mec row when the ratio is < 0.80. Not offered as written: rev 2's formulas remove
  the whole prior and use a three-family bias term. This branch would first need its own binding: which rows are
  removed, how the kept GENIE prior enters the simulated scatter, which bias matrix feeds G1/G2, the clip gate, the
  widths and V3-CAL.

**Recommendation: (ii).**
- It computes nothing new.
- It sits after the freeze, so the realised value cannot steer the stand-in.
- Its menu cannot introduce a third coefficient vector.
- It targets the direction the reweight is most likely to shrink, without claiming that direction is the only one.

**THE DIRECTOR'S RULING (2026-12-02): option (ii), in this form, binding.**
- Rev 2's S-SPAN directional ratio along s_genie_mec is evaluated on the FROZEN full-replacement candidate, after A4's
  freeze and commit and before V3 is unsealed. It is a variance ratio: 0.80 as a variance is a width ratio of
  √0.80 ≈ 0.894.
- A valid ratio strictly below 0.80 HOLDS the run for a recorded director ruling. A non-finite ratio or an invalid
  denominator also holds.
- The only outcomes are "resume unchanged" and "pending". Any change to V_prior or the stand-in after a hold needs a
  fresh binding and a fresh calibration.
- Nothing steers the stand-in before the freeze. The guard list above is the corrected set. The table above is the
  intact family only, and the shift is not confined to s_genie_mec.
- C-BLIND's sha binds this post-ruling text together with the signed production partition, the slot manifest and this
  ruling (§5).

**Executing the ruling (binds; it adds no new choice):**
- **Sealing:** rev 2's A4 step 2 computes S-SPAN. Its value and flag for j = genie_mec are written to a sealed file
  and not disclosed until A4's freeze-and-commit record exists for this candidate: it must carry this amendment's sha,
  the slot manifest's sha and the shas of the C_rep, C_new and s_genie_mec operands that produced the sealed value. A
  stale or non-matching record leaves them sealed. Only then are they unsealed for the hold check.
- **Operands:** the build reference C_rep and the frozen replacement C_new at reading `all`, in relative units, and the
  prior row s = s_genie_mec in the same units and cell order, all pinned by sha.
- **The statistic:** v = C_rep⁻¹ s, ratio = vᵀ C_new v / (vᵀ C_rep v). The reference must be full rank (smallest
  eigenvalue > 1e-12 × largest).
- **HOLD** if the ratio is valid and < 0.80, or if the reference is rank-deficient, the metric unavailable, or the
  denominator non-positive or non-finite. A valid ratio of exactly 0.80 proceeds under the existing gates.
- **"Resume unchanged"** does not override the 0.20 clip gate or any other adoption condition. **"Pending"** ends this
  bound run. Any later amendment informed by the observed ratio records that it was made after seeing it.

## 8. Options considered and why they were not chosen (memo `a0d9c97b…`)

- **(a), collapse A7_mnvtune.** It would save about 20.2 node-h at N = 300: 604 items plus the prepass and pilot
  share, or 20.16 with central-unfold reuse. But it would rebind §9 and every "11", may change A2's selection, makes the
  nominal law a single A0 point of failure, and gives a noisier nominal-law piece (1/16 against 1/32).
- **(b2), the pooled residual.** It would lower the pair term by Q(2n+1)/[4n²(n−1)] at unit slot scale (÷16 at family
  scale), and halve the subtracted covariance on that slot. It needs a pooled-N̄ §5 clause and the independence
  condition, and it gives up member shares.
- **(c), the bound set with a caveat.** It would keep the nominal law at 2/5 (pre-clip) in the intact five-member GENIE
  averages (M_G^raw, M_f^{c,raw}, b̄_G) and at 2/15 = 2/(3·5) in the common mean ô. Elsewhere the equal-member pair
  share would be 2/3 in the three-member overlap aggregate, 2/7 in S-P, and 1 in S-6's dedicated prior family.

## 9. Inputs cited

- Rev 2 (`AMENDMENT-A-DRAFT-20261202.md`, `105d826a`): §2 lines 124–133; §4 lines 166–180; §5 lines 182–199; §7 lines
  209–375 (the A0 failure rule 266–275, the A3 pilot 324–338, A4 352–375 with the freeze at 355); §8 377–405; §9
  407–438; the release 440–462.
- `FDBIAS-DECLARATION.md:135, 142–148, 170–197, 217–220, 358–372, 406–431`.
- `fd_f0_regrade.py:103, 122, 135, 611`; `null-mnvtune_v1-J.json:158–400`.
- The memo, dispositions 1–3, and the round 1–3 reports.
