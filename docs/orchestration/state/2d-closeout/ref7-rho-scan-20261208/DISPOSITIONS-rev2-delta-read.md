# Dispositions of rev 2's delta read (codex-school2, gpt-6.2-sol, high), 2026-12-08

The read is `reads/rev2-delta/report.txt`, committed verbatim, with its prompt. It read rev 2 (a35c4d6b9) against
rev 1's three BLOCKER findings only. Its verdict was NOT RESOLVED. Under the review cap, this was the BLOCKERs' one
delta read, and rev 3 is the last revision allowed.

| item | delta-read result | disposition in rev 3 |
|---|---|---|
| BLOCKER 1, K3 target | RESOLVED | No change. |
| BLOCKER 2, C's PSD hypotheses | NOT RESOLVED. A tolerance on source blocks does not establish the lemma's exact hypotheses, and K4's 1e-10 permits sum mismatches. | **Fixed by a direct check.** Σ_C(ρ) is affine in ρ, and Σ_C(0) is PSD. So PSD on [0, 1] follows from PSD of the assembled Σ_C(1) (convexity of the PSD cone), with the matrices as implemented and the pinned marginals. This is G1 (b). The tolerance is now τ_n = 10·n·ε, the order of eigh's backward error, so it separates working-precision zero from a failed hypothesis (§4). G1 (a) requires every source block PSD to working precision, so that its root exists. K4's identities now establish what the sources are, not the PSD property. There is no clipped substitute: if a gate fails, C is ineligible. |
| BLOCKER 3, the bracket | RESOLVED | No change. |
| NEW 1, the whole-scan STOP vs C's omission | conflict | **Fixed.** §2: only shared inputs stop the scan; P1's matrices are C's inputs only. §6 now separates the shared controls, which stop the scan, from C's eligibility gates (P1 digests, K4's source identity, G1), which only decide whether C enters §5. |
| NEW 2, "below the bar" on N | N includes equality | **Fixed.** The wording is now "at or below the bar (they do not exceed it)". |
