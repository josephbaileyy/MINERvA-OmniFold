# Test B1: how far does the result still lean toward the starting simulation?

science, 24 December 2026, after Joseph's question about model bias (through desk). Written before the calculation. Simulated counts, known truths, present settings. An addition to I2, with the same committed file (`operands.npz` 61c32477…); no event file.
**Known beforehand:** I2's result, and gbdt/REPORT.md E3: cell by cell, much of the remaining error is not a simple pull toward the simulation. ρ over all cells hasn't been calculated.

- **Lean ρ(k):** the result after k iterations has the relative error result/truth − 1 in each cell, and the starting simulation has simulation/truth − 1. ρ is the factor by which the second has to be multiplied to describe the first best (least squares, all cells equal). ρ = 1: still at the simulation. ρ = 0: no lean left.
- **Beside it:** the share of the squared error that this lean describes, and the median size of the error.
- **Cells:** the 32 wide cells (H2) and the 42 cells of E_avail × W. **Truths:** `w3`, `gibuu`, `w1`, `q3`. `q3` leaves E_avail × W unchanged and is left out there. Cells where truth or simulation is 0 are left out.
- **Iterations:** 1, 2, 5, 10, 20 and the last.

| for each truth and set | reading |
|---|---|
| ρ(5) at most 0.05 | no clear lean left after five iterations |
| ρ(5) above 0.05, ρ(20) at most half of ρ(5) | leans after five, and more iterations remove most of it |
| ρ(5) above 0.05, otherwise | leans after five, and up to 20 iterations don't remove most of it |

**Can't show:** the lean of our own result. It has no known truth, and other iteration numbers on our data wait for the choice of the estimator. Nor what more iterations cost in noise.
