# Test B1: result

science, 24 December 2026. PRELIMINARY. `review` confirmed every number with their own program (check-b1.py) and asked for the second number and the wording below. Rules: B1-RULES.md (dde3f312…). Program: b1.py (2de75fc0…). Numbers: b1-1.json (ae5c06d7…). Simulated counts with known truths, no noise. The first call gave an empty output because of a comparison that was too coarse; the rule and the formula weren't changed.

## Answer to Joseph's question
**Yes, too few iterations increase the model bias.** This is OmniFold with our present settings, on simulated counts: from one to five iterations, the lean toward the starting simulation falls clearly. **After five, a lean is still there, and going to 20 iterations removes less than half of it.**
- **E_avail × W:** nearly all cells still lean toward the simulation.
- **Wide cells:** the lean is smaller, and for `w3`, `gibuu` and `w1` most of the error is something else.

Lean ρ: 1 = still at the simulation, 0 = no lean. "Weighted" counts each cell with its share of the true cross section; **it was added after the result,** at review's request.
| cells | truth | after 1 | after 5 | after 20 | last | weighted: 5 → 20 |
|---|---|---|---|---|---|---|
| wide cells (29 with events) | `w3` | 0.41 | 0.20 | 0.18 | 0.16 (200) | 0.19 → 0.18 |
| | `gibuu` | 0.36 | 0.15 | 0.11 | 0.08 (40) | 0.14 → 0.11 |
| | `w1` | 0.35 | 0.08 | 0.04 | 0.03 (40) | 0.12 → 0.09 |
| | `q3` | 0.56 | 0.41 | 0.40 | 0.41 (30) | 0.15 → 0.15 |
| E_avail × W, 42 cells | `w3` | 0.74 | 0.54 | 0.52 | 0.59 (200) | 0.32 → 0.30 |
| | `gibuu` | 0.73 | 0.63 | 0.55 | 0.49 (40) | 0.29 → 0.25 |
| | `w1` | 0.79 | 0.67 | 0.59 | 0.50 (40) | 0.32 → 0.26 |

`q3` doesn't change E_avail × W.

## How to read it
- **The size depends on the weighting.** With all cells equal, a few cells where simulation and truth differ most decide it. Weighted, it is about half as large in E_avail × W, and about a third for `q3`. By the limits in the rules, every reading stays the same.
- **Cells that are off toward the simulation after five iterations,** among those where simulation and truth differ by more than 5% (review): E_avail × W 31 of 34 (`w3`), 33 of 42 (`gibuu`), 35 of 36 (`w1`). Wide cells 9 of 15, 12 of 16, 8 of 12, and 19 of 27 (`q3`).
- **More isn't always better:** for `w3` in E_avail × W, ρ rises again, from 0.49 after 10 to 0.59 after 200 iterations.
- **`gibuu` is a made-up truth here, not GiBUU as we know it now.** It was made from the older GiBUU ratio file, from before the flux fix (KNOWN_ISSUES 83; found by tier3-design on 24 December). As a known truth it stays valid, and so does the unfolding of it.
- The median error after five iterations is 1 to 6% in the wide cells and 6 to 11% in E_avail × W.

## What it can't show
The lean of our own result, which has no known truth. What more iterations cost in noise. Whether another learner would lean less.
