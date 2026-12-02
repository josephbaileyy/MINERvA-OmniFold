# FDBIAS Amendment A, build-set amendment: the same-law slot (draft 2, 2026-12-02; for the round-3 read)

**By** limitation-resolver. **The director chose option (b1) on 2026-12-02** (`BUILDSET-OPTION-MEMO-20261202.md`,
`a0d9c97b…`). This draft develops (b1) only, in normative text. It applies `reads/buildset-2/DISPOSITIONS.md` (the
round-2 reads `3e5911bf…` and `53af0f68…`). It amends only Amendment A rev 2's build-set weighting (bound `105d826a`,
file `AMENDMENT-A-DRAFT-20261202.md`, referred to below as "rev 2"). **The s_genie_mec substitution (§7) is a separate
question for the director, ruled before A3.** No residual, toy or grade has been opened.

## 1. The finding (unchanged in substance)

- A7_mnvtune's hypothesis `docs/orchestration/state/s5p/ratios/nullsJ/null-mnvtune_v1-J.json` (sha256 `ceea00e7…`) is
  MnvTune v1 over itself. Checked by command: its `rho` has length 243, every entry 1.0. F0 pins it at
  `fd_f0_regrade.py:103,135,611`.
- Under rev 2, nominal and A7_mnvtune are i.i.d. nuisance-drawn ensembles of the same truth law at r = 1, on disjoint
  seed blocks (rev 2 §9). Rev 1's equal-member average therefore gives that law 2/5 of the GENIE family's assigned
  pre-clip coefficient. This i.i.d. double weight is Amendment A's. In F0 the two rows were different estimators,
  graded separately.

## 2. The same-law slot (binds)

**Notation.** T_k = b_k b_kᵀ − N_k, with N_k as rev 2 §2's N_{k,all}. A **same-law group** is a set of build members
that the same-law check (§3) verifies to have identical applied weights. A group counts as **one slot**: its members
share the slot's coefficient equally. Every other member is its own slot.

**The GENIE family statistic (intact family):**
- M_G^raw = (1/4)[½(T_nom + T_mnv) + T_W2 + T_mec + T_cv], so the member coefficients are a = (1/8, 1/8, 1/4, 1/4, 1/4).
- M_G = PSD(M_G^raw), with rev 1's clip unchanged. C_bias = Σ_f M_f, unchanged.
- Under linearity this is unbiased for the slot-weighted raw expectation. No pooled covariance enters, and the
  equal-toy-count condition does not arise.

**S-COMMON (rev 2 §4), with the slot rule:**
- **Weights:** w_k = (1/3)·(slot coefficient). That is 1/24, 1/24 for the pair and 1/12 for each other GENIE member;
  NuWro 1/12 each and GiBUU 1/6 each are unchanged. The GENIE total is 1/3, and the nominal law totals 1/12.
- **ô and its noise:** ô = Σ_k w_k b_k and N_ô = Σ_k w_k² N_k. So the pair contributes (N_nom + N_mnv)/576, each other
  GENIE or NuWro member N_k/144, and each GiBUU member N_k/36.
- **The centred term:** c_k = b_k − ô, with N_{c_k} = N_k + N_ô − 2 w_k N_k (rev 2 §4's formula, with these w_k).
  M_G^c = PSD((1/4)[½((c_nom c_nomᵀ − N_{c_nom}) + (c_mnv c_mnvᵀ − N_{c_mnv})) + Σ_{k∈{W2,mec,cv}} (c_k c_kᵀ − N_{c_k})]),
  clipped once per family. C_bias^common = Σ_f M_f^c + PSD(ô ôᵀ − N_ô).

**The member-share print (rev 1):** five shares a_k · tr(T_k)/tr(M_G^raw), with a_k as above, summing to 1. The
pair's two shares are also printed summed, as the nominal law's realised raw trace share. The assigned coefficient is
1/4, and the realised raw trace share can differ from it. The clipped matrix has no fixed share. Rev 2 §2's
denominator guard applies unchanged.

**Every other place that averages GENIE members uses the slot rule:**
- the descriptive family mean b̄_G behind cos θ_j and ‖b̄_j‖/‖s_j‖ (`FDBIAS-DECLARATION.md:186–187`), so
  b̄_G = Σ a_k b_k;
- the overlap summary (`FDBIAS-DECLARATION.md:190–191`);
- V1's leave-GENIE-out grading (`FDBIAS-DECLARATION.md:217–220`);
- the sensitivities S-N, S-Q, S-P, S-CLIP, S-M2, S-mean, S-POIS, R-add and S-6. Under S-6, nominal and A7_mnvtune form
  the "prior" family on their own, and as one same-law group that family is one slot. Under S-Q/S-P's seven-member
  GENIE, the pair is one slot of six.

**§5's inputs (normative text):** rev 2 §5's condition "N_k is this amendment's §2 N_{k,all}" applies to every member,
including each member of a same-law group, unchanged. The slot rule changes coefficients only, never N_k.

**Variance of the nominal-law raw piece (a print-free statement, for the record).** Under i.i.d. toys with finite
covariance, independent ensembles, the bound ddof-1 correction and n ≥ 2, for a fixed production setup: before
conditioning on acceptance screens computed from the same draws (the pre-bulk prepass, clipcheck) and before the PSD
clip, Var tr(A·T) for one ensemble is 4L/n + 2Q/[n(n−1)], with L = μ₀ᵀAΣAμ₀ and Q = tr(AΣAΣ) for a fixed symmetric
16×16 A. In M_G^raw the nominal-law piece carries variance multipliers 1/32 (this slot), 2/25 (the bound set) and 1/16
(a single member at 1/4). This is no guarantee about the clipped term.

## 3. The same-law check (binds; fail-closed; before any build residual)

- **What is compared:** the applied truth-side weight of each truth on the production bank after A0-N's row
  alignment. That is the per-row multiplier the driver applies to w_truth (nominal: identically 1), on the union of
  truth-passing and reco-passing rows, with pinned row ids, masks, base weights and dtype.
- **The test:** exact array equality. A0-N's within-truth replay tolerance is not used. The check also stops on any
  ±Inf, NaN, non-positive multiplier, shape or dtype mismatch, or a comparison that cannot be completed.
- **Scope:** the 10 truths that have truth-side vectors at A0-N. closure_nuwro's ratio is A0-N's to resolve, and it
  joins the comparison once resolved.
- **The required result:** exactly one group of size 2, {nominal, A7_mnvtune}, and every other truth a singleton.
  Anything else stops for the director's ruling: another match (including across families), a split pair, or a
  missing or invalid vector.
- **The same downstream construction:** the pair must share the central divisor and the likelihood, nuisance and
  lateral construction. The truth-side and code-path parts are checked at A0-N/A1. The central-unfold and lateral-path
  parity exists only after release, so it is checked in A3's pilot (rev 2 §7), and a mismatch there stops A3 for a
  ruling.

## 4. A0 failures and the slot (binds; sequenced)

1. The same-law check (§3) runs first, on the truth-side vectors.
2. **If it cannot be completed** (a pair member's vector is missing or invalid): stop for a ruling. No slot rule
   applies to an unverified pair.
3. **If it passes and exactly one pair member later fails another A0 feasibility check:** the verified survivor takes
   the whole slot (coefficient 1/4; S-COMMON weight 1/12; N_ô contribution N/144). Rev 2 §7's ruling for a family
   that loses members ("the director rules before A3 …"; "surviving reweights do not stand in for a generator-prior
   row automatically") still applies. In particular, if nominal fails and A7_mnvtune survives, the director rules on
   whether that reweight carries the GENIE row.
4. **If both pair members fail:** stop. The amendment does not proceed without the nominal law.
5. **If another GENIE member fails while the pair survives:** the slot rule holds (the pair is one slot), rev 2 §7's
   survivor rule applies to the slots, and the director rules before A3.
6. **The retained set, its slots and the seed map** are bound and committed before the release and before any
   residual or residual-derived summary (A2 pass/fail and maxima, pilot gates) exists. Seeds are rev 2 §9's, unchanged.
   A failed truth's block is left unused.

## 5. The freeze, and the one print

- **This amendment's sha is added to C-BLIND's bound set** with rev 2's, so the slot rule cannot change after binding.
- **Nothing option-comparing is computed.** The only added print is the nominal-law influence. It is on rev 2 §5's
  prohibition list, and it runs after A4's freeze and commit (rev 2 §7 A4 step 3):
  - **Definition:** Δ_G = PSD(R) − PSD(R − P), where R = M_G^raw (§2) and P = (1/8)(T_nom + T_mnv), the slot's whole
    contribution. The sign is with minus without. The other coefficients stay fixed (they sum to 3/4), so this measures
    deletion influence, not reweighting.
  - **Printed:** tr(Δ_G); the whitened trace tr(C_rel⁻¹ Δ_G), with C_rel = C_rep/(f fᵀ) at reading `all` (rev 2 §2's
    relative units); and ûᵀ Δ_G û for û = s_j/‖s_j‖ (the relative-unit prior rows) for j ∈ {genie_mec, nuwro, gibuu}.
  - **Non-finite operands** print "nonfinite". The print cannot change any adoption rule.
- **The 0.20 gate** is rev 1's three-family fraction Σ_f tr(M_f − M_f^raw)/tr(C_bias) on the frozen (b1) primary. If
  tr(C_bias) = 0, step 1 stops (rev 2 §2). Otherwise the fraction is evaluated for every positive tr(C_bias). A gate
  failure is the amendment's failure, never a reason to change the weighting.
- **V3-CAL** is recomputed and frozen for this C_bias(T) and C_new(T, g) before V3 is unsealed (critical values, power
  against 1.25², the width rules). The transfer formula keeps its form.

## 6. Unchanged

- The build set (11 truths), §9's seeds, A2's case selection, C-SIGN, the inventory and price (rev 2 §8; A3 on
  m3246_g or Delta per A-P1).
- What no weighting fixes: the common shift o oᵀ carried through three families (S-COMMON measures centring only);
  C-EINFL; R-add's prior-shift bracket (`FDBIAS-DECLARATION.md:194`).

## 7. QUESTION FOR THE DIRECTOR (ruled before A3, not by this draft): the s_genie_mec substitution

**What changes.** The GENIE family stands in for V_prior's `s_genie_mec` row (`FDBIAS-DECLARATION.md:135`). Under
(b1) its raw expectation weights are nominal law 1/4 (was 2/5), MEC members W2 + A7_genie_mec 1/2 (was 2/5),
A7_genie_cv 1/4 (was 1/5). This change, (O_W2 + O_mec + O_cv − 3O₀)/20 with O_k = μ_kμ_kᵀ, is nonzero whenever μ₀μ₀ᵀ
differs from the other three's mean. The clipped replacement's expectation is not given by this identity.

**The guard that exists.** Rev 1 §4.2's width rules are aggregate: median cell-width ratio ≥ 0.80, max ≤ 2, the whitened
trace. A single correlated direction can shrink while they pass. S-SPAN's directional ratio < 0.80 is only a flag.

**Alternatives:**
- (i) accept the (b1) family as the stand-in, with the existing guards;
- (ii) accept it, and make S-SPAN's directional ratio along s_genie_mec a **stop for a ruling** (not a gate) when it
  is < 0.80;
- (iii) keep V_prior's s_genie_mec row unreplaced (no GENIE replacement) if that ratio is < 0.80.

**Recommendation: (ii).** It costs nothing extra (S-SPAN is already computed). It targets exactly the direction this
reweight can shrink, and it leaves the choice with the director rather than a fixed rule. (iii) would pre-commit a
structural change on one statistic.

## 8. Options considered and why they were not chosen (from the memo, `a0d9c97b…`)

- **(a), collapse A7_mnvtune.**
  - It would save 604 items (18.904 node-h-equivalent) at N = 300 (about 20.2 node-h with the prepass and pilot).
  - It would rebind §9's seeds and every "11" (rev 2 lines 168, 347, 382–385, 394, 420), may change A2's selection, and
    makes the nominal law a single A0 point of failure.
  - It has the same V_prior change, with a noisier nominal-law piece (multiplier 1/16 against 1/32).
- **(b2), the pooled residual.**
  - It would lower only the pair term, by Q(2n+1)/[4n²(n−1)], and halve the subtracted covariance on that slot.
  - It would need a normative pooled-N̄ clause in §5, give up member shares, and add the independence condition.
- **(c), the bound set with a caveat.**
  - It changes nothing, but keeps the nominal law at 2/5 (pre-clip) in M_G^raw and M_f^{c,raw}, 2/15 in ô, and in
    b̄_G, the overlap summary, V1 and the sensitivities.
  - It would have relied on a caveat whose inventory both round-2 reads found incomplete.

## 9. Inputs cited

- Rev 2 (`AMENDMENT-A-DRAFT-20261202.md`, `105d826a`): §2 lines 124–133; §4 lines 166–180; §5 lines 182–199; §7
  lines 209–375 (A3 pilot and prepass at 324–336, A4 at 352–375, the failure rule at 266–275); §8; §9 lines 407–438.
- `FDBIAS-DECLARATION.md:135, 142, 170–179, 186–187, 190–191, 194, 217–220, 358–372`.
- `fd_f0_regrade.py:103, 135, 611`; `null-mnvtune_v1-J.json`.
- The memo `a0d9c97b…`, the dispositions, and the round-1 and round-2 reports.
