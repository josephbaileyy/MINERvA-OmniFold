# COVTOY-S read 1: dispositions in rev 4

- **Read 1:** codex-school, on rev 3 (sha256 `eaf0b3e0…`). Report sha256 `fb5babef…`. VERDICT REVISE: 3 BLOCKERs,
  7 MAJORs, 2 MINORs.
- **Governing ruling:** the director's ruling on read 1 (declaration §10, record R4).
- **Rev 3 is not committed.** Its bare absence claim in §9 fails the repository's absence-claims hook. That hook raises
  the same issue as MAJOR 7. The delta packet carries rev 3's bytes and the `diff -u` from rev 3 to rev 4.
- **Code:** `nd-unfolding/v2_f2d_covtoy_s.py`. **Tests:** `nd-unfolding/tests/test_v2_f2d_covtoy_s.py`, 21 tests.
- **Mutants:** 16, of which 15 are killed. The survivor is named equivalent below, and its output is in the packet.

| # | Finding | Disposition | Where |
|---|---|---|---|
| B1 | The surrogate's draws have covariance Cov(E₀) + (1 + 0.014²) S, not the band's Cov(E₀) + S | **FIXED by design** (record R4, item 1). The added shift sits outside (1 + 0.014 z), so Cov = Cov(E₀) + S exactly. **STOP test:** `CovarianceB1B3`, an exact enumeration at z = ±50 to 1e-10 of max\|S\|, plus `check_matched` on the construction. **Mutant:** the shift back inside the factor. Killed, and it fails 4 tests. | §3, §4; tests |
| B2 | The per-cell Gaussian bound can understate the shift (read 1's one-cell case: 0.7500 vs 0.5040) | **MOOT and TESTED.** The bound is withdrawn, since the term no longer exists (record R4, item 2). **STOP test:** `OneCellB2`. The reference simulator and the construction both give 0.7500, and the product model is held at 0.5040 by Φ. **Mutant:** the same one; it fails `test_the_construction_gives_0_75`. | §4; tests |
| B3 | The joint PSD inequality gives no coverage bound | **MOOT.** There is no cross term, so there is nothing to bound jointly. The joint reference uses the extended laws with C_T^S, and `check_matched` covers the full law set. It is closed by the same tests as B1. | §4 |
| M1 | The lateral convention is not explicit | **FIXED.** The term is s_b v_b ∘ γ, with v_b = ε_b U δ_b / 2, and v_b = 0 for a vanished band. The bracket is `v2_f2d_grade.surrogate` itself, held by `BaseCheck`. e = X̂ − T_i, with the toy's own truth. | §3, §5.1 (6) |
| M2 | OPEN (a)'s variance baseline is wrong | **WITHDRAWN** with OPEN (a). §2 now states joint independence of the added draws from the whole base toy, and §4 uses it for Cov(E₀ + A) = Cov(E₀) + S. | §2, §4 |
| M3 | Branches, family ledger and thresholds are unbound | **FIXED.** Both branches are named: 50, with a joint family only at K ≤ 18, and 2,000. The ledger comes from K and N. F_S = 108 or 114 in V2-F2D's scenario, and at most 136. α_S = 0.01 / F_S, with Holm within the per-cell families. | §5 |
| M4 | The grader mode's orchestration duties are unspecified | **FIXED.** §5.1 gives the 7-step sequence: K = 0, the all-ungradable exception, the gates before q, the freeze before scoring, the suppressed counts kept in Holm's divisor, and the tails after. No coupled draw path is needed, because nothing in the reference is scaled. | §5.1 |
| M5 | Admission and fail-closed checks for the new inputs | **FIXED.** Required inputs and their STOPs are listed, as are finiteness and positivity of U f, U x̂_T, U T_P, m̄, d_s, the shifts, T_i and X̂_i (in code: `transfer`, `period_terms`, `species_halfspans`, `surrogate_s`, each mutant-killed). `check_matched` runs on the full set, with the all-ungradable exception. M224-pub follows V2-F2D's omission rule. A failure after the roster freezes is a STOP. | §6 |
| M6 | Each readout verdict must be scoped to its test | **FIXED.** The PASS wording is per truth, binning and branch, at α_S and the 300-toy resolution. Ineligible and omitted families and suppressed bins are listed. The comparison with V2-F2D names the `all` branch. The director's limit sentence on the normalization is added (record R4, item 3). | §7 |
| M7 | The packet cannot authenticate binding claims | **FIXED.** §10 names records R1 to R8, and the delta packet carries each as an excerpt. R1, R2 and R4 are cross-session messages, quoted verbatim: no committed record holds them, and §10 says so. "C-COMPLETE and C-RERUN" was corrected: C-RERUN is A3 §6, and the class verifier is C-COMPLETE plus C-REPEAT (PR #1918, open). §9's absence claim is narrowed to what two lines of one file show. | §1, §9, §10 |
| m1 | Distinguish the sourced recipes from the new transfer | **FIXED.** Carrying d_s by γ, and the period term at U x̂_T, are marked as this declaration's extensions. The release forms are absolute, at f. | §3 |
| m2 | Citations and precision | **FIXED.** The citations are re-measured at main `5140b4ba2`, which moved since the packet's `7f34b244`: ENSEMBLE item 9 is `:722` and item 6 is `:716`; rev 3's §3.5 normalization citation left with OPEN (a)'s text; the law constructors are `fd_1b_null.py:65-80`. The precision point is MOOT: the bound and its 9.811 are withdrawn. | §0–§10 |

## The equivalent mutant

- **"period mean unchecked"** (`if resid > MEAN_TOL:` → `if False:`) survives. Algebraically, Σ e_P g_P = (Σ e_P r_P)
  / m̄ − Σ e_P = 1 − Σ e_P. `_shares` refuses |Σ e_P − 1| > 1e-12 before this line runs.
- So the residual exceeds 1e-12 only by floating roundoff at the boundary. No input that passes `_shares` reaches the
  refusal except there.
- The check is kept as the release recipe's assertion (`fd_ct_periods.py:432-435`, there at 1e-9).
  `Recipes.test_period_mean_is_zero_and_k_is_the_release_recipe` tests the identity.

## What rev 4 adds that read 1 did not see

- The construction code and its tests, which come before the mode's orchestration (record R4, item 4).
- The base surrogate is now V2-F2D's function, called as it is, rather than restated.
