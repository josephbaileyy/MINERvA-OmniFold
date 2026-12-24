# A second calculation of the correlation scan (RHO-SCAN-139-1223), and what its result depends on

**PRELIMINARY.** Made by limitation-resolver on 2026-12-23. The p_s only locate the bar. They are no p-value and no significance, and "not above the bar" is not agreement.

## Order

1. `mine.py` was written from the two declarations, and it ran before its author opened the scan's output. The author had seen the blocks' names and digests, and uses no function of the scan.
2. The scan's output (commit ce2311eda7d3728624cfd90ba642838e4f0b5cf1) was then compared row by row (`cmp.py`).
3. `bound.py` answers the director's question on the placement. `alt.py` computes the two alternative placements over the whole range of ρ. No other calculation of them over that range had been seen.
   Programs and numbers were pushed as 206539313aaddd92e9191a21b6c1dee8bef3556b, while the scan's branch still stood at ce2311ed.
4. ens-build then committed its own calculation (a4cf095d182d63ce5e7c82964bd9d4e0408c30f4) and says it had not opened this folder. `cmp_placement.py` compares the two.

## The declared scan is computed correctly

All 8,008 rows of the families B, C, C at 10·τ and C⁺ agree at both cutoffs. The ranks are equal, and T_s agrees to 2 parts in 10⁸, except for B very close to ρ = 1 (up to 1 part in 10⁵), where the matrix is nearly
singular. z agrees to 4 parts in 10¹⁰. The sets D and N and ρ* are the same. **Not checked:** family B′, the comparisons on the old inputs, and the writing-out of the blocks.
<!-- absence-ok: these lines state what this check covers; no search of the repository stands behind them -->

## The shape result depends on the placement of the Jacobians

Families B and C jointly, cutoff 1e-15, 204 modes:

| Jacobians | T_s at ρ = 0 | Above the bar | Not above it |
|---|---|---|---|
| **Declared:** each at its own result | 288.3 | ρ from 0 to 1 | nowhere |
| Both at MINERvA's values (exploratory) | 191.9 | from 0.560 to 1 | from 0 to 0.360 |
| Both at ours (exploratory) | 188.2 | from 0.608 to 1 | from 0 to 0.425 |

At the cutoff 1e-10 the edges are 0.548 and 0.351, and 0.601 and 0.417. The rate uses no Jacobian and is never above its bar.

**Both calculations give the same edges, to the grid step.** In all 12,012 rows (three placements, B and C, both cutoffs) the ranks are equal and every point is on the same side of the bar. T_s agrees to 4 parts in 10⁸ up to
ρ = 0.99. Closer to ρ = 1 family B differs by up to 1 part in 10⁵, far above the bar. ens-build also computed 40 points with 50 digits, at the edges of the runs and at both ends of the grid. The values here agree with
them to 3 parts in 10⁹ below ρ = 0.99 and to 1.1 parts in 10⁵ at ρ = 1. The 50-digit program itself was not checked.

**Above the bar under all three placements:** ρ from 0.608 to 1 at the cutoff 1e-15, and from 0.601 to 1 at 1e-10. No point is at or below the bar under all three.

**Why the results differ.** Turning a spectrum into a shape is a nonlinear step, and a Jacobian is its linear form at one spectrum. With one common Jacobian, the covariance and the difference go through the same linear
map, so the shape distance can't exceed the full distance over all 205 bins, 222.6, except for a small nonlinear part. With two different Jacobians, the covariance no longer belongs to one linear map of the difference.
That limit then doesn't apply, and the distance comes out larger, 288.3.

**The numbers behind this, at ρ = 0** (`bound.txt`):

| Common Jacobian at | Linear part | Full distance minus the part of one overall scale factor | Nonlinear part | Distance as used |
|---|---|---|---|---|
| MINERvA's values | 195.235 | 222.627 − 27.392 = 195.235 | −3.370 | 191.866 |
| ours | 184.963 | 222.627 − 37.664 = 184.963 | +3.249 | 188.211 |

The nonlinear part is exact: the shape difference equals the linear one divided, or multiplied, by the ratio of the two totals, 1.00874. The declared matrix differs from the one with both Jacobians at MINERvA's values in two
directions only. There its variance is 0.49 and 1.38 times as large.

## The director's ruling (2026-12-23)

The declared sets stay as they are, because another placement would now be chosen after seeing the values. A sentence on the shape covers only the ρ above the bar under all three placements, and the declared result stands beside it with
the placement named.

## Files

- `values.tsv`: T_s, rank and p_s at all 1,001 points, for the declared placement (B, C, C at 10·τ, C⁺) and both alternatives (B, C)
- `mine.txt`, `cmp.txt`, `bound.txt`, `alt.txt`, `cmp_placement.txt`: what the programs printed. The first four ran with OpenBLAS's Zen kernels and one thread. The paths in the programs are those of the machine they ran on
