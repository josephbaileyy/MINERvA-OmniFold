# FIX-STUDY-DECLARATION.md rev 1.1, amendment 2, erratum 1: the selected row's K4/K5 in §6's pricing

**By:** limitation-resolver, 2026-12-21, for tier3's read and the director's approval (A2-K4K5-PRICE).
**Corrects:** Amendment 2 (`FIX-STUDY-DECLARATION-AMENDMENT-2.md`, merged `62b1df2f`), §6 only. It is a pricing row.
No gate, bar, rule, grid, seed or account changes.

## What was missing
- **§5 requires it:** "The selected row's own K5 σ then re-reads its K1 C3". That is the M2 ruling Q3 (2026-12-21): K5
  runs only for the selected row.
- **s5e amendment 3 defines the runs** (`docs/orchestration/state/s5e/contract-amendment-3-candidate-R-and-assessment.json`,
  sha256 prefix `f6d3791c78154e31`):
  - `development.K4`: experiment 700000, with probes estimator seed 43 and row permutations 1 and 2, plus "a separate
    product of experiment 700000" as the base. That is 4 unfolds.
  - `development.K5`: experiment 700000 with bootstrap seeds 1–100. That is 100 unfolds.
- **§6 left them out:** its table priced development (K1–K3) and G3 + G4 only. Per selected row, the K4/K5 runs add
  104 unfolds. Nobody queued them (tier3's M2a freeze read at `2485b7ac`, gap N3).

## Correction to §6
- **Owner:** M2b. Its analyzer makes §6.2's selection, and it also emits the selected row's K4/K5 queue in the same
  pinned frame (prep, threads, account and node class as the candidate's development), under its own director GO.
- **Added row, at T0 FULL's charged unit of 0.037910 GPU node-h per unfold (job 63514793):**

| candidate | K4 + K5, selected row | GPU node-h, charged unit | with +50% smooth-fit cap |
|---|---:|---:|---:|
| C2 | 104 | 3.94 | 5.91 |
| C3′ | 104 | 3.94 | 5.91 |
| C4 | 104 | 3.94 | 5.91 |
| **added** | 312 | **11.83** | **17.74** |

- **Totals:**
  - §6's table becomes 1,728 unfolds: **65.51** GPU node-h at the charged unit and **98.26** with the cap. These were
    1,416, 53.68 and 80.52.
  - The m5425 CPU fallback is §6's 37.17 for 1,416 unfolds, so 0.02625 CPU node-h per unfold. It adds 312 × 0.02625 =
    8.19 CPU node-h, or 12.29 with the cap (unrounded 12.285), and becomes 45.36, or 68.05 with the cap (unrounded
    55.76 + 12.285 = 68.045).
  - The worst case, 98.26, is 0.95% of m3246_g's remainder (10,363.3, cov2d 03:58Z).

## What this erratum does not change
- §5's σ substitution and its readout.
- K4 and K5's definitions, which are s5e amendment 3's.
- Every gate in §1.3.
- The development rule.
- Node-class and account routing.
