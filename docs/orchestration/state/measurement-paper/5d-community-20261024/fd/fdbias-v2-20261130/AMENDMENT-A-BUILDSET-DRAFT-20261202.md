# FDBIAS Amendment A, build-set amendment (draft 1, 2026-12-02; options for the director; for the round-2 read)

**By** limitation-resolver, on the director's GO of 2026-12-02 for "the separate build-set amendment, as options".
Draft 1 applies every disposition in `reads/buildset-1/DISPOSITIONS.md` (`ee2cbf68…`, accepted by the director) to
draft 0 (`80ee90a9…`). It amends only Amendment A rev 2's build set (bound `105d826a`, §2: "The build set and families
are unchanged (§2.1, O-6)"). Nothing here changes the adapter package, A0-L, or any bound number until the director
rules. No residual, toy or grade has been opened. **It makes no recommendation.**

## 1. The finding

- **Same hypothesis.** A7_mnvtune's committed hypothesis is `docs/orchestration/state/s5p/ratios/nullsJ/null-mnvtune_v1-J.json`
  (sha256 `ceea00e7…`, schema `s5p-coarse-ratio/1`): MnvTune v1 over itself. **Checked by command:** its `rho` has
  length 243, and every entry is exactly 1.0 (min = max = 1.0). Its weight is therefore 1, the nominal truth law.
  - The adapter harness shows array_equal to ones (`AdapterII.test_mnvtune_weight_is_s5p_hypothesis_weight`), but on
    6,000 synthetic in-grid rows only.
  - The production check is §3(b)'s same-law partition.
- **The pin is F0's:** `fd_f0_regrade.py:103` (HYP), `:135` (the A7_mnvtune row, group "prior", own=None) and `:611`
  (`spec_of`).
- **The same toy law.** Under Amendment A both members are nuisance-drawn toys at r = 1, on disjoint seed blocks
  (rev 2 §9: 4,800,000 + 1,000·k). So b_nom and b_mnv are two independent, identically distributed estimates of the
  same μ₀, with E[b bᵀ − N] = μ₀μ₀ᵀ. In F0 the two rows used different estimators and were graded separately. **The
  double weight in an equal-member average of i.i.d. ensembles is this amendment's, not F0's.**
- Both round-1 reads ruled **DOUBLE-WEIGHTS** (Grok `1477c69d`, codex-school `425e72a8`). With rev 1's equal-member
  average (`FDBIAS-DECLARATION.md:142`) and n_GENIE = 5:
  - the nominal law's pre-clip coefficient in M_GENIE^raw is **2/5**, against 1/5 for each other GENIE member;
  - an equal average over the 4 distinct truths gives each **1/4**.

**Notation.** GENIE members k ∈ {nominal, A7_mnvtune, W2, A7_genie_mec, A7_genie_cv}, T_k = b_k b_kᵀ − N_k. The primary is
M_G^raw = Σ_k a_k T_k, then the per-family PSD clip M_G = PSD(M_G^raw), then C_bias = Σ_f M_f (rev 1; rev 2 §2,
lines 124–127).

## 2. Read this first: the options are different clipped terms

(a), (b1) and (b2) share a **pre-clip** expectation, but the PSD clip is nonlinear. Their clipped matrices, and so
C_bias, the 0.20 gate fraction, V3-CAL's numbers and C_new, differ in general. The director is choosing a clipped term.
No pre-clip identity below carries over to the clipped term.

## 3. The options

### (a) Collapse A7_mnvtune into nominal

- **The GENIE statistic:** n_G = 4. M_G^raw = (1/4) Σ over {nominal, W2, A7_genie_mec, A7_genie_cv} of T_k.
- **What changes in expectation** (the GENIE family stands in for V_prior's `s_genie_mec` row; `FDBIAS-DECLARATION.md:135`):

  | piece of E[M_G^raw] | bound / (c) | (a) and (b) |
  |---|---|---|
  | nominal law | 2/5 | 1/4 |
  | W2 + A7_genie_mec (the MEC members, own = genie_mec) | 2/5 | 1/2 |
  | A7_genie_cv | 1/5 | 1/4 |

  These differ whenever μ₀μ₀ᵀ is not the average of the other outer products. So the matrix that replaces `s_genie_mec`
  in C_new = C_rep − V_prior + C_bias changes in expectation, not only in noise.
  - **The director rules before A3 on the substitution for `s_genie_mec`.**
  - Rev 1 §4.2's width floors are the guard against a direction this shrinks.
- **Noise, on the nominal-law piece:** (a)'s (1/4)T_nom has variance (1/16)Var(T). The bound (1/5)(T_nom + T_mnv) has
  (2/25)Var(T). So (a) is quieter than the bound term on that piece, and noisier than (b) (§3(b), variance).
- **S-COMMON:** w_k = 1/(3·4) = 1/12 per GENIE member, and the family total stays 1/3. **M_f^c uses n_f = 4**, as M_f^raw
  does.
- **Voluntary, not an A0 failure.** Rev 2 §7's failure rule (lines 266–275) covers failing truths. (a) deletes a
  buildable truth, and it leaves the nominal law with **one point of failure**: if nominal later fails A0, nothing in
  the build still carries μ₀.
- **Seeds:** (a) rebinds rev 2 §9. Either k is compacted (every later truth's block moves), or k = 2 is left as a hole
  (and §9's "k = 1…11" is restated). §4's "all 11 build residuals" becomes 10. The director picks one with the option.
- **Price** (rev 2 §8 rate 0.031298 node-h per item):
  - A3: 604 items (18.904 node-h) fewer at N = 300, or 204 (6.385) at N = 100, leaving 6,040 items (189.04) or
    2,040 (63.85);
  - the prepass: 1.197 node-h fewer at N = 300, or 0.646 at N = 100;
  - the pilot: 33 → 30 items, which includes adapter (ii)'s share going 15 → 12 items (0.469 → 0.376 node-h);
  - A2 and C-SIGN are unchanged (rev 2 lines 299–304, 155–156).
  - **Reconciliation:** rev 2 counts each truth's central unfold both in the pilot's "3 items per truth" (§7 A3) and in
    2N + 4 (§8), a one-item-per-truth overlap (0.0313 node-h). Whether the pilot's unfold is reused is A3's binding's
    to say. These figures follow rev 2's counting as written.

### (b) Keep both members; weight each distinct truth law once (a same-law slot)

- **The GENIE statistic:** the same-law pair shares one slot with coefficient 1/4. The three other members keep 1/4
  each. Two forms:
  - **(b1), average of moments:** (1/4)[½(T_nom + T_mnv) + T_W2 + T_mec + T_cv]. The member coefficients are 1/8, 1/8, 1/4,
    1/4, 1/4.
  - **(b2), moment of the pooled residual:** b̄ = ½(b_nom + b_mnv), N̄ = ¼(N_nom + N_mnv), and
    (1/4)[(b̄ b̄ᵀ − N̄) + T_W2 + T_mec + T_cv]. **(b2) is printed as a unit:** its contribution to M_G^raw is
    (T_nom + T_mnv + b_nom b_mnvᵀ + b_mnv b_nomᵀ)/16, which has no per-member split.
  - A third form, the second moment of the literal 2N-toy pooled sample, is also unbiased. It is noted and not
    offered.
- **Unbiased pre-clip, under stated conditions.** (b1) needs only linearity. (b2) needs **independent seeds** (a
  cross-covariance C would leave ¼(C + Cᵀ) in the expectation) and **equal toy counts** (unequal counts would need
  precision weights and a different N̄). Both hold under rev 2 §9 and §7's N.
- **Variance (codex-school's derivation, round 1).** It holds under i.i.d. toys and the bound ddof-1 correction, not
  as a theorem for the LL5D nuisance law. Per slot, before the common 1/4, with n toys per ensemble,
  L = μ₀ᵀAΣAμ₀ and Q = tr(AΣAΣ) for a symmetric contrast A:

  | form | variance |
  |---|---|
  | (a) | 4L/n + 2Q/[n(n−1)] |
  | (b1) | 2L/n + Q/[n(n−1)] |
  | (b2) | 2L/n + Q/[4n(n−1)] + Q/(4n²) |

  (b2) and (b1) share the linear term, and (b2)'s pair term is strictly smaller when Q > 0.
- **The same-law rule, fail-closed and exact:**
  - It is computed truth-side, on A0-N's truth-array allowlist and before any build residual exists, on the
    production bank after A0-N's row alignment. It is bound to the ordered row ids, masks and base weights, covering
    both truth- and reco-passing rows, and to the same downstream construction (central divisor, lateral path).
  - The test is **exact array equality** of the 11 truths' weight vectors. A0-N's within-truth tolerance is not used,
    because same law means identical weights.
  - **It proceeds only if the partition is exactly {nominal, A7_mnvtune} plus 9 singletons.** It STOPS for a ruling
    on: a missing member, a split pair, any other match (including across families), a shape mismatch, a NaN, or a
    comparison that cannot be completed.
- **S-COMMON (both ô and the centred term):**
  - ô: w = 1/24, 1/24 for the pair and 1/12 for each other GENIE member. The total is 1/3, and the nominal law totals
    1/12, as in (a).
  - **M_f^c follows the slot rule.** In (b1) the weights on the centred debiased moments are 1/8, 1/8, 1/4, 1/4, 1/4. In
    (b2) b̄ is centred, with N_{b̄−ô} = N̄ + N_ô − 2(1/12)N̄. Rev 1's member-share print follows the slot rule too.
- **Failure of one pair member at A0:** the survivor takes the whole slot (coefficient 1/4; S-COMMON 1/12). Any other
  GENIE loss under (b) stops for a ruling, so that rev 2 §7's "survivors take equal shares" cannot reintroduce the
  double weight.
- **Adoption:** (b2) needs the adoption provision to accept the pooled covariance subtraction N̄ explicitly. Draft 1
  adds that clause.
- **What changes from F0:** the member slot and its toys stay. Only the combination rule changes, plus the same-law
  rule.
- **Price:** unchanged from rev 2.

### (c) Keep the bound set; print the 2/5 weight as a declared caveat

- **The GENIE statistic:** unchanged. Pre-clip: the nominal law 2/5 (two members at 1/5), and each other GENIE truth 1/5.
- **The caveat (wording kept as it was, director 2026-12-02):** "In the GENIE family's equal-member average, the nominal
  truth enters twice (nominal and A7_mnvtune, whose MnvTune-v1-over-itself hypothesis is ρ = 1), so it carries 2/5 of
  that family's pre-clip weight."
- **Where the double count stays, on purpose:** M_G (2/5), ô (2/15), M_f^c (2/5), and the descriptive family mean behind
  cos θ_j (μ₀ weighted 2/5, against 1/4 under (a) and (b)). The caveat sentence covers M_G. The others are listed here.
- **Under rev 2 §7's failure rule,** "survivors take equal shares" would remove the extra 1/5 by itself if one of the
  pair failed.
- **What changes from F0:** F0 used the same hypothesis file for A7_mnvtune and graded the two rows with different
  estimators. The i.i.d. double weight is this amendment's (§1).
- **Price:** unchanged.

## 4. The diagnostics (prints only; none gates, none changes the choice)

**s_k is dropped.** Draft 0's s_k = a_k tr(P₊T_kP₊)/tr(M_G) was unsound as a weight: it is signed, undefined when
tr(M_G) = 0, insensitive to eigenspace changes on removal, and inapplicable to (b2). Both reads showed this.

The replacements, all computed on the same toys:
1. **A paired option comparison (the primary diagnostic for the choice; Grok, round 1):** for the bound set and each
   option, the clipped matrix, its clipped fraction against 0.20, the whitened trace tr(C_rep⁻¹ M), and the eigenvalues
   of the whitened difference against the chosen option.
2. **The nominal-law influence (codex-school, round 1):** remove the whole nominal-law contribution (both members under
   (c); the slot under (b); the member under (a)), hold the other coefficients fixed, reclip, and print the signed
   change in trace and in variance along predeclared directions, including `s_genie_mec`.
3. Any print whose denominator is ≤ 1e-12 · tr(C_rep/(f fᵀ)) prints "undefined" (rev 2 §2's guard, applied to the new
   denominators).

**Not adopted:** Grok's per-direction share φ_{k,i} = a_k (v_iᵀ T_k v_i)/λ_i. On a kept direction where T_k is
indefinite, it is signed in the same way as s_k, so it cannot read as a weight.

## 5. The gate, V3-CAL and seeds (bound with whichever option is chosen)

- **The option is chosen and frozen before any build residual is read.** That covers the estimator, N, the grouping
  and the seeds (disjoint streams; within-truth pairing across readings kept).
- **The 0.20 gate is the three-family fraction** Σ_f tr(M_f − M_f^raw)/tr(C_bias) (rev 1; rev 2 line 126). It applies to
  the frozen option only. **The gate can come out differently under (a), (b1), (b2) and (c). That flip is made explicit
  by §4's print 1, which runs after the freeze and cannot change the choice.** A gate failure is that option's failure.
  It is no basis for switching options.
- **V3-CAL** is recomputed and frozen for the chosen C_bias(T) and C_new(T, g) before V3 is unsealed: the critical
  values, the power against the 1.25² deficit, and the width rules. A pass for one option licenses no other. The
  transfer formula C_bias(T) = diag(X_T) C_bias diag(X_T) keeps its form, and its content changes with the option.

## 6. What no option fixes

- The family sum still carries a common shift o oᵀ through each of the three families. S-COMMON measures only
  sensitivity to centring.
- C-EINFL (whether the scatter term absorbed mean error) is separate.
- R-add's prior-shift bracket (`FDBIAS-DECLARATION.md:194`) is untouched.
- The legacy S-POIS comparator keeps both historical rows, with its declared weighting and label.

## 7. Inputs cited (nothing opened beyond these)

- `AMENDMENT-A-DRAFT-20261202.md` (rev 2, `105d826a`): §2 lines 124–133; §4 lines 166–183; §7 lines 266–275 and the A3
  pilot and prepass lines 324–336; §8; §9 lines 416–424.
- `FDBIAS-DECLARATION.md:135, 142, 171, 177, 183–190, 194`.
- `fd_f0_regrade.py:103, 118–139, 611`.
- `null-mnvtune_v1-J.json` (the length-243 all-ones check).
- The adapter harness's A7_mnvtune case.
- The round-1 reports `1477c69d` and `425e72a8`, the build-set reads `77e52188` and `e9ac9f3c`, and DISPOSITIONS
  `ee2cbf68`.
