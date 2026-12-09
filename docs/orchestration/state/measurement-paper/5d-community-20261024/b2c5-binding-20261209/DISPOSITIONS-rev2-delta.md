# B2C5 declaration: dispositions of the rev 2 delta read

**The read:** codex-school, gpt-6.2-sol, high, read-only. It covered rev 1 → rev 2 and `DISPOSITIONS-rev1.md`, from a
packet of excerpts. VERDICT: REVISE.
- Of the 11 rev-1 findings, 5 are RESOLVED and 6 PARTLY resolved.
- New findings: two BLOCKERs, two MAJORs and three MINORs.
- The report is committed as `reads/rev2-delta/report.txt`.

**The review cap.** The one delta read that a BLOCKER gets is now spent. Rev 3 fixes every item below. Whether rev 3
binds on this fix commit, or gets a narrow read of the two new BLOCKERs' fixes first, is the director's call. The
lane's recommendation and default are in the milestone message.

## The rev-1 findings still PARTLY resolved

| # | what the delta read found open | disposition | where in rev 3 |
|---|---|---|---|
| 1 | the receipt's instructions conflict when one call returns and the other raises | FIXED, together with the new MAJOR on partial execution, below | §5 |
| 3 | the independence of the observed residual from the replica estimate is not stated | FIXED: assumption 5. The simulation separates the two by streams. For the data it is an assumption | §3 |
| 4 | the label covers the correlation boundary only, while rank selection also aborts calls. Holm's level should be called nominal | FIXED. "Rank selection" states that a reported p comes only from calls whose every simulated matrix kept full rank, with the read's 38 % example. Every printed level, Holm's included, is labelled nominal | §3; §5 |
| 6 | the accepted Gaussian input can still be indefinite | FIXED, together with new BLOCKER 1, below | §2; §3 |
| 10 | "12,000 draws per call" is too broad | FIXED: "at most", with the three ways a call draws fewer. The K are named as pre-support upper bounds. The 100,000-draw option costs 8.5×, not 10× | §7; §9 |
| 11 | the module's merge commit and its last branch commit are not distinguished | FIXED: merge commit `372008987`, last branch commit `73225afa0` | header |

Findings 2, 5, 7, 8 and 9 were RESOLVED. Two notes from those rows are taken up:
- **(5)** The regression test inspects the actual arguments of `check_matched`, because the max-entry tolerance
  passes either input (7.92e-15).
- **(7)** The exposure shares and k come at full precision from `fd_ct_5b_periods.json:67-78`.

Both are in §2 and §6.

## The new findings

| # | finding | disposition | where in rev 3 |
|---|---|---|---|
| N1 | BLOCKER: `multivariate_normal(method="eigh")` samples \|λ\|, so the sampled covariance can differ from the checked one in a weak, scored direction (+49.2 % at K = 224, with `check_matched` returning 0 and no NumPy warning) | FIXED. The driver samples the Gaussian from its own factor R = V·√max(Λ, 0), and the covariance actually sampled, S = G₊ + Σ law covariances, is checked. Besides `check_matched` (entry by entry), S must match C_eff in the χ²'s whitened metric: the spectral norm of Λ_e^(−1/2) Wᵀ (Ŝ − Ĉ) W Λ_e^(−1/2) at most 1e-6, on the correlation scale. The read's case, rebuilt on one low-variance bin so that it passes the module's cuts, is a test. It STOPs under both `eigh`'s \|λ\| (+49.2 %, whitened norm 0.49) and the clipped factor (+24.6 %, 0.25), while both max-entry misses are inside 1e-12. The same geometry rotated off the bin axes fails the correlation cut and is withheld anyway. The warning rule is dropped as an enforcement. A measured check gives the whitened roundoff of legitimately built matrices: 3.5e-7 at a correlation condition number of 9.4e9, just under the module's cut | §3 "The Gaussian's factor", "The covariance actually sampled"; §6 |
| N2 | BLOCKER: disjoint events do not prove independence. Zero MC error is not distinguished from unquantified MC error | FIXED. Three classes: (a0) no Monte Carlo; (a1) quantified, AND independence shown affirmatively by a cited record (disjoint events, its own streams, no random input of the measurement); (a2) everything else. Only (a1) adds a block. (a2) is labelled and never "disfavoured" | §1; §2; §5; §6 |
| N3 | MAJOR: one rule for partial execution; unrun diagnostics; 0/0 ratios; map `Refusal` and the promoted warning to a pair STOP | FIXED. One status per pair (GRADED, WITHHELD or STOP). Statistic fields of both calls are withheld unless GRADED, and that takes precedence. Diagnostic fields are per call, from a returned record or "unavailable". Unrun preflight fields are "not run: <step>". A zero block is written as "zero block". The exception list that ends only a pair: Chi2NullRefusal, fd_1b_null.Refusal, LinAlgError, RuntimeWarning and FloatingPointError under errors-as-exceptions, and anything raised inside `draw`. Any other exception ends the run with nothing written (the receipt is written atomically at the end) | §5; §6 |
| N4 | MAJOR: carry V2-F2D's guards before division, and the source rule for C_resp and C_PL,5D | FIXED. f > 0, U x_0 > 0, U T_P > 0 and m̄ > 0 in every bin of B are a STOP for B before any division. The sources follow V2-F2D §3.5 (lines 699-711): saved release products at the fine-grid binnings, kept reruns at M224-pub, C_PL,5D on the measurement's own f | §2 |
| N5 | MINOR: Holm at equality; p⁺ above 1; valid α | FIXED. p⁺ = min(1, …). 0 < α < 1 is required. Equality is not a rejection, and that is tested with one floating-point step below as well | §5; §6 |
| N6 | MINOR: the ε convention in the ratios | FIXED. ε is `np.finfo(np.float64).eps` in both τ_K and roundoff(K), as the module uses. Then the ratios are 0.988, 1.036 and 4.677. The read's 4.676 uses 2.22e-16 in τ_K | §2 |
| N7 | MINOR: the cost uses pre-support K and complete calls | FIXED, with finding 10 | §7; §9 |

## Receipts

- `reads/rev2-delta/report.txt`: the report, as returned. `reads/rev2-delta/prompt.txt`: its prompt.
  `reads/rev2-delta/RUN.txt`: account, model, effort, rc and the packet's file sha256s.
- The whitened-roundoff figures in §3 come from a laptop check (synthetic K = 224 matrices). Its script and output
  are in `reads/rev2-delta/whitened-roundoff.txt`.
