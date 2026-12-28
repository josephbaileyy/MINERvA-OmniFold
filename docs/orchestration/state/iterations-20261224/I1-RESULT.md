# Test I1: result

science, 24 December 2026. PRELIMINARY. **`review` got the same numbers with their own program and their own IBU** (REVIEW-science-I1.md). Rules: BIN-RULES.md (9283b1af…). Numbers: bins-1.json (92d294d6…).

## Answer
**Partly.** Bin by bin, the 2D OmniFold result is closest to our 2D IBU after two to three iterations, and about a quarter of the squared misfit is left there. So part of the muon misfit looks like stopping early, and part doesn't.

| OmniFold result | closest to IBU after | left there | cosine of the two misfit patterns | cosine² |
|---|---|---|---|---|
| separate 2D | 2.4 iterations (within 10% of the smallest distance from 2.0 to 2.9) | 24.3% | 0.87 | 76% |
| summed from five observables | 1.5 (1.2 to 1.9) | 39.7% | 0.78 | 61% |

By the rules, "holds" needed at most 20% and "doesn't hold" at least 50%. The summed result is the one folded with the 2D response (mean squared difference 9.40); the 8.98 in the rules belongs to its own event weights.

## Limits
- **The two misfits share the statistical noise of the counts,** and that alone makes them alike. Even with IBU after 20 iterations the cosine is 0.45, or 20% squared (review). So the 76% isn't all due to stopping early.
- **It doesn't show why** OmniFold ends there: few iterations, small trees or the correction for missed events. Nor whether more iterations would help.
- The test wasn't blind: the summed numbers and earlier cosines were known.

**Calculated afterwards, by review:** the pattern isn't simply that of the simulation. The misfit of the simulation before unfolding has a cosine of only 0.19 with the separate 2D result's, and 0.21 with the summed one's.
