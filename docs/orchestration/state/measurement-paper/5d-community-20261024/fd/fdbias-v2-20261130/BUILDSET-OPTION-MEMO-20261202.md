# Build-set option memo: one recommendation (2026-12-02; for the director's ruling before draft 2)

**By** limitation-resolver, on the director's instruction to narrow to one option. The sources are draft 1
(`fbcc18fa…`), its round-2 reads (codex-school `3e5911bf…`, agy `53af0f68…`), and the round-1 reads and dispositions.

## Recommendation: (b1), the same-law slot with an average of moments

The pair {nominal, A7_mnvtune} shares one GENIE slot at 1/4: M_G^raw = (1/4)[½(T_nom + T_mnv) + T_W2 + T_mec + T_cv]. The
same rule applies in ô, N_ô, M_f^c and the member-share print.

| criterion | (b1), recommended |
|---|---|
| **Bias treatment** | Removes the double weight in the primary and in every place both reads found it: M_f^raw, ô, M_f^c, the member shares and the descriptive family mean. The nominal law gets 1/4, as each distinct truth does. It is linear, so member shares are defined (1/8, 1/8, 1/4, 1/4, 1/4) and both reads' "no per-member split" objection to (b2) does not arise. |
| **V_prior effect** | In expectation the GENIE stand-in for `s_genie_mec` changes: the nominal law 2/5→1/4, the MEC members 2/5→1/2, A7_genie_cv 1/5→1/4. (a) changes it identically. This is the substitution the director must rule on before A3 under any de-duplicating option. |
| **Seeds and rebinding** | None. All 11 truths, §9's k = 1…11 blocks, A2's selection and every "11" in rev 2 stay as bound. |
| **A0 single point of failure** | Avoided. If one pair member fails A0, the survivor takes the whole slot, so μ₀ is still carried. |
| **Price** | Unchanged from rev 2 §8: the same inventory, on m3246_g or Delta per A-P1. |
| **New text needed** | The fail-closed same-law partition (exact, truth-side, before residuals; it stops unless the partition is exactly {nominal, A7_mnvtune} plus 9 singletons), the slot rule everywhere, and the one-member-failure rule (resolving agy's collision between the missing-member STOP and survivor-takes-slot). |

## What each rejected option would have cost

- **(a), collapse A7_mnvtune.**
  - It saves 604 items (18.904 node-h-equivalent) at N = 300.
  - It rebinds §9's seeds (compact, or a hole at k = 2) and every "11" that becomes 10 (rev 2 lines 168, 347, 382–385,
    394). It may change A2's selection (agy: draft 1's "A2 unchanged" is false).
  - It makes the nominal law a single A0 point of failure.
  - It has the same V_prior change as (b1), and its nominal-law piece is noisier than (b1)'s (one ensemble, not two).
- **(b2), the pooled residual.**
  - Its only gain is the pair term: Q/[4n(n−1)] + Q/(4n²), against (b1)'s Q/[n(n−1)], about half, both O(Q/n²).
    The linear term 2L/n is the same.
  - At N = 300 the pair term matters only when the nominal-law bias is below a single ensemble's noise, which is
    where that term is near zero anyway.
  - It costs a normative adoption clause for N̄, the equal-N and independence conditions, and the loss of member
    shares (the slot prints only as a unit).
- **(c), keep the bound set with a caveat.**
  - It costs no text change in the build, but keeps a known MAJOR (both round-1 reads): the nominal law at 2/5 in M_G,
    2/15 in ô, 2/5 in M_f^c and in cos θ_j's family mean.
  - The caveat would disclose rather than fix it. Its inventory was incomplete in both round-2 reads.
  - A one-member A0 failure would silently change the weighting (survivors' equal shares).

## What all options share (and draft 2 states once)

- Every option rests on the production premise that A7_mnvtune's weight equals nominal's. (b1) makes it an explicit
  fail-closed gate.
- The clipped term differs from any pre-clip identity.
- V3-CAL is recomputed for the chosen C_bias.
- The 0.20 gate is three-family and applies to the frozen choice only.

**If (b1) is ruled:**
- Draft 2 develops (b1) only, in normative text, with a short "options considered" section.
- The cross-option prints go. Draft 1's §4 print 1 was the source of both reads' "for the choice" contradiction. Only
  the nominal-law influence print stays, defined with its metric, sign and directions, as a post-freeze print on §5's
  prohibition list.
- Dispositions 2 close every item about (a), (b2) or (c) as "moot: option not chosen".
