# Fix study, clarification 5: C2's and C3′'s code re-pin after the overlap fix (SRFF-OVERLAP-1221)

**By:** the tier3-design lane, 2026-12-21.
- It follows the merge of PR #2485 (OVERLAP-FIX) at `2f1bd6b0db3bce886d2e6cd8e188f6a9608f595e`, and the director's
  note on that merge: "The re-pins and checklist moves can go ahead".
- It follows clarifications 1 (C2) and 2 (C3′).

**Applies to:** `FIX-STUDY-DECLARATION.md` rev 1.1 (sha256 `1ac714959105b9fa…`), §6.2, candidates C2 (S-RFF) and
C3′ (S-SPL).

**Written before any C2 or C3′ development run, G3 read or result.** None exists. It changes no gate, grid, tie
rule, σ, bar or C-REPEAT premise.
<!-- absence-ok: process state at the time of writing, not a claim about results -->

## 1. The code pins these candidates now bind to

The pins below replace the "Code read" pins of clarification 1 (C2) and clarification 2 (C3′). Each sha256 was
measured at origin/main `567d3cf4cd4a437ca68a3aedbc942b4c34e1481d`, which contains the merge above.

| candidate | file | was | now |
|---|---|---|---|
| C2 | `2d-unfolding/srff_refine.py` | `0a27da869f4bc66d…` | `d9694c01e26ac2442f07a99aa8fbde41f30c5a9fbc50ba8e643b6dfa3e8cbed4` |
| C2 | `2d-unfolding/test_srff_refine.py` | `c3b619cc843448748…` | `91a6a8c80b8d6cb9c7aaf048ea70f8a0dfa9dabca65035c69abd9838c1829fb9` |
| C3′ | `2d-unfolding/spl_refine.py` | `23c952bafb610ec04…` | `f570fd4c4562fa728416f640ae3a383c1c887bf8549e0126ce4077fd81496dc6` |
| C3′ | `2d-unfolding/test_spl_refine.py` | `4ebee4fcb2aac56bd…` | `2786e84dc6d96ef1fb7a3188702bfbfb62dd70384f1a6efcadf6e89625ceb1dd` |

Every other statement of clarifications 1 and 2 stands as written. That includes clarification 1's "decides refusal
only and never enters a fitted number", its refusal kinds (convex-hull LP plus a strict axial gap), and clarification
2's "re-checked on the original equalities".

## 2. What changed: the overlap check only

**The binding definition (DIR-RULING SRFF-OVERLAP-1221):**
- The class hulls must intersect within the tolerance. A **verified certificate** shows this.
- A subsample may ACCEPT, but only after it is re-verified against the **full** equality system in numpy, convexity
  rows included, with residual ≤ 1e-10.
- Refusals come only from the unchanged full LP, or from srff's unchanged strict axial-gap test. spl has no new
  refusal path.

**In the code:**
- `OVERLAP_K = 2048` and `OVERLAP_SEED = 20261221`: `srff_refine.py:16-17`, `spl_refine.py:19-20`.
- The subsample draw (`srff_refine.py:98-101`; `spl_refine.py:108-111`).
- The certificate residual test `residual <= 1e-10`, which sets path "subsample" (`srff_refine.py:122-124`;
  `spl_refine.py:132-134`).
- Otherwise the full LP runs, with path "full" (`srff_refine.py:129-138`; `spl_refine.py:139-148`).
- spl's post-check on the full system is unchanged (`spl_refine.py:160`).
- srff runs its strict axial-gap test first, setting path "axis_gap" (`srff_refine.py:75-76`). The expression is the
  same as before; only its position moved.

**Decision relation (tier3's pre-freeze read and delta freeze read, below):**
- merged ACCEPT ⇒ new ACCEPT;
- new REFUSE ⇒ merged REFUSE;
- a new ACCEPT where the old code refused exists only with a 1e-10 certificate. That makes it a numerical refusal,
  which the ruling says need not be preserved.

The seeded equivalence tests compare against a private copy of the old function, in 216 cases, and found no such
case. With the fit code untouched, **no fitted number can depend on the path that decided**.

## 3. What every C2 and C3′ fit records

- The optional `overlap_info` argument (`srff_refine.py:163`; `spl_refine.py:231`) returns `overlap_path` ∈
  {axis_gap (srff, refusal only), subsample, full}, together with `k`, `seed` and `n_rows`.
- The smooth-cell identity witness records them on every fit as `overlap_path`, `overlap_k`, `overlap_seed` and
  `overlap_n_rows`. This is the M1 identity witness (Amendment 2 §4, "M1's identity keys"), and A2 §4's G3(a)
  checks it.
- A product without these keys fails G3(a)'s identity witness.

## 4. Limits stated with the re-pin

- **Which path decides can depend on numpy's Generator stream.** The decision and the fitted numbers cannot. The
  numpy version is a pinned key of the CPU fingerprint (Amendment 2 §2), and C-REPEAT compares it.
- **At production size the full LP is the fallback.** If it cannot finish, the fit reaches the wall limit and reads
  INCOMPLETE, never PASS (SRFF-OVERLAP-1221). The development pre-run shows which path decides on real rows.
- **The modules' own suites now run 35 tests each.** tier3 ran `test_srff_refine.py` and `test_spl_refine.py` at
  `567d3cf4` with miniconda `python3 -I -B` and BLAS threads 1: each printed "Ran 35 tests" and "OK", rc 0. A host
  run's H1 check expects these counts.

## 5. Sources

- **tier3's pre-freeze read:** `TIER3-CONSISTENCY-READ-0021.md`, sha256
  `531d4befc842314453d070c1c011ea3ce61ced521130a5022400e663a7f0675c`, read at `71cbad75`.
- **tier3's delta freeze read of PR #2485:** `TIER3-DELTA-FREEZE-READ-PR2485.md`, sha256
  `6cc6001fb081cfb95d39873d26139b0cf0b47f4c9bc4bb529966e2bb378a7d84`.
  - The delta was empty, and record-checks passed at head `71cbad758c2ea3d3561cfdd55a13ab74e77e1073`.
  - Both reads are in the director's hub (`srff-overlap-20261221/`).
- **limitation-resolver's review OK** at the same head (director's ledger, 2026-12-21T12:29:56Z).
