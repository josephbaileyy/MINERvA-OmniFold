# FDBIAS Amendment A, build-set amendment (draft 0, 2026-12-02; options for the director; for a two-family read)

**By** limitation-resolver, on the director's GO of 2026-12-02 for "the separate build-set amendment, as options". It
amends only Amendment A rev 2's build set (bound `105d826a`, §2: "The build set and families are unchanged (§2.1,
O-6)"). Nothing here changes the adapter package, A0-L, or any bound number until the director rules. No residual,
toy or grade has been opened for this draft.

## 1. The finding

- A7_mnvtune's committed hypothesis (`null-mnvtune_v1-J.json`, sha256 `ceea00e7…`) is MnvTune v1 over itself: ρ = 1 in
  all 243 cells. Its weight is exactly 1, the same truth law as nominal. The adapter harness checks this
  (`AdapterII.test_mnvtune_weight_is_s5p_hypothesis_weight`: array_equal to ones).
- The pin is inherited from F0: `fd_f0_regrade.py:103` (HYP), `:135` (the A7_mnvtune row) and `:611` (`spec_of`).
- Under Amendment A both members are nuisance-drawn toys at r = 1, on different seed slots. So b_nom and b_mnv are two
  independent estimates of the same μ₀, each with E[b bᵀ − N] = μ₀μ₀ᵀ.
- Both round-1 reads ruled it **DOUBLE-WEIGHTS** (Grok 1477c69d; codex-school 425e72a8, MAJOR):
  - rev 1's equal-member average (`FDBIAS-DECLARATION.md:142`, "each member gets an equal share") with n_GENIE = 5
    gives the nominal law a coefficient of **2/5** in M_GENIE^raw, against **1/5** for each other GENIE member;
  - an equal average over the 4 distinct GENIE truths would give each truth **1/4**.

**Notation.** GENIE members k ∈ {nominal, A7_mnvtune, W2, A7_genie_mec, A7_genie_cv}. T_k = b_k b_kᵀ − N_k. The
statistic is M_G^raw = Σ_k a_k T_k, then the per-family PSD clip, then C_bias = Σ_f M_f (rev 1; amendment §2).

## 2. Weights after the PSD clip: what can be printed

The clip M_G = V max(Λ, 0) Vᵀ is a nonlinear projection of the realised matrix. **No per-member weight exists after it**,
so the clipped matrix need not carry an exactly doubled (or exactly equal) nominal component. Each option below
therefore prints, beside its pre-clip coefficients a_k, a **post-clip share**. P₊ is the projector onto M_G^raw's
positive eigenspace, and

  s_k = a_k · tr(P₊ T_k P₊) / tr(M_G).

This is linear in the members once P₊ is fixed, and the shares sum to 1. It is a diagnostic print, not a weight used
anywhere. The draft adds it to §6's prints for all three options. Readers: is this the right post-clip quantity?

## 3. The options

### (a) Collapse A7_mnvtune into nominal

- **The GENIE statistic:** n_G = 4. M_G^raw = (1/4) Σ over {nominal, W2, A7_genie_mec, A7_genie_cv} of T_k.
  - Pre-clip coefficients: each distinct truth **1/4**; the nominal law 1/4 (from 2/5).
  - Post-clip: s_k as in §2, over 4 members.
  - Noise: one fewer independent estimate of μ₀μ₀ᵀ. M_G^raw's sampling noise on the nominal-law term rises relative to
    (b).
  - The clipped-fraction gate (0.20) is computed on a 4-member matrix.
- **S-COMMON:** w_k = 1/(3·4) = 1/12 for each GENIE member (from 1/15). Each family's total weight stays 1/3. ô and the
  centred c_k change accordingly.
- **What changes from F0:**
  - F0 graded A7_mnvtune as its own row, with expectation-mode f4 products against nominal's Poisson row-1 products. So
    F0's two rows differed by construction, and here they would not exist as two.
  - The amendment's §2 failure rule ("if a family loses some members … the director rules before A3 on whether the
    reduced family still stands for its V_prior row") applies by analogy. A7_mnvtune was F0's "prior"-group row 4
    (`fd_f0_regrade.py:135`, group="prior").
- **Price:** one truth fewer, so A3's inventory falls by 2N + 4 items and §8's price falls by one truth's share. Adapter
  (ii)'s pilot share falls from 15 items (0.47 node-h) to 12.

### (b) Keep both members and weight each distinct truth law once

- **The GENIE statistic:** the two same-law members share one slot. Pre-clip coefficients: **1/8** each for nominal and
  A7_mnvtune; **1/4** each for W2, A7_genie_mec and A7_genie_cv. The nominal law totals **1/4**, the same as (a). Two
  forms, for the readers:
  - (b1) average of moments: (1/4)[½(T_nom + T_mnv) + T_W2 + T_mec + T_cv];
  - (b2) moment of the pooled residual: b̄ = ½(b_nom + b_mnv), N̄ = ¼(N_nom + N_mnv) (independent seeds), and
    (1/4)[(b̄ b̄ᵀ − N̄) + T_W2 + T_mec + T_cv].

  Both are unbiased for the same expectation as (a). Both use the second ensemble, so the nominal-law term is less noisy
  than in (a). Post-clip: s_k as in §2, with the slot's two members reported both separately and summed.
- **The same-law rule (needed to make (b) general, not a special case):** two build members share a slot if and only if
  their truth-side weight vectors are array_equal on the production inputs. This is checked truth-side, before any
  residual exists (blind-safe, and part of A0-N's truth-side read). In the bound set it groups exactly {nominal,
  A7_mnvtune}. If the check finds any other group, it stops and the director rules.
- **S-COMMON:** w_k = 1/24 for nominal and A7_mnvtune, and 1/12 for the other three GENIE members. GENIE's total stays
  1/3, and the nominal law totals 1/12, the same as (a).
- **What changes from F0:** the member slot and its toys stay, so F0's row list is preserved. Only the combination rule
  changes: one new rule (same-law grouping) on top of rev 1's equal-member average.
- **Price:** unchanged from rev 2.

### (c) Keep the bound set; print the 2/5 weight as a declared caveat

- **The GENIE statistic:** unchanged. Pre-clip: the nominal law **2/5** (two members at 1/5), each other GENIE truth 1/5.
  Post-clip: s_k as in §2, printed beside the primary, with the nominal-law members summed.
- **S-COMMON:** unchanged. w_k = 1/15, so the nominal law carries 2/15.
- **The caveat (wording for the note, to be read):** "In the GENIE family's equal-member average, the nominal truth
  enters twice (nominal and A7_mnvtune, whose MnvTune-v1-over-itself hypothesis is ρ = 1), so it carries 2/5 of that
  family's pre-clip weight."
- **What changes from F0:** nothing. F0 carried the same degeneracy, graded as two rows.
- **Price:** unchanged.

## 4. What each option leaves open for the director

- (a) and (b) each change a bound construction after round-1 reads, so each needs its own read and a binding by sha.
  (c) changes only printed text and a print.
- All three keep the transfer assumption, the clip, the 0.20 gate and C_bias = Σ_f M_f unchanged.
- **I make no recommendation in this draft.** The director asked for options. The readers are asked which option, if
  any, leaves a residual double-count or changes the V_prior row's meaning.

## 5. Inputs cited (nothing opened beyond these)

- `AMENDMENT-A-DRAFT-20261202.md` (rev 2, `105d826a`): §2 lines 124–127; §4 lines 166–183; the failure rule at
  lines 262–275.
- `FDBIAS-DECLARATION.md:142, 171, 183`.
- `fd_f0_regrade.py:103, 135, 611`.
- The adapter harness's A7_mnvtune case.
- The round-1 reports 1477c69d and 425e72a8.
