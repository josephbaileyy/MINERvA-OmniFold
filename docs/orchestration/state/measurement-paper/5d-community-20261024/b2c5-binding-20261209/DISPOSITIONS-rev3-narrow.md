# B2C5 declaration: dispositions of the rev 3 narrow read

**The read:** codex-school, gpt-6.2-sol, high, read-only. It covered only the fixes for the delta read's two
BLOCKERs (N1, N2), from a packet of excerpts. VERDICT: BLOCKER REMAINS.
- N1 is a BLOCKER.
- N2 is closed, with a MINOR.
- The report is committed as `reads/rev3-narrow/report.txt`, with `prompt.txt` and `RUN.txt`.

**The director's ruling (2026-12-09).** Rev 4 fixes N1 as the lane proposed, and it binds with these dispositions,
with no further read. The reader's counterexample is the independent check, so it stands in for a read. Rev 4 binds
on that counterexample's test.

**What the residual defect needed.** It was found only by an adversarial construction:
- eight two-point laws far below an ulp of the entries they join, beside an O(1) law on the same coordinates;
- the misses all fall along one low-variance direction;
- the excess there is 1.46e-6, against a tolerance of 1e-6.

It is a real defect. Rev 3's check of the float sum S could not see it at any size. Rev 4 closes it by construction.

## N1: BLOCKER, fixed

| what the read found | disposition | where |
|---|---|---|
| Both rev 3 checks pass the narrow read's K = 16 case: max-entry 4.24e-22, whitened 5.05e-17. The sampled variance along e₀−e₁ is 1.4603e-6 too high: eight small laws' covariances round away in the float sums while their shifts stay in the draw | FIXED. Δ = S − C_eff is accumulated term by term from −C_eff: factor columns, and law support points at their probabilities, less each law's residual mean. Products are error-free and the sum is double-double. The finished Δ is rounded once, then whitened over the kept modes. S is never formed as a float sum | rev 4 §3; `nd-unfolding/b2c5_whitened.py` |
| The delta read's K = 224 case still STOPs (0.4925 under \|λ\|, 0.2462 under G₊) | KEPT, and tested under both | §3; §6 |
| The roundoff sweep supports its examples but gives no uniform bound at the conditioning cut | AGREED. §3 now says "evidence, not a bound". It quotes the sweep re-measured with the exact Δ: 3.7e-7 at a correlation condition number of 8.9e9, and 2.3e-6 at 7.2e10, which is past the module's 10¹⁰ cut. The roundoff STOP stays fail-closed and is printed with the condition number | §3; `reads/rev3-narrow/method-check.txt` |

**The director's test conditions, as met** (`tests/test_b2c5_whitened.py`, 12 OK):
- the reader's K = 16 construction, verbatim, is a STOP. The check returns 1.4603e-6, equal to the read's own
  65-digit Decimal oracle to 1e-3 relative, and it is a STOP with the laws in reverse order too;
- the delta read's K = 224 case is a STOP under both G₊ and |λ|;
- a legitimately built matrix at a correlation condition number of 8.87e9 passes, at 3.69e-7 on this laptop's
  numpy 1.26.4.

The suite also tests:
- that rev 3's float-sum whitening sees nothing on the K = 16 case, so the test separates the two methods;
- exact products and sums;
- the residual mean;
- the kept modes only;
- the case where the check is not formed;
- non-finite inputs;
- that the tolerance is inclusive.

**The method, against the ruling's wording.** The ruling named "Λ^-½Wᵀ per contribution, accumulate with math.fsum or
an exact dot, then subtract I." Rev 4 whitens the exact Δ once instead. Both meet the ruling's rule never to whiten a
float S. The receipt measures both on every case (`reads/rev3-narrow/method-check.txt`):
- **Accuracy.** Per-contribution whitening with "− I" gives 1.4155e-6 on the K = 16 case, 3 % below the oracle. The
  "− I" step carries the eigendecomposition's own error, about ε·cond(Ĉ). The exact Δ gives 1.4603e-6.
- **The plain-sum mutant.** In per-contribution form, math.fsum and a plain sum agree to every printed digit on every
  case, because whitened terms are O(1) and lose nothing. So the ruling's "fsum back to a plain sum" mutant would be
  equivalent there and could not be killed. In the exact-Δ form, a plain sum loses the small laws when they are
  added before the large ones, and the reversed-order test kills it.

**The mutants** (symlink tree, baseline first; harness `mutb2w-mut.py` in the lane's files):
```
baseline rc=0 OK
KILLED rc=1 plain float sum, no compensation :: FAILED (failures=1, errors=1)
KILLED rc=1 whitens the float sum S :: FAILED (failures=2)
KILLED rc=1 product error term dropped :: FAILED (failures=1)
KILLED rc=1 sum error term dropped :: FAILED (failures=1)
KILLED rc=1 residual mean not removed :: FAILED (failures=1)
KILLED rc=1 non-finite discrepancy not refused :: FAILED (errors=1)
KILLED rc=1 non-finite target not refused :: FAILED (errors=1)
KILLED rc=1 zero diagonal formed :: FAILED (errors=1)
KILLED rc=1 tolerance exclusive :: FAILED (errors=1)
KILLED rc=1 all modes whitened :: FAILED (errors=1)
KILLED rc=1 check never stops :: FAILED (failures=4)
11/11 killed
```
The ruling's two named mutants, "plain float sum, no compensation" and "whitens the float sum S", are both killed.

## N2: closed, with a MINOR fixed

| what the read found | disposition | where |
|---|---|---|
| The three classes close the defect. The (a1) record should cite the event comparison, the stream provenance and the upstream stochastic inputs explicitly, so that a reviewer can check each criterion | FIXED. Class (a1) now requires the list to cite one record for each of the three | rev 4 §1 |
