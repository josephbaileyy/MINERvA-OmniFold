# REGCOV shape contrasts: v1.2 (field-standard) and v1.3 (with the energy-response term) (2026-12-05)

**Status:**
- v1.2 is accepted by the director, and its read r1 is committed.
- v1.3 is accepted pending its read r1.
- Both were built by the limitation-resolver lane on the director's order. They run on local CPU at 0 node-h, with no
  fetch.

## What they measure

- **The observable.** Each region's share of the integrated 5D cross section, r = f_R / f_T, where T is all 65,856 fine
  cells. Tune v1's share ρ = g_R / g_T is compared with it, and so is NuWro's (CH, in its own definitions, printed for
  (a), (a1) and (a2) only).
- **Why a share.** A common normalization cancels in it, and with it the common part of the flux uncertainty. v1.1's
  regional z mostly measured that normalization: data/Tune v1 = 1.13 over the whole phase space.
- **The regions:**
  - (a) is E_avail < 0.4 GeV, 0.4 ≤ q3 < 1.2 GeV/c;
  - (b) is E_avail ≥ 1.5 GeV, W ≥ 1.8 GeV;
  - (a1) and (a2) split (a) at q3 = 0.6.

## The records

- **v1.2:**
  - design `DESIGN.md` (a7d9b727…);
  - code `regshape.py` (ee8bb4a0…);
  - record `run-1/shape.json` (95c704de…, commit 2d042024);
  - read `reads/r1/` (both families NOT READY, on wording only).
- **v1.3:**
  - design `resp/DESIGN.md` (96030038…);
  - code `resp/regresp.py` (97fc6650…), which imports regshape.py and nd-unfolding/build_cresp.py unchanged;
  - record `resp/run-1/resp.json` (commit 4c90af89).
- **Wording rule (the director, 12-05):** z_shape against Tune v1 decides the class:
  - ≥ +2 gives SHARE-ABOVE-MODEL;
  - ≤ −2 gives SHARE-BELOW-MODEL;
  - otherwise CONSISTENT-WITH-NORMALIZATION.
  - In v1.3 the class is decided by the combined uncertainty (field-standard plus energy response).
  - Every z is "not a calibrated significance".

## The result (v1.3, pending read)

Every region's share agrees with Tune v1's once the energy-response term is included (z_shape against Tune v1, not
calibrated significances):

| region | z_shape, field-standard (v1.2) | z_shape, with response (v1.3) | class |
|---|---|---|---|
| (a) | −0.51 | −0.28 | CONSISTENT-WITH-NORMALIZATION |
| (b) | +6.61 | +1.95 | CONSISTENT-WITH-NORMALIZATION (changed by the response term) |
| (a1) | −2.33 | −1.46 | CONSISTENT-WITH-NORMALIZATION (changed by the response term) |
| (a2) | +0.32 | +0.21 | CONSISTENT-WITH-NORMALIZATION |

(b)'s share is 5.4% ± 2.8% above Tune v1's. The response term on (b)'s share is 2.5%, chiefly the meson species (a
−2.1% share shift), against the field-standard 0.8%.

## Decisions (the director, 12-05)

- **The run-period term (C_PL5D) is not propagated. The fetch was withdrawn** after cov2d's pre-fence clearance, and the
  list stays in `pl5d-fetch/fetch-list.sha256` as a record.
  - **Reason:** C_PL5D is a positive-semidefinite covariance term. Adding it can only widen each share's σ and lower
    |z|, and it cannot restore a class. With the response term every class is already CONSISTENT-WITH-NORMALIZATION.
- **The prior-shape term (C_model_abs) is not checked or propagated,** for the same reason: it is a PSD term that can
  only widen σ.
- **The inflation of V_stat+syst** is defined on sixteen-cell eigenvalue bands, so it is not region-projectable. It too
  only widens σ.
- **The note sentence (R11 v3)** waits for v1.3's read. It leads with the 1.13 normalization and states that every
  region is consistent with it. It drops "a low-recoil discrepancy" and "a kinematic excess", and says the response term
  changed (b)'s classification.
- **Follow-ups held under the stop rule** (from v1.2's read):
  - C-SUPPORT stops on a mask-count mismatch, where the design says "never a stop";
  - C-PREV takes a √ before C-PSD;
  - test gaps: a mutant deleting the check_crep call, the size of V_g's region–total entries, enforcing the ranks, and
    check_crep rejecting a mismatched embedded code sha.
