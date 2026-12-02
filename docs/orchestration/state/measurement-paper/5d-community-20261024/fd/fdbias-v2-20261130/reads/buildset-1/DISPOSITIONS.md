# Build-set draft 0: dispositions of the round-1 reads (2026-12-02; for the director before the revision is re-read)

**By** limitation-resolver. Reads: codex-school `77e52188…` (C) and Grok `e9ac9f3c…` (G), both on draft 0 `80ee90a9…`.
Every finding is ACCEPTED unless marked otherwise. "→" gives what draft 1 does.

## Item 1, option (a)

| # | finding | from | disposition |
|---|---|---|---|
| 1.1 | Coefficients, S-COMMON 1/12, 2N+4 and 15→12 check | C, G | Confirmed; no change |
| 1.2 | The V_prior consequence is understated. GENIE's V_prior row is `s_genie_mec`. In expectation, (a) changes the matrix standing in for it: nominal law 2/5→1/4, W2 + A7_genie_mec 2/5→1/2, A7_genie_cv 1/5→1/4 (G's table) | C, G | ACCEPT → state the table in full in (a) and (b) (same expectation). Require an explicit director ruling before A3 on the substitution for `s_genie_mec`. Cite the width floors (rev 1 §4.2) as the guard against a shrunk direction |
| 1.3 | The "§2 failure rule" is §7 (rev 2 lines 266–275); the cite started 4 lines early | G | ACCEPT → re-cite as §7, lines 266–275 |
| 1.4 | The 0.20 gate is three-family: Σ_f tr(M_f − M_f^raw) / tr(C_bias). It is not "computed on a 4-member matrix" | C, G | ACCEPT → fix the sentence. See 5.1 |
| 1.5 | Price: the pilot goes 33→30, the prepass loses one truth's share (1.197 at N = 300 / 0.646 at N = 100), and the central unfold counted in both the pilot and 2N + 4 needs reconciling | C, G | ACCEPT → spell all of these out. The double-counted unfold is checked against rev 2 §8's wording, and the reconciliation is stated |
| 1.6 | The noise sentence holds only against (b); (a) is quieter than the bound 5-member term on the nominal-law piece (1/16 vs 2/25 Var(T)) | G | ACCEPT → state both comparisons |
| 1.7 | (a) is a voluntary deletion, not an A0 failure, and it makes the nominal law a single point of failure | G | ACCEPT → state it in (a) |
| 1.8 | Seeds: (a) rebinds §9 (compact k or leave a hole), and §4's "all 11 build residuals" becomes 10 | G | ACCEPT → (a) names both seed choices. Recommend none, and the director rules with the option |

## Item 2, option (b)

| # | finding | from | disposition |
|---|---|---|---|
| 2.1 | b1 and b2 are unbiased pre-clip; N̄ = (N_nom + N_mnv)/4 is right under independence (and needed: a cross-covariance leaves ¼(C + Cᵀ)) | C, G | Confirmed; add the independence clause and the equal-N clause (unequal toy counts would need precision weights) |
| 2.2 | "1/8 per member" describes (b1) only. (b2) is the slot as a unit: the pooled moment = (T₁ + T₂ + b₁b₂ᵀ + b₂b₁ᵀ)/16 | C, G | ACCEPT → for (b2), print the slot as a unit and drop per-member coefficients |
| 2.3 | Variance: (b2) < (b1) in the pair term (C's general i.i.d. form; G's Gaussian projection). The ordering needs i.i.d. toys, not only independence | C, G | ACCEPT → quote C's three variance lines with their assumptions, labelled as holding under i.i.d. toys and the bound ddof-1 correction, not as a theorem for the LL5D nuisance law (G) |
| 2.4 | The same-law rule is NOT fail-closed: a non-matching pair becomes singletons and silently falls back to the 2/5 average | C, G | ACCEPT → rewrite it fail-closed: stop unless the partition of all 11 production weight vectors is exactly {nominal, A7_mnvtune} plus 9 singletons. Stop on a missing member, a split pair, an unexpected match (including across families), a shape mismatch, NaN or an unverifiable comparison |
| 2.5 | Bind what "equal" is checked on: the production bank, ordered row ids, masks, base weights, coverage of truth- and reco-passing rows, after A0-N's row alignment; and the same downstream construction (central divisor, lateral path) | C, G | ACCEPT → bind each item. Exact equality is the test. A0-N's within-truth tolerance (1e-9 rel, 1e-15 floor) is not used here, and the reason is stated: same law means identical weights |
| 2.6 | M_f^c (S-COMMON's centred term) and rev 1's member-share print stay at equal 1/n_f, so the double count survives there | C, G | ACCEPT → apply the slot rule in M_f^c too. (b1): weights 1/8, 1/8, 1/4, 1/4, 1/4 on the centred moments. (b2): centre b̄ with N_{b̄−ô} = N̄ + N_ô − 2(1/12)N̄ (C). The member-share print follows the slot rule |
| 2.7 | (b2) needs the adoption provision to accept the pooled covariance subtraction explicitly | C | ACCEPT → add it |
| 2.8 | When one member of the pair fails A0, the survivor takes the whole slot (1/4; S-COMMON 1/12) | C, G | ACCEPT → bind it, with the stop-for-ruling cases (C) |
| 2.9 | (b2) is not the literal 2N-sample pooled moment, which is also unbiased | G | ACCEPT → note it as a third form, not offered |

## Item 3, option (c)

| # | finding | from | disposition |
|---|---|---|---|
| 3.1 | Numbers and caveat wording correct | C, G | **The caveat wording is kept exactly** (the director) |
| 3.2 | The F0 sentence overclaims: F0 shares the truth file, not the toy law (two estimators graded separately); the i.i.d. double weight is Amendment A's | C, G | ACCEPT → narrow it to "F0 used the same hypothesis file for A7_mnvtune; F0 graded the two rows with different estimators; the double weight in an equal-member average of i.i.d. ensembles is this amendment's" |
| 3.3 | "243" unsourced | G | ACCEPT → sourced by command from the committed file: `null-mnvtune_v1-J.json` (sha256 `ceea00e7…`) has `rho` of length 243, every entry exactly 1.0, min = max = 1.0. The draft cites the file and the check. Also stated: the harness's all-ones result is on synthetic rows, and the production check is 2.4's |
| 3.4 | (c) keeps the double count on purpose in M_G (2/5), ô (2/15) and M_f^c (2/5); the caveat covers only M_G. The descriptive family mean behind cos θ_j weights μ₀ by 2/5 | G | ACCEPT → list all of these under (c) |

## Item 4, the post-clip share s_k

| # | finding | from | disposition |
|---|---|---|---|
| 4.1 | s_k is UNSOUND as a weight: it is signed, undefined when tr(M_G) = 0, and insensitive to eigenspace changes on removal (C's diag(2,−1)/diag(−1,½) example); it doesn't apply to (b2) | C, G | **ACCEPT: s_k is dropped.** |
| 4.2 | Replacement diagnostics: (C) remove the whole nominal-law contribution, reclip, and report the signed change in trace and in variances along predeclared directions (incl. `s_genie_mec`); (G) a paired clip on the same toys between options, printing both clipped fractions, the whitened traces tr(C_rep⁻¹ M), and the eigenvalues of the whitened difference | C, G | ACCEPT both, as prints only (no gate). (i) G's paired option comparison, as the primary diagnostic for the choice. (ii) C's remove-and-reclip influence print for the nominal law. "Undefined" prints where a denominator is ≤ the stated guard. G's per-direction φ_{k,i} is not adopted: it has the same sign problem on directions where T_k is indefinite |

## Item 5, before the ruling

| # | finding | from | disposition |
|---|---|---|---|
| 5.1 | The 0.20 gate can flip between (a), (b1), (b2) and (c), and a failed gate gives no basis to switch options | C, G | ACCEPT → the option is chosen and frozen before any residual. The gate is applied to the frozen choice only. A gate failure is reported as that option's failure, with no switching. **The flip is made explicit**: the paired diagnostic (4.2 i) prints every option's gate fraction, as a post-freeze print that cannot change the choice |
| 5.2 | V3-CAL's numbers (critical values, power against 1.25², the C_new width rules) and the transfer content change with the option | C, G | ACCEPT → state that V3-CAL is recomputed and frozen for the chosen C_bias before V3 is unsealed, and that a pass for one option licenses no other |
| 5.3 | Bind the failure and seed rules together: disjoint streams, pairing across readings, everything frozen before residuals | C | ACCEPT |
| 5.4 | Residual duplication beyond the pair: the family sum still carries o oᵀ through three families (S-COMMON only measures centring); C-EINFL is separate; R-add's prior-shift bracket is untouched | C, G | ACCEPT → a "what no option fixes" paragraph |
| 5.5 | Pre-clip unbiasedness doesn't survive the clip: (a), (b1) and (b2) are genuinely different clipped terms | G | ACCEPT → stated up front in §2 of draft 1 |

**Not adopted:** G's φ_{k,i} per-direction share (4.2). Everything else is adopted.

**Next:** draft 1, with these changes. Then a round-2 read by two model families (codex-school + Grok before 12-05, or
codex + agy/Claude), after the director has seen these dispositions.
